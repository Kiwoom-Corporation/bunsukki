"""핵심 로직 단위 테스트:  python tests/test_core.py"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from habit_analysis import (apply_date_shift, adjust_to_adjusted_prices, check_ledger, detect_date_shift,
                            poisson_binomial_pmf, position_timeline, round_trips_fifo, tail_pvalue)


def _trades(rows):
    return pd.DataFrame(rows, columns=["code", "name", "datetime", "side", "qty", "price"])


def test_fifo_split_sell():
    t = _trades([["005930", "삼성전자", "2026-03-02", "매수", 10, 10000],
                 ["005930", "삼성전자", "2026-03-09", "매수", 10, 9000],
                 ["005930", "삼성전자", "2026-03-20", "매도", 15, 11000]])
    trips, open_lots = round_trips_fifo(t)
    assert [(x.qty, x.buy_price) for x in trips] == [(10, 10000), (5, 9000)]
    assert open_lots["005930"][0][1] == 5


def test_timeline_episodes_first_buy_first_sell():
    # 1차 포지션: 매수 → 추가매수 → 분할매도 2번 → 0주 / 2차 포지션: 매수 → 매도
    t = _trades([["000001", "x", "2026-03-02", "매수", 10, 100], ["000001", "x", "2026-03-03", "매수", 10, 90],
                 ["000001", "x", "2026-03-05", "매도", 5, 110], ["000001", "x", "2026-03-06", "매도", 15, 120],
                 ["000001", "x", "2026-03-10", "매수", 3, 100], ["000001", "x", "2026-03-12", "매도", 3, 105]])
    tl = position_timeline(t, pd.bdate_range("2026-03-02", "2026-03-13"), "000001")
    assert tl.loc["2026-03-04", "avg_start"] == 95
    assert list(tl.index[tl.first_buy].strftime("%m-%d")) == ["03-02", "03-10"]
    assert list(tl.index[tl.add_buy].strftime("%m-%d")) == ["03-03"]
    assert list(tl.index[tl.first_sell].strftime("%m-%d")) == ["03-05", "03-12"]   # 3/6 두 번째 매도는 제외
    assert tl.loc["2026-03-05", "pre_first_sell"] and not tl.loc["2026-03-06", "pre_first_sell"]
    assert tl.loc["2026-03-10", "ep"] == 2 and np.isnan(tl.loc["2026-03-09", "ep"])


def test_poisson_binomial_equals_binomial():
    from scipy.stats import binom
    assert np.allclose(poisson_binomial_pmf([0.1] * 20), binom.pmf(range(21), 20, 0.1))
    assert abs(tail_pvalue([0.1] * 20, 8, "greater") - binom.sf(7, 20, 0.1)) < 1e-12


def test_ledger_settlement_and_split():
    from tools.synthetic import synthetic_prices
    rng = np.random.default_rng(0)
    codes = [f"90000{i}" for i in range(6)]
    prices = {c: synthetic_prices(c, "20240101", "20261130") for c in codes}
    rows = []
    for c in codes:
        px, idx = prices[c], prices[c].index
        for _ in range(6):
            i = int(rng.integers(100, len(idx) - 30))
            for side, k in [("매수", i), ("매도", i + int(rng.integers(3, 15)))]:
                p, q = rng.uniform(px.low.iloc[k], px.high.iloc[k]), 2
                if c == "900005":
                    p, q = p * 5, 1             # 이후 1:5 분할된 종목: 당시 실제가 = 수정주가 × 5
                rows.append(dict(code=c, name=c, datetime=idx[k + 2] + pd.Timedelta(hours=10),   # 결제일(T+2)
                                 side=side, qty=q, price=round(p), amount=round(p) * q))
    t = pd.DataFrame(rows)
    k, _ = detect_date_shift(t, prices)
    assert k == 2
    fixed, logs = adjust_to_adjusted_prices(apply_date_shift(t, prices, k), prices)
    assert len(logs) == 12 and not check_ledger(fixed, prices)
    assert detect_date_shift(apply_date_shift(t, prices, 2), prices)[0] == 0


def test_reverse_split_fractional_qty():
    # 주식 병합 종목: 당시 실제가가 수정주가의 1/5 → 1주가 0.2주로 환산돼도 분석이 돌아가야 함 (이전: 0으로 나누기 에러)
    from habit_analysis import analyze
    from tools.synthetic import synthetic_prices
    px = synthetic_prices("900001", "20230101", "20261130")
    idx = px.index
    rows = []
    for i in range(300, 600, 20):
        for side, k in [("매수", i), ("매도", i + 5)]:
            p = (px.low.iloc[k] + px.high.iloc[k]) / 2 / 5
            rows.append(dict(code="900001", name="x", datetime=idx[k] + pd.Timedelta(hours=10), side=side, qty=1,
                             price=p, amount=p))
    t = pd.DataFrame(rows)
    fixed, logs = adjust_to_adjusted_prices(t, {"900001": px})
    assert len(logs) == len(t) and abs(fixed["qty"].iloc[0] - 0.2) < 1e-9
    res = analyze(fixed, {"900001": px})
    from habit_analysis import HABITS
    assert len(res) == len(HABITS) == 15


def test_raw_price_exact_adjustment():
    # 원주가 ÷ 수정주가 = 1.17(합병·유상증자형), 1.5(무상증자형) — 예전 정수 추정으로는 못 맞추는 비율
    from habit_analysis import _in_range, prepare_ledger
    from tools.synthetic import synthetic_prices
    rng = np.random.default_rng(1)
    prices, raws, rows = {}, {}, []
    for c, f_before in [("900011", 1.17), ("900012", 1.5), ("900013", 1.0)]:
        adj = synthetic_prices(c, "20220101", "20261130")
        event = adj.index[500]
        f = pd.Series(np.where(adj.index < event, f_before, 1.0), index=adj.index)
        raw = adj.copy()
        for col in ["open", "high", "low", "close"]:
            raw[col] = (adj[col] * f).round()
        prices[c], raws[c] = adj, raw
        for _ in range(8):
            i = int(rng.integers(300, 700))
            for side, k in [("매수", i), ("매도", i + int(rng.integers(3, 10)))]:
                p = round(rng.uniform(raw.low.iloc[k], raw.high.iloc[k]))
                rows.append(dict(code=c, name=c, datetime=raw.index[k + 2] + pd.Timedelta(hours=10),  # 결제일(T+2)
                                 side=side, qty=10, price=p, amount=p * 10))
    t = pd.DataFrame(rows)
    old, _ = prepare_ledger(None, prices, date_shift=2, trades=t)
    assert check_ledger(old, prices)                       # 예전 방식: 범위 밖 거래가 남음
    new, info = prepare_ledger(None, prices, trades=t, raw_prices_by_code=raws)
    assert info["date_shift"] == 2                          # 원주가로 날짜 자동 판별 성공
    assert not check_ledger(new, prices)                    # 모든 거래가 수정주가 범위 안
    assert info["exact_codes"] == ["900011", "900012", "900013"]
    assert np.allclose((new["price"] * new["qty"]).sum(), (t["price"] * t["qty"]).sum())   # 금액은 그대로


def test_dust_positions_close():
    # 환산 비율 차이(1.5000 vs 1.4998)로 생긴 0.0067주 찌꺼기는 닫고, 진짜 부분매도(10주 남김)는 그대로
    from habit_analysis import drop_unmatched_sells
    t = _trades([["000001", "x", "2026-03-02", "매수", 45.0, 2250],
                 ["000001", "x", "2026-03-09", "매도", 44.9933, 2200],      # 찌꺼기 0.0067주 → 전량 매도
                 ["000002", "y", "2026-03-02", "매수", 100.0, 1000],
                 ["000002", "y", "2026-03-09", "매도", 90.0, 1100],         # 진짜 부분매도 → 10주 남김
                 ["000003", "z", "2026-03-02", "매수", 10.0, 500],
                 ["000003", "z", "2026-03-09", "매도", 10.00004, 520]])     # 아주 조금 넘침 → 로그 없이 맞춤
    t["amount"] = t["qty"] * t["price"]
    out, logs = drop_unmatched_sells(t)
    assert out.loc[1, "qty"] == 45.0 and abs(out.loc[1, "amount"] - 44.9933 * 2200) < 1e-6
    assert out.loc[3, "qty"] == 90.0
    assert out.loc[5, "qty"] == 10.0 and not logs


def test_buy_baseline_is_in_period_share():
    """매수 습관의 기준선 = 분석 기간 안에서 그 종목이 조건에 걸린 날의 비율 (매수일 이전 250일이 아님)"""
    from habit_analysis import HABIT_BY_ID, SETTINGS, analyze, build_frames, event_baselines
    assert SETTINGS.stat.buy_baseline == "pooled"
    assert all(h.baseline == "pooled" for h in HABIT_BY_ID.values() if h.event == "first_buy")
    days = pd.bdate_range("2025-01-01", periods=400)
    rng = np.random.default_rng(0)
    close = 10000 * np.exp(np.cumsum(rng.normal(0, 0.03, len(days))))
    px = pd.DataFrame({"open": close * 0.99, "high": close * 1.02, "low": close * 0.97, "close": close,
                       "volume": 1000}, index=days)
    px.index.name = "date"
    rows = []
    for i in range(100, 380, 20):                       # 20거래일마다 사서 5거래일 뒤 판다
        rows += [["900100", "t", days[i], "매수", 10, float(px["open"].iloc[i])],
                 ["900100", "t", days[i + 5], "매도", 10, float(px["open"].iloc[i + 5])]]
    tr = _trades(rows)
    tr["amount"] = tr["qty"] * tr["price"]
    start, end = days[100], days[385]
    df = build_frames(tr, {"900100": px}, start, end)["900100"]
    h = HABIT_BY_ID["B1"]
    p, hit = event_baselines(h, df)
    inp = df[df["valid"] & df["in_period"]]
    expected = (inp["prev_ret1"] >= SETTINGS.th.chase_daily_jump).mean()
    assert len(p) == 14 and np.allclose(p, expected) and 0 < expected < 1
    res = analyze(tr, {"900100": px}, start, end)
    assert abs(res.loc["B1", "base_rate"] - expected) < 1e-12


if __name__ == "__main__":
    for f in [test_fifo_split_sell, test_timeline_episodes_first_buy_first_sell,
              test_poisson_binomial_equals_binomial, test_ledger_settlement_and_split,
              test_reverse_split_fractional_qty, test_raw_price_exact_adjustment,
              test_dust_positions_close, test_buy_baseline_is_in_period_share]:
        f(); print("✓", f.__name__)
