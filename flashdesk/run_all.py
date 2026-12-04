"""Orchestrates the daily batch and loads every engine output into DuckDB (schema `engine`).

    python -m flashdesk.run_all [--as-of YYYY-MM-DD] [--regenerate-book]

dbt then builds the reporting marts on top of these tables (see dbt/).
"""
from __future__ import annotations

import argparse
import json
import time

import duckdb
import numpy as np
import pandas as pd

from . import config as C
from .backtest_pla import backtest_frame, backtest_summary, pla_summary
from .book import Book, load_or_create_book
from .engine import SCOPES, Engine, calc_dates
from .limits_radar import (LIMITS, concentration, desk_metrics, inventory_aging, limit_usage, limits_table,
                           vol_regime)
from .apl import new_trade_pnl
from .market import build_market
from .nmrf import identify, nmrf_ses
from .note import build_note
from .pricing import price
from .sa_capital import sa_capital, sa_option_rows, sa_sensitivities
from .stress import reverse_stress, run_stress


def _desk_pnl(pnl_lines: pd.DataFrame) -> pd.DataFrame:
    cols = ["hpl", "rtpl", "theta", "ex_rates", "ex_credit", "ex_fx", "ex_equity", "ex_vol", "ex_commodity",
            "unexplained", "new_trade_pnl", "apl"]
    desk = pnl_lines.groupby(["date", "desk"], as_index=False)[cols].sum()
    tot = pnl_lines.groupby("date", as_index=False)[cols].sum().assign(desk="TOTAL")
    return pd.concat([desk, tot[["date", "desk"] + cols]], ignore_index=True)


