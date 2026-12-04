"""
거래원장 → 화면용 결과 JSON.

  analyze_ledger(xlsx, store, snapshot)  한 계좌 분석: ① 원장 보정 ② 기능 1 습관(경향) ③ 기능 2 영웅·포트폴리오·순위
  build_snapshot(store)                  매일 한 번: 코스피200 '전날까지 20거래일' 선, 캐릭터 포트폴리오, 20거래일 순위

결과 JSON 구조는 frontend/src/types.ts 의 AnalysisResult 와 같다 (바꾸면 둘 다 바꾼다).
"""
from __future__ import annotations

import math
import os
import tempfile
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import ROOT  # noqa: F401  (sys.path 설정)
import chart_match as cm
from habit_analysis import (HABITS, SETTINGS, analyze, build_frames, habit_events, habit_performance,
                            normalize_trades, prepare_ledger, read_ledger, round_trips_fifo, trips_to_frame)

from .store import Store, normalize_name

H = SETTINGS.perf.horizon            # 20거래일
MAX_TENDENCIES = 3

# 경향 화면 큰 제목 (Figma '경향': "급락하는 중에 매수 / 경향이 보여요")
# 전날 캔들(봉)이 조건인 습관: 1년 종가 선으로는 안 보여서, 사례 앞뒤 캔들 차트로 보여 준다
CANDLE_HABITS = {"B1", "B8", "B9", "S4", "S5"}
CANDLE_BEFORE, CANDLE_AFTER = 30, 10

TITLES = {
    "B1": "급등한 다음 날 매수", "B2": "급락하는 중에 매수", "B3": "물리면 물타기",
    "B4": "골든크로스에 매수", "B5": "신고가를 넘으면 매수", "B6": "정배열일 때 매수",
    "B7": "역배열일 때 매수", "B8": "장대양봉 다음 날 매수", "B9": "장대음봉 다음 날 매수",
    "S1": "조금만 올라도 매도", "S2": "크게 물리면 못 팔기", "S3": "하락 추세에도 버티기",
    "S4": "장대양봉이 뜨면 매도", "S5": "장대음봉이 뜨면 매도", "S6": "데드크로스에 바로 매도",
}


def _f(x, nd=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, nd) if math.isfinite(x) else None


