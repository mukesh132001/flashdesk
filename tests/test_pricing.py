import numpy as np
import pandas as pd

from flashdesk.config import UST_NODES
from flashdesk.pricing import Instrument, black_scholes, price


def flat(y, **extra):
    lv = {f: np.array([y]) for f in UST_NODES}
    lv.update({k: np.array([v]) for k, v in extra.items()})
    return lv


def bond(cpn, mat, **kw):
    return Instrument("B", "bond", "test", dict(coupon=cpn, maturity=mat, **kw))


def test_par_bond_prices_near_par():
    b = bond(4.0, "2031-06-15")
    p = price(b, flat(4.0), pd.Timestamp("2026-06-15"))[0]
    assert abs(p - 1.0) < 2e-3


def test_long_bond_has_negative_dv01_and_positive_convexity():
    b = bond(4.5, "2036-01-15")
    d = pd.Timestamp("2026-01-15")
    base, up, dn = (price(b, flat(y), d)[0] for y in (4.5, 4.51, 4.49))
    assert up < base < dn
    assert (up + dn - 2 * base) > 0


def test_credit_spread_lowers_price():
    b = bond(6.0, "2031-01-15", spread_factor="HY_OAS", spread_basis=0.0)
    d = pd.Timestamp("2026-01-15")
    assert price(b, flat(4.0, HY_OAS=3.0), d)[0] < price(b, flat(4.0, HY_OAS=2.0), d)[0]


def test_put_call_parity():
    S, K, t, v, r, q = 500.0, 450.0, 1.5, 0.2, 0.04, 0.012
    c = black_scholes(S, K, t, v, r, q, True)[0]
    p = black_scholes(S, K, t, v, r, q, False)[0]
    assert np.isclose(c - p, S * np.exp(-q * t) - K * np.exp(-r * t))


def test_fx_forward_struck_at_forward_has_zero_value():
    d = pd.Timestamp("2026-01-02")
    tau = (pd.Timestamp("2027-01-04") - d).days / 365.25
    y = 4.0
    r = 2 * np.log1p(y / 200)
    k = 1.10 * np.exp((r - 0.02) * tau)
    fwd = Instrument("F", "fx_fwd", "t", dict(factor="EURUSD", maturity="2027-01-04", foreign_rate=2.0, strike=k))
    assert abs(price(fwd, flat(y, EURUSD=1.10), d)[0]) < 1e-10


def test_vectorised_scenarios_match_loop():
    b = bond(5.0, "2035-03-01", spread_factor="IG_OAS", spread_basis=0.3)
    d = pd.Timestamp("2026-03-02")
    ys = np.array([3.5, 4.0, 4.5])
    lv = {f: ys for f in UST_NODES}
    lv["IG_OAS"] = np.array([0.8, 0.9, 1.0])
    vec = price(b, lv, d)
    loop = [price(b, flat(y, IG_OAS=s), d)[0] for y, s in zip(ys, [0.8, 0.9, 1.0])]
    assert np.allclose(vec, loop)
