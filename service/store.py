"""
저장소. 같은 인터페이스로 PC(로컬 파일)와 배포(Supabase)를 바꿔 끼운다.

  LocalStore     bunsukki/data/prices, prices_raw, name_code.csv … (개발·검증용)
  SupabaseStore  Storage 버킷 + Postgres 표 (Vercel API·GitHub Actions 배치)

Supabase 구조 (supabase/schema.sql)
  Storage  prices/adj/{code}.csv   수정주가 일봉 (date,open,high,low,close,volume)
           prices/raw/{code}.csv   원주가 일봉 (거래원장 환산용)
           ledgers/{key}.xlsx      시연용 거래원장 (비공개)
  Table    stocks(code, name, market, kospi200)
           snapshots(asof, payload jsonb)                매일 배치가 계산한 코스피200 선·포트폴리오·순위
           analyses(id, sample_key, broker, label, asof, result jsonb, created_at)
외부 패키지 없이 표준 라이브러리(urllib)로 REST를 부른다 — Vercel 번들을 작게 유지.
"""
from __future__ import annotations

import io
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# 기준일 고정 (시연용): 이 날짜 뒤의 스냅샷·시세는 쓰지 않는다 → 순위·종목 구성·변경 내역이 모두 이 날 기준에서 멈춘다.
# 풀려면 환경변수 HERO_ASOF_FREEZE 를 빈 값으로 (Vercel · GitHub Actions 둘 다), 또는 아래 기본값을 "" 로.
ASOF_FREEZE = os.environ.get("HERO_ASOF_FREEZE", "2026-12-03").strip()

import pandas as pd

from . import ROOT

COLUMNS = ["open", "high", "low", "close", "volume"]


def normalize_name(name: str) -> str:
    """원장 종목명 → 종목 마스터 이름. 공백·'보통주'·'(주)' 차이를 없앤다."""
    s = re.sub(r"\s+", "", str(name))
    s = re.sub(r"\(주\)|㈜", "", s)
    s = re.sub(r"보통주$", "", s)
    return s.upper()


def _read_price_csv(data: bytes | str | Path) -> pd.DataFrame:
    src = io.BytesIO(data) if isinstance(data, bytes) else data
    df = pd.read_csv(src, index_col="date", parse_dates=True)
    return df[COLUMNS]


def _hint(code: int, body: bytes, path: str) -> str:
    low = body.lower()
    if b"42501" in low or b"permission denied for table" in low:
        return ("표 권한이 없어요. SQL Editor 에서 실행: grant usage on schema public to service_role; "
                "grant select, insert, update, delete on table public.stocks, public.snapshots, public.analyses "
                "to service_role;")
    if code in (401, 403) and (b"api key" in low or b"apikey" in low or b"jwt" in low or b"invalid" in low):
        return "키가 틀렸어요. SUPABASE_SECRET_KEY 에 sb_secret_… 전체(눈 아이콘으로 펼친 값)를 넣었는지 확인"
    if code == 404 or b"pgrst205" in low or b"does not exist" in low or b"could not find the table" in low:
        return "표가 없어요. Supabase SQL Editor 에서 supabase/schema.sql 을 먼저 실행"
    if path.startswith("/storage/") and (b"bucket" in low):
        return "Storage 버킷이 없어요. supabase/schema.sql 마지막 부분(버킷 생성)이 실행됐는지 확인"
    if code in (401, 403):
        return "권한이 없어요. Publishable key 가 아니라 Secret key 를 넣었는지 확인"
    return "Supabase 대시보드 → Logs 에서 자세한 내용을 확인"


