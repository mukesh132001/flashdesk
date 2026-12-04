# Power BI build guide

The dashboard reads the dbt marts exported to `exports/*.csv` by every batch run. Build it once in
Power BI Desktop (about an hour), save it as `powerbi/FlashDesk.pbix`, and it refreshes from the CSVs.

## 1. Connect

**Option A: local files.** *Get data → Folder →* `<repo>/exports` → *Combine & Transform*, or load the
CSVs one by one with *Text/CSV*.

**Option B: auto-refresh from GitHub** (repo must be public). *Get data → Web*, one query per mart:

```
https://raw.githubusercontent.com/mukesh132001/flashdesk/main/exports/fct_daily_pnl.csv
```

Set types in Power Query: `*_date` → Date, `is_*` / `*_flag` / `exception_*` → True/False, amounts → Decimal.

Load these tables:

| Table | Grain | Used on |
|---|---|---|
| `dim_desk` | desk (5 desks + TOTAL) | all pages (slicer) |
| `dim_date` | calc date | date axis |
| `dim_factor` | risk factor | Radar |
| `fct_daily_pnl` | date x desk | Flash P&L |
| `fct_pnl_explain` | date x desk x component | Flash P&L |
| `fct_var_es` | date x desk | Risk |
| `fct_backtest` | date x desk | Model Health |
| `fct_pla`, `fct_pla_daily` | desk; date x desk | Model Health |
| `fct_stress`, `fct_reverse_stress` | scenario x desk; desk x factor | Stress |
| `fct_capital`, `fct_nmrf` | desk; risk factor | Capital/RWA |
| `fct_limits`, `fct_inventory_aging` | date x desk x metric; lot | Limits |
| `fct_radar`, `fct_data_quality` | factor / desk x factor | Radar, footer |

## 2. Model

* `dim_desk[desk]` 1 → * `desk` on every fact table (single direction).
* `dim_date[date]` 1 → * `fct_daily_pnl[pnl_date]` (active), plus `fct_var_es[risk_date]`,
  `fct_backtest[pnl_date]`, `fct_limits[usage_date]`, `fct_pnl_explain[pnl_date]`.
* `dim_factor[factor]` 1 → * `fct_radar[factor]`.
* Sort `dim_desk[desk]` by `dim_desk[sort_order]`.
* Most visuals exclude TOTAL. Add a page-level filter `dim_desk[desk] <> "TOTAL"`, and use the
  TOTAL row only in the KPI cards.

## 3. DAX measures (create a `_Measures` table)

```DAX
Latest Date = MAX ( fct_daily_pnl[pnl_date] )

Flash P&L =
CALCULATE ( SUM ( fct_daily_pnl[hpl] ), fct_daily_pnl[pnl_date] = [Latest Date] )

MTD P&L =
CALCULATE ( SUM ( fct_daily_pnl[mtd_hpl] ), fct_daily_pnl[pnl_date] = [Latest Date] )

YTD P&L =
CALCULATE ( SUM ( fct_daily_pnl[ytd_hpl] ), fct_daily_pnl[pnl_date] = [Latest Date] )

Unexplained P&L =
CALCULATE ( SUM ( fct_pnl_explain[amount] ),
            fct_pnl_explain[component] = "unexplained",
            fct_pnl_explain[pnl_date] = [Latest Date] )

Unexplained % = DIVIDE ( ABS ( [Unexplained P&L] ), ABS ( [Flash P&L] ) )

Unexplained Flags (30d) =
CALCULATE ( DISTINCTCOUNT ( fct_pnl_explain[pnl_date] ),
            fct_pnl_explain[unexplained_flag] = TRUE (),
            fct_pnl_explain[pnl_date] > [Latest Date] - 30 )

VaR 99 = CALCULATE ( SUM ( fct_var_es[var99_hs] ), fct_var_es[is_latest] = TRUE () )
VaR 99 Param = CALCULATE ( SUM ( fct_var_es[var99_param] ), fct_var_es[is_latest] = TRUE () )
VaR Limit = CALCULATE ( SUM ( fct_var_es[var99_limit] ), fct_var_es[is_latest] = TRUE () )
VaR Utilisation = DIVIDE ( [VaR 99], [VaR Limit] )
ES 10d LH = CALCULATE ( SUM ( fct_var_es[es975_10d_lh] ), fct_var_es[is_latest] = TRUE () )
Stressed ES = CALCULATE ( SUM ( fct_var_es[stressed_es] ), fct_var_es[is_latest] = TRUE () )

Backtest Exceptions =
CALCULATE ( SUM ( fct_backtest[exceptions_99_250d] ), fct_backtest[is_latest] = TRUE () )

Backtest Zone =
VAR n = [Backtest Exceptions]
RETURN SWITCH ( TRUE (), n <= 4, "GREEN", n <= 9, "AMBER", "RED" )

PLA Spearman = AVERAGE ( fct_pla[spearman] )
PLA KS = AVERAGE ( fct_pla[ks] )
PLA Zone = SELECTEDVALUE ( fct_pla[pla_zone] )

Zone Colour =
SWITCH ( COALESCE ( [PLA Zone], [Backtest Zone] ),
         "GREEN", "#1E8E3E", "AMBER", "#F9AB00", "RED", "#D93025", "#9AA0A6" )

APL = CALCULATE ( SUM ( fct_daily_pnl[apl] ), fct_daily_pnl[pnl_date] = [Latest Date] )
New Trade P&L YTD = CALCULATE ( SUM ( fct_daily_pnl[new_trade_pnl] ), fct_daily_pnl[desk] <> "TOTAL" )
VaR 99 FHS = CALCULATE ( SUM ( fct_var_es[var99_fhs] ), fct_var_es[is_latest] = TRUE () )
FHS Exceptions = CALCULATE ( SUM ( fct_backtest[exceptions_99_fhs_250d] ), fct_backtest[is_latest] = TRUE () )
NMRF Count = CALCULATE ( DISTINCTCOUNT ( fct_nmrf[risk_factor] ), fct_nmrf[modellable] = FALSE () )
NMRF SES = SUM ( fct_capital[ses_nmrf] )

Worst Stress Loss = MIN ( fct_stress[pnl] )

SA Capital = SUM ( fct_capital[sa_capital] )
RWA (SA) = SUM ( fct_capital[rwa_sa] )
Capital Used = SUM ( fct_capital[capital_used] )

Limit Warnings = CALCULATE ( COUNTROWS ( fct_limits ), fct_limits[is_latest] = TRUE (), fct_limits[status] = "WARNING" )
Limit Breaches = CALCULATE ( COUNTROWS ( fct_limits ), fct_limits[is_latest] = TRUE (), fct_limits[status] = "BREACH" )
```

