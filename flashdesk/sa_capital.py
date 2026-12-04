"""Simplified FRTB standardised approach: sensitivities-based method, DELTA ONLY.

Educational simplification of MAR21 (Basel). Included: GIRR, CSR (non-securitisation),
equity, commodity and FX delta; equity vega and equity curvature for the SPY option; within-
and across-bucket aggregation; the three correlation scenarios (medium / high / low).
Omitted: default risk charge, residual risk add-on, vega/curvature for other risk classes
(no other position has optionality). Risk weights and correlations follow MAR21 where noted; a few
cross-bucket correlations are simplified (see `_csr_gamma`).

Sensitivity convention (MAR21.8): s_k = (V(x + 1bp) - V(x)) / 0.0001 for rates/spreads and
s_k = (V(1.01 x) - V(x)) / 0.01 for prices. Weighted sensitivity WS_k = RW_k * s_k.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import HYG_DURATION, UST_NODES, UST_TENORS

SQRT2 = np.sqrt(2.0)
GIRR_RW = {0.25: 1.7, 0.5: 1.7, 1: 1.6, 2: 1.3, 3: 1.2, 5: 1.1, 10: 1.1, 15: 1.1, 20: 1.1, 30: 1.1}  # %
CSR_RW = {1: 0.5, 2: 1.0, 3: 5.0, 4: 3.0, 5: 3.0, 6: 2.0, 7: 1.5, 8: 2.5, 9: 2.0, 10: 4.0, 11: 12.0,
          12: 7.0, 13: 8.5, 14: 5.5, 15: 5.0, 16: 12.0, 17: 1.5, 18: 5.0}
EQ_RW = {1: 55, 2: 60, 3: 45, 4: 55, 5: 30, 6: 35, 7: 40, 8: 50, 9: 70, 10: 50, 11: 70, 12: 15, 13: 25}
COM_RW = {1: 30, 2: 35, 3: 60, 4: 80, 5: 40, 6: 45, 7: 20, 8: 35, 9: 25, 10: 35, 11: 50}
COM_RHO = {1: 0.55, 2: 0.95, 3: 0.40, 4: 0.80, 5: 0.60, 6: 0.65, 7: 0.55, 8: 0.45, 9: 0.15, 10: 0.40, 11: 0.15}
EQ_VEGA_RW = 77.78          # large-cap / index equity vega: min(55% x sqrt(20/10), 100%), MAR21.92
EQ_CURV_RW = {12: 15.0, 13: 25.0}   # curvature shock = delta RW (index buckets)
FX_RW = 15.0 / SQRT2          # specified currency pairs (EUR, JPY, GBP vs USD), MAR21.88
CSR_TENORS = [0.5, 1, 3, 5, 10]
NODE_TENOR = dict(zip(UST_NODES, UST_TENORS))
CSR_SECTOR = {3: "fin", 11: "fin", 4: "ind", 12: "ind", 5: "cons", 13: "cons", 6: "tech", 14: "tech",
              7: "util", 15: "util", 17: "index", 18: "index"}


def _is_ig(b: int) -> bool:
    return b <= 8 or b == 17


# ------------------------------------------------------------------------------------
# Sensitivity mapping
# ------------------------------------------------------------------------------------
def sa_sensitivities(line_sens: pd.DataFrame, instruments: pd.DataFrame, line_mv: pd.DataFrame,
                     as_of: pd.Timestamp) -> pd.DataFrame:
    """line_sens: desk, instrument_id, factor, sensitivity (P&L per bp / % / vol pt)
    line_mv: desk, instrument_id, market_value  -> rows of (desk, risk_class, bucket, key, s)."""
    meta = instruments.set_index("instrument_id")
    rows = []

    def add(desk, rc, bucket, name, tenor, s, rw):
        rows.append(dict(desk=desk, risk_class=rc, bucket=str(bucket), name=name, tenor=tenor,
                         sensitivity=s, risk_weight=rw, weighted_sensitivity=rw / 100.0 * s))

    for r in line_sens.itertuples(index=False):
        m = meta.loc[r.instrument_id]
        f, s_raw = r.factor, r.sensitivity
        if f in NODE_TENOR:
            t = NODE_TENOR[f]
            add(r.desk, "GIRR", "USD", "USD", t, s_raw * 1e4, GIRR_RW[t] / SQRT2)
        elif f in ("IG_OAS", "HY_OAS"):
            yrs = (pd.Timestamp(m.maturity) - as_of).days / 365.25
            tenor = min(CSR_TENORS, key=lambda x: abs(x - yrs))
            b = int(m.csr_bucket)
            add(r.desk, "CSR", b, m.issuer, tenor, s_raw * 1e4, CSR_RW[b])
        elif f == "HYG":
            pass   # handled by look-through below (ETF is not a CSR risk factor itself)
        elif f in ("EURUSD", "GBPUSD", "USDJPY"):
            ccy = m.ccy
            s = s_raw * 100 * (-1 if f == "USDJPY" else 1)
            add(r.desk, "FX", ccy, ccy, None, s, FX_RW)
        elif m.asset_class == "equity" and f != "VIX":
            b = int(m.equity_bucket)
            add(r.desk, "EQUITY", b, f, None, s_raw * 100, EQ_RW[b])
        elif m.asset_class == "commodity":
            b = int(m.commodity_bucket)
            add(r.desk, "COMMODITY", b, f, None, s_raw * 100, COM_RW[b])
        # VIX (vega) is out of scope for this delta-only SA

    # HYG look-through: CS01 and GIRR 5Y both = -D x MV per unit move (s = dV / 0.0001)
    for r in line_mv[line_mv.instrument_id == "HYG"].itertuples(index=False):
        s = -HYG_DURATION * r.market_value
        add(r.desk, "CSR", 18, "HYG index", 3, s, CSR_RW[18])
        add(r.desk, "GIRR", "USD", "USD", 5.0, s, GIRR_RW[5] / SQRT2)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------
# Aggregation
# ------------------------------------------------------------------------------------
def _girr_rho(a, b):
    ta, tb = a[1], b[1]
    return 1.0 if ta == tb else max(np.exp(-0.03 * abs(ta - tb) / min(ta, tb)), 0.40)


def _csr_rho(a, b):
    name = 1.0 if a[0] == b[0] else 0.35
    tenor = 1.0 if a[1] == b[1] else 0.65
    return name * tenor


def _csr_gamma(b1: str, b2: str) -> float:
    b1, b2 = int(b1), int(b2)
    rating = 1.0 if _is_ig(b1) == _is_ig(b2) else 0.5
    s1, s2 = CSR_SECTOR.get(b1), CSR_SECTOR.get(b2)
    if s1 == s2:
        sector = 1.0
    elif "index" in (s1, s2):
        sector = 0.5          # simplified
    else:
        sector = 0.25         # simplified (MAR21.57 table ranges ~0.05-0.5)
    return rating * sector


def _eq_rho(bucket: str):
    b = int(bucket)
    if b in (12, 13):
        return 0.80
    if b in (5, 6, 7, 8):
        return 0.25
    if b in (1, 2, 3, 4):
        return 0.15
    return 0.125


def _eq_gamma(b1: str, b2: str) -> float:
    b1, b2 = int(b1), int(b2)
    if 11 in (b1, b2):
        return 0.0
    idx = {12, 13}
    if b1 in idx and b2 in idx:
        return 0.75
    if b1 in idx or b2 in idx:
        return 0.45
    return 0.15


def _scen(rho: float, scenario: str) -> float:
    if scenario == "high":
        return min(1.25 * rho, 1.0)
    if scenario == "low":
        return max(2 * rho - 1, 0.75 * rho)
    return rho


def _bucket_k(ws: np.ndarray, keys: list, rho_fn, scenario: str) -> float:
    n = len(ws)
    R = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            R[i, j] = R[j, i] = _scen(rho_fn(keys[i], keys[j]), scenario)
    return float(np.sqrt(max(ws @ R @ ws, 0.0)))


def sa_option_rows(desk: str, name: str, bucket: int, qty: float, price_fn, S: float, vix: float,
                   vega_per_pt: float, delta_1pct: float) -> list[dict]:
    """Equity vega and curvature rows for one option line (MAR21.25-27, MAR21.5).

    vega:      s = (dV/dsigma) x sigma = vega_per_vol_pt x 100 x (VIX/100), WS = RW_vega x s
    curvature: CVR = -min(V(S(1+RW)) - V(S) - RW x s_delta, V(S(1-RW)) - V(S) + RW x s_delta)
               with s_delta = delta per 100% move and RW the delta risk weight (15% index)."""
    s_vega = vega_per_pt * vix
    rw = EQ_CURV_RW.get(bucket, 25.0) / 100
    s_delta = delta_1pct * 100
    v0, vu, vd = (qty * price_fn(S * k) for k in (1.0, 1 + rw, 1 - rw))
    cvr = -min(vu - v0 - rw * s_delta, vd - v0 + rw * s_delta)
    return [dict(desk=desk, risk_class="EQUITY_VEGA", bucket=str(bucket), name=name, tenor=None,
                 sensitivity=s_vega, risk_weight=EQ_VEGA_RW, weighted_sensitivity=EQ_VEGA_RW / 100 * s_vega),
            dict(desk=desk, risk_class="EQUITY_CURV", bucket=str(bucket), name=name, tenor=None,
                 sensitivity=cvr, risk_weight=rw * 100, weighted_sensitivity=cvr)]


def risk_class_charge(df: pd.DataFrame, rc: str, scenario: str) -> float:
    d = df[df.risk_class == rc]
    if d.empty:
        return 0.0
    if rc == "EQUITY_CURV":
        # per bucket: K_b = max(sum CVR, 0) for a single underlying; buckets add in quadrature
        # (only bucket 12 is populated here, so cross-bucket gamma^2 terms vanish)
        kb = d.groupby("bucket")["weighted_sensitivity"].sum().clip(lower=0)
        return float(np.sqrt((kb ** 2).sum()))
    g = d.groupby(["bucket", "name", "tenor"], dropna=False, as_index=False)["weighted_sensitivity"].sum()
    K, S, buckets = [], [], []
    for b, gb in g.groupby("bucket"):
        ws = gb.weighted_sensitivity.to_numpy()
        keys = list(zip(gb.name, gb.tenor))
        if rc == "GIRR":
            fn = _girr_rho
        elif rc == "CSR":
            fn = _csr_rho
        elif rc in ("EQUITY", "EQUITY_VEGA"):
            fn = lambda a, c, b=b: _eq_rho(b)                         # noqa: E731
        elif rc == "COMMODITY":
            fn = lambda a, c, b=b: COM_RHO[int(b)]                     # noqa: E731
        else:                                                          # FX: one key per bucket
            fn = lambda a, c: 1.0                                       # noqa: E731
        k = _bucket_k(ws, keys, fn, scenario)
        K.append(k)
        S.append(float(np.clip(ws.sum(), -k, k)))
        buckets.append(b)
    if len(K) == 1:
        return K[0]

    def gamma(b1, b2):
        if rc == "CSR":
            return _csr_gamma(b1, b2)
        if rc in ("EQUITY", "EQUITY_VEGA"):
            return _eq_gamma(b1, b2)
        if rc == "COMMODITY":
            return 0.0 if 11 in (int(b1), int(b2)) else 0.20
        if rc == "FX":
            return 0.60
        return 0.50

    def total(Svec):
        acc = sum(k * k for k in K)
        for i in range(len(K)):
            for j in range(len(K)):
                if i != j:
                    acc += _scen(gamma(buckets[i], buckets[j]), scenario) * Svec[i] * Svec[j]
        return acc

    tot = total(S)
    if tot < 0:   # MAR21.4(5)(b): alternative specification S_b = sum of WS
        tot = total([float(g[g.bucket == b].weighted_sensitivity.sum()) for b in buckets])
    return float(np.sqrt(max(tot, 0.0)))


def sa_capital(sa_sens: pd.DataFrame, scopes: list[str]) -> pd.DataFrame:
    rows = []
    for scope in scopes:
        d = sa_sens if scope == "TOTAL" else sa_sens[sa_sens.desk == scope]
        per_scen = {}
        for scen in ("medium", "high", "low"):
            charges = {rc: risk_class_charge(d, rc, scen)
                       for rc in ("GIRR", "CSR", "EQUITY", "COMMODITY", "FX", "EQUITY_VEGA", "EQUITY_CURV")}
            per_scen[scen] = charges
        binding = max(per_scen, key=lambda s: sum(per_scen[s].values()))
        for scen, charges in per_scen.items():
            for rc, c in charges.items():
                rows.append(dict(scope=scope, risk_class=rc, correlation_scenario=scen, charge=c,
                                 is_binding_scenario=(scen == binding)))
    return pd.DataFrame(rows)
