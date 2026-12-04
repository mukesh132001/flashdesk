"""Actual P&L (APL) = HPL + day-1 P&L of new trades (execution vs end-of-day mark) - fees.

HPL holds yesterday's positions fixed; APL also contains what today's trading did. Here new
trades are executed at the EOD mid +/- half the bid/offer (paying the spread) plus commissions,
using the fictional cost model in config.HALF_SPREAD / COMMISSION. FRTB backtests both.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import COMMISSION, HALF_SPREAD


def _cost_key(inst) -> str:
    p, t = inst.params, inst.instrument_type
    if t == "bond":
        sf = p.get("spread_factor")
        return "UST" if not sf else ("IG" if sf == "IG_OAS" else "HY")
    if t == "etf":
        return "HYG" if inst.instrument_id == "HYG" else "etf"
    return t


def _notional_unit(inst, unit_value: float, levels: pd.Series) -> float:
    t = inst.instrument_type
    if t == "bond":
        return 1.0
    if t in ("fx_spot", "fx_fwd"):
        s = levels[inst.params["factor"]]
        return 1.0 / s if inst.params.get("inverse") else s
    return abs(unit_value)            # ETF / crude price, option premium


def new_trade_pnl(blotter: pd.DataFrame, insts: dict, inst_index: dict, unit_eod: dict,
                  levels: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for t in blotter.itertuples(index=False):
        d = pd.Timestamp(t.trade_date)
        if d not in unit_eod:
            continue
        inst = insts[t.instrument_id]
        mid = float(unit_eod[d][inst_index[t.instrument_id]])
        key = _cost_key(inst)
        half = HALF_SPREAD[key] * _notional_unit(inst, mid, levels.loc[d])
        exec_price = mid + np.sign(t.quantity) * half             # buy above mid, sell below
        fee = COMMISSION.get(inst.instrument_type, 0.0) * abs(t.quantity)
        rows.append(dict(date=d, desk=t.desk, instrument_id=t.instrument_id, trade_id=t.trade_id,
                         quantity=t.quantity, mid=mid, exec_price=exec_price, fees=fee,
                         new_trade_pnl=t.quantity * (mid - exec_price) - fee))
    return pd.DataFrame(rows)
