{# Basel traffic-light zone for a 250-day exception count #}
{% macro bt_zone(col) -%}
    case when {{ col }} <= {{ var('bt_green_max', 4) }} then 'GREEN'
         when {{ col }} <= {{ var('bt_amber_max', 9) }} then 'AMBER' else 'RED' end
{%- endmacro %}