class Store:
    def prices(self, codes, raw: bool = False) -> dict[str, pd.DataFrame]: ...
    def stock_names(self) -> dict[str, str]: ...                 # code → name
    def kospi200(self) -> list[str]: ...
    def latest_snapshot(self) -> dict | None: ...
    def save_snapshot(self, snap: dict) -> None: ...
    def snapshot_portfolios(self, limit: int = 60) -> list[dict]: ...   # 최신순 [{asof, portfolios}] (종목 구성 변경 내역)
    def ledger(self, key: str) -> bytes: ...
    def save_analysis(self, row: dict) -> str: ...
    def get_analysis(self, aid: str) -> dict | None: ...
    def sample_analyses(self) -> list[dict]: ...

    def name_to_code(self) -> dict[str, str]:
        return {normalize_name(n): c for c, n in self.stock_names().items()}


# ════════════════════════════════════════════════════════════════════
class LocalStore(Store):
    def __init__(self, root: Path = ROOT, ledger_dir: Path | None = None):
        self.root = Path(root)
        self.data = self.root / "data"
        self.cache = self.root / "service" / ".local"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.ledger_dir = Path(ledger_dir) if ledger_dir else self.root.parent

    def prices(self, codes, raw=False):
        d = self.data / ("prices_raw" if raw else "prices")
        out = {}
        for c in codes:
            p = d / f"{c}.csv"
            if p.exists():
                out[c] = _read_price_csv(p)
        return out

    def stock_names(self):
        m = {}
        for p in [self.data / "universe.csv", self.data / "name_code.csv",
                  self.root / "similar_chart" / "data" / "kospi200.csv", self.data / "stocks.csv"]:
            if p.exists():
                df = pd.read_csv(p, dtype={"code": str})
                m.update({str(c).zfill(6): str(n) for c, n in zip(df["code"], df["name"])})
        return m

    def kospi200(self):
        p = self.root / "similar_chart" / "data" / "kospi200.csv"
        return pd.read_csv(p, dtype={"code": str})["code"].str.zfill(6).tolist()

    def latest_snapshot(self):
        p = self.cache / "snapshot.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def save_snapshot(self, snap):
        (self.cache / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
        # 날짜별 포트폴리오만 따로 쌓아 둔다 (종목 구성 변경 내역용)
        hist = self.cache / "portfolios"
        hist.mkdir(parents=True, exist_ok=True)
        (hist / f"{snap['asof']}.json").write_text(
            json.dumps({"asof": snap["asof"], "portfolios": snap["portfolios"]}, ensure_ascii=False), encoding="utf-8")

    def snapshot_portfolios(self, limit=60):
        files = sorted((self.cache / "portfolios").glob("*.json"), reverse=True)
        files = [p for p in files if not ASOF_FREEZE or p.stem <= ASOF_FREEZE][:limit]
        rows = [json.loads(p.read_text(encoding="utf-8")) for p in files]
        if not rows:                                   # 이력이 아직 없으면 최신 스냅샷 하나만
            s = self.latest_snapshot()
            rows = [{"asof": s["asof"], "portfolios": s["portfolios"]}] if s else []
        return rows

    def ledger(self, key):
        return (self.ledger_dir / SAMPLES[key]["file"]).read_bytes()

    def save_analysis(self, row):
        aid = row.get("id") or row.get("sample_key") or os.urandom(8).hex()
        (self.cache / f"analysis_{aid}.json").write_text(json.dumps({**row, "id": aid}, ensure_ascii=False),
                                                       encoding="utf-8")
        return aid

    def get_analysis(self, aid):
        p = self.cache / f"analysis_{aid}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def sample_analyses(self):
        return [a for k in SAMPLES if (a := self.get_analysis(k))]


# ════════════════════════════════════════════════════════════════════
class SupabaseStore(Store):
    """SUPABASE_URL + SUPABASE_SECRET_KEY(sb_secret_…, 또는 예전 SUPABASE_SERVICE_ROLE_KEY) 환경변수.
    서버(API·배치)에서만 쓴다. 브라우저에 절대 넣지 않는다."""

    def __init__(self, url: str | None = None, key: str | None = None):
        self.url = (url or os.environ["SUPABASE_URL"]).rstrip("/")
        # 새 Secret key(sb_secret_…) 또는 예전 service_role 키(JWT) 둘 다 받는다
        self.key = key or os.environ.get("SUPABASE_SECRET_KEY") or os.environ["SUPABASE_SERVICE_ROLE_KEY"]

    # ── HTTP ──
    def _req(self, method, path, body=None, headers=None, raw=False):
        h = {"apikey": self.key, **(headers or {})}
        if not self.key.startswith("sb_"):            # 예전 JWT 키만 Authorization 헤더에도 (새 키는 apikey 헤더만)
            h["Authorization"] = f"Bearer {self.key}"
        data = None
        if body is not None:
            if isinstance(body, (bytes, bytearray)):
                data = bytes(body)
            else:
                data = json.dumps(body, ensure_ascii=False).encode("utf-8")
                h.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                out = r.read()
        except urllib.error.HTTPError as e:
            body = e.read()
            is_storage_get = method == "GET" and path.startswith("/storage/")
            if is_storage_get and (e.code == 404 or (e.code == 400 and b"not found" in body.lower())):
                return None                                  # 아직 없는 파일
            raise RuntimeError(f"Supabase {method} {path.split('?')[0]} → {e.code}: "
                               f"{body[:300].decode('utf-8', 'replace')}\n  → {_hint(e.code, body, path)}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"Supabase에 연결할 수 없어요 ({self.url}): {e.reason}\n"
                               f"  → SUPABASE_URL 이 https://<Project ID>.supabase.co 형태인지 확인") from None
        return out if raw else (json.loads(out) if out else None)

    def _rest(self, method, table, query="", body=None, prefer=None):
        hdr = {"Prefer": prefer} if prefer else None
        return self._req(method, f"/rest/v1/{table}{('?' + query) if query else ''}", body, hdr)

    def _get_object(self, path) -> bytes | None:
        return self._req("GET", f"/storage/v1/object/{urllib.parse.quote(path)}", raw=True)

    def put_object(self, path, data: bytes, content_type="text/csv"):
        self._req("POST", f"/storage/v1/object/{urllib.parse.quote(path)}", data,
                  {"Content-Type": content_type, "x-upsert": "true"}, raw=True)

    def check(self):
        """연결·키·표·버킷 점검 (seed 시작 전에)"""
        self._rest("GET", "stocks", "select=code&limit=1")
        for b in ("prices", "ledgers"):
            if self._req("GET", f"/storage/v1/bucket/{b}") is None:
                raise RuntimeError(f"Storage 버킷 '{b}' 가 없어요\n"
                                   "  → Supabase SQL Editor 에서 supabase/schema.sql 전체를 실행 (마지막 부분이 버킷 생성)")
        return True

    # ── 시세 ──
    def prices(self, codes, raw=False):
        codes = list(dict.fromkeys(codes))
        folder = "raw" if raw else "adj"

        def one(c):
            b = self._get_object(f"prices/{folder}/{c}.csv")
            return c, (_read_price_csv(b) if b else None)

        with ThreadPoolExecutor(max_workers=16) as ex:
            return {c: df for c, df in ex.map(one, codes) if df is not None}

    def list_prices(self, raw=False) -> list[str]:
        """Storage에 있는 시세 파일의 종목코드 목록"""
        folder, names, off = ("raw" if raw else "adj"), [], 0
        while True:
            page = self._req("POST", "/storage/v1/object/list/prices",
                             {"prefix": f"{folder}/", "limit": 1000, "offset": off,
                              "sortBy": {"column": "name", "order": "asc"}}) or []
            names += [x["name"] for x in page if x["name"].endswith(".csv")]
            if len(page) < 1000:
                return [n[:-4] for n in names]
            off += 1000

    def snapshot_dates(self) -> list[str]:
        return [r["asof"] for r in (self._rest("GET", "snapshots", "select=asof&order=asof.desc") or [])]

    def put_prices(self, code, df: pd.DataFrame, raw=False):
        buf = io.StringIO()
        df[COLUMNS].to_csv(buf, index_label="date", date_format="%Y-%m-%d")
        self.put_object(f"prices/{'raw' if raw else 'adj'}/{code}.csv", buf.getvalue().encode("utf-8"))

    # ── 종목 ──
    def stock_names(self):
        rows, start = [], 0
        while True:                                     # PostgREST는 한 번에 최대 1000행
            page = self._req("GET", "/rest/v1/stocks?select=code,name&order=code",
                             headers={"Range": f"{start}-{start + 999}"}) or []
            rows += page
            if len(page) < 1000:
                break
            start += 1000
        return {r["code"]: r["name"] for r in rows}

    def upsert_stocks(self, rows: list[dict]):
        for i in range(0, len(rows), 500):
            self._rest("POST", "stocks", "on_conflict=code", rows[i:i + 500],
                       "resolution=merge-duplicates,return=minimal")

    def kospi200(self):
        rows = self._rest("GET", "stocks", "select=code&kospi200=is.true") or []
        return [r["code"] for r in rows]

    # ── 스냅샷 ──
    def latest_snapshot(self):
        cut = f"&asof=lte.{ASOF_FREEZE}" if ASOF_FREEZE else ""
        rows = self._rest("GET", "snapshots", f"select=payload&order=asof.desc&limit=1{cut}") or []
        return rows[0]["payload"] if rows else None

    def save_snapshot(self, snap):
        self._rest("POST", "snapshots", "on_conflict=asof", [{"asof": snap["asof"], "payload": snap}],
                   "resolution=merge-duplicates,return=minimal")

    def snapshot_portfolios(self, limit=60):
        # 스냅샷 전체(선 200개)는 크니까 포트폴리오만 골라 받는다
        cut = f"&asof=lte.{ASOF_FREEZE}" if ASOF_FREEZE else ""
        return self._rest("GET", "snapshots",
                          f"select=asof,portfolios:payload->portfolios&order=asof.desc&limit={int(limit)}{cut}") or []

    # ── 원장·분석 ──
    def ledger(self, key):
        b = self._get_object(f"ledgers/{key}.xlsx")
        if b is None:
            raise FileNotFoundError(f"ledgers/{key}.xlsx 가 Supabase Storage에 없습니다 (batch/seed.py 실행)")
        return b

    def save_analysis(self, row):
        conflict = "sample_key" if row.get("sample_key") else "id"
        body = {k: v for k, v in row.items() if v is not None}
        out = self._rest("POST", "analyses", f"on_conflict={conflict}&select=id", [body],
                         "resolution=merge-duplicates,return=representation")
        return out[0]["id"]

    def get_analysis(self, aid):
        col = "id" if re.fullmatch(r"[0-9a-f-]{36}", aid) else "sample_key"
        rows = self._rest("GET", "analyses", f"select=*&{col}=eq.{urllib.parse.quote(aid)}&limit=1") or []
        return rows[0] if rows else None

    def sample_analyses(self):
        rows = self._rest("GET", "analyses",
                          "select=id,sample_key,broker,label,asof,result&sample_key=not.is.null") or []
        order = list(SAMPLES)
        return sorted(rows, key=lambda r: order.index(r["sample_key"]) if r["sample_key"] in order else 99)


# 시연용 계좌 3개 (원장 파일은 git에 올리지 않는다: 로컬은 '2차 프로젝트' 폴더, 배포는 Supabase Storage)
SAMPLES = {
    "namu": {"file": "거래내역_나무증권.xlsx", "broker": "키움증권", "label": "위탁종합", "masked": "8310"},   # 화면 표시만 키움증권(8310). 원장 파일·키는 그대로
    "shinhan": {"file": "거래내역_신한_마이데이터.xlsx", "broker": "신한투자증권", "label": "중개형ISA", "masked": "1093"},
    "hana": {"file": "거래내역_하나증권.xlsx", "broker": "하나증권", "label": "위탁종합", "masked": "7350"},
}


def get_store() -> Store:
    """SUPABASE_URL 이 있으면 Supabase, 없으면 로컬 파일."""
    return SupabaseStore() if os.getenv("SUPABASE_URL") else LocalStore()
