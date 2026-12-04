select * from {{ ref('fct_limits') }}
where (utilization >= 1.0 and status <> 'BREACH')
   or (utilization >= 0.8 and utilization < 1.0 and status <> 'WARNING')
   or (utilization < 0.8 and status <> 'OK')
