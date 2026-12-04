"""The fictional trading book: instrument definitions and a deterministic trade blotter.

POSITIONS ARE FICTIONAL. They are sized to give each desk a realistic small-book risk
profile (1-day 99% VaR in the low $ millions) and to tell one story per desk:

* RATES        2s5s10s30s curve book in UST cash.
* CREDIT       Long IG + HY cash bonds, short HYG ETF as a spread hedge, short UST 10Y as a
               rates hedge. The ETF-vs-cash basis is invisible to the risk model -> PLA fail.
* FX           Long EUR & short JPY spot, short EUR/GBP forwards.
* EQUITIES     Long sector ETFs vs short SPY, plus a short SPY put (short vol / negative gamma).
* COMMODITIES  Long gold, long Brent vs short WTI.

Trades are booked at mid on the trade date. Quantity units: bonds = face (USD), ETFs and
options = shares (underlying units), FX = foreign currency units, crude = barrels.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import BOOK_START, DATA_REF, DESKS, RANDOM_SEED
from .market import MarketData
from .pricing import Instrument, black_scholes, price, zero_rates

# Static instrument terms. Data-dependent terms (option strike, FX forward strikes) are set
# when the blotter is generated and then frozen in data/reference/instruments.csv.
INSTRUMENT_SPECS: list[dict] = [
    # ---------------- Treasuries -----------------------------------------------------
    dict(instrument_id="UST_2028_11", instrument_type="bond", description="UST 4.000% 15-Nov-2028",
         coupon=4.000, maturity="2028-11-15", issuer="US Treasury", rating="AA+", asset_class="rates"),
    dict(instrument_id="UST_2030_11", instrument_type="bond", description="UST 4.125% 30-Nov-2030",
         coupon=4.125, maturity="2030-11-30", issuer="US Treasury", rating="AA+", asset_class="rates"),
    dict(instrument_id="UST_2035_11", instrument_type="bond", description="UST 4.375% 15-Nov-2035",
         coupon=4.375, maturity="2035-11-15", issuer="US Treasury", rating="AA+", asset_class="rates"),
    dict(instrument_id="UST_2055_11", instrument_type="bond", description="UST 4.625% 15-Nov-2055",
         coupon=4.625, maturity="2055-11-15", issuer="US Treasury", rating="AA+", asset_class="rates"),
    # ---------------- Corporates (fictional issuers) ---------------------------------
    dict(instrument_id="NWU_2030", instrument_type="bond", description="Northwind Utilities 4.80% 15-Jun-2030",
         coupon=4.80, maturity="2030-06-15", spread_factor="IG_OAS", spread_basis=0.05,
         issuer="Northwind Utilities", rating="A-", csr_bucket=7, sector="Utilities", asset_class="credit"),
    dict(instrument_id="APX_2035", instrument_type="bond", description="Apex Financial 5.20% 01-Mar-2035",
         coupon=5.20, maturity="2035-03-01", spread_factor="IG_OAS", spread_basis=0.30,
         issuer="Apex Financial", rating="BBB+", csr_bucket=3, sector="Financials", asset_class="credit"),
    dict(instrument_id="GRN_2031", instrument_type="bond", description="Granite Industrials 7.25% 01-Sep-2031",
         coupon=7.25, maturity="2031-09-01", spread_factor="HY_OAS", spread_basis=0.40,
         issuer="Granite Industrials", rating="BB-", csr_bucket=12, sector="Industrials", asset_class="credit"),
    dict(instrument_id="HBR_2030", instrument_type="bond", description="Harbor Retail 8.00% 15-Apr-2030",
         coupon=8.00, maturity="2030-04-15", spread_factor="HY_OAS", spread_basis=1.00,
         issuer="Harbor Retail", rating="B", csr_bucket=13, sector="Consumer", asset_class="credit"),
    dict(instrument_id="SKY_2032", instrument_type="bond", description="Skyline Telecom 6.75% 15-Jan-2032",
         coupon=6.75, maturity="2032-01-15", spread_factor="HY_OAS", spread_basis=0.20,
         issuer="Skyline Telecom", rating="BB", csr_bucket=14, sector="Telecom", asset_class="credit"),
    dict(instrument_id="HYG", instrument_type="etf", description="iShares iBoxx $ HY Corp Bond ETF",
         factor="HYG", csr_bucket=18, sector="HY index", asset_class="credit"),
    # ---------------- FX ---------------------------------------------------------------
    dict(instrument_id="EUR_SPOT", instrument_type="fx_spot", description="EUR cash (vs USD)",
         factor="EURUSD", ccy="EUR", asset_class="fx"),
    dict(instrument_id="JPY_SPOT", instrument_type="fx_spot", description="JPY cash (vs USD)",
         factor="USDJPY", ccy="JPY", inverse=True, asset_class="fx"),
    dict(instrument_id="EUR_FWD_2027_03", instrument_type="fx_fwd", description="EUR/USD forward 31-Mar-2027",
         factor="EURUSD", ccy="EUR", maturity="2027-03-31", foreign_rate=2.00, asset_class="fx"),
    dict(instrument_id="GBP_FWD_2027_06", instrument_type="fx_fwd", description="GBP/USD forward 30-Jun-2027",
         factor="GBPUSD", ccy="GBP", maturity="2027-06-30", foreign_rate=4.00, asset_class="fx"),
    # ---------------- Equities ---------------------------------------------------------
    *[dict(instrument_id=t, instrument_type="etf", description=d, factor=t, equity_bucket=b, asset_class="equity")
      for t, d, b in [("SPY", "SPDR S&P 500 ETF", 12), ("QQQ", "Invesco QQQ (Nasdaq-100)", 12),
                      ("XLK", "Technology Select Sector SPDR", 8), ("XLF", "Financial Select Sector SPDR", 8),
                      ("XLE", "Energy Select Sector SPDR", 7), ("XLV", "Health Care Select Sector SPDR", 5)]],
    dict(instrument_id="SPY_P_2027_12", instrument_type="eq_option", description="SPY Dec-2027 90% put",
         underlying="SPY", vol_factor="VIX", maturity="2027-12-17", option_type="put", div_yield=1.20,
         moneyness=0.90, equity_bucket=12, asset_class="equity"),
    # ---------------- Commodities ------------------------------------------------------
    dict(instrument_id="GLD", instrument_type="etf", description="SPDR Gold Shares", factor="GLD",
         commodity_bucket=7, asset_class="commodity"),
    dict(instrument_id="BRENT", instrument_type="commodity", description="Brent crude (spot proxy for front future)",
         factor="BRENT", commodity_bucket=2, asset_class="commodity"),
    dict(instrument_id="WTI", instrument_type="commodity", description="WTI crude (spot proxy for front future)",
         factor="WTI", commodity_bucket=2, asset_class="commodity"),
]

# Target positions per desk: (instrument, size, size_unit). size_unit 'qty' = native units,
# 'usd' = USD notional converted to shares at the trade-date price.
TARGETS: dict[str, list[tuple[str, float, str]]] = {
    "RATES": [("UST_2028_11", 400e6, "qty"), ("UST_2030_11", -250e6, "qty"),
              ("UST_2035_11", 150e6, "qty"), ("UST_2055_11", -40e6, "qty")],
    "CREDIT": [("NWU_2030", 60e6, "qty"), ("APX_2035", 40e6, "qty"), ("GRN_2031", 70e6, "qty"),
               ("HBR_2030", 50e6, "qty"), ("SKY_2032", 40e6, "qty"), ("HYG", -140e6, "usd"),
               ("UST_2035_11", -100e6, "qty")],
    "FX": [("EUR_SPOT", 60e6, "qty"), ("JPY_SPOT", -9e9, "qty"),
           ("EUR_FWD_2027_03", -25e6, "qty"), ("GBP_FWD_2027_06", -40e6, "qty")],
    "EQUITIES": [("XLK", 30e6, "usd"), ("XLF", 25e6, "usd"), ("XLE", 15e6, "usd"), ("XLV", 20e6, "usd"),
                 ("QQQ", 10e6, "usd"), ("SPY", -60e6, "usd"), ("SPY_P_2027_12", -100_000, "qty")],
    "COMMODITIES": [("GLD", 25e6, "usd"), ("BRENT", 300_000, "qty"), ("WTI", -250_000, "qty")],
}
LATE_ADDS = {"SKY_2032": ["2026-05-04", "2026-06-01"]}     # new issue bought later in the year
NO_REBALANCE = {"EUR_FWD_2027_03", "GBP_FWD_2027_06", "SPY_P_2027_12"}
BUILD_DATES = ["2025-11-03", "2025-11-10", "2025-11-17"]
BUILD_WEIGHTS = [0.40, 0.35, 0.25]

_REF_COLS = ["instrument_id", "instrument_type", "description", "asset_class", "factor", "ccy", "inverse",
             "coupon", "maturity", "spread_factor", "spread_basis", "issuer", "rating", "sector",
             "csr_bucket", "equity_bucket", "commodity_bucket", "underlying", "vol_factor", "option_type",
             "strike", "div_yield", "foreign_rate", "moneyness"]


def _snap(cal: pd.DatetimeIndex, d: str) -> pd.Timestamp:
    """First trading day on/after d."""
    return cal[cal >= pd.Timestamp(d)][0]


def _unit_price(inst: Instrument, md: MarketData, d: pd.Timestamp) -> float:
    lv = {f: np.array([md.levels.at[d, f]]) for f in md.levels.columns}
    return float(price(inst, lv, d)[0])


def generate_book(md: MarketData) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Freeze data-dependent instrument terms and create the deterministic blotter."""
    rng = np.random.default_rng(RANDOM_SEED)
    cal = md.levels.index
    d0 = _snap(cal, BUILD_DATES[0])
    lv0 = md.levels.loc[d0]
    specs = []
    for s in INSTRUMENT_SPECS:
        s = dict(s)
        if s["instrument_type"] == "eq_option":
            s["strike"] = float(np.round(lv0[s["underlying"]] * s["moneyness"] / 5.0) * 5.0)
        if s["instrument_type"] == "fx_fwd":
            tau = (pd.Timestamp(s["maturity"]) - d0).days / 365.25
            r = float(zero_rates({f: np.array([lv0[f]]) for f in lv0.index}, np.array([tau]))[0, 0])
            spot = lv0[s["factor"]]
            s["strike"] = round(float(spot * np.exp((r - s["foreign_rate"] / 100) * tau)), 5)
        specs.append(s)
    instruments = pd.DataFrame(specs).reindex(columns=_REF_COLS)
    insts = {r.instrument_id: Instrument(r.instrument_id, r.instrument_type, r.description, _params(r))
             for r in instruments.itertuples(index=False)}

    trades, tid = [], 0

    def book(desk, iid, d, size, unit, kind):
        nonlocal tid
        px = _unit_price(insts[iid], md, d)
        qty = size / px if unit == "usd" else size
        if insts[iid].instrument_type == "etf":
            qty = float(np.round(qty / 100) * 100)
        tid += 1
        trades.append(dict(trade_id=f"T{tid:05d}", trade_date=d, desk=desk, instrument_id=iid,
                           quantity=qty, trade_price=px, trade_type=kind))

    month_starts = pd.date_range("2025-12-01", "2026-11-30", freq="MS")
    for desk in DESKS:
        for iid, size, unit in TARGETS[desk]:
            if iid in LATE_ADDS:
                for d in LATE_ADDS[iid]:
                    book(desk, iid, _snap(cal, d), size / len(LATE_ADDS[iid]), unit, "new_issue")
                continue
            for d, w in zip(BUILD_DATES, BUILD_WEIGHTS):
                book(desk, iid, _snap(cal, d), size * w, unit, "initial_build")
        # monthly risk adjustments on a random subset of positions
        for ms in month_starts:
            if ms > cal.max():
                break
            d = _snap(cal, str(ms.date()))
            eligible = [t for t in TARGETS[desk] if t[0] not in NO_REBALANCE and
                        (t[0] not in LATE_ADDS or d > pd.Timestamp(LATE_ADDS[t[0]][-1]))]
            pick = rng.choice(len(eligible), size=min(2, len(eligible)), replace=False)
            for k in pick:
                iid, size, unit = eligible[k]
                book(desk, iid, d, size * rng.uniform(-0.15, 0.20), unit, "rebalance")
    blotter = pd.DataFrame(trades)
    return instruments, blotter


