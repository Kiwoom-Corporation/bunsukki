"""
habit_analysis.py — 매매 습관 분석기 (한 파일 버전)

내 체결 내역을 실제 일봉 위에 올려서, 어떤 차트 상태에서 사고파는지 '습관'을 찾는다.
서비스에 옮길 때는 이 파일 하나만 가져가면 된다. (필요 라이브러리: pandas, numpy / 시세 다운로드 시 pykrx)

    from habit_analysis import analyze, habit_performance, describe, describe_performance
    result = analyze(trades_df, prices_by_code)          # 습관 판정표
    perf   = habit_performance(trades_df, prices_by_code) # 습관별 성과

────────────────────────────────────────────────────────────────────
판정 원칙
  1) 매수 습관은 '매수 전까지의 차트', 매도 습관은 '매수~매도 사이의 차트'만 본다.
     모든 조건은 전일 종가까지의 정보로 계산한다 (미래 참조 없음).
  2) 분할매수·분할매도
     - 수익률 계산(매매 한 건)은 FIFO로 짝짓는다.
     - 습관 판정은 포지션(0주 → 보유 → 0주)마다 '첫 매수'와 '첫 매도'만 센다.
       한 포지션 안의 여러 매도는 서로 독립이 아니라서, 전부 세면 습관이 과대 판정된다.
     - 물타기는 '추가매수' 자체를 보는 습관이라 추가매수를 센다.
  3) 기준선(우연이라면 조건에 걸렸을 확률)도 판정과 같은 구간에서 구한다.
     - 매수: 그 종목의 분석 기간 안 거래일 중 조건에 걸린 날의 비율 (종목별로 모아서)
       ※ 2026-12-06 이전에는 '매수일 이전 250거래일'이었다. 시장 국면이 바뀌면 과거 1년의 기준선이
         지금과 달라져서, 여러 종목을 매매하는 랜덤 계좌도 습관으로 잡혔다 (2026년 하반기처럼 시장 전체가
         역배열로 바뀐 구간: 10종목 랜덤 계좌의 습관 오탐 45% → 기준선을 바꾼 뒤 0%, 매수 봇 재현율은 그대로).
         예전 방식으로 돌리려면 StatConfig.buy_baseline 을 "lookback" 으로 바꾼다.
     - 물타기: 그 종목의 보유일 전체 중 조건(평단 -5% 이하)에 걸린 날의 비율 (종목별로 모아서)
       ※ '추가매수일까지'로 자르면 기준선이 낮게 치우친다. 오래 보유할수록 평단에서 멀어져
         손실일이 늘어나는데, 산 직후의 손익 0% 근처 날들이 평균에 섞이기 때문이다.
         (실제 시세 검증에서 랜덤 봇 기준선 12.3% vs 실제 17.4% → 오탐 3건)
     - 매도: 매수~첫 매도 사이 보유일들 중 조건에 걸린 날의 비율 (종목별로 모아서)
     - 보유일을 모으는 방식은 '매일 행동할 확률이 같다면'이라는 귀무가설과 정확히 맞는다.
  4) 걸린 횟수 k가 우연이라면 나올 확률(p값)을 포아송 이항분포로 정확히 계산한다.
     습관 = 이벤트 10건 이상 & p < 0.05/습관 수(15) (본페로니) & 효과 크기 충분
            효과 크기: lift ≥ 1.5 또는 오즈비 ≥ 2 (안 하는 습관은 lift ≤ 1/1.5 또는 오즈비 ≤ 1/2)
            오즈비를 같이 보는 이유: 기준선이 높은 습관(예: 조급한 익절, 기준선 40~50%)은
            lift가 구조적으로 2를 넘을 수 없어서, lift만으로는 뚜렷한 습관도 '효과 미달'이 된다.

목차
  0. 설정   1. 통계   2. 체결 내역·포지션   3. 지표·습관 정의(15종)   4. 판정
  5. 성과   6. 시세(pykrx)   7. 거래원장(엑셀) 변환·보정
"""
from __future__ import annotations

import os
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

# ════════════════════════════════════════════════════════════════════
# 0. 설정 — 숫자는 여기서만 바꾼다
# ════════════════════════════════════════════════════════════════════
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
PRICE_DIR = DATA_DIR / "prices"          # 종목별 일봉 CSV 캐시 (수정주가)
RAW_PRICE_DIR = DATA_DIR / "prices_raw"  # 종목별 원주가 일봉 (거래원장 환산용: 원주가 ÷ 수정주가 = 환산 비율)
REPORT_DIR = ROOT / "reports"


@dataclass(frozen=True)
class Period:
    data_start: str = "20200801"         # 지표·기준선 계산용 과거 데이터 시작
    sim_start: str = "20210104"          # 봇 검증 시작
    sim_end: str = "20261130"


@dataclass(frozen=True)
class HabitThresholds:
    chase_daily_jump: float = 0.05       # 추격매수: 전일 +5% 이상
    knife_5d_drop: float = -0.10         # 떨어지는 칼날: 직전 5일 -10% 이하
    avg_down_loss: float = -0.05         # 물타기: 평단 대비 -5% 이하에서 추가매수
    golden_cross_window: int = 3         # 골든·데드크로스: 최근 3거래일 안에 5일선↗(↘)20일선
    long_ma: int = 60                    # 정배열·역배열: 5일 > 20일 > 60일선 (역배열은 반대)
    long_body: float = 0.04              # 장대양봉·장대음봉: 몸통(시가→종가) ±4% 이상
    breakout_lookback: int = 60          # 신고가: 직전 60일 최고가 돌파
    early_profit_low: float = 0.0        # 조급한 익절: 수익 0% ~ +10% 구간
    early_profit_high: float = 0.10
    deep_loss: float = -0.10             # 손절 지연: -10% 이하
    buy_baseline_window: int = 250       # (buy_baseline="lookback" 일 때만) 매수일 이전 250거래일
    buy_baseline_min: int = 60           #   └ 최소 60거래일은 있어야 계산


@dataclass(frozen=True)
class StatConfig:
    alpha: float = 0.05
    min_events: int = 10                 # 이벤트가 이보다 적으면 '보류'
    min_lift: float = 1.5
    min_odds_ratio: float = 2.0          # 기준선이 높은 습관용 보조 기준 (lift 또는 오즈비 중 하나만 넘으면 됨)
    buy_baseline: str = "pooled"         # 매수 습관 기준선. "pooled": 분석 기간 안의 그 종목 거래일 중 조건일 비율
                                         #   "lookback": 매수일 이전 250거래일 (예전 방식, 시장 국면이 바뀌면 오탐)


@dataclass(frozen=True)
class PerfConfig:
    horizon: int = 20                    # 성과 비교: N거래일 뒤 수익률 (처음 보여 주는 기간)
    horizons: tuple = (5, 20, 60, 120, 200)   # 화면에서 고를 수 있는 기간 (약 1주·1달·3달·6달·10달)


