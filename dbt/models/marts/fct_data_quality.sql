-- Market-data lineage: source, stale (carried forward) and proxied history per factor.
select
    factor,
    source,
    count(*)                                         as n_days,
    sum(case when is_stale then 1 else 0 end)        as stale_days,
    sum(case when is_proxy then 1 else 0 end)        as proxied_days,
    min(market_date)                                 as first_date,
    max(market_date)                                 as last_date
from {{ ref('stg_market_levels') }}
group by 1, 2
