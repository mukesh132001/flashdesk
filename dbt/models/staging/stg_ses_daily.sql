select
    cast(date as date) as risk_date,
    desk,
    es_reduced_stress,
    es_reduced_current,
    es_full_current,
    ratio_full_to_reduced,
    reduced_set_explains,
    stressed_es,
    stressed_es_full_proxied
from {{ source('engine', 'ses_daily') }}
