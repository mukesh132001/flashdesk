# FlashDesk morning risk note: 2026-12-15

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **-$0.16m** (MTD -$6.64m).
- RATES: +$0.39m; largest driver rates +$0.33m.
- CREDIT: -$0.09m; largest driver credit -$0.41m.
- FX: +$0.14m; largest driver FX +$0.13m.
- EQUITIES: -$0.86m; largest driver equity -$0.69m.
- COMMODITIES: +$0.26m; largest driver commodity +$0.26m.
- No unexplained P&L flags.

## Risk and limits
- Book 1-day 99% VaR $4.23m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $10.15m.
- RATES VaR $0.87m.
- CREDIT VaR $0.43m.
- FX VaR $0.93m.
- EQUITIES VaR $2.42m.
- COMMODITIES VaR $2.52m.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 84% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 82% of limit.
- **WARNING**: EQUITIES 1d 99% VaR (HS) at 97% of limit.
- **WARNING**: TOTAL 1d 99% VaR (HS) at 85% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 12 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 2 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 7 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.52, KS 0.224 (RED); EQUITIES Spearman 1.00, KS 0.008 (GREEN); FX Spearman 1.00, KS 0.028 (GREEN); RATES Spearman 1.00, KS 0.024 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$26.38m for the book.
- Stressed ES (reduced-set, 2008 window) $28.18m; simplified SA capital $83.02m, RWA $1,037.75m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 5.8-sigma 10-day move led by BRENT -33% and SPY -9%.

## Emerging-risk radar
- XLK: 20d vol z-score 2.5 (ELEVATED).
- QQQ: 20d vol z-score 2.3 (ELEVATED).
- USDJPY: 20d vol z-score -1.6 (COMPRESSED).
- Concentration: UST_2Y contributes 112% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 95% of COMMODITIES parametric risk.

## Data quality
- Stale / spliced inputs on the as-of date: EURUSD, GBPUSD, USDJPY.
