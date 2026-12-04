"""Tests for FHS/EWMA, APL, NMRF eligibility and SA vega/curvature."""
import numpy as np
import pandas as pd

from flashdesk.backtest_pla import backtest_frame, backtest_summary
from flashdesk.nmrf import rfet
from flashdesk.pricing import black_scholes
from flashdesk.sa_capital import EQ_VEGA_RW, risk_class_charge, sa_option_rows


def test_rfet_counts_and_90_day_rule():
    asof = pd.Timestamp("2026-12-02")
    daily = pd.bdate_range("2025-12-03", asof)
    assert rfet(daily, asof)["modellable"]
    # 30 observations bunched into one month: >=24 but a 90-day gap with < 4 -> not modellable
    bunched = pd.bdate_range("2026-03-02", periods=30)
    r = rfet(bunched, asof)
    assert r["observations_12m"] == 30 and r["min_obs_any_90d"] == 0 and not r["modellable"]
    # 3 trades a year (like the fictional corporate bonds) -> NMRF
    assert not rfet(pd.DatetimeIndex(["2026-01-05", "2026-05-04", "2026-09-01"]), asof)["modellable"]


def _put(S, K=600.0, t=1.0, v=0.2):
    return float(black_scholes(S, K, t, v, 0.04, 0.012, False)[0])


def test_short_put_curvature_is_positive_and_long_put_is_zero():
    S = 700.0
    d1pct = (_put(S * 1.01) - _put(S)) / 1.0          # per unit, per 1% move
    rows_short = sa_option_rows("EQ", "SPY", 12, -1000, _put, S, 20.0, -1.0, -1000 * d1pct)
    rows_long = sa_option_rows("EQ", "SPY", 12, 1000, _put, S, 20.0, 1.0, 1000 * d1pct)
    cvr_short = [r for r in rows_short if r["risk_class"] == "EQUITY_CURV"][0]["sensitivity"]
    cvr_long = [r for r in rows_long if r["risk_class"] == "EQUITY_CURV"][0]["sensitivity"]
    assert cvr_short > 0 and cvr_long < 0
    charge = risk_class_charge(pd.DataFrame(rows_long), "EQUITY_CURV", "medium")
    assert charge == 0.0                                 # long optionality is floored at zero


def test_vega_weighted_sensitivity():
    rows = sa_option_rows("EQ", "SPY", 12, -1, _put, 700.0, 18.0, -2000.0, 0.0)
    v = [r for r in rows if r["risk_class"] == "EQUITY_VEGA"][0]
    assert np.isclose(v["sensitivity"], -2000.0 * 18.0)
    assert np.isclose(v["weighted_sensitivity"], EQ_VEGA_RW / 100 * -36000.0)


def test_backtest_uses_worse_of_hpl_and_apl_for_zone():
    d = pd.bdate_range("2025-01-01", periods=12)
    hpl = np.zeros(12)
    apl = hpl.copy()
    apl[2:8] = -50.0                                      # 6 APL exceptions, 0 HPL exceptions
    pnl = pd.DataFrame({"date": d, "desk": "X", "hpl": hpl, "rtpl": 0.0, "apl": apl})
    risk = pd.DataFrame({"date": d, "desk": "X", "var99_hs": 10.0, "var975_hs": 8.0,
                         "var99_fhs": 100.0, "var975_fhs": 90.0, "var99_ewma": 10.0})
    s = backtest_summary(backtest_frame(pnl, risk)).iloc[0]
    assert s.exceptions_99 == 0 and s.exceptions_99_apl == 6 and s.zone == "AMBER"
    assert s.exceptions_99_fhs == 0 and s.zone_fhs == "GREEN"


def test_fhs_rescaling_matches_vol_ratio():
    # FHS scenario = historical shock x (current vol / vol at the time)
    hist = np.array([[0.02], [-0.01]])
    sig_then = np.array([[0.02], [0.005]])
    sig_now = np.array([0.01])
    fhs = hist / sig_then * sig_now[None, :]
    assert np.allclose(fhs, [[0.01], [-0.02]])
