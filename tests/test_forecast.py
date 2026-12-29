import pandas as pd

from energy.export import merge
from energy.forecast import score

DAY = pd.Timestamp("2025-03-20")


def test_new_values_replace_old_ones_but_empty_values_do_not():
    old = [{"hour_utc": "1", "demand_mw": "10", "wind_mw": "5"}]
    new = [
        {"hour_utc": "2", "demand_mw": "9", "wind_mw": ""},
        {"hour_utc": "1", "demand_mw": "11", "wind_mw": ""},
    ]
    assert merge(old, new) == [
        {"hour_utc": "1", "demand_mw": "11", "wind_mw": "5"},
        {"hour_utc": "2", "demand_mw": "9", "wind_mw": ""},
    ]


def test_score_compares_with_reality_and_with_the_week_before():
    hours = pd.DataFrame({"hour": range(24)})
    df = pd.concat(
        [
            hours.assign(day_local=DAY - pd.Timedelta(days=7), demand_mw=80.0, wind_mw=0.0),
            hours.assign(day_local=DAY, demand_mw=100.0, wind_mw=0.0),
        ]
    )
    made = hours.assign(day=DAY, target="demand_mw", forecast=95.0, low=90.0, high=99.0)
    result = score(made, df).iloc[0]
    assert (result["mae"], result["week_ago_mae"], result["inside_band"]) == (5, 20, 0)


def test_a_day_that_is_not_over_is_not_scored():
    hours = pd.DataFrame({"hour": range(12)})
    df = hours.assign(day_local=DAY, demand_mw=100.0, wind_mw=0.0)
    made = hours.assign(day=DAY, target="demand_mw", forecast=95.0, low=90.0, high=99.0)
    assert score(made, df).empty
