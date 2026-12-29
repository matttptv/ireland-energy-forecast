"""Show what is missing or strange in the data.  Run after dbt: python -m energy.quality"""

from . import db

QUERIES = {
    "Values per year": """
        SELECT extract(year FROM hour_local)::int AS year, count(*) AS hours, count(demand_mw) AS demand,
            count(wind_mw) AS wind, count(solar_mw) AS solar, count(co2_g_per_kwh) AS co2,
            count(temperature) AS weather
        FROM analytics.energy_hourly GROUP BY 1 ORDER BY 1""",
    "Lowest, average and highest": """
        SELECT extract(year FROM hour_local)::int AS year,
            round(min(demand_mw)) || ' / ' || round(avg(demand_mw)) || ' / ' || round(max(demand_mw)) AS demand,
            round(min(wind_mw)) || ' / ' || round(avg(wind_mw)) || ' / ' || round(max(wind_mw)) AS wind,
            round(min(temperature)) || ' / ' || round(avg(temperature)) || ' / ' || round(max(temperature)) AS temp
        FROM analytics.energy_hourly GROUP BY 1 ORDER BY 1""",
    "Days with missing hours": """
        SELECT day_local AS day, hours_without_demand AS no_demand, hours_without_wind AS no_wind
        FROM analytics.energy_daily WHERE hours_without_demand > 0 OR hours_without_wind > 0
        ORDER BY 1 LIMIT 25""",
    "Hour with most sun in June and December (should be near 13 and 12)": """
        SELECT DISTINCT ON (month) month, hour, mw FROM (
            SELECT extract(month FROM hour_local)::int AS month, extract(hour FROM hour_local)::int AS hour,
                round(avg(solar_mw)) AS mw
            FROM analytics.energy_hourly GROUP BY 1, 2) s
        WHERE month IN (6, 12) ORDER BY month, mw DESC NULLS LAST""",
}


def main() -> None:
    with db.connect() as conn:
        for title, query in QUERIES.items():
            result = conn.execute(query)
            rows = [[c.name for c in result.description], *([str(v) for v in r] for r in result.fetchall())]
            widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
            print(f"\n{title}")
            for row in rows:
                print("  " + "  ".join(v.rjust(w) for v, w in zip(row, widths, strict=True)))


if __name__ == "__main__":
    main()
