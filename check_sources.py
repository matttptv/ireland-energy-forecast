"""Ask each source for one day, without a database.  Run: python check_sources.py"""

from datetime import date, timedelta

from energy import grid, weather

if __name__ == "__main__":
    day = date.today() - timedelta(days=1)
    rows = grid.fetch(day, day)
    for field in sorted({r[0] for r in rows}):
        values = [r[2] for r in rows if r[0] == field]
        print(f"{field:14} {len(values):3} values, from {min(values)} to {max(values)}")
    print(f"Dublin weather {len(weather.fetch('Dublin', day, day)):3} hours")
