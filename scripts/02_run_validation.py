"""
2단계: 봇 12종 × 종목 30개 검증 → reports/ 에 리포트 생성.

    python scripts/02_run_validation.py              # 실제 시세 (01번 먼저 실행)
    python scripts/02_run_validation.py --synthetic  # 합성 시세 (코드 동작 확인용)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.bots import BOT_BY_KEY, BOTS, run_bot
from habit_analysis import REPORT_DIR, SETTINGS, load_all, load_universe
from tools.synthetic import synthetic_prices, synthetic_universe
from tools.report import plot_trades, write_report
from tools.validate import run_validation, summarize

ap = argparse.ArgumentParser()
ap.add_argument("--synthetic", action="store_true", help="합성 시세로 실행")
ap.add_argument("--seed", type=int, default=42)
args = ap.parse_args()

P = SETTINGS.period
if args.synthetic:
    uni = synthetic_universe()
    prices = {c: synthetic_prices(c, P.data_start, P.sim_end) for c in uni["code"]}
    source, out_dir = "synthetic", REPORT_DIR / "synthetic"
else:
    uni = load_universe()
    prices = load_all(uni["code"])
    missing = set(uni["code"]) - set(prices)
    if missing:
        sys.exit(f"시세가 없는 종목이 있습니다: {sorted(missing)} → 01_download_prices.py를 먼저 실행하세요.")
    source, out_dir = "pykrx", REPORT_DIR / "real"

names = dict(zip(uni["code"], uni["name"]))
print(f"검증 실행: 봇 {len(BOTS)}종 × {len(prices)}종목 × 빈도 2종 × 구간 4종 ({source}) — 몇 분 걸립니다")
runs = run_validation(prices, names, seed=args.seed)
summary = summarize(runs)

# 예시 차트: 시가총액 1위 종목 위의 추격매수 봇 (최근 1년)
code = uni["code"].iloc[0]
bot = BOT_BY_KEY["chase"]
trades, _ = run_bot(bot, prices[code], code, names[code], P.sim_start, P.sim_end, args.seed)
recent_start = prices[code].index[-250]
out_dir.mkdir(parents=True, exist_ok=True)
plot_trades(prices[code], trades, f"{names[code]} 위의 {bot.name} 매매 (최근 1년)",
            out_dir / "example_chase.png", start=recent_start)

path = write_report(summary, runs, out_dir, source, uni, example_png="example_chase.png")
for act, m in summary["matrices"].items():
    print(f"[{act}]\n" + m.round(2).to_string())
print(summary["by_n"].pivot(index="bot", columns="min_n", values="rate").round(2).to_string())
print(f"\n전체 재현율 {summary['overall_recall']:.1%} / 랜덤 봇 오탐률 {summary['fpr_any']:.1%}")
print(f"리포트: {path}")
