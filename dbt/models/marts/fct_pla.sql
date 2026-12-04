-- FRTB P&L attribution test per desk (last 250 days): Spearman + KS with zones.
-- Metrics are computed in Python (rank correlation and KS are awkward in SQL); zones are
-- re-derived here from the thresholds and checked against the engine by a dbt test.
with m as (select * from {{ source('engine', 'pla_metrics') }})
select
    desk,
    cast(window_start as date) as window_start,
    cast(window_end as date)   as window_end,
    observations,
    spearman,
    ks,
    case when spearman >= {{ var('pla_rho_green', 0.80) }} then 'GREEN'
         when spearman >= {{ var('pla_rho_amber', 0.70) }} then 'AMBER' else 'RED' end as spearman_zone,
    case when ks <= {{ var('pla_ks_green', 0.09) }} then 'GREEN'
         when ks <= {{ var('pla_ks_amber', 0.12) }} then 'AMBER' else 'RED' end         as ks_zone,
    case when spearman < {{ var('pla_rho_amber', 0.70) }} or ks > {{ var('pla_ks_amber', 0.12) }} then 'RED'
         when spearman >= {{ var('pla_rho_green', 0.80) }} and ks <= {{ var('pla_ks_green', 0.09) }} then 'GREEN'
         else 'AMBER' end                                                                as pla_zone,
    pla_zone                                                                             as engine_pla_zone,
    hpl_std, rtpl_std, mean_abs_hpl_minus_rtpl, unexplained_ratio
from m
