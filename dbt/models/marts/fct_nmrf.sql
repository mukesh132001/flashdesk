-- Risk-factor eligibility test (RFET) for every risk factor and the stressed add-on (ISES)
-- for those that fail it. Issuer spread bases are observable only through our own trades.
select
    r.risk_factor, r.factor_type, r.parent_factor, r.risk_class, r.observation_source,
    r.observations_12m, r.min_obs_any_90d, r.modellable, r.stress_history_proxied,
    i.desk, i.liquidity_horizon, i.stress_shock_widen_bp, i.cs01, i.ises
from {{ source('engine', 'rfet') }} r
left join {{ source('engine', 'nmrf_ises') }} i on i.risk_factor = r.risk_factor
