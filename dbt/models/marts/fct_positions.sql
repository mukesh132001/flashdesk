-- As-of positions with instrument terms (fictional book)
select p.desk, p.instrument_id, i.description, i.instrument_type, i.asset_class,
       p.quantity, p.unit_value, p.market_value
from {{ source('engine', 'positions_asof') }} p
left join {{ source('engine', 'instruments') }} i on i.instrument_id = p.instrument_id
