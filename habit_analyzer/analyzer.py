"""
분석기 본체: 체결 내역 + 시세 → 습관별 판정표.

    result = analyze(trades_df, prices_by_code)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import SETTINGS
from .habits import HABITS, Habit, build_day_frame
from .stats import tail_pvalue
from .trades import normalize_trades, position_timeline

VERDICT_YES, VERDICT_NO, VERDICT_HOLD = "습관", "아님", "보류"


def build_frames(trades: pd.DataFrame, prices_by_code: dict[str, pd.DataFrame],
                 start=None, end=None) -> dict[str, pd.DataFrame]:
    tr = normalize_trades(trades)
    start = pd.to_datetime(start) if start is not None else tr["date"].min()
    end = pd.to_datetime(end) if end is not None else tr["date"].max()
    frames = {}
    for code in tr["code"].unique():
        if code not in prices_by_code:
            raise KeyError(f"{code} 시세가 없습니다. 먼저 다운로드하세요.")
        px = prices_by_code[code]
        tl = position_timeline(tr, px.index, code)
        df = build_day_frame(px, tl)
        frames[code] = df.loc[start:end]       # 분석 기간만 (지표는 그 이전 데이터로 이미 계산됨)
    return frames


def evaluate_habit(h: Habit, frames: dict[str, pd.DataFrame]) -> dict:
    ps, hits = [], []
    for df in frames.values():
        cand = h.candidate(df).fillna(False).astype(bool)
        if cand.sum() == 0:
            continue
        cond = h.condition(df).fillna(False).astype(bool)
        base = cond[cand].mean()                       # 이 종목의 기준선
        ev = h.event(df) & cand
        ps.extend([base] * int(ev.sum()))
        hits.extend(cond[ev].tolist())
    n, k = len(ps), int(np.sum(hits))
    expected = float(np.sum(ps))
    return {"id": h.id, "name": h.name, "side": h.side, "tail": h.tail, "desc": h.desc,
            "n": n, "k": k, "obs_rate": k / n if n else np.nan,
            "base_rate": expected / n if n else np.nan,
            "expected": expected, "lift": k / expected if expected > 0 else np.nan,
            "p_value": tail_pvalue(ps, k, h.tail) if n else np.nan}


def judge(row: dict, n_tests: int) -> str:
    s = SETTINGS.stat
    if row["n"] < s.min_events or not np.isfinite(row["lift"]):
        return VERDICT_HOLD
    significant = row["p_value"] < s.alpha / n_tests          # 본페로니 보정
    big_enough = row["lift"] >= s.min_lift if row["tail"] == "greater" else row["lift"] <= 1 / s.min_lift
    return VERDICT_YES if (significant and big_enough) else VERDICT_NO


def analyze(trades: pd.DataFrame, prices_by_code: dict[str, pd.DataFrame],
            start=None, end=None, habits: list[Habit] | None = None) -> pd.DataFrame:
    habits = habits or HABITS
    frames = build_frames(trades, prices_by_code, start, end)
    rows = [evaluate_habit(h, frames) for h in habits]
    for r in rows:
        r["verdict"] = judge(r, n_tests=len(habits))
    return pd.DataFrame(rows).set_index("id")


def describe(result: pd.DataFrame) -> list[str]:
    """판정표 → 사람이 읽는 문장."""
    lines = []
    for hid, r in result.iterrows():
        if r["verdict"] == VERDICT_HOLD:
            lines.append(f"[보류] {r['name']}: 해당 거래가 {r['n']}건뿐이라 판단하기 어려워요.")
        elif r["verdict"] == VERDICT_YES:
            if r["tail"] == "greater":
                lines.append(f"[습관] {r['name']}: {r['desc']}. 우연이라면 {r['base_rate']:.0%}였을 비율이 "
                             f"{r['obs_rate']:.0%}로 {r['lift']:.1f}배 높아요 (p={r['p_value']:.4f}).")
            else:
                lines.append(f"[습관] {r['name']}: {r['desc']}. 우연이라면 {r['base_rate']:.0%}였을 비율이 "
                             f"{r['obs_rate']:.0%}에 그쳐요 (p={r['p_value']:.4f}).")
    return lines or ["뚜렷한 습관이 발견되지 않았어요."]
