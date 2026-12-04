-- Daily flash P&L per desk and for the total book, with MTD / YTD / inception-to-date.
with lines as (
    select * from {{ ref('stg_pnl_lines') }}
),
by_desk as (
    select pnl_date, desk,
           sum(hpl) as hpl, sum(rtpl) as rtpl, sum(theta) as theta, sum(unexplained) as unexplained,
           count(*) as n_positions
    from lines group by 1, 2
),
total as (
    select pnl_date, 'TOTAL' as desk,
           sum(hpl), sum(rtpl), sum(theta), sum(unexplained), count(*)
    from lines group by 1
),
unioned as (
    select * from by_desk union all select * from total
)
select
    desk || '|' || strftime(pnl_date, '%Y-%m-%d')                                          as pnl_key,
    pnl_date,
    desk,
    hpl,
    rtpl,
    theta,
    unexplained,
    n_positions,
    sum(hpl) over (partition by desk, date_trunc('month', pnl_date) order by pnl_date
                   rows between unbounded preceding and current row)                        as mtd_hpl,
    sum(hpl) over (partition by desk, date_trunc('year', pnl_date) order by pnl_date
                   rows between unbounded preceding and current row)                        as ytd_hpl,
    sum(hpl) over (partition by desk order by pnl_date
                   rows between unbounded preceding and current row)                        as itd_hpl,
    pnl_date = max(pnl_date) over ()                                                        as is_latest
from unioned
