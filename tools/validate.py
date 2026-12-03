"""
검증: 봇 12종 × 종목 N개 × 매매 빈도 2종 × 분석 구간 4종.

- 봇은 전체 기간에 한 번 돌리고, 분석 구간 길이(최근 1·2·3년, 전체)를 바꿔 여러 번 분석한다.
  → 같은 봇이라도 매매 횟수 n이 다양해져서 'n회 이상일 때 탐지율'을 잴 수 있다.

지표
- 재현율(recall) : 심어 둔 습관을 '습관'으로 판정한 비율
- 오탐률(FPR)    : 랜덤 봇에서 '습관'으로 잘못 판정한 비율
- 탐지율 행렬    : 봇 × 습관별 '습관' 판정 비율
"""
from __future__ import annotations

import zlib

import numpy as np
import pandas as pd

from habit_analysis import HABITS, SETTINGS, VERDICT_HOLD, VERDICT_YES, analyze
from tools.bots import ACTIVITIES, BOTS, run_bot

WINDOWS_YEARS = [1, 2, 3, None]      # None = 전체 기간
N_THRESHOLDS = [10, 20, 30, 50, 100]


def run_validation(prices_by_code: dict[str, pd.DataFrame], names: dict[str, str],
                   start=None, end=None, seed: int = 42, activities=("base", "high"),
                   windows=WINDOWS_YEARS, progress: bool = True) -> pd.DataFrame:
    start = pd.to_datetime(start or SETTINGS.period.sim_start)
    end = pd.to_datetime(end or SETTINGS.period.sim_end)
    rows = []
    total = len(prices_by_code) * len(BOTS) * len(activities)
    done = 0
    for code, px in prices_by_code.items():
        for act in activities:
            for bot in BOTS:
                run_seed = seed + zlib.crc32(f"{bot.key}-{code}-{act}".encode())
                trades, meta = run_bot(bot, px, code, names.get(code, code), start, end, run_seed, act)
                for w in windows:
                    w_start = start if w is None else max(start, end - pd.DateOffset(years=w))
                    if trades.empty:
                        continue
                    res = analyze(trades, {code: px}, w_start, end)
                    for hid, r in res.iterrows():
                        rows.append({"code": code, "bot": bot.key, "bot_name": bot.name,
                                     "activity": act, "window": "전체" if w is None else f"{w}년",
                                     "target": bot.target, "threshold": meta["threshold"],
                                     "habit": hid, "n": r["n"], "k": r["k"], "lift": r["lift"],
                                     "p_value": r["p_value"], "verdict": r["verdict"]})
                done += 1
                if progress and done % 25 == 0:
                    print(f"  {done}/{total}")
    df = pd.DataFrame(rows)
    df["detected"] = df["verdict"] == VERDICT_YES
    df["hold"] = df["verdict"] == VERDICT_HOLD
    return df


def summarize(runs: pd.DataFrame) -> dict:
    bot_order = [b.key for b in BOTS]
    habit_order = [h.id for h in HABITS]
    full = runs[runs["window"] == "전체"]
    target_rows = runs[runs["habit"] == runs["target"]]
    rnd = runs[runs["bot"] == "random"]

    # 1) 탐지율 행렬 (전체 구간, 빈도 모드별)
    matrices = {act: (full[full["activity"] == act]
                      .pivot_table(index="bot", columns="habit", values="detected", aggfunc="mean")
                      .reindex(index=bot_order, columns=habit_order))
                for act in full["activity"].unique()}

    # 2) 매매 횟수별 누적 재현율: n회 이상인 경우만 모아서 탐지율
    by_n = []
    for b in BOTS:
        sub = target_rows[target_rows["bot"] == b.key] if b.target else None
        for t in N_THRESHOLDS:
            row = {"bot": b.name, "habit": b.target or "전체", "min_n": t}
            if b.target:
                s = sub[sub["n"] >= t]
                row.update(cases=len(s), rate=s["detected"].mean() if len(s) else np.nan)
            else:
                s = rnd[rnd["n"] >= t]
                row.update(cases=len(s), rate=s["detected"].mean() if len(s) else np.nan)
            by_n.append(row)
    by_n = pd.DataFrame(by_n)

    # 3) 봇 임계값별 재현율 (전체 구간)
    ft = full[full["habit"] == full["target"]].copy()
    thr = []
    for b in BOTS:
        if not b.target or not b.t_range:      # 임계값 없는 봇(이평선 배열·데드크로스)은 건너뜀
            continue
        s = ft[ft["bot"] == b.key].copy()
        lo, hi = b.t_range
        edges = np.linspace(lo, hi, 5)
        s["bin"] = pd.cut(s["threshold"], edges, include_lowest=True)
        g = s.groupby("bin", observed=False)["detected"].agg(["mean", "size"]).reset_index()
        for r in g.itertuples():
            thr.append({"bot": b.name, "analyzer": f"{b.analyzer_t:.0%}",
                        "bot_threshold": f"{r.bin.left:.1%}~{r.bin.right:.1%}", "cases": r.size,
                        "rate": r.mean})
    thr = pd.DataFrame(thr)

    # 4) 빈도 모드 비교 (전체 구간): 재현율과 판정에 쓰인 매매 횟수 중앙값
    act_rows = []
    for b in BOTS:
        for act, a in ACTIVITIES.items():
            if b.target:
                s = ft[(ft["bot"] == b.key) & (ft["activity"] == act)]
            else:
                s = full[(full["bot"] == "random") & (full["activity"] == act)]
            if s.empty:
                continue
            act_rows.append({"bot": b.name, "activity": a.name, "median_n": s["n"].median(),
                             "rate": s["detected"].mean(), "hold": s["hold"].mean()})
    act_cmp = pd.DataFrame(act_rows)

    # 5) 헤드라인 (전체 구간, 모든 빈도)
    recall_full = ft["detected"].mean()
    rnd_full = full[full["bot"] == "random"]
    fpr_any = rnd_full.groupby(["code", "activity"])["detected"].any().mean()
    fpr_test = rnd_full["detected"].mean()

    return {"matrices": matrices, "by_n": by_n, "by_threshold": thr, "by_activity": act_cmp,
            "overall_recall": recall_full, "fpr_any": fpr_any, "fpr_test": fpr_test,
            "n_stocks": runs["code"].nunique(), "n_analyses": runs.groupby(
                ["code", "bot", "activity", "window"]).ngroups}
