"""Plan a mission with the three configurations of configs/evaluator.yaml.

    simple_reference   distance cost    + exact classical search
    classical_control  predicted cost   + exact classical search
    proposed           the SAME predicted costs + the frozen QAOA planner (route A)

Beside the proposed one, and never instead of it: QAOA route B (most frequent
valid sample) and the uniform random control.

Every answer becomes one "route row" (see ROUTE_COLUMNS). The rows are saved
BEFORE any reference cost is looked at; qff.evaluator judges them afterwards.
The route graphs are constructed scenarios.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from qff.costs import PREDICTED_LABEL, frozen_edge_costs
from qff.evaluator import CONTROL, DETERMINISTIC, PROPOSED, SIMPLE
from qff.metrics import decode_counts, run_metrics
from qff.qaoa import exhaustive_check
from qff.random_control import CONTROL_NOTE, random_counts
from qff.routes import NO_FEASIBLE_ROUTE, best_route, feasible_routes, route_cost
from qff.runs import RUN_FILES, build_summary, plan, save_run, timing_record
from qff.scenarios import SCENARIO_NOTE, Scenario

DISTANCE_LABEL = "distance_reference"
ROUTE, NO_VALID_SAMPLE = "route", "no valid sample"

ROUTE_COLUMNS = ["mission", "mission_set", "configuration", "seed", "status", "node_sequence",
                 "cost_label", "planner_cost_As", "planner_allows_route", "note"]

CONTROL_METHODS = ("random_final_shots", "random_total_shots")
BESIDE = ("beside_route_b", *(f"beside_{name}" for name in CONTROL_METHODS))


def distance_edge_costs(scenario: Scenario, rate: float) -> dict[tuple[str, str], float]:
    """The distance-based reference cost: the same rate on every terrain, times length."""
    if not rate > 0:
        raise ValueError(f"the distance rate must be above 0, got {rate}")
    return {e.key: float(rate * e.length_m) for e in scenario.allowed_edges}


def cost_labels(config: dict, stage9: bool = False) -> tuple[str, str]:
    """(label of the distance costs, label of the predicted costs).

    Stage 9 files name the frozen predictor and its commit; the yaml holds the words.
    """
    if stage9:
        own = config["protocol"]["stage9_cost_labels"]
        return own["distance"], own["predicted"]
    return DISTANCE_LABEL, PREDICTED_LABEL


def planner_costs(scenario: Scenario, config: dict, predictor: dict,
                  stage9: bool = False) -> dict:
    """{configuration: (cost label, edge costs)}. Control and proposed share ONE table."""
    distance_label, predicted_label = cost_labels(config, stage9)
    distance = distance_edge_costs(scenario, config["distance_cost"]["rate_As_per_m"])
    predicted = frozen_edge_costs(scenario, predictor)
    return {SIMPLE: (distance_label, distance), CONTROL: (predicted_label, predicted),
            PROPOSED: (predicted_label, predicted)}


def route_row(mission: str, mission_set: str, configuration: str, seed, scenario: Scenario,
              label: str, cost: dict, route: list[str] | None) -> dict:
    """One answer of one planner. route=None: it returned no route; the status says why."""
    allows = bool(feasible_routes(scenario, cost))
    if route is not None:
        status = ROUTE
    else:  # no feasible route is a correct answer; otherwise the planner failed
        status = NO_VALID_SAMPLE if allows else NO_FEASIBLE_ROUTE
    return {"mission": mission, "mission_set": mission_set, "configuration": configuration,
            "seed": str(seed), "status": status,
            "node_sequence": " ".join(route) if route is not None else None,
            "cost_label": label,
            "planner_cost_As": round(route_cost(route, cost), 6) if route is not None else None,
            "planner_allows_route": allows, "note": SCENARIO_NOTE}


def plan_exact(mission: str, mission_set: str, scenario: Scenario,
               costs: dict) -> tuple[list[dict], list[dict]]:
    """The two classical configurations. Returns (route rows, planning times)."""
    rows, times = [], []
    for configuration in (SIMPLE, CONTROL):
        label, cost = costs[configuration]
        started = time.perf_counter()
        route = best_route(scenario, cost)
        elapsed = time.perf_counter() - started
        rows.append(route_row(mission, mission_set, configuration, DETERMINISTIC, scenario,
                              label, cost, route))
        times.append({"mission": mission, "configuration": configuration,
                      "seed": DETERMINISTIC, "planning_s": elapsed})
    return rows, times


def run_seed(scenario: Scenario, cost: dict, settings: dict, seed: int, check: dict | None,
             planner=plan, label: str = PREDICTED_LABEL) -> dict:
    """One QAOA run on predicted costs, scored beside the random control.

    `planner` is qff.runs.plan; the unit tests pass a stand-in so that they can
    test this function without running a circuit.
    """
    planned = planner(scenario, cost, settings, seed)
    run = planned["run"]
    summary = build_summary(scenario, cost, seed, planned, check, cost_label=label)
    metrics = run_metrics(run["samples"], scenario, cost)
    shots = summary["samples"]["shots"]
    total = run["resources"]["circuit_executions"] * run["resources"]["shots_per_execution"]
    control = {}
    for name, count in zip(CONTROL_METHODS, (shots, total)):
        samples = decode_counts(
            scenario, random_counts(run["resources"]["qubits"], count, seed), cost)
        control[name] = {"shots": count, **run_metrics(samples, scenario, cost)}
    return {"planned": planned, "summary": summary, "metrics": metrics, "control": control}


def proposed_rows(mission: str, mission_set: str, scenario: Scenario, cost: dict, seed: int,
                  metrics: dict, control: dict, label: str = PREDICTED_LABEL) -> list[dict]:
    """The route rows of one seed: the planner's answer (route A) and the ones beside it."""
    answers = {PROPOSED: metrics["route_a"], "beside_route_b": metrics["route_b"],
               **{f"beside_{name}": control[name]["route_a"] for name in CONTROL_METHODS}}
    return [route_row(mission, mission_set, configuration, seed, scenario, label, cost,
                      chosen["route"].split() if chosen["found"] else None)
            for configuration, chosen in answers.items()]


