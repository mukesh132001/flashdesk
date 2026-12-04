-- Stress P&L by scenario and desk (historical replays + hypothetical shocks) vs stress limit.
with s as (select * from {{ ref('stg_stress_results') }}),
by_desk as (
    select scenario_id, scenario_type, scenario_label, desk, sum(pnl) as pnl,
           max(proxied_factors) as proxied_factors
    from s group by 1, 2, 3, 4
    union all
    select scenario_id, scenario_type, scenario_label, 'TOTAL', sum(pnl), max(proxied_factors)
    from s group by 1, 2, 3
),
lim as (select desk, limit_value from {{ source('engine', 'limits') }} where metric = 'stress_loss')
select
    b.scenario_id || '|' || b.desk                          as stress_key,
    b.*,
    lim.limit_value                                          as stress_loss_limit,
    greatest(-b.pnl, 0) / nullif(lim.limit_value, 0)         as stress_limit_utilization,
    b.proxied_factors is not null                            as uses_proxied_history,
    rank() over (partition by b.desk order by b.pnl)         as severity_rank
from by_desk b
left join lim on lim.desk = b.desk
