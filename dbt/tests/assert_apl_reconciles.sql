-- APL = HPL + new-trade P&L for every desk/day, and desks sum to the TOTAL book.
select pnl_date, desk from {{ ref('fct_daily_pnl') }} where abs(apl - hpl - new_trade_pnl) > 1
union all
select pnl_date, 'desk_sum' from {{ ref('fct_daily_pnl') }}
group by pnl_date
having abs(sum(case when desk <> 'TOTAL' then apl end) - max(case when desk = 'TOTAL' then apl end)) > 1
