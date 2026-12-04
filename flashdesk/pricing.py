"""Vectorised pricers. Every pricer values ONE unit of an instrument for n market scenarios.

    price(inst, lv, date) -> np.ndarray (n,)

`lv` maps factor name -> np.ndarray of levels (n,). Units: yields/spreads in %, FX as quoted,
prices in USD, VIX in vol points. Educational simplifications (see MODEL_CARD.md):

* The Treasury CMT par curve is treated as a zero curve (converted from semi-annual
  bond-equivalent to continuous compounding) and linearly interpolated, flat beyond nodes.
* Corporate bonds: discount at UST zero + index OAS + a static issuer basis (flat term structure).
* SPY options: Black-Scholes with VIX as a flat implied vol (no skew/term structure).
* FX forwards: covered interest parity with a constant foreign rate.
* Crude positions: spot price as a proxy for the front futures contract.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.special import ndtr

from .config import UST_NODES, UST_TENORS

_TENORS = np.asarray(UST_TENORS)
DAYS_PER_YEAR = 365.25


@dataclass
class Instrument:
    instrument_id: str
    instrument_type: str          # bond | etf | fx_spot | fx_fwd | eq_option | commodity
    description: str
    params: dict = field(default_factory=dict)

    # ---- dependencies (front-office factor set) ----------------------------------
    @property
    def factors(self) -> list[str]:
        p, t = self.params, self.instrument_type
        if t == "bond":
            return UST_NODES + ([p["spread_factor"]] if p.get("spread_factor") else [])
        if t in ("etf", "commodity", "fx_spot"):
            return [p["factor"]]
        if t == "fx_fwd":
            return [p["factor"]] + UST_NODES
        if t == "eq_option":
            return [p["underlying"], p["vol_factor"]] + UST_NODES
        raise ValueError(t)

    # ---- cached bond schedule -------------------------------------------------------
    def coupon_dates(self) -> pd.DatetimeIndex:
        if "_cf" not in self.params:
            mat = pd.Timestamp(self.params["maturity"])
            n = int(np.ceil((mat - pd.Timestamp("2000-01-01")).days / 182)) + 2
            dates = [mat - pd.DateOffset(months=6 * k) for k in range(n)]
            self.params["_cf"] = pd.DatetimeIndex(sorted(d for d in dates if d > pd.Timestamp("2000-01-01")))
        return self.params["_cf"]


def year_frac(d0: pd.Timestamp, d1) -> np.ndarray:
    return (pd.DatetimeIndex(np.atleast_1d(d1)) - d0).days.to_numpy() / DAYS_PER_YEAR


def zero_rates(lv: dict[str, np.ndarray], T: np.ndarray) -> np.ndarray:
    """Continuous zero rates (decimal), shape (n, len(T)), from CMT nodes in %."""
    Y = np.stack([np.atleast_1d(lv[f]) for f in UST_NODES], axis=1) / 100.0
    Z = 2.0 * np.log1p(Y / 2.0)                         # BEY (s.a.) -> continuous
    T = np.atleast_1d(np.asarray(T, dtype=float))
    idx = np.clip(np.searchsorted(_TENORS, T, side="right") - 1, 0, len(_TENORS) - 2)
    w = np.clip((T - _TENORS[idx]) / (_TENORS[idx + 1] - _TENORS[idx]), 0.0, 1.0)
    return Z[:, idx] * (1 - w) + Z[:, idx + 1] * w


def _n(lv: dict[str, np.ndarray]) -> int:
    return len(np.atleast_1d(next(iter(lv.values()))))


def price_bond(inst: Instrument, lv: dict, date: pd.Timestamp) -> np.ndarray:
    p = inst.params
    cfd = inst.coupon_dates()
    fut = cfd[cfd > date]
    if len(fut) == 0:
        return np.zeros(_n(lv))
    t = year_frac(date, fut)
    cpn = p["coupon"] / 100.0 / 2.0
    cf = np.full(len(t), cpn)
    cf[-1] += 1.0
    z = zero_rates(lv, t)
    if p.get("spread_factor"):
        s = (np.atleast_1d(lv[p["spread_factor"]]) + p.get("spread_basis", 0.0)) / 100.0
        z = z + s[:, None]
    return np.exp(-z * t[None, :]) @ cf


def bond_cash(inst: Instrument, d0: pd.Timestamp, d1: pd.Timestamp) -> float:
    """Coupon (and principal) cash received per unit face in (d0, d1]."""
    cfd = inst.coupon_dates()
    paid = cfd[(cfd > d0) & (cfd <= d1)]
    mat = pd.Timestamp(inst.params["maturity"])
    cash = len(paid) * inst.params["coupon"] / 100.0 / 2.0
    if d0 < mat <= d1:
        cash += 1.0
    return cash


def price_fx_spot(inst: Instrument, lv: dict, date) -> np.ndarray:
    s = np.atleast_1d(lv[inst.params["factor"]]).astype(float)
    return 1.0 / s if inst.params.get("inverse") else s


def price_fx_fwd(inst: Instrument, lv: dict, date: pd.Timestamp) -> np.ndarray:
    p = inst.params
    tau = max(year_frac(date, pd.Timestamp(p["maturity"]))[0], 0.0)
    s = price_fx_spot(inst, lv, date)
    r = zero_rates(lv, np.array([max(tau, 1e-6)]))[:, 0]
    return s * np.exp(-p["foreign_rate"] / 100.0 * tau) - p["strike"] * np.exp(-r * tau)


def black_scholes(S, K, tau, sigma, r, q, call: bool) -> np.ndarray:
    S, sigma, r = np.atleast_1d(S), np.maximum(np.atleast_1d(sigma), 1e-4), np.atleast_1d(r)
    if tau <= 0:
        return np.maximum(S - K, 0.0) if call else np.maximum(K - S, 0.0)
    sq = sigma * np.sqrt(tau)
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma**2) * tau) / sq
    d2 = d1 - sq
    if call:
        return S * np.exp(-q * tau) * ndtr(d1) - K * np.exp(-r * tau) * ndtr(d2)
    return K * np.exp(-r * tau) * ndtr(-d2) - S * np.exp(-q * tau) * ndtr(-d1)


def price_eq_option(inst: Instrument, lv: dict, date: pd.Timestamp) -> np.ndarray:
    p = inst.params
    tau = max(year_frac(date, pd.Timestamp(p["maturity"]))[0], 0.0)
    S = np.atleast_1d(lv[p["underlying"]])
    vol = np.atleast_1d(lv[p["vol_factor"]]) / 100.0
    r = zero_rates(lv, np.array([max(tau, 1e-6)]))[:, 0]
    return black_scholes(S, p["strike"], tau, vol, r, p["div_yield"] / 100.0, p["option_type"] == "call")


def price_linear(inst: Instrument, lv: dict, date) -> np.ndarray:
    return np.atleast_1d(lv[inst.params["factor"]]).astype(float)


_PRICERS = {"bond": price_bond, "fx_spot": price_fx_spot, "fx_fwd": price_fx_fwd,
            "eq_option": price_eq_option, "etf": price_linear, "commodity": price_linear}


def price(inst: Instrument, lv: dict, date: pd.Timestamp) -> np.ndarray:
    return _PRICERS[inst.instrument_type](inst, lv, pd.Timestamp(date))


def cash(inst: Instrument, d0: pd.Timestamp, d1: pd.Timestamp) -> float:
    return bond_cash(inst, d0, d1) if inst.instrument_type == "bond" else 0.0
