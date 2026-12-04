select
    cast(date as date) as pnl_date,
    desk,
    hpl,
    rtpl,
    var99_prev,
    var975_prev,
    exception_99,
    exception_975
from {{ source('engine', 'backtest_daily') }}
