-- Fails when more than 1% of the hours have no demand.
select count(*) filter (where demand_mw is null) as missing, count(*) as total
from {{ ref('energy_hourly') }}
having count(*) filter (where demand_mw is null) > 0.01 * count(*)
