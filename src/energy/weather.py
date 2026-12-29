"""Open-Meteo: the weather forecast as it was two days before each hour.

One day before is not enough: at 8:00 today, the "one day before" forecast for
20:00 tomorrow does not exist yet. Using it in training would be data leakage.
"""

from datetime import UTC, date, datetime

from .web import get_json

URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
FIRST_DAY = date(2024, 2, 5)  # the archive has no values before this day
VARIABLES = ["temperature_2m", "wind_speed_10m", "cloud_cover"]
SITES = {
    "Dublin": (53.35, -6.26),
    "Cork": (51.90, -8.47),
    "Galway": (53.27, -9.05),
    "Letterkenny": (54.95, -7.73),
    "Tralee": (52.27, -9.70),
}


def fetch(site: str, first: date, last: date) -> list[tuple]:
    """Return (site, time, temperature, wind speed, cloud cover) for each hour."""
    latitude, longitude = SITES[site]
    columns = [f"{name}_previous_day2" for name in VARIABLES]
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(columns),
        "start_date": first.isoformat(),
        "end_date": last.isoformat(),
        "timezone": "UTC",
    }
    hourly = get_json(URL, params)["hourly"]
    rows = []
    for when, *values in zip(hourly["time"], *(hourly[c] for c in columns), strict=True):
        if any(v is not None for v in values):
            rows.append((site, datetime.fromisoformat(when).replace(tzinfo=UTC), *values))
    return rows
