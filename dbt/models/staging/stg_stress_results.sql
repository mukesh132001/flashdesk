select
    scenario_id,
    scenario_type,
    scenario_label,
    desk,
    instrument_id,
    pnl,
    nullif(proxied_factors, '') as proxied_factors
from {{ source('engine', 'stress_results') }}