def _params(row) -> dict:
    d = {k: v for k, v in row._asdict().items()
         if k not in ("instrument_id", "instrument_type", "description") and not _isna(v)}
    for k in ("csr_bucket", "equity_bucket", "commodity_bucket"):
        if k in d:
            d[k] = int(d[k])
    if "inverse" in d:
        d["inverse"] = bool(d["inverse"]) and str(d["inverse"]).lower() not in ("false", "0")
    return d


def _isna(v) -> bool:
    try:
        return v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NA or v == ""
    except TypeError:
        return False


def load_or_create_book(md: MarketData, regenerate: bool = False):
    inst_path, trade_path = DATA_REF / "instruments.csv", DATA_REF / "trades.csv"
    if regenerate or not (inst_path.exists() and trade_path.exists()):
        DATA_REF.mkdir(parents=True, exist_ok=True)
        instruments, blotter = generate_book(md)
        instruments.to_csv(inst_path, index=False)
        blotter.to_csv(trade_path, index=False, date_format="%Y-%m-%d")
    instruments = pd.read_csv(inst_path)
    blotter = pd.read_csv(trade_path, parse_dates=["trade_date"])
    insts = {r.instrument_id: Instrument(r.instrument_id, r.instrument_type, r.description, _params(r))
             for r in instruments.itertuples(index=False)}
    return instruments, blotter, insts


