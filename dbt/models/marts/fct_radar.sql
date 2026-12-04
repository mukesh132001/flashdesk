-- Emerging-risk radar: volatility regime z-scores per factor and risk concentration per desk.
select 'vol_regime' as signal, null as desk, factor, risk_class,
       z_score as value, regime_flag as flag, percentile_full_history as aux
from {{ source('engine', 'vol_regime') }}
union all
select 'concentration', desk, c.factor, f.risk_class,
       risk_share, case when concentration_flag then 'CONCENTRATED' else 'OK' end, sensitivity
from {{ source('engine', 'concentration') }} c
left join {{ source('engine', 'dim_factor') }} f on f.factor = c.factor
