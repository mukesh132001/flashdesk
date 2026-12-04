"""Checks on the committed real-data outputs (exports/). Skipped until the batch has run."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from flashdesk.backtest_pla import ks_distance, spearman

EXP = Path(__file__).resolve().parents[1] / "exports"
pytestmark = pytest.mark.skipif(not (EXP / "fct_pla.csv").exists(), reason="no exported marts yet")


def test_exported_desks_sum_to_total():
    p = pd.read_csv(EXP / "fct_daily_pnl.csv")
    piv = p.pivot_table(index="pnl_date", columns="desk", values="hpl")
    desks = [c for c in piv.columns if c != "TOTAL"]
    assert np.allclose(piv[desks].sum(axis=1), piv["TOTAL"], atol=1.0)


def test_exported_pla_metrics_recompute():
    daily = pd.read_csv(EXP / "fct_pla_daily.csv")
    pla = pd.read_csv(EXP / "fct_pla.csv").set_index("desk")
    for desk, g in daily[daily.in_pla_window].groupby("desk"):
        assert np.isclose(spearman(g.hpl.values, g.rtpl.values), pla.loc[desk, "spearman"], atol=1e-9)
        assert np.isclose(ks_distance(g.hpl.values, g.rtpl.values), pla.loc[desk, "ks"], atol=1e-9)


def test_exported_backtest_zone_consistent():
    bt = pd.read_csv(EXP / "fct_backtest.csv")
    last = bt[bt.is_latest]
    for r in last.itertuples():
        exp = "GREEN" if r.exceptions_99_250d <= 4 else ("AMBER" if r.exceptions_99_250d <= 9 else "RED")
        assert r.zone == exp
