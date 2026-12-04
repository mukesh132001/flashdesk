select
    cast(date as date) as risk_date,
    desk,
    var95_hs, var975_hs, var99_hs, es975_1d_hs,
    var95_param, var99_param,
    es975_10d_lh
from {{ source('engine', 'risk_daily') }}
