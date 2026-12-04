"""
코스피200 구성종목 목록 + 최근 시세 받기 (KRX 로그인 필요: $env:KRX_ID / $env:KRX_PW)

    python similar_chart/download_kospi200.py              # 목록 저장 + 시세가 없거나 오래된 종목만 받기
    python similar_chart/download_kospi200.py --refresh    # 전 종목 다시 받기

- 목록 → similar_chart/data/kospi200.csv
- 시세 → bunsukki/data/prices/ (기능 1과 같은 캐시. 수정주가)
  캐시가 기준일보다 오래된 종목은 처음부터 통째로 다시 받는다
  (뒤에만 이어 붙이면 그 사이 액면분할 등으로 수정주가 기준이 달라질 수 있음).
  시작일 = 2020-08-01과 받아 둔 캐시의 시작일 중 이른 날 (과거 시세를 잘라 먹지 않음).
- 장중에 돌려도 괜찮다: 오늘 데이터는 받아 두지만, 유사 차트 비교는 항상 '어제까지'만 쓴다.
"""
import argparse
import sys
import time
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from habit_analysis import (KRX_LOGIN_HELP, SETTINGS, cache_path, download_prices, get_universe, krx_login_ready,
                            save_prices)

ap = argparse.ArgumentParser()
ap.add_argument("--date", help="기준일 YYYYMMDD (기본: 가장 가까운 영업일)")
ap.add_argument("--refresh", action="store_true")
args = ap.parse_args()
if not krx_login_ready():
    sys.exit(KRX_LOGIN_HELP)

from pykrx import stock

base = args.date or stock.get_nearest_business_day_in_a_week()
uni = get_universe(base, top_n=250)                  # 코스피200 전체 (구성종목 수보다 크게)
(HERE / "data").mkdir(exist_ok=True)
uni.to_csv(HERE / "data" / "kospi200.csv", index=False, encoding="utf-8-sig")
print(f"코스피200 {len(uni)}종목 (기준일 {base}) → similar_chart/data/kospi200.csv")

target = pd.Timestamp(base)
failed = []
for r in uni.itertuples():
    p = cache_path(r.code)
    start = SETTINGS.period.data_start
    if p.exists():
        dates = pd.read_csv(p, usecols=["date"])["date"]
        if pd.Timestamp(dates.iloc[-1]) >= target and not args.refresh:
            continue
        # 이미 받아 둔 기간이 더 길면 그 시작일부터 받는다 (기능 1·실제 원장용 과거 시세가 잘리지 않게)
        start = min(start, pd.Timestamp(dates.iloc[0]).strftime("%Y%m%d"))
    try:
        df = download_prices(r.code, start, base)
        if df.empty:
            raise RuntimeError("빈 데이터")
        save_prices(r.code, df)
        print(f"  ✓ {r.code} {r.name} (~{df.index.max():%Y-%m-%d})")
    except Exception as e:
        print(f"  ✗ {r.code} {r.name}: {type(e).__name__}: {e}")
        failed.append(r.code)
    time.sleep(0.5)
print(f"완료. 실패 {len(failed)}종목" + (f": {', '.join(failed)}" if failed else ""))
