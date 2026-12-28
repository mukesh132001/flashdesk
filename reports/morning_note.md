# FlashDesk morning risk note: 2026-12-24

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **+$0.59m** (MTD -$1.02m).
- RATES: +$0.06m; largest driver carry/theta +$0.07m.
- CREDIT: -$0.07m; largest driver credit -$0.21m.
- FX: +$0.03m; largest driver FX +$0.03m.
- EQUITIES: +$0.33m; largest driver equity +$0.26m.
- COMMODITIES: +$0.23m; largest driver commodity +$0.23m.
- No unexplained P&L flags.

## Risk and limits
- Book 1-day 99% VaR $3.60m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $10.12m.
- RATES VaR $0.85m.
- CREDIT VaR $0.43m.
- FX VaR $0.93m.
- EQUITIES VaR $1.50m.
- COMMODITIES VaR $2.75m.
- **WARNING**: COMMODITIES Gross commodity delta ($/1%) at 82% of limit.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 92% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 83% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 12 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 3 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 7 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.52, KS 0.228 (RED); EQUITIES Spearman 1.00, KS 0.008 (GREEN); FX Spearman 1.00, KS 0.028 (GREEN); RATES Spearman 1.00, KS 0.024 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$27.71m for the book.
- Stressed ES (reduced-set, 2008 window) $26.93m; simplified SA capital $81.68m, RWA $1,021.03m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 6.2-sigma 10-day move led by BRENT -45% and SPY -4%.

## Emerging-risk radar
- USDJPY: 20d vol z-score -1.9 (COMPRESSED).
- Concentration: UST_2Y contributes 108% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 100% of COMMODITIES parametric risk.

## Data quality
- Stale / spliced inputs on the as-of date: BRENT, WTI.
