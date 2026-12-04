"""
chart_match.py — 유사 차트 종목 찾기 (기능 2, 한 파일 버전)

내가 산 종목의 '매수 직전 20거래일' 차트를 선 하나로 긋고,
  ① 그 선이 무슨 형(횡보 후 급등형, V자 반등형 …)인지 판정해서 삼국지 캐릭터로 바꾸고
  ② 코스피200 종목의 '지금(전날까지) 20거래일' 선과 비교해 제일 비슷한 종목을 찾는다.

    from chart_match import analyze_user
    result = analyze_user(trades_df, prices_by_code, names, candidates)

────────────────────────────────────────────────────────────────────
원칙
  1) 구간: 내 매수는 [매수일 20거래일 전 ~ 매수 전날], 코스피200은 [기준일 20거래일 전 ~ 기준일(전날)].
     둘 다 '전날 종가까지'라서 같은 조건으로 비교된다. (기능 1과 같은 '미래 참조 없음' 원칙)
  2) 매수 단위: 포지션(0주 → 보유 → 0주)마다 첫 매수 1건. 물타기·분할매수는 같은 선이라 세지 않는다.
  3) 선 긋기: 종가를 3일 이동평균으로 다듬고(잔파도 제거), z-정규화(가격대·변동폭 제거)해서 '모양'만 남긴다.
  4) 유사도(0~100) = 모양 80% + 출렁임 크기 20%
       모양 = (피어슨 상관 + DTW 유사도) / 2   ← DTW: 며칠 밀린 같은 모양도 비슷하다고 봄
       출렁임 크기 = 두 선의 (최고-최저)/평균 비율 중 작은 쪽 ÷ 큰 쪽  ← +3% 완만한 상승과 +40% 폭등을 구분
  5) 형 판정: 실제 시세 20거래일 선 수만 개를 모양끼리 자동으로 묶은 10개 군집(데이터로 찾은 형)의
     대표 선 중 가장 가까운 것. 사람이 정한 기준값 없이, 군집화와 같은 거리로 판정한다.
  6) 그 사람의 캐릭터 = 매수들 중 가장 많이 나온 형 (동률이면 대표 선에 더 잘 맞은 형).
  7) '이 유형과 맞는 종목' = 지금 차트가 같은 형인 코스피200 종목을, 내 그 형 매수 선들과의 최고 유사도 순으로.
     내가 산 종목 자신은 후보에서 뺀다.

목차
  0. 설정   1. 선 만들기   2. 유사도   3. 형·캐릭터   4. 매수 뽑기   5. 매칭   6. 데이터 불러오기
"""
from __future__ import annotations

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
    window: int = 20            # 비교 구간: 20거래일 (30일과 변별력은 같고, 화면의 '20거래일 수익률'과 기간을 맞춤.
                                #  60일은 1등 유사도 80점 이상이 49%→28%로 떨어져 부적합)
    smooth: int = 3             # 선 다듬기: 3일 이동평균
    dtw_band: int = 3           # DTW가 허용하는 최대 날짜 밀림(거래일)
    w_shape: float = 0.8        # 유사도 = 모양 80% + 출렁임 크기 20%
    top_n: int = 10             # '이 유형과 맞는 종목' 최대 개수 (화면은 3개 + 더보기)


@dataclass
class Settings:
    match: MatchConfig = field(default_factory=MatchConfig)


SETTINGS = Settings()


# ════════════════════════════════════════════════════════════════════
# 1. 선 만들기
# ════════════════════════════════════════════════════════════════════
def window_closes(px: pd.DataFrame, end_pos: int, cfg: MatchConfig | None = None) -> np.ndarray | None:
    """end_pos 행(포함)으로 끝나는 종가. 다듬기용으로 앞쪽 (smooth-1)일을 더 가져온다. 모자라면 None."""
    cfg = cfg or SETTINGS.match
    need = cfg.window + cfg.smooth - 1
    start = end_pos - need + 1
    if start < 0 or end_pos >= len(px):
        return None
    return px["close"].to_numpy(dtype=float)[start:end_pos + 1]


