"""Stress testing: historical replays, hypothetical shocks and a reverse stress test.

All stresses are applied instantaneously to the as-of portfolio with front-office full
revaluation (no time decay, no management action).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from .config import FACTOR_BY_NAME, FACTOR_NAMES, VAR_LOOKBACK
from .engine import F_IDX, SCOPES, Engine

HISTORICAL = [
    ("GFC_2008", "2008 GFC: Lehman to TARP week (12-Sep-2008 to 10-Oct-2008)", "2008-09-12", "2008-10-10"),
    ("COVID_2020", "COVID crash (19-Feb-2020 to 23-Mar-2020)", "2020-02-19", "2020-03-23"),
    ("RATES_2022", "2022 rate shock (31-Dec-2021 to 21-Oct-2022)", "2021-12-31", "2022-10-21"),
]

# Hypothetical shocks in natural units: rates/spreads = change in % points, VIX = points,
# everything else = relative change (e.g. -0.20 = -20%).
HYPOTHETICAL: dict[str, tuple[str, dict[str, float]]] = {
    "PARALLEL_UP_100": ("UST curve +100bp parallel", {f: 1.00 for f in
                        ["UST_3M", "UST_1Y", "UST_2Y", "UST_5Y", "UST_10Y", "UST_30Y"]}),
    "BEAR_STEEPENER": ("Bear steepener: 2Y +25bp, 10Y +75bp, 30Y +100bp",
                       {"UST_3M": 0.10, "UST_1Y": 0.15, "UST_2Y": 0.25, "UST_5Y": 0.50, "UST_10Y": 0.75, "UST_30Y": 1.00}),
    "CREDIT_BLOWOUT": ("Credit blowout: IG +75bp, HY +300bp, HYG -12%",
                       {"IG_OAS": 0.75, "HY_OAS": 3.00, "HYG": -0.12}),
    "EQUITY_CRASH": ("Equity crash: S&P -20%, tech -25%, VIX +25pts",
                     {"SPY": -0.20, "QQQ": -0.25, "XLK": -0.25, "XLF": -0.25, "XLE": -0.15, "XLV": -0.12, "VIX": 25.0}),
    "USD_RALLY": ("USD rally: EUR -8%, GBP -8%, USD/JPY +10%", {"EURUSD": -0.08, "GBPUSD": -0.08, "USDJPY": 0.10}),
    "OIL_COLLAPSE": ("Oil collapse: Brent -35%, WTI -40%", {"BRENT": -0.35, "WTI": -0.40}),
    "STAGFLATION": ("Stagflation: UST +75bp, equities -15%, VIX +15, IG +50bp, HY +200bp, oil +30%, gold +10%",
                    {**{f: 0.75 for f in ["UST_3M", "UST_1Y", "UST_2Y", "UST_5Y", "UST_10Y", "UST_30Y"]},
                     **{f: -0.15 for f in ["SPY", "QQQ", "XLK", "XLF", "XLE", "XLV"]}, "VIX": 15.0,
                     "IG_OAS": 0.50, "HY_OAS": 2.00, "HYG": -0.08, "BRENT": 0.30, "WTI": 0.30, "GLD": 0.10}),
}


def _to_shock_vector(base: pd.Series, natural: dict[str, float]) -> np.ndarray:
    s = np.zeros(len(FACTOR_NAMES))
    for f, v in natural.items():
        fac = FACTOR_BY_NAME[f]
        if fac.risk_class in ("rates", "credit") and fac.shock == "abs":
            s[F_IDX[f]] = v
        elif fac.name == "VIX":
            s[F_IDX[f]] = v
        elif fac.shock == "abs":                       # WTI: relative input -> absolute $
            s[F_IDX[f]] = base[f] * v
        else:
            s[F_IDX[f]] = np.log1p(v)
    return s


def _natural_from_shock(f: str, base_val: float, shock: float) -> float:
    fac = FACTOR_BY_NAME[f]
    if fac.sens_unit == "bp":
        return shock * 100            # bp
    if fac.sens_unit == "volpt":
        return shock
    if fac.shock == "abs":
        return shock / base_val * 100
    return (np.exp(shock) - 1) * 100  # %


def run_stress(eng: Engine) -> tuple[pd.DataFrame, pd.DataFrame]:
    t_idx = len(eng.dates) - 1
    d = eng.dates[-1]
    base = eng.L.loc[d]
    V = eng.unit_values(eng._lv(base), d)[0]
    scen_defs, shock_rows = [], []

    for sid, label, s0, s1 in HISTORICAL:
        L = eng.L
        a, b = L.index[L.index <= pd.Timestamp(s0)][-1], L.index[L.index <= pd.Timestamp(s1)][-1]
        vec = np.array([(L.at[b, f] - L.at[a, f]) if FACTOR_BY_NAME[f].shock == "abs"
                        else np.log(L.at[b, f] / L.at[a, f]) for f in FACTOR_NAMES])
        proxied = [f for f in FACTOR_NAMES if eng.proxied.loc[a:b, f].any()]
        scen_defs.append((sid, "historical", label, vec, ", ".join(proxied)))
    for sid, (label, nat) in HYPOTHETICAL.items():
        scen_defs.append((sid, "hypothetical", label, _to_shock_vector(base, nat), ""))

    rows = []
    for sid, stype, label, vec, proxied in scen_defs:
        unit = eng.unit_values(eng._lv(base, vec[None, :]), d)[0] - V
        line = unit[eng.book.line_inst] * eng.book.qty[t_idx]
        for k, (desk, iid) in enumerate(eng.book.lines.itertuples(index=False)):
            if eng.book.qty[t_idx][k] != 0:
                rows.append(dict(scenario_id=sid, scenario_type=stype, scenario_label=label, desk=desk,
                                 instrument_id=iid, pnl=line[k], proxied_factors=proxied))
        for f in FACTOR_NAMES:
            if vec[F_IDX[f]] != 0:
                shock_rows.append(dict(scenario_id=sid, factor=f, shock=vec[F_IDX[f]],
                                       move_natural=_natural_from_shock(f, base[f], vec[F_IDX[f]]),
                                       unit=FACTOR_BY_NAME[f].sens_unit))
    return pd.DataFrame(rows), pd.DataFrame(shock_rows)


def reverse_stress(eng: Engine, sens_asof: pd.DataFrame, loss_limits: dict[str, float],
                   k_max: float = 40.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Most plausible joint move that produces a loss equal to the limit.

    Under a Gaussian model of daily factor moves with covariance Sigma (500d), the most
    likely move with linear loss L lies along x* = -Sigma s / sqrt(s'Sigma s) (unit
    Mahalanobis length). We walk along that direction with FULL revaluation and bisect for
    the multiple k (in 1-day standard deviations) at which the loss hits the limit.
    """
    t_idx = len(eng.dates) - 1
    d = eng.dates[-1]
    base = eng.L.loc[d]
    V = eng.unit_values(eng._lv(base), d)[0]
    M = eng.moves.loc[:d].iloc[-VAR_LOOKBACK:].to_numpy()
    cov = np.cov(M, rowvar=False)
    summary, moves = [], []
    for scope in SCOPES:
        if scope not in loss_limits:
            continue
        s = sens_asof[sens_asof.desk == scope].set_index("factor")["sensitivity"].reindex(FACTOR_NAMES).fillna(0).to_numpy()
        sig = np.sqrt(s @ cov @ s)
        if sig <= 0:
            continue
        x_unit = -(cov @ s) / sig                       # move per 1 sigma, in sensitivity units

        def shock_for(k: float) -> np.ndarray:
            mv = k * x_unit
            out = np.zeros_like(mv)
            for j, f in enumerate(FACTOR_NAMES):
                u = FACTOR_BY_NAME[f].sens_unit
                if u == "bp":
                    out[j] = mv[j] * 0.01
                elif u == "volpt":
                    out[j] = mv[j]
                elif FACTOR_BY_NAME[f].shock == "abs":
                    out[j] = base[f] * mv[j] / 100
                else:
                    out[j] = np.log1p(max(mv[j] / 100, -0.95))
            return out

        def loss(k: float) -> float:
            unit = eng.unit_values(eng._lv(base, shock_for(k)[None, :]), d)[0] - V
            pnl = eng.book.desk_pnl(eng.book.line_pnl(unit[None, :], t_idx))[scope][0]
            return -pnl

        limit = loss_limits[scope]
        lo, hi = 0.0, k_max
        breachable = loss(hi) >= limit
        if breachable:
            for _ in range(60):
                mid = 0.5 * (lo + hi)
                if loss(mid) >= limit:
                    hi = mid
                else:
                    lo = mid
            k = hi
        else:
            k = np.nan
        summary.append(dict(desk=scope, loss_limit=limit, breachable_within_k_max=breachable, k_sigma_1d=k,
                            k_sigma_10d=k / np.sqrt(10) if breachable else np.nan,
                            linear_k=limit / sig, prob_1d_normal=norm.sf(k) if breachable else np.nan,
                            one_in_n_days=1 / norm.sf(k) if breachable else np.nan))
        if breachable:
            sh = shock_for(k)
            contrib = s * k * x_unit
            for j, f in enumerate(FACTOR_NAMES):
                if abs(sh[j]) > 1e-12:
                    moves.append(dict(desk=scope, factor=f, move_natural=_natural_from_shock(f, base[f], sh[j]),
                                      unit=FACTOR_BY_NAME[f].sens_unit, linear_pnl_contribution=contrib[j]))
    return pd.DataFrame(summary), pd.DataFrame(moves)