def plan_all(missions: dict[str, Scenario], mission_set: str, config: dict, predictor: dict,
             settings: dict, seeds: list[int], out: Path, with_qaoa: bool,
             state: dict | None = None, planner=plan, say=print, stage9: bool = False,
             ) -> tuple[list[dict], list[dict], list[Path]]:
    """Plan every mission. Returns (route rows, planning times, QAOA run files written).

    with_qaoa=False plans only the two classical configurations. With QAOA on,
    each seed's run is saved in out/runs/<mission>_seed<seed>/. Every mission
    gets a row for every configuration, also when no route is returned.
    """
    routes, times, files = [], [], []
    for mission, scenario in missions.items():
        costs = planner_costs(scenario, config, predictor, stage9)
        rows, spent = plan_exact(mission, mission_set, scenario, costs)
        routes += rows
        times += spent
        for row in rows:
            say(f"{mission} {row['configuration']}: {row['node_sequence'] or row['status']}")
        if not with_qaoa:
            continue
        label, cost = costs[PROPOSED]
        check = None
        for seed in seeds:
            result = run_seed(scenario, cost, settings, seed, check, planner, label)
            planned, summary = result["planned"], result["summary"]
            if check is None:  # a check of the formulation, the same for every seed
                weight = planned["run"]["encoding"]["penalty_weight_A"]
                check = exhaustive_check(scenario, cost, weight, settings["forbid_two_cycles"])
                summary = build_summary(scenario, cost, seed, planned, check, cost_label=label)
            summary["provenance"] = state
            folder = out / "runs" / f"{mission}_seed{seed}"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "metrics.json").write_text(json.dumps(
                {"note": SCENARIO_NOTE, "cost_label": label, "qaoa": result["metrics"],
                 "control_note": CONTROL_NOTE, "random_control": result["control"]},
                indent=2) + "\n")
            save_run(folder, planned, summary, timing_record(planned))
            files += [folder / name for name in (*RUN_FILES, "metrics.json")]
            new = proposed_rows(mission, mission_set, scenario, cost, seed, result["metrics"],
                                result["control"], label)
            routes += new
            times.append({"mission": mission, "configuration": PROPOSED, "seed": str(seed),
                          "planning_s": planned["planning_s"]})
            say(f"{mission} proposed seed {seed}: {new[0]['node_sequence'] or new[0]['status']}, "
                f"{planned['planning_s']:.1f} s")
    return routes, times, files
