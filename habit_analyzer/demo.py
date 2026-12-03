"""
시연 화면(HTML) 생성 로직. scripts/04_build_demo.py, 05_run_real_ledger.py 에서 사용.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .analyzer import analyze, build_frames
from .config import REPORT_DIR, ROOT, SETTINGS
from .habits import HABITS
from .performance import habit_performance
from .trades import normalize_trades, round_trips_fifo, trips_to_frame


def _f(x, nd=4):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), nd)


def habit_events(h, frames, trades, prices, horizon):
    """화면에 찍을 습관 사례 목록"""
    tr = normalize_trades(trades)
    g = tr.groupby(["code", "date", "side"])
    dpx = (g["amount"].sum() / g["qty"].sum())
    out = []
    for code, df in frames.items():
        cand = h.candidate(df).fillna(False).astype(bool)
        cond = (h.condition(df).fillna(False).astype(bool) & cand)
        px = prices[code]
        if h.tail == "less":   # 안 파는 습관: 조건에 처음 걸린 날 → 다음 매도일
            held = df["holding"].to_numpy()
            days = df.index
            i = 0
            while i < len(days):
                if held[i] and cond.iloc[i]:
                    j = i
                    while j < len(days) and (code, days[j], "SELL") not in dpx.index:
                        j += 1
                    if j < len(days):
                        sp = dpx[(code, days[j], "SELL")]
                        out.append({"code": code, "date": days[i].strftime("%Y-%m-%d"),
                                     "end": days[j].strftime("%Y-%m-%d"),
                                     "px": _f(df["prev_close"].iloc[i], 0),
                                     "ret": _f(sp / df["prev_close"].iloc[i] - 1)})
                    while j < len(days) and df["qty_end"].iloc[j] > 0:
                        j += 1
                    i = j + 1
                    continue
                i += 1
            continue
        side = "BUY" if h.side == "buy" else "SELL"
        ev = h.event(df) & cond
        for d in df.index[ev]:
            p = dpx.get((code, d, side))
            if p is None:
                continue
            k = px.index.get_loc(d)
            fr = px["close"].iloc[k + horizon] / p - 1 if k + horizon < len(px) else np.nan
            out.append({"code": code, "date": d.strftime("%Y-%m-%d"), "px": _f(p, 0), "ret": _f(fr)})
    return sorted(out, key=lambda e: e["date"])


def validation_summary():
    path = REPORT_DIR / "real" / "runs.csv"
    if not path.exists():
        return None
    from habit_analyzer.validate import summarize
    runs = pd.read_csv(path)
    s = summarize(runs)
    return {"recall": _f(s["overall_recall"]), "fpr": _f(s["fpr_any"]), "stocks": int(s["n_stocks"]),
            "analyses": int(s["n_analyses"])}


def build_demo(trades: pd.DataFrame, prices: dict, names: dict, user: str, source: str,
               out: Path | None = None) -> tuple[Path, list[str]]:
    """반환: (생성된 HTML 경로, 발견된 습관 이름 목록)"""
    H = SETTINGS.perf.horizon
    tr = normalize_trades(trades)
    start, end = tr["date"].min(), tr["date"].max()
    res = analyze(trades, prices)
    perf = habit_performance(trades, prices)
    frames = build_frames(trades, prices)
    tf = trips_to_frame(round_trips_fifo(trades)[0])

    habits = []
    for h in HABITS:
        r, p = res.loc[h.id], perf.loc[h.id]
        habits.append({
            "id": h.id, "name": h.name, "side": h.side, "tail": h.tail, "desc": h.desc,
            "verdict": r["verdict"], "n": int(r["n"]), "k": int(r["k"]),
            "base": _f(r["base_rate"]), "obs": _f(r["obs_rate"]), "lift": _f(r["lift"], 2),
            "p": _f(r["p_value"], 6),
            "perf": {"kind": p["kind"], "n_habit": int(p["n_habit"]), "ret_habit": _f(p["ret_habit"]),
                     "n_other": None if pd.isna(p.get("n_other")) else int(p["n_other"]),
                     "ret_other": _f(p.get("ret_other")), "days": _f(p.get("days_waited"), 1)},
            "events": habit_events(h, frames, trades, prices, H),
        })

    stocks = {}
    for code in tr["code"].unique():
        px = prices[code].loc[start - pd.Timedelta(days=30): end + pd.Timedelta(days=45)]   # 마지막 매매 뒤 흐름까지
        t = tr[tr["code"] == code]
        stocks[code] = {
            "name": names.get(code, code),
            "d": [d.strftime("%Y-%m-%d") for d in px.index],
            "c": [round(float(x)) for x in px["close"]],
            "buys": [[d.strftime("%Y-%m-%d"), round(p)] for d, p in zip(t[t.side == "BUY"]["date"], t[t.side == "BUY"]["price"])],
            "sells": [[d.strftime("%Y-%m-%d"), round(p)] for d, p in zip(t[t.side == "SELL"]["date"], t[t.side == "SELL"]["price"])],
        }

    data = {
        "user": user, "source": source, "horizon": H,
        "period": [start.strftime("%Y.%m.%d"), end.strftime("%Y.%m.%d")],
        "summary": {"trades": int(len(tr)), "buys": int((tr.side == "BUY").sum()),
                    "sells": int((tr.side == "SELL").sum()), "trips": int(len(tf)),
                    "win": _f((tf["ret"] > 0).mean()), "avg_ret": _f(tf["ret"].mean()),
                    "hold": _f(tf["holding_days"].mean(), 1), "stocks": int(tr["code"].nunique())},
        "stat": {"alpha": SETTINGS.stat.alpha, "tests": len(HABITS), "min_n": SETTINGS.stat.min_events,
                 "min_lift": SETTINGS.stat.min_lift},
        "habits": habits, "stocks": stocks, "validation": validation_summary(),
    }

    tpl = (ROOT / "demo" / "template.html").read_text(encoding="utf-8")
    html = tpl.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    out = out or ROOT / "demo" / "index.html"
    out.write_text(html, encoding="utf-8")
    found = [h["name"] for h in habits if h["verdict"] == "습관"]

    return out, found