def make_line(closes: np.ndarray, cfg: MatchConfig | None = None) -> dict:
    """종가 → {'raw': 실제 종가 window개, 'smooth': 다듬은 선, 'z': 모양(z-정규화), 'amp': 출렁임 크기}"""
    cfg = cfg or SETTINGS.match
    k = cfg.smooth
    sm = np.convolve(closes, np.ones(k) / k, mode="valid")[-cfg.window:]
    raw = closes[-cfg.window:]
    sd = sm.std()
    z = (sm - sm.mean()) / sd if sd > 0 else np.zeros_like(sm)
    amp = float((raw.max() - raw.min()) / raw.mean())
    return {"raw": raw, "smooth": sm, "z": z, "amp": amp}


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
#    형 = 실제 시세 20거래일 선(109종목, 2018~2026, 5거래일 간격)을 k-평균으로 10개로 묶은 군집.
#    대표 선(군집 평균)은 data/shape_centroids.csv 에 있고, research/cluster_shapes.py --save 로 다시 만든다.
#    판정 = 대표 선 10개 중 z-정규화 선과의 거리가 가장 가까운 것 (군집화 때와 같은 기준).
# ════════════════════════════════════════════════════════════════════
@dataclass(frozen=True)
class Shape:
    key: str
    name: str          # 형 이름 (선 모양)
    character: str     # 삼국지 캐릭터
    title: str         # 카드 큰 제목 위 한 줄 ("○○하는")
    quote: str         # 카드 아래 대사
    desc: str          # 근거 설명 한 줄


SHAPES: list[Shape] = [
    Shape("breakout", "횡보 후 급등형", "여포", "급등하는 주식에 돌격하는", "생각은 나중에, 일단 돌격이다",
          "잠잠하던 종목이 막 치솟기 시작할 때 샀어요"),
    Shape("stair_up", "계단식 상승형", "관우", "바닥을 딛고 오르는 길만 걷는", "정도(正道)를 걷는 자는 흔들리지 않는다",
          "바닥에서 올라와 위에 자리 잡은 종목을 샀어요"),
    Shape("rest_top", "상승 후 쉬어가기형", "조조", "오르다 숨 고를 때 낚아채는", "때가 오면 놓치지 않는다",
          "크게 오른 뒤 높은 곳에서 숨 고르는 종목을 샀어요"),
    Shape("v", "V자 반등형", "조자룡", "바닥에서 튀어 오를 때 뛰어드는", "위기 속에서도 길은 있다",
          "빠르게 빠졌다가 곧바로 반등하는 V자에서 샀어요"),
    Shape("u", "U자 둥근바닥형", "제갈량", "둥근 바닥을 끝까지 기다리는", "모든 것은 계획대로",
          "천천히 둥글게 바닥을 다진 뒤 회복하는 U자(컵)에서 샀어요"),
    Shape("crash_base", "급락 후 바닥다지기형", "순욱", "폭풍이 지나간 뒤 조용히 들어가는", "서두르지 않고 바닥을 확인한다",
          "크게 떨어진 뒤 바닥을 다지는 종목을 샀어요"),
    Shape("spike_back", "급등 후 되돌림형", "초선", "화려한 고점의 유혹에 끌리는", "아름다운 것엔 가시가 있는 법",
          "확 치솟았다가 되돌아오는 종목을 샀어요"),
    Shape("mountain", "산 모양형", "유비", "올랐다 내려온 종목을 다시 품는", "떠난 것도 언젠가 돌아온다",
          "올랐다가 다시 내려와 제자리로 온 종목을 샀어요"),
    Shape("slide_stop", "하락 후 멈춤형", "동탁", "내리막 끝 종목을 끌어안는", "싸게 샀으니 내 것이다",
          "계속 내려가다 멈춘 종목을 샀어요"),
    Shape("breakdown", "횡보 후 급락형", "장비", "급락하는 주식에 뛰어드는", "떨어지면 더 산다, 겁은 없다",
          "잠잠하다 갑자기 떨어지는 종목을 샀어요"),
]
SHAPE_BY_KEY = {s.key: s for s in SHAPES}
CENTROID_CSV = DATA_DIR / "shape_centroids.csv"
_CENTROIDS: dict[str, np.ndarray] | None = None


def centroids() -> dict[str, np.ndarray]:
    """형 키 → 대표 선(z-정규화, window개). 처음 부를 때 data/shape_centroids.csv 에서 읽는다."""
    global _CENTROIDS
    if _CENTROIDS is None:
        if not CENTROID_CSV.exists():
            raise FileNotFoundError(f"{CENTROID_CSV} 없음 → python similar_chart/research/cluster_shapes.py --save")
        df = pd.read_csv(CENTROID_CSV, index_col="key")
        if df.shape[1] != SETTINGS.match.window:
            raise ValueError(f"대표 선 길이 {df.shape[1]} ≠ 비교 구간 {SETTINGS.match.window}거래일 → 군집화를 다시 돌리세요")
        _CENTROIDS = {k: df.loc[k].to_numpy(dtype=float) for k in df.index}
    return _CENTROIDS


