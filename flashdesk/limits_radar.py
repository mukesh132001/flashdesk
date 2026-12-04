"""Limits / Volcker-style desk metrics and the emerging-risk radar."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import (DESKS, FACTOR_BY_NAME, FACTOR_NAMES, HYG_DURATION, LIMIT_BREACH, LIMIT_WARN,
                     VAR_LOOKBACK)
from .var import component_var

# FICTIONAL desk limits (round numbers set near typical usage so the flag logic is exercised).
# Units: var99 $ (1-day 99% HS VaR); dv01/cs01 $ per bp; deltas $ per 1% move; vega $ per vol pt;
# stress_loss $ (used by the reverse stress test).
LIMITS: dict[str, dict[str, float]] = {
    "RATES": {"var99": 2_500_000, "dv01": 75_000, "stress_loss": 15_000_000},
    "CREDIT": {"var99": 1_500_000, "dv01": 40_000, "cs01": 100_000, "stress_loss": 10_000_000},
    "FX": {"var99": 2_000_000, "fx_delta_gross": 2_000_000, "stress_loss": 12_000_000},
    "EQUITIES": {"var99": 2_000_000, "eq_delta_net": 600_000, "vega": 300_000, "stress_loss": 15_000_000},
    "COMMODITIES": {"var99": 1_500_000, "cmdty_delta_gross": 600_000, "stress_loss": 10_000_000},
    "TOTAL": {"var99": 5_000_000, "stress_loss": 40_000_000},
}
METRIC_LABEL = {"var99": "1d 99% VaR (HS)", "dv01": "Net DV01 ($/bp)", "cs01": "Net CS01 ($/bp, incl. HYG look-through)",
                "fx_delta_gross": "Gross FX delta ($/1%)", "eq_delta_net": "Net equity delta ($/1%)",
                "vega": "Vega ($/vol pt)", "cmdty_delta_gross": "Gross commodity delta ($/1%)",
                "stress_loss": "Stress loss limit ($)"}


def limits_table() -> pd.DataFrame:
    return pd.DataFrame([dict(desk=d, metric=m, metric_label=METRIC_LABEL[m], limit_value=v)
                         for d, ms in LIMITS.items() for m, v in ms.items()])


def desk_metrics(risk_daily: pd.DataFrame, sens_daily: pd.DataFrame) -> pd.DataFrame:
    """Daily metric values per desk (long format)."""
    s = sens_daily.copy()
    s["cls"] = s.factor.map(lambda f: FACTOR_BY_NAME[f].risk_class)
    rows = []
    for (d, desk), g in s.groupby(["date", "desk"]):
        by_f = g.set_index("factor")["sensitivity"]
        rates = by_f[[f for f in by_f.index if FACTOR_BY_NAME[f].risk_class == "rates"]].sum()
        cs01 = by_f.get("IG_OAS", 0.0) + by_f.get("HY_OAS", 0.0) - HYG_DURATION * by_f.get("HYG", 0.0) * 0.01
        fx = by_f[[f for f in by_f.index if FACTOR_BY_NAME[f].risk_class == "fx"]].abs().sum()
        eq = by_f[[f for f in by_f.index if FACTOR_BY_NAME[f].risk_class == "equity"]].sum()
        cm = by_f[[f for f in by_f.index if FACTOR_BY_NAME[f].risk_class == "commodity"]].abs().sum()
        vals = {"dv01": rates, "cs01": cs01, "fx_delta_gross": fx, "eq_delta_net": eq,
                "vega": by_f.get("VIX", 0.0), "cmdty_delta_gross": cm}
        for m, v in vals.items():
            rows.append(dict(date=d, desk=desk, metric=m, value=float(v)))
    out = pd.DataFrame(rows)
    var = risk_daily[["date", "desk", "var99_hs"]].rename(columns={"var99_hs": "value"}).assign(metric="var99")
    return pd.concat([out, var[["date", "desk", "metric", "value"]]], ignore_index=True)


def limit_usage(metrics: pd.DataFrame) -> pd.DataFrame:
    lim = limits_table()
    u = metrics.merge(lim, on=["desk", "metric"], how="inner")
    u["utilization"] = u["value"].abs() / u["limit_value"]
    u["status"] = np.select([u.utilization >= LIMIT_BREACH, u.utilization >= LIMIT_WARN], ["BREACH", "WARNING"], "OK")
    return u.sort_values(["desk", "metric", "date"]).reset_index(drop=True)


# ------------------------------------------------------------------------------------
# Volcker-style inventory aging (FIFO lots)
# ------------------------------------------------------------------------------------
AGE_BUCKETS = [(0, 30, "0-30d"), (31, 60, "31-60d"), (61, 90, "61-90d"), (91, 180, "91-180d"),
               (181, 365, "181-365d"), (366, 10_000, ">365d")]


def fifo_lots(blotter: pd.DataFrame) -> pd.DataFrame:
    lots = []
    for (desk, iid), g in blotter.sort_values("trade_date").groupby(["desk", "instrument_id"]):
        open_lots: list[list] = []                 # [trade_date, qty]
        for t in g.itertuples(index=False):
            q = t.quantity
            while q != 0 and open_lots and np.sign(open_lots[0][1]) != np.sign(q):
                take = min(abs(q), abs(open_lots[0][1])) * np.sign(q)
                open_lots[0][1] += take
                q -= take
                if abs(open_lots[0][1]) < 1e-9:
                    open_lots.pop(0)
            if q != 0:
                open_lots.append([t.trade_date, q])
        for d, q in open_lots:
            lots.append(dict(desk=desk, instrument_id=iid, lot_trade_date=d, quantity=q))
    return pd.DataFrame(lots)


def inventory_aging(blotter: pd.DataFrame, unit_value: dict[str, float], as_of: pd.Timestamp) -> pd.DataFrame:
    lots = fifo_lots(blotter[blotter.trade_date <= as_of])
    lots["age_days"] = (as_of - lots.lot_trade_date).dt.days
    lots["age_bucket"] = lots.age_days.map(lambda a: next(lbl for lo, hi, lbl in AGE_BUCKETS if lo <= a <= hi))
    lots["market_value"] = lots.apply(lambda r: r.quantity * unit_value[r.instrument_id], axis=1)
    lots["side"] = np.where(lots.market_value >= 0, "asset", "liability")
    lots["as_of"] = as_of
    return lots


# ------------------------------------------------------------------------------------
# Emerging-risk radar
# ------------------------------------------------------------------------------------
def vol_regime(moves: pd.DataFrame, as_of: pd.Timestamp, window: int = 20, ref_days: int = 756) -> pd.DataFrame:
    """20d realised vol vs its own 3-year history -> z-score and full-history percentile."""
    mv = moves.loc[:as_of]
    rv = mv.rolling(window).std() * np.sqrt(252)
    rows = []
    for f in FACTOR_NAMES:
        hist = rv[f].dropna()
        ref = hist.iloc[-ref_days:]
        cur = hist.iloc[-1]
        z = (cur - ref.mean()) / ref.std() if ref.std() > 0 else 0.0
        pct = float((hist <= cur).mean())
        flag = "ELEVATED" if z >= 2 else ("COMPRESSED" if z <= -1.5 else "NORMAL")
        rows.append(dict(as_of=as_of, factor=f, risk_class=FACTOR_BY_NAME[f].risk_class,
                         unit=FACTOR_BY_NAME[f].sens_unit, vol_20d_ann=float(cur), vol_3y_mean=float(ref.mean()),
                         z_score=float(z), percentile_full_history=pct, regime_flag=flag))
    return pd.DataFrame(rows)


def concentration(sens_asof: pd.DataFrame, moves: pd.DataFrame, as_of: pd.Timestamp,
                  threshold: float = 0.60) -> pd.DataFrame:
    """Euler (parametric) contribution of each factor to desk risk; flags single-factor dominance."""
    M = moves.loc[:as_of].iloc[-VAR_LOOKBACK:].to_numpy()
    cov = np.cov(M, rowvar=False)
    rows = []
    for desk in DESKS + ["TOTAL"]:
        s = sens_asof[sens_asof.desk == desk].set_index("factor")["sensitivity"].reindex(FACTOR_NAMES).fillna(0).to_numpy()
        share = component_var(s, cov)
        for f, sh, sv in zip(FACTOR_NAMES, share, s):
            if sv != 0:
                rows.append(dict(as_of=as_of, desk=desk, factor=f, sensitivity=sv, risk_share=float(sh),
                                 concentration_flag=bool(sh >= threshold)))
    return pd.DataFrame(rows)
