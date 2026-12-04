select
    cast(date as date) as usage_date,
    desk,
    metric,
    metric_label,
    value,
    limit_value,
    utilization,
    status
from {{ source('engine', 'limit_usage') }}
