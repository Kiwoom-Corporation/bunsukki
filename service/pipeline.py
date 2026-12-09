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
from habit_analysis import (HABITS, HABIT_BY_ID, SETTINGS, add_indicators, analyze, build_frames, habit_events,
                            habit_performance, normalize_trades, prepare_ledger, read_ledger, round_trips_fifo, trips_to_frame)

from .chart_comment import fill_comments
from .store import Store, normalize_name

H = SETTINGS.perf.horizon            # 20거래일 (처음 보여 주는 기간)
HS = tuple(SETTINGS.perf.horizons)   # 성과 카드에서 고를 수 있는 기간 (5·20·60·120·200거래일)
MAX_TENDENCIES = 3

# 경향 화면 큰 제목 (Figma '경향': "급락하는 중에 매수 / 경향이 보여요")
# 경향 차트: 모든 경향을 '가장 최근 사례'의 봉(캔들) 차트 한 가지 형식으로 보여 주고,
#   조건의 근거(전날 봉, 직전 60일 최고가, 이동평균선, 평균단가, 버틴 기간)를 차트 위에 겹쳐 그린다 → case_chart
CASE_STOCKS = 10                     # 경향마다 사례 차트를 보여 줄 종목 수 (걸린 건수가 많은 순). 전체 종목 수는 stock_total
CASE_BEFORE, CASE_AFTER = 70, 5      # 사례 앞 12주 남짓 ~ 매매일 뒤 1주(5거래일). 화면이 달력 기준 [매매일 −12주, +1주]로 자른다. 봉 40개씩 보이고 옆으로 스크롤

