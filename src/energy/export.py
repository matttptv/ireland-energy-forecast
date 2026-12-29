"""Save the hourly table to a file, so it can be used without the database.  Run: python -m energy.export"""

from pathlib import Path

from . import db

FILE = Path(__file__).resolve().parents[2] / "data" / "energy_hourly.csv"


def main() -> None:
    FILE.parent.mkdir(exist_ok=True)
    query = "COPY (SELECT * FROM analytics.energy_hourly ORDER BY hour_utc) TO STDOUT WITH CSV HEADER"
    with db.connect() as conn, conn.cursor() as cur, FILE.open("wb") as file:
        cur.execute("SET timezone TO 'UTC'")
        with cur.copy(query) as copy:
            for chunk in copy:
                file.write(chunk)
    print(f"{FILE} ({FILE.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
