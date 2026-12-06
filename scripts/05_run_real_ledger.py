"""
5단계: 실제 거래원장(엑셀)으로 분석하고 시연 화면 생성.

    python scripts/05_run_real_ledger.py data/real_ledger.xlsx --user 홍길동

순서
  ① 엑셀 읽기, 모르는 종목명은 pykrx로 종목코드 찾기 (찾은 코드는 data/name_code.csv 에 저장)
  ② 시세 받기: 없는 종목, 또는 받아 둔 기간이 앞·뒤로 짧은 종목 (KRX_ID/KRX_PW 필요). 못 받는 종목은 제외
     ②-2 원주가 받기 (data/prices_raw/): 원장 가격 → 수정주가 환산 비율을 날짜별로 정확히 구하는 데 씀
  ③ 보정: 결제일→체결일 자동 판별, 수정주가 환산, 산 기록 없는 매도 제외 → data/real_trades_fixed.csv
  ④ 데이터 점검: 거래단가가 그날 저가~고가 안에 있는지
  ⑤ 습관 판정 + 성과
  ⑥ demo/real.html 생성
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from habit_analysis import (DATA_DIR, KRX_LOGIN_HELP, SETTINGS, analyze, cache_path, check_ledger, describe,
                            describe_performance, download_universe, habit_performance, krx_login_ready,
                            load_all, load_prices, prepare_ledger, read_ledger, resolve_codes, save_name_codes)
from tools.demo import build_demo

ap = argparse.ArgumentParser()
ap.add_argument("xlsx")
ap.add_argument("--sheet", default="거래원장")
ap.add_argument("--user", default="팀원")
ap.add_argument("--date-shift", type=int, help="날짜를 N거래일 앞으로 당김 (지정하지 않으면 자동 판별)")
ap.add_argument("--no-adjust", action="store_true", help="수정주가 환산을 하지 않음")
args = ap.parse_args()
P = SETTINGS.period

print("① 거래원장 읽기")
raw = read_ledger(args.xlsx, args.sheet, strict=False)
print(f"   {len(raw)}건, {raw['name'].nunique()}종목, {raw['datetime'].min():%Y-%m-%d} ~ {raw['datetime'].max():%Y-%m-%d}")

unknown = raw.loc[raw["code"].isna()].groupby("name")["datetime"].min()
if len(unknown):
    print(f"   종목코드를 모르는 종목 {len(unknown)}개 → pykrx로 찾기 (이름이 정확히 같은 종목만)")
    if not krx_login_ready():
        sys.exit(KRX_LOGIN_HELP)
    found, missing_names = resolve_codes(unknown.to_dict())
    save_name_codes(found)
    raw["code"] = raw["code"].fillna(raw["name"].map(found))
    print(f"   찾음 {len(found)}개 → {DATA_DIR / 'name_code.csv'} 에 저장")
    if missing_names:
        n_drop = raw["name"].isin(missing_names).sum()
        print(f"   ⚠ 못 찾은 종목 {len(missing_names)}개({n_drop}건) 제외: {', '.join(missing_names)}")
        print("     (코드를 알면 data/name_code.csv 에 '종목명,코드' 를 추가하고 다시 실행)")
raw = raw.dropna(subset=["code"]).reset_index(drop=True)
names = dict(zip(raw["code"], raw["name"]))

print("② 시세 확인 (지표 계산과 예전 방식 기준선 비교를 위해 첫 거래 약 1년 전부터 받음)")
first = raw.groupby("code")["datetime"].min()
last = raw.groupby("code")["datetime"].max().dt.normalize()
need_start = {c: (d - pd.Timedelta(days=400)).normalize() for c, d in first.items()}
todo = []
for c in names:
    if not cache_path(c).exists():
        todo.append(c)
        continue
    cached = load_prices(c).index
    if cached[0] > need_start[c] + pd.Timedelta(days=15):
        todo.append(c)                                     # 앞쪽이 짧음 (기준선용 1년 치 부족) → 더 길게 다시 받기
    elif cached[-1] < last[c]:
        todo.append(c)                                     # 뒤쪽이 짧음 (받아 둔 뒤에 한 거래가 있음) → 최신까지 다시 받기
if todo:
    print(f"   새로 받거나 기간을 늘릴 종목 {len(todo)}개")
    if not krx_login_ready():
        sys.exit(KRX_LOGIN_HELP)
    start = min(min(need_start[c] for c in todo), pd.Timestamp(P.data_start)).strftime("%Y%m%d")
    end = max(pd.Timestamp(P.sim_end), raw["datetime"].max() + pd.Timedelta(days=60)).strftime("%Y%m%d")
    failed = download_universe(pd.DataFrame({"code": todo, "name": [names[c] for c in todo]}), start, end, refresh=True)
    if failed:
        print(f"   ⚠ 시세를 못 받은 종목 {len(failed)}개는 제외하고 진행 (상장폐지 등): {', '.join(names[c] for c in failed)}")
else:
    print("   모든 종목 시세 있음")
prices = load_all(list(names))

print("②-2 원주가 확인 (원장 가격을 수정주가로 정확히 환산하는 데 씀: 원주가 ÷ 수정주가)")
raw_todo = []
for c in prices:
    if not cache_path(c, raw=True).exists():
        raw_todo.append(c)
        continue
    ri = load_prices(c, raw=True).index
    if ri[0] > first[c].normalize() - pd.Timedelta(days=7) or ri[-1] < last[c]:   # 결제일→체결일로 당길 여유 포함
        raw_todo.append(c)                                 # 거래 기간을 덮지 못함 → 다시 받기
if raw_todo:
    print(f"   원주가를 새로 받을 종목 {len(raw_todo)}개")
    if krx_login_ready():
        start = (min(first[c] for c in raw_todo) - pd.Timedelta(days=10)).strftime("%Y%m%d")
        end = max(pd.Timestamp(P.sim_end), raw["datetime"].max() + pd.Timedelta(days=10)).strftime("%Y%m%d")
        download_universe(pd.DataFrame({"code": raw_todo, "name": [names[c] for c in raw_todo]}), start, end,
                          refresh=True, raw=True)
    else:
        print("   ⚠ KRX 로그인 정보가 없어 원주가를 받지 못함 → 그 종목은 예전 방식(분할 비율 추정)으로 환산")
else:
    print("   모든 종목 원주가 있음")
raw_prices = load_all(list(prices), raw=True)

print("③ 날짜 보정 (원장 날짜가 체결일인지 결제일인지 가격으로 판별)")
try:
    trades, info = prepare_ledger(args.xlsx, prices, args.sheet, args.date_shift, not args.no_adjust, trades=raw,
                                  raw_prices_by_code=raw_prices)
except ValueError as e:
    sys.exit(f"   ✗ {e}\n   원장을 확인하거나 --date-shift 로 직접 지정하세요.")
if info["no_price"]:
    print(f"   시세가 없어 제외한 종목: {', '.join(info['no_price'])}")
if "date_rates" in info:
    print("   " + " / ".join(f"{k}거래일 전 {r:.0%}" for k, r in info["date_rates"].items()))
k = info["date_shift"]
print("   → 원장 날짜 = 체결일 (보정 없음)" if k == 0 else f"   → 원장 날짜 = 결제일로 판단, {k}거래일 앞으로 당겨 체결일로 보정")
n_exact = len(set(info["exact_codes"]) & set(trades["code"]))     # 산 기록 없는 매도로 빠진 종목은 세지 않음
print(f"   수정주가 환산: 원주가로 정확히 {n_exact}종목 / 원주가 없이 추정 {trades['code'].nunique() - n_exact}종목")
if info["adjust_logs"]:
    print("   환산한 거래 (액면분할·증자·합병 등):\n" + "\n".join("     " + l for l in info["adjust_logs"]))
if info["unmatched_logs"]:
    print(f"   산 기록 없는 매도 {len(info['unmatched_logs'])}건 제외 (원장 시작 전에 산 주식 등):")
    print("\n".join("     " + l for l in info["unmatched_logs"]))
out_csv = DATA_DIR / "real_trades_fixed.csv"
trades.to_csv(out_csv, index=False, encoding="utf-8-sig")
print(f"   보정된 원장 → {out_csv}")

print("④ 데이터 점검 (거래단가가 그날 저가~고가 안에 있는지)")
warns = check_ledger(trades, prices)
print("   이상 없음" if not warns else "\n".join("   ⚠ " + w for w in warns))

print("⑤ 습관 판정 (포지션마다 첫 매수·첫 매도 기준)")
res = analyze(trades, prices)
pd.set_option("display.width", 200)
print(res[["name", "n", "k", "base_rate", "obs_rate", "lift", "p_value", "verdict"]]
      .round({"base_rate": 3, "obs_rate": 3, "lift": 2, "p_value": 5}).to_string())
print("\n".join(describe(res)))
perf = habit_performance(trades, prices)
print("\n[습관별 성과]  ★ = 습관으로 판정됨")
print("\n".join(describe_performance(perf, res["verdict"], min_n=1)))

print("⑥ 시연 화면")
out, found = build_demo(trades, prices, names, args.user, "실제 거래원장", ROOT / "demo" / "real.html")
print(f"   {out}  (발견된 습관: {', '.join(found) or '없음'})")
