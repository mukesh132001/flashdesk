# FlashDesk morning risk note: 2026-12-29

_Fictional positions, real market data. Educational FRTB simplifications._

## P&L (hypothetical, yesterday's positions)
- Book flash P&L: **-$0.11m** (MTD -$0.29m).
- RATES: +$0.07m; largest driver carry/theta +$0.07m.
- CREDIT: +$0.10m; largest driver credit +$0.08m.
- FX: +$0.18m; largest driver FX +$0.17m.
- EQUITIES: +$0.38m; largest driver equity +$0.39m.
- COMMODITIES: -$0.85m; largest driver commodity -$0.85m.
- No unexplained P&L flags.

## Risk and limits
- Book 1-day 99% VaR $3.65m vs limit $5.00m; 10-day 97.5% ES (LH-scaled) $9.99m.
- RATES VaR $0.85m.
- CREDIT VaR $0.43m.
- FX VaR $0.92m.
- EQUITIES VaR $1.59m.
- COMMODITIES VaR $2.64m.
- **WARNING**: COMMODITIES 1d 99% VaR (HS) at 88% of limit.
- **WARNING**: CREDIT Net DV01 ($/bp) at 83% of limit.

## Model health
- Backtesting (99% VaR, last 250 days): COMMODITIES 11 exceptions (RED); CREDIT 17 exceptions (RED); EQUITIES 3 exceptions (GREEN); FX 4 exceptions (GREEN); RATES 3 exceptions (GREEN); TOTAL 7 exceptions (AMBER).
- PLA test: COMMODITIES Spearman 1.00, KS 0.004 (GREEN); CREDIT Spearman 0.52, KS 0.228 (RED); EQUITIES Spearman 1.00, KS 0.008 (GREEN); FX Spearman 1.00, KS 0.028 (GREEN); RATES Spearman 1.00, KS 0.020 (GREEN).

## Stress and capital
- Worst stress: COVID crash (19-Feb-2020 to 23-Mar-2020) at -$27.53m for the book.
- Stressed ES (reduced-set, 2008 window) $27.06m; simplified SA capital $81.61m, RWA $1,020.08m.
- Reverse stress: the book's $25.00m stress-loss limit is hit by a 6.2-sigma 10-day move led by BRENT -45% and SPY -5%.

## Emerging-risk radar
- USDJPY: 20d vol z-score -2.0 (COMPRESSED).
- Concentration: UST_2Y contributes 105% of RATES parametric risk (other factors partly offset).
- Concentration: USDJPY contributes 94% of FX parametric risk.
- Concentration: BRENT contributes 100% of COMMODITIES parametric risk.

## Data quality
- Stale / spliced inputs on the as-of date: EURUSD, GBPUSD, USDJPY.
