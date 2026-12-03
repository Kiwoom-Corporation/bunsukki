"""
습관 봇 v2: '차트는 진짜, 매매만 가짜'.

[v1과 달라진 점]
1) 실제로 쓰이는 공개 봇 유형의 로직을 재구현해 습관을 심는다.
     추격매수   ← 모멘텀(급등 돌파) 봇: 전일 T% 이상 오르면 다음 날 진입
     물타기     ← DCA 봇의 안전 주문(safety order): 진입가 대비 T%, 2T%, 3T% 떨어질 때마다 추가매수
     손절 지연  ← 손절 없는 봇(그리드·DCA 기본 설정): -T% 아래로 물리면 회복 전까지 안 팜
     조급한 익절 ← 스캘핑 봇: 평가수익 T% 도달 즉시 익절
2) 습관 70% / 랜덤 30%: 포지션마다 '이번엔 습관대로 할지'를 70% 확률로 추첨한다.
3) 봇마다 반응 임계값 T를 범위 안에서 무작위로 정한다 (예: 추격매수 4~8%).
   분석기는 고정 기준(5%)으로 판정하므로, 사람마다 기준이 다른 현실 상황에서도 잡아내는지 본다.
4) 매매 빈도 모드: '기본'과 '고빈도'(진입·청산 확률↑ + 50% 확률로 분할매도) → 매도 횟수를 늘린 실험.

판단은 전일 종가까지의 정보로 하고, 체결은 당일 시가로 한다 (미래 참조 없음).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .habits import add_indicators


@dataclass(frozen=True)
class Activity:
    key: str
    name: str
    p_entry: float        # 미보유일 때 하루 진입 확률 (랜덤 모드)
    p_add: float          # 보유 중 하루 추가매수 확률 (랜덤 모드)
    p_exit: float         # 보유 중 하루 매도 확률 (랜덤 모드)
    p_partial: float      # 매도할 때 절반만 팔 확률 (분할매도)


ACTIVITIES = {
    "base": Activity("base", "기본", 0.04, 0.02, 0.06, 0.0),     # 평균 보유 약 17거래일
    "high": Activity("high", "고빈도", 0.08, 0.03, 0.12, 0.5),   # 평균 보유 약 8거래일 + 분할매도
}

HABIT_SHARE = 0.70        # 포지션 중 습관대로 움직이는 비율
BUDGET = 1_000_000        # 1회 매수 금액
MAX_HOLD = 250            # 이보다 오래 들고 있으면 강제 매도
MAX_SAFETY_ORDERS = 3     # DCA 추가매수 최대 횟수


@dataclass(frozen=True)
class Bot:
    key: str
    name: str
    archetype: str                    # 참고한 실제 봇 유형
    target: str | None                # 심어 둔 습관 ID
    t_range: tuple[float, float] | None  # 봇 반응 임계값 범위 (절댓값)
    analyzer_t: float | None          # 분석기가 쓰는 기준 (비교용 표시)
    combo: tuple[str, ...] = ()       # 여러 습관을 섞은 가상 사용자용 (예: ("chase", "early"))

    def does(self, behavior: str) -> bool:
        return behavior == self.key or behavior in self.combo


BOTS: list[Bot] = [
    Bot("chase", "추격매수 봇", "모멘텀 돌파 봇", "B1", (0.04, 0.08), 0.05),
    Bot("avgdown", "물타기 봇", "DCA 봇 (안전 주문)", "B3", (0.03, 0.08), 0.05),
    Bot("nostop", "손절 못 하는 봇", "무손절 그리드·DCA 봇", "S2", (0.06, 0.15), 0.10),
    Bot("early", "조급한 익절 봇", "스캘핑 봇 (소폭 익절)", "S1", (0.02, 0.06), 0.10),
    Bot("random", "랜덤 봇(대조군)", "-", None, None, None),
]
BOT_BY_KEY = {b.key: b for b in BOTS}


def run_bot(bot: Bot, prices: pd.DataFrame, code: str, name: str, start, end, seed: int,
            activity: Activity | str = "base", habit_share: float = HABIT_SHARE,
            threshold: float | None = None) -> tuple[pd.DataFrame, dict]:
    """
    봇 한 개를 종목 하나에 돌려 마이데이터 형식 체결 내역을 만든다.
    반환: (체결 내역, 메타정보 {threshold, habit_positions, positions})
    """
    A = ACTIVITIES[activity] if isinstance(activity, str) else activity
    rng = np.random.default_rng(seed)
    T = threshold if threshold is not None else (rng.uniform(*bot.t_range) if bot.t_range else None)

    ind = add_indicators(prices)
    days, opens, closes, ret1 = ind.index, ind["open"].to_numpy(), ind["close"].to_numpy(), ind["ret1"].to_numpy()
    i0 = max(days.searchsorted(pd.to_datetime(start)), 61)
    i1 = days.searchsorted(pd.to_datetime(end), side="right")

    rows = []
    qty, cost, held_since, entry_px, safety_done = 0, 0.0, None, 0.0, 0
    mode = None                      # 현재(또는 다음) 포지션의 모드: "habit" | "random"
    n_pos = n_habit_pos = 0

    def trade(i, side, q):
        px = float(opens[i])
        rows.append({"code": code, "name": name, "datetime": days[i] + pd.Timedelta(hours=10),
                     "side": side, "qty": int(q), "price": px, "amount": float(q * px)})

    def draw_mode():
        return "habit" if (bot.target and rng.random() < habit_share) else "random"

    for i in range(i0, i1):
        prev_close, px = closes[i - 1], opens[i]

        # ---------------- 미보유: 진입
        if qty == 0:
            if mode is None:
                mode = draw_mode()
            if bot.does("chase") and mode == "habit":
                go = ret1[i - 1] >= T                     # 모멘텀 봇: 급등 다음 날 진입
            else:
                go = rng.random() < A.p_entry
            if go:
                q = max(1, BUDGET // px)
                qty, cost, held_since, entry_px, safety_done = q, q * px, i, px, 0
                n_pos += 1
                n_habit_pos += mode == "habit"
                trade(i, "매수", q)
            continue

        u = prev_close / (cost / qty) - 1                 # 평단 기준 평가손익률 (전일 종가)
        habit = mode == "habit"

        # ---------------- 보유 중: 매도
        if i - held_since >= MAX_HOLD:
            sell_q = qty
        else:
            if bot.does("early") and habit and u >= T:
                want = True                               # 스캘핑 봇: 목표 수익 도달 즉시 익절
            elif bot.does("nostop") and habit and u <= -T:
                want = False                              # 무손절 봇: 물리면 안 팜
            else:
                want = rng.random() < A.p_exit
            sell_q = 0
            if want:
                sell_q = qty // 2 if (qty >= 2 and rng.random() < A.p_partial) else qty
        if sell_q:
            trade(i, "매도", sell_q)
            cost -= cost / qty * sell_q
            qty -= sell_q
            if qty == 0:
                held_since, mode = None, None
            continue

        # ---------------- 보유 중: 추가매수
        if bot.does("avgdown") and habit:
            drop = prev_close / entry_px - 1
            add = safety_done < MAX_SAFETY_ORDERS and drop <= -T * (safety_done + 1)   # DCA 안전 주문
            safety_done += add
        else:
            add = rng.random() < A.p_add
        if add:
            q = max(1, BUDGET // px)
            qty, cost = qty + q, cost + q * px
            trade(i, "매수", q)

    trades = pd.DataFrame(rows, columns=["code", "name", "datetime", "side", "qty", "price", "amount"])
    return trades, {"threshold": T, "positions": n_pos, "habit_positions": n_habit_pos}
