# FlashDesk morning risk note: 2026-12-17

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **+$2.51m** (MTD -$2.91m).
- RATES: -$0.44m; largest driver rates -$0.50m.
- CREDIT: +$0.52m; largest driver credit +$0.93m.
- FX: -$0.15m; largest driver FX -$0.14m.
- EQUITIES: +$1.58m; largest driver equity +$1.01m.
- COMMODITIES: +$1.00m; largest driver commodity +$1.00m.
- No unexplained P&L flags.

## Risk and limits
- Book 1-day 99% VaR $4.07m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $10.61m.
- RATES VaR $0.86m.
- CREDIT VaR $0.43m.
- FX VaR $0.93m.
- EQUITIES VaR $2.12m.
- COMMODITIES VaR $2.73m.
- **WARNING**: COMMODITIES Gross commodity delta ($/1%) at 82% of limit.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 91% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 83% of limit.
- **WARNING**: EQUITIES 1d 99% VaR (HS) at 85% of limit.
- **WARNING**: TOTAL 1d 99% VaR (HS) at 81% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 12 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 3 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 7 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.52, KS 0.224 (RED); EQUITIES Spearman 1.00, KS 0.012 (GREEN); FX Spearman 1.00, KS 0.028 (GREEN); RATES Spearman 1.00, KS 0.024 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$28.40m for the book.
- Stressed ES (reduced-set, 2008 window) $28.31m; simplified SA capital $82.89m, RWA $1,036.09m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 5.8-sigma 10-day move led by BRENT -38% and SPY -7%.

## Emerging-risk radar
- XLK: 20d vol z-score 2.9 (ELEVATED).
- QQQ: 20d vol z-score 2.6 (ELEVATED).
- SPY: 20d vol z-score 2.1 (ELEVATED).
- USDJPY: 20d vol z-score -1.6 (COMPRESSED).
- Concentration: UST_2Y contributes 111% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 99% of COMMODITIES parametric risk.

## Data quality
- Stale / spliced inputs on the as-of date: BRENT, EURUSD, GBPUSD, USDJPY, WTI.
