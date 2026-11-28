"""One QAOA run from scenario to saved files.

Shared by scripts/run_qaoa.py (a single run) and scripts/sweep_qaoa.py (many
runs), so both save exactly the same files:
    summary.json   mission, encoding, resources, chosen route, exact optimum, violations
    samples.csv    every measured bit string with its decoded result
    history.csv    optimizer score and angles at every circuit evaluation
    circuit.qasm   the final transpiled circuit with the tuned angles filled in
    timing.json    run times (differ from run to run, so kept in their own file)
summary.json is written LAST: if it is there and readable, the run is complete.
"""

from __future__ import annotations

import json
import os
import time
from collections import Counter
from pathlib import Path

from qiskit import qasm3

from qff.costs import COST_LABEL
from qff.provenance import machine_specs
from qff.qaoa import run_qaoa
from qff.routes import (NO_FEASIBLE_ROUTE, TOLERANCE, best_route, route_cost, route_length_m,
                        route_time_s)
from qff.scenarios import SCENARIO_NOTE, Scenario

RUN_FILES = ("summary.json", "samples.csv", "history.csv", "circuit.qasm", "timing.json")


def plan(scenario: Scenario, cost: dict, settings: dict, seed: int) -> dict:
    """Solve one mission twice on the same costs: exact classical search, then QAOA."""
    # ---- exact classical optimum on the same costs ----
    started = time.perf_counter()
    exact = best_route(scenario, cost)
    exact_s = time.perf_counter() - started
    # exact is None when no route is feasible. QAOA still runs: whether it then
    # returns no route is part of the result.

    # ---- quantum planner ----
    started = time.perf_counter()
    run = run_qaoa(scenario, cost, settings, seed)
    planning_s = time.perf_counter() - started  # encoding + QAOA + decoding
    return {"run": run, "exact": exact, "exact_s": exact_s, "planning_s": planning_s}


def build_summary(scenario: Scenario, cost: dict, seed: int, planned: dict,
                  check: dict | None, cost_label: str = COST_LABEL) -> dict:
    """The content of summary.json. `check` is the exhaustive check, if one was made.

    `cost_label` says where `cost` came from. The default is "interim", used by
    the development scripts; runs on the frozen predictor pass "predicted".
    """
    run, exact = planned["run"], planned["exact"]
    feasible = exact is not None
    exact_cost = route_cost(exact, cost) if feasible else None
    samples, chosen = run["samples"], run["chosen"]
    if chosen is not None and not feasible:
        raise ValueError("a valid route was decoded although the exact search finds none")
    shots = int(samples["shots"].sum())
    violations_shots, violations_strings = Counter(), Counter()
    for row in samples[~samples["valid"]].itertuples():
        for kind in row.violations.split(";"):
            violations_shots[kind] += row.shots
            violations_strings[kind] += 1
    # Shots on ANY valid route that costs as little as the exact optimum. Two
    # different routes with the same cost both count, as in qff.metrics.
    valid = samples[samples["valid"]]
    optimal_shots = None  # no optimum exists on an infeasible mission
    if feasible:
        cheapest = valid["cost_As"].astype(float) <= exact_cost + TOLERANCE
        optimal_shots = int(valid.loc[cheapest, "shots"].sum())
    if feasible:
        exact_optimum = {"route": exact, "cost_As": exact_cost,
                         "length_m": route_length_m(scenario, exact),
                         "time_s": route_time_s(scenario, exact)}
    else:
        exact_optimum = {"status": NO_FEASIBLE_ROUTE, "route": None, "cost_As": None,
                         "length_m": None, "time_s": None}

    n = run["resources"]["qubits"]
    return {
        "note": SCENARIO_NOTE,
        "scenario": scenario.name,
        "seed": seed,
        "cost_label": cost_label,
        "edge_costs_As": {f"{u}>{v}": round(c, 6) for (u, v), c in cost.items()},
        "usable_budget_As": scenario.mission.usable_budget_As,
        "time_limit_s": scenario.mission.time_limit_s,
        "encoding": run["encoding"],
        "resources": run["resources"],
        "exact_optimum": exact_optimum,
        "qaoa": {
            "mission_valid": chosen is not None,
            "route": chosen["walk"].split() if chosen else None,
            "cost_As": chosen["cost_As"] if chosen else None,
            "length_m": chosen["length_m"] if chosen else None,
            "time_s": chosen["time_s"] if chosen else None,
            "bitstring": chosen["bitstring"] if chosen else None,
            "cost_gap_vs_exact_percent":
                100 * (chosen["cost_As"] - exact_cost) / exact_cost if chosen else None,
            "repair": "none applied",
            # correct = QAOA also returns no route (written only for such missions)
            **({} if feasible else {"status": NO_FEASIBLE_ROUTE, "correct": chosen is None}),
        },
        "samples": {
            "shots": shots,
            "distinct_bit_strings": len(samples),
            "valid_shots": int(samples.loc[samples["valid"], "shots"].sum()),
            "invalid_shots": int(samples.loc[~samples["valid"], "shots"].sum()),
            "shots_on_exact_optimum": optimal_shots,
            "violation_counts_shots": dict(violations_shots.most_common()),
            "violation_counts_bit_strings": dict(violations_strings.most_common()),
        },
        # For scale: what picking bit strings uniformly at random would give.
        "uniform_random_reference": {
            "expected_shots_on_one_given_string": shots / 2 ** n,
            "chance_to_see_a_given_string_at_least_once": 1 - (1 - 2 ** -n) ** shots,
            "expected_valid_shots":
                None if check is None else shots * check["valid_bit_strings"] / check["bit_strings"],
        },
        "exhaustive_check": check,
    }


def timing_record(planned: dict, extra: dict | None = None) -> dict:
    """The content of timing.json. `extra` adds timings such as the exhaustive check."""
    return {**planned["run"]["timing"], **(extra or {}),
            "planning_end_to_end_s": planned["planning_s"],
            "exact_classical_s": planned["exact_s"], "machine": machine_specs()}


def write_json_last(path: Path, data: dict) -> None:
    """Write to a temporary file, then rename it. A crash cannot leave half a file."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(temporary, path)  # renaming is a single step: all or nothing


def save_run(out: Path, planned: dict, summary: dict, timing: dict) -> None:
    """Write the five run files into `out`, summary.json last."""
    run = planned["run"]
    out.mkdir(parents=True, exist_ok=True)
    run["samples"].round(6).to_csv(out / "samples.csv", index=False)
    run["history"].round(9).to_csv(out / "history.csv", index=False)
    bound = run["circuit"].assign_parameters(run["encoding"]["optimal_point"])
    (out / "circuit.qasm").write_text(qasm3.dumps(bound))
    (out / "timing.json").write_text(json.dumps(timing, indent=2) + "\n")
    write_json_last(out / "summary.json", summary)
