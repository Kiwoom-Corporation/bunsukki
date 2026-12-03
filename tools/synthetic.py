"""
합성 시세 (개발용). 네트워크가 안 될 때 코드가 돌아가는지 확인하는 용도.
검증 리포트 숫자는 반드시 실제 시세(pykrx)로 다시 뽑아야 한다.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from habit_analysis import SETTINGS


def synthetic_prices(code: str, start: str, end: str, seed: int | None = None) -> pd.DataFrame:
    """
    기하 브라운 운동(GBM) + 변동성 국면 전환 + 가끔 점프.
    급등·급락·추세가 섞여야 습관 규칙이 발동하므로 단순 랜덤워크보다 조금 거칠게 만든다.
    """
    rng = np.random.default_rng(seed if seed is not None else int(code) % (2**32))
    dates = pd.bdate_range(pd.to_datetime(start), pd.to_datetime(end))
    n = len(dates)

    vol = np.where(rng.random(n) < 0.5, 0.015, 0.028)
    vol = pd.Series(vol).rolling(20, min_periods=1).mean().to_numpy()   # 국면이 며칠씩 유지되도록
    # 대형주 수준의 6년 성과(대략 -60%~+200%)가 나오도록 추세를 약하게, 변동성 손실(vol²/2)은 보정
    drift = rng.normal(0.0002, 0.0004) + 0.001 * np.sin(np.arange(n) / rng.uniform(40, 90)) + vol ** 2 / 2
    ret = drift + vol * rng.standard_normal(n)
    jumps = rng.random(n) < 0.02
    ret[jumps] += rng.choice([-1, 1], jumps.sum()) * rng.uniform(0.05, 0.12, jumps.sum())
    ret = np.clip(ret, -0.29, 0.29)    # 한국 가격제한폭 ±30%

    close = 50_000 * np.exp(np.cumsum(ret))
    open_ = close / np.exp(ret) * np.exp(rng.normal(0, 0.004, n))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.008, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.008, n)))
    df = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close,
                       "volume": rng.integers(100_000, 5_000_000, n)}, index=dates)
    df.index.name = "date"
    return df.round({"open": 0, "high": 0, "low": 0, "close": 0})


def synthetic_universe(top_n: int | None = None) -> pd.DataFrame:
    top_n = top_n or SETTINGS.universe.top_n
    codes = [f"{900000 + i:06d}" for i in range(top_n)]
    return pd.DataFrame({"code": codes, "name": [f"합성종목{i:02d}" for i in range(top_n)],
                         "market_cap": np.arange(top_n, 0, -1)})