def main(as_of: str | None = None, regenerate_book: bool = False) -> dict:
    t0 = time.time()
    print("1/8 market data", flush=True)
    md = build_market(as_of=as_of)
    print(f"    as-of {md.as_of.date()}, {len(md.levels)} days x {md.levels.shape[1]} factors", flush=True)

    print("2/8 book", flush=True)
    instruments, blotter, insts = load_or_create_book(md, regenerate=regenerate_book)
    dates = calc_dates(md, C.BOOK_START)
    book = Book(blotter, insts, dates)

    print("3/8 engine: P&L, explain, VaR/ES (daily)", flush=True)
    eng = Engine(md, book)
    res = eng.run()
    as_of_d = dates[-1]

    print("4/8 APL, backtesting + PLA", flush=True)
    ntp = new_trade_pnl(blotter, insts, book.inst_index, eng.unit_eod, md.levels)
    nl = ntp.groupby(["date", "desk", "instrument_id"], as_index=False)[["new_trade_pnl", "fees"]].sum()
    pl = res.pnl_lines.merge(nl, on=["date", "desk", "instrument_id"], how="outer")
    pl[["new_trade_pnl", "fees"]] = pl[["new_trade_pnl", "fees"]].fillna(0.0)
    num = ["quantity", "hpl", "rtpl", "theta", "ex_rates", "ex_credit", "ex_fx", "ex_equity", "ex_vol",
           "ex_commodity", "unexplained"]
    pl[num] = pl[num].fillna(0.0)                    # new lines that had no prior-day position
    pl["apl"] = pl["hpl"] + pl["new_trade_pnl"]
    res.pnl_lines = pl.sort_values(["date", "desk", "instrument_id"]).reset_index(drop=True)
    dpnl = _desk_pnl(res.pnl_lines)
    bt = backtest_frame(dpnl[["date", "desk", "hpl", "rtpl", "apl"]], res.risk_daily)
    bt_sum = backtest_summary(bt)
    pla = pla_summary(dpnl[["date", "desk", "hpl", "rtpl"]])

    print("5/8 stress + reverse stress", flush=True)
    stress, stress_shocks = run_stress(eng)
    sens_asof = res.sens_daily[res.sens_daily.date == as_of_d]
    rev, rev_moves = reverse_stress(eng, sens_asof, {d: LIMITS[d]["stress_loss"] for d in SCOPES})

    print("6/8 capital (simplified SA + IMA proxy)", flush=True)
    base = md.levels.loc[as_of_d]
    V = eng.unit_values(eng._lv(base), as_of_d)[0]
    unit_sens = eng.unit_sens(base, as_of_d)
    q = book.qty[-1]
    line_sens_rows, line_mv_rows = [], []
    for k, (desk, iid) in enumerate(book.lines.itertuples(index=False)):
        i = book.inst_index[iid]
        if q[k] == 0:
            continue
        line_mv_rows.append(dict(desk=desk, instrument_id=iid, quantity=q[k], unit_value=V[i], market_value=q[k] * V[i]))
        for j, f in enumerate(C.FACTOR_NAMES):
            if unit_sens[i, j] != 0:
                line_sens_rows.append(dict(desk=desk, instrument_id=iid, factor=f, sensitivity=unit_sens[i, j] * q[k]))
    line_sens = pd.DataFrame(line_sens_rows)
    line_mv = pd.DataFrame(line_mv_rows)
    sa_sens = sa_sensitivities(line_sens, instruments, line_mv, as_of_d)
    opt_rows = []
    for k, (desk, iid) in enumerate(book.lines.itertuples(index=False)):
        inst = insts[iid]
        if inst.instrument_type != "eq_option" or q[k] == 0:
            continue
        i = book.inst_index[iid]
        und = inst.params["underlying"]

        def px(S, inst=inst, und=und):
            lv = {f: np.array([base[f]]) for f in C.FACTOR_NAMES}
            lv[und] = np.array([S])
            return float(price(inst, lv, as_of_d)[0])

        opt_rows += sa_option_rows(desk, und, int(inst.params["equity_bucket"]), q[k], px, float(base[und]),
                                   float(base[inst.params["vol_factor"]]),
                                   unit_sens[i, C.FACTOR_NAMES.index(inst.params["vol_factor"])] * q[k],
                                   unit_sens[i, C.FACTOR_NAMES.index(und)] * q[k])
    sa_sens = pd.concat([sa_sens, pd.DataFrame(opt_rows)], ignore_index=True)
    sa_cap = sa_capital(sa_sens, SCOPES)
    # NMRF: eligibility test on every factor + issuer basis, stressed add-on for failures
    rfet_tbl = identify(md, blotter, instruments, as_of_d)
    sw0 = res.stress_window
    S10_stress = eng.S10.loc[sw0["start"]:sw0["end"]]
    ises, ses_nmrf = nmrf_ses(rfet_tbl, line_sens, S10_stress)
    ses_nmrf = ses_nmrf.set_index("desk")["ses_nmrf"]
    # IMA proxy: m_c x max(SES_t, avg60 SES) per desk; eligibility from backtest + PLA
    ses = res.ses_daily
    ses_last = ses[ses.date == as_of_d].set_index("desk")
    ses_avg = ses.groupby("desk")["stressed_es"].mean()
    bts, plas = bt_sum.set_index("desk"), pla.set_index("desk")
    sa_bind = sa_cap[sa_cap.is_binding_scenario].groupby("scope")["charge"].sum()
    cap_rows = []
    for desk in SCOPES:
        mc = float(bts.loc[desk, "multiplier_mc"])
        nm = float(ses_nmrf.get(desk, 0.0))
        ima = max(float(ses_last.loc[desk, "stressed_es"]), mc * float(ses_avg[desk])) + nm
        bt_ok = bool(bts.loc[desk, "frtb_desk_backtest_pass"])
        pla_z = plas.loc[desk, "pla_zone"]
        eligible = bt_ok and pla_z != "RED"
        cap_rows.append(dict(scope=desk, as_of=as_of_d, stressed_es=float(ses_last.loc[desk, "stressed_es"]),
                             stressed_es_avg60=float(ses_avg[desk]), multiplier_mc=mc, ses_nmrf=nm,
                             ima_capital_proxy=ima,
                             sa_capital=float(sa_bind[desk]), backtest_pass=bt_ok, pla_zone=pla_z,
                             ima_eligible=eligible if desk != "TOTAL" else None,
                             capital_used=(ima if eligible else float(sa_bind[desk])) if desk != "TOTAL" else None,
                             approach=("IMA" if eligible else "SA") if desk != "TOTAL" else None))
    capital = pd.DataFrame(cap_rows)
    capital["rwa_sa"] = capital.sa_capital * 12.5
    capital["rwa_used"] = capital.capital_used * 12.5

    print("7/8 limits, Volcker metrics, radar", flush=True)
    metrics = desk_metrics(res.risk_daily, res.sens_daily)
    usage = limit_usage(metrics)
    unit_val = {iid: V[book.inst_index[iid]] for iid in book.inst_ids}
    aging = inventory_aging(blotter, unit_val, as_of_d)
    regime = vol_regime(eng.moves, as_of_d)
    conc = concentration(sens_asof, eng.moves, as_of_d)

    print("8/8 morning note + warehouse load", flush=True)
    facts = make_facts(md, dpnl, res, bt_sum, pla, stress, capital, usage, regime, conc, as_of_d, rev, rev_moves)
    note, note_report = build_note(facts)
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    (C.REPORTS / "morning_note.md").write_text(note)
    (C.REPORTS / "morning_note_facts.json").write_text(json.dumps(facts, indent=2, default=str))
    (C.REPORTS / "morning_note_validation.json").write_text(json.dumps(note_report, indent=2))

    dq = md.quality_long()
    dq = dq[dq.date >= dates[0] - pd.Timedelta(days=760)]
    proxy_fits = pd.DataFrame(md.proxy_fits)
    sw = res.stress_window
    run_meta = pd.DataFrame([dict(as_of=as_of_d, run_at_utc=pd.Timestamp.now(tz="UTC").tz_localize(None),
                                  calc_start=dates[0], n_calc_days=len(dates),
                                  stress_window_start=sw["start"], stress_window_end=sw["end"],
                                  stress_excluded_factors=", ".join(sw["excluded_factors"]),
                                  note_source=note_report["source"], runtime_sec=round(time.time() - t0, 1))])
    desks = pd.DataFrame([dict(desk=d, desk_name=C.DESK_NAMES[d], sort_order=i) for i, d in enumerate(C.DESKS)]
                         + [dict(desk="TOTAL", desk_name="Total book", sort_order=99)])
    factors = pd.DataFrame([dict(factor=f.name, risk_class=f.risk_class, shock_type=f.shock, sens_unit=f.sens_unit,
                                 liquidity_horizon=f.lh, description=f.description) for f in C.FACTORS])

    tables = {
        "run_meta": run_meta, "dim_desk": desks, "dim_factor": factors, "instruments": instruments,
        "trades": blotter, "positions_asof": line_mv, "new_trades": ntp, "rfet": rfet_tbl, "nmrf_ises": ises, "market_levels": dq, "proxy_fits": proxy_fits,
        "pnl_lines": res.pnl_lines, "risk_daily": res.risk_daily, "sens_daily": res.sens_daily,
        "ses_daily": res.ses_daily, "backtest_daily": bt, "backtest_summary": bt_sum, "pla_metrics": pla,
        "stress_results": stress, "stress_shocks": stress_shocks, "reverse_stress": rev,
        "reverse_stress_moves": rev_moves, "sa_sensitivities": sa_sens, "sa_capital": sa_cap,
        "capital_summary": capital, "limits": limits_table(), "limit_usage": usage, "inventory_aging": aging,
        "vol_regime": regime, "concentration": conc,
    }
    write_warehouse(tables)
    print(f"done in {time.time() - t0:.0f}s; note source = {note_report['source']}", flush=True)
    return {"as_of": str(as_of_d.date()), "tables": {k: len(v) for k, v in tables.items()}}


