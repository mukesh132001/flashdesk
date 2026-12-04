# FlashDesk: first-line market risk control room

A small five-desk trading book run the way a first-line (in-business) market risk team runs one each
morning: **flash P&L and P&L explain, VaR and FRTB-style expected shortfall, backtesting, the FRTB P&L
attribution test, stress and reverse stress, simplified FRTB standardised capital, limits, and a morning
risk note** with every number checked against the data.

> **Honesty labels.** Positions are **fictional**. Market data is **real** (FRED and Yahoo Finance,
> March 2006 to the as-of date). FRTB methods are **educational simplifications** (see
> [MODEL_CARD.md](MODEL_CARD.md)). All figures below were produced by this code on that data.

**Stack:** Python (pandas, numpy, scipy) · DuckDB · dbt (dbt-duckdb) · pytest · GitHub Actions daily
batch · Power BI ([build guide](docs/POWERBI.md))

## Results snapshot (as of 2 Dec 2026, last 250 trading days)

| Desk | 1d 99% VaR: HS / FHS | 10d 97.5% ES (LH-scaled) | Stressed ES | Backtest exceptions: HS / FHS / EWMA | PLA (Spearman / KS) | Capital approach |
|---|---:|---:|---:|---|---|---|
| Rates | $0.89m / $1.30m | $2.75m | $3.58m | 3 GREEN / 3 / 5 | 1.00 / 0.020, GREEN | IMA $5.33m |
| Credit | $0.43m / $0.52m | $2.02m | $3.36m | **17 RED** / 22 / 3 | **0.53 / 0.228, RED** | **SA $31.92m** |
| FX | $0.93m / $0.65m | $2.63m | $6.13m | 4 GREEN / 5 / 6 | 1.00 / 0.032, GREEN | IMA $8.81m |
| Equities | $1.93m / $5.25m | $3.83m | $17.88m | 2 GREEN / 2 / 6 | 1.00 / 0.008, GREEN | IMA $29.24m |
| Commodities | $2.89m / $2.96m | $9.41m | $11.46m | **11 RED** / **3 GREEN** / 4 | 1.00 / 0.004, GREEN | IMA $25.48m |
| **Total book** | **$3.87m** / $5.00m | **$11.35m** | **$29.01m** | 6 AMBER / 2 / 5 | 0.98 / 0.040 | SA (all desks) $84.01m |

HS = 500-day historical simulation (the official model). FHS = filtered HS (EWMA λ = 0.94
de-/re-volatilised shocks). EWMA = delta-normal with an EWMA covariance. Exceptions are counted on
HPL; APL exception counts are identical for every desk, so the zone (which uses the worse of the two)
is unchanged.

What the numbers say:

1. **Credit fails PLA by design.** The desk is long IG/HY cash bonds and short the HYG ETF as a spread
   hedge. The risk model has no HYG factor; it maps the ETF look-through to −3.3 × (ΔHY OAS + ΔUST 5Y).
   Front-office P&L sees the real cash-vs-ETF basis and the risk model doesn't, so Spearman falls to 0.53
   and KS rises to 0.228. The same blind spot shows up in backtesting: **17 exceptions on HPL but 1 on
   RTPL**. The VaR is fine for the risk it can see. Under FRTB the desk moves to the standardised
   approach, and capital goes from **$15.12m (IMA proxy) to $31.92m (SA)**, partly because SA gives
   little hedge credit between an HY index ETF and single-name bonds. Filtered HS makes credit
   *worse* (22 exceptions): the problem is a missing risk factor, not a vol regime.
2. **Issuer spreads are non-modellable.** The bonds are priced as index OAS plus a static issuer
   basis, and the only real observations of that basis are the desk's own trades (2-5 a year). All
   five fail the FRTB eligibility test (≥ 24 observations a year with ≥ 4 in every 90 days). Their
   stressed add-on is **$9.03m**, which is included in credit's IMA proxy above.
3. **Commodities is red for a real reason, and filtered HS fixes it.** Crude had a volatility spike
   in 2026 in the data. Brent's realised vol over the last 250 days is 68% (annualised) against 30%
   over the prior 500, and the 500-day equal-weight HS lags that regime shift (11 exceptions, RED).
   Rescaling history to today's EWMA vol cuts that to **3 (GREEN)** and takes the book from amber to
   green. EWMA parametric VaR also fixes commodities but puts rates, FX and equities in amber, because
   normal tails are too thin.
4. **Equities carries the tail.** A short SPY put plus long sector ETFs is the largest stressed-ES
   contributor ($17.88m, 2008 window). It's also the source of all 9 *unexplained P&L* flags, because a
   delta-only explain misses the option's gamma on large-move days. With equity vol elevated (radar
   z-scores 2.4-3.3), filtered HS puts equities VaR at $5.25m against $1.93m on plain HS. In SA, the
   short put adds **$1.87m of vega** and **$1.14m of curvature** charge.
