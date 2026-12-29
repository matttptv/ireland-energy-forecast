"""Repeat the past: every month the model is trained again and forecasts the days that follow.

Run:  python -m energy.backtest

Choices were made on the validation period. The test period was only scored at the end.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .features import FEATURES, build, read
from .model import Forecaster, usable

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "energy_hourly.csv"
FIRST_TRAINING_DAY = pd.Timestamp("2024-03-04")  # four weeks after the first weather forecast
PERIODS = {"validation": ("2025-07-01", "2026-06-30"), "test": ("2026-07-01", "2026-12-28")}


def run(rows: pd.DataFrame, target: str, first: str, last: str) -> pd.DataFrame:
    rows = usable(rows[rows["day"] >= FIRST_TRAINING_DAY])
    parts = []
    for month in pd.date_range(first, last, freq="MS"):
        # the forecast for the 1st is made at 8:00 of the day before, so training stops two days before
        past = rows[rows["day"] < month - pd.Timedelta(days=1)]
        end = min(month + pd.offsets.MonthEnd(), pd.Timestamp(last))
        future = rows[rows["day"].between(month, end)].dropna(subset=["actual"])
        parts.append(future.assign(forecast=Forecaster(target).fit(past).predict(future)))
    return pd.concat(parts, ignore_index=True)


def error(forecast: pd.Series, actual: pd.Series) -> dict:
    both = pd.concat([forecast, actual], axis=1).dropna()
    gap = both.iloc[:, 0] - both.iloc[:, 1]
    return {
        "mae": round(float(gap.abs().mean()), 1),
        "rmse": round(float(np.sqrt((gap**2).mean())), 1),
        "bias": round(float(gap.mean()), 1),
        "mae_pct_of_average": round(float(100 * gap.abs().mean() / both.iloc[:, 1].mean()), 1),
        "hours": len(both),
    }


def add_eirgrid(result: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    """EirGrid's own wind forecast, as published and without its average error of the last 28 days."""
    theirs = df.groupby(["day_local", "hour"], as_index=False)[["wind_eirgrid_forecast_mw", "wind_mw"]].mean()
    gap = (theirs["wind_eirgrid_forecast_mw"] - theirs["wind_mw"]).groupby(theirs["day_local"]).mean()
    usual = gap.rolling(28, min_periods=7).mean().shift(2)
    theirs["eirgrid"] = theirs["wind_eirgrid_forecast_mw"]
    theirs["eirgrid_adjusted"] = theirs["eirgrid"] - theirs["day_local"].map(usual)
    columns = ["day_local", "hour", "eirgrid", "eirgrid_adjusted"]
    return result.merge(theirs[columns], left_on=["day", "hour"], right_on=["day_local", "hour"], how="left")


def main() -> None:
    df = read(DATA)
    report, saved = {}, []
    for target in FEATURES:
        rows, report[target], band = build(df, target), {}, None
        for period, (first, last) in PERIODS.items():
            result = run(rows, target, first, last)
            others = ["week_ago", "typical"]
            if target == "wind_mw":
                result = add_eirgrid(result, df)
                others = ["week_ago", "eirgrid", "eirgrid_adjusted"]
            scores = {name: error(result[name], result["actual"]) for name in ("forecast", *others)}
            gap = result["actual"] - result["forecast"]
            if band is None:
                band = [float(v) for v in gap.quantile([0.1, 0.9])]  # 80% of the validation errors
            scores["share_inside_80_band"] = round(float(gap.between(*band).mean()), 3)
            report[target][period] = scores
            saved.append(result.assign(target=target, period=period))
            print(f"\n{target}, {period}, {first} to {last}")
            print(pd.DataFrame({k: v for k, v in scores.items() if isinstance(v, dict)}).T.to_string())
            print(f"inside the 80% band: {scores['share_inside_80_band']:.1%}")
        report[target]["band_80"] = [round(v, 1) for v in band]

    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "backtest.json").write_text(json.dumps(report, indent=2))
    columns = ["target", "period", "day", "hour", "actual", "forecast", "week_ago", "eirgrid"]
    pd.concat(saved)[columns].to_csv(ROOT / "data" / "backtest.csv", index=False, float_format="%.1f")


if __name__ == "__main__":
    main()