def classify(line: dict) -> dict:
    """{'key': 형 키, 'fit': 대표 선과의 모양 점수(0~100), 'rule': 근거}"""
    C = centroids()
    dist = {k: float(((line["z"] - c) ** 2).sum()) for k, c in C.items()}
    key = min(dist, key=dist.get)
    fit = shape_score(line["z"], (C[key] - C[key].mean()) / C[key].std())["shape"]
    raw = line["raw"]
    return {"key": key, "fit": fit, "rule": f"대표 선 일치 {fit:.0f}점, {len(raw)}일 {raw[-1] / raw[0] - 1:+.1%}"}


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
    기준일 시세가 없는 종목(거래정지·캐시 오래됨)은 뺀다."""
    codes = [c for c in codes if c in prices]
    asof = asof or last_closed_day(prices, codes)
    out = {}
    for c in codes:
        px = prices[c]
        if asof not in px.index:
            continue
        closes = window_closes(px, px.index.get_loc(asof))
        if closes is not None:
            line = make_line(closes)
            out[c] = {"line": line, "shape": classify(line), "dates": px.index[px.index.get_loc(asof) - SETTINGS.match.window + 1:
                                                                          px.index.get_loc(asof) + 1]}
    return out, asof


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
    """가장 많이 나온 형. 동률이면 평균 템플릿 일치 점수가 높은 형."""
    df = pd.DataFrame([{"key": b["shape"]["key"], "fit": b["shape"]["fit"]} for b in buys])
    tab = df.groupby("key").agg(n=("fit", "size"), fit=("fit", "mean"))
    tab["share"] = tab["n"] / tab["n"].sum()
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
#    캐릭터 포트폴리오 = 그 형의 대표 선과 모양이 가장 비슷한 코스피200 3종목 (같은 비중).
#    순위 = 20거래일 전에 그 시점 선으로 포트폴리오를 짜서 오늘(기준일)까지 들고 있었을 때의 수익률.
#    ※ '지금' 포트폴리오의 지난 20일 수익률로 순위를 매기면 안 된다. 지금 선 자체가 지난 20일 움직임이라
#      급등형(여포)이 항상 1등, 급락형(장비)이 항상 꼴찌가 되는 '답을 보고 푼 문제'가 된다.
# ════════════════════════════════════════════════════════════════════
@dataclass(frozen=True)
class PortfolioConfig:
    size: int = 3               # 캐릭터 포트폴리오 종목 수
    hold: int = 20              # 수익률 순위: 지난 20거래일


PORTFOLIO = PortfolioConfig()


def type_portfolios(cands: dict, n: int | None = None) -> dict[str, list[dict]]:
    """형마다 대표 선과의 모양 점수 순으로 종목 n개. 그 형으로 판정된 종목이 먼저, 모자라면 나머지에서 점수 순."""
    n = n or PORTFOLIO.size
    C = centroids()
    out = {}
    for key, c in C.items():
        cz = (c - c.mean()) / c.std()
        rows = [{"code": code, "score": shape_score(cd["line"]["z"], cz)["shape"],
                 "same_type": cd["shape"]["key"] == key} for code, cd in cands.items()]
        rows.sort(key=lambda r: (r["same_type"], r["score"]), reverse=True)
        out[key] = rows[:n]
    return out


def character_ranking(prices: dict[str, pd.DataFrame], codes, asof: pd.Timestamp,
                      cfg: PortfolioConfig | None = None) -> list[dict]:
    """반환: 수익률 높은 순 [{key, ret, start, end, holdings:[{code, score, ret}]}]"""
    cfg = cfg or PORTFOLIO
    codes = [c for c in codes if c in prices and asof in prices[c].index]
    cal = max((prices[c].index for c in codes), key=len)          # 거래일 달력
    cal = cal[cal <= asof]
    start = cal[-1 - cfg.hold]
    cands, _ = candidate_lines(prices, [c for c in codes if start in prices[c].index], start)
    days = cal[cal >= start]                                       # start ~ asof (hold+1일)
    out = []
    for key, rows in type_portfolios(cands, cfg.size).items():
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
