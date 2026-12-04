-- HPL vs RTPL per desk per day (scatter / overlay in the Model Health page)
select
    desk || '|' || strftime(pnl_date, '%Y-%m-%d') as pla_key,
    pnl_date, desk, hpl, rtpl, hpl - rtpl as hpl_minus_rtpl,
    row_number() over (partition by desk order by pnl_date desc) <= 250 as in_pla_window
from {{ ref('fct_daily_pnl') }}
