"""Non-modellable risk factors (NMRF): FRTB risk-factor eligibility test + stressed add-on.

RFET (MAR31.12, simplified): a risk factor is modellable if, over the last 12 months, it has
>= 24 real price observations with no 90-day period containing fewer than 4, OR >= 100
observations. "Real" here means:

* market factors: days with an actual print from FRED/Yahoo (stale carry-forwards and proxied
  history do NOT count; Yahoo tail-splices DO count, they are real prices);
* issuer spreads: the risk model prices corporate bonds as index OAS + a STATIC issuer basis,
  so the issuer basis is a risk factor in its own right whose only observations are our own
  committed trades in that bond (the blotter). This is where NMRFs show up.

Stress add-on for an NMRF (ISES, MAR33.16-17, simplified): the 97.5% ES of the parent index's
10-day OAS moves over the stress window, times an idiosyncratic share, scaled to the factor's
liquidity horizon (>= 20d), applied to the position's CS01. Idiosyncratic credit-spread NMRFs
aggregate with zero correlation: SES = sqrt(sum ISES^2).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import (FACTOR_BY_NAME, FACTOR_NAMES, NMRF_IDIO_SHARE, RFET_ALT_MIN_OBS, RFET_MIN_OBS,
                     RFET_MIN_PER_90D)
from .var import hs_es


def rfet(obs_dates: pd.DatetimeIndex, as_of: pd.Timestamp) -> dict:
    start = as_of - pd.DateOffset(years=1)
    d = pd.DatetimeIndex(sorted(set(obs_dates[(obs_dates > start) & (obs_dates <= as_of)])))
    n = len(d)
    # sliding 90-calendar-day windows fully inside the 12-month lookback
    starts = pd.date_range(start, as_of - pd.Timedelta(days=90), freq="D")
    counts = [int(((d >= s) & (d < s + pd.Timedelta(days=90))).sum()) for s in starts]
    min90 = min(counts) if counts else n
    passed = (n >= RFET_MIN_OBS and min90 >= RFET_MIN_PER_90D) or n >= RFET_ALT_MIN_OBS
    return {"observations_12m": n, "min_obs_any_90d": min90, "modellable": bool(passed)}


def identify(md, blotter: pd.DataFrame, instruments: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    rows = []
    q = md.quality_long()
    real = q[(~q.is_stale) & (~q.is_proxy)]
    for f in FACTOR_NAMES:
        r = rfet(pd.DatetimeIndex(real.loc[real.factor == f, "date"]), as_of)
        hist_proxied = bool(md.is_proxy[f].any())
        rows.append(dict(risk_factor=f, factor_type="market", parent_factor=f,
                         risk_class=FACTOR_BY_NAME[f].risk_class, observation_source="FRED/Yahoo prints",
                         stress_history_proxied=hist_proxied, **r))
    corp = instruments[instruments.spread_factor.notna()]
    for c in corp.itertuples(index=False):
        tds = pd.DatetimeIndex(blotter.loc[blotter.instrument_id == c.instrument_id, "trade_date"])
        r = rfet(tds, as_of)
        rows.append(dict(risk_factor=f"BASIS_{c.instrument_id}", factor_type="issuer_basis",
                         parent_factor=c.spread_factor, risk_class="credit",
                         observation_source=f"own trades in {c.description}", stress_history_proxied=True, **r))
    return pd.DataFrame(rows)


def nmrf_ses(rfet_tbl: pd.DataFrame, line_sens: pd.DataFrame, S10_stress: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """ISES per (desk, NMRF) and SES per desk/TOTAL. line_sens: desk, instrument_id, factor, sensitivity."""
    nm = rfet_tbl[~rfet_tbl.modellable]
    rows = []
    for r in nm.itertuples(index=False):
        lh = max(FACTOR_BY_NAME[r.parent_factor].lh, 20)
        moves_bp = S10_stress[r.parent_factor].dropna().to_numpy() / 0.01       # 10d index moves in bp
        widen = hs_es(-moves_bp, 0.975)                                       # ES of widening (bp)
        tighten = hs_es(moves_bp, 0.975)
        share = NMRF_IDIO_SHARE if r.factor_type == "issuer_basis" else 1.0
        scale = np.sqrt(lh / 10)
        if r.factor_type == "issuer_basis":
            iid = r.risk_factor.removeprefix("BASIS_")
            ls = line_sens[(line_sens.instrument_id == iid) & (line_sens.factor == r.parent_factor)]
        else:
            ls = line_sens[line_sens.factor == r.risk_factor]
        for x in ls.itertuples(index=False):
            up, dn = widen * share * scale, tighten * share * scale
            loss = max(-(x.sensitivity * up), x.sensitivity * dn, 0.0)
            rows.append(dict(desk=x.desk, risk_factor=r.risk_factor, liquidity_horizon=lh,
                             stress_shock_widen_bp=up, stress_shock_tighten_bp=dn,
                             cs01=x.sensitivity, ises=loss))
    ises = pd.DataFrame(rows, columns=["desk", "risk_factor", "liquidity_horizon", "stress_shock_widen_bp",
                                       "stress_shock_tighten_bp", "cs01", "ises"])
    ses = ises.groupby("desk")["ises"].apply(lambda v: float(np.sqrt((v ** 2).sum()))).rename("ses_nmrf")
    ses = ses.to_dict()
    ses["TOTAL"] = float(np.sqrt((ises.ises ** 2).sum())) if len(ises) else 0.0
    return ises, pd.DataFrame([dict(desk=k, ses_nmrf=v) for k, v in ses.items()])
