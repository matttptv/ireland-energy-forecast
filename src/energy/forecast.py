"""Forecast tomorrow and score the forecasts already made.  Run: python -m energy.forecast

A saved forecast is never changed, even when a later run could do better.
"""

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from .features import FEATURES, KNOWN_HOURS, build, read
from .model import Forecaster, usable

ROOT = Path(__file__).resolve().parents[2]
HOURLY = ROOT / "data" / "energy_hourly.csv"
FORECASTS = ROOT / "data" / "forecasts.csv"
SCORES = ROOT / "data" / "scores.csv"
BACKTEST = ROOT / "reports" / "backtest.json"


def make(df: pd.DataFrame, day: pd.Timestamp, bands: dict) -> pd.DataFrame:
    """Forecast one day with a model trained on everything known at 8:00 of the day before."""
    parts = []
    for target in FEATURES:
        rows = build(df, target)
        future = usable(rows[rows["day"] == day])
        morning = df[(df["day_local"] == day - pd.Timedelta(days=1)) & (df["hour"] < KNOWN_HOURS)][target]
        if len(future) < 23 or morning.notna().sum() < 4:
            raise RuntimeError(f"not enough data to forecast {target} on {day:%Y-%m-%d}")
        past = rows[rows["day"] < day - pd.Timedelta(days=1)]
        value = Forecaster(target).fit(past).predict(future)
        low, high = bands[target]["band_80"]
        part = pd.DataFrame(
            {"day": day, "hour": future["hour"].to_numpy(), "target": target, "forecast": value}
        )
        parts.append(part.assign(low=(value + low).clip(0), high=value + high))
    return pd.concat(parts, ignore_index=True)


def score(forecasts: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    """Error of each complete day, next to the error of repeating the week before."""
    parts = []
    for target in FEATURES:
        actual = df.groupby(["day_local", "hour"])[target].mean().rename("actual")
        rows = forecasts[forecasts["target"] == target].join(actual, on=["day", "hour"])
        before = rows.assign(day=rows["day"] - pd.Timedelta(days=7))
        rows["week_ago"] = before[["day", "hour"]].join(actual, on=["day", "hour"])["actual"]
        rows = rows.dropna(subset=["actual"])
        rows["error"] = (rows["forecast"] - rows["actual"]).abs()
        rows["week_ago_error"] = (rows["week_ago"] - rows["actual"]).abs()
        rows["inside_band"] = rows["actual"].between(rows["low"], rows["high"]).astype(float)
        days = rows.groupby("day").agg(
            hours=("error", "size"),
            mae=("error", "mean"),
            week_ago_mae=("week_ago_error", "mean"),
            inside_band=("inside_band", "mean"),
        )
        parts.append(days[days["hours"] >= 20].reset_index().assign(target=target))
    numbers = ["mae", "week_ago_mae", "inside_band"]
    out = pd.concat(parts, ignore_index=True)
    out[numbers] = out[numbers].round(3)
    return out[["day", "target", "hours", *numbers]]


def main() -> None:
    df = read(HOURLY)
    saved = pd.read_csv(FORECASTS, parse_dates=["day"]) if FORECASTS.exists() else pd.DataFrame()
    tomorrow = pd.Timestamp(datetime.now(ZoneInfo("Europe/Dublin")).date() + timedelta(days=1))
    problem = None
    if len(saved) and (saved["day"] == tomorrow).any():
        print(f"{tomorrow:%Y-%m-%d} already has a forecast")
    else:
        try:
            new = make(df, tomorrow, json.loads(BACKTEST.read_text()))
            numbers = ["forecast", "low", "high"]
            new[numbers] = new[numbers].round(1)
            new["made_at"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%MZ")
            saved = pd.concat([saved, new], ignore_index=True)
            saved.to_csv(FORECASTS, index=False, date_format="%Y-%m-%d", lineterminator="\n")
            for target, rows in new.groupby("target"):
                print(f"{tomorrow:%Y-%m-%d} {target}: average {rows['forecast'].mean():.0f} MW")
        except RuntimeError as error:
            problem = str(error)
    if len(saved):
        scores = score(saved, df)
        scores.to_csv(SCORES, index=False, date_format="%Y-%m-%d", lineterminator="\n")
        print(f"{scores['day'].nunique()} days scored")
        if len(scores):
            print(scores.tail(4).to_string(index=False))
    if problem:
        sys.exit(f"No forecast today: {problem}")


if __name__ == "__main__":
    main()
