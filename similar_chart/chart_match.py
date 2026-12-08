"""
chart_match.py — 유사 차트 종목 찾기 (기능 2, 한 파일 버전)

내가 산 종목의 '매수 직전 20거래일' 차트를 선 하나로 긋고,
  ① 그 선이 무슨 형(긴 잠복 후 급등형, 막판 V자 반등형 …)인지 판정해서 삼국지 캐릭터로 바꾸고
  ② 코스피200 종목의 '지금(전날까지) 20거래일' 선과 비교해 제일 비슷한 종목을 찾는다.

    from chart_match import analyze_user
    result = analyze_user(trades_df, prices_by_code, candidates)

────────────────────────────────────────────────────────────────────
원칙
  1) 구간: 내 매수는 [매수일 20거래일 전 ~ 매수 전날], 코스피200은 [기준일 20거래일 전 ~ 기준일(전날)].
     둘 다 '전날 종가까지'라서 같은 조건으로 비교된다. (기능 1과 같은 '미래 참조 없음' 원칙)
  2) 매수 단위: 포지션(0주 → 보유 → 0주)마다 첫 매수 1건. 물타기·분할매수는 같은 선이라 세지 않는다.
  3) 선 긋기: 로그 종가 → 가우시안 스무딩(σ=1) → z-정규화. 가격대·변동폭을 지우고 '모양'만 남긴다.
  4) 형 판정 (kospi200_pattern 과 같은 방식, 9형):
       ① 추세: 20거래일 수익률(마지막 종가/첫 종가−1)로 상승 / 보합 / 하락 (기준값은 템플릿 파일의 thresholds)
       ② 모양: 같은 추세의 템플릿들과 피어슨 상관 → 가장 높은 템플릿
       ③ 최고 상관이 0.7 미만이면 '미분류' (어느 형도 아님)
     템플릿 = 코스피200 구성종목의 최근 2년 20거래일 선을 추세별로 k-평균으로 묶은 대표 선 9개
     (data/pattern_templates.json ← kospi200_pattern/output/learned_templates.json).
  5) 그 사람의 캐릭터 = 매수들 중 가장 많이 나온 형 (미분류 제외, 동률이면 템플릿에 더 잘 맞은 형).
  6) 캐릭터 종목 = 지금 차트가 그 형으로 판정된 코스피200 종목, 상관 높은 순. 없으면 비워 둔다.
     코스피200 종목은 편입 0.80 이상 / 퇴출 0.75 이하 (한 번 들어온 종목은 0.75 를 넘는 동안 남는다 → sticky_keys).
  7) 매매별 닮은 종목(유사도 0~100) = 모양 80% + 출렁임 크기 20%
       모양 = (피어슨 상관 + DTW 유사도) / 2   ← DTW: 며칠 밀린 같은 모양도 비슷하다고 봄
       출렁임 크기 = 두 선의 (최고-최저)/평균 비율 중 작은 쪽 ÷ 큰 쪽

목차
  0. 설정   1. 선 만들기   2. 유사도   3. 형·캐릭터   4. 매수 뽑기   5. 매칭   6. 데이터 불러오기
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

# ════════════════════════════════════════════════════════════════════
# 0. 설정 — 숫자는 여기서만 바꾼다
# ════════════════════════════════════════════════════════════════════
HERE = Path(__file__).resolve().parent
BUNSUKKI = HERE.parent                      # 기능 1 폴더 (시세 캐시를 같이 씀)
PRICE_DIR = BUNSUKKI / "data" / "prices"
DATA_DIR = HERE / "data"
OUT_DIR = HERE / "output"


@dataclass(frozen=True)
class MatchConfig:
    window: int = 20            # 비교 구간: 20거래일 (템플릿 파일의 window 와 같아야 한다)
    sigma: float = 1.0          # 선 다듬기: 가우시안 스무딩 강도 (템플릿 학습 때와 같은 값)
    min_corr: float = 0.7       # 내 매수 선의 형 판정: 최고 상관이 이 값 미만이면 미분류
    enter_corr: float = 0.80    # 코스피200 종목 구성: 그 형이 아니던 종목은 상관이 이 값 이상이어야 편입
    exit_corr: float = 0.75     # 코스피200 종목 구성: 그 형이던 종목은 상관이 이 값 이하로 떨어지면 퇴출
    sticky_days: int = 60       # 편입·퇴출을 며칠 전부터 이어서 따질지 (거래일). 그 첫날은 편입 기준만 본다
    dtw_band: int = 3           # DTW가 허용하는 최대 날짜 밀림(거래일)
    w_shape: float = 0.8        # 매매별 유사도 = 모양 80% + 출렁임 크기 20%
    top_n: int = 10             # 캐릭터 종목 최대 개수 (화면은 3개)


@dataclass
class Settings:
    match: MatchConfig = field(default_factory=MatchConfig)


SETTINGS = Settings()


# ════════════════════════════════════════════════════════════════════
# 1. 선 만들기
# ════════════════════════════════════════════════════════════════════
def window_closes(px: pd.DataFrame, end_pos: int, cfg: MatchConfig | None = None) -> np.ndarray | None:
    """end_pos 행(포함)으로 끝나는 종가 window개. 모자라면 None."""
    cfg = cfg or SETTINGS.match
    start = end_pos - cfg.window + 1
    if start < 0 or end_pos >= len(px):
        return None
    return px["close"].to_numpy(dtype=float)[start:end_pos + 1]


def gauss_smooth(x: np.ndarray, sigma: float) -> np.ndarray:
    """가우시안 스무딩. scipy.ndimage.gaussian_filter1d(x, sigma, mode="nearest") 와 같은 값
    (반경 4σ, 양 끝은 끝값을 이어 붙임). Vercel 함수에 scipy 를 싣지 않으려고 numpy 로 쓴다."""
    r = int(4.0 * sigma + 0.5)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    return np.convolve(np.pad(x, r, mode="edge"), k / k.sum(), mode="valid")


def make_line(closes: np.ndarray, cfg: MatchConfig | None = None) -> dict:
    """종가 → {'raw': 실제 종가 window개, 'smooth': 다듬은 선(가격), 'z': 모양(z-정규화),
               'amp': 출렁임 크기, 'ret': 구간 수익률(마지막/첫 종가 − 1)}"""
    cfg = cfg or SETTINGS.match
    raw = closes[-cfg.window:]
    sm = gauss_smooth(np.log(raw), cfg.sigma)
    sd = sm.std()
    z = (sm - sm.mean()) / sd if sd > 0 else np.zeros_like(sm)
    amp = float((raw.max() - raw.min()) / raw.mean())
    return {"raw": raw, "smooth": np.exp(sm), "z": z, "amp": amp, "ret": float(raw[-1] / raw[0] - 1)}


# ════════════════════════════════════════════════════════════════════
# 2. 유사도
# ════════════════════════════════════════════════════════════════════
def dtw_rmse(a: np.ndarray, b: np.ndarray, band: int) -> float:
    """Sakoe-Chiba 띠 안에서의 DTW. 정렬된 짝들의 제곱오차 평균의 제곱근."""
    n, m = len(a), len(b)
    INF = np.inf
    cost = np.full((n + 1, m + 1), INF)
    steps = np.zeros((n + 1, m + 1))
    cost[0, 0] = 0.0
    for i in range(1, n + 1):
        lo, hi = max(1, i - band), min(m, i + band)
        for j in range(lo, hi + 1):
            d = (a[i - 1] - b[j - 1]) ** 2
            prev = ((cost[i - 1, j - 1], steps[i - 1, j - 1]), (cost[i - 1, j], steps[i - 1, j]),
                    (cost[i, j - 1], steps[i, j - 1]))
            c, s = min(prev, key=lambda x: x[0])
            cost[i, j] = c + d
            steps[i, j] = s + 1
    return float(np.sqrt(cost[n, m] / steps[n, m]))


def shape_score(za: np.ndarray, zb: np.ndarray, band: int | None = None) -> dict:
    """모양 점수(0~100). 피어슨 상관과 DTW를 반씩."""
    band = SETTINGS.match.dtw_band if band is None else band
    corr = float(np.corrcoef(za, zb)[0, 1]) if za.std() > 0 and zb.std() > 0 else 0.0
    corr_pct = max(corr, 0.0) * 100
    # z-정규화된 두 선이 서로 무관하면 RMSE ≈ √2, 똑같으면 0
    dtw_pct = max(0.0, 1 - dtw_rmse(za, zb, band) / np.sqrt(2)) * 100
    return {"corr": corr, "corr_pct": corr_pct, "dtw_pct": dtw_pct, "shape": (corr_pct + dtw_pct) / 2}


def similarity(la: dict, lb: dict, cfg: MatchConfig | None = None) -> dict:
    cfg = cfg or SETTINGS.match
    s = shape_score(la["z"], lb["z"], cfg.dtw_band)
    amp_sim = min(la["amp"], lb["amp"]) / max(la["amp"], lb["amp"]) if max(la["amp"], lb["amp"]) > 0 else 1.0
    s["amp_pct"] = amp_sim * 100
    s["score"] = cfg.w_shape * s["shape"] + (1 - cfg.w_shape) * s["amp_pct"]
    return s


# ════════════════════════════════════════════════════════════════════
# 3. 형 · 캐릭터
#    형 9개 = 코스피200 구성종목의 최근 2년 20거래일 선을 추세(상승/보합/하락)별로 k-평균으로 묶은 템플릿.
#    kospi200_pattern/select_n_patterns.py 가 만든 learned_templates.json 을 data/pattern_templates.json 으로 복사해 쓴다.
#    이름·캐릭터·카드 문구도 그 파일에 들어 있다 (원본은 kospi200_pattern/pattern_names.json).
#    판정 = 추세가 같은 템플릿 중 상관이 가장 높은 것, min_corr 미만이면 미분류 (classify_templates.py 와 같음).
# ════════════════════════════════════════════════════════════════════
@dataclass(frozen=True)
class Shape:
    key: str
    name: str          # 형 이름 (선 모양)
    character: str     # 삼국지 캐릭터
    title: str         # 카드 큰 제목 위 한 줄 ("○○하는")
    quote: str         # 카드 아래 대사
    desc: str          # 근거 설명 한 줄
    trend: str = ""    # 상승 / 보합 / 하락
    story: str = ""    # 캐릭터와 모양을 잇는 이야기


TEMPLATE_JSON = DATA_DIR / "pattern_templates.json"
NONE = "none"                                   # 미분류 (어느 템플릿과도 min_corr 미만)
# 템플릿 모양(desc) → 형 키, 매수 근거 한 줄. 템플릿을 다시 학습해 순서가 바뀌어도 모양이 같으면 같은 키가 붙는다.
_KEY_BY_DESC = {
    "상승-횡보-횡보": ("hold_high", "크게 오른 뒤 높은 곳에서 버티는 종목을 샀어요"),
    "횡보-상승-상승": ("late_surge", "오래 잠잠하다 막 치솟기 시작한 종목을 샀어요"),
    "상승-하락-횡보": ("spike_back", "올랐다가 되돌아와 쉬고 있는 종목을 샀어요"),
    "하락-상승-상승": ("u", "내려갔다가 바닥을 딛고 올라오는 종목을 샀어요"),
    "상승-횡보-하락": ("mountain", "올랐다가 다시 내려와 제자리로 온 종목을 샀어요"),
    "하락-하락-상승": ("v", "계속 내려가다 막판에 반등하기 시작한 종목을 샀어요"),
    "횡보-상승-하락": ("surge_drop", "뒤늦게 치솟았다가 바로 꺾인 종목을 샀어요"),
    "하락-횡보-횡보": ("crash_base", "크게 떨어진 뒤 바닥을 다지는 종목을 샀어요"),
    "횡보-하락-하락": ("breakdown", "잠잠하다 갑자기 떨어지는 종목을 샀어요"),
}


def _load_templates() -> tuple[list[Shape], dict[str, np.ndarray], tuple[float, float]]:
    if not TEMPLATE_JSON.exists():
        raise FileNotFoundError(f"{TEMPLATE_JSON} 없음 → kospi200_pattern/output/learned_templates.json 을 복사하세요")
    meta = json.loads(TEMPLATE_JSON.read_text(encoding="utf-8"))
    if meta["window"] != SETTINGS.match.window:
        raise ValueError(f"템플릿 구간 {meta['window']} ≠ 비교 구간 {SETTINGS.match.window}거래일")
    shapes, lines = [], {}
    for t in meta["templates"]:
        if t["desc"] not in _KEY_BY_DESC:
            raise ValueError(f"템플릿 모양 '{t['desc']}' 에 붙일 형 키가 없습니다 → chart_match._KEY_BY_DESC 에 추가하세요")
        key, why = _KEY_BY_DESC[t["desc"]]
        shapes.append(Shape(key, t.get("label", t["desc"]), t["name"], t.get("card_modifier", ""),
                            t.get("card_quote", ""), why, t["trend"], t.get("story", "")))
        v = np.array(t["shape"], dtype=float)
        lines[key] = (v - v.mean()) / v.std()
    lo, hi = meta["thresholds"]
    return shapes, lines, (float(lo), float(hi))


SHAPES, _TEMPLATES, THRESHOLDS = _load_templates()
SHAPE_BY_KEY = {s.key: s for s in SHAPES}
SHAPE_BY_KEY[NONE] = Shape(NONE, "미분류", "", "", "", "어느 형과도 충분히 닮지 않았어요")


def templates() -> dict[str, np.ndarray]:
    """형 키 → 템플릿 선(z-정규화, window개)"""
    return _TEMPLATES


def trend_of(ret: float) -> str:
    lo, hi = THRESHOLDS
    return "상승" if ret > hi else "하락" if ret < lo else "보합"


def classify(line: dict, cfg: MatchConfig | None = None) -> dict:
    """{'key': 형 키 또는 NONE(미분류), 'best': 기준과 상관없이 가장 닮은 형, 'corr': 그 상관,
        'fit': 상관×100 (0~100), 'trend': 추세, 'rule': 근거}"""
    cfg = cfg or SETTINGS.match
    tr = trend_of(line["ret"])
    n = len(line["z"])
    corr = {s.key: float(_TEMPLATES[s.key] @ line["z"] / n) for s in SHAPES if s.trend == tr}
    best = max(corr, key=corr.get)
    c = corr[best]
    key = best if c >= cfg.min_corr else NONE
    return {"key": key, "best": best, "corr": c, "fit": max(c, 0.0) * 100, "trend": tr,
            "rule": f"{tr}({line['ret']:+.1%}), {SHAPE_BY_KEY[best].name} 상관 {c:.2f}"
                    + ("" if key != NONE else f" < {cfg.min_corr} → 미분류")}


# ════════════════════════════════════════════════════════════════════
# 4. 매수 뽑기 — 포지션마다 첫 매수
# ════════════════════════════════════════════════════════════════════
_SIDE = {"매수": "BUY", "매도": "SELL", "BUY": "BUY", "SELL": "SELL", "B": "BUY", "S": "SELL"}


def first_buys(trades: pd.DataFrame) -> pd.DataFrame:
    """입력: code, datetime, side(매수/매도), qty → 출력: code, date (포지션을 연 매수일)"""
    tr = trades.copy()
    tr["code"] = tr["code"].astype(str).str.zfill(6)
    tr["date"] = pd.to_datetime(tr["datetime"]).dt.normalize()
    tr["side"] = tr["side"].map(lambda s: _SIDE.get(str(s).strip().upper(), _SIDE.get(str(s).strip())))
    tr["_o"] = (tr["side"] == "SELL").astype(int)
    tr = tr.sort_values(["datetime", "_o"])
    held: dict[str, float] = {}
    rows = []
    for t in tr.itertuples():
        q = held.get(t.code, 0.0)
        if t.side == "BUY":
            if q <= 1e-9:
                rows.append((t.code, t.date))
            held[t.code] = q + float(t.qty)
        else:
            held[t.code] = max(0.0, q - float(t.qty))
    return pd.DataFrame(rows, columns=["code", "date"]).drop_duplicates().reset_index(drop=True)


# ════════════════════════════════════════════════════════════════════
# 5. 매칭
# ════════════════════════════════════════════════════════════════════
def candidate_lines(prices: dict[str, pd.DataFrame], codes, asof: pd.Timestamp | None = None) -> tuple[dict, pd.Timestamp]:
    """코스피200 종목의 '기준일(전날)까지 20거래일' 선. 기준일 = 후보들 중 가장 최근 거래일.
    형 키(shape.key)는 편입 0.80 / 퇴출 0.75 기준(sticky_keys)으로 붙인다 (내 매수 선은 classify 의 0.7 그대로).
    기준일 시세가 없는 종목(거래정지·캐시 오래됨)은 뺀다."""
    codes = [c for c in codes if c in prices]
    asof = asof or last_closed_day(prices, codes)
    keys = sticky_keys(prices, codes, asof)
    out = {}
    for c in codes:
        px = prices[c]
        if asof not in px.index:
            continue
        closes = window_closes(px, px.index.get_loc(asof))
        if closes is not None:
            line = make_line(closes)
            out[c] = {"line": line, "shape": {**classify(line), "key": keys.get(c, NONE)}, "dates": px.index[px.index.get_loc(asof) - SETTINGS.match.window + 1:
                                                                          px.index.get_loc(asof) + 1]}
    return out, asof


def sticky_keys(prices: dict[str, pd.DataFrame], codes, asof: pd.Timestamp, cfg: MatchConfig | None = None) -> dict[str, str]:
    """코스피200 종목 구성용 형 판정 (편입·퇴출 기준이 다르다). 반환: {종목코드: 형 키 또는 NONE}
      · 전날 그 형이 아니던 종목: 가장 닮은 형과의 상관이 enter_corr(0.80) 이상이면 편입
      · 전날 그 형이던 종목: 가장 닮은 형이 그대로이고 상관이 exit_corr(0.75) 를 넘으면 유지, 이하이면 퇴출
      · 가장 닮은 형이 바뀌면(추세가 바뀐 경우 포함) 퇴출 — 새 형에는 편입 기준을 넘어야 들어간다
    전날 상태를 저장해 두지 않고, 기준일 앞 sticky_days 거래일부터 날마다 다시 따져서 구한다
    (어느 날을 다시 계산해도 같은 답이 나오고, 스냅샷이 빠진 날이 있어도 된다)."""
    cfg = cfg or SETTINGS.match
    out = {}
    for c in codes:
        px = prices.get(c)
        if px is None or asof not in px.index:
            continue
        end = px.index.get_loc(asof)
        closes = px["close"].to_numpy(dtype=float)
        state = NONE
        for pos in range(max(cfg.window - 1, end - cfg.sticky_days + 1), end + 1):
            sh = classify(make_line(closes[pos - cfg.window + 1:pos + 1]))
            keep = state == sh["best"] and sh["corr"] > cfg.exit_corr
            state = sh["best"] if keep or sh["corr"] >= cfg.enter_corr else NONE
        out[c] = state
    return out


def last_closed_day(prices: dict[str, pd.DataFrame], codes) -> pd.Timestamp:
    """기준일(전날) = 오늘(한국 시간)보다 앞선 가장 최근 거래일. 장중에 받은 오늘 시세는 종가가 아니라서 쓰지 않는다."""
    today = pd.Timestamp.now(tz="Asia/Seoul").normalize().tz_localize(None)
    return max(px.index[px.index < today].max() for c in codes if len((px := prices[c]).index[px.index < today]))


def buy_lines(buys: pd.DataFrame, prices: dict[str, pd.DataFrame]) -> tuple[list[dict], list[str]]:
    """매수마다 [20거래일 전 ~ 매수 전날] 선. 반환: (선 목록, 건너뛴 이유)"""
    out, skipped = [], []
    for b in buys.itertuples():
        px = prices.get(b.code)
        if px is None:
            skipped.append(f"{b.code} {b.date:%Y-%m-%d}: 시세 없음")
            continue
        pos = px.index.searchsorted(b.date)          # 매수일의 위치 → 그 하루 전까지가 비교 구간
        if pos >= len(px) or px.index[pos] != b.date:
            why = "시세 캐시 기간 밖" if pos >= len(px) or pos == 0 else "거래일이 아님"
            skipped.append(f"{b.code} {b.date:%Y-%m-%d}: {why}")
            continue
        closes = window_closes(px, pos - 1)
        if closes is None:
            skipped.append(f"{b.code} {b.date:%Y-%m-%d}: 매수 전 {SETTINGS.match.window}거래일 시세 부족")
            continue
        line = make_line(closes)
        out.append({"code": b.code, "date": b.date, "line": line, "shape": classify(line),
                    "dates": px.index[pos - SETTINGS.match.window:pos]})
    return out, skipped


def best_match(line: dict, cands: dict, exclude: set[str]) -> tuple[str, dict] | None:
    best = None
    for c, cd in cands.items():
        if c in exclude:
            continue
        s = similarity(line, cd["line"])
        if best is None or s["score"] > best[1]["score"]:
            best = (c, s)
    return best


def pick_type(buys: list[dict]) -> tuple[str, pd.DataFrame]:
    """가장 많이 나온 형 (미분류 제외). 동률이면 평균 템플릿 일치 점수가 높은 형.
    비율(share)의 분모는 미분류를 포함한 전체 매수. 전부 미분류면 기준 없이 가장 닮은 형으로 센다."""
    df = pd.DataFrame([{"key": b["shape"]["key"], "fit": b["shape"]["fit"]} for b in buys])
    if (df["key"] == NONE).all():
        df["key"] = [b["shape"]["best"] for b in buys]
    tab = df[df["key"] != NONE].groupby("key").agg(n=("fit", "size"), fit=("fit", "mean"))
    tab["share"] = tab["n"] / len(df)
    tab = tab.sort_values(["n", "fit"], ascending=False)
    return tab.index[0], tab


def analyze_user(trades: pd.DataFrame, prices: dict[str, pd.DataFrame], candidate_codes,
                 asof: pd.Timestamp | None = None, cfg: MatchConfig | None = None) -> dict:
    """
    반환 dict
      type        : 대표 형 키           type_table : 형별 매수 수·비율
      buys        : 매수마다 {code, date, line, shape, match(code, sim, shape)}   ← 매매별 1등 1종목
      picks       : '이 유형과 맞는 종목' [{code, score, from_buy(code, date), shape}]
      asof, skipped, n_candidates
    """
    cfg = cfg or SETTINGS.match
    buys_df = first_buys(trades)
    blines, skipped = buy_lines(buys_df, prices)
    if not blines:
        raise ValueError("비교할 수 있는 매수가 없습니다: " + "; ".join(skipped[:5]))
    cands, asof = candidate_lines(prices, candidate_codes, asof)
    my_codes = {b["code"] for b in blines}

    # ① 매매별: 내 매수 선과 제일 비슷한 코스피200 1종목 (그 매수 종목 자신은 제외)
    for b in blines:
        m = best_match(b["line"], cands, exclude={b["code"]})
        b["match"] = None if m is None else {"code": m[0], "sim": m[1], "shape": cands[m[0]]["shape"]}

    # ② 대표 형 → 지금 같은 형을 그리는 종목을, 내 그 형 매수 선들과의 최고 유사도 순으로
    tkey, table = pick_type(blines)
    mine = [b for b in blines if b["shape"]["key"] == tkey]
    pool = {c: cd for c, cd in cands.items() if cd["shape"]["key"] == tkey and c not in my_codes}
    same_type = True
    if not pool:                                   # 지금 그 형인 종목이 하나도 없으면 형 상관없이 유사도 순
        pool = {c: cd for c, cd in cands.items() if c not in my_codes}
        same_type = False
    picks = []
    for c, cd in pool.items():
        scored = [(similarity(b["line"], cd["line"]), b) for b in mine]
        s, b = max(scored, key=lambda x: x[0]["score"])
        picks.append({"code": c, "score": s["score"], "sim": s, "from_buy": (b["code"], b["date"]),
                      "shape": cd["shape"]})
    picks.sort(key=lambda p: p["score"], reverse=True)

    # ③ 캐릭터 포트폴리오(지금) + 캐릭터별 지난 20거래일 수익률 순위
    ports = type_portfolios(cands, n=cfg.top_n)
    for p in ports[tkey]:
        p["dates"], p["closes"] = recent_closes(prices[p["code"]], asof, PORTFOLIO.hold + 1)
    ranking = character_ranking(prices, candidate_codes, asof)

    return {"type": tkey, "type_table": table, "buys": blines, "picks": picks[:cfg.top_n],
            "picks_same_type": same_type, "candidates": cands, "asof": asof, "skipped": skipped,
            "n_candidates": len(cands), "portfolio": ports[tkey], "ranking": ranking}


# ════════════════════════════════════════════════════════════════════
# 5-2. 캐릭터 포트폴리오 · 수익률 순위
#    캐릭터 포트폴리오(종목 구성) = 지금 그 형으로 판정된 코스피200 종목 전부, 템플릿과 상관이 높은 순.
#    순위 = 20거래일 전에 그 시점 선으로 그 형이던 종목 전부를 같은 비중으로 사서 오늘(기준일)까지 들고 있었을 때의 수익률.
#    ※ '지금' 포트폴리오의 지난 20일 수익률로 순위를 매기면 안 된다. 지금 선 자체가 지난 20일 움직임이라
#      급등형(여포)이 항상 1등, 급락형(장비)이 항상 꼴찌가 되는 '답을 보고 푼 문제'가 된다.
# ════════════════════════════════════════════════════════════════════
@dataclass(frozen=True)
class PortfolioConfig:
    size: int = 3               # 그 형이 한 종목도 없던 날, 수익률 계산에 대신 쓰는 종목 수
    hold: int = 20              # 수익률 순위: 지난 20거래일


PORTFOLIO = PortfolioConfig()


def type_portfolios(cands: dict, n: int | None = None, never_empty: bool = False) -> dict[str, list[dict]]:
    """형마다 그 형으로 판정된 종목을 템플릿 상관 순으로 n개까지 (same_type=True). 모자라도 채우지 않는다.
    never_empty=True (수익률 순위용): 한 종목도 없는 형은 순위를 매길 수 없으므로, 기준에 못 미쳤지만
    가장 닮은 형이 이 형인 종목 → 추세와 상관없이 템플릿 상관이 높은 종목 순으로 n개를 채운다 (same_type=False)."""
    n = n or PORTFOLIO.size
    out = {}
    for s in SHAPES:
        rows = [{"code": code, "score": cd["shape"]["fit"], "same_type": True}
                for code, cd in cands.items() if cd["shape"]["key"] == s.key]
        rows.sort(key=lambda r: r["score"], reverse=True)
        if not rows and never_empty:
            T = _TEMPLATES[s.key]
            rest = [{"code": code, "score": max(float(T @ cd["line"]["z"] / len(T)), 0.0) * 100, "same_type": False,
                     "_near": cd["shape"]["key"] == NONE and cd["shape"]["best"] == s.key} for code, cd in cands.items()]
            rest.sort(key=lambda r: (r["_near"], r["score"]), reverse=True)
            rows = [{k: v for k, v in r.items() if k != "_near"} for r in rest]
        out[s.key] = rows[:n]
    return out


def character_ranking(prices: dict[str, pd.DataFrame], codes, asof: pd.Timestamp,
                      cfg: PortfolioConfig | None = None) -> list[dict]:
    """반환: 수익률 높은 순 [{key, ret, start, end, holdings:[{code, score, ret}]}]. holdings = 그날 그 형이던 종목 전부 (유사도순)"""
    cfg = cfg or PORTFOLIO
    codes = [c for c in codes if c in prices and asof in prices[c].index]
    cal = max((prices[c].index for c in codes), key=len)          # 거래일 달력
    cal = cal[cal <= asof]
    start = cal[-1 - cfg.hold]
    cands, _ = candidate_lines(prices, [c for c in codes if start in prices[c].index], start)
    days = cal[cal >= start]                                       # start ~ asof (hold+1일)
    out = []
    # 영웅 수익률 = 20거래일 전에 그 형으로 판정된 종목 '전부'를 같은 비중으로 산 결과.
    #   그날 그 형이 한 종목도 없으면 순위를 매길 수 없으니, 가장 닮은 cfg.size 종목으로 대신한다 (same_type=False).
    full = type_portfolios(cands, len(cands) or 1)
    fallback = type_portfolios(cands, cfg.size, never_empty=True)
    for key in fallback:
        rows = full[key] or fallback[key]
        hold, rel = [], []
        for r in rows:
            px = prices[r["code"]]["close"].reindex(days).ffill()
            hold.append({**r, "ret": float(px.iloc[-1] / px.iloc[0] - 1)})
            rel.append((px / px.iloc[0]).to_numpy())
        series = np.mean(rel, axis=0) - 1                          # 같은 비중으로 산 포트폴리오의 누적 수익률
        out.append({"key": key, "ret": float(series[-1]), "start": start, "end": asof, "holdings": hold,
                    "dates": list(days), "series": series.tolist()})
    return sorted(out, key=lambda r: r["ret"], reverse=True)


def recent_closes(px: pd.DataFrame, asof: pd.Timestamp, n: int) -> tuple[list, list]:
    """asof까지 최근 n거래일 종가 (화면의 종목 미니 그래프용)"""
    s = px.loc[:asof, "close"].iloc[-n:]
    return list(s.index), s.astype(float).tolist()


# ════════════════════════════════════════════════════════════════════
# 6. 데이터 불러오기
# ════════════════════════════════════════════════════════════════════
def load_prices(codes=None, price_dir: Path = PRICE_DIR) -> dict[str, pd.DataFrame]:
    files = sorted(price_dir.glob("*.csv"))
    if codes is not None:
        want = {str(c).zfill(6) for c in codes}
        files = [f for f in files if f.stem in want]
    return {f.stem: pd.read_csv(f, index_col="date", parse_dates=True) for f in files}


def load_names() -> dict[str, str]:
    m = {}
    for p in [BUNSUKKI / "data" / "universe.csv", BUNSUKKI / "data" / "name_code.csv", DATA_DIR / "kospi200.csv"]:
        if p.exists():
            df = pd.read_csv(p, dtype={"code": str})
            m.update({str(c).zfill(6): str(n) for c, n in zip(df["code"], df["name"])})
    return m


def load_candidate_codes() -> tuple[list[str], str]:
    """코스피200 목록(data/kospi200.csv)이 있으면 그걸, 없으면 시세 캐시 전체를 후보로. 반환: (코드, 출처 설명)"""
    p = DATA_DIR / "kospi200.csv"
    if p.exists():
        return pd.read_csv(p, dtype={"code": str})["code"].str.zfill(6).tolist(), "코스피200 구성종목"
    return sorted(f.stem for f in PRICE_DIR.glob("*.csv")), "시세 캐시 전체 (코스피200 목록 없음 → download_kospi200.py 실행 필요)"
