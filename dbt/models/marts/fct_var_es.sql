-- VaR (HS + parametric), ES (1d and FRTB-style 10d LH-scaled) and stressed ES, vs VaR limit.
with r as (select * from {{ ref('stg_risk_daily') }}),
s as (select * from {{ ref('stg_ses_daily') }}),
lim as (select desk, limit_value from {{ source('engine', 'limits') }} where metric = 'var99')
select
    r.desk || '|' || strftime(r.risk_date, '%Y-%m-%d') as risk_key,
    r.risk_date,
    r.desk,
    r.var95_hs, r.var975_hs, r.var99_hs, r.es975_1d_hs,
    r.var95_param, r.var99_param,
    r.var99_param / nullif(r.var99_hs, 0)            as param_to_hs_ratio,
    r.var95_fhs, r.var975_fhs, r.var99_fhs,
    r.var99_ewma,
    r.var99_fhs / nullif(r.var99_hs, 0)              as fhs_to_hs_ratio,
    r.es975_10d_lh,
    s.stressed_es,
    s.es_reduced_stress,
    s.ratio_full_to_reduced,
    s.reduced_set_explains,
    s.stressed_es_full_proxied,
    lim.limit_value                                  as var99_limit,
    r.var99_hs / nullif(lim.limit_value, 0)          as var99_utilization,
    r.risk_date = max(r.risk_date) over ()           as is_latest
from r
left join s on s.desk = r.desk and s.risk_date = r.risk_date
left join lim on lim.desk = r.desk
