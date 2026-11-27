"""Simple predictors for the segment cost, used as baselines.

Target (our own design, documented): charge_As, the current of both motors added
up over one 10 s segment (a stand-in for effort, not measured battery energy). Every model below is fitted on the training part only and scored
on the validation part. The test part is never used here.

Models, from simplest to most flexible:
  mean        always predicts the training average (the "do nothing" baseline)
  distance    charge = a + b x distance (the challenge's distance-based reference)
  linear      linear regression on terrain + distance + speed + turning + reversing
  forest      random forest on the same inputs (non-linear; random, so run per seed)
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

TARGET = "charge_As"
NUMERIC = ["distance_m", "mean_speed_mps", "mean_turn_mps", "reverse_frac"]
CATEGORICAL = ["terrain"]


def _prep() -> ColumnTransformer:
    """Turn terrain into 0/1 columns and rescale the numbers.

    Both steps learn their settings (the terrain list, each column's mean and
    spread) from whatever data `fit` is called with, which is the training
    part only, so nothing about validation or test leaks into the model.
    """
    return ColumnTransformer([
        ("terrain", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
        ("numbers", StandardScaler(), NUMERIC),
    ])


def make_models(seed: int) -> dict:
    """Fresh, unfitted models. `seed` only affects the random forest."""
    return {
        "mean": make_pipeline(_prep(), DummyRegressor(strategy="mean")),
        "distance": make_pipeline(
            ColumnTransformer([("d", "passthrough", ["distance_m"])]), LinearRegression()),
        "linear": make_pipeline(_prep(), LinearRegression()),
        "forest": make_pipeline(_prep(), RandomForestRegressor(
            n_estimators=300, min_samples_leaf=3, random_state=seed, n_jobs=-1)),
    }


def errors(y_true: pd.Series, y_pred: np.ndarray) -> dict:
    """MAE: average size of the miss. RMSE: like MAE but punishes big misses more."""
    diff = np.asarray(y_pred) - np.asarray(y_true)
    return {"n": len(diff),
            "MAE": float(np.mean(np.abs(diff))),
            "RMSE": float(np.sqrt(np.mean(diff ** 2)))}
