-- Reconciliation: the five desks must sum to the TOTAL book every day (tolerance $1).
with d as (
    select pnl_date,
           sum(case when desk <> 'TOTAL' then hpl end)  as desk_sum,
           max(case when desk = 'TOTAL' then hpl end)   as total
    from {{ ref('fct_daily_pnl') }}
    group by 1
)
select * from d where abs(desk_sum - total) > 1
