"""
1단계: 코스피200 시가총액 상위 30종목을 고르고 일봉을 받아 data/prices/ 에 저장.

    python scripts/01_download_prices.py
    python scripts/01_download_prices.py --date 20261130   # 유니버스 기준일 지정
    python scripts/01_download_prices.py --refresh         # 이미 받은 종목도 다시 받기

KRX 로그인 필요: PowerShell에서 $env:KRX_ID / $env:KRX_PW 를 먼저 설정하세요.
KRX 유니버스 조회가 실패해도 data/universe.csv 가 있으면 그 목록으로 진행합니다.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from habit_analysis import (KRX_LOGIN_HELP, SETTINGS, download_universe, get_universe, krx_login_ready,
                            load_universe, save_universe)

ap = argparse.ArgumentParser()
ap.add_argument("--date", help="유니버스 기준일 YYYYMMDD (기본: 최근 영업일)")
ap.add_argument("--refresh", action="store_true", help="캐시가 있어도 다시 다운로드")
args = ap.parse_args()

# 0) 로그인 사전 체크: 없으면 pandas 내부 에러 대신 바로 안내하고 종료
if not krx_login_ready():
    sys.exit(KRX_LOGIN_HELP)

P = SETTINGS.period
universe_csv = Path(__file__).resolve().parent.parent / "data" / "universe.csv"

print("① 코스피200 시가총액 상위 종목 조회")
try:
    uni = get_universe(args.date)
    save_universe(uni, universe_csv)
    print(f"   기준일 {uni.attrs.get('base_date')} / {len(uni)}종목 → {universe_csv}")
except RuntimeError as e:
    if not universe_csv.exists():
        sys.exit(f"   {e}\n   비상용 목록 {universe_csv} 도 없어서 중단합니다.")
    uni = load_universe(universe_csv)
    print(f"   ⚠ {e}\n   → 기존 목록 {universe_csv} ({len(uni)}종목)으로 진행합니다.")
print(uni.to_string(index=False))

print(f"\n② 일봉 다운로드 {P.data_start} ~ {P.sim_end}")
failed = download_universe(uni, P.data_start, P.sim_end, refresh=args.refresh)
if failed:
    print(f"\n실패 {len(failed)}종목: {failed}  → 같은 명령을 다시 실행하면 실패한 것만 다시 받습니다.")
else:
    print("\n완료. 이제 python scripts/02_run_validation.py 를 실행하세요.")
