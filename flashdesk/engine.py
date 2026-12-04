"""Core daily engine: revaluation, sensitivities, P&L + explain, HPL/RTPL, VaR/ES.

Two views of the same book:

* Front office (FO): full revaluation on every factor -> HPL (hypothetical P&L: yesterday's
  positions revalued on today's market, incl. carry/theta and coupons).
* Risk model (RM): what the VaR/ES model "sees". It differs from FO in two documented ways:
    1. only 4 curve nodes: 3M and 1Y moves are proxied by the 2Y move;
    2. no HYG risk factor: the ETF is mapped look-through to -D x (dHY_OAS + dUST_5Y).
  RTPL = RM revaluation with the day's actual factor moves. VaR/ES use RM scenarios.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .book import Book
from .config import (BACKTEST_DAYS, BUMP, CAPITAL_AVG_DAYS, DESKS, ES_LOOKBACK, EWMA_LAMBDA, FACTOR_BY_NAME,
                     FACTOR_NAMES, HYG_DURATION, LH_BUCKETS, RISK_MODEL_SHORT_END_PROXY,
                     STRESS_SEARCH, VAR_LOOKBACK)
from .market import MarketData, apply_shocks, shocks
from .pricing import Instrument, cash, price
from .var import hs_es, hs_var, lh_scaled_es, parametric_var

F_IDX = {f: j for j, f in enumerate(FACTOR_NAMES)}
RISK_CLASSES = ["rates", "credit", "fx", "equity", "vol", "commodity"]
FACTOR_CLASS = np.array([FACTOR_BY_NAME[f].risk_class for f in FACTOR_NAMES])
FACTOR_LH = np.array([FACTOR_BY_NAME[f].lh for f in FACTOR_NAMES])
SCOPES = DESKS + ["TOTAL"]


def to_risk_model(S: np.ndarray) -> np.ndarray:
    """Map front-office factor shocks (n x F) to the risk model's view."""
    S = np.array(S, dtype=float, copy=True)
    proxy = S[:, F_IDX[RISK_MODEL_SHORT_END_PROXY]]
    S[:, F_IDX["UST_3M"]] = proxy
    S[:, F_IDX["UST_1Y"]] = proxy
    S[:, F_IDX["HYG"]] = -HYG_DURATION * (S[:, F_IDX["HY_OAS"]] + S[:, F_IDX["UST_5Y"]]) / 100.0
    return S


def mask_lh(S: np.ndarray, lh_min: int, keep: np.ndarray | None = None) -> np.ndarray:
    """Zero the shocks of factors with liquidity horizon < lh_min (and outside `keep`)."""
    m = FACTOR_LH >= lh_min
    if keep is not None:
        m &= keep
    return S * m[None, :]


@dataclass
class EngineResult:
    pnl_lines: pd.DataFrame
    risk_daily: pd.DataFrame
    sens_daily: pd.DataFrame
    ses_daily: pd.DataFrame
    stress_window: dict
    calc_dates: pd.DatetimeIndex


