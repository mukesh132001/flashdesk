# FlashDesk morning risk note: 2026-12-14

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **-$1.07m** (MTD -$2.42m).
- RATES: +$0.22m; largest driver carry/theta +$0.19m.
- CREDIT: -$0.08m; largest driver credit -$0.37m.
- FX: +$0.06m; largest driver FX +$0.06m.
- EQUITIES: -$0.76m; largest driver equity -$0.49m.
- COMMODITIES: -$0.51m; largest driver commodity -$0.51m.
- No unexplained P&L flags.

## Risk and limits
- Book 1-day 99% VaR $3.93m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $11.24m.
- RATES VaR $0.87m.
- CREDIT VaR $0.43m.
- FX VaR $0.93m.
- EQUITIES VaR $2.34m.
- COMMODITIES VaR $2.79m.
- **WARNING**: COMMODITIES Gross commodity delta ($/1%) at 83% of limit.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 93% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 82% of limit.
- **WARNING**: EQUITIES 1d 99% VaR (HS) at 94% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 11 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 2 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 6 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.53, KS 0.220 (RED); EQUITIES Spearman 1.00, KS 0.008 (GREEN); FX Spearman 1.00, KS 0.028 (GREEN); RATES Spearman 1.00, KS 0.024 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$29.25m for the book.
- Stressed ES (reduced-set, 2008 window) $29.39m; simplified SA capital $84.21m, RWA $1,052.64m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 5.6-sigma 10-day move led by BRENT -36% and SPY -8%.

## Emerging-risk radar
- XLK: 20d vol z-score 2.6 (ELEVATED).
- QQQ: 20d vol z-score 2.4 (ELEVATED).
- USDJPY: 20d vol z-score -1.6 (COMPRESSED).
- Concentration: UST_2Y contributes 113% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 103% of COMMODITIES parametric risk (other factors partly offset).

## Data quality
- Stale / spliced inputs on the as-of date: BRENT, EURUSD, GBPUSD, USDJPY, WTI.
