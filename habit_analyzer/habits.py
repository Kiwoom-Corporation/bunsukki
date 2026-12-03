"""
지표 계산 + 습관 규칙 정의.

모든 습관은 같은 틀로 정의된다:
    후보일(candidate) : 그 행동을 '할 수도 있었던' 날
    조건(condition)   : 차트가 특정 상태인 날
    이벤트(event)     : 실제로 행동(매수/매도)한 날
    기준선 = 후보일 중 조건일의 비율, 관측 = 이벤트 중 조건일에 일어난 비율

미래 참조 방지: 조건은 전부 '전일 종가까지'의 정보(prev_*)로만 계산한다.
  - 매수 습관: 후보일 = 시뮬레이션 기간의 모든 거래일 → 매수 시점 이전 차트만 봄
  - 매도 습관: 후보일 = 보유 중인 날(매수 다음 날 ~ 매도일) → 매수~매도 구간 차트만 봄
    (단, 20일 이평 같은 지표값 자체는 매수 이전 데이터로 계산됨 — 판정 대상 구간만 보유 구간)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pandas as pd

from .config import SETTINGS


def add_indicators(prices: pd.DataFrame) -> pd.DataFrame:
    """각 값은 '그날 종가 기준'으로 확정되는 값이다."""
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
    return df


def build_day_frame(prices: pd.DataFrame, timeline: pd.DataFrame) -> pd.DataFrame:
    """지표를 하루 밀어서(prev_*) '그날 장 시작 시점에 알 수 있는 정보'로 만든 뒤 보유 타임라인과 합친다."""
    ind = add_indicators(prices)
    cols = ["close", "ret1", "ret5", "golden_recent", "dead_state", "breakout"]
    prev = ind[cols].shift(1).add_prefix("prev_")
    for b in ["prev_golden_recent", "prev_dead_state", "prev_breakout"]:
        prev[b] = prev[b].astype("boolean").fillna(False).astype(bool)   # shift로 생긴 NaN이 True로 읽히지 않게
    df =timeline.join(prev, how="left")
    df["holding"] = df["qty_start"] > 0
    df["unrealized"] = df["prev_close"] / df["avg_start"] - 1     # 평단 기준 평가손익률 (보유 없으면 NaN)
    df["is_buy"] = df["n_buy"] > 0
    df["is_sell"] = df["n_sell"] > 0
    return df


@dataclass(frozen=True)
class Habit:
    id: str
    name: str
    side: str                                   # "buy" | "sell"
    tail: str                                   # "greater"(유독 많이) | "less"(유독 안 함)
    desc: str
    candidate: Callable[[pd.DataFrame], pd.Series]
    condition: Callable[[pd.DataFrame], pd.Series]

    def event(self, df: pd.DataFrame) -> pd.Series:
        return df["is_buy"] if self.side == "buy" else df["is_sell"]


def _all_days(df):
    # 지표가 계산되지 않은 초기 구간(NaN)은 후보에서 제외
    return df["prev_ret5"].notna()


def _holding(df):
    return df["holding"] & df["unrealized"].notna()


def _holding_in_loss(df):
    # '안 파는 습관'은 손실 구간 안에서만 비교한다.
    # 보유일 전체와 비교하면, 수익 구간에서 자주 파는 사람(조급한 익절)이
    # 상대적으로 손실 구간에서 덜 파는 것처럼 보이는 교란이 생긴다.
    return _holding(df) & (df["unrealized"] < 0)


def _holding_not_deep_loss(df):
    # 조급한 익절도 같은 이유로 '깊은 손실 구간'을 비교에서 뺀다.
    # 손절 못 하는 사람은 깊은 손실 구간에서 안 팔기 때문에, 전체와 비교하면
    # 수익 구간에서 상대적으로 많이 파는 것처럼 보이는 교란이 생긴다.
    return _holding(df) & (df["unrealized"] > SETTINGS.th.deep_loss)


def _habits() -> list[Habit]:
    th = SETTINGS.th
    return [
        Habit("B1", "추격매수", "buy", "greater",
              f"전일 +{th.chase_daily_jump:.0%} 이상 급등한 다음 날 매수",
              _all_days, lambda d: d["prev_ret1"] >= th.chase_daily_jump),
        Habit("B2", "떨어지는 칼날 잡기", "buy", "greater",
              f"직전 5일 {th.knife_5d_drop:.0%} 이하 급락 중 매수",
              _all_days, lambda d: d["prev_ret5"] <= th.knife_5d_drop),
        Habit("B3", "물타기", "buy", "greater",
              f"보유 종목이 평단 대비 {th.avg_down_loss:.0%} 이하일 때 추가 매수",
              _holding, lambda d: d["unrealized"] <= th.avg_down_loss),
        Habit("B4", "골든크로스 매수", "buy", "greater",
              f"5일선이 20일선을 상향 돌파한 지 {th.golden_cross_window}일 이내에 매수",
              _all_days, lambda d: d["prev_golden_recent"].astype(bool)),
        Habit("B5", "신고가 돌파 매수", "buy", "greater",
              f"전일 종가가 직전 {th.breakout_lookback}일 최고가를 넘었을 때 매수",
              _all_days, lambda d: d["prev_breakout"].astype(bool)),
        Habit("S1", "조급한 익절", "sell", "greater",
              f"깊은 손실이 아닐 때, 수익 {th.early_profit_low:.0%}~+{th.early_profit_high:.0%} 구간에서 유독 자주 매도",
              _holding_not_deep_loss, lambda d: (d["unrealized"] >= th.early_profit_low) & (d["unrealized"] < th.early_profit_high)),
        Habit("S2", "손절 지연", "sell", "less",
              f"손실 중일 때, {th.deep_loss:.0%} 이하로 깊게 물리면 유독 안 팜",
              _holding_in_loss, lambda d: d["unrealized"] <= th.deep_loss),
        Habit("S3", "데드크로스 버티기", "sell", "less",
              "손실 중일 때, 5일선이 20일선 아래(데드크로스 상태)면 유독 안 팜",
              _holding_in_loss, lambda d: d["prev_dead_state"].astype(bool)),
    ]


HABITS: list[Habit] = _habits()
HABIT_BY_ID = {h.id: h for h in HABITS}
