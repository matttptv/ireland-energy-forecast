-- One row per 15 minutes and one column per field.
-- When the clock goes back, one hour repeats and EirGrid sends both with the same label.
-- Only one of them can be kept, so one hour per year is empty.
select
    local_time at time zone 'Europe/Dublin' as measured_at,
    max(value) filter (where field = 'SYSTEM_DEMAND') as demand_mw,
    max(value) filter (where field = 'WIND_ACTUAL') as wind_mw,
    max(value) filter (where field = 'WIND_FCAST') as wind_eirgrid_forecast_mw,
    max(value) filter (where field = 'SOLAR_ACTUAL') as solar_mw,
    max(value) filter (where field = 'CO2_INTENSITY') as co2_g_per_kwh
from {{ source('raw', 'raw_grid') }}
group by 1
