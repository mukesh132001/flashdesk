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

| Desk | 1d 99% VaR (HS) | 10d 97.5% ES (LH-scaled) | Stressed ES | Backtest (99%) | PLA (Spearman / KS) | Capital approach |
|---|---:|---:|---:|---|---|---|
| Rates | $0.89m | $2.75m | $3.58m | 3 exc, GREEN | 1.00 / 0.020, GREEN | IMA $5.33m |
| Credit | $0.43m | $2.02m | $3.36m | **17 exc, RED** | **0.53 / 0.228, RED** | **SA $31.92m** |
| FX | $0.93m | $2.63m | $6.13m | 4 exc, GREEN | 1.00 / 0.032, GREEN | IMA $8.81m |
| Equities | $1.93m | $3.83m | $17.88m | 2 exc, GREEN | 1.00 / 0.008, GREEN | IMA $29.24m |
| Commodities | $2.89m | $9.41m | $11.46m | **11 exc, RED** | 1.00 / 0.004, GREEN | IMA $25.48m |
| **Total book** | **$3.87m** | **$11.35m** | **$29.01m** | 6 exc, AMBER | 0.98 / 0.040 | SA (all desks) $81.00m |

What the numbers say:

1. **Credit fails PLA by design.** The desk is long IG/HY cash bonds and short the HYG ETF as a spread
   hedge. The risk model has no HYG factor; it maps the ETF look-through to −3.3 × (ΔHY OAS + ΔUST 5Y).
   Front-office P&L sees the real cash-vs-ETF basis and the risk model doesn't, so Spearman falls to 0.53
   and KS rises to 0.228. The same blind spot shows up in backtesting: **17 exceptions on HPL but 1 on
   RTPL**. The VaR is fine for the risk it can see. Under FRTB the desk moves to the standardised
   approach, and capital goes from **$6.10m (IMA proxy) to $31.92m (SA)**, partly because SA gives
   little hedge credit between an HY index ETF and single-name bonds.
2. **Commodities is red for a real reason.** Crude had a volatility spike in 2026 in the data. Brent's
   realised vol over the last 250 days is 68% (annualised) against 30% over the prior 500, and a
   500-day equal-weight historical simulation lags that regime shift. The desk sits at 96% of its VaR
   limit. Filtered HS or EWMA would react faster (see *Next steps*).
3. **Equities carries the tail.** A short SPY put plus long sector ETFs is the largest stressed-ES
   contributor ($17.88m, 2008 window). It's also the source of all 9 *unexplained P&L* flags, because a
   delta-only explain misses the option's gamma on large-move days.
4. **The worst stress is the COVID replay** (−$30.70m on today's book), ahead of a hypothetical
   equity crash (−$14.95m). Reverse stress: the $25m book stress-loss limit is hit by a 5.8-sigma 10-day
   move led by Brent −41%.

![Backtest](reports/figures/backtest.png)
![PLA](reports/figures/pla.png)
![Stress](reports/figures/stress.png)
![Capital](reports/figures/capital.png)

## What each module does

| # | Module | Method (details in the model card) | Mart |
|---|---|---|---|
| 1 | Flash P&L + explain | HPL = yesterday's positions fully revalued on today's market (incl. carry and coupons). Explain = bump sensitivities × factor moves + theta; the residual is *unexplained*, flagged if > $50k and > 10% of P&L | `fct_daily_pnl`, `fct_pnl_explain` |
| 2 | VaR + ES | HS 1d VaR 95/97.5/99 (500d, risk-model full reval); delta-normal VaR as challenger; 10d ES 97.5% from overlapping 10d moves with the FRTB liquidity-horizon cascade (10/20/40/60/120); stressed ES on the most severe 12-month window in 2007-09 with the reduced-set ratio | `fct_var_es` |
| 3 | Backtesting | Exceptions of HPL vs prior-day 99% VaR, rolling 250d; Basel zones (≤4 / 5-9 / ≥10); FRTB plus factor and desk eligibility (≤12 at 99%, ≤30 at 97.5%) | `fct_backtest` |
| 4 | PLA test | HPL vs RTPL over 250d: Spearman and Kolmogorov-Smirnov; green ≥0.80 / ≤0.09, red <0.70 / >0.12 | `fct_pla`, `fct_pla_daily` |
| 5 | Stress | 2008, March 2020 and 2022 replays plus 7 hypothetical shocks; reverse stress finds the most likely joint move (Mahalanobis) that hits each desk's loss limit, with full revaluation | `fct_stress`, `fct_reverse_stress` |
| 6 | SA capital | Delta SBM for GIRR, CSR, equity, commodity, FX; within- and across-bucket aggregation; 3 correlation scenarios; RWA = 12.5 × capital | `fct_capital` |
| 7 | Limits + Volcker metrics | VaR, DV01, CS01, delta and vega limits with 80% / 100% flags; FIFO inventory aging | `fct_limits`, `fct_inventory_aging` |
| 8 | Radar + morning note | 20d-vol regime z-scores, Euler risk concentration; the [morning note](reports/morning_note.md) releases an LLM draft only if every number traces back to the data, otherwise a template note | `fct_radar` |

## Run it

```bash
pip install -r requirements.txt
python -m flashdesk.fetch_data          # real data -> data/raw (FRED + Yahoo)
python -m flashdesk.run_all             # engine -> warehouse/flashdesk.duckdb (schema engine)
dbt build --project-dir dbt --profiles-dir dbt    # 17 marts + 55 data tests
python -m flashdesk.export_marts        # marts -> exports/*.csv (Power BI source)
python -m flashdesk.plots               # README figures
pytest -q                               # 36 unit, integration and reconciliation tests
```

The engine runs in about 15 seconds. The **GitHub Actions** workflow (`.github/workflows/daily_batch.yml`)
runs all of it on weekdays at 06:40 ET and commits refreshed data, marts and the morning note. Set an
`ANTHROPIC_API_KEY` repo secret to enable the LLM-drafted note; without it the validated template note
is used.

## Repo map

```
flashdesk/   config, fetch_data, market (cleaning, stale flags, proxy backfill), book (fictional
             blotter), pricing, engine (P&L, explain, VaR/ES, stressed ES), backtest_pla, stress,
             sa_capital, limits_radar, note, run_all, export_marts, plots
dbt/         staging views + marts + 5 singular reconciliation tests
data/raw     real market data (committed by CI)   data/reference  fictional instruments, trades
exports/     mart CSVs for Power BI               reports/        morning note, figures
tests/       pytest: pricing, VaR/ES, backtest/PLA, SA, note validator, end-to-end on synthetic data
```

## Next steps

Filtered HS / EWMA VaR for regime shifts, desk-level NMRF identification (the proxied credit spreads
would be the first candidates), vega and curvature in the SA, and actual P&L (APL) alongside HPL.
