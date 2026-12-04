select
    cast(date as date) as risk_date,
    desk,
    var95_hs, var975_hs, var99_hs, es975_1d_hs,
    var95_param, var99_param,
    es975_10d_lh,
    var95_fhs, var975_fhs, var99_fhs,
    var99_ewma
from {{ source('engine', 'risk_daily') }}
