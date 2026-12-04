"""Market data layer: raw CSVs -> one clean daily panel of risk-factor levels.

Data-quality decisions (all flagged per cell, surfaced in fct_data_quality):

* Calendar = NYSE trading days (days SPY prints). As-of = last day with both SPY and the
  Treasury curve.
* FRED H.10 FX and EIA oil are published with a lag. If FRED stops before the as-of date the
  tail is chain-linked to Yahoo FX / crude futures returns  -> source = 'yahoo_splice'.
* Remaining gaps (bond-market holidays, late prints) are carried forward for at most
  MAX_FFILL_DAYS business days -> is_stale = True.
* FRED only serves ~3 years of ICE BofA OAS history. Older history is backfilled with a
  regression on long-history proxies (IG: Moody's Baa-10Y spread; HY: HYG return and
  UST 5Y change) -> source = 'proxy', is_proxy = True. Proxied factors are excluded from the
  stressed-ES reduced set (FRTB MAR33.5-style).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import (DATA_RAW, FACTOR_BY_NAME, FACTOR_NAMES, FRED_SERIES, HISTORY_START,
                     MAX_FFILL_DAYS, TAIL_SPLICE, YAHOO_TICKERS)


@dataclass
class MarketData:
    levels: pd.DataFrame            # dates x factors
    source: pd.DataFrame            # dates x factors: fred | yahoo | yahoo_splice | proxy
    stale: pd.DataFrame             # dates x factors: bool (carried forward)
    as_of: pd.Timestamp
    proxy_fits: list[dict] = field(default_factory=list)

    @property
    def is_proxy(self) -> pd.DataFrame:
        return self.source.eq("proxy")

    def quality_long(self) -> pd.DataFrame:
        """Long table for the warehouse (one row per date x factor)."""
        lv = self.levels.stack().rename("level")
        out = pd.concat([lv, self.source.stack().rename("source"),
                         self.stale.stack().rename("is_stale")], axis=1).reset_index()
        out.columns = ["date", "factor", "level", "source", "is_stale"]
        out["is_proxy"] = out["source"].eq("proxy")
        return out


def load_raw(raw_dir=DATA_RAW) -> tuple[pd.DataFrame, pd.DataFrame]:
    fred = pd.read_csv(raw_dir / "fred.csv", parse_dates=["date"])
    yahoo = pd.read_csv(raw_dir / "yahoo.csv", parse_dates=["date"])
    fred_w = fred.pivot_table(index="date", columns="series_id", values="value", aggfunc="last")
    fred_w = fred_w.rename(columns=FRED_SERIES)
    yh_w = yahoo.pivot_table(index="date", columns="ticker", values="adj_close", aggfunc="last")
    yh_w = yh_w.rename(columns=YAHOO_TICKERS)
    return fred_w.sort_index(), yh_w.sort_index()


def _fit_no_intercept(y: pd.Series, X: pd.DataFrame) -> tuple[np.ndarray, float, int]:
    df = pd.concat([y, X], axis=1).dropna()
    yv, Xv = df.iloc[:, 0].to_numpy(), df.iloc[:, 1:].to_numpy()
    beta, *_ = np.linalg.lstsq(Xv, yv, rcond=None)
    resid = yv - Xv @ beta
    r2 = 1 - resid.var() / yv.var() if yv.var() > 0 else float("nan")
    return beta, float(r2), len(df)


def _backfill(level: pd.Series, pred_change: pd.Series, floor: float) -> pd.Series:
    """Rebuild history before the first real observation from predicted daily changes."""
    first = level.first_valid_index()
    out = level.copy()
    idx = level.index
    pos = idx.get_loc(first)
    cur = level.iloc[pos]
    for i in range(pos, 0, -1):
        d = pred_change.iloc[i]
        cur = cur - (0.0 if np.isnan(d) else d)
        cur = max(cur, floor)
        out.iloc[i - 1] = cur
    return out


def build_market(raw_dir=DATA_RAW, as_of: str | None = None) -> MarketData:
    fred, yh = load_raw(raw_dir)

    # ---- calendar & as-of -----------------------------------------------------------
    cal = yh["SPY"].dropna().index
    cal = cal[cal >= pd.Timestamp(HISTORY_START)]
    last_curve = fred["UST_10Y"].dropna().index.max()
    asof = min(cal.max(), last_curve)
    if as_of is not None:
        asof = min(asof, pd.Timestamp(as_of))
    asof = cal[cal <= asof].max()
    cal = cal[cal <= asof]

    panel = pd.DataFrame(index=cal)
    source = pd.DataFrame(index=cal)
    for name in FACTOR_NAMES + ["BAA10Y"]:
        if name in fred.columns:
            s, src = fred[name], "fred"
        elif name in yh.columns:
            s, src = yh[name], "yahoo"
        else:
            raise KeyError(f"factor {name} not found in raw data")
        s = s.dropna()
        panel[name] = s.reindex(cal)
        source[name] = np.where(panel[name].notna(), src, None)

    # ---- tail splice for lagged weekly FRED releases ------------------------------
    for fac, alt in TAIL_SPLICE.items():
        if alt not in yh.columns:
            continue
        last_valid = panel[fac].last_valid_index()
        if last_valid is None or last_valid >= asof:
            continue
        alt_s = yh[alt].dropna()
        alt_on_cal = alt_s.reindex(cal.union(alt_s.index)).ffill().reindex(cal)
        anchor_alt = alt_on_cal.loc[last_valid]
        anchor = panel.at[last_valid, fac]
        tail = cal[cal > last_valid]
        if np.isnan(anchor_alt):
            continue
        if FACTOR_BY_NAME[fac].shock == "abs":
            spliced = anchor + (alt_on_cal.loc[tail] - anchor_alt)
        else:
            spliced = anchor * alt_on_cal.loc[tail] / anchor_alt
        ok = spliced.notna()
        panel.loc[tail[ok.to_numpy()], fac] = spliced[ok]
        source.loc[tail[ok.to_numpy()], fac] = "yahoo_splice"

    # ---- proxy backfill of truncated ICE OAS history ------------------------------
    fits: list[dict] = []
    d = panel.diff()
    hyg_ret = np.log(panel["HYG"]).diff() * 100          # % log return
    # IG OAS ~ b * d(Baa-10Y)
    if panel["IG_OAS"].first_valid_index() > cal[0]:
        beta, r2, n = _fit_no_intercept(d["IG_OAS"], d[["BAA10Y"]])
        pred = d["BAA10Y"] * beta[0]
        first = panel["IG_OAS"].first_valid_index()
        filled = _backfill(panel["IG_OAS"], pred, floor=0.30)
        mask = panel.index < first
        panel.loc[mask, "IG_OAS"] = filled[mask]
        source.loc[mask, "IG_OAS"] = "proxy"
        fits.append({"target": "IG_OAS", "regressors": "d(BAA10Y)", "betas": [round(float(b), 4) for b in beta],
                     "r2": round(r2, 3), "n_obs": n, "proxied_until": str(first.date())})
    # HY OAS ~ b1 * HYG %return + b2 * d(UST_5Y); before HYG exists ~ b * d(Baa-10Y)
    if panel["HY_OAS"].first_valid_index() > cal[0]:
        first = panel["HY_OAS"].first_valid_index()
        b_h, r2_h, n_h = _fit_no_intercept(d["HY_OAS"], pd.concat([hyg_ret.rename("hyg"), d["UST_5Y"]], axis=1))
        b_b, r2_b, n_b = _fit_no_intercept(d["HY_OAS"], d[["BAA10Y"]])
        pred = b_h[0] * hyg_ret + b_h[1] * d["UST_5Y"]
        pred = pred.where(hyg_ret.notna(), d["BAA10Y"] * b_b[0])
        filled = _backfill(panel["HY_OAS"], pred, floor=1.50)
        mask = panel.index < first
        panel.loc[mask, "HY_OAS"] = filled[mask]
        source.loc[mask, "HY_OAS"] = "proxy"
        fits.append({"target": "HY_OAS", "regressors": "HYG %logret, d(UST_5Y)",
                     "betas": [round(float(b), 4) for b in b_h], "r2": round(r2_h, 3), "n_obs": n_h,
                     "proxied_until": str(first.date())})
        fits.append({"target": "HY_OAS (pre-HYG)", "regressors": "d(BAA10Y)",
                     "betas": [round(float(b), 4) for b in b_b], "r2": round(r2_b, 3), "n_obs": n_b,
                     "proxied_until": str(panel['HYG'].first_valid_index().date())})

    # ---- bounded forward fill (stale flags) ---------------------------------------
    stale = panel.isna()
    panel = panel.ffill(limit=MAX_FFILL_DAYS)
    stale = stale & panel.notna()
    source = source.ffill(limit=MAX_FFILL_DAYS)

    panel = panel[FACTOR_NAMES]
    source = source[FACTOR_NAMES]
    stale = stale[FACTOR_NAMES]
    # Drop leading rows until every factor has a value (HYG starts 2007-04)
    first_full = panel.dropna().index.min()
    keep = panel.index >= first_full
    panel, source, stale = panel[keep], source[keep], stale[keep]
    if panel.isna().any().any():
        bad = panel.columns[panel.isna().any()].tolist()
        raise ValueError(f"unfillable gaps (> {MAX_FFILL_DAYS} days) in {bad}")
    return MarketData(levels=panel.astype(float), source=source, stale=stale, as_of=asof,
                      proxy_fits=fits)


# ------------------------------------------------------------------------------------
# Shocks
# ------------------------------------------------------------------------------------
def shocks(levels: pd.DataFrame, horizon: int = 1) -> pd.DataFrame:
    """Moves over `horizon` days ending on each date: abs difference or log return."""
    out = pd.DataFrame(index=levels.index, columns=levels.columns, dtype=float)
    for f in levels.columns:
        if FACTOR_BY_NAME[f].shock == "abs":
            out[f] = levels[f] - levels[f].shift(horizon)
        else:
            out[f] = np.log(levels[f] / levels[f].shift(horizon))
    return out.iloc[horizon:]


def apply_shocks(base: pd.Series, shock_mat: np.ndarray, factors: list[str]) -> dict[str, np.ndarray]:
    """Scenario levels = base shocked by each row of shock_mat (n_scen x n_factors)."""
    lv = {}
    for j, f in enumerate(factors):
        if FACTOR_BY_NAME[f].shock == "abs":
            lv[f] = base[f] + shock_mat[:, j]
        else:
            lv[f] = base[f] * np.exp(shock_mat[:, j])
    return lv


def moves_in_sens_units(prev: pd.Series, cur: pd.Series) -> pd.Series:
    """Factor move expressed in sensitivity units (bp, %, vol points)."""
    out = {}
    for f in prev.index:
        u = FACTOR_BY_NAME[f].sens_unit
        if u == "bp":
            out[f] = (cur[f] - prev[f]) / 0.01
        elif u == "volpt":
            out[f] = cur[f] - prev[f]
        else:
            out[f] = (cur[f] / prev[f] - 1.0) * 100
    return pd.Series(out)
