-- Every hour from the first measurement to the last weather forecast, which includes tomorrow.
{% set fields = ['demand_mw', 'wind_mw', 'wind_eirgrid_forecast_mw', 'solar_mw', 'co2_g_per_kwh'] %}

with hours as (
    select generate_series(
        date_trunc('hour', min(measured_at)),
        greatest(date_trunc('hour', max(measured_at)), (select max(hour_utc) from {{ ref('stg_weather') }})),
        interval '1 hour'
    ) as hour_utc
    from {{ ref('stg_grid') }}
),

measured as (
    select
        date_trunc('hour', measured_at) as hour_utc,
        {% for field in fields %}
        -- an average of one or two readings could be far from the real hour
        case when count({{ field }}) >= 3 then avg({{ field }})::real end as {{ field }}{{ ',' if not loop.last }}
        {% endfor %}
    from {{ ref('stg_grid') }}
    group by 1
)

select
    h.hour_utc,
    h.hour_utc at time zone 'Europe/Dublin' as hour_local,
    (h.hour_utc at time zone 'Europe/Dublin')::date as day_local,
    {% for field in fields %}
    m.{{ field }},
    {% endfor %}
    w.temperature::real,
    w.wind_speed::real,
    w.wind_speed_max::real,
    w.cloud_cover::real
from hours h
left join measured m using (hour_utc)
left join {{ ref('stg_weather') }} w using (hour_utc)
