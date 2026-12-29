"""Bring the database up to date. It is safe to run again: only missing or recent days are requested.

Run:  python -m energy.load                       everything missing since January 2024
      python -m energy.load --days 45             only the last days, used by the daily run
"""

import argparse
import logging
import sys
import time
from datetime import date, datetime, timedelta
from itertools import groupby
from zoneinfo import ZoneInfo

import psycopg

from . import db, grid, weather

log = logging.getLogger(__name__)
DAY = timedelta(days=1)
PAUSE = 2  # seconds between requests, EirGrid limits clients that ask too fast


def load_grid(conn, first: date, today: date) -> list[str]:
    """Months with many gaps are requested at once, other gaps one day at a time."""
    yesterday = today - DAY
    total, problems = 0, []

    def request(start: date, end: date) -> None:
        nonlocal total
        try:
            rows = grid.fetch(start, end)
            db.save_grid(conn, rows)
            total += len(rows)
            log.info("EirGrid %s to %s: %s values", start, end, len(rows))
        except RuntimeError as error:
            problems.append(str(error))
            log.error("%s", error)
        time.sleep(PAUSE)

    missing = db.incomplete_days(conn, first, yesterday, grid.REQUIRED)
    for _, days in groupby(missing, key=lambda d: (d.year, d.month)):
        days = list(days)
        if len(days) > 3:
            # a month request leaves out its first day, so it starts one day before
            request(days[0] - DAY, days[-1])
    recent = {today - 2 * DAY, yesterday, today}  # recent values are provisional
    for day in sorted(recent | set(db.incomplete_days(conn, first, yesterday, grid.REQUIRED))):
        if day >= first:
            request(day, day)

    gaps = db.incomplete_days(conn, first, yesterday, grid.REQUIRED)
    if gaps:
        problems.append(f"{len(gaps)} incomplete days, the last one is {gaps[-1]}")
    db.log_run(conn, "eirgrid", first, today, total, problems)
    return problems


def load_weather(conn, first: date, today: date) -> list[str]:
    tomorrow = today + DAY
    total, problems = 0, []
    for site in weather.SITES:
        saved = conn.execute(
            "SELECT max(valid_time)::date FROM raw_weather WHERE site = %s", (site,)
        ).fetchone()
        start = max(first, weather.FIRST_DAY)
        if (
            saved[0]
            and conn.execute(
                "SELECT min(valid_time)::date <= %s FROM raw_weather WHERE site = %s", (start, site)
            ).fetchone()[0]
        ):
            start = max(start, min(saved[0], today) - 2 * DAY)
        try:
            rows = weather.fetch(site, start, tomorrow)
            db.save_weather(conn, rows)
            total += len(rows)
            log.info("Open-Meteo %s from %s: %s hours", site, start, len(rows))
        except RuntimeError as error:
            problems.append(str(error))
            log.error("%s", error)
        time.sleep(PAUSE)
    db.log_run(conn, "open-meteo", first, tomorrow, total, problems)
    return problems


def summary(conn) -> None:
    print(f"\n{'':16}{'values':>9}  {'first':<12}{'last':<18}")
    query = """SELECT field, count(*), min(local_time)::date, to_char(max(local_time), 'YYYY-MM-DD HH24:MI')
        FROM raw_grid GROUP BY field
        UNION ALL
        SELECT 'weather', count(*), min(valid_time)::date, to_char(max(valid_time), 'YYYY-MM-DD HH24:MI')
        FROM raw_weather ORDER BY 1"""
    for name, count, first, last in conn.execute(query):
        print(f"{name:16}{count:9,}  {first!s:<12}{last}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, help="only the last days (default: since January 2024)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    try:
        conn = db.connect()
    except psycopg.OperationalError as error:
        sys.exit(
            f"Could not reach the database. Is Docker running? Try: docker compose up -d --wait\n\n{error}"
        )
    today = datetime.now(ZoneInfo("Europe/Dublin")).date()
    first = today - args.days * DAY if args.days else date(2024, 1, 1)
    with conn:
        db.create_tables(conn)
        problems = load_grid(conn, first, today) + load_weather(conn, first, today)
        summary(conn)
        empty = conn.execute("SELECT count(*) = 0 FROM raw_grid").fetchone()[0]
    print("\nProblems:\n- " + "\n- ".join(problems) if problems else "\nNo gaps.")
    if empty:
        sys.exit("Nothing was loaded.")


if __name__ == "__main__":
    main()
