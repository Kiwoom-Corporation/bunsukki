"""
영웅본색 API (FastAPI · Vercel Python 함수)

  GET  /api/health                 상태
  GET  /api/samples                시연 계좌 3개 요약 (계좌 선택 바텀시트)
  GET  /api/analyses/{id}          분석 결과 (id 또는 시연 계좌 키: namu / shinhan / hana)
  POST /api/analyze                거래원장 엑셀 업로드 → 분석 → {id, result}
  GET  /api/ranking                오늘(전날 기준) 캐릭터 20거래일 수익률 순위
  GET  /api/characters             캐릭터 9명 설명 + 캐릭터별 포트폴리오 + 순위 (순위 목록에서 캐릭터 눌렀을 때)
  GET  /api/stocks/{code}          종목 1년 일별 종가 (종목 구성 → 종목 상세 시트)
  GET  /api/characters/{key}/changes   그 캐릭터 종목 구성(유사도 TOP 10)의 날짜별 편입·제외 내역 (종목 구성 화면)

로컬 실행:  uvicorn api.index:app --reload --port 8000   (SUPABASE_URL 이 없으면 PC 파일로 동작)
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, File, Form, HTTPException, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from service.pipeline import analyze_ledger, characters_meta  # noqa: E402
from service.store import ASOF_FREEZE, SAMPLES, get_store  # noqa: E402

app = FastAPI(title="영웅본색 API", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])

store = get_store()
_snap = {"t": 0.0, "v": None}
_hist = {"t": 0.0, "v": None}
MAX_UPLOAD = 5 * 1024 * 1024


def snapshot():
    """스냅샷은 하루 한 번 바뀌므로 함수 인스턴스 안에서 10분 캐시"""
    if _snap["v"] is None or time.time() - _snap["t"] > 600:
        _snap["v"], _snap["t"] = store.latest_snapshot(), time.time()
    if not _snap["v"]:
        raise HTTPException(503, "오늘 데이터가 아직 준비되지 않았어요 (배치 실행 전)")
    return _snap["v"]


def _summary(row: dict) -> dict:
    r = row["result"]
    t = r["hero"]["type"]
    key = row.get("sample_key")
    s = SAMPLES.get(key, {})
    # 시연 계좌의 표시 이름은 저장된 결과가 아니라 SAMPLES 설정을 따른다 (이름을 바꾸면 배치 없이 바로 반영)
    return {"id": key or row["id"], "broker": s.get("broker") or row.get("broker") or r["account"]["broker"],
            "label": s.get("label") or row.get("label") or r["account"]["label"],
            "masked": s.get("masked") or r["account"]["masked"],
            "asof": r["asof"], "character": t["character"], "type": t["name"], "rank": t["rank"], "ret": t["ret"]}


@app.get("/api/health")
def health():
    snap = store.latest_snapshot()
    return {"ok": True, "asof": snap["asof"] if snap else None, "store": type(store).__name__}


@app.get("/api/samples")
def samples():
    return [_summary(r) for r in store.sample_analyses()]


@app.get("/api/analyses/{aid}")
def get_analysis(aid: str):
    row = store.get_analysis(aid)
    if not row:
        raise HTTPException(404, "분석 결과를 찾을 수 없어요")
    result = row["result"]
    s = SAMPLES.get(row.get("sample_key"))
    if s:                                      # 시연 계좌: 증권사·계좌명·끝자리는 SAMPLES 설정대로 보여 준다
        result = {**result, "account": {**result.get("account", {}), "broker": s["broker"], "label": s["label"],
                                        "masked": s["masked"]}}
    return {"id": row.get("sample_key") or row["id"], "result": result}


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...), broker: str = Form("직접 연결"), label: str = Form("거래원장")):
    if not (file.filename or "").lower().endswith((".xlsx", ".xls")):
        raise HTTPException(400, "엑셀(.xlsx) 거래원장만 올릴 수 있어요")
    data = await file.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "파일이 너무 커요 (5MB 이하)")
    try:
        result = analyze_ledger(data, store, snapshot(), broker=broker, label=label)
    except (ValueError, KeyError) as e:
        raise HTTPException(422, f"원장을 분석할 수 없어요: {e}")
    aid = store.save_analysis({"broker": broker, "label": label, "asof": result["asof"], "result": result})
    return {"id": aid, "result": result}


@app.get("/api/ranking")
def ranking():
    snap = snapshot()
    return {"asof": snap["asof"], "ranking": snap["ranking"]}


@app.get("/api/characters")
def characters():
    snap = snapshot()
    return {"asof": snap["asof"], "characters": characters_meta(), "portfolios": snap["portfolios"],
            "ranking": snap["ranking"]}


def portfolio_changes(history: list[dict], key: str) -> list[dict]:
    """최신순 [{asof, portfolios}] → 그 형(key) 종목 구성의 날짜별 편입·제외 (바뀐 날만, 최신순).
    형 기준이 바뀌기 전 스냅샷(형 구성이 지금과 다른 날)과는 비교하지 않는다."""
    out = []
    scheme = set((history[0].get("portfolios") or {}).keys()) if history else set()   # 지금 쓰는 형 9개의 key
    for cur, prev in zip(history, history[1:]):
        cp, pp = cur.get("portfolios") or {}, prev.get("portfolios") or {}
        if key not in cp or key not in pp:
            continue
        if set(cp.keys()) != scheme or set(pp.keys()) != scheme:
            continue          # 형 기준이 달랐던 날(예: 12/7 9형 템플릿으로 교체 전)과는 비교하지 않는다. key 이름이 같아도 기준이 다름
        a = {p["code"]: p["name"] for p in cp[key]}
        b = {p["code"]: p["name"] for p in pp[key]}
        added = [{"code": c, "name": n} for c, n in a.items() if c not in b]
        removed = [{"code": c, "name": n} for c, n in b.items() if c not in a]
        if added or removed:
            out.append({"date": str(cur["asof"])[:10], "added": added, "removed": removed})
    return out


@app.get("/api/characters/{key}/changes")
def character_changes(key: str):
    if _hist["v"] is None or time.time() - _hist["t"] > 600:      # 하루 한 번 바뀌므로 10분 캐시
        _hist["v"], _hist["t"] = store.snapshot_portfolios(), time.time()
    hist = _hist["v"] or []
    return {"key": key, "asof": str(hist[0]["asof"])[:10] if hist else None, "changes": portfolio_changes(hist, key)}


@app.get("/api/stocks/{code}")
def stock(code: str):
    """종목 상세 시트: 최근 1년(약 250거래일) 일별 종가와 전일 대비"""
    code = code.strip().upper()
    if not (len(code) == 6 and code.isalnum()):
        raise HTTPException(404, "종목을 찾을 수 없어요")
    df = store.prices([code]).get(code)
    if df is None or len(df) < 2:
        raise HTTPException(404, "이 종목의 시세가 아직 없어요")
    c = df["close"].dropna()
    if ASOF_FREEZE:
        c = c[c.index <= ASOF_FREEZE]                  # 기준일 고정: 그 뒤 시세는 보여 주지 않는다
    if len(c) < 2:
        raise HTTPException(404, "이 종목의 시세가 아직 없어요")
    c = c.tail(250)
    last, prev = float(c.iloc[-1]), float(c.iloc[-2])
    try:
        name = store.stock_names().get(code, code)
    except Exception:
        name = code
    return {"code": code, "name": name, "close": round(last), "prev": round(prev),
            "change": round(last - prev), "pct": round((last / prev - 1) * 100, 2),
            "dates": [d.strftime("%Y-%m-%d") for d in c.index], "closes": [round(float(v)) for v in c]}
