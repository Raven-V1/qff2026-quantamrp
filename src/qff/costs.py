"""Edge costs of a scenario: INTERIM (development) and PREDICTED (frozen predictor).

PREDICTED costs, from the frozen predictor in configs/predictor.yaml:
    cost of an edge = (predicted rate of its terrain, A·s per metre) x (edge length)
The five rates were computed once, for the planned speed and window written in
that file, and are not recomputed here.

INTERIM costs, used before the predictor was frozen and kept so that those runs
stay reproducible:

    cost of an edge = (median charge per metre of its terrain) x (edge length)

The median is computed from TRAINING segments only, using segments that moved
at least the distance threshold (charge per metre has no meaning for a robot
that is standing or turning in place). Unit: A·s, assuming the recorded motor
currents are in amperes. This is a stand-in for effort, not measured energy.

A median is the middle value: half the segments are below it. Unlike the mean,
it is not pulled up by a few turning-heavy segments with very large values.
"""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import yaml

from qff.scenarios import TERRAINS, Scenario
from qff.splits import load_dev_segments

COST_LABEL = "interim"
PREDICTED_LABEL = "predicted"


def interim_cost_per_m(segments_path: str | Path) -> pd.DataFrame:
    """One row per terrain: median charge per metre and the segments behind it."""
    seg = load_dev_segments(segments_path)  # never contains test rows
    train = seg[(seg["split"] == "train") & seg["moving"]]
    table = train.groupby("terrain").agg(
        charge_per_m_As=("charge_per_m_As", "median"),
        train_segments=("charge_per_m_As", "size"),
        train_recordings=("recording_id", "nunique"),
    )
    missing = sorted(set(TERRAINS) - set(table.index))
    if missing:
        raise ValueError(f"no moving training segments for: {', '.join(missing)}")
    return table.loc[list(TERRAINS)]


def interim_edge_costs(scenario: Scenario, per_m: pd.DataFrame) -> dict[tuple[str, str], float]:
    """{(from, to): interim cost} for every allowed (not blocked) edge."""
    rate = per_m["charge_per_m_As"].to_dict()
    return {e.key: float(rate[e.terrain] * e.length_m) for e in scenario.allowed_edges}


def predicted_edge_costs(scenario: Scenario,
                         rates: dict[str, float]) -> dict[tuple[str, str], float]:
    """{(from, to): predicted cost} for every allowed (not blocked) edge.

    `rates` holds one rate (A·s per metre) for EACH of the five terrains. A rate
    that is missing, not a number, 0 or negative raises an error: nothing is
    clipped or replaced. (A negative cost would also break the QUBO penalty.)
    """
    missing = [t for t in TERRAINS if t not in rates]
    if missing:
        raise ValueError(f"no predicted rate for: {', '.join(missing)}")
    bad = {t: rates[t] for t in TERRAINS if not (math.isfinite(rates[t]) and rates[t] > 0)}
    if bad:
        raise ValueError(f"predicted rates must be above 0, got {bad}")
    return {e.key: float(rates[e.terrain] * e.length_m) for e in scenario.allowed_edges}


def load_predictor(path: str | Path) -> dict:
    """The frozen predictor settings (configs/predictor.yaml)."""
    return yaml.safe_load(Path(path).read_text())


def frozen_edge_costs(scenario: Scenario, predictor: dict) -> dict[tuple[str, str], float]:
    """Predicted edge costs, only if the mission's planned speed is the frozen one.

    The rates depend on the speed (it sets how far one 10 s window drives), so
    using them for another speed would be wrong.
    """
    speed, frozen = scenario.mission.planned_speed_mps, predictor["planned_speed_mps"]
    if abs(speed - frozen) > 1e-12:
        raise ValueError(f"{scenario.name}: planned speed {speed} m/s, but the rates were "
                         f"frozen for {frozen} m/s")
    return predicted_edge_costs(scenario, predictor["rate_As_per_m"])
