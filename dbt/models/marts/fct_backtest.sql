-- Daily backtesting: P&L(t) vs VaR estimated at t-1; rolling 250-day exception counts for
-- HPL and APL against HS VaR (the official model) and for HPL against the FHS / EWMA challengers.
-- Basel traffic light (green <= 4, amber 5-9, red >= 10) on the larger of the HPL / APL counts.
with b as (select * from {{ ref('stg_backtest_daily') }}),
rolled as (
    select *,
        sum(case when exception_99 then 1 else 0 end) over w       as exceptions_99_250d,
        sum(case when exception_975 then 1 else 0 end) over w      as exceptions_975_250d,
        sum(case when exception_99_apl then 1 else 0 end) over w   as exceptions_99_apl_250d,
        sum(case when exception_99_fhs then 1 else 0 end) over w   as exceptions_99_fhs_250d,
        sum(case when exception_99_ewma then 1 else 0 end) over w  as exceptions_99_ewma_250d,
        count(*) over w                                            as obs_250d,
        row_number() over (partition by desk order by pnl_date desc) as days_back
    from b
    window w as (partition by desk order by pnl_date rows between 249 preceding and current row)
)
select
    desk || '|' || strftime(pnl_date, '%Y-%m-%d') as backtest_key,
    pnl_date, desk, hpl, apl, rtpl,
    var99_prev, var975_prev, var99_fhs_prev, var99_ewma_prev,
    -var99_prev                                    as minus_var99,
    -var99_fhs_prev                                as minus_var99_fhs,
    exception_99, exception_975, exception_99_apl, exception_99_fhs, exception_99_ewma,
    exceptions_99_250d, exceptions_975_250d, exceptions_99_apl_250d,
    exceptions_99_fhs_250d, exceptions_99_ewma_250d, obs_250d,
    {{ bt_zone('greatest(exceptions_99_250d, exceptions_99_apl_250d)') }} as zone,
    {{ bt_zone('exceptions_99_fhs_250d') }}                                as zone_fhs,
    {{ bt_zone('exceptions_99_ewma_250d') }}                               as zone_ewma,
    days_back <= 250                               as in_latest_window,
    days_back = 1                                  as is_latest
from rolled
