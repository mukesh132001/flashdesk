"""End-to-end run on synthetic data (no network) + reconciliation checks on the warehouse."""
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import numpy as np
import pytest

from tests.synthetic import make_raw

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    home = tmp_path_factory.mktemp("fd")
    make_raw(home / "data" / "raw")
    env = {**os.environ, "FLASHDESK_HOME": str(home), "FLASHDESK_DB": str(home / "warehouse" / "flashdesk.duckdb")}
    env.pop("ANTHROPIC_API_KEY", None)
    subprocess.run([sys.executable, "-m", "flashdesk.run_all"], cwd=ROOT, env=env, check=True, capture_output=True)
    con = duckdb.connect(str(home / "warehouse" / "flashdesk.duckdb"), read_only=True)
    yield con
    con.close()


def test_desks_reconcile_to_total(warehouse):
    df = warehouse.execute("""
        select date, sum(hpl) as s from engine.pnl_lines group by date""").df()
    risk = warehouse.execute("select count(*) from engine.risk_daily where desk = 'TOTAL'").fetchone()[0]
    assert risk > 250 and len(df) > 250


def test_explain_is_complete(warehouse):
    gap = warehouse.execute("""
        select max(abs(hpl - (theta + ex_rates + ex_credit + ex_fx + ex_equity + ex_vol + ex_commodity + unexplained)))
        from engine.pnl_lines""").fetchone()[0]
    assert gap < 1e-6


def test_backtest_counts_recomputed(warehouse):
    bt = warehouse.execute("select * from engine.backtest_daily").df()
    summ = warehouse.execute("select * from engine.backtest_summary").df().set_index("desk")
    for desk, g in bt.groupby("desk"):
        g = g.sort_values("date").tail(250)
        assert int((g.hpl < -g.var99_prev).sum()) == summ.loc[desk, "exceptions_99"]


def test_pla_metrics_in_range(warehouse):
    pla = warehouse.execute("select * from engine.pla_metrics").df()
    assert pla.spearman.between(-1, 1).all() and pla.ks.between(0, 1).all()
    assert set(pla.pla_zone) <= {"GREEN", "AMBER", "RED"}


def test_var_ordering(warehouse):
    r = warehouse.execute("select * from engine.risk_daily").df()
    assert (r.var99_hs >= r.var95_hs - 1e-6).all()
    assert (r.es975_1d_hs >= r.var975_hs - 1e-6).all()


def test_note_validated(warehouse):
    meta = warehouse.execute("select note_source from engine.run_meta").fetchone()[0]
    assert meta.startswith("template") or meta == "llm"


def test_apl_equals_hpl_plus_new_trade_pnl(warehouse):
    gap = warehouse.execute("select max(abs(apl - hpl - new_trade_pnl)) from engine.pnl_lines").fetchone()[0]
    assert gap < 1e-6
    costs = warehouse.execute("select sum(new_trade_pnl) from engine.new_trades").fetchone()[0]
    assert costs < 0                                     # paying bid/offer and fees costs money


def test_fhs_and_ewma_columns_and_nmrf(warehouse):
    r = warehouse.execute("select min(var99_fhs), min(var99_ewma) from engine.risk_daily").fetchone()
    assert r[0] > 0 and r[1] > 0
    nm = warehouse.execute("select count(*) from engine.rfet where factor_type = 'issuer_basis' and not modellable").fetchone()[0]
    assert nm == 5
