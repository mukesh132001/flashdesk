select desk, pla_zone, engine_pla_zone from {{ ref('fct_pla') }} where pla_zone <> engine_pla_zone
