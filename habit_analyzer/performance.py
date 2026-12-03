"""
습관별 성과: "그 습관이 실제로 돈이 됐나?"

- 매수 습관 (B1~B5): 습관 조건에서 산 매수 vs 나머지 매수의 'N거래일 뒤 수익률' 평균
      예) 추격매수 23번의 20일 뒤 평균 수익률 -3.1%, 나머지 매수 41번은 +0.8%
- 조급한 익절 (S1): 그 구간에서 판 매도 vs 나머지 매도의 '판 뒤 N거래일 동안 주가 변화'
      +면 판 뒤에 더 올랐다 = 놓친 수익
- 안 파는 습관 (S2, S3): 조건에 처음 걸린 날 팔았을 때 대비, 버틴 뒤 실제로 판 가격의 차이
      예) -10% 도달 후 버틴 12번, 평균 -4.2% 더 잃고 37일 더 보유

수익률 계산 기준
- 매수: 체결가 → N거래일 뒤 종가
- 매도: 체결가 → N거래일 뒤 종가 (판 뒤의 주가 흐름)
- 분석 기간 끝에 가까워 N일 뒤 가격이 없는 거래는 제외
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .analyzer import build_frames
from .config import SETTINGS
from .habits import HABITS
from .trades import normalize_trades


def _day_prices(trades: pd.DataFrame) -> pd.DataFrame:
    """종목·날짜·매수/매도별 수량가중 평균 체결가"""
    tr = normalize_trades(trades)
    g = tr.groupby(["code", "date", "side"])
    return (g["amount"].sum() / g["qty"].sum()).rename("px").reset_index()


def _forward_return(prices: pd.DataFrame, day, px, horizon) -> float:
    i = prices.index.get_loc(day)
    if i + horizon >= len(prices):
        return np.nan
    return prices["close"].iloc[i + horizon] / px - 1


def _hold_outcome(df: pd.DataFrame, cond: pd.Series, sells: pd.DataFrame) -> list[tuple[float, int]]:
    """
    포지션(보유 시작~전량 매도)마다, 조건에 처음 걸린 날 이후 첫 매도까지의 결과.
    반환: [(그날 전일 종가 대비 매도가 수익률, 기다린 거래일 수), ...]
    """
    out = []
    held = df["holding"].to_numpy()
    cond = cond.to_numpy()
    sell_px = sells.set_index("date")["px"]
    days = df.index
    i = 0
    while i < len(days):
        if held[i] and cond[i]:
            hit = i
            j = i
            while j < len(days) and not (days[j] in sell_px.index):
                j += 1
            if j < len(days):
                out.append((sell_px.loc[days[j]] / df["prev_close"].iloc[hit] - 1, j - hit))
            # 이 포지션이 끝날 때까지 건너뜀
            while j < len(days) and df["qty_end"].iloc[j] > 0:
                j += 1
            i = j + 1
            continue
        i += 1
    return out


def habit_performance(trades: pd.DataFrame, prices_by_code: dict[str, pd.DataFrame],
                      start=None, end=None, horizon: int | None = None) -> pd.DataFrame:
    horizon = horizon or SETTINGS.perf.horizon
    frames = build_frames(trades, prices_by_code, start, end)
    dp = _day_prices(trades)
    rows = []
    for h in HABITS:
        hab, oth, holds = [], [], []
        for code, df in frames.items():
            px = prices_by_code[code]
            cand = h.candidate(df).fillna(False).astype(bool)
            cond = h.condition(df).fillna(False).astype(bool) & cand
            side = "BUY" if h.side == "buy" else "SELL"
            ev = dp[(dp["code"] == code) & (dp["side"] == side)]
            ev = ev[ev["date"].isin(df.index)]
            if h.tail == "less":
                holds += _hold_outcome(df, cond, ev)
                continue
            for r in ev.itertuples():
                fr = _forward_return(px, r.date, r.px, horizon)
                if np.isnan(fr):
                    continue
                (hab if cond.get(r.date, False) else oth).append(fr)
        row = {"id": h.id, "name": h.name, "side": h.side, "kind": "hold" if h.tail == "less" else "forward"}
        if h.tail == "less":
            row.update(n_habit=len(holds),
                       ret_habit=np.mean([x for x, _ in holds]) if holds else np.nan,
                       days_waited=np.mean([d for _, d in holds]) if holds else np.nan)
        else:
            row.update(n_habit=len(hab), ret_habit=np.mean(hab) if hab else np.nan,
                       n_other=len(oth), ret_other=np.mean(oth) if oth else np.nan)
        rows.append(row)
    return pd.DataFrame(rows).set_index("id")


def describe_performance(perf: pd.DataFrame, verdicts: pd.Series | None = None,
                         horizon: int | None = None, min_n: int = 5) -> list[str]:
    """성과표 → 서비스 화면 문장. verdicts를 주면 '습관'으로 판정된 것만 앞에 ★ 표시."""
    horizon = horizon or SETTINGS.perf.horizon
    lines = []
    for hid, r in perf.iterrows():
        if r["n_habit"] < min_n:
            continue
        star = "★ " if verdicts is not None and verdicts.get(hid) == "습관" else "  "
        if r["kind"] == "hold":
            lines.append(f"{star}{r['name']}: 조건에 걸린 뒤 버틴 {int(r['n_habit'])}번, 그날 팔았을 때보다 "
                         f"평균 {r['ret_habit']:+.1%} ({r['days_waited']:.0f}거래일 더 보유)")
        elif r["side"] == "buy":
            lines.append(f"{star}{r['name']} {int(r['n_habit'])}번의 {horizon}일 뒤 평균 수익률 {r['ret_habit']:+.1%}, "
                         f"나머지 매수 {int(r['n_other'])}번은 {r['ret_other']:+.1%}")
        else:
            lines.append(f"{star}{r['name']} {int(r['n_habit'])}번, 판 뒤 {horizon}일 동안 주가 {r['ret_habit']:+.1%} "
                         f"(나머지 매도 {int(r['n_other'])}번은 {r['ret_other']:+.1%})")
    return lines