Format: money as `$#,0.00,,"m"` (millions), utilisation as `0%`, Spearman `0.00`, KS `0.000`.
Use **Zone Colour** as *Conditional formatting → Field value* on cards and table cells.

## 4. Pages

1. **Flash P&L.** KPI cards: Flash P&L, MTD, YTD, Unexplained %. Clustered bar of today's P&L by desk.
   Stacked column of `fct_pnl_explain[amount]` by `component` (legend, sorted by `component_order`)
   with desk on the axis. Line of `itd_hpl` by date per desk. A table of days where `unexplained_flag`
   is true.
2. **Risk (VaR/ES).** Cards: VaR 99, VaR Utilisation (gauge, target = 100%), ES 10d LH, Stressed ES.
   Lines: `var99_hs` vs `var99_param` over time, with `var99_limit` as a constant line. Table by desk:
   VaR95/99, ES 1d, ES 10d LH, stressed ES, param/HS ratio.
3. **Model Health.** Backtest chart: columns = `hpl`, line = `minus_var99`, by date, for one desk
   (slicer), with `minus_var99_fhs` as a second line; exceptions highlighted with conditional
   formatting on `exception_99`. Traffic-light table: desk, HPL / APL / FHS / EWMA exceptions and zones. PLA: scatter of `fct_pla_daily[hpl]` (x) vs `rtpl` (y) with
   `in_pla_window = TRUE`, plus a table of Spearman, KS and zones. Credit should show red.
4. **Stress.** Matrix of scenario x desk P&L with a red/green diverging background. Bar of TOTAL
   P&L by scenario. Card: Worst Stress Loss. Reverse-stress table: desk, `k_sigma_1d`,
   `one_in_n_days`, and the factor moves.
5. **Capital/RWA.** Stacked bar of `sa_girr / sa_csr / sa_equity / sa_equity_vega / sa_equity_curvature /
   sa_commodity / sa_fx` by desk. NMRF table from `fct_nmrf`: factor, observations, min per 90d,
   modellable, ISES.
   Table: desk, PLA zone, backtest pass, approach (IMA/SA), IMA proxy, SA capital, capital used, RWA.
6. **Limits.** Table of latest `fct_limits` with utilisation data bars and a status icon (80% / 100%).
   Line of utilisation over time per metric. Inventory aging stacked bar of `market_value` by
   `age_bucket` (sorted by `age_bucket_order`) per desk.

A footer text box on every page: *"Positions are fictional; market data is real (FRED, Yahoo
Finance); FRTB methods are educational simplifications."*