@dataclass(frozen=True)
class Universe:
    index_code: str = "1028"             # 코스피200
    top_n: int = 30


@dataclass
class Settings:
    period: Period = field(default_factory=Period)
    th: HabitThresholds = field(default_factory=HabitThresholds)
    stat: StatConfig = field(default_factory=StatConfig)
    perf: PerfConfig = field(default_factory=PerfConfig)
    universe: Universe = field(default_factory=Universe)


SETTINGS = Settings()


# ════════════════════════════════════════════════════════════════════
# 1. 통계 — 포아송 이항분포
#    매수마다 기준선 p_i가 달라서, 걸린 횟수의 분포는 '성공 확률이 제각각인 동전 던지기의 합'.
#    모든 p_i가 같으면 이항분포와 똑같아진다.
# ════════════════════════════════════════════════════════════════════
def poisson_binomial_pmf(ps) -> np.ndarray:
    """동적계획법으로 정확한 분포 계산. pmf[j] = P(성공 j번)"""
    pmf = np.zeros(len(ps) + 1)
    pmf[0] = 1.0
    for i, p in enumerate(ps, start=1):
        pmf[1:i + 1] = pmf[1:i + 1] * (1 - p) + pmf[0:i] * p
        pmf[0] *= (1 - p)
    return pmf


def tail_pvalue(ps, k: int, tail: str) -> float:
    """tail='greater': P(X ≥ k) 유독 많이 함 / 'less': P(X ≤ k) 유독 안 함"""
    pmf = poisson_binomial_pmf(np.asarray(ps, dtype=float))
    p = pmf[k:].sum() if tail == "greater" else pmf[:k + 1].sum()
    return float(min(1.0, max(0.0, p)))


# ════════════════════════════════════════════════════════════════════
# 2. 체결 내역 · FIFO · 포지션 타임라인
#    입력 컬럼: code(6자리), name, datetime, side(매수/매도), qty, price, amount
# ════════════════════════════════════════════════════════════════════
EPS = 1e-9                                   # 소수 수량 비교용
_SIDE_MAP = {"매수": "BUY", "매도": "SELL", "BUY": "BUY", "SELL": "SELL", "B": "BUY", "S": "SELL"}


