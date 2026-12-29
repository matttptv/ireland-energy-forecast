-- One row per day, with how many hours are missing.
select
    day_local,
    round(sum(demand_mw)::numeric / 1000, 1) as demand_gwh,
    round(max(demand_mw)::numeric) as peak_mw,
    round(sum(wind_mw)::numeric / 1000, 1) as wind_gwh,
    round((100 * sum(wind_mw) / nullif(sum(demand_mw) filter (where wind_mw is not null), 0))::numeric, 1)
        as wind_pct_of_demand,
    count(*) filter (where demand_mw is null) as hours_without_demand,
    count(*) filter (where wind_mw is null) as hours_without_wind
from {{ ref('energy_hourly') }}
where hour_utc <= (select max(hour_utc) from {{ ref('energy_hourly') }} where demand_mw is not null)
group by day_local
