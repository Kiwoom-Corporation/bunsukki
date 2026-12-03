"""
4단계: 시연 화면(HTML) 생성 → demo/index.html

    python scripts/04_build_demo.py                         # 가상 사용자 (실제 시세 위 봇 매매)
    python scripts/04_build_demo.py --csv data/내거래.csv    # 마이데이터 형식 체결 내역
    python scripts/04_build_demo.py --synthetic             # 합성 시세 (인터넷·캐시 없을 때)

분석 결과를 JSON으로 만들어 demo/template.html 의 /*__DATA__*/ 자리에 넣는다.
reports/real/runs.csv 가 있으면 검증 결과(재현율·오탐률)도 화면에 표시한다.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.bots import Bot, run_bot
from habit_analysis import SETTINGS, load_all, load_universe
from tools.demo import build_demo
from tools.synthetic import synthetic_prices, synthetic_universe

SAMPLE_USER = Bot("sample", "가상 사용자", "-", "B1", (0.04, 0.08), 0.05, combo=("chase", "early", "avgdown"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", help="마이데이터 형식 체결 내역 CSV (없으면 가상 사용자)")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--codes", help="가상 사용자가 매매할 종목코드, 쉼표 구분 (기본: 시총 상위 5)")
    ap.add_argument("--user", default="김키움")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    P, H = SETTINGS.period, SETTINGS.perf.horizon

    if args.synthetic:
        uni = synthetic_universe(5)
        prices = {c: synthetic_prices(c, P.data_start, P.sim_end) for c in uni["code"]}
    else:
        uni = load_universe()
        prices = load_all(uni["code"])
    names = dict(zip(uni["code"], uni["name"]))

    if args.csv:
        trades = pd.read_csv(args.csv, dtype={"code": str})
        source = "마이데이터"
    else:
        codes = args.codes.split(",") if args.codes else list(uni["code"][:5])
        trades = pd.concat([run_bot(SAMPLE_USER, prices[c], c, names[c], P.sim_start, P.sim_end,
                                    seed=args.seed + i, threshold=0.05)[0] for i, c in enumerate(codes)])
        source = "가상 사용자 (실제 시세 위 봇 매매)" if not args.synthetic else "가상 사용자 (합성 시세)"

    out, found = build_demo(trades, prices, names, args.user, source)
    print(f"시연 화면 생성: {out}")
    print(f"데이터: {source}, 체결 {len(trades)}건, 발견된 습관: {', '.join(found) or '없음'}")


if __name__ == "__main__":
    main()
