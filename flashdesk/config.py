"""Central configuration: paths, data sources, risk factors, desks and model settings.

Everything a reviewer needs to understand *what* the engine measures lives here, so the
methodology choices are visible in one file rather than scattered through the code.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# FLASHDESK_HOME lets tests run the whole pipeline in a scratch directory (synthetic data).
ROOT = Path(os.environ.get("FLASHDESK_HOME", Path(__file__).resolve().parents[1]))
DATA_RAW = ROOT / "data" / "raw"
DATA_REF = ROOT / "data" / "reference"
WAREHOUSE = ROOT / "warehouse" / "flashdesk.duckdb"
EXPORTS = ROOT / "exports"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"

# DGS30 was discontinued 2002-02 and reintroduced 2006-02-09, so history starts after that.
HISTORY_START = "2006-03-01"

# --------------------------------------------------------------------------------------
# Data sources (all free, all real)
# --------------------------------------------------------------------------------------
# FRED series id -> internal factor / helper name
FRED_SERIES: dict[str, str] = {
    "DGS3MO": "UST_3M",
    "DGS1": "UST_1Y",
    "DGS2": "UST_2Y",
    "DGS5": "UST_5Y",
    "DGS10": "UST_10Y",
    "DGS30": "UST_30Y",
    "BAMLC0A0CM": "IG_OAS",        # ICE BofA US Corporate OAS (FRED keeps only ~3y of history)
    "BAMLH0A0HYM2": "HY_OAS",      # ICE BofA US High Yield OAS (FRED keeps only ~3y of history)
    "BAA10Y": "BAA10Y",            # Moody's Baa - 10Y UST, long history: proxy to backfill IG OAS
    "DEXUSEU": "EURUSD",           # USD per EUR (H.10, weekly release => can be a few days stale)
    "DEXJPUS": "USDJPY",           # JPY per USD
    "DEXUSUK": "GBPUSD",           # USD per GBP
    "DCOILWTICO": "WTI",           # WTI spot, USD/bbl (went negative 2020-04-20)
    "DCOILBRENTEU": "BRENT",       # Brent spot, USD/bbl
    "VIXCLS": "VIX",               # CBOE VIX, used as the implied-vol factor for SPY options
}
FRED_REQUIRED = set(FRED_SERIES)

# Yahoo Finance ticker -> internal name. Dividend-adjusted closes are used for ETFs so that
# position P&L includes distributions (total return).
YAHOO_TICKERS: dict[str, str] = {
    "SPY": "SPY", "QQQ": "QQQ", "XLK": "XLK", "XLF": "XLF", "XLE": "XLE", "XLV": "XLV",
    "GLD": "GLD", "USO": "USO", "LQD": "LQD", "HYG": "HYG",
    # Optional, only used to splice the stale tail of FRED FX / oil (weekly releases)
    "EURUSD=X": "EURUSD_YF", "JPY=X": "USDJPY_YF", "GBPUSD=X": "GBPUSD_YF",
    "CL=F": "WTI_YF", "BZ=F": "BRENT_YF",
}
YAHOO_REQUIRED = {"SPY", "QQQ", "XLK", "XLF", "XLE", "XLV", "GLD", "HYG", "LQD"}

# FRED tail splice: if the FRED series stops before the as-of date, extend it with the
# Yahoo series' returns (chain-linked). Flagged as source='yahoo_splice'.
TAIL_SPLICE = {"EURUSD": "EURUSD_YF", "USDJPY": "USDJPY_YF", "GBPUSD": "GBPUSD_YF",
               "WTI": "WTI_YF", "BRENT": "BRENT_YF"}
MAX_FFILL_DAYS = 5  # business days a stale value may be carried forward (flagged)


# --------------------------------------------------------------------------------------
# Risk factors
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Factor:
    name: str
    risk_class: str      # rates | credit | fx | equity | vol | commodity
    shock: str           # 'abs' (level difference) or 'log' (log return)
    sens_unit: str       # 'bp' (per 1bp), 'pct' (per 1% relative move), 'volpt' (per 1 vol point)
    lh: int              # FRTB liquidity horizon (days), simplified mapping of MAR33.12
    description: str


FACTORS: list[Factor] = [
    Factor("UST_3M", "rates", "abs", "bp", 10, "US Treasury 3M CMT yield (%)"),
    Factor("UST_1Y", "rates", "abs", "bp", 10, "US Treasury 1Y CMT yield (%)"),
    Factor("UST_2Y", "rates", "abs", "bp", 10, "US Treasury 2Y CMT yield (%)"),
    Factor("UST_5Y", "rates", "abs", "bp", 10, "US Treasury 5Y CMT yield (%)"),
    Factor("UST_10Y", "rates", "abs", "bp", 10, "US Treasury 10Y CMT yield (%)"),
    Factor("UST_30Y", "rates", "abs", "bp", 10, "US Treasury 30Y CMT yield (%)"),
    Factor("IG_OAS", "credit", "abs", "bp", 40, "ICE BofA US Corporate (IG) OAS (%)"),
    Factor("HY_OAS", "credit", "abs", "bp", 60, "ICE BofA US High Yield OAS (%)"),
    Factor("HYG", "credit", "log", "pct", 60, "iShares HY corporate bond ETF, adj. close"),
    Factor("EURUSD", "fx", "log", "pct", 10, "USD per EUR"),
    Factor("USDJPY", "fx", "log", "pct", 10, "JPY per USD"),
    Factor("GBPUSD", "fx", "log", "pct", 10, "USD per GBP"),
    Factor("SPY", "equity", "log", "pct", 10, "S&P 500 ETF, adj. close"),
    Factor("QQQ", "equity", "log", "pct", 10, "Nasdaq-100 ETF, adj. close"),
    Factor("XLK", "equity", "log", "pct", 10, "Technology sector ETF, adj. close"),
    Factor("XLF", "equity", "log", "pct", 10, "Financials sector ETF, adj. close"),
    Factor("XLE", "equity", "log", "pct", 10, "Energy sector ETF, adj. close"),
    Factor("XLV", "equity", "log", "pct", 10, "Health care sector ETF, adj. close"),
    Factor("VIX", "vol", "abs", "volpt", 20, "CBOE VIX (implied vol for SPY options, flat skew)"),
    Factor("GLD", "commodity", "log", "pct", 20, "Gold ETF, adj. close"),
    Factor("BRENT", "commodity", "log", "pct", 20, "Brent spot (USD/bbl)"),
    # WTI went to -$37.63 on 2020-04-20, so log returns are undefined: shocks are absolute $.
    Factor("WTI", "commodity", "abs", "pct", 20, "WTI spot (USD/bbl), absolute $ shocks"),
]
FACTOR_BY_NAME = {f.name: f for f in FACTORS}
FACTOR_NAMES = [f.name for f in FACTORS]
UST_NODES = ["UST_3M", "UST_1Y", "UST_2Y", "UST_5Y", "UST_10Y", "UST_30Y"]
UST_TENORS = [0.25, 1.0, 2.0, 5.0, 10.0, 30.0]

# Size of one sensitivity unit in the factor's level units (levels: yields/spreads in %,
# so 1bp = 0.01; VIX in points; 'pct' factors are bumped relatively by 1%).
BUMP = {"bp": 0.01, "volpt": 1.0, "pct": 0.01}

# --------------------------------------------------------------------------------------
# Desks and model settings
# --------------------------------------------------------------------------------------
DESKS = ["RATES", "CREDIT", "FX", "EQUITIES", "COMMODITIES"]
DESK_NAMES = {
    "RATES": "Rates (UST cash)",
    "CREDIT": "Credit (IG/HY vs HYG basis)",
    "FX": "FX (G3 spot & forwards)",
    "EQUITIES": "Equities (index, sectors, SPY puts)",
    "COMMODITIES": "Commodities (gold, crude)",
}

BOOK_START = "2025-11-03"          # first fictional trade date
VAR_LOOKBACK = 500                 # trading days of history for HS / parametric VaR
ES_LOOKBACK = 250                  # current-period ES window (12 months)
BACKTEST_DAYS = 250                # backtesting / PLA observation window
CAPITAL_AVG_DAYS = 60              # FRTB-style 60-day average for capital
ES_HORIZON = 10                    # FRTB base liquidity horizon (days)
LH_BUCKETS = [10, 20, 40, 60, 120]
STRESS_SEARCH = ("2007-01-01", "2009-12-31")   # stressed-ES window search range ("2008")

# Risk-model simplifications that create the gap between HPL (front office) and RTPL
# (risk model). The credit desk is deliberately exposed to the HYG basis that the risk
# model cannot see -> it is designed to fail the PLA test.
HYG_DURATION = 3.3                 # look-through duration used to map HYG onto HY OAS + UST 5Y
RISK_MODEL_SHORT_END_PROXY = "UST_2Y"   # risk model has 4 curve nodes; 3M/1Y moves proxied by 2Y

# P&L explain flag: |unexplained| above both thresholds
UNEXPLAINED_ABS = 50_000
UNEXPLAINED_REL = 0.10

# Backtesting traffic light (Basel, 99% VaR, 250 days) and FRTB plus-factor table
BACKTEST_GREEN_MAX = 4
BACKTEST_AMBER_MAX = 9
FRTB_PLUS_FACTOR = {5: 0.20, 6: 0.26, 7: 0.33, 8: 0.38, 9: 0.42}   # >=10 -> 0.50
FRTB_DESK_MAX_EXC_99 = 12
FRTB_DESK_MAX_EXC_975 = 30

# PLA thresholds (FRTB MAR32)
PLA_SPEARMAN_GREEN = 0.80
PLA_SPEARMAN_AMBER = 0.70
PLA_KS_GREEN = 0.09
PLA_KS_AMBER = 0.12

# Limit utilisation flags
LIMIT_WARN = 0.80
LIMIT_BREACH = 1.00

RANDOM_SEED = 42

# Filtered historical simulation / EWMA (RiskMetrics decay)
EWMA_LAMBDA = 0.94

# Actual P&L (APL): execution cost model for new trades. Half bid/offer as a fraction of the
# instrument's notional unit value (bonds: face; FX: spot; ETFs/crude: price; options: premium)
# plus commissions per unit. Fictional but market-typical.
HALF_SPREAD = {"UST": 0.5 / 32 / 100, "IG": 0.10 / 100 / 2, "HY": 0.25 / 100 / 2, "etf": 0.5e-4, "HYG": 1.0e-4,
               "fx_spot": 0.3e-4, "fx_fwd": 0.5e-4, "eq_option": 0.02, "commodity": 0.0003}
COMMISSION = {"etf": 0.005, "commodity": 0.0015}          # $ per share / per barrel

# NMRF: FRTB risk-factor eligibility test (MAR31.12) and stress scenario for idiosyncratic spreads
RFET_MIN_OBS = 24
RFET_MIN_PER_90D = 4
RFET_ALT_MIN_OBS = 100
NMRF_IDIO_SHARE = 0.5     # share of the index stressed move assumed idiosyncratic for issuer basis
