"""Candidates for the FINAL cost predictor, and the rule that chooses among them.

The rule is pre-registered in configs/predictor_selection.yaml. Every eligible
candidate uses only what a graph edge offers before the trip: terrain and
distance. The target is charge_As of one 10 s segment (our cost proxy, not
energy).

Every model here has the same two methods as a scikit-learn model:
    model.fit(table, target)   learn from rows of the segment table
    model.predict(table)       one predicted charge per row
"table" is a pandas DataFrame with at least the columns terrain and distance_m.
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

from qff.baselines import TARGET, errors, make_models
from qff.scenarios import TERRAINS
from qff.splits import load_dev_segments

SUBSETS = ("moving", "all")


# ------------------------------------------------------------------ candidates
class TerrainMean:
    """Predict the training mean charge of the segment's terrain. Ignores distance."""

    def fit(self, table: pd.DataFrame, target: pd.Series) -> "TerrainMean":
        # groupby: split the targets by terrain, then average each group
        self.means = target.groupby(table["terrain"]).mean().to_dict()
        return self

    def predict(self, table: pd.DataFrame) -> np.ndarray:
        # self.means[t] raises an error for a terrain never seen in training,
        # which is what we want: no silent guess
        return np.array([self.means[t] for t in table["terrain"]])


class TerrainRate:
    """Median charge per metre of the terrain, times the distance (the interim rule).

    A median is the middle value, so a few turning-heavy segments with very large
    charge per metre do not pull it up. Needs moving segments only.
    """

    def fit(self, table: pd.DataFrame, target: pd.Series) -> "TerrainRate":
        if (table["distance_m"] <= 0).any():
            raise ValueError("charge per metre needs a distance above 0 in every training row")
        per_metre = target / table["distance_m"]
        self.rates = per_metre.groupby(table["terrain"]).median().to_dict()
        return self

    def predict(self, table: pd.DataFrame) -> np.ndarray:
        rate = np.array([self.rates[t] for t in table["terrain"]])
        return rate * table["distance_m"].to_numpy()


class TerrainLinear:
    """Linear regression on terrain and distance, written out column by column.

    own_slopes=False   charge = a[terrain] + b x distance          (one shared b)
    own_slopes=True    charge = a[terrain] + b[terrain] x distance

    The input columns are built by hand: one 0/1 column per terrain ("is this row
    snow?"), whose learned weight is that terrain's intercept a. For own slopes
    there are five more columns holding 0/1 times distance, so each terrain
    learns its own b. fit_intercept=False because the five 0/1 columns already
    provide the intercepts.
    """

    def __init__(self, own_slopes: bool):
        self.own_slopes = own_slopes
        self.model = LinearRegression(fit_intercept=False)

    def _columns(self, table: pd.DataFrame) -> np.ndarray:
        unknown = set(table["terrain"]) - set(TERRAINS)
        if unknown:
            raise ValueError(f"unknown terrain: {', '.join(sorted(unknown))}")
        is_terrain = np.column_stack([(table["terrain"] == t).to_numpy(float) for t in TERRAINS])
        distance = table["distance_m"].to_numpy(float)[:, None]  # [:, None] = one column
        slopes = is_terrain * distance if self.own_slopes else distance
        return np.hstack([is_terrain, slopes])                   # side by side

    def fit(self, table: pd.DataFrame, target: pd.Series) -> "TerrainLinear":
        # A terrain with no training row would silently get intercept 0.
        missing = sorted(set(TERRAINS) - set(table["terrain"]))
        if missing:
            raise ValueError(f"no training rows for: {', '.join(missing)}")
        self.model.fit(self._columns(table), target)
        return self

    def predict(self, table: pd.DataFrame) -> np.ndarray:
        return self.model.predict(self._columns(table))


def make_candidate(spec: dict, seed: int):
    """A fresh, unfitted model for one entry of the yaml's candidate list."""
    name = spec["name"]
    if name == "mean":
        return DummyRegressor(strategy="mean")
    if name == "distance":
        return make_pipeline(
            ColumnTransformer([("d", "passthrough", ["distance_m"])]), LinearRegression())
    if name == "terrain_mean":
        return TerrainMean()
    if name == "terrain_rate":
        return TerrainRate()
    if name == "linear_td":
        return TerrainLinear(own_slopes=False)
    if name == "linear_txd":
        return TerrainLinear(own_slopes=True)
    if name == "forest_td":
        # same preprocessing as the forest baseline, with fewer input columns
        prepare = ColumnTransformer([
            ("terrain", OneHotEncoder(handle_unknown="ignore"), ["terrain"]),
            ("numbers", StandardScaler(), ["distance_m"]),
        ])
        return make_pipeline(prepare, RandomForestRegressor(
            **spec["settings"], random_state=seed, n_jobs=-1))
    raise ValueError(f"unknown candidate: {name}")