class Engine:
    def __init__(self, md: MarketData, book: Book):
        self.md, self.book = md, book
        self.L = md.levels
        self.dates = book.dates
        self.insts: list[Instrument] = book.instrument_list()
        self.S1 = shocks(self.L, 1)                         # FO 1-day shocks
        self.S10 = shocks(self.L, 10)                       # FO 10-day overlapping shocks
        self.S1_np = self.S1.to_numpy()
        self.S10_np = self.S10.to_numpy()
        self.moves = self._moves_sens_units()
        self.proxied = md.is_proxy.reindex(self.L.index)
        self._ewma()
        self.unit_eod: dict[pd.Timestamp, np.ndarray] = {}

    # ---------------------------------------------------------------------------------
    def _ewma(self, lam: float = EWMA_LAMBDA, seed: int = 250) -> None:
        """Per-factor EWMA vol of 1-day shocks (for FHS) and EWMA covariance of moves in
        sensitivity units (for EWMA parametric VaR), both RiskMetrics-style recursions.

        sig_pred[t] = vol forecast for day t made at t-1 (used to de-volatilise shock t)
        sig_next[t] = vol forecast for day t+1 made at t (used to re-volatilise scenarios)."""
        S = np.nan_to_num(self.S1_np)
        v = np.var(S[:seed], axis=0)
        pred = np.empty_like(S)
        for t in range(len(S)):
            pred[t] = v
            v = lam * v + (1 - lam) * S[t] ** 2
        floor = 1e-12
        self.sig_pred = np.sqrt(np.maximum(pred, floor))
        self.sig_next = np.sqrt(np.maximum(lam * pred + (1 - lam) * S ** 2, floor))
        M = np.nan_to_num(self.moves.to_numpy())
        C = np.cov(M[:seed], rowvar=False)
        want = set(self.dates)
        self.cov_ewma: dict[pd.Timestamp, np.ndarray] = {}
        for t, d in enumerate(self.moves.index):
            C = lam * C + (1 - lam) * np.outer(M[t], M[t])
            if d in want:
                self.cov_ewma[d] = C.copy()

    # ---------------------------------------------------------------------------------
    def _moves_sens_units(self) -> pd.DataFrame:
        L = self.L
        out = {}
        for f in FACTOR_NAMES:
            u = FACTOR_BY_NAME[f].sens_unit
            if u == "bp":
                out[f] = L[f].diff() / 0.01
            elif u == "volpt":
                out[f] = L[f].diff()
            else:
                out[f] = L[f].pct_change(fill_method=None) * 100
        return pd.DataFrame(out).iloc[1:]

    def _lv(self, base: pd.Series, S: np.ndarray | None = None) -> dict[str, np.ndarray]:
        if S is None:
            return {f: np.array([base[f]], dtype=float) for f in FACTOR_NAMES}
        return apply_shocks(base, S, FACTOR_NAMES)

    def unit_values(self, lv: dict, d: pd.Timestamp) -> np.ndarray:
        return np.column_stack([price(i, lv, d) for i in self.insts])

    def unit_sens(self, base: pd.Series, d: pd.Timestamp) -> np.ndarray:
        """Bump-and-revalue FO sensitivities per unit: (I x F), in sensitivity units."""
        out = np.zeros((len(self.insts), len(FACTOR_NAMES)))
        for i, inst in enumerate(self.insts):
            fs = inst.factors
            lv = {f: np.full(len(fs) + 1, base[f], dtype=float) for f in FACTOR_NAMES}
            for j, f in enumerate(fs, start=1):
                u = FACTOR_BY_NAME[f].sens_unit
                lv[f][j] = base[f] * (1 + BUMP[u]) if u == "pct" else base[f] + BUMP[u]
            v = price(inst, lv, d)
            for j, f in enumerate(fs, start=1):
                out[i, F_IDX[f]] = v[j] - v[0]
        return out

    def scope_pnl(self, unit_pnl: np.ndarray, t_idx: int) -> dict[str, np.ndarray]:
        return self.book.desk_pnl(self.book.line_pnl(unit_pnl, t_idx))

    # ---------------------------------------------------------------------------------
    def run(self, verbose: bool = True) -> EngineResult:
        dates, L, bk = self.dates, self.L, self.book
        n_dates = len(dates)
        pnl_rows, risk_rows, sens_rows = [], [], []
        prev = None                                           # cache of previous day's state
        line_desk, line_inst = bk.line_desk, bk.lines.instrument_id.to_numpy()

        for t_idx, d in enumerate(dates):
            base = L.loc[d]
            V = self.unit_values(self._lv(base), d)[0]                 # (I,)
            self.unit_eod[d] = V
            sens = self.unit_sens(base, d)                              # (I, F)

            # ---------------- P&L for day d (positions at EOD of previous date) -------
            if prev is not None:
                d0, base0, V0, sens0 = prev
                q0 = bk.qty[t_idx - 1]
                cash_u = np.array([cash(i, d0, d) for i in self.insts])
                V_theta = self.unit_values(self._lv(base0), d)[0]
                s_fo = self.S1.loc[d].to_numpy()[None, :]
                V_rm = self.unit_values(self._lv(base0, to_risk_model(s_fo)), d)[0]
                hpl_u = V - V0 + cash_u
                theta_u = V_theta - V0 + cash_u
                rtpl_u = V_rm - V0 + cash_u
                mv = self.moves.loc[d].to_numpy()
                contrib = sens0 * mv[None, :]                           # (I, F)
                ex = np.column_stack([contrib[:, FACTOR_CLASS == rc].sum(axis=1) for rc in RISK_CLASSES])
                li = bk.line_inst
                for k in range(len(line_desk)):
                    i = li[k]
                    q = q0[k]
                    if q == 0:
                        continue
                    exk = ex[i] * q
                    hpl, theta = hpl_u[i] * q, theta_u[i] * q
                    pnl_rows.append(dict(date=d, desk=line_desk[k], instrument_id=line_inst[k], quantity=q,
                                         hpl=hpl, rtpl=rtpl_u[i] * q, theta=theta,
                                         **{f"ex_{rc}": exk[j] for j, rc in enumerate(RISK_CLASSES)},
                                         unexplained=hpl - theta - exk.sum()))

            # ---------------- Risk measures at EOD d (positions at EOD d) --------------
            q = bk.qty[t_idx]
            loc = self.S1.index.get_indexer([d])[0]
            S_hist = self.S1_np[max(0, loc - VAR_LOOKBACK + 1): loc + 1]
            S_rm = to_risk_model(S_hist)
            unit_pnl = self.unit_values(self._lv(base, S_rm), d) - V[None, :]
            scen = self.scope_pnl(unit_pnl, t_idx)
            # filtered HS: de-volatilise each historical shock by its own EWMA vol, re-scale
            # to today's EWMA vol, then map into the risk model
            lo = max(0, loc - VAR_LOOKBACK + 1)
            S_fhs = S_hist / self.sig_pred[lo:loc + 1] * self.sig_next[loc][None, :]
            unit_fhs = self.unit_values(self._lv(base, to_risk_model(S_fhs)), d) - V[None, :]
            scen_fhs = self.scope_pnl(unit_fhs, t_idx)

            # parametric (delta-normal, FO sensitivities, same lookback)
            M = self.moves.iloc[max(0, loc - VAR_LOOKBACK + 1): loc + 1].to_numpy()
            cov = np.cov(M, rowvar=False)
            line_sens = sens[bk.line_inst] * q[:, None]                 # (K, F)

            # current-period 10-day ES with liquidity-horizon cascade (RM, 250 overlapping)
            loc10 = self.S10.index.get_indexer([d])[0]
            S10 = self.S10_np[max(0, loc10 - ES_LOOKBACK + 1): loc10 + 1]
            es_lh = self._es_lh(base, d, t_idx, S10, V)

            for scope in SCOPES:
                p = scen[scope]
                m = np.ones(len(q), bool) if scope == "TOTAL" else (line_desk == scope)
                s_vec = line_sens[m].sum(axis=0)
                risk_rows.append(dict(date=d, desk=scope,
                                      var95_hs=hs_var(p, 0.95), var975_hs=hs_var(p, 0.975),
                                      var99_hs=hs_var(p, 0.99), es975_1d_hs=hs_es(p, 0.975),
                                      var95_param=parametric_var(s_vec, cov, 0.95),
                                      var99_param=parametric_var(s_vec, cov, 0.99),
                                      var95_fhs=hs_var(scen_fhs[scope], 0.95),
                                      var975_fhs=hs_var(scen_fhs[scope], 0.975),
                                      var99_fhs=hs_var(scen_fhs[scope], 0.99),
                                      var99_ewma=parametric_var(s_vec, self.cov_ewma[d], 0.99),
                                      es975_10d_lh=es_lh[scope]))
                for j, f in enumerate(FACTOR_NAMES):
                    if s_vec[j] != 0:
                        sens_rows.append(dict(date=d, desk=scope, factor=f, sensitivity=s_vec[j]))

            prev = (d, base, V, sens)
            if verbose and (t_idx % 25 == 0 or t_idx == n_dates - 1):
                print(f"  engine {t_idx + 1}/{n_dates} {d.date()}", flush=True)

        pnl_lines = pd.DataFrame(pnl_rows)
        risk_daily = pd.DataFrame(risk_rows)
        sens_daily = pd.DataFrame(sens_rows)
        stress_window = self.select_stress_window()
        ses_daily = self.stressed_es_daily(stress_window)
        return EngineResult(pnl_lines, risk_daily, sens_daily, ses_daily, stress_window, dates)

    # ---------------------------------------------------------------------------------
    def _es_lh(self, base, d, t_idx, S10_fo: np.ndarray, V: np.ndarray,
               keep: np.ndarray | None = None) -> dict[str, float]:
        """LH-cascaded 10-day ES (97.5%) per scope. Masking happens on FO shocks, then the
        RM transform is applied, so look-through mapped instruments follow their drivers."""
        per_bucket = {s: [] for s in SCOPES}
        for lh in LH_BUCKETS:
            Sm = mask_lh(S10_fo, lh, keep)
            if not Sm.any():
                for s in SCOPES:
                    per_bucket[s].append(0.0)
                continue
            unit = self.unit_values(self._lv(base, to_risk_model(Sm)), d) - V[None, :]
            sp = self.scope_pnl(unit, t_idx)
            for s in SCOPES:
                per_bucket[s].append(hs_es(sp[s], 0.975))
        return {s: lh_scaled_es(per_bucket[s]) for s in SCOPES}

    def reduced_set_mask(self, start, end) -> np.ndarray:
        """Factors with genuine (non-proxied) history over the window."""
        win = self.proxied.loc[start:end]
        return ~win.any(axis=0).reindex(FACTOR_NAMES).to_numpy()

    def select_stress_window(self, window: int = 250, step: int = 5) -> dict:
        """Pick the 12-month window in STRESS_SEARCH that maximises the as-of portfolio's
        reduced-set, LH-cascaded 10-day ES (FRTB-style stress-period identification)."""
        t_idx = len(self.dates) - 1
        d = self.dates[-1]
        base = self.L.loc[d]
        V = self.unit_values(self._lv(base), d)[0]
        S10 = self.S10.loc[STRESS_SEARCH[0]:STRESS_SEARCH[1]]
        keep = self.reduced_set_mask(S10.index[0] - pd.Timedelta(days=20), S10.index[-1])
        Snp = S10.to_numpy()
        pnl_b = []                                                     # per LH bucket: (n,) TOTAL
        for lh in LH_BUCKETS:
            Sm = mask_lh(Snp, lh, keep)
            if not Sm.any():
                pnl_b.append(None)
                continue
            unit = self.unit_values(self._lv(base, to_risk_model(Sm)), d) - V[None, :]
            pnl_b.append(self.scope_pnl(unit, t_idx)["TOTAL"])
        best = None
        for s0 in range(0, len(S10) - window + 1, step):
            es_j = [0.0 if p is None else hs_es(p[s0:s0 + window], 0.975) for p in pnl_b]
            es = lh_scaled_es(es_j)
            if best is None or es > best[0]:
                best = (es, s0)
        s0 = best[1]
        return {"start": S10.index[s0], "end": S10.index[s0 + window - 1], "es_total_reduced": best[0],
                "reduced_set": [f for f, k in zip(FACTOR_NAMES, keep) if k],
                "excluded_factors": [f for f, k in zip(FACTOR_NAMES, keep) if not k]}

    def stressed_es_daily(self, sw: dict, days: int = CAPITAL_AVG_DAYS) -> pd.DataFrame:
        """FRTB-style stressed ES per scope for the last `days` dates:
        SES = ES_R,S x max(1, ES_F,C / ES_R,C)   (reduced set R, full set F, stress S, current C).
        Also reports an unscaled full-set stressed ES using proxied spread history."""
        keep = np.array([f in sw["reduced_set"] for f in FACTOR_NAMES])
        S10_stress = self.S10.loc[sw["start"]:sw["end"]].to_numpy()
        rows = []
        for t_idx in range(max(0, len(self.dates) - days), len(self.dates)):
            d = self.dates[t_idx]
            base = self.L.loc[d]
            V = self.unit_values(self._lv(base), d)[0]
            loc10 = self.S10.index.get_indexer([d])[0]
            S10_cur = self.S10_np[max(0, loc10 - ES_LOOKBACK + 1): loc10 + 1]
            es_rs = self._es_lh(base, d, t_idx, S10_stress, V, keep)
            es_rc = self._es_lh(base, d, t_idx, S10_cur, V, keep)
            es_fc = self._es_lh(base, d, t_idx, S10_cur, V)
            es_fs = self._es_lh(base, d, t_idx, S10_stress, V) if t_idx == len(self.dates) - 1 else None
            for s in SCOPES:
                ratio = es_fc[s] / es_rc[s] if es_rc[s] > 0 else np.nan
                rows.append(dict(date=d, desk=s, es_reduced_stress=es_rs[s], es_reduced_current=es_rc[s],
                                 es_full_current=es_fc[s], ratio_full_to_reduced=ratio,
                                 reduced_set_explains=(es_rc[s] / es_fc[s]) if es_fc[s] > 0 else np.nan,
                                 stressed_es=es_rs[s] * max(1.0, ratio if np.isfinite(ratio) else 1.0),
                                 stressed_es_full_proxied=None if es_fs is None else es_fs[s]))
        return pd.DataFrame(rows)


def calc_dates(md: MarketData, book_start: str) -> pd.DatetimeIndex:
    idx = md.levels.index
    return idx[idx >= pd.Timestamp(book_start)]
