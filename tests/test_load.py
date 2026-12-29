"""Sources are replaced by a fake with the same behaviour. The database tests need PostgreSQL."""

from datetime import date, datetime, timedelta

import psycopg
import pytest

from energy import db, grid, load, weather, web

TODAY = date(2024, 3, 5)


class FakeSources:
    """Like EirGrid, a month request leaves out the first day."""

    def __init__(self):
        self.calls, self.hidden, self.demand = [], set(), 4000

    def __call__(self, url, params):
        self.calls.append(params)
        if url == weather.URL:
            first, last = (date.fromisoformat(params[k]) for k in ("start_date", "end_date"))
            hours = [
                datetime.combine(first, datetime.min.time()) + timedelta(hours=h)
                for h in range(((last - first).days + 1) * 24)
            ]
            names = params["hourly"].split(",")
            return {
                "hourly": {
                    "time": [h.isoformat(timespec="minutes") for h in hours],
                    **{n: [1.0] * len(hours) for n in names},
                }
            }
        first, last = (datetime.strptime(params[k], "%d-%b-%Y") for k in ("dateFrom", "dateTo"))
        if params["dateRange"] == "month":
            first += timedelta(days=1)
        rows = []
        for q in range(((last - first).days + 1) * 96):
            when = first + timedelta(minutes=15 * q)
            for field, value in (
                ("SYSTEM_DEMAND", self.demand),
                ("WIND_ACTUAL", 900),
                ("SOLAR_ACTUAL", None),
            ):
                if when.date() not in self.hidden:
                    rows.append(
                        {
                            "EffectiveTime": when.strftime("%d-%b-%Y %H:%M:%S"),
                            "FieldName": field,
                            "Region": "ROI",
                            "Value": value,
                        }
                    )
        return {"Rows": rows}


@pytest.fixture
def source(monkeypatch):
    fake = FakeSources()
    monkeypatch.setattr(grid, "get_json", fake)
    monkeypatch.setattr(weather, "get_json", fake)
    monkeypatch.setattr(load, "PAUSE", 0)
    return fake


@pytest.fixture
def conn():
    try:
        connection = db.connect()
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running")
    connection.execute(
        "DROP SCHEMA IF EXISTS energy_test CASCADE; CREATE SCHEMA energy_test; SET search_path TO energy_test"
    )
    db.create_tables(connection)
    yield connection
    connection.execute("DROP SCHEMA energy_test CASCADE")
    connection.close()


def test_empty_values_are_not_saved(source):
    assert {r[0] for r in grid.fetch(TODAY, TODAY)} == {"SYSTEM_DEMAND", "WIND_ACTUAL"}


def test_weather_never_uses_a_forecast_from_the_day_before(source):
    weather.fetch("Dublin", TODAY, TODAY)
    assert all(name.endswith("_previous_day2") for name in source.calls[0]["hourly"].split(","))


def test_a_busy_server_is_asked_again(monkeypatch):
    class Answer:
        def __init__(self, status):
            self.status_code = status

        def json(self):
            return {"Rows": []}

    answers = [Answer(503), Answer(429), Answer(200)]
    monkeypatch.setattr(web.requests, "get", lambda *a, **k: answers.pop(0))
    monkeypatch.setattr(web.time, "sleep", lambda s: None)
    assert web.get_json("http://x", {}) == {"Rows": []}


def test_a_refused_request_is_not_repeated(monkeypatch):
    class Refused:
        status_code, text = 400, "bad date"

    monkeypatch.setattr(web.requests, "get", lambda *a, **k: Refused())
    with pytest.raises(RuntimeError, match="bad date"):
        web.get_json("http://x", {})


def test_every_day_is_loaded(source, conn):
    assert load.load_grid(conn, date(2024, 1, 1), TODAY) == []
    days = conn.execute("SELECT count(DISTINCT local_time::date) FROM raw_grid").fetchone()[0]
    assert days >= 65


def test_second_run_only_asks_for_recent_days(source, conn):
    load.load_grid(conn, date(2024, 1, 1), TODAY)
    source.calls.clear()
    load.load_grid(conn, date(2024, 1, 1), TODAY)
    assert len(source.calls) == 3


def test_missing_day_is_reported_and_not_invented(source, conn):
    source.hidden = {date(2024, 2, 10)}
    assert load.load_grid(conn, date(2024, 1, 1), TODAY) == ["1 incomplete days, the last one is 2024-02-10"]
    assert (
        conn.execute("SELECT count(*) FROM raw_grid WHERE local_time::date = '2024-02-10'").fetchone()[0] == 0
    )


def test_corrected_values_replace_old_ones(source, conn):
    load.load_grid(conn, date(2024, 3, 1), TODAY)
    source.demand = 4100
    load.load_grid(conn, date(2024, 3, 1), TODAY)
    query = """SELECT DISTINCT value FROM raw_grid
        WHERE field = 'SYSTEM_DEMAND' AND local_time::date = '2024-03-04'"""
    assert conn.execute(query).fetchall() == [(4100,)]


def test_weather_goes_until_tomorrow(source, conn):
    assert load.load_weather(conn, date(2024, 1, 1), TODAY) == []
    last = conn.execute("SELECT max(valid_time AT TIME ZONE 'UTC')::date FROM raw_weather").fetchone()[0]
    assert last == TODAY + timedelta(days=1)
