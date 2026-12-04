-- Capital per desk: simplified FRTB SA (delta + equity vega/curvature, binding scenario) by risk
-- class, RWA = capital x 12.5, IMA proxy (m_c x stressed ES) and the approach the desk
-- qualifies for given its backtesting and PLA results.
with sa as (
    select scope, correlation_scenario, risk_class, charge
    from {{ source('engine', 'sa_capital') }}
    where is_binding_scenario
),
pivoted as (
    select scope,
           max(correlation_scenario)                                  as binding_scenario,
           sum(case when risk_class = 'GIRR' then charge end)         as sa_girr,
           sum(case when risk_class = 'CSR' then charge end)          as sa_csr,
           sum(case when risk_class = 'EQUITY' then charge end)       as sa_equity,
           sum(case when risk_class = 'COMMODITY' then charge end)    as sa_commodity,
           sum(case when risk_class = 'FX' then charge end)           as sa_fx,
           sum(case when risk_class = 'EQUITY_VEGA' then charge end)  as sa_equity_vega,
           sum(case when risk_class = 'EQUITY_CURV' then charge end)  as sa_equity_curvature
    from sa group by 1
),
c as (select * from {{ source('engine', 'capital_summary') }})
select
    c.scope                                  as desk,
    cast(c.as_of as date)                    as as_of,
    p.binding_scenario,
    p.sa_girr, p.sa_csr, p.sa_equity, p.sa_commodity, p.sa_fx, p.sa_equity_vega, p.sa_equity_curvature,
    c.sa_capital,
    c.rwa_sa,
    c.stressed_es,
    c.stressed_es_avg60,
    c.multiplier_mc,
    c.ses_nmrf,
    c.ima_capital_proxy,
    c.backtest_pass,
    c.pla_zone,
    c.ima_eligible,
    c.approach,
    c.capital_used,
    c.rwa_used
from c
left join pivoted p on p.scope = c.scope
