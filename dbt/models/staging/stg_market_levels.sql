select
    cast(date as date) as market_date,
    factor,
    level,
    source,
    is_stale,
    is_proxy
from {{ source('engine', 'market_levels') }}
