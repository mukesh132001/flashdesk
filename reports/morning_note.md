# FlashDesk morning risk note: 2026-12-09

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **+$0.62m** (MTD +$3.10m).
- RATES: +$0.32m; largest driver rates +$0.26m.
- CREDIT: -$0.26m; largest driver credit -$0.55m.
- FX: +$0.07m; largest driver FX +$0.07m.
- EQUITIES: +$0.23m; largest driver vega +$0.19m.
- COMMODITIES: +$0.26m; largest driver commodity +$0.26m.
- No unexplained P&L flags.

## Risk and limits
- Book 1-day 99% VaR $4.10m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $11.71m.
- RATES VaR $0.88m.
- CREDIT VaR $0.43m.
- FX VaR $0.93m.
- EQUITIES VaR $2.12m.
- COMMODITIES VaR $2.98m.
- **WARNING**: COMMODITIES Gross commodity delta ($/1%) at 87% of limit.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 99% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 83% of limit.
- **WARNING**: EQUITIES 1d 99% VaR (HS) at 85% of limit.
- **WARNING**: TOTAL 1d 99% VaR (HS) at 82% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 11 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 2 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 6 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.53, KS 0.220 (RED); EQUITIES Spearman 1.00, KS 0.008 (GREEN); FX Spearman 1.00, KS 0.028 (GREEN); RATES Spearman 1.00, KS 0.020 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$31.42m for the book.
- Stressed ES (reduced-set, 2008 window) $29.91m; simplified SA capital $84.92m, RWA $1,061.51m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 5.5-sigma 10-day move led by BRENT -39% and SPY -6%.

## Emerging-risk radar
- XLK: 20d vol z-score 2.6 (ELEVATED).
- QQQ: 20d vol z-score 2.3 (ELEVATED).
- Concentration: UST_2Y contributes 115% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 103% of COMMODITIES parametric risk (other factors partly offset).

## Data quality
- Stale / spliced inputs on the as-of date: BRENT, EURUSD, GBPUSD, USDJPY, WTI.
