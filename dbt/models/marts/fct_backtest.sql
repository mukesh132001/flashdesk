-- Daily backtesting: P&L(t) vs 99% VaR estimated at t-1; rolling 250-day exception count
-- and Basel traffic-light zone (green <= 4, amber 5-9, red >= 10).
with b as (select * from {{ ref('stg_backtest_daily') }}),
rolled as (
    select *,
        sum(case when exception_99 then 1 else 0 end) over w   as exceptions_99_250d,
        sum(case when exception_975 then 1 else 0 end) over w  as exceptions_975_250d,
        count(*) over w                                        as obs_250d,
        row_number() over (partition by desk order by pnl_date desc) as days_back
    from b
    window w as (partition by desk order by pnl_date rows between 249 preceding and current row)
)
select
    desk || '|' || strftime(pnl_date, '%Y-%m-%d') as backtest_key,
    pnl_date, desk, hpl, rtpl,
    var99_prev, var975_prev,
    -var99_prev                                    as minus_var99,
    exception_99, exception_975,
    exceptions_99_250d, exceptions_975_250d, obs_250d,
    case when exceptions_99_250d <= {{ var('bt_green_max', 4) }} then 'GREEN'
         when exceptions_99_250d <= {{ var('bt_amber_max', 9) }} then 'AMBER'
         else 'RED' end                            as zone,
    days_back <= 250                               as in_latest_window,
    days_back = 1                                  as is_latest
from rolled