# ------------------------------------------------------------------------------------
# Positions
# ------------------------------------------------------------------------------------
class Book:
    """Book lines (desk, instrument) and their end-of-day quantities on every calc date."""

    def __init__(self, blotter: pd.DataFrame, insts: dict[str, Instrument], dates: pd.DatetimeIndex):
        lines = blotter[["desk", "instrument_id"]].drop_duplicates()
        lines["desk"] = pd.Categorical(lines["desk"], DESKS, ordered=True)
        lines = lines.sort_values(["desk", "instrument_id"]).reset_index(drop=True)
        lines["desk"] = lines["desk"].astype(str)
        self.lines = lines
        self.insts = insts
        self.inst_ids = sorted(set(lines.instrument_id))
        self.inst_index = {iid: i for i, iid in enumerate(self.inst_ids)}
        self.line_inst = np.array([self.inst_index[i] for i in lines.instrument_id])
        self.line_desk = lines.desk.to_numpy()
        self.dates = dates
        q = np.zeros((len(dates), len(lines)))
        key = {(r.desk, r.instrument_id): k for k, r in enumerate(lines.itertuples(index=False))}
        for t in blotter.itertuples(index=False):
            k = key[(t.desk, t.instrument_id)]
            q[dates >= t.trade_date, k] += t.quantity       # effective from EOD trade date
        self.qty = q                                         # (T, K)
        self.desk_masks = {d: (self.line_desk == d) for d in DESKS}

    def instrument_list(self) -> list[Instrument]:
        return [self.insts[i] for i in self.inst_ids]

    def line_pnl(self, unit_pnl: np.ndarray, t_idx: int) -> np.ndarray:
        """(n, I) unit P&L -> (n, K) line P&L using quantities at EOD of date index t_idx."""
        return unit_pnl[:, self.line_inst] * self.qty[t_idx][None, :]

    def desk_pnl(self, line_pnl: np.ndarray) -> dict[str, np.ndarray]:
        out = {d: line_pnl[:, m].sum(axis=1) for d, m in self.desk_masks.items()}
        out["TOTAL"] = line_pnl.sum(axis=1)
        return out
