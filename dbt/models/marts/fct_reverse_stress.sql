-- Reverse stress: smallest (most plausible) joint move that breaches each stress-loss limit.
select
    r.desk,
    r.loss_limit,
    r.breachable_within_k_max,
    r.k_sigma_1d,
    r.k_sigma_10d,
    r.linear_k_1d,
    r.prob_10d_normal,
    m.factor,
    m.move_natural,
    m.unit,
    m.linear_pnl_contribution
from {{ source('engine', 'reverse_stress') }} r
left join {{ source('engine', 'reverse_stress_moves') }} m on m.desk = r.desk
