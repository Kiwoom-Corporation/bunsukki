"""
처음 한 번: PC에 있는 데이터를 Supabase로 올린다 (KRX 로그인 없이도 됨).

  - data/prices/*.csv, data/prices_raw/*.csv  → Storage prices/adj, prices/raw
  - 종목 마스터 (data/universe.csv, name_code.csv, similar_chart/data/kospi200.csv) → stocks 표
  - 시연 원장 3개 ('2차 프로젝트' 폴더의 거래내역_*.xlsx) → Storage ledgers/
  - 스냅샷 · 시연 계좌 분석

    $env:SUPABASE_URL = "https://xxxx.supabase.co"
    $env:SUPABASE_SECRET_KEY = "sb_secret_..."
    python -m batch.seed
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from service.cli import main as service_main  # noqa: E402
from service.store import SAMPLES, LocalStore, SupabaseStore  # noqa: E402

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def main():
    local, sb = LocalStore(), SupabaseStore()
    try:
        sb.check()
    except RuntimeError as e:
        sys.exit(f"✗ Supabase 점검 실패\n{e}")
    print(f"✓ Supabase 연결 OK ({sb.url})")

    names = local.stock_names()
    k200 = set(local.kospi200())
    sb.upsert_stocks([{"code": c, "name": n, "kospi200": c in k200} for c, n in names.items()])
    print(f"종목 {len(names)}개 (코스피200 {len(k200)})")

    t = time.time()
    for folder, raw in (("prices", False), ("prices_raw", True)):
        files = sorted((ROOT / "data" / folder).glob("*.csv"))

        def up(f):
            sb.put_object(f"prices/{'raw' if raw else 'adj'}/{f.name}", f.read_bytes())

        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(up, files))
        print(f"시세 {folder}: {len(files)}개")
    print(f"  {time.time() - t:.0f}s")

    for key, s in SAMPLES.items():
        p = local.ledger_dir / s["file"]
        if p.exists():
            sb.put_object(f"ledgers/{key}.xlsx", p.read_bytes(), XLSX)
            print(f"원장 {key} ← {p.name}")
        else:
            print(f"⚠ 원장 없음: {p}")

    service_main(["snapshot"])
    service_main(["samples"])


if __name__ == "__main__":
    main()