TITLES = {
    "B1": "급등한 다음 날 매수", "B2": "급락하는 중에 매수", "B3": "물리면 물타기",
    "B4": "골든크로스에 매수", "B5": "3개월 최고가를 넘으면 매수", "B6": "정배열일 때 매수",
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


def _forward_perf(side: str, evs: list[dict], amt) -> dict:
    """이 패턴 매매와 전체 매매의 N거래일 뒤 수익률. N거래일 뒤 시세가 있는 매매만 센다
    (기간이 길수록 최근 매매가 빠져서 건수가 줄어든다).
    ret_* 는 중앙값이다: 건수가 적고 기간이 길면 한두 종목의 급등락이 평균을 끌고 가기 때문 (평균은 avg_* 에 따로 둔다)."""
    key = "BUY" if side == "buy" else "SELL"
    ok = [e for e in evs if e["ret"] is not None and np.isfinite(e["ret"])]
    hab = [e for e in ok if e["habit"]]
    money = lambda es: float(sum(amt.get((e["code"], pd.Timestamp(e["date"]), key), 0) for e in es))
    mid = lambda es: np.median([e["ret"] for e in es]) if es else np.nan
    mean = lambda es: np.mean([e["ret"] for e in es]) if es else np.nan
    return {"kind": side, "ret_habit": _f(mid(hab)), "n_habit": len(hab), "amt_habit": round(money(hab)),
            "ret_all": _f(mid(ok)), "n_all": len(ok), "amt_all": round(money(ok)),
            "avg_habit": _f(mean(hab)), "avg_all": _f(mean(ok)),
            "wins": int(sum(e["ret"] > 0 for e in hab))}


def _median_hold_days(tf: pd.DataFrame, prices: dict) -> float | None:
    """실제로 들고 있던 기간(거래일)의 중앙값. 사서 판 매매(FIFO로 짝지은 것)만 센다 — 아직 들고 있는 주식은 빠진다."""
    days = []
    for t in tf.itertuples() if len(tf) else []:
        idx = prices[t.code].index
        days.append(int(idx.searchsorted(t.sell_date) - idx.searchsorted(t.buy_date)))
    return float(np.median(days)) if days else None


def _nearest_horizon(days: float) -> int:
    """보유 기간에 가장 가까운 선택 기간. 비율로 잰다 (5일과 20일의 한가운데는 10일)."""
    d = max(float(days), 1.0)
    return min(HS, key=lambda h: abs(np.log(h / d)))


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
        perfs = None
        if p["kind"] == "hold":
            # 안 파는 습관은 '조건 첫날 팔았을 때 vs 실제로 판 가격' 비교라 기간을 고르지 않는다
            perf_out = {"kind": "hold", "ret_habit": _f(p["ret_habit"]), "n_habit": int(p["n_habit"]),
                        "days": _f(p.get("days_waited"), 1)}
        else:
            perf_out = _forward_perf(h["side"], evs, amt)
            # 기간별 성과: 같은 매매를 5·20·60·120·200거래일 뒤 종가로 다시 계산
            perfs = {str(hz): perf_out if hz == H else
                     _forward_perf(h["side"], habit_events(HABIT_BY_ID[h["id"]], frames, trades, prices, hz), amt)
                     for hz in HS}

        cnt = Counter(e["code"] for e in hit)
        stocks = []
        last = {e["code"]: pd.Timestamp(e["date"]) for e in hit}                  # 종목별 가장 최근 사례일
        order = sorted(cnt.items(), key=lambda kv: (kv[1], last[kv[0]]), reverse=True)   # 건수 많은 순, 같으면 최근 순
        for code, c in order[:CASE_STOCKS]:
            px = prices[code]["close"]
            mine = [e for e in hit if e["code"] == code]                       # 날짜순
            days = [pd.Timestamp(e["date"]) for e in mine]
            end_i = min(len(px) - 1, px.index.get_loc(days[-1]) + H)
            win = px.iloc[max(0, end_i - 249): end_i + 1]          # 최근 1년 종가 (예전 화면·요약용)
            first_px = float(win.iloc[0])
            stocks.append({"code": code, "name": names.get(code, code), "count": c,
                           "dates": [_d(d) for d in win.index], "closes": [round(float(v)) for v in win],
                           "change": _f(float(win.iloc[-1]) / first_px - 1),
                           "marks": [_d(d) for d in days if d >= win.index[0]],
                           "candle": case_chart(h["id"], prices[code], frames[code], mine[-1])})
        items.append({**h, "title": TITLES[h["id"]], "level": "경향" if weak else "습관",
                      "perf": perf_out, "stocks": stocks, "stock_total": len(cnt), "insights": insights(h, perf_out, stocks),
                      **({"perfs": perfs} if perfs else {})})

    # '차트 분석' 카드: 사례 차트 자체를 두세 줄로 (CHART_LLM_URL 이 있으면 로컬 LLM, 없으면 규칙 문장)
    fill_comments({"items": items})

    tf = trips_to_frame(round_trips_fifo(trades)[0])
    hold = _median_hold_days(tf, prices)
    return {"weak": weak, "items": items, "horizon": H, "horizons": list(HS), "perf_stat": "median",
            # 성과 카드가 처음 보여 줄 기간: 이 사람이 실제로 들고 있던 기간에 가장 가까운 것
            "hold_days": _f(hold, 1), "my_horizon": _nearest_horizon(hold) if hold is not None else None,
            "summary": {"trades": int(len(tr)), "buys": int((tr.side == "BUY").sum()),
                        "sells": int((tr.side == "SELL").sum()), "stocks": int(tr["code"].nunique()),
                        "trips": int(len(tf)), "win": _f((tf["ret"] > 0).mean()) if len(tf) else None,
                        "avg_ret": _f(tf["ret"].mean()) if len(tf) else None}}


def _won(v: float) -> str:
    return f"{round(v):,}원"


def case_chart(hid: str, px: pd.DataFrame, frame: pd.DataFrame, ev: dict) -> dict:
    """
    가장 최근 사례 하나의 봉 차트 + 조건의 근거.
      dates·o·h·l·c : 봉 (수정주가)
      marks         : 매매한 날 [{i, side, label}] (마지막이 이 사례의 매매)
      trigger       : 조건이 생긴 날(노란 띠) 인덱스, 없으면 -1
      span          : 조건을 본 구간(옅은 띠) {from, to, label} 또는 None
      lines         : 이동평균선 [{label, values}]
      hlines        : 가로 기준선 [{label, value, from, muted?}] (from 부터 오른쪽 끝까지, muted = 회색 보조선)
    인덱스는 모두 이 차트 안에서의 위치.
    """
    th = SETTINGS.th
    ind = add_indicators(px)
    idx = px.index
    hold = "end" in ev                                     # 안 파는 습관(S2·S3): 조건이 생긴 날 ~ 결국 판 날
    if hold:
        i0, i = idx.get_loc(pd.Timestamp(ev["date"])), idx.get_loc(pd.Timestamp(ev["end"]))
        b = min(len(idx) - 1, i + CASE_AFTER)
        a = max(0, min(i0 - 20, i - CASE_BEFORE))
    else:
        i = idx.get_loc(pd.Timestamp(ev["date"]))
        before = max(CASE_BEFORE, th.breakout_lookback + 5)
        a, b = max(0, i - before), min(len(idx) - 1, i + CASE_AFTER)
    w = px.iloc[a: b + 1]
    rel = lambda k: int(k - a)
    day = pd.Timestamp(idx[i])

    trigger, span, lines, hlines, trig_label = -1, None, [], [], ""
    side = "buy" if hid.startswith("B") else "sell"
    marks = [{"i": rel(i), "side": side, "label": "추가 매수" if hid == "B3" else ("매수" if side == "buy" else "매도")}]

    def ma(*ns):
        for n in ns:
            v = px["close"].rolling(n).mean().iloc[a: b + 1]
            lines.append({"label": f"{n}일선", "values": [None if pd.isna(x) else round(float(x)) for x in v]})

    def avg_line(label="평균단가"):
        v = frame.at[day, "avg_start"] if day in frame.index else np.nan
        if pd.notna(v):
            hlines.append({"label": f"{label} {_won(v)}", "value": round(float(v)), "from": 0})
        return v

    if hid in ("B1", "B8", "B9", "S4", "S5"):              # 전날 봉이 조건
        trigger = rel(i - 1)
        if hid == "B1":
            trig_label = f"급등한 날 {ind['ret1'].iloc[i - 1]:+.1%}"
        else:
            body = ind["body"].iloc[i - 1]
            trig_label = f"{'장대양봉' if body > 0 else '장대음봉'} 몸통 {body:+.1%}"
    elif hid == "B2":                                      # 직전 5일 급락
        span = {"from": max(0, rel(i - 5)), "to": rel(i - 1), "label": f"직전 5거래일 {ind['ret5'].iloc[i - 1]:+.1%}"}
    elif hid == "B5":                                      # 전날 종가 > 그 전 60거래일 최고가
        L = th.breakout_lookback
        lvl = float(px["high"].iloc[i - 1 - L: i - 1].max())
        trigger = rel(i - 1)
        trig_label = "최고가를 넘은 날"
        span = {"from": max(0, rel(i - 1 - L)), "to": rel(i - 2), "label": f"직전 {L}거래일 (약 3개월)"}
        hlines.append({"label": f"{L}거래일 최고가 {_won(lvl)}", "value": round(lvl), "from": span["from"]})
    elif hid in ("B4", "S6"):                              # 최근 3일 안 골든·데드크로스
        col = "golden_cross" if hid == "B4" else "dead_cross"
        ks = [k for k in range(i - th.golden_cross_window, i) if k >= 0 and bool(ind[col].iloc[k])]
        if ks:
            trigger = rel(ks[-1])
        trig_label = "골든크로스" if hid == "B4" else "데드크로스"
        ma(5, 20)
    elif hid in ("B6", "B7"):                              # 이평선 배열
        ma(5, 20, th.long_ma)
    elif hid in ("B3", "S1"):                              # 평단 대비 손익
        v = avg_line("매매 전 평균단가")
        if pd.notna(v) and day in frame.index and pd.notna(frame.at[day, "unrealized"]):
            marks[-1]["label"] += f" (평단 대비 {frame.at[day, 'unrealized']:+.1%})"
    elif hid in ("S2", "S3"):                              # 손실 중 버틴 기간
        v = avg_line()
        if hid == "S2":
            if pd.notna(v):
                hlines.append({"label": f"평단 {th.deep_loss:.0%} 선", "value": round(float(v) * (1 + th.deep_loss)),
                               "from": 0, "muted": True})
            span_label = f"평단 {th.deep_loss:.0%} 아래로 물린 뒤 버틴 기간"
        else:
            ma(5, 20)
            span_label = "손실 중 데드크로스 상태로 버틴 기간"
        span = {"from": max(0, rel(i0)), "to": rel(i), "label": f"{span_label} ({ev.get('days', i - i0)}거래일)"}
        ep = frame.at[day, "ep"] if day in frame.index else np.nan
        if pd.notna(ep):                                   # 이 포지션을 처음 산 날이 차트 안이면 같이 표시
            fb = frame.index[(frame["ep"] == ep) & frame["first_buy"]]
            if len(fb) and fb[0] >= w.index[0]:
                marks.insert(0, {"i": rel(idx.get_loc(fb[0])), "side": "buy", "label": "매수"})

    return {"dates": [_d(d) for d in w.index],
            "o": [round(float(v)) for v in w["open"]], "h": [round(float(v)) for v in w["high"]],
            "l": [round(float(v)) for v in w["low"]], "c": [round(float(v)) for v in w["close"]],
            "trigger": trigger, "trigger_label": trig_label, "trade": rel(i),
            "marks": marks, "span": span, "lines": lines, "hlines": hlines}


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
    """캐릭터 9명의 형 이름·카드 문구 (chart_match.SHAPES)"""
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
    total = len(buys)                                   # 미분류 매수도 분모에 넣는다
    unclassified = sum(b["shape"]["key"] == cm.NONE for b in buys)
    return {
        "type": {"key": s.key, "name": s.name, "character": s.character, "title": s.title, "quote": s.quote,
                 "desc": s.desc, "n": int(table.loc[key, "n"]), "share": _f(table.loc[key, "share"] * 100, 1),
                 "total": total, "unclassified": int(unclassified), "rank": mine["rank"], "ret": mine["ret"]},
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
def build_snapshot(store: Store, asof: str | None = None, top_n: int | None = None, prices: dict | None = None) -> dict:
    """top_n=None: 형마다 그 형으로 판정된(유사도 80 이상 편입, 75 이하 퇴출) 종목 전부 (종목 구성 화면). 숫자를 주면 위에서 그만큼만."""
    from .store import ASOF_FREEZE
    asof = asof or ASOF_FREEZE or None                 # 기준일 고정이면 그 날로 (날짜를 직접 주면 그 날)
    codes = store.kospi200()
    names = store.stock_names()
    prices = prices or store.prices(codes)             # 여러 날을 이어 계산할 때는 받아 둔 시세를 넘겨받는다
    cands, asof_ts = cm.candidate_lines(prices, codes, pd.Timestamp(asof) if asof else None)
    ports = cm.type_portfolios(cands, n=top_n or len(cands))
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
        # 20거래일 전에 그 형이던 종목이 없는 형은 rank=None, ret=None (화면에서 '순위 없음')
        "ranking": [{"rank": None if r["ret"] is None else i + 1, **_shape(r["key"]),
                     "ret": None if r["ret"] is None else _f(r["ret"] * 100, 2),
                     "start": _d(r["start"]), "end": _d(r["end"]),
                     "dates": [x.strftime("%m.%d") for x in r["dates"]],
                     "series": [_f(v * 100, 2) for v in r["series"]],
                     "holdings": [{"code": h["code"], "name": names.get(h["code"], h["code"]),
                                   "ret": _f(h["ret"] * 100, 2)} for h in r["holdings"]]}
                    for i, r in enumerate(ranking)],
    }
