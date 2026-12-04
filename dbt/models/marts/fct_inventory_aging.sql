-- Volcker-style inventory aging: open FIFO lots by age bucket at the as-of date.
select
    desk, instrument_id, cast(lot_trade_date as date) as lot_trade_date, quantity,
    age_days, age_bucket, market_value, side, cast(as_of as date) as as_of,
    case age_bucket when '0-30d' then 1 when '31-60d' then 2 when '61-90d' then 3
                    when '91-180d' then 4 when '181-365d' then 5 else 6 end as age_bucket_order
from {{ source('engine', 'inventory_aging') }}
