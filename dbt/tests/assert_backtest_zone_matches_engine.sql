-- The SQL rolling-window count on the latest day must equal the Python engine's count.
select f.desk, f.exceptions_99_250d, e.exceptions_99, f.zone, e.zone as engine_zone
from {{ ref('fct_backtest') }} f
join {{ source('engine', 'backtest_summary') }} e on e.desk = f.desk
where f.is_latest and (f.exceptions_99_250d <> e.exceptions_99 or f.zone <> e.zone)