def normalize_trades(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["code"] = out["code"].astype(str).str.zfill(6)
    out["datetime"] = pd.to_datetime(out["datetime"])
    out["date"] = out["datetime"].dt.normalize()
    out["side"] = out["side"].map(lambda s: _SIDE_MAP[str(s).strip().upper()] if str(s).strip().upper() in _SIDE_MAP
                                  else _SIDE_MAP[str(s).strip()])
    out["qty"] = out["qty"].astype(float)       # 수정주가 환산(주식 병합 등)으로 소수 수량이 생길 수 있음
    out["price"] = out["price"].astype(float)
    out = out[out["qty"] > EPS]                  # 0주 거래는 무시
    if "amount" not in out:
        out["amount"] = out["qty"] * out["price"]
    out["_o"] = (out["side"] == "SELL").astype(int)          # 같은 시각이면 매수 먼저
    return out.sort_values(["datetime", "_o"]).drop(columns="_o").reset_index(drop=True)


@dataclass
class RoundTrip:
    code: str
    buy_date: pd.Timestamp
    sell_date: pd.Timestamp
    qty: float
    buy_price: float
    sell_price: float

    @property
    def ret(self) -> float:
        return self.sell_price / self.buy_price - 1

    @property
    def holding_days(self) -> int:
        return (self.sell_date - self.buy_date).days


def round_trips_fifo(trades: pd.DataFrame) -> tuple[list[RoundTrip], dict[str, list[list]]]:
    """종목마다 큐: 매수 → 뒤에 로트 추가, 매도 → 가장 오래된 로트부터 소진. 반환: (매매 목록, 미청산 로트)"""
    queues: dict[str, deque] = {}
    trips: list[RoundTrip] = []
    for t in normalize_trades(trades).itertuples():
        q = queues.setdefault(t.code, deque())
        if t.side == "BUY":
            q.append([t.date, t.qty, t.price])
            continue
        remaining = t.qty
        while remaining > EPS:
            if not q:
                raise ValueError(f"{t.code} {t.date.date()}: 보유수량보다 많이 매도함 (입력 누락?) "
                                 f"→ 거래원장은 prepare_ledger 를 거치면 자동으로 걸러짐")
            lot = q[0]
            take = min(remaining, lot[1])
            trips.append(RoundTrip(t.code, lot[0], t.date, take, lot[2], t.price))
            lot[1] -= take
            remaining -= take
            if lot[1] <= EPS:
                q.popleft()
    return trips, {c: [list(l) for l in q] for c, q in queues.items() if q and sum(l[1] for l in q) > EPS}


def trips_to_frame(trips: list[RoundTrip]) -> pd.DataFrame:
    return pd.DataFrame([{**t.__dict__, "ret": t.ret, "holding_days": t.holding_days} for t in trips])


def position_timeline(trades: pd.DataFrame, trading_days: pd.DatetimeIndex, code: str) -> pd.DataFrame:
    """
    거래일별 '그날 장 시작 시점' 상태 + 포지션(에피소드) 표시.
      qty_start, avg_start : 그날 시작 시 보유수량·평단가 (평균단가법)
      n_buy, n_sell        : 그날 체결 건수
      qty_end              : 그날 끝 보유수량
      ep                   : 포지션 번호 (0주에서 처음 산 날 ~ 다시 0주가 된 날)
      first_buy            : 포지션을 연 매수일
      add_buy              : 보유 중 추가매수일
      first_sell           : 포지션의 첫 매도일
      pre_first_sell       : 보유 중이면서 첫 매도일 이전(당일 포함)인 날 → 매도 습관 후보
    """
    tr = normalize_trades(trades)
    tr = tr[tr["code"] == code]
    off = set(tr["date"]) - set(trading_days)
    if off:
        raise ValueError(f"{code}: 거래일이 아닌 체결일 {sorted(d.date() for d in off)}")
    by_day = {d: g for d, g in tr.groupby("date")}
    qty, cost, ep_id, cur_ep, sold_in_ep = 0, 0.0, 0, np.nan, False
    rows = []
    for d in trading_days:
        qty_start = qty
        avg = cost / qty if qty else np.nan
        n_buy = n_sell = 0
        g = by_day.get(d)
        if g is not None:
            for t in g.itertuples():
                if t.side == "BUY":
                    qty += t.qty
                    cost += t.qty * t.price
                    n_buy += 1
                else:
                    if t.qty > qty + EPS:
                        raise ValueError(f"{code} {d.date()}: 보유수량보다 많이 매도함")
                    cost -= cost / qty * t.qty
                    qty -= t.qty
                    if qty <= EPS:
                        qty, cost = 0, 0.0
                    n_sell += 1
        first_buy = qty_start <= EPS and n_buy > 0
        if first_buy:
            ep_id += 1
            cur_ep, sold_in_ep = ep_id, False
        ep = cur_ep if (qty_start > EPS or first_buy) else np.nan
        holding = qty_start > EPS
        first_sell = holding and n_sell > 0 and not sold_in_ep
        pre_first_sell = holding and not sold_in_ep
        if first_sell:
            sold_in_ep = True
        rows.append((d, qty_start, avg, n_buy, n_sell, qty, ep, first_buy, holding and n_buy > 0,
                     first_sell, pre_first_sell))
        if qty <= EPS:
            cur_ep = np.nan
    return pd.DataFrame(rows, columns=["date", "qty_start", "avg_start", "n_buy", "n_sell", "qty_end", "ep",
                                       "first_buy", "add_buy", "first_sell", "pre_first_sell"]).set_index("date")


# ════════════════════════════════════════════════════════════════════
# 3. 지표 · 습관 정의
# ════════════════════════════════════════════════════════════════════
def add_indicators(prices: pd.DataFrame) -> pd.DataFrame:
    """각 값은 '그날 종가 기준'으로 확정되는 값"""
    th = SETTINGS.th
    df = prices.copy()
    c = df["close"]
    df["ret1"] = c.pct_change()
    df["ret5"] = c / c.shift(5) - 1
    df["ma5"] = c.rolling(5).mean()
    df["ma20"] = c.rolling(20).mean()
    above = df["ma5"] > df["ma20"]
    df["golden_cross"] = above & ~above.shift(1, fill_value=True)
    df["golden_recent"] = df["golden_cross"].rolling(th.golden_cross_window, min_periods=1).max().astype(bool)
    df["dead_state"] = df["ma5"] < df["ma20"]
    df["breakout"] = c > df["high"].shift(1).rolling(th.breakout_lookback).max()
    # ── 확장 지표
    df["ma60"] = c.rolling(th.long_ma).mean()
    df["aligned_up"] = (df["ma5"] > df["ma20"]) & (df["ma20"] > df["ma60"])      # 정배열
    df["aligned_down"] = (df["ma5"] < df["ma20"]) & (df["ma20"] < df["ma60"])    # 역배열
    df["body"] = c / df["open"] - 1                                               # 몸통 (시가→종가)
    below = df["ma5"] < df["ma20"]
    df["dead_cross"] = below & ~below.shift(1, fill_value=True)
    df["dead_recent"] = df["dead_cross"].rolling(th.golden_cross_window, min_periods=1).max().astype(bool)
    return df


def build_day_frame(prices: pd.DataFrame, timeline: pd.DataFrame) -> pd.DataFrame:
    """지표를 하루 밀어(prev_*) '그날 장 시작 시점에 알 수 있는 정보'로 만든 뒤 타임라인과 합친다."""
    ind = add_indicators(prices)
    cols = ["close", "ret1", "ret5", "golden_recent", "dead_state", "breakout",
            "aligned_up", "aligned_down", "body", "dead_recent"]
    prev = ind[cols].shift(1).add_prefix("prev_")
    for b in ["prev_golden_recent", "prev_dead_state", "prev_breakout", "prev_aligned_up",
              "prev_aligned_down", "prev_dead_recent"]:
        prev[b] = prev[b].astype("boolean").fillna(False).astype(bool)
    df = timeline.join(prev, how="left")
    df["holding"] = df["qty_start"] > EPS
    df["unrealized"] = df["prev_close"] / df["avg_start"] - 1        # 평단 기준 평가손익률
    # 지표가 다 채워진 날만 판정에 쓴다 (60일 신고가·60일선 계산에 필요한 기간)
    df["valid"] = np.arange(len(df)) > max(SETTINGS.th.breakout_lookback, SETTINGS.th.long_ma)
    return df


@dataclass(frozen=True)
class Habit:
    id: str
    name: str
    side: str                                          # "buy" | "sell"
    tail: str                                          # "greater" | "less"
    desc: str
    event: str                                         # 이벤트 컬럼: first_buy / add_buy / first_sell
    baseline: str                                      # "pooled" | "lookback" | "episode"
    candidate: Callable[[pd.DataFrame], pd.Series]     # 기준선을 구하는 날
    condition: Callable[[pd.DataFrame], pd.Series]


def _valid(d):
    return d["valid"]


def _holding(d):
    return d["valid"] & d["holding"] & d["unrealized"].notna()


def _sell_window(d):
    # 매도 습관: 매수~첫 매도 사이 보유일
    return _holding(d) & d["pre_first_sell"]


def _sell_window_loss(d):
    # '안 파는 습관'은 손실 구간 안에서만 비교 (수익 구간에서 자주 파는 사람이 손실 구간에서 덜 파는 것처럼 보이는 교란 방지)
    return _sell_window(d) & (d["unrealized"] < 0)


def _sell_window_not_deep(d):
    # 조급한 익절도 깊은 손실 구간은 뺀다 (손절 못 하는 사람의 교란 방지)
    return _sell_window(d) & (d["unrealized"] > SETTINGS.th.deep_loss)


def _make_habits() -> list[Habit]:
    th = SETTINGS.th
    bb = SETTINGS.stat.buy_baseline                    # 매수 습관(첫 매수) 기준선 방식
    return [
        Habit("B1", "추격매수", "buy", "greater", f"전일 +{th.chase_daily_jump:.0%} 이상 급등한 다음 날 매수",
              "first_buy", bb, _valid, lambda d: d["prev_ret1"] >= th.chase_daily_jump),
        Habit("B2", "떨어지는 칼날 잡기", "buy", "greater", f"직전 5일 {th.knife_5d_drop:.0%} 이하 급락 중 매수",
              "first_buy", bb, _valid, lambda d: d["prev_ret5"] <= th.knife_5d_drop),
        Habit("B3", "물타기", "buy", "greater", f"보유 종목이 평단 대비 {th.avg_down_loss:.0%} 이하일 때 추가 매수",
              "add_buy", "pooled", _holding, lambda d: d["unrealized"] <= th.avg_down_loss),
        Habit("B4", "골든크로스 매수", "buy", "greater",
              f"5일선이 20일선을 상향 돌파한 지 {th.golden_cross_window}일 이내에 매수",
              "first_buy", bb, _valid, lambda d: d["prev_golden_recent"]),
        Habit("B5", "신고가 돌파 매수", "buy", "greater", f"전일 종가가 직전 {th.breakout_lookback}거래일(약 3개월) 최고가를 넘었을 때 매수",
              "first_buy", bb, _valid, lambda d: d["prev_breakout"]),
        Habit("S1", "조급한 익절", "sell", "greater",
              f"깊은 손실이 아닐 때, 수익 {th.early_profit_low:.0%}~+{th.early_profit_high:.0%} 구간에서 유독 자주 첫 매도",
              "first_sell", "pooled", _sell_window_not_deep,
              lambda d: (d["unrealized"] >= th.early_profit_low) & (d["unrealized"] < th.early_profit_high)),
        Habit("S2", "손절 지연", "sell", "less", f"손실 중일 때, {th.deep_loss:.0%} 이하로 깊게 물리면 유독 안 팜",
              "first_sell", "pooled", _sell_window_loss, lambda d: d["unrealized"] <= th.deep_loss),
        Habit("S3", "데드크로스 버티기", "sell", "less", "손실 중일 때, 5일선이 20일선 아래(데드크로스 상태)면 유독 안 팜",
              "first_sell", "pooled", _sell_window_loss, lambda d: d["prev_dead_state"]),
        # ── 이평선 배열 · 장대봉 · 데드크로스 직후 매도 (2026-12-03 추가)
        Habit("B6", "정배열 매수", "buy", "greater", f"5일 > 20일 > {th.long_ma}일선 정배열일 때 매수",
              "first_buy", bb, _valid, lambda d: d["prev_aligned_up"]),
        Habit("B7", "역배열 매수", "buy", "greater", f"5일 < 20일 < {th.long_ma}일선 역배열일 때 매수",
              "first_buy", bb, _valid, lambda d: d["prev_aligned_down"]),
        Habit("B8", "장대양봉 직후 매수", "buy", "greater", f"전일 몸통(시가→종가) +{th.long_body:.0%} 이상 장대양봉 다음 날 매수",
              "first_buy", bb, _valid, lambda d: d["prev_body"] >= th.long_body),
        Habit("B9", "장대음봉 직후 매수", "buy", "greater", f"전일 몸통(시가→종가) -{th.long_body:.0%} 이하 장대음봉 다음 날 매수",
              "first_buy", bb, _valid, lambda d: d["prev_body"] <= -th.long_body),
        Habit("S4", "장대양봉 직후 매도", "sell", "greater", f"보유 중 전일 장대양봉(몸통 +{th.long_body:.0%} 이상)이면 유독 자주 첫 매도",
              "first_sell", "pooled", _sell_window, lambda d: d["prev_body"] >= th.long_body),
        Habit("S5", "장대음봉 직후 매도", "sell", "greater", f"보유 중 전일 장대음봉(몸통 -{th.long_body:.0%} 이하)이면 유독 자주 첫 매도",
              "first_sell", "pooled", _sell_window, lambda d: d["prev_body"] <= -th.long_body),
        Habit("S6", "데드크로스 직후 매도", "sell", "greater", f"5일선이 20일선을 하향 돌파한 지 {th.golden_cross_window}일 이내에 첫 매도",
              "first_sell", "pooled", _sell_window, lambda d: d["prev_dead_recent"]),
    ]


HABITS: list[Habit] = _make_habits()
HABIT_BY_ID = {h.id: h for h in HABITS}


# ════════════════════════════════════════════════════════════════════
# 4. 판정
# ════════════════════════════════════════════════════════════════════
VERDICT_YES, VERDICT_NO, VERDICT_HOLD = "습관", "아님", "보류"


def build_frames(trades: pd.DataFrame, prices_by_code: dict[str, pd.DataFrame],
                 start=None, end=None) -> dict[str, pd.DataFrame]:
    """종목별 일자 프레임. 전체 시세 구간을 유지하고, 분석 기간은 in_period 로 표시한다."""
    tr = normalize_trades(trades)
    start = pd.to_datetime(start) if start is not None else tr["date"].min()
    end = pd.to_datetime(end) if end is not None else tr["date"].max()
    frames = {}
    for code in tr["code"].unique():
        if code not in prices_by_code:
            raise KeyError(f"{code} 시세가 없습니다. 먼저 다운로드하세요.")
        px = prices_by_code[code]
        df = build_day_frame(px, position_timeline(tr, px.index, code))
        df["in_period"] = (df.index >= start) & (df.index <= end)
        frames[code] = df
    return frames


def _masks(h: Habit, df: pd.DataFrame):
    cand = h.candidate(df).fillna(False).astype(bool)
    cond = h.condition(df).fillna(False).astype(bool)
    ev = df[h.event].astype(bool) & cand & df["in_period"]
    return cand, cond, ev


def event_baselines(h: Habit, df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """이벤트별 (기준선 p_i, 조건에 걸렸는지)"""
    cand, cond, ev = _masks(h, df)
    if not ev.any():
        return pd.Series(dtype=float), pd.Series(dtype=bool)
    th = SETTINGS.th
    if h.baseline == "lookback":
        # (예전 매수 기준선) 매수일 이전 250거래일(당일 포함) 중 조건에 걸린 날의 비율
        c = cond.astype(float).where(cand)
        base = c.rolling(th.buy_baseline_window, min_periods=th.buy_baseline_min).mean()
    elif h.baseline == "episode":
        # 같은 포지션을 보유한 날들 중 이벤트일까지의 비율
        c = cond.astype(float).where(cand)
        base = c.groupby(df["ep"]).transform(lambda s: s.expanding().mean())
    else:
        # 분석 기간 안의 후보일들을 종목 단위로 모은 비율
        #   매수 습관: 그 종목의 거래일 전체 / 물타기: 보유일 전체 / 매도 습관: 매수~첫 매도 사이 보유일
        pool = cand & df["in_period"]
        base = pd.Series(cond[pool].mean() if pool.any() else np.nan, index=df.index)
    p = base[ev].dropna()
    return p, cond[p.index]


def evaluate_habit(h: Habit, frames: dict[str, pd.DataFrame]) -> dict:
    ps, hits = [], []
    for df in frames.values():
        p, hit = event_baselines(h, df)
        ps.extend(p.tolist())
        hits.extend(hit.tolist())
    n, k = len(ps), int(np.sum(hits))
    expected = float(np.sum(ps))
    return {"id": h.id, "name": h.name, "side": h.side, "tail": h.tail, "desc": h.desc,
            "n": n, "k": k, "obs_rate": k / n if n else np.nan,
            "base_rate": expected / n if n else np.nan, "expected": expected,
            "lift": k / expected if expected > 0 else np.nan,
            "odds_ratio": odds_ratio(k / n, expected / n) if n else np.nan,
            "p_value": tail_pvalue(ps, k, h.tail) if n else np.nan}


def odds_ratio(obs: float, base: float) -> float:
    """오즈비 = (관측 비율의 오즈) ÷ (기준선의 오즈). 오즈 = p / (1-p)"""
    if not (0 < base < 1):
        return np.nan
    if obs >= 1:
        return np.inf
    return (obs / (1 - obs)) / (base / (1 - base))


def judge(row: dict, n_tests: int) -> str:
    s = SETTINGS.stat
    if row["n"] < s.min_events or not np.isfinite(row["lift"]):
        return VERDICT_HOLD
    significant = row["p_value"] < s.alpha / n_tests
    orr = row.get("odds_ratio", np.nan)
    if row["tail"] == "greater":
        big = row["lift"] >= s.min_lift or orr >= s.min_odds_ratio          # NaN과의 비교는 False
    else:
        big = row["lift"] <= 1 / s.min_lift or orr <= 1 / s.min_odds_ratio
    return VERDICT_YES if (significant and big) else VERDICT_NO


def analyze(trades: pd.DataFrame, prices_by_code: dict[str, pd.DataFrame],
            start=None, end=None, habits: list[Habit] | None = None) -> pd.DataFrame:
    """습관별 판정표: n, k, 기준선, 관측 비율, lift, p값, 판정"""
    habits = habits or HABITS
    frames = build_frames(trades, prices_by_code, start, end)
    rows = [evaluate_habit(h, frames) for h in habits]
    for r in rows:
        r["verdict"] = judge(r, n_tests=len(habits))
    return pd.DataFrame(rows).set_index("id")


def describe(result: pd.DataFrame) -> list[str]:
    lines = []
    for _, r in result.iterrows():
        if r["verdict"] == VERDICT_HOLD:
            lines.append(f"[보류] {r['name']}: 해당 거래가 {r['n']}건뿐이라 판단하기 어려워요.")
        elif r["verdict"] == VERDICT_YES:
            tail = (f"{r['obs_rate']:.0%}로 {r['lift']:.1f}배 높아요" if r["tail"] == "greater"
                    else f"{r['obs_rate']:.0%}에 그쳐요")
            lines.append(f"[습관] {r['name']}: {r['desc']}. 우연이라면 {r['base_rate']:.0%}였을 비율이 "
                         f"{tail} (p={r['p_value']:.4f}).")
    return lines or ["뚜렷한 습관이 발견되지 않았어요."]


# ════════════════════════════════════════════════════════════════════
# 5. 습관별 성과 — "그 습관이 실제로 돈이 됐나?"
#    매수 습관: 습관 매수 vs 같은 종류의 다른 매수, N거래일 뒤 수익률
#    조급한 익절: 그 구간의 첫 매도 vs 다른 첫 매도, 판 뒤 N거래일 주가 변화 (+면 놓친 수익)
#    안 파는 습관: 조건에 처음 걸린 날 팔았을 때 대비, 실제 첫 매도 가격 차이
# ════════════════════════════════════════════════════════════════════
def _day_prices(trades: pd.DataFrame) -> pd.Series:
    tr = normalize_trades(trades)
    g = tr.groupby(["code", "date", "side"])
    return g["amount"].sum() / g["qty"].sum()


def _forward(px: pd.DataFrame, day, price, horizon) -> float:
    i = px.index.get_loc(day)
    return px["close"].iloc[i + horizon] / price - 1 if i + horizon < len(px) else np.nan


def habit_events(h: Habit, frames: dict, trades: pd.DataFrame, prices_by_code: dict,
                 horizon: int | None = None) -> list[dict]:
    """습관 사례 목록 (화면·성과용). 안 파는 습관은 {date: 조건 첫날, end: 첫 매도일}"""
    horizon = horizon or SETTINGS.perf.horizon
    dpx = _day_prices(trades)
    out = []
    for code, df in frames.items():
        cand, cond, ev = _masks(h, df)
        px = prices_by_code[code]
        if h.tail == "less":
            hitmask = cond & cand & df["in_period"]
            for ep, g in df[hitmask].groupby("ep"):
                d0 = g.index[0]
                sells = df[(df["ep"] == ep) & df["first_sell"] & (df.index >= d0)]
                if sells.empty:
                    continue
                d1 = sells.index[0]
                sp = dpx[(code, d1, "SELL")]
                p0 = df.at[d0, "prev_close"]
                out.append({"code": code, "date": d0.strftime("%Y-%m-%d"), "end": d1.strftime("%Y-%m-%d"),
                            "px": round(float(p0)), "ret": float(sp / p0 - 1),
                            "days": int(df.index.get_loc(d1) - df.index.get_loc(d0)), "habit": True})
            continue
        side = "BUY" if h.side == "buy" else "SELL"
        for d in df.index[ev]:
            p = dpx.get((code, d, side))
            if p is None:
                continue
            out.append({"code": code, "date": d.strftime("%Y-%m-%d"), "px": round(float(p)),
                        "ret": _forward(px, d, p, horizon), "habit": bool(cond.at[d])})
    return sorted(out, key=lambda e: e["date"])


def habit_performance(trades: pd.DataFrame, prices_by_code: dict[str, pd.DataFrame],
                      start=None, end=None, horizon: int | None = None) -> pd.DataFrame:
    horizon = horizon or SETTINGS.perf.horizon
    frames = build_frames(trades, prices_by_code, start, end)
    rows = []
    for h in HABITS:
        ev = habit_events(h, frames, trades, prices_by_code, horizon)
        row = {"id": h.id, "name": h.name, "side": h.side, "kind": "hold" if h.tail == "less" else "forward"}
        if h.tail == "less":
            row.update(n_habit=len(ev), ret_habit=np.mean([e["ret"] for e in ev]) if ev else np.nan,
                       days_waited=np.mean([e["days"] for e in ev]) if ev else np.nan)
        else:
            hab = [e["ret"] for e in ev if e["habit"] and np.isfinite(e["ret"])]
            oth = [e["ret"] for e in ev if not e["habit"] and np.isfinite(e["ret"])]
            row.update(n_habit=len(hab), ret_habit=np.mean(hab) if hab else np.nan,
                       n_other=len(oth), ret_other=np.mean(oth) if oth else np.nan)
        rows.append(row)
    return pd.DataFrame(rows).set_index("id")


def describe_performance(perf: pd.DataFrame, verdicts: pd.Series | None = None,
                         horizon: int | None = None, min_n: int = 5) -> list[str]:
    horizon = horizon or SETTINGS.perf.horizon
    lines = []
    for hid, r in perf.iterrows():
        if r["n_habit"] < min_n:
            continue
        star = "★ " if verdicts is not None and verdicts.get(hid) == VERDICT_YES else "  "
        if r["kind"] == "hold":
            lines.append(f"{star}{r['name']}: 조건에 걸린 뒤 버틴 {int(r['n_habit'])}번, 그날 팔았을 때보다 "
                         f"평균 {r['ret_habit']:+.1%} ({r['days_waited']:.0f}거래일 더 보유)")
        elif r["side"] == "buy":
            lines.append(f"{star}{r['name']} {int(r['n_habit'])}번의 {horizon}일 뒤 평균 수익률 {r['ret_habit']:+.1%}, "
                         f"다른 매수 {int(r['n_other'])}번은 {r['ret_other']:+.1%}")
        else:
            lines.append(f"{star}{r['name']} {int(r['n_habit'])}번, 판 뒤 {horizon}일 동안 주가 {r['ret_habit']:+.1%} "
                         f"(다른 매도 {int(r['n_other'])}번은 {r['ret_other']:+.1%})")
    return lines


# ════════════════════════════════════════════════════════════════════
# 6. 시세 (pykrx) — data/prices/{종목코드}.csv 캐시 (비슷한 차트 추천도 같은 캐시를 쓰도록 형식 고정)
# ════════════════════════════════════════════════════════════════════
COLUMNS = ["open", "high", "low", "close", "volume"]
_PYKRX_RENAME = {"시가": "open", "고가": "high", "저가": "low", "종가": "close", "거래량": "volume"}
KRX_LOGIN_HELP = """KRX 로그인 정보가 없습니다. data.krx.co.kr 회원가입 후 PowerShell에서:
    $env:KRX_ID = "아이디"
    $env:KRX_PW = "비밀번호"
를 입력하고 같은 창에서 다시 실행하세요. (이 설정은 지금 창에서만 유지됩니다)"""


def krx_login_ready() -> bool:
    return bool(os.getenv("KRX_ID")) and bool(os.getenv("KRX_PW"))


def get_universe(base_date: str | None = None, top_n: int | None = None) -> pd.DataFrame:
    """코스피200 구성종목 중 시가총액 상위 top_n개 (code, name, market_cap)"""
    from pykrx import stock
    top_n = top_n or SETTINGS.universe.top_n
    base_date = base_date or stock.get_nearest_business_day_in_a_week()
    try:
        members = stock.get_index_portfolio_deposit_file(SETTINGS.universe.index_code, base_date)
        caps = stock.get_market_cap(base_date, market="KOSPI")
    except Exception as e:
        raise RuntimeError(f"KRX 유니버스 조회 실패 (기준일 {base_date}): {type(e).__name__}: {e}") from e
    if len(members) == 0 or caps.empty:
        raise RuntimeError(f"KRX가 빈 데이터를 돌려줬습니다 (기준일 {base_date}). 로그인 또는 휴장일을 확인하세요.")
    caps = caps.loc[caps.index.intersection(members), ["시가총액"]].sort_values("시가총액", ascending=False).head(top_n)
    out = pd.DataFrame({"code": caps.index, "name": [stock.get_market_ticker_name(c) for c in caps.index],
                        "market_cap": caps["시가총액"].values})
    out.attrs["base_date"] = base_date
    return out


def save_universe(df: pd.DataFrame, path: Path | None = None) -> Path:
    path = path or DATA_DIR / "universe.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def load_universe(path: Path | None = None) -> pd.DataFrame:
    return pd.read_csv(path or DATA_DIR / "universe.csv", dtype={"code": str})


def download_prices(code: str, start: str, end: str, adjusted: bool = True) -> pd.DataFrame:
    """pykrx 일봉. 기본은 수정주가(액면분할 등이 반영돼야 차트가 끊기지 않는다).
    adjusted=False 는 원주가(그날 실제 체결 가격대) — 거래원장 환산 비율을 구할 때만 쓴다."""
    from pykrx import stock
    raw = stock.get_market_ohlcv(start, end, code, adjusted=adjusted)
    df = raw.rename(columns=_PYKRX_RENAME)[COLUMNS].copy()
    df.index = pd.to_datetime(df.index)
    df.index.name = "date"
    return df[df["volume"] > 0].astype({"volume": "int64"})


def cache_path(code: str, raw: bool = False) -> Path:
    return (RAW_PRICE_DIR if raw else PRICE_DIR) / f"{code}.csv"


def save_prices(code: str, df: pd.DataFrame, raw: bool = False) -> None:
    path = cache_path(code, raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path)


def load_prices(code: str, raw: bool = False) -> pd.DataFrame:
    return pd.read_csv(cache_path(code, raw), index_col="date", parse_dates=True)[COLUMNS]


def load_all(codes, raw: bool = False) -> dict[str, pd.DataFrame]:
    return {c: load_prices(c, raw) for c in codes if cache_path(c, raw).exists()}


def download_universe(universe: pd.DataFrame, start: str, end: str, sleep: float = 0.5,
                      refresh: bool = False, raw: bool = False) -> list[str]:
    """목록의 종목을 받아 캐시. 이미 받은 종목은 건너뛴다. raw=True 면 원주가. 반환: 실패한 종목코드"""
    failed = []
    for row in universe.itertuples():
        if not refresh and cache_path(row.code, raw).exists():
            print(f"  - {row.code} {row.name} (캐시 있음, 건너뜀)")
            continue
        try:
            df = download_prices(row.code, start, end, adjusted=not raw)
            if df.empty:
                raise RuntimeError("빈 데이터")
            save_prices(row.code, df, raw)
            print(f"  ✓ {row.code} {row.name} ({len(df)}일)")
        except Exception as e:
            print(f"  ✗ {row.code} {row.name}: {type(e).__name__}: {e}")
            failed.append(row.code)
        time.sleep(sleep)
    return failed


# ════════════════════════════════════════════════════════════════════
# 7. 거래원장(엑셀) → 분석기 입력, 결제일·수정주가 보정
#    원장: 거래일자 | 종목명 | 매수/매도 | 수량 | 단가 | 거래금액 | 정산금액
# ════════════════════════════════════════════════════════════════════
NAME_CODE_CSV = DATA_DIR / "name_code.csv"


def name_to_code_map() -> dict[str, str]:
    """data/universe.csv + data/name_code.csv (키움 종목 마스터에서 정확한 이름으로 확인한 코드)"""
    m = {}
    for path in [DATA_DIR / "universe.csv", NAME_CODE_CSV]:
        if path.exists():
            df = pd.read_csv(path, dtype={"code": str})
            m.update({str(n).strip(): str(c).zfill(6) for n, c in zip(df["name"], df["code"])})
    return m


def read_ledger(path, sheet=0, strict: bool = True) -> pd.DataFrame:
    """
    헤더 위치와 상관없이 '거래일자' 줄을 찾아 읽는다. 시각이 없으므로 같은 날은 매수→매도 순.
    strict=False 면 코드를 모르는 종목은 code 를 빈칸으로 두고 돌려준다 (resolve_codes 로 채움).
    """
    raw = pd.read_excel(path, sheet_name=sheet, header=None)
    hdr = next(i for i, row in raw.iterrows() if "거래일자" in row.astype(str).str.strip().tolist())
    df = pd.read_excel(path, sheet_name=sheet, header=hdr)
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(subset=["종목명", "매수/매도"])
    df = df[df["매수/매도"].astype(str).str.strip().isin(["매수", "매도"])]
    names = df["종목명"].astype(str).str.strip()
    mapping = name_to_code_map()
    unknown = sorted(set(names) - set(mapping))
    if unknown and strict:
        raise KeyError(f"종목코드를 모르는 종목: {unknown} → {NAME_CODE_CSV} 에 name,code 를 추가하세요.")
    qty = df["수량"].astype(float)          # 소수점 거래(예: 0.56주)가 있는 원장도 있음 → 정수로 자르지 않는다
    amount = df["거래금액"].astype(float)
    price = df["단가"].astype(float) if "단가" in df else amount / qty
    out = pd.DataFrame({
        "code": names.map(mapping), "name": names,
        "datetime": pd.to_datetime(df["거래일자"]).dt.normalize() + pd.Timedelta(hours=10),
        "side": df["매수/매도"].astype(str).str.strip(), "qty": qty, "price": price, "amount": amount,
    })
    out["_o"] = (out["side"] == "매도").astype(int)
    return out.sort_values(["datetime", "_o"]).drop(columns="_o").reset_index(drop=True)


def resolve_codes(names_first_date: dict[str, pd.Timestamp]) -> tuple[dict[str, str], list[str]]:
    """
    모르는 종목명 → 종목코드 (pykrx, KRX 로그인 필요).
      1) 현재 상장 목록에서 이름이 정확히 같은 종목
      2) 없으면 그 종목을 처음 거래한 날의 상장 목록 (사명변경·상장폐지 종목용)
    이름이 정확히 같을 때만 매칭한다 (비슷한 이름으로 추측하지 않음). 반환: (찾은 것, 못 찾은 것)
    """
    from pykrx import stock

    def listing(date: str) -> dict[str, str]:
        m = {}
        for mk in ["KOSPI", "KOSDAQ", "KONEX"]:
            for t in stock.get_market_ticker_list(date, market=mk):
                m.setdefault(stock.get_market_ticker_name(t).strip(), t)
        return m

    found, cache = {}, {}
    today = stock.get_nearest_business_day_in_a_week()
    cache[today] = listing(today)
    for name, d in names_first_date.items():
        if name in cache[today]:
            found[name] = cache[today][name]
            continue
        day = stock.get_nearest_business_day_in_a_week(pd.Timestamp(d).strftime("%Y%m%d"))
        if day not in cache:
            cache[day] = listing(day)
        if name in cache[day]:
            found[name] = cache[day][name]
    return found, sorted(set(names_first_date) - set(found))


def save_name_codes(found: dict[str, str]) -> None:
    old = pd.read_csv(NAME_CODE_CSV, dtype={"code": str}) if NAME_CODE_CSV.exists() else pd.DataFrame(columns=["name", "code"])
    new = pd.DataFrame({"name": list(found), "code": list(found.values())})
    pd.concat([old, new]).drop_duplicates("name", keep="first").to_csv(NAME_CODE_CSV, index=False, encoding="utf-8-sig")


DUST_TOL = 0.01      # 매도 뒤 남거나 모자란 수량이 보유량의 1% 미만이면 환산 반올림 찌꺼기로 보고 딱 맞춘다


def drop_unmatched_sells(trades: pd.DataFrame, dust_tol: float = DUST_TOL) -> tuple[pd.DataFrame, list[str]]:
    """
    원장 시작 전에 산 주식을 판 경우처럼, 보유 수량을 넘는 매도는 넘는 만큼 뺀다.
    매수가를 모르면 손익을 계산할 수 없어 매도 습관 판정에 쓸 수 없기 때문이다.

    수정주가 환산은 날마다 비율이 소수점 넷째 자리에서 조금씩 달라(1.5000 vs 1.4998),
    다 팔았는데 0.0001주가 남거나 넘친다. 이런 찌꺼기를 그대로 두면 포지션이 닫히지 않아
    다음 매수가 '추가매수'로 세지고 보유일이 끝없이 이어진다. 그래서 남거나 모자란 양이
    보유량의 dust_tol 미만이면 매도 수량을 보유량에 맞춰 포지션을 닫는다 (병합 때 단주 현금 정산도 여기에 해당).
    """
    out, logs, hold = [], [], {}
    for t in trades.itertuples(index=False):
        row = t._asdict()
        h = hold.get(t.code, 0)
        if t.qty <= EPS:
            continue
        if t.side == "매도" or t.side == "SELL":
            if h > EPS and abs(t.qty - h) > EPS and abs(t.qty - h) < dust_tol * h:
                row["qty"] = h                                  # 찌꺼기: 전량 매도로 맞춤 (금액은 원장 그대로)
                amt = row.get("amount", t.price * t.qty)
                row["price"] = amt / h
            elif t.qty > h + EPS:
                logs.append(f"{pd.Timestamp(t.datetime).date()} {t.name} 매도 {t.qty:g}주 중 {t.qty - h:g}주: 산 기록 없음 → 제외")
                if h <= EPS:
                    continue
                row["qty"] = h
                row["amount"] = t.price * h
            hold[t.code] = max(h - row["qty"], 0.0)
        else:
            hold[t.code] = h + t.qty
        out.append(row)
    return pd.DataFrame(out, columns=trades.columns).reset_index(drop=True), logs


def _in_range(px: pd.DataFrame, i: int, price: float, tol: float = 0.005) -> bool:
    return px["low"].iloc[i] * (1 - tol) <= price <= px["high"].iloc[i] * (1 + tol)


def check_ledger(trades: pd.DataFrame, prices_by_code: dict) -> list[str]:
    """거래단가가 그날 저가~고가 밖이면 경고 (결제일 날짜, 수정주가 차이를 잡아냄)"""
    warns = []
    for t in trades.itertuples():
        px = prices_by_code.get(t.code)
        if px is None:
            continue
        d = pd.Timestamp(t.datetime).normalize()
        if d not in px.index:
            warns.append(f"{d.date()} {t.name}: 그날 시세 없음 (휴장일?)")
            continue
        lo, hi = px.at[d, "low"], px.at[d, "high"]
        if not (lo * 0.995 <= t.price <= hi * 1.005):
            warns.append(f"{d.date()} {t.name} {t.side} {t.price:,.0f}원: 그날 범위 {lo:,.0f}~{hi:,.0f}원 밖")
    return warns


def detect_date_shift(trades: pd.DataFrame, prices_by_code: dict, max_shift: int = 3,
                      min_rate: float = 0.8, min_gap: float = 0.1) -> tuple[int | None, dict]:
    """
    원장 날짜를 0~max_shift 거래일 앞으로 당겨 보며 가격이 그날 범위에 드는 비율을 센다.
    - 원장 전체에 하나의 이동값만 고른다 (거래마다 고르면 아무 날짜나 끼워 맞추게 됨).
    - 1등 ≥ min_rate 이고 2등보다 min_gap 이상 높을 때만 확정, 아니면 None.
    - 어느 날짜로 옮겨도 30% 넘게 어긋나는 거래(액면분할 등)는 투표에서 뺀다.
    결제일 원장이면 보통 2 (국내 주식 T+2 결제).
    """
    voters = []
    for t in trades.itertuples():
        px = prices_by_code.get(t.code)
        if px is None:
            continue
        i0 = px.index.searchsorted(pd.Timestamp(t.datetime).normalize())
        ok = any(0 <= i0 - k < len(px) and
                 0.7 <= t.price / ((px["low"].iloc[i0 - k] + px["high"].iloc[i0 - k]) / 2) <= 1.3
                 for k in range(max_shift + 1))
        if ok:
            voters.append((t, px, i0))
    rates = {}
    for k in range(max_shift + 1):
        hits = [_in_range(px, i0 - k, t.price) for t, px, i0 in voters if 0 <= i0 - k < len(px)]
        rates[k] = float(np.mean(hits)) if hits else 0.0
    ranked = sorted(rates.items(), key=lambda x: -x[1])
    best, second = ranked[0], ranked[1]
    return (best[0] if best[1] >= min_rate and best[1] - second[1] >= min_gap else None), rates


def apply_date_shift(trades: pd.DataFrame, prices_by_code: dict, k: int) -> pd.DataFrame:
    """그 종목의 실제 거래일 기준으로 k거래일 앞으로 (주말·연휴 자동 반영)"""
    if not k:
        return trades
    out = trades.copy()
    new = []
    for t in out.itertuples():
        idx = prices_by_code[t.code].index
        new.append(idx[max(idx.searchsorted(pd.Timestamp(t.datetime).normalize()) - k, 0)] + pd.Timedelta(hours=10))
    out["datetime"] = new
    out["_o"] = (out["side"] == "매도").astype(int)
    return out.sort_values(["datetime", "_o"]).drop(columns="_o").reset_index(drop=True)


def adjust_with_raw_prices(trades: pd.DataFrame, prices_by_code: dict,
                           raw_prices_by_code: dict) -> tuple[pd.DataFrame, list[str], set]:
    """
    원주가가 있는 종목은 날짜별 정확한 비율(원주가 종가 ÷ 수정주가 종가)로 환산한다.
    액면분할·병합뿐 아니라 무상·유상증자, 합병, 분할로 생긴 1.17배 같은 비율도 맞춘다.
    반환: (환산된 체결 내역, 로그, 정확히 처리한 행 인덱스 — 원주가가 없는 날·종목은 빠짐)
    """
    out = trades.copy()
    out["price"] = out["price"].astype(float)
    out["qty"] = out["qty"].astype(float)
    factors, logs = {}, []
    for code, raw in raw_prices_by_code.items():
        adj = prices_by_code.get(code)
        if adj is None:
            continue
        f = (raw["close"] / adj["close"]).replace([np.inf, -np.inf], np.nan).dropna()
        if not f.empty:
            factors[code] = f
    done = set()
    for i, t in enumerate(out.itertuples()):
        f_series = factors.get(t.code)
        if f_series is None:
            continue
        d = pd.Timestamp(t.datetime).normalize()
        if d not in f_series.index:
            continue
        done.add(t.Index)
        f = float(f_series.at[d])
        if abs(f - 1) < 0.002:                       # 수정주가 반올림 오차 수준이면 그대로
            continue
        out.iat[i, out.columns.get_loc("price")] = t.price / f
        out.iat[i, out.columns.get_loc("qty")] = t.qty * f
        logs.append(f"{d.date()} {t.name} {t.side}: {t.price:,.0f}원×{t.qty:g}주 → "
                    f"{t.price / f:,.0f}원×{t.qty * f:.4g}주 (원주가÷수정주가 {f:.4f})")
    return out, logs, done


def adjust_to_adjusted_prices(trades: pd.DataFrame, prices_by_code: dict,
                              lo: float = 0.67, hi: float = 1.5) -> tuple[pd.DataFrame, list[str]]:
    """
    체결가 ÷ 그날 중간가격이 크게 어긋나면(액면분할 등) 수정주가 기준으로 환산.
    비율은 정수 분할 비율로 맞추고(5.05→5), 가격÷비율·수량×비율 → 금액·수익률은 그대로.
    거래마다 판단하므로 보유 중 분할이 있어도 분할 전 거래만 환산된다.
    """
    out = trades.copy()
    out["price"] = out["price"].astype(float)
    out["qty"] = out["qty"].astype(float)
    logs = []
    for i, t in enumerate(out.itertuples()):
        px = prices_by_code.get(t.code)
        d = pd.Timestamp(t.datetime).normalize()
        if px is None or d not in px.index:
            continue
        r = t.price / ((px.at[d, "low"] + px.at[d, "high"]) / 2)
        if lo <= r <= hi:
            continue
        f = round(r) if r > 1 else 1 / round(1 / r)
        if f in (0, 1):
            continue
        out.iat[i, out.columns.get_loc("price")] = t.price / f
        out.iat[i, out.columns.get_loc("qty")] = t.qty * f      # 병합(f<1)이면 소수 수량 — 금액·수익률은 그대로
        logs.append(f"{d.date()} {t.name} {t.side}: {t.price:,.0f}원×{t.qty:g}주 → "
                    f"{t.price / f:,.0f}원×{t.qty * f:g}주 (비율 {r:.2f} → {f:g})")
    return out, logs


def prepare_ledger(path, prices_by_code: dict, sheet=0, date_shift: int | None = None,
                   adjust: bool = True, trades: pd.DataFrame | None = None,
                   raw_prices_by_code: dict | None = None) -> tuple[pd.DataFrame, dict]:
    """
    원장 → 분석용 체결 내역.
      시세 없는 종목 제외 → 날짜 판별·보정(결제일→체결일) → 수정주가 환산 → 산 기록 없는 매도 제외
    raw_prices_by_code(원주가)가 있으면
      - 날짜 판별을 원주가로 한다 (원장 가격은 원주가라서 증자·합병 종목도 정확히 맞음)
      - 환산을 날짜별 정확한 비율로 한다. 원주가가 없는 종목만 예전 방식(정수 분할 비율 추정)
    반환: (보정된 체결 내역, 보정 정보)
    """
    raw_prices_by_code = {c: r for c, r in (raw_prices_by_code or {}).items() if c in prices_by_code}
    match_prices = {**prices_by_code, **raw_prices_by_code}       # 원장 가격과 비교할 시세 (원주가 우선)
    tr = read_ledger(path, sheet) if trades is None else trades.copy()
    info = {"no_price": sorted(set(tr.loc[~tr["code"].isin(list(prices_by_code)), "name"]))}
    tr = tr[tr["code"].isin(list(prices_by_code))].reset_index(drop=True)
    if date_shift is None:
        date_shift, info["date_rates"] = detect_date_shift(tr, match_prices)
        if date_shift is None:
            raise ValueError(f"날짜 종류(체결일/결제일)를 판별할 수 없습니다: {info['date_rates']}")
    info["date_shift"] = date_shift
    tr = apply_date_shift(tr, match_prices, date_shift)
    info["adjust_logs"], info["exact_codes"] = [], []
    if adjust:
        tr, exact_logs, exact_rows = adjust_with_raw_prices(tr, prices_by_code, raw_prices_by_code)
        is_exact = tr.index.isin(list(exact_rows))
        rest_adj, guess_logs = adjust_to_adjusted_prices(tr[~is_exact], prices_by_code)
        tr = pd.concat([tr[is_exact], rest_adj]).sort_index()
        info["adjust_logs"] = exact_logs + [l + " [원주가 없음: 추정]" for l in guess_logs]
        info["exact_codes"] = sorted(set(tr.loc[is_exact, "code"]) - set(tr.loc[~is_exact, "code"]))
    tr, info["unmatched_logs"] = drop_unmatched_sells(tr)
    return tr, info