# ------------------------------------------------------------------ edge cost
def edge_rate_per_m(model, terrain: str, speed_mps: float, window_s: float) -> float:
    """Predicted cost per metre of driving on `terrain` at the planned speed.

    One window at speed v covers v x window metres. The model predicts the charge
    of that window; dividing by its length gives a rate. An edge then costs
    rate x length. The result is returned as it is, even if it is 0 or negative:
    the eligibility rule judges it, nothing is clipped.
    """
    if speed_mps <= 0 or window_s <= 0:
        raise ValueError("speed and window must be above 0")
    distance = speed_mps * window_s
    one_window = pd.DataFrame({"terrain": [terrain], "distance_m": [distance]})
    return float(model.predict(one_window)[0]) / distance


# ------------------------------------------------------------------ scoring
def _error_rows(name: str, role: str, seed: int, val: pd.DataFrame, pred: np.ndarray) -> list:
    """MAE and RMSE on moving and on all validation segments, overall and by terrain."""
    scored = val.assign(prediction=pred)
    rows = []
    for subset in SUBSETS:
        part = scored[scored["moving"]] if subset == "moving" else scored
        groups = [("ALL", part)] + list(part.groupby("terrain"))
        for terrain, group in groups:
            rows.append({"model": name, "role": role, "seed": seed, "subset": subset,
                         "terrain": terrain, **errors(group[TARGET], group["prediction"])})
    return rows


