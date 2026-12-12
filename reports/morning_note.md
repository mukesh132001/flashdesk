# FlashDesk morning risk note: 2026-12-10

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **-$2.72m** (MTD +$0.38m).
- RATES: -$0.04m; largest driver rates -$0.10m.
- CREDIT: +$0.07m; largest driver carry/theta +$0.05m.
- FX: +$0.22m; largest driver FX +$0.21m.
- EQUITIES: -$2.02m; largest driver equity -$0.92m.
- COMMODITIES: -$0.95m; largest driver commodity -$0.95m.
- Unexplained P&L flags: EQUITIES -$0.21m.

## Risk and limits
- Book 1-day 99% VaR $4.04m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $11.96m.
- RATES VaR $0.87m.
- CREDIT VaR $0.43m.
- FX VaR $0.93m.
- EQUITIES VaR $2.39m.
- COMMODITIES VaR $2.92m.
- **WARNING**: COMMODITIES Gross commodity delta ($/1%) at 86% of limit.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 97% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 83% of limit.
- **WARNING**: EQUITIES 1d 99% VaR (HS) at 95% of limit.
- **WARNING**: TOTAL 1d 99% VaR (HS) at 81% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 11 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 2 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 6 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.52, KS 0.216 (RED); EQUITIES Spearman 1.00, KS 0.008 (GREEN); FX Spearman 1.00, KS 0.028 (GREEN); RATES Spearman 1.00, KS 0.020 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$31.63m for the book.
- Stressed ES (reduced-set, 2008 window) $30.43m; simplified SA capital $85.53m, RWA $1,069.07m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 5.4-sigma 10-day move led by BRENT -36% and SPY -7%.

## Emerging-risk radar
- XLK: 20d vol z-score 2.6 (ELEVATED).
- QQQ: 20d vol z-score 2.4 (ELEVATED).
- Concentration: UST_2Y contributes 115% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 105% of COMMODITIES parametric risk (other factors partly offset).

## Data quality
- Stale / spliced inputs on the as-of date: BRENT, EURUSD, GBPUSD, USDJPY, WTI.
