select
    cast(date as date) as pnl_date,
    desk,
    hpl,
    rtpl,
    apl,
    var99_prev,
    var975_prev,
    var99_fhs_prev,
    var99_ewma_prev,
    exception_99,
    exception_975,
    exception_99_apl,
    exception_975_apl,
    exception_99_fhs,
    exception_99_ewma
from {{ source('engine', 'backtest_daily') }}
