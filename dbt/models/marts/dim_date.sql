select distinct
    pnl_date                              as date,
    year(pnl_date)                        as year,
    month(pnl_date)                       as month,
    strftime(pnl_date, '%Y-%m')           as year_month,
    dayofweek(pnl_date)                   as day_of_week
from {{ ref('stg_pnl_lines') }}
