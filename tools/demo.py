"""
시연 화면(HTML) 생성: 분석 결과를 JSON으로 만들어 demo/template.html 의 /*__DATA__*/ 자리에 넣는다.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from habit_analysis import (HABITS, REPORT_DIR, ROOT, SETTINGS, analyze, build_frames, habit_events,
                            habit_performance, normalize_trades, round_trips_fifo, trips_to_frame)


def _f(x, nd=4):
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, nd) if np.isfinite(x) else None


def validation_summary():
    path = REPORT_DIR / "real" / "runs.csv"
    if not path.exists():
        return None
    from tools.validate import summarize
    s = summarize(pd.read_csv(path))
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
        ev = [e for e in habit_events(h, frames, trades, prices, H) if e["habit"]]
        habits.append({
            "id": h.id, "name": h.name, "side": h.side, "tail": h.tail, "desc": h.desc,
            "verdict": r["verdict"], "n": int(r["n"]), "k": int(r["k"]),
            "base": _f(r["base_rate"]), "obs": _f(r["obs_rate"]), "lift": _f(r["lift"], 2), "or": _f(r.get("odds_ratio"), 3),
            "p": _f(r["p_value"], 6),
            "perf": {"kind": p["kind"], "n_habit": int(p["n_habit"]), "ret_habit": _f(p["ret_habit"]),
                     "n_other": None if pd.isna(p.get("n_other")) else int(p["n_other"]),
                     "ret_other": _f(p.get("ret_other")), "days": _f(p.get("days_waited"), 1)},
            "events": [{k: (_f(v) if k == "ret" else v) for k, v in e.items() if k in ("code", "date", "end", "px", "ret")}
                       for e in ev],
        })

    stocks = {}
    for code in tr["code"].unique():
        px = prices[code].loc[start - pd.Timedelta(days=30): end + pd.Timedelta(days=45)]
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
                 "min_lift": SETTINGS.stat.min_lift, "min_or": SETTINGS.stat.min_odds_ratio},
        "habits": habits, "stocks": stocks, "validation": validation_summary(),
    }
    tpl = (ROOT / "demo" / "template.html").read_text(encoding="utf-8")
    html = tpl.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    out = out or ROOT / "demo" / "index.html"
    out.write_text(html, encoding="utf-8")
    return out, [h["name"] for h in habits if h["verdict"] == "습관"]
