"""Model-health tests: VaR backtesting (traffic light) and the FRTB P&L attribution test."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from .config import (BACKTEST_DAYS, FRTB_DESK_MAX_EXC_99, FRTB_DESK_MAX_EXC_975, PLA_KS_AMBER,
                     PLA_KS_GREEN, PLA_SPEARMAN_AMBER, PLA_SPEARMAN_GREEN)
from .var import backtest_zone, frtb_plus_factor


# ------------------------------------------------------------------------------------
# Backtesting
# ------------------------------------------------------------------------------------
VAR_COLS = ["var99_hs", "var975_hs", "var99_fhs", "var975_fhs", "var99_ewma"]


def backtest_frame(desk_pnl: pd.DataFrame, risk: pd.DataFrame) -> pd.DataFrame:
    """Align P&L on day t with VaR estimated at EOD t-1 (previous calc date).

    desk_pnl: date, desk, hpl, rtpl[, apl]     risk: date, desk, var99_hs, var975_hs[, var99_fhs, ...]
    FRTB backtests both HPL and APL; the zone uses the larger of the two exception counts.
    """
    cols = [c for c in VAR_COLS if c in risk.columns]
    r = risk[["date", "desk"] + cols].sort_values(["desk", "date"]).copy()
    prev = [c.replace("_hs", "") + "_prev" if c.endswith("_hs") else c + "_prev" for c in cols]
    r[prev] = r.groupby("desk")[cols].shift(1)
    p = desk_pnl.copy()
    if "apl" not in p:
        p["apl"] = p["hpl"]
    bt = p.merge(r[["date", "desk"] + prev], on=["date", "desk"], how="inner")
    bt = bt.dropna(subset=["var99_prev"]).sort_values(["desk", "date"])
    bt["exception_99"] = bt["hpl"] < -bt["var99_prev"]
    bt["exception_975"] = bt["hpl"] < -bt["var975_prev"]
    bt["exception_99_apl"] = bt["apl"] < -bt["var99_prev"]
    bt["exception_975_apl"] = bt["apl"] < -bt["var975_prev"]
    bt["exception_99_rtpl"] = bt["rtpl"] < -bt["var99_prev"]
    if "var99_fhs_prev" in bt:
        bt["exception_99_fhs"] = bt["hpl"] < -bt["var99_fhs_prev"]
        bt["exception_975_fhs"] = bt["hpl"] < -bt["var975_fhs_prev"]
    if "var99_ewma_prev" in bt:
        bt["exception_99_ewma"] = bt["hpl"] < -bt["var99_ewma_prev"]
    return bt.reset_index(drop=True)


def backtest_summary(bt: pd.DataFrame, days: int = BACKTEST_DAYS) -> pd.DataFrame:
    rows = []
    for desk, g in bt.groupby("desk", sort=False):
        g = g.sort_values("date").tail(days)
        n99, n975 = int(g.exception_99.sum()), int(g.exception_975.sum())
        a99, a975 = int(g.exception_99_apl.sum()), int(g.exception_975_apl.sum())
        worst = max(n99, a99)
        row = dict(desk=desk, window_start=g.date.min(), window_end=g.date.max(), observations=len(g),
                   exceptions_99=n99, exceptions_975=n975, exceptions_99_apl=a99, exceptions_975_apl=a975,
                   zone=backtest_zone(worst), plus_factor=frtb_plus_factor(worst),
                   multiplier_mc=1.5 + frtb_plus_factor(worst),
                   frtb_desk_backtest_pass=(max(n99, a99) <= FRTB_DESK_MAX_EXC_99) and
                                           (max(n975, a975) <= FRTB_DESK_MAX_EXC_975),
                   exceptions_99_rtpl=int(g.exception_99_rtpl.sum()))
        if "exception_99_fhs" in g:
            f = int(g.exception_99_fhs.sum())
            row.update(exceptions_99_fhs=f, exceptions_975_fhs=int(g.exception_975_fhs.sum()), zone_fhs=backtest_zone(f))
        if "exception_99_ewma" in g:
            e = int(g.exception_99_ewma.sum())
            row.update(exceptions_99_ewma=e, zone_ewma=backtest_zone(e))
        rows.append(row)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------
# P&L attribution test
# ------------------------------------------------------------------------------------
def spearman(x: np.ndarray, y: np.ndarray) -> float:
    rx, ry = rankdata(x), rankdata(y)
    return float(np.corrcoef(rx, ry)[0, 1])


def ks_distance(x: np.ndarray, y: np.ndarray) -> float:
    """Two-sample Kolmogorov-Smirnov statistic: max |F_x(z) - F_y(z)| over the pooled sample."""
    x, y = np.sort(np.asarray(x, float)), np.sort(np.asarray(y, float))
    grid = np.concatenate([x, y])
    fx = np.searchsorted(x, grid, side="right") / len(x)
    fy = np.searchsorted(y, grid, side="right") / len(y)
    return float(np.max(np.abs(fx - fy)))


def pla_zone(rho: float, ks: float) -> str:
    if rho < PLA_SPEARMAN_AMBER or ks > PLA_KS_AMBER:
        return "RED"
    if rho >= PLA_SPEARMAN_GREEN and ks <= PLA_KS_GREEN:
        return "GREEN"
    return "AMBER"


def metric_zone(value: float, green_ok, red_bad) -> str:
    if red_bad(value):
        return "RED"
    return "GREEN" if green_ok(value) else "AMBER"


def pla_summary(desk_pnl: pd.DataFrame, days: int = BACKTEST_DAYS) -> pd.DataFrame:
    rows = []
    for desk, g in desk_pnl.groupby("desk", sort=False):
        g = g.sort_values("date").tail(days)
        rho, ks = spearman(g.hpl.to_numpy(), g.rtpl.to_numpy()), ks_distance(g.hpl.to_numpy(), g.rtpl.to_numpy())
        diff = (g.hpl - g.rtpl)
        rows.append(dict(desk=desk, window_start=g.date.min(), window_end=g.date.max(), observations=len(g),
                         spearman=rho, ks=ks,
                         spearman_zone=metric_zone(rho, lambda v: v >= PLA_SPEARMAN_GREEN, lambda v: v < PLA_SPEARMAN_AMBER),
                         ks_zone=metric_zone(ks, lambda v: v <= PLA_KS_GREEN, lambda v: v > PLA_KS_AMBER),
                         pla_zone=pla_zone(rho, ks),
                         hpl_std=float(g.hpl.std()), rtpl_std=float(g.rtpl.std()),
                         mean_abs_hpl_minus_rtpl=float(diff.abs().mean()),
                         unexplained_ratio=float(diff.var() / g.hpl.var()) if g.hpl.var() > 0 else np.nan))
    return pd.DataFrame(rows)
