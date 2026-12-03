"""
습관 판정용 통계.

용어
- 기준선 p_i : 이벤트 i(매수 한 번/매도 한 번)가 '아무 날에나' 일어났다면 조건에 걸렸을 확률
- 관측 k     : 실제로 조건에 걸린 이벤트 수
- 기대 E     : Σ p_i  (우연이라면 평균적으로 걸렸을 개수)
- lift       : k / E   (1이면 우연 수준)
- 포아송 이항분포(Poisson binomial):
    이항분포는 n번 모두 같은 확률 p로 던지는 동전.
    종목마다 기준선이 달라서 이벤트마다 p_i가 다르면, 그 합의 분포가 포아송 이항분포다.
    모든 p_i가 같으면 정확히 이항분포와 같아진다.
- p값 : '습관 없음(H0)'이 참일 때 지금만큼 극단적인 k가 나올 확률
"""
from __future__ import annotations

import numpy as np


def poisson_binomial_pmf(ps) -> np.ndarray:
    """동적계획법(DP)으로 정확한 분포 계산. pmf[j] = P(성공 j번).  O(n²)이라 n≤수천이면 충분."""
    pmf = np.zeros(len(ps) + 1)
    pmf[0] = 1.0
    for i, p in enumerate(ps, start=1):
        # i번째 이벤트까지 봤을 때: 이번이 실패면 j 그대로, 성공이면 j-1 → j
        pmf[1:i + 1] = pmf[1:i + 1] * (1 - p) + pmf[0:i] * p
        pmf[0] *= (1 - p)
    return pmf


def tail_pvalue(ps, k: int, tail: str) -> float:
    """tail='greater': P(X ≥ k) — 조건에서 유독 많이 함 / tail='less': P(X ≤ k) — 조건에서 유독 안 함"""
    pmf = poisson_binomial_pmf(np.asarray(ps, dtype=float))
    p = pmf[k:].sum() if tail == "greater" else pmf[:k + 1].sum()
    return float(min(1.0, max(0.0, p)))
