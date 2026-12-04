-- Limit utilisation per desk and metric, with 80% warning / 100% breach flags.
with u as (select * from {{ ref('stg_limit_usage') }})
select
    desk || '|' || metric || '|' || strftime(usage_date, '%Y-%m-%d') as limit_key,
    usage_date, desk, metric, metric_label, value, limit_value, utilization, status,
    sum(case when status <> 'OK' then 1 else 0 end)
        over (partition by desk, metric order by usage_date rows between 19 preceding and current row)
                                                                     as flagged_days_last_20,
    usage_date = max(usage_date) over ()                             as is_latest
from u
