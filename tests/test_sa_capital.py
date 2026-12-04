import numpy as np
import pandas as pd

from flashdesk.sa_capital import GIRR_RW, SQRT2, risk_class_charge


def ws_row(rc, bucket, name, tenor, s, rw):
    return dict(desk="X", risk_class=rc, bucket=str(bucket), name=name, tenor=tenor, sensitivity=s,
                risk_weight=rw, weighted_sensitivity=rw / 100 * s)


def test_single_girr_sensitivity_charge_is_abs_ws():
    df = pd.DataFrame([ws_row("GIRR", "USD", "USD", 5, -1_000_000, GIRR_RW[5] / SQRT2)])
    assert np.isclose(risk_class_charge(df, "GIRR", "medium"), GIRR_RW[5] / SQRT2 / 100 * 1_000_000)


def test_offsetting_same_tenor_nets_to_zero():
    df = pd.DataFrame([ws_row("GIRR", "USD", "USD", 10, 1e6, 1.1), ws_row("GIRR", "USD", "USD", 10, -1e6, 1.1)])
    assert np.isclose(risk_class_charge(df, "GIRR", "medium"), 0.0)


def test_curve_hedge_gets_partial_offset_and_high_corr_offsets_more():
    df = pd.DataFrame([ws_row("GIRR", "USD", "USD", 2, 1e6, 1.0), ws_row("GIRR", "USD", "USD", 10, -1e6, 1.0)])
    med, high = risk_class_charge(df, "GIRR", "medium"), risk_class_charge(df, "GIRR", "high")
    assert 0 <= high < med < 2 * 1e4     # rho(2y,10y)=0.887 -> high scenario caps at 1.0


def test_fx_buckets_aggregate_with_gamma_060():
    df = pd.DataFrame([ws_row("FX", "EUR", "EUR", None, 1e6, 100), ws_row("FX", "JPY", "JPY", None, 1e6, 100)])
    assert np.isclose(risk_class_charge(df, "FX", "medium"), np.sqrt(2 * 1e12 + 2 * 0.6 * 1e12))
