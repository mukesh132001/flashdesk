# Model card: FlashDesk risk engine

**Purpose.** A portfolio and teaching project that reproduces a first-line market risk team's daily
toolkit on real market data. **Not** a production or regulatory model: positions are fictional, and
FRTB rules are simplified as listed below.

## Data

| Source | Series | Notes |
|---|---|---|
| FRED | UST CMT 3M/1Y/2Y/5Y/10Y/30Y; ICE BofA US Corporate and HY OAS; Moody's Baa−10Y; H.10 FX (EUR, JPY, GBP); WTI and Brent spot; VIX | History from 2006-03-01 (DGS30 reintroduced Feb 2006) |
| Yahoo Finance | SPY, QQQ, XLK, XLF, XLE, XLV, GLD, USO, LQD, HYG (dividend-adjusted closes); EURUSD=X, JPY=X, GBPUSD=X, CL=F, BZ=F | Adjusted closes, so ETF P&L is total return |

Data-quality treatment (every cell is flagged in `fct_data_quality`):

* **Calendar:** NYSE days. **As-of:** the last day with both SPY and the Treasury curve.
* **Tail splice:** H.10 FX and EIA oil publish with a lag of up to about a week. When FRED stops before
  the as-of date, the tail is chain-linked to Yahoo FX or crude-futures returns (`yahoo_splice`).
* **Carry-forward:** gaps of at most 5 business days are forward-filled (`is_stale`). Longer gaps fail the run.
* **Truncated ICE history:** FRED now serves only about 3 years of ICE BofA OAS (from 2023-12-04 here).
  Earlier history is **proxied** with daily-change regressions with an intercept, fitted on the overlap
  and integrated backwards:
  * IG OAS ~ ΔBaa−10Y + HYG price return (ex-distributions) + ΔUST5Y: R² 0.49 on daily changes
  * HY OAS ~ ΔBaa−10Y + ΔVIX: R² 0.59
  * Rejected alternatives: adjusted-ETF-return regressions without an intercept integrate the ETF's
    ~7%/yr carry into a 15-20pt level drift, and level regressions calibrated on 2023-26 understate
    2008 badly.
  * The proxy is calibrated in a calm period, so it likely **understates crisis-period spread moves**
    (reconstructed HY peak about 12% in 2008). Proxied factors are excluded from the stressed-ES reduced
    set, and stress replays that use them are flagged.

## Book (fictional)

24 instruments across 5 desks, built from a deterministic 194-trade blotter (Nov 2025 build-up plus
monthly rebalances; one new issue bought in May 2026). HPL uses end-of-day positions from the prior
day. Funding and financing costs are ignored (carry = coupon accrual + pull-to-par + roll-down).

## Pricing

* Treasuries: CMT par yields treated as zero rates (s.a. → continuous), linearly interpolated, flat
  extrapolation. No bootstrap.
* Corporates: UST zero + index OAS + static issuer basis, flat spread curve.
* SPY put: Black-Scholes with VIX as a flat implied vol (no skew, no term structure); 1.2% dividend yield.
* FX forwards: covered interest parity with constant foreign rates (EUR 2%, GBP 4%).
* Crude: spot as a proxy for the front future. **WTI shocks are absolute $** because WTI settled at
  −$36.98 on 2020-04-20, which makes log returns undefined.

## Front-office model vs risk model

| | Front office (HPL) | Risk model (RTPL, VaR/ES) |
|---|---|---|
| Curve | 6 nodes | 4 nodes; 3M and 1Y moves proxied by the 2Y move |
| HYG | own price factor | look-through: −3.3 × (ΔHY OAS + ΔUST5Y); no ETF basis, no ETF carry |
| Everything else | identical | identical |

This difference is the whole PLA story. Desks whose risk model matches front office pass trivially.
Credit fails because the basis is material relative to its hedged risk.

## Risk measures

* **HS VaR:** 500-day lookback, equal weights, full revaluation on risk-model scenarios, linear-interpolated quantile.
* **Parametric VaR:** delta-normal, front-office sensitivities, 500-day sample covariance (challenger only).
* **ES (current):** 97.5%, 250 overlapping 10-day moves, FRTB liquidity-horizon cascade
  `ES = sqrt(Σ_j (ES(P,j)·sqrt((LH_j − LH_{j−1})/10))²)`. LH mapping (simplified MAR33.12): rates, FX,
  equity prices 10; equity vol, gold, crude 20; IG spreads 40; HY spreads and HYG 60.
* **Stressed ES:** the 12-month window in 2007-09 that maximises the book's reduced-set ES (selected:
  2007-11-05 to 2008-10-30). `SES = ES_R,S × max(1, ES_F,C / ES_R,C)`, with the reduced set = factors
  with non-proxied history. **Credit's reduced set explains only 23% of its current ES**, so it fails
  FRTB's 75% adequacy requirement. A real bank would need a better proxy before using it.
* **Backtesting:** HPL vs prior-day 99% VaR. Basel zones; FRTB plus factor applied per desk
  (regulation applies it bank-wide).
* **PLA:** Spearman and KS on 250 days of HPL vs RTPL; FRTB thresholds.
* **Reverse stress:** Gaussian most-likely direction `x* = −Σs/√(s'Σs)`, then full revaluation and
  bisection for the multiple *k* at which the loss equals the limit. Reported in 10-day sigmas.

## Capital (educational)

* **SA:** delta SBM only (GIRR, CSR non-securitisation, equity, commodity, FX), MAR21 risk weights,
  √2 reduction for USD GIRR and specified FX pairs, three correlation scenarios. Simplified CSR
  cross-sector correlations; HYG mapped look-through to CSR bucket 18. **Omitted:** vega, curvature,
  DRC, RRAO.
* **IMA proxy:** `max(SES_t, m_c × avg60(SES))` per desk, with m_c = 1.5 + plus factor. **Omitted:**
  the ρ-weighted risk-class IMCC, NMRF SES, the PLA amber surcharge and the SA floor. Desks with
  PLA RED or a failed desk backtest use SA.

## Known limitations

Static FIFO blotter with no intraday trading; no APL; equal-weighted HS slow to react to regime shifts
(commodities 2026); proxied credit history; flat vol; no funding. The limits, issuers and positions
are invented.
