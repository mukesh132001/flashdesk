-- Explain completeness: carry + deltas + vega + unexplained = HPL for every desk/day.
select pnl_date, desk, max(hpl) as hpl, sum(amount) as components
from {{ ref('fct_pnl_explain') }}
group by 1, 2
having abs(sum(amount) - max(hpl)) > 1