def _d(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%d")


# ════════════════════════════════════════════════════════════════════
# ① 원장 읽기 · 보정
# ════════════════════════════════════════════════════════════════════
def load_trades(xlsx: bytes, store: Store) -> tuple[pd.DataFrame, dict, dict]:
    """반환: (보정된 체결 내역, 종목명, 보정 정보)"""
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        f.write(xlsx)
        path = f.name
    try:
        with pd.ExcelFile(path) as xf:                  # 다 읽으면 닫는다 (윈도우는 열린 파일을 못 지움)
            sheets = xf.sheet_names
        sheet = "거래원장" if "거래원장" in sheets else sheets[0]
        raw = read_ledger(path, sheet, strict=False)
    finally:
        try:
            os.unlink(path)
        except OSError:                                  # 못 지워도 분석은 계속 (임시 폴더라 OS가 정리)
            pass

    master = store.name_to_code()
    miss = raw["code"].isna()
    raw.loc[miss, "code"] = raw.loc[miss, "name"].map(lambda n: master.get(normalize_name(n)))
    unresolved = sorted(set(raw.loc[raw["code"].isna(), "name"]))
    raw = raw.dropna(subset=["code"]).reset_index(drop=True)
    if raw.empty:
        raise ValueError("원장에서 종목코드를 찾은 거래가 없습니다.")
    names = dict(zip(raw["code"], raw["name"].map(lambda n: str(n).replace("보통주", "").strip())))

    codes = list(raw["code"].unique())
    prices = store.prices(codes)
    raw_prices = store.prices(list(prices), raw=True)
    trades, info = prepare_ledger(None, prices, trades=raw, raw_prices_by_code=raw_prices)
    info["unresolved"] = unresolved
    info["prices"] = prices
    return trades, names, info


# ════════════════════════════════════════════════════════════════════
# ② 기능 1: 습관 · 경향
# ════════════════════════════════════════════════════════════════════
def _strength(h):
    return (1 / h["lift"] if h["lift"] else 0) if h["tail"] == "less" else (h["lift"] or 0)


# 거의 같은 날에 걸리는 습관 묶음: 화면에는 근거가 강한 하나만 보여 준다.
#   추격매수(전일 +5%)와 장대양봉 직후 매수(전일 몸통 +4%)는 코스피200 2021~2026 기준
#   급등일의 77%가 장대양봉이고 장대양봉일의 66%가 급등일이다 (상관 0.7). 판정 자체는 그대로 둔다.
OVERLAP = [{"B1", "B8"}]


def _dedupe(items: list[dict]) -> list[dict]:
    out, used = [], set()
    for h in items:
        group = next((g for g in OVERLAP if h["id"] in g), {h["id"]})
        if used & group:
            continue
        used |= group
        out.append(h)
    return out


def _pick(habits: list[dict]) -> tuple[list[dict], bool]:
    """확정된 습관이 있으면 습관, 없으면 우연보다 뚜렷한 '경향'을 p값 순으로 (기능 1 시연 화면과 같은 기준)"""
    conf = _dedupe(sorted([h for h in habits if h["verdict"] == "습관"], key=_strength, reverse=True))
    if conf:
        return conf[:MAX_TENDENCIES], False

    def leaning(h):
        if h["verdict"] == "습관" or h["k"] < 3 or h["lift"] is None:
            return False
        orr = h["or"]
        if h["tail"] == "greater":
            return h["lift"] >= 1.2 or (orr or 0) >= 1.5
        return h["lift"] <= 0.8 or (orr is not None and orr <= 1 / 1.5)

    lean = sorted([h for h in habits if leaning(h)], key=lambda h: h["p"] if h["p"] is not None else 1)
    return _dedupe(lean)[:MAX_TENDENCIES], True


def habit_section(trades: pd.DataFrame, prices: dict, names: dict) -> dict:
    tr = normalize_trades(trades)
    res = analyze(trades, prices)
    perf = habit_performance(trades, prices)
    frames = build_frames(trades, prices)
    amt = tr.groupby(["code", "date", "side"])["amount"].sum()

    habits = []
    for h in HABITS:
        r, p = res.loc[h.id], perf.loc[h.id]
        evs = habit_events(h, frames, trades, prices, H)
        hit = [e for e in evs if e["habit"]]
        habits.append({
            "id": h.id, "name": h.name, "side": h.side, "tail": h.tail, "desc": h.desc, "verdict": r["verdict"],
            "n": int(r["n"]), "k": int(r["k"]), "base": _f(r["base_rate"]), "obs": _f(r["obs_rate"]),
            "lift": _f(r["lift"], 3), "or": _f(r.get("odds_ratio"), 3), "p": _f(r["p_value"], 6),
            "_perf": p, "_events": evs, "_hit": hit,
        })
    picked, weak = _pick(habits)

    items = []
    for h in picked:
        p, evs, hit = h.pop("_perf"), h.pop("_events"), h.pop("_hit")
        side = "BUY" if h["side"] == "buy" else "SELL"
        if p["kind"] == "hold":
            perf_out = {"kind": "hold", "ret_habit": _f(p["ret_habit"]), "n_habit": int(p["n_habit"]),
                        "days": _f(p.get("days_waited"), 1)}
        else:
            hab = [e for e in evs if e["habit"] and e["ret"] is not None and np.isfinite(e["ret"])]
            allv = [e for e in evs if e["ret"] is not None and np.isfinite(e["ret"])]
            money = lambda es: float(sum(amt.get((e["code"], pd.Timestamp(e["date"]), side), 0) for e in es))
            r_h = np.mean([e["ret"] for e in hab]) if hab else np.nan
            r_a = np.mean([e["ret"] for e in allv]) if allv else np.nan
            perf_out = {"kind": h["side"], "ret_habit": _f(r_h), "n_habit": len(hab), "amt_habit": round(money(hab)),
                        "ret_all": _f(r_a), "n_all": len(allv), "amt_all": round(money(allv)),
                        "wins": int(sum(e["ret"] > 0 for e in hab))}

        cnt = Counter(e["code"] for e in hit)
        stocks = []
        for code, c in cnt.most_common(3):
            px = prices[code]["close"]
            mine = sorted(pd.Timestamp(e["date"]) for e in hit if e["code"] == code)
            end_i = min(len(px) - 1, px.index.get_loc(mine[-1]) + H)
            win = px.iloc[max(0, end_i - 249): end_i + 1]          # 최근 1년(250거래일), 마지막 사례 + 20일까지
            first_px = float(win.iloc[0])
            row = {"code": code, "name": names.get(code, code), "count": c,
                   "dates": [_d(d) for d in win.index], "closes": [round(float(v)) for v in win],
                   "change": _f(float(win.iloc[-1]) / first_px - 1),
                   "marks": [_d(d) for d in mine if d >= win.index[0]]}
            if h["id"] in CANDLE_HABITS:
                row["candle"] = candle_window(prices[code], mine[-1])
            stocks.append(row)
        items.append({**h, "title": TITLES[h["id"]], "level": "경향" if weak else "습관",
                      "perf": perf_out, "stocks": stocks, "insights": insights(h, perf_out, stocks)})

    tf = trips_to_frame(round_trips_fifo(trades)[0])
    return {"weak": weak, "items": items, "horizon": H,
            "summary": {"trades": int(len(tr)), "buys": int((tr.side == "BUY").sum()),
                        "sells": int((tr.side == "SELL").sum()), "stocks": int(tr["code"].nunique()),
                        "trips": int(len(tf)), "win": _f((tf["ret"] > 0).mean()) if len(tf) else None,
                        "avg_ret": _f(tf["ret"].mean()) if len(tf) else None}}


def candle_window(px: pd.DataFrame, trade_day: pd.Timestamp) -> dict:
    """가장 최근 사례 앞 30거래일 ~ 뒤 10거래일 캔들. trigger = 조건이 생긴 날(전날), trade = 매매한 날"""
    i = px.index.get_loc(trade_day)
    w = px.iloc[max(0, i - CANDLE_BEFORE): i + CANDLE_AFTER + 1]
    j = w.index.get_loc(trade_day)
    return {"dates": [_d(d) for d in w.index],
            "o": [round(float(v)) for v in w["open"]], "h": [round(float(v)) for v in w["high"]],
            "l": [round(float(v)) for v in w["low"]], "c": [round(float(v)) for v in w["close"]],
            "trigger": j - 1, "trade": j}


def insights(h: dict, p: dict, stocks: list[dict]) -> list[str]:
    """'AI 차트 분석' 자리에 넣는 규칙 기반 해설 (LLM 아님 — 통계 결과를 문장으로)"""
    out = []
    if h["base"] is not None and h["obs"] is not None:
        if h["tail"] == "less":
            out.append(f"조건에 걸렸을 때 파는 비율이 우연일 때({h['base']:.0%})보다 낮은 {h['obs']:.0%}예요.")
        else:
            out.append(f"우연이라면 {h['base']:.0%}였을 비율이 {h['obs']:.0%}예요"
                       + (f" ({h['lift']:.1f}배)." if h["lift"] else "."))
    if p["kind"] == "buy" and p["n_habit"]:
        out.append(f"이 패턴으로 산 {p['n_habit']}건 중 {p['wins']}건이 {H}거래일 뒤 올랐어요.")
    elif p["kind"] == "sell" and p["n_habit"]:
        out.append(f"이 패턴으로 판 {p['n_habit']}건 중 {p['wins']}건은 판 뒤 {H}거래일 동안 더 올랐어요.")
    elif p["kind"] == "hold" and p["n_habit"]:
        out.append(f"조건에 걸린 뒤 평균 {p['days']:.0f}거래일을 더 들고 있었어요.")
    if stocks:
        out.append(f"가장 자주 나온 종목은 {stocks[0]['name']}({stocks[0]['count']}건)이에요.")
    return out


# ════════════════════════════════════════════════════════════════════
# ③ 기능 2: 영웅 (유사 차트)
# ════════════════════════════════════════════════════════════════════
def _shape(key):
    s = cm.SHAPE_BY_KEY[key]
    return {"key": s.key, "name": s.name, "character": s.character}


def characters_meta() -> list[dict]:
    """캐릭터 10명의 형 이름·카드 문구 (chart_match.SHAPES)"""
    return [{"key": s.key, "name": s.name, "character": s.character, "title": s.title, "quote": s.quote,
             "desc": s.desc} for s in cm.SHAPES]


def _cand_line(c: dict) -> dict:
    return {"z": np.array(c["z"], dtype=float), "amp": c["amp"]}


def hero_section(trades: pd.DataFrame, prices: dict, names: dict, snap: dict) -> dict:
    buys, skipped = cm.buy_lines(cm.first_buys(trades), prices)
    if not buys:
        raise ValueError("영웅을 판정할 매수가 없습니다 (매수 전 20거래일 시세 부족).")
    key, table = cm.pick_type(buys)
    s = cm.SHAPE_BY_KEY[key]
    cands = {c: _cand_line(v) for c, v in snap["candidates"].items()}

    matches = []
    for b in buys:
        best = cm.best_match(b["line"], {c: {"line": l} for c, l in cands.items()}, exclude={b["code"]})
        matches.append({"code": b["code"], "name": names.get(b["code"], b["code"]), "date": _d(b["date"]),
                        "shape": _shape(b["shape"]["key"]), "fit": _f(b["shape"]["fit"], 1),
                        "line": [_f(v, 3) for v in b["line"]["z"]],
                        "match": None if best is None else {
                            "code": best[0], "name": snap["candidates"][best[0]]["name"],
                            "score": _f(best[1]["score"], 1), "line": snap["candidates"][best[0]]["z"]}})

    ranking = snap["ranking"]
    mine = next(r for r in ranking if r["key"] == key)
    total = int(table["n"].sum())
    return {
        "type": {"key": s.key, "name": s.name, "character": s.character, "title": s.title, "quote": s.quote,
                 "desc": s.desc, "n": int(table.loc[key, "n"]), "share": _f(table.loc[key, "share"] * 100, 1),
                 "total": total, "rank": mine["rank"], "ret": mine["ret"]},
        "type_table": [{**_shape(k), "n": int(r.n), "share": _f(r.share * 100, 1)} for k, r in table.iterrows()],
        "portfolio": snap["portfolios"][key],
        "matches": matches,
        "skipped": skipped,
    }


# ════════════════════════════════════════════════════════════════════
# 한 계좌 분석
# ════════════════════════════════════════════════════════════════════
def analyze_ledger(xlsx: bytes, store: Store, snap: dict | None = None, *, broker: str = "", label: str = "",
                   masked: str = "") -> dict:
    snap = snap or store.latest_snapshot()
    if not snap:
        raise RuntimeError("코스피200 스냅샷이 없습니다 (배치 build_snapshot 먼저 실행).")
    trades, names, info = load_trades(xlsx, store)
    prices = info.pop("prices")
    tr = normalize_trades(trades)
    return {
        "version": 1,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "asof": snap["asof"],
        "account": {"broker": broker, "label": label, "masked": masked},
        "period": [_d(tr["date"].min()), _d(tr["date"].max())],
        "habits": habit_section(trades, prices, names),
        "hero": hero_section(trades, prices, names, snap),
        "ranking": snap["ranking"],
        "notes": {"date_shift": int(info.get("date_shift", 0)), "unresolved": info["unresolved"],
                  "no_price": info.get("no_price", []), "unmatched_sells": len(info.get("unmatched_logs", []))},
    }


# ════════════════════════════════════════════════════════════════════
# 매일: 코스피200 스냅샷
# ════════════════════════════════════════════════════════════════════
def build_snapshot(store: Store, asof: str | None = None, top_n: int = 10) -> dict:
    codes = store.kospi200()
    names = store.stock_names()
    prices = store.prices(codes)
    cands, asof_ts = cm.candidate_lines(prices, codes, pd.Timestamp(asof) if asof else None)
    ports = cm.type_portfolios(cands, n=top_n)
    ranking = cm.character_ranking(prices, list(cands), asof_ts)

    def port_row(i, p):
        d, c = cm.recent_closes(prices[p["code"]], asof_ts, cm.PORTFOLIO.hold + 1)
        return {"rank": i + 1, "code": p["code"], "name": names.get(p["code"], p["code"]),
                "score": _f(p["score"], 1), "same_type": bool(p["same_type"]), "close": round(c[-1]),
                "dates": [x.strftime("%m.%d") for x in d], "closes": [round(v) for v in c]}

    return {
        "asof": _d(asof_ts),
        "window": cm.SETTINGS.match.window,
        "hold": cm.PORTFOLIO.hold,
        "candidates": {c: {"name": names.get(c, c), "z": [_f(v, 3) for v in cd["line"]["z"]],
                           "amp": _f(cd["line"]["amp"], 4), "shape": cd["shape"]["key"]}
                       for c, cd in cands.items()},
        "portfolios": {k: [port_row(i, p) for i, p in enumerate(rows)] for k, rows in ports.items()},
        "ranking": [{"rank": i + 1, **_shape(r["key"]), "ret": _f(r["ret"] * 100, 2),
                     "start": _d(r["start"]), "end": _d(r["end"]),
                     "dates": [x.strftime("%m.%d") for x in r["dates"]],
                     "series": [_f(v * 100, 2) for v in r["series"]],
                     "holdings": [{"code": h["code"], "name": names.get(h["code"], h["code"]),
                                   "ret": _f(h["ret"] * 100, 2)} for h in r["holdings"]]}
                    for i, r in enumerate(ranking)],
    }
