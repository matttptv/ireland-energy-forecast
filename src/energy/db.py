"""PostgreSQL connection and writes."""

import os
from datetime import date
from pathlib import Path

import psycopg

SCHEMA = Path(__file__).resolve().parents[2] / "sql" / "raw.sql"
DEFAULT_URL = "postgresql://energy:energy@localhost:5434/energy"


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_URL), connect_timeout=5, autocommit=True)


def create_tables(conn) -> None:
    conn.execute(SCHEMA.read_text(encoding="utf-8"))


def save_grid(conn, rows: list[tuple]) -> None:
    """Insert new values and update the ones EirGrid has corrected."""
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO raw_grid (field, local_time, value) VALUES (%s, %s, %s)
            ON CONFLICT (field, local_time) DO UPDATE SET value = excluded.value, loaded_at = now()
            WHERE raw_grid.value <> excluded.value""",
            rows,
        )


def save_weather(conn, rows: list[tuple]) -> None:
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO raw_weather (site, valid_time, temperature, wind_speed, cloud_cover)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (site, valid_time) DO UPDATE SET temperature = excluded.temperature,
                wind_speed = excluded.wind_speed, cloud_cover = excluded.cloud_cover, loaded_at = now()""",
            rows,
        )


def incomplete_days(conn, first: date, last: date, fields: list[str]) -> list[date]:
    """Days with under 90 values. A full day has 96, or 92 when the clock changes."""
    rows = conn.execute(
        """SELECT d::date FROM generate_series(%s::date, %s::date, interval '1 day') d
        CROSS JOIN unnest(%s::text[]) f
        LEFT JOIN raw_grid g ON g.field = f AND g.local_time >= d AND g.local_time < d + interval '1 day'
        GROUP BY d, f HAVING count(g.value) < 90 ORDER BY d""",
        (first, last, fields),
    )
    return sorted({r[0] for r in rows})


def log_run(conn, source: str, first: date, last: date, rows: int, problems: list[str]) -> None:
    conn.execute(
        """INSERT INTO load_runs (source, first_day, last_day, rows_loaded, problems)
        VALUES (%s, %s, %s, %s, %s)""",
        (source, first, last, rows, "; ".join(problems) or None),
    )
