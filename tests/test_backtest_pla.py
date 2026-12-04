import numpy as np
import pandas as pd
from scipy.stats import ks_2samp, spearmanr

from flashdesk.backtest_pla import backtest_frame, backtest_summary, ks_distance, pla_summary, pla_zone, spearman


def test_ks_matches_scipy():
    rng = np.random.default_rng(3)
    x, y = rng.standard_normal(250), rng.standard_normal(250) * 1.3 + 0.1
    assert np.isclose(ks_distance(x, y), ks_2samp(x, y).statistic)


def test_spearman_matches_scipy_with_ties():
    rng = np.random.default_rng(4)
    x = np.round(rng.standard_normal(250), 1)
    y = x + rng.standard_normal(250)
    assert np.isclose(spearman(x, y), spearmanr(x, y).statistic)


def test_pla_zone_rules():
    assert pla_zone(0.95, 0.05) == "GREEN"
    assert pla_zone(0.80, 0.09) == "GREEN"          # boundaries inclusive for green
    assert pla_zone(0.79, 0.05) == "AMBER"
    assert pla_zone(0.95, 0.10) == "AMBER"
    assert pla_zone(0.69, 0.05) == "RED"
    assert pla_zone(0.95, 0.13) == "RED"


def test_identical_pnl_passes_pla():
    d = pd.bdate_range("2025-01-01", periods=260)
    p = np.random.default_rng(5).standard_normal(260)
    s = pla_summary(pd.DataFrame({"date": d, "desk": "X", "hpl": p, "rtpl": p}))
    assert s.pla_zone.iloc[0] == "GREEN" and np.isclose(s.spearman.iloc[0], 1) and s.ks.iloc[0] == 0


def test_backtest_uses_previous_day_var_and_counts_exceptions():
    d = pd.bdate_range("2025-01-01", periods=6)
    pnl = pd.DataFrame({"date": d, "desk": "X", "hpl": [0, -5, -1, -20, 2, -11.0], "rtpl": 0.0})
    risk = pd.DataFrame({"date": d, "desk": "X", "var99_hs": [10, 10, 10, 10, 10, 1000.0], "var975_hs": 8.0})
    bt = backtest_frame(pnl, risk)
    assert len(bt) == 5                                   # first day has no prior VaR
    assert bt.exception_99.sum() == 2                    # -20 and -11 vs prior-day VaR of 10
    s = backtest_summary(bt)
    assert s.exceptions_99.iloc[0] == 2 and s.zone.iloc[0] == "GREEN"
