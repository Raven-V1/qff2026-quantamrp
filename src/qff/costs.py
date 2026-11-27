"""INTERIM edge costs, used until the final predictor is chosen.

    cost of an edge = (median charge per metre of its terrain) x (edge length)

The median is computed from TRAINING segments only, using segments that moved
at least the distance threshold (charge per metre has no meaning for a robot
that is standing or turning in place). Unit: A·s, assuming the recorded motor
currents are in amperes. This is a stand-in for effort, not measured energy.

A median is the middle value: half the segments are below it. Unlike the mean,
it is not pulled up by a few turning-heavy segments with very large values.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from qff.scenarios import TERRAINS, Scenario
from qff.splits import load_dev_segments

COST_LABEL = "interim"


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
