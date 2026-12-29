-- The record demand is a little above 6,000 MW. Values far from that are errors, not peaks.
{{ config(severity='warn') }}

select hour_utc, demand_mw, wind_mw, temperature
from {{ ref('energy_hourly') }}
where demand_mw not between 1500 and 8000
    or wind_mw not between -50 and 8000
    or temperature not between -20 and 40
