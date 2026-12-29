import numpy as np
import pandas as pd
import pytest

from energy.features import FEATURES, build
from energy.model import Forecaster

DAY = pd.Timestamp("2025-03-20")


@pytest.fixture
def table():
    utc = pd.date_range("2025-01-01", "2025-03-21 23:00", freq="h", tz="UTC")
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"hour_utc": utc, "hour_local": utc.tz_localize(None)})
    df["day_local"], df["hour"] = df["hour_local"].dt.normalize(), df["hour_local"].dt.hour
    for column in ["demand_mw", "wind_mw", "temperature", "wind_speed", "wind_speed_max", "cloud_cover"]:
        df[column] = rng.uniform(10, 100, len(df))
    return df


@pytest.mark.parametrize("target", FEATURES)
def test_nothing_after_eight_of_the_day_before_is_used(table, target):
    changed = table.copy()
    changed.loc[changed["hour_local"] >= DAY - pd.Timedelta(hours=16), ["demand_mw", "wind_mw"]] *= 50
    before, after = (build(t, target).query("day == @DAY")[FEATURES[target]] for t in (table, changed))
    pd.testing.assert_frame_equal(before, after)


def test_the_morning_of_the_day_before_is_used(table):
    changed = table.copy()
    changed.loc[changed["hour_local"] == DAY - pd.Timedelta(hours=17), "wind_mw"] = 5
    assert (build(changed, "wind_mw").query("day == @DAY")["last_known"] == 5).all()


def test_the_day_after_the_data_can_be_forecast(table):
    rows = build(table, "demand_mw")
    tomorrow = rows[rows["day"] == rows["day"].max()]
    assert len(tomorrow) == 24 and tomorrow["typical"].notna().all()


def test_forecast_is_never_negative(table):
    rows = build(table, "wind_mw")
    assert (Forecaster("wind_mw").fit(rows).predict(rows.dropna(subset=["temperature"])) >= 0).all()
