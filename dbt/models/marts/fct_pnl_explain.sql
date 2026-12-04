-- Delta-based P&L explain (long format for stacked bars) with the unexplained flag.
{% set abs_thr = var('unexplained_abs', 50000) %}
{% set rel_thr = var('unexplained_rel', 0.10) %}
with lines as (select * from {{ ref('stg_pnl_lines') }}),
by_desk as (
    select pnl_date, desk,
           sum(hpl) as hpl, sum(theta) as carry_theta, sum(ex_rates) as rates_delta,
           sum(ex_credit) as credit_delta, sum(ex_fx) as fx_delta, sum(ex_equity) as equity_delta,
           sum(ex_vol) as vega, sum(ex_commodity) as commodity_delta, sum(unexplained) as unexplained
    from lines group by 1, 2
    union all
    select pnl_date, 'TOTAL',
           sum(hpl), sum(theta), sum(ex_rates), sum(ex_credit), sum(ex_fx), sum(ex_equity),
           sum(ex_vol), sum(ex_commodity), sum(unexplained)
    from lines group by 1
),
flagged as (
    select *,
           abs(unexplained) > {{ abs_thr }} and abs(unexplained) > {{ rel_thr }} * abs(hpl) as unexplained_flag
    from by_desk
),
long as (
    unpivot flagged
    on carry_theta, rates_delta, credit_delta, fx_delta, equity_delta, vega, commodity_delta, unexplained
    into name component value amount
)
select
    desk || '|' || strftime(pnl_date, '%Y-%m-%d') || '|' || component as explain_key,
    pnl_date, desk, component, amount, hpl, unexplained_flag,
    case component when 'carry_theta' then 1 when 'rates_delta' then 2 when 'credit_delta' then 3
                   when 'fx_delta' then 4 when 'equity_delta' then 5 when 'vega' then 6
                   when 'commodity_delta' then 7 else 8 end as component_order
from long
