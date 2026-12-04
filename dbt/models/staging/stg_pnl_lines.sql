-- Instrument-level hypothetical P&L with front-office explain and risk-model P&L
select
    cast(date as date)            as pnl_date,
    desk,
    instrument_id,
    quantity,
    hpl,
    rtpl,
    theta,
    ex_rates, ex_credit, ex_fx, ex_equity, ex_vol, ex_commodity,
    unexplained
from {{ source('engine', 'pnl_lines') }}
