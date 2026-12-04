select factor, risk_class, shock_type, sens_unit, liquidity_horizon, description from {{ source('engine', 'dim_factor') }}