def score_all(segments_path, config: dict, seeds: list[int], speed_mps: float,
              window_s: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit every model on training rows, score it on validation rows.

    The segment table is read through load_dev_segments, which drops the test
    rows before anything else happens. Returns (error table, edge rate table).
    Edge rates exist only for the eligible candidates: the reference models need
    measured speed and turning, which an edge does not have.
    """
    seg = load_dev_segments(segments_path)  # never contains test rows
    train, val = seg[seg["split"] == "train"], seg[seg["split"] == "val"]

    def fit_rows(kind: str) -> pd.DataFrame:
        if kind == "moving":
            return train[train["moving"]]
        if kind == "all":
            return train
        raise ValueError(f"unknown fit_rows: {kind}")

    error_rows, rate_rows = [], []
    reference = config["reference_only"]
    for seed in seeds:
        for spec in config["candidates"]:
            rows = fit_rows(spec["fit_rows"])
            model = make_candidate(spec, seed).fit(rows, rows[TARGET])
            error_rows += _error_rows(spec["name"], "eligible candidate", seed, val,
                                      model.predict(val))
            rate_rows += [{"model": spec["name"], "seed": seed, "terrain": terrain,
                           "rate_As_per_m": edge_rate_per_m(model, terrain, speed_mps, window_s)}
                          for terrain in TERRAINS]
        rows = fit_rows(reference["fit_rows"])
        baselines = make_models(seed)
        for name in reference["models"]:
            model = baselines[name].fit(rows, rows[TARGET])
            error_rows += _error_rows(name, reference["label"], seed, val, model.predict(val))
    return pd.DataFrame(error_rows), pd.DataFrame(rate_rows)


# ------------------------------------------------------------------ choice rule
def summarize_candidates(error_table: pd.DataFrame, rate_table: pd.DataFrame,
                         primary_subset: str = "moving") -> pd.DataFrame:
    """One row per model: primary MAE (mean and std over seeds) and eligibility.

    A model is eligible only if EVERY edge rate, for every terrain and seed, is
    above 0. Reference models have no rates and are never eligible.
    """
    overall = error_table[error_table["terrain"] == "ALL"]
    rows = []
    for name, own in overall.groupby("model", sort=False):  # keep the given order
        primary = own[own["subset"] == primary_subset]["MAE"]
        everything = own[own["subset"] == "all"]
        moving = own[own["subset"] == "moving"]
        rates = rate_table[rate_table["model"] == name]["rate_As_per_m"]
        rows.append({
            "model": name, "role": own["role"].iloc[0],
            "primary_MAE_mean": primary.mean(), "primary_MAE_std": primary.std(),
            "moving_n": int(moving["n"].iloc[0]), "moving_RMSE_mean": moving["RMSE"].mean(),
            "all_n": int(everything["n"].iloc[0]), "all_MAE_mean": everything["MAE"].mean(),
            "all_MAE_std": everything["MAE"].std(), "all_RMSE_mean": everything["RMSE"].mean(),
            # "> 0" is False for 0, negatives and missing values alike
            "eligible": bool(len(rates) > 0 and (rates > 0).all()),
        })
    return pd.DataFrame(rows)


def choose(summary: pd.DataFrame, order: list[str], tolerance: float) -> dict:
    """Apply the pre-registered rule to a table with model, primary_MAE_mean, eligible.

    1. drop ineligible models;
    2. best = lowest primary MAE among the rest;
    3. keep those with MAE <= (1 + tolerance) x best;
    4. take the one that comes first in `order` (simplest first).
    """
    allowed = summary[summary["eligible"] & summary["model"].isin(order)]
    if allowed.empty:
        raise ValueError("no candidate is eligible, so the rule picks nothing")
    if allowed["primary_MAE_mean"].isna().any():
        raise ValueError("an eligible candidate has no primary MAE")
    best = float(allowed["primary_MAE_mean"].min())
    limit = (1 + tolerance) * best
    within = set(allowed[allowed["primary_MAE_mean"] <= limit]["model"])
    in_order = [name for name in order if name in within]
    return {"chosen": in_order[0], "best_MAE": best, "limit_MAE": limit,
            "best_model": allowed.loc[allowed["primary_MAE_mean"].idxmin(), "model"],
            "within_tolerance": in_order}


def distance_range(segments_path, speed_mps: float, window_s: float) -> pd.DataFrame:
    """Where does the planning distance sit among the distances seen in training?

    Percentiles of distance_m over MOVING TRAINING segments, per terrain. If
    v x window lies outside the 5th to 95th percentile, the model is asked about
    a distance it has rarely or never seen: that is flagged as extrapolation.
    """
    seg = load_dev_segments(segments_path)
    train = seg[(seg["split"] == "train") & seg["moving"]]
    asked = speed_mps * window_s
    rows = []
    for terrain in TERRAINS:
        distances = train[train["terrain"] == terrain]["distance_m"]
        p5, p50, p95 = distances.quantile([0.05, 0.5, 0.95])
        rows.append({"terrain": terrain, "moving_train_segments": len(distances),
                     "p5_m": p5, "p50_m": p50, "p95_m": p95, "planning_distance_m": asked,
                     "share_of_training_below_planning_distance": (distances < asked).mean(),
                     "extrapolation": bool(asked < p5 or asked > p95)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ diagnostics
# Added AFTER seeing the validation scores. They describe weaknesses of the chosen
# model for the report and play no part in any choice.
NEAR_M = (2.0, 3.0)  # "near the planning distance": segments between 2 and 3 m


def distance_diagnostics(segments_path) -> pd.DataFrame:
    """What the MOVING TRAINING data holds per terrain, around the planning distance."""
    seg = load_dev_segments(segments_path)
    train = seg[(seg["split"] == "train") & seg["moving"]]
    rows = []
    for terrain in TERRAINS:
        own = train[train["terrain"] == terrain]
        near = own[own["distance_m"].between(*NEAR_M)]
        rows.append({
            "terrain": terrain, "moving_train_segments": len(own),
            "moving_train_recordings": own["recording_id"].nunique(),
            "near_from_m": NEAR_M[0], "near_to_m": NEAR_M[1],
            "near_segments": len(near), "near_recordings": near["recording_id"].nunique(),
            "max_distance_m": own["distance_m"].max(),
            # correlation: -1 = charge falls steadily with distance, 0 = no straight trend
            "correlation_distance_charge": own["distance_m"].corr(own["charge_As"]),
        })
    return pd.DataFrame(rows)


def distance_sensitivity(segments_path, spec: dict, seeds: list[int], distances_m: list[float],
                         window_s: float) -> pd.DataFrame:
    """The candidate's edge rate (mean over seeds) if the planning distance changed."""
    seg = load_dev_segments(segments_path)
    train = seg[(seg["split"] == "train") & seg["moving"]]
    models = [make_candidate(spec, seed).fit(train, train[TARGET]) for seed in seeds]
    rows = []
    for distance in distances_m:
        speed = distance / window_s
        for terrain in TERRAINS:
            rates = [edge_rate_per_m(m, terrain, speed, window_s) for m in models]
            rows.append({"model": spec["name"], "distance_m": distance, "speed_mps": speed,
                         "terrain": terrain, "rate_As_per_m": float(np.mean(rates))})
    return pd.DataFrame(rows)


def signed_errors(segments_path, specs: list[dict], seeds: list[int]) -> pd.DataFrame:
    """Does a model predict too LOW or too HIGH on moving VALIDATION segments?

    MAE ignores the direction of an error. Here error = predicted - measured, so a
    negative mean means too low, and the ratio of totals says by how much.
    """
    seg = load_dev_segments(segments_path)
    train = seg[(seg["split"] == "train") & seg["moving"]]
    val = seg[(seg["split"] == "val") & seg["moving"]]
    rows = []
    for spec in specs:
        predicted = np.mean([make_candidate(spec, s).fit(train, train[TARGET]).predict(val)
                             for s in seeds], axis=0)  # mean over seeds, segment by segment
        scored = val.assign(predicted=predicted)
        for terrain, group in [("ALL", scored)] + list(scored.groupby("terrain")):
            measured = group[TARGET].sum()
            rows.append({
                "model": spec["name"], "terrain": terrain, "n": len(group),
                "mean_signed_error": (group["predicted"] - group[TARGET]).mean(),
                "predicted_total_over_measured_total": group["predicted"].sum() / measured,
                "share_predicted_too_low": (group["predicted"] < group[TARGET]).mean()})
    return pd.DataFrame(rows)