5. **APL vs HPL.** New trades pay half the bid/offer plus commissions. Over the year that cost
   **−$0.71m** (credit −$0.38m, rates −$0.21m), too small to change any exception count.
6. **The worst stress is the COVID replay** (−$30.70m on today's book), ahead of a hypothetical
   equity crash (−$14.95m). Reverse stress: the $25m book stress-loss limit is hit by a 5.8-sigma 10-day
   move led by Brent −41%.

![Backtest](reports/figures/backtest.png)
![PLA](reports/figures/pla.png)
![Stress](reports/figures/stress.png)
![Capital](reports/figures/capital.png)
![HS vs FHS](reports/figures/var_models.png)

## What each module does

| # | Module | Method (details in the model card) | Mart |
|---|---|---|---|
| 1 | Flash P&L + explain | HPL = yesterday's positions fully revalued on today's market (incl. carry and coupons). APL = HPL + new-trade day-1 P&L (execution vs mark) − fees. Explain = bump sensitivities × factor moves + theta; the residual is *unexplained*, flagged if > $50k and > 10% of P&L | `fct_daily_pnl`, `fct_pnl_explain` |
| 2 | VaR + ES | HS 1d VaR 95/97.5/99 (500d, risk-model full reval); filtered HS and EWMA delta-normal as challengers; 10d ES 97.5% from overlapping 10d moves with the FRTB liquidity-horizon cascade (10/20/40/60/120); stressed ES on the most severe 12-month window in 2007-09 with the reduced-set ratio | `fct_var_es` |
| 3 | Backtesting | Exceptions of HPL **and APL** vs prior-day 99% VaR (HS, FHS, EWMA), rolling 250d; Basel zones (≤4 / 5-9 / ≥10); FRTB plus factor and desk eligibility (≤12 at 99%, ≤30 at 97.5%) | `fct_backtest` |
| 4 | PLA test | HPL vs RTPL over 250d: Spearman and Kolmogorov-Smirnov; green ≥0.80 / ≤0.09, red <0.70 / >0.12 | `fct_pla`, `fct_pla_daily` |
| 5 | Stress | 2008, March 2020 and 2022 replays plus 7 hypothetical shocks; reverse stress finds the most likely joint move (Mahalanobis) that hits each desk's loss limit, with full revaluation | `fct_stress`, `fct_reverse_stress` |
| 6 | SA capital + NMRF | Delta SBM for GIRR, CSR, equity, commodity, FX, plus equity vega and curvature; FRTB eligibility test on every factor and issuer basis, stressed add-on for NMRFs; within- and across-bucket aggregation; 3 correlation scenarios; RWA = 12.5 × capital | `fct_capital`, `fct_nmrf` |
| 7 | Limits + Volcker metrics | VaR, DV01, CS01, delta and vega limits with 80% / 100% flags; FIFO inventory aging | `fct_limits`, `fct_inventory_aging` |
| 8 | Radar + morning note | 20d-vol regime z-scores, Euler risk concentration; the [morning note](reports/morning_note.md) releases an LLM draft only if every number traces back to the data, otherwise a template note | `fct_radar` |

## Run it

```bash
pip install -r requirements.txt
python -m flashdesk.fetch_data          # real data -> data/raw (FRED + Yahoo)
python -m flashdesk.run_all             # engine -> warehouse/flashdesk.duckdb (schema engine)
dbt build --project-dir dbt --profiles-dir dbt    # 18 marts + 60 data tests
python -m flashdesk.export_marts        # marts -> exports/*.csv (Power BI source)
python -m flashdesk.plots               # README figures
pytest -q                               # 43 unit, integration and reconciliation tests
```

The engine runs in about 15 seconds. The **GitHub Actions** workflow (`.github/workflows/daily_batch.yml`)
runs all of it on weekdays at 06:40 ET and commits refreshed data, marts and the morning note. Set an
`ANTHROPIC_API_KEY` repo secret to enable the LLM-drafted note; without it the validated template note
is used.

## Repo map

```
flashdesk/   config, fetch_data, market (cleaning, stale flags, proxy backfill), book (fictional
             blotter), pricing, engine (P&L, explain, HS/FHS/EWMA VaR, ES, stressed ES), apl,
             backtest_pla, stress, sa_capital, nmrf, limits_radar, note, run_all, export_marts, plots
dbt/         staging views + marts + 6 singular reconciliation tests
data/raw     real market data (committed by CI)   data/reference  fictional instruments, trades
exports/     mart CSVs for Power BI               reports/        morning note, figures
tests/       pytest: pricing, VaR/ES, backtest/PLA, SA, note validator, end-to-end on synthetic data
```

## Next steps

Promote filtered HS to the official model for commodities (keep HS for credit until the HYG basis is
in the risk model); add the HYG-vs-HY-index basis as a risk-model factor and re-run PLA; build a
proxy for issuer spreads to make them modellable; add the default risk charge to SA.
