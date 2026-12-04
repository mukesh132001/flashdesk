# FlashDesk morning risk note: 2026-12-02

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **+$1.51m** (MTD +$0.95m).
- RATES: -$0.03m; largest driver rates -$0.10m.
- CREDIT: -$0.02m; largest driver rates -$0.13m.
- FX: +$0.42m; largest driver FX +$0.43m.
- EQUITIES: +$0.66m; largest driver equity +$0.54m.
- COMMODITIES: +$0.48m; largest driver commodity +$0.48m.
- No unexplained P&L flags.

## Risk and limits
- Book 1-day 99% VaR $3.87m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $11.35m.
- RATES VaR $0.89m.
- CREDIT VaR $0.43m.
- FX VaR $0.93m.
- EQUITIES VaR $1.93m.
- COMMODITIES VaR $2.89m.
- **WARNING**: COMMODITIES Gross commodity delta ($/1%) at 86% of limit.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 96% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 85% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 11 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 2 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 6 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.53, KS 0.228 (RED); EQUITIES Spearman 1.00, KS 0.008 (GREEN); FX Spearman 1.00, KS 0.032 (GREEN); RATES Spearman 1.00, KS 0.020 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$30.72m for the book.
- Stressed ES (reduced-set, 2008 window) $29.01m; simplified SA capital $84.01m, RWA $1,050.11m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 5.8-sigma 10-day move led by BRENT -41% and SPY -5%.

## Emerging-risk radar
- XLK: 20d vol z-score 3.3 (ELEVATED).
- QQQ: 20d vol z-score 3.2 (ELEVATED).
- VIX: 20d vol z-score 2.5 (ELEVATED).
- SPY: 20d vol z-score 2.4 (ELEVATED).
- XLV: 20d vol z-score 2.1 (ELEVATED).
- Concentration: UST_2Y contributes 118% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 104% of COMMODITIES parametric risk (other factors partly offset).

## Data quality
- Stale / spliced inputs on the as-of date: BRENT, EURUSD, GBPUSD, USDJPY, WTI.
