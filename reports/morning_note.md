# FlashDesk morning risk note: 2026-12-30

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **-$0.28m** (MTD -$0.57m).
- RATES: +$0.23m; largest driver rates +$0.17m.
- CREDIT: +$0.26m; largest driver rates +$0.12m.
- FX: -$0.07m; largest driver FX -$0.08m.
- EQUITIES: -$0.21m; largest driver vega -$0.12m.
- COMMODITIES: -$0.50m; largest driver commodity -$0.50m.
- No unexplained P&L flags.

## Risk and limits
- Book 1-day 99% VaR $3.66m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $9.89m.
- RATES VaR $0.84m.
- CREDIT VaR $0.43m.
- FX VaR $0.92m.
- EQUITIES VaR $1.73m.
- COMMODITIES VaR $2.53m.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 84% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 83% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 11 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 3 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 7 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.51, KS 0.224 (RED); EQUITIES Spearman 1.00, KS 0.008 (GREEN); FX Spearman 1.00, KS 0.028 (GREEN); RATES Spearman 1.00, KS 0.020 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$27.26m for the book.
- Stressed ES (reduced-set, 2008 window) $27.19m; simplified SA capital $81.67m, RWA $1,020.84m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 6.2-sigma 10-day move led by BRENT -43% and SPY -6%.

## Emerging-risk radar
- USDJPY: 20d vol z-score -2.1 (COMPRESSED).
- Concentration: UST_2Y contributes 105% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 99% of COMMODITIES parametric risk.

## Data quality
- Stale / spliced inputs on the as-of date: BRENT, EURUSD, GBPUSD, USDJPY, WTI.
