import numpy as np
from scipy.stats import norm

from flashdesk.var import (backtest_zone, component_var, frtb_plus_factor, hs_es, hs_var, lh_scaled_es,
                           parametric_var)


def test_hs_var_matches_normal_quantile():
    x = np.random.default_rng(0).standard_normal(400_000)
    assert abs(hs_var(x, 0.99) - norm.ppf(0.99)) < 0.02
    assert abs(hs_var(x, 0.95) - norm.ppf(0.95)) < 0.02


def test_es_exceeds_var_and_matches_normal():
    x = np.random.default_rng(1).standard_normal(400_000)
    es = hs_es(x, 0.975)
    assert es > hs_var(x, 0.975)
    assert abs(es - norm.pdf(norm.ppf(0.975)) / 0.025) < 0.03     # analytic normal ES ~ 2.338


def test_hs_es_small_sample_fractional_tail():
    x = np.arange(-10, 30, dtype=float)       # 40 obs, 2.5% tail = 1 obs
    assert np.isclose(hs_es(x, 0.975), 10.0)


def test_parametric_single_factor():
    assert np.isclose(parametric_var(np.array([2.0]), np.array([[9.0]]), 0.99), norm.ppf(0.99) * 6.0)


def test_component_var_sums_to_one():
    cov = np.array([[1.0, 0.3], [0.3, 2.0]])
    assert np.isclose(component_var(np.array([1.0, -0.5]), cov).sum(), 1.0)


def test_lh_cascade_reduces_to_base_es_when_all_factors_are_10d():
    assert np.isclose(lh_scaled_es([5.0, 0.0, 0.0, 0.0, 0.0]), 5.0)
    # one factor class with 60d horizon only: ES(10) for all buckets up to 60
    v = lh_scaled_es([1.0, 1.0, 1.0, 1.0, 0.0])
    assert np.isclose(v, np.sqrt(1 + 1 + 2 + 2))        # (20-10)/10, (40-20)/10, (60-40)/10


def test_backtest_zone_boundaries():
    assert [backtest_zone(n) for n in (0, 4, 5, 9, 10, 15)] == ["GREEN", "GREEN", "AMBER", "AMBER", "RED", "RED"]
    assert frtb_plus_factor(4) == 0.0 and frtb_plus_factor(5) == 0.20 and frtb_plus_factor(12) == 0.50
