# FlashDesk morning risk note: 2026-12-22

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **+$0.23m** (MTD -$1.75m).
- RATES: +$0.16m; largest driver rates +$0.09m.
- CREDIT: +$0.04m; largest driver carry/theta +$0.05m.
- FX: +$0.21m; largest driver FX +$0.20m.
- EQUITIES: +$0.04m; largest driver equity +$0.08m.
- COMMODITIES: -$0.21m; largest driver commodity -$0.21m.
- No unexplained P&L flags.

## Risk and limits
- Book 1-day 99% VaR $3.87m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $10.69m.
- RATES VaR $0.86m.
- CREDIT VaR $0.43m.
- FX VaR $0.93m.
- EQUITIES VaR $1.77m.
- COMMODITIES VaR $2.89m.
- **WARNING**: COMMODITIES Gross commodity delta ($/1%) at 83% of limit.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 96% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 83% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 12 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 3 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 7 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.52, KS 0.220 (RED); EQUITIES Spearman 1.00, KS 0.008 (GREEN); FX Spearman 1.00, KS 0.028 (GREEN); RATES Spearman 1.00, KS 0.024 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$28.92m for the book.
- Stressed ES (reduced-set, 2008 window) $28.05m; simplified SA capital $82.31m, RWA $1,028.89m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 5.9-sigma 10-day move led by BRENT -42% and SPY -5%.

## Emerging-risk radar
- USDJPY: 20d vol z-score -1.9 (COMPRESSED).
- Concentration: UST_2Y contributes 109% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 101% of COMMODITIES parametric risk (other factors partly offset).

## Data quality
- Stale / spliced inputs on the as-of date: EURUSD, GBPUSD, USDJPY.
