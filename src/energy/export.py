"""Add the hourly table to data/energy_hourly.csv.  Run after dbt: python -m energy.export

The file keeps the full history, so the daily run only needs to load the last weeks.
A value already in the file is replaced by a newer one, but never by an empty one.
"""

import csv
import io
from pathlib import Path

from . import db

FILE = Path(__file__).resolve().parents[2] / "data" / "energy_hourly.csv"
KEY = "hour_utc"


def merge(old: list[dict], new: list[dict]) -> list[dict]:
    rows = {row[KEY]: row for row in old}
    for row in new:
        before = rows.get(row[KEY], {})
        rows[row[KEY]] = {name: value or before.get(name, "") for name, value in row.items()}
    return [rows[key] for key in sorted(rows)]


def read_table() -> list[dict]:
    query = "COPY (SELECT * FROM analytics.energy_hourly) TO STDOUT WITH CSV HEADER"
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("SET timezone TO 'UTC'")
        with cur.copy(query) as copy:
            text = b"".join(copy).decode()
    return list(csv.DictReader(io.StringIO(text)))


def main() -> None:
    old = []
    if FILE.exists():
        with FILE.open(encoding="utf-8", newline="") as file:
            old = list(csv.DictReader(file))
    rows = merge(old, read_table())
    FILE.parent.mkdir(exist_ok=True)
    with FILE.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows) - len(old)} new hours, {len(rows)} in total, until {rows[-1][KEY]}")


if __name__ == "__main__":
    main()