def write_warehouse(tables: dict[str, pd.DataFrame]) -> None:
    C.WAREHOUSE.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(C.WAREHOUSE))
    con.execute("create schema if not exists engine")
    for name, df in tables.items():
        df = df.copy()
        for c in df.columns:
            if df[c].dtype == object:
                df[c] = df[c].map(lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) else v)
        con.register("tmp_df", df)
        con.execute(f"create or replace table engine.{name} as select * from tmp_df")
        con.unregister("tmp_df")
    con.close()


def make_facts(md, dpnl, res, bt_sum, pla, stress, capital, usage, regime, conc, as_of_d, rev, rev_moves) -> dict:
    last = dpnl[dpnl.date == as_of_d].set_index("desk")
    mtd = dpnl[(dpnl.date.dt.to_period("M") == as_of_d.to_period("M"))].groupby("desk")["hpl"].sum()
    risk = res.risk_daily[res.risk_daily.date == as_of_d].set_index("desk")
    comp_cols = {"theta": "carry/theta", "ex_rates": "rates", "ex_credit": "credit", "ex_fx": "FX",
                 "ex_equity": "equity", "ex_vol": "vega", "ex_commodity": "commodity", "unexplained": "unexplained"}
    drivers = {}
    for d in C.DESKS:
        row = last.loc[d, list(comp_cols)]
        k = row.abs().idxmax()
        drivers[d] = {"component": comp_cols[k], "amount": float(row[k])}
    unexpl = [{"desk": d, "unexplained": float(last.loc[d, "unexplained"])} for d in C.DESKS
              if abs(last.loc[d, "unexplained"]) > C.UNEXPLAINED_ABS
              and abs(last.loc[d, "unexplained"]) > C.UNEXPLAINED_REL * abs(last.loc[d, "hpl"])]
    u_last = usage[usage.date == as_of_d]
    flags = [{"desk": r.desk, "metric_label": r.metric_label, "utilization_pct": float(r.utilization * 100), "status": r.status}
             for r in u_last[u_last.status != "OK"].itertuples(index=False)]
    tot_stress = stress.groupby(["scenario_id", "scenario_label"], as_index=False)["pnl"].sum().sort_values("pnl")
    worst = tot_stress.iloc[0]
    cap = capital.set_index("scope")
    sa_total = float(cap.loc["TOTAL", "sa_capital"])
    stale = sorted(set(md.quality_long().query("date == @as_of_d and (is_stale or source == 'yahoo_splice')").factor))
    return {
        "as_of": str(as_of_d.date()),
        "constants": [1, 10, 20, 80, 97.5, 99, 250, 2008],
        "total_hpl": float(last.loc["TOTAL", "hpl"]), "total_mtd": float(mtd.get("TOTAL", 0.0)),
        "desk_hpl": {d: float(last.loc[d, "hpl"]) for d in C.DESKS}, "desk_driver": drivers,
        "unexplained_flags": unexpl,
        "total_var99": float(risk.loc["TOTAL", "var99_hs"]), "total_var99_limit": float(LIMITS["TOTAL"]["var99"]),
        "total_es_lh": float(risk.loc["TOTAL", "es975_10d_lh"]),
        "desk_var99": {d: float(risk.loc[d, "var99_hs"]) for d in C.DESKS},
        "limit_flags": flags,
        "backtest": {r.desk: {"exceptions": int(r.exceptions_99), "zone": r.zone} for r in bt_sum.itertuples(index=False)},
        "pla": {r.desk: {"spearman": round(float(r.spearman), 4), "ks": round(float(r.ks), 4), "zone": r.pla_zone}
                for r in pla.itertuples(index=False) if r.desk != "TOTAL"},
        "worst_stress": {"label": worst.scenario_label, "pnl": float(worst.pnl)},
        "stressed_es_total": float(cap.loc["TOTAL", "stressed_es"]), "sa_capital_total": sa_total,
        "rwa_total": sa_total * 12.5,
        "radar": [{"factor": r.factor, "z_score": round(float(r.z_score), 2), "regime_flag": r.regime_flag}
                  for r in regime[regime.regime_flag != "NORMAL"].sort_values("z_score", ascending=False).itertuples(index=False)][:5],
        "concentration": [{"desk": r.desk, "factor": r.factor, "share_pct": float(r.risk_share * 100)}
                          for r in conc[conc.concentration_flag & (conc.desk != "TOTAL")].itertuples(index=False)],
        "stale_factors": stale,
        "reverse_total": _reverse_fact(rev, rev_moves),
    }


def _reverse_fact(rev: pd.DataFrame, moves: pd.DataFrame) -> dict:
    r = rev.set_index("desk").loc["TOTAL"]
    mv = moves[moves.desk == "TOTAL"].reindex(moves[moves.desk == "TOTAL"].linear_pnl_contribution.abs()
                                               .sort_values(ascending=False).index).head(2)
    lead = " and ".join(f"{m.factor} {m.move_natural:+.0f}{'bp' if m.unit == 'bp' else '%'}" for m in mv.itertuples())
    return {"limit": float(r.loss_limit), "k10": round(float(r.k_sigma_10d), 2), "lead": lead}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--regenerate-book", action="store_true")
    a = ap.parse_args()
    print(json.dumps(main(a.as_of, a.regenerate_book), indent=2))
