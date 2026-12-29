"""The forecast model: the average of a linear model and gradient boosting."""

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

from .features import FEATURES

HALF_LIFE = 365  # a day one year ago counts half as much as yesterday


def boosting() -> LGBMRegressor:
    return LGBMRegressor(
        objective="l1",
        n_estimators=400,
        learning_rate=0.04,
        num_leaves=31,
        min_child_samples=40,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_lambda=5,
        random_state=0,
        n_jobs=4,
        verbose=-1,
    )


def linear():
    return make_pipeline(SimpleImputer(), SplineTransformer(5), StandardScaler(), Ridge(30))


class Forecaster:
    """For demand it learns the difference from a typical week, because trees cannot follow growth."""

    def __init__(self, target: str):
        self.target = target
        self.features = FEATURES[target]
        self.boosting, self.linear = boosting(), linear()

    def base(self, rows: pd.DataFrame):
        return rows["typical"] if self.target == "demand_mw" else 0.0

    def fit(self, rows: pd.DataFrame) -> "Forecaster":
        rows = usable(rows).dropna(subset=["actual"])
        weight = 0.5 ** ((rows["day"].max() - rows["day"]).dt.days / HALF_LIFE)
        y = rows["actual"] - self.base(rows)
        self.boosting.fit(rows[self.features], y, sample_weight=weight)
        self.linear.fit(rows[self.features], y, ridge__sample_weight=weight)
        return self

    def predict(self, rows: pd.DataFrame) -> np.ndarray:
        x = rows[self.features]
        value = (self.boosting.predict(x) + self.linear.predict(x)) / 2 + self.base(rows)
        return np.clip(np.asarray(value), 0, None)


def usable(rows: pd.DataFrame) -> pd.DataFrame:
    """Rows with weather and at least one of the last four weeks."""
    return rows.dropna(subset=["temperature", "typical"])
