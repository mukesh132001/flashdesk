"""Pure statistical risk measures (no market or position knowledge -> easy to unit test)."""
from __future__ import annotations

import numpy as np
from scipy.stats import norm

from .config import ES_HORIZON, LH_BUCKETS


def hs_var(pnl: np.ndarray, alpha: float) -> float:
    """Historical-simulation VaR as a positive loss number (linear-interpolated quantile)."""
    return float(-np.quantile(np.asarray(pnl, dtype=float), 1.0 - alpha))


def hs_es(pnl: np.ndarray, alpha: float) -> float:
    """Expected shortfall: average loss in the worst (1-alpha) tail, fractional last obs."""
    x = np.sort(np.asarray(pnl, dtype=float))
    k = (1.0 - alpha) * len(x)
    m = int(np.floor(k))
    tail = x[:m].sum() + (k - m) * (x[m] if m < len(x) else 0.0)
    return float(-tail / k)


def parametric_var(sens: np.ndarray, cov: np.ndarray, alpha: float) -> float:
    """Delta-normal VaR: z_alpha * sqrt(s' Sigma s) (zero mean)."""
    s = np.asarray(sens, dtype=float)
    return float(norm.ppf(alpha) * np.sqrt(max(s @ cov @ s, 0.0)))


def component_var(sens: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Euler allocation of parametric volatility: shares that sum to 1 (by factor)."""
    s = np.asarray(sens, dtype=float)
    var = s @ cov @ s
    if var <= 0:
        return np.zeros_like(s)
    return s * (cov @ s) / var


def lh_scaled_es(es_by_bucket: list[float], lh: list[int] = LH_BUCKETS, base: int = ES_HORIZON) -> float:
    """FRTB liquidity-horizon cascade (MAR33.4):

    ES = sqrt( sum_j ( ES_T(P, j) * sqrt((LH_j - LH_{j-1}) / T) )^2 ),  LH_0 = 0, T = 10,
    where ES_T(P, j) shocks only risk factors whose liquidity horizon is >= LH_j.
    """
    total, prev = 0.0, 0
    for es_j, lh_j in zip(es_by_bucket, lh):
        total += (es_j * np.sqrt((lh_j - prev) / base)) ** 2
        prev = lh_j
    return float(np.sqrt(total))


def backtest_zone(exceptions: int) -> str:
    from .config import BACKTEST_AMBER_MAX, BACKTEST_GREEN_MAX
    if exceptions <= BACKTEST_GREEN_MAX:
        return "GREEN"
    if exceptions <= BACKTEST_AMBER_MAX:
        return "AMBER"
    return "RED"


def frtb_plus_factor(exceptions: int) -> float:
    from .config import BACKTEST_GREEN_MAX, FRTB_PLUS_FACTOR
    if exceptions <= BACKTEST_GREEN_MAX:
        return 0.0
    return FRTB_PLUS_FACTOR.get(exceptions, 0.50)
