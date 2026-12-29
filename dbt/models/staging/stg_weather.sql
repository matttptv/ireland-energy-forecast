-- Average of the five places. An hour without all of them is left out.
select
    valid_time as hour_utc,
    avg(temperature) as temperature,
    avg(wind_speed) as wind_speed,
    max(wind_speed) as wind_speed_max,
    avg(cloud_cover) as cloud_cover
from {{ source('raw', 'raw_weather') }}
group by valid_time
having count(temperature) = 5 and count(wind_speed) = 5
