"""What is known at 8:00 about each hour of the next day."""

import warnings

import holidays
import numpy as np
import pandas as pd

KNOWN_HOURS = 8  # measurements of today from 0:00 to 7:59 are already available
CALENDAR = ["hour", "weekday", "day_of_year", "holiday", "near_holiday", "christmas"]
WEATHER = ["temperature", "wind_speed", "wind_speed_max", "cloud_cover", "wind_before", "wind_after"]
FEATURES = {
    "demand_mw": [*CALENDAR, *WEATHER, "two_days_ago", "week_ago", "weeks_spread", "level", "this_morning"],
    "wind_mw": ["hour", "day_of_year", *WEATHER, "wind_cubed", "this_morning", "last_known"],
}


def read(path) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["hour_utc", "hour_local", "day_local"])
    df["hour"] = df["hour_local"].dt.hour
    return df


def by_day(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """One row per day, one column per local hour. The repeated hour of October is averaged."""
    table = df.pivot_table(index="day_local", columns="hour", values=column, dropna=False)
    return table.reindex(pd.date_range(table.index.min(), table.index.max() + pd.Timedelta(days=1)))


def lag(table: pd.DataFrame, days: int) -> pd.DataFrame:
    return table.shift(days)


def build(df: pd.DataFrame, target: str) -> pd.DataFrame:
    """One row per hour of the day to forecast. Nothing after 8:00 of the day before is used."""
    past = by_day(df, target)
    weeks = [lag(past, 7 * n) for n in (1, 2, 3, 4)]
    typical = pd.concat(weeks).groupby(level=0).mean()

    morning = past.loc[:, : KNOWN_HOURS - 1].shift(1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # hours with no data in the last four weeks
        spread = np.nanstd(np.stack([w.to_numpy() for w in weeks]), axis=0)
    parts = {
        "actual": past,
        "week_ago": weeks[0],
        "two_days_ago": lag(past, 2),
        "typical": typical,
        "weeks_spread": pd.DataFrame(spread, past.index, past.columns),
    }
    out = pd.concat({k: v.stack(future_stack=True) for k, v in parts.items()}, axis=1)
    out.index.names = ["day", "hour"]
    out = out.reset_index()

    daily = pd.DataFrame(index=past.index)
    # how far today's morning and the last week are from the usual, which follows growth and cold spells
    daily["this_morning"] = (morning - typical.loc[:, : KNOWN_HOURS - 1].shift(1)).mean(axis=1)
    daily["level"] = (past - typical).mean(axis=1).shift(2).rolling(7, min_periods=3).mean()
    daily["last_known"] = past[KNOWN_HOURS - 1].shift(1)
    out = out.merge(daily, left_on="day", right_index=True)

    weather = df[["day_local", "hour", *WEATHER[:4]]].groupby(["day_local", "hour"], as_index=False).mean()
    weather["wind_before"] = weather["wind_speed"].rolling(3).mean()
    weather["wind_after"] = weather["wind_speed"].shift(-2).rolling(3, min_periods=1).mean()
    out = out.merge(weather, left_on=["day", "hour"], right_on=["day_local", "hour"], how="left")
    out["wind_cubed"] = (out["wind_speed"] / 10) ** 3

    irish = holidays.Ireland(years=range(out["day"].dt.year.min() - 1, out["day"].dt.year.max() + 2))
    dates = out["day"].dt.date
    off = dates.map(lambda d: d in irish)
    nearby = {d + pd.Timedelta(days=k) for d in irish for k in (-1, 1)}
    out["holiday"] = off.astype(int)
    out["near_holiday"] = (~off & dates.isin(nearby)).astype(int)
    month_day = out["day"].dt.month * 100 + out["day"].dt.day
    out["christmas"] = ((month_day >= 1220) | (month_day <= 105)).astype(int)
    out["weekday"] = out["day"].dt.day_of_week
    out["day_of_year"] = out["day"].dt.day_of_year
    return out.drop(columns="day_local")
