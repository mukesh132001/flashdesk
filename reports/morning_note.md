# FlashDesk morning risk note: 2026-12-04

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **+$0.36m** (MTD +$1.27m).
- RATES: +$0.50m; largest driver rates +$0.43m.
- CREDIT: -$0.12m; largest driver credit -$0.51m.
- FX: +$0.15m; largest driver FX +$0.15m.
- EQUITIES: -$0.25m; largest driver vega -$0.42m.
- COMMODITIES: +$0.07m; largest driver commodity +$0.07m.
- Unexplained P&L flags: EQUITIES -$0.08m.

## Risk and limits
- Book 1-day 99% VaR $3.95m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $11.18m.
- RATES VaR $0.88m.
- CREDIT VaR $0.43m.
- FX VaR $0.93m.
- EQUITIES VaR $2.15m.
- COMMODITIES VaR $2.84m.
- **WARNING**: COMMODITIES Gross commodity delta ($/1%) at 85% of limit.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 95% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 84% of limit.
- **WARNING**: EQUITIES 1d 99% VaR (HS) at 86% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 11 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 2 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 6 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.53, KS 0.220 (RED); EQUITIES Spearman 1.00, KS 0.008 (GREEN); FX Spearman 1.00, KS 0.028 (GREEN); RATES Spearman 1.00, KS 0.020 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$30.23m for the book.
- Stressed ES (reduced-set, 2008 window) $29.33m; simplified SA capital $84.54m, RWA $1,056.69m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 5.7-sigma 10-day move led by BRENT -38% and SPY -6%.

## Emerging-risk radar
- XLK: 20d vol z-score 2.8 (ELEVATED).
- QQQ: 20d vol z-score 2.6 (ELEVATED).
- USDJPY: 20d vol z-score -1.5 (COMPRESSED).
- Concentration: UST_2Y contributes 117% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 101% of COMMODITIES parametric risk (other factors partly offset).

## Data quality
- Stale / spliced inputs on the as-of date: BRENT, EURUSD, GBPUSD, USDJPY, WTI.
