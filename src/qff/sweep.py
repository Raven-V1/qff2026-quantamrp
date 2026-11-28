"""Rules of the validation sweep: which missions are allowed, what counts as a
finished run, and how settings are ranked.

The ranking rule was written into the action plan BEFORE any sweep run:
    required   on every validation mission the QUBO minimum is a valid route
    1.         higher fraction of runs where route B (most frequent valid
               sample) is the optimum; a run with no valid sample counts as no
    2.         higher mean P(optimum)
    3.         lower mean cost preference (over runs with a valid sample)
    4.         lower mean planning time (exhaustive check not included)
"Optimum" here means ANY valid route with the smallest predicted cost, so two
routes with equal cost both count (qff.metrics).
Correction recorded Nov 27, 18:57 CST, before any sweep summary was read: the cost
preference is averaged only over missions whose valid routes differ in cost.
"""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path
from statistics import mean, stdev

from qff.metrics import is_feasible
from qff.runs import RUN_FILES

# The three settings the sweep varies, in the order used for names and tables.
VARIED = ("penalty_scale", "aggregation", "reps")


def check_validation_only(missions: list[str], split: dict) -> None:
    """Raise an error unless every mission is a validation mission."""
    validation, test = set(split["validation"]), set(split["test"])
    if validation & test:
        raise ValueError(f"missions listed as validation AND test: {sorted(validation & test)}")
    if not missions:
        raise ValueError("no missions to run")
    refused = [m for m in missions if m not in validation or m in test]
    if refused:
        raise ValueError(f"refused: not validation missions: {', '.join(refused)}")


def expand_settings(grid: dict) -> list[dict]:
    """Every combination of the listed values (itertools.product does the nesting)."""
    return [dict(zip(VARIED, values)) for values in product(*(grid[key] for key in VARIED))]


def setting_name(setting: dict) -> str:
    return (f"ps{setting['penalty_scale']}_agg{setting['aggregation']}"
            f"_reps{setting['reps']}")


def is_complete(folder: Path, expected: dict) -> bool:
    """Is this run already finished, with exactly these settings?

    summary.json is written last, so a readable one means the run ended normally.
    A finished run made with DIFFERENT settings is an error: silently keeping or
    overwriting it would mix two experiments.
    """
    try:
        found = json.loads((folder / "summary.json").read_text())["sweep"]
    except (OSError, ValueError, KeyError):
        return False
    if found != expected:
        raise ValueError(f"{folder} holds a run made with other settings; move it away first")
    return all((folder / name).exists() for name in (*RUN_FILES, "metrics.json"))


def optimum_scores(metrics: dict) -> dict:
    """The pre-registered yes/no answers and P(optimum) from one metrics result.

    All empty (None) on a mission with no feasible route: there is no optimum,
    and "route B equals the optimum" must not become true because both are None.
    """
    if not is_feasible(metrics):
        return dict.fromkeys(("route_a_optimum", "route_b_optimum", "route_b_exact_walk",
                              "p_optimum"))
    return {"route_a_optimum": int(metrics["route_a"]["is_optimum"]),
            "route_b_optimum": int(metrics["route_b"]["is_optimum"]),
            # stricter: the very same route as the exact search returns
            "route_b_exact_walk": int(metrics["route_b"]["route"] == metrics["optimum_route"]),
            "p_optimum": metrics["p_optimum"]}


def mean_std(values: list) -> tuple[float | None, float | None, int]:
    """Mean, sample std and count, ignoring values that do not exist (None)."""
    present = [v for v in values if v is not None]
    return (mean(present) if present else None,
            stdev(present) if len(present) > 1 else None, len(present))


STRONG_TILT_Z = 2.58  # about a 1 % chance for a fair coin to land this far from half


def two_route_tilts(pairs: list[tuple[int, int]]) -> dict:
    """On missions with exactly two valid routes: how lopsided are the valid shots?

    Each pair is (shots on the first route, shots on the second) of one run. A
    fair coin would put half on each. z says how many "typical coin-flip
    deviations" a run is from half; |z| above STRONG_TILT_Z counts as strong.

    DIAGNOSTIC ADDED AFTER SEEING THE SWEEP RESULTS; it plays no part in the
    ranking. Its use: on a mission where both routes cost the same, any strong
    tilt cannot come from cost, so it shows how much tilt arises without a cost
    difference.
    """
    used = [(a, b) for a, b in pairs if a + b > 0]
    z = [(a - (a + b) / 2) / ((a + b) / 4) ** 0.5 for a, b in used]
    total = sum(a + b for a, b in used)
    return {"runs_with_valid_sample": len(used),
            "mean_share_on_first": mean(a / (a + b) for a, b in used) if used else None,
            "pooled_share_on_first": sum(a for a, _ in used) / total if total else None,
            "strong_tilts_to_first": sum(v > STRONG_TILT_Z for v in z),
            "strong_tilts_to_second": sum(v < -STRONG_TILT_Z for v in z)}


def rank_key(row: dict) -> tuple:
    """Smaller is better in every position, so "higher is better" gets a minus sign.

    Rounding makes means that differ only by floating point noise count as equal.
    """
    preference = row["cost_preference_mean"]
    return (-round(row["route_b_optimum_mean"], 9),
            -round(row["p_optimum_mean"], 9),
            round(preference, 9) if preference is not None else float("inf"),
            row["runtime_s_mean"])


def rank_settings(rows: list[dict]) -> list[dict]:
    """The eligible settings, best first, each with its rank. Rejected ones are left out."""
    ordered = sorted((r for r in rows if r["eligible"]), key=rank_key)
    return [{**row, "rank": position} for position, row in enumerate(ordered, start=1)]
