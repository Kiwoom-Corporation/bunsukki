"""
3단계: 마이데이터 형식 체결 내역 CSV를 분석해 습관을 알려 줌.

    python scripts/03_analyze_mydata.py data/sample_mydata.csv
    python scripts/03_analyze_mydata.py --make-sample            # 가상 사용자 체결 내역 생성
    python scripts/03_analyze_mydata.py --make-sample --synthetic

CSV 컬럼: code, name, datetime, side(매수/매도), qty, price, amount
가상 사용자 = 추격매수 + 조급한 익절 습관을 가진 사람이 5종목을 매매한 것
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from habit_analysis import (DATA_DIR, SETTINGS, analyze, describe, describe_performance, habit_performance,
                            load_all, load_universe, round_trips_fifo, trips_to_frame)
from tools.bots import Bot, run_bot
from tools.synthetic import synthetic_prices, synthetic_universe


# 추격매수(진입) + 조급한 익절(청산) 두 습관을 다 가진 가상 사용자 (습관 70% / 랜덤 30%)
SAMPLE_USER = Bot("sample", "가상 사용자", "-", "B1", (0.04, 0.08), 0.05, combo=("chase", "early"))


ap = argparse.ArgumentParser()
ap.add_argument("csv", nargs="?", default=str(DATA_DIR / "sample_mydata.csv"))
ap.add_argument("--make-sample", action="store_true")
ap.add_argument("--synthetic", action="store_true")
args = ap.parse_args()
P = SETTINGS.period

if args.synthetic:
    uni = synthetic_universe(5)
    prices = {c: synthetic_prices(c, P.data_start, P.sim_end) for c in uni["code"]}
else:
    uni = load_universe()
    prices = load_all(uni["code"])

if args.make_sample:
    parts = [run_bot(SAMPLE_USER, prices[c], c, n, P.sim_start, P.sim_end, seed=i, threshold=0.05)[0]
             for i, (c, n) in enumerate(zip(uni["code"][:5], uni["name"][:5]))]
    sample = pd.concat(parts).sort_values("datetime")
    Path(args.csv).parent.mkdir(parents=True, exist_ok=True)
    sample.to_csv(args.csv, index=False, encoding="utf-8-sig")
    print(f"가상 체결 내역 {len(sample)}건 → {args.csv}")

trades = pd.read_csv(args.csv, dtype={"code": str})
trips, open_lots = round_trips_fifo(trades)
tf = trips_to_frame(trips)
print(f"\n체결 {len(trades)}건 → FIFO 라운드트립 {len(tf)}건, 미청산 종목 {len(open_lots)}개")
print(f"평균 보유 {tf['holding_days'].mean():.1f}일, 승률 {(tf['ret'] > 0).mean():.0%}, "
      f"평균 수익률 {tf['ret'].mean():+.2%}")

res = analyze(trades, prices)
pd.set_option("display.width", 200)
print("\n" + res[["name", "n", "k", "base_rate", "obs_rate", "lift", "p_value", "verdict"]]
      .round({"base_rate": 3, "obs_rate": 3, "lift": 2, "p_value": 5}).to_string())
print("\n[습관 판정]\n" + "\n".join(describe(res)))

perf = habit_performance(trades, prices)
print(f"\n[습관별 성과]  ★ = 습관으로 판정됨")
print("\n".join(describe_performance(perf, res["verdict"])))
out = Path(args.csv).with_name(Path(args.csv).stem + "_result.csv")
res.join(perf.drop(columns=["name", "side"]), rsuffix="_perf").to_csv(out, encoding="utf-8-sig")
print(f"\n결과 표 저장: {out}")
