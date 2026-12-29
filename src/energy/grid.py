"""EirGrid Smart Grid Dashboard: demand, wind, solar and CO2 every 15 minutes."""

from datetime import date, datetime

from .web import get_json

URL = "https://www.smartgriddashboard.com/api/chart/"
AREAS = "demandactual,windactual,windforecast,solaractual,co2intensity"
REQUIRED = ["SYSTEM_DEMAND", "WIND_ACTUAL"]  # a day without these is incomplete


def fetch(first: date, last: date) -> list[tuple]:
    """Return (field, local time, value) for the Republic of Ireland, without empty values."""
    params = {
        "region": "ROI",
        "chartType": "default",
        "dateRange": "day" if first == last else "month",
        "dateFrom": first.strftime("%d-%b-%Y"),
        "dateTo": last.strftime("%d-%b-%Y"),
        "areas": AREAS,
    }
    rows = {}
    for row in get_json(URL, params).get("Rows") or []:
        if row["Value"] is not None:
            when = datetime.strptime(row["EffectiveTime"], "%d-%b-%Y %H:%M:%S")
            # when the clock goes back one hour repeats; the last value stays
            rows[row["FieldName"], when] = row["Value"]
    return [(field, when, value) for (field, when), value in rows.items()]
