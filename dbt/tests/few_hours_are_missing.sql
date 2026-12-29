-- Fails when more than 5% of the hours have no demand. The hours still to come do not count.
with known as (
    select *
    from {{ ref('energy_hourly') }}
    where hour_utc <= (select max(hour_utc) from {{ ref('energy_hourly') }} where demand_mw is not null)
)

select count(*) filter (where demand_mw is null) as missing, count(*) as total
from known
having count(*) filter (where demand_mw is null) > 0.05 * count(*)
