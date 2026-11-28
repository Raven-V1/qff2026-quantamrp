"""Put the evaluator's pieces together into the tables of configs/evaluator.yaml.

`evaluate` takes saved route rows and a table of reference rates and returns
every table. It reads no file and runs no planner, so the unit tests can call it
on tiny graphs. The route graphs are constructed scenarios.
"""

from __future__ import annotations

import pandas as pd

from qff.evaluator import (DETERMINISTIC, FEASIBLE, INFEASIBLE, NOT_SCORABLE, PROPOSED,
                           REFERENCE_LABELS, add_r_values, all_pairs, judge_route,
                           mission_reference, rates_of, score_R, summarize_pairs, terrains_used,
                           violation_counts, weak_terrains)
from qff.planning import BESIDE, planner_costs
from qff.routes import (TOLERANCE, best_route, feasible_routes, route_cost)
from qff.scenarios import SCENARIO_NOTE, Scenario

STATUSES = (FEASIBLE, INFEASIBLE, NOT_SCORABLE)
POINT_COLUMNS = ["reference", "reference_label", "mission", "node_sequence", "predicted_cost_As",
                 "reference_cost_As", "usable_budget_As", "returned_by", "note"]


def check_complete(routes: pd.DataFrame, split: dict, config: dict, stage9: bool) -> None:
    """No mission, configuration or seed may be missing or appear twice.

    A dropped row would silently change R and every average, so it is an error.
    """
    if routes.duplicated(["mission", "configuration", "seed"]).any():
        raise ValueError("the routes file lists a mission, configuration and seed twice")
    sets = set(routes["mission_set"])
    if len(sets) != 1:
        raise ValueError(f"one routes file must hold one mission set, found {sorted(sets)}")
    mission_set = sets.pop()
    missions = set(routes["mission"])
    wrong = [m for m in missions if m not in split[mission_set]]
    if wrong:
        raise ValueError(f"not {mission_set} missions: {', '.join(sorted(wrong))}")
    if mission_set == "test":  # formula (3): M includes ALL official missions
        absent = set(config["score_R"]["missions"]["test"]) - missions
        if absent:
            raise ValueError(f"test missions missing from the routes: {', '.join(sorted(absent))}")
    seeds = [str(s) for s in config["seeds"]["values"]]
    expected = {(name, DETERMINISTIC) for name, c in config["configurations"].items()
                if name != PROPOSED}
    if stage9 or (routes["configuration"] == PROPOSED).any():
        expected |= {(name, seed) for name in (PROPOSED, *BESIDE) for seed in seeds}
    for mission in sorted(missions):
        own = routes[routes["mission"] == mission]
        found = set(zip(own["configuration"], own["seed"]))
        if found != expected:
            raise ValueError(f"{mission}: missing {sorted(expected - found)}, "
                             f"unexpected {sorted(found - expected)}")


def _route_of(row) -> list[str] | None:
    return row.node_sequence.split() if isinstance(row.node_sequence, str) else None


def judge_all(routes: pd.DataFrame, scenarios: dict[str, Scenario], costs: dict,
              rates: pd.DataFrame, config: dict, label: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(judged routes, missions): every route and mission under every reference variant."""
    judged, missions = [], []
    for variant in (v["name"] for v in config["reference_cost"]["variants"]):
        own_rates, weak = rates_of(rates, variant), weak_terrains(rates, variant)
        for name, scenario in scenarios.items():
            reference = mission_reference(scenario, own_rates)
            best = reference["optimum_route"]
            missions.append({
                "reference": variant, "reference_label": label, "mission": name,
                "mission_status": reference["mission_status"],
                "optimum_route": " ".join(best) if best else None,
                "optimum_cost_As": reference["optimum_cost_As"],
                "usable_budget_As": scenario.mission.usable_budget_As,
                "time_limit_s": scenario.mission.time_limit_s,
                "missing_terrains": " ".join(reference["missing_terrains"]),
                "weak_terrains": " ".join(sorted(terrains_used(scenario) & weak)),
                "note": SCENARIO_NOTE})
            for row in routes[routes["mission"] == name].itertuples():
                route = _route_of(row)
                cost = costs[name][row.configuration]
                result = judge_route(scenario, route, cost, own_rates)
                saved = row.planner_cost_As
                # the saved routes must have been planned with today's frozen costs
                if route and abs(result["predicted_cost_As"] - saved) > 1e-5:
                    raise ValueError(f"{name} {row.configuration}: saved cost {saved} differs "
                                     f"from {result['predicted_cost_As']:.6f}")
                result["violations"] = ";".join(result["violations"])
                judged.append({
                    "reference": variant, "reference_label": label,
                    "cost_label": row.cost_label, "mission": name,
                    "configuration": row.configuration, "seed": row.seed,
                    "status": row.status, "node_sequence": row.node_sequence,
                    "edges": " ".join(f"{u}>{v}" for u, v in zip(route, route[1:]))
                    if route else None,
                    "mission_status": reference["mission_status"],
                    "planner_allows_route": row.planner_allows_route,
                    "optimum_cost_As": reference["optimum_cost_As"], **result,
                    "weak_terrains_on_route":
                        " ".join(sorted(terrains_used(scenario, route) & weak)) if route else "",
                    "note": SCENARIO_NOTE})
    return pd.DataFrame(judged), pd.DataFrame(missions)


def planner_scores(routes: pd.DataFrame, scenarios: dict, costs: dict) -> pd.DataFrame:
    """Planner quality on the PLANNER'S OWN costs: optimum, gap, correct answer.

    Only the configurations that plan on predicted costs. On a mission with no
    feasible route, "correct" means no route was returned; this is automatic for
    any decoder-checked planner, so those missions are reported apart.
    """
    rows = []
    for row in routes[routes["cost_label"] == "predicted"].itertuples():
        cost = costs[row.mission][row.configuration]
        best = best_route(scenarios[row.mission], cost)
        route = _route_of(row)
        feasible = best is not None
        optimum = gap = correct = None
        if feasible:
            optimum = bool(route and route_cost(route, cost)
                           <= route_cost(best, cost) + TOLERANCE)
            if route:
                gap = 100 * (route_cost(route, cost) / route_cost(best, cost) - 1)
        else:
            correct = route is None
        rows.append({"mission": row.mission, "configuration": row.configuration,
                     "seed": row.seed, "status": row.status, "feasible_predicted": feasible,
                     "optimum": optimum, "gap_percent": gap, "correct": correct,
                     "note": SCENARIO_NOTE})
    return pd.DataFrame(rows)


def route_points(judged: pd.DataFrame, scenarios: dict, costs: dict, rates: pd.DataFrame,
                 config: dict, label: str) -> pd.DataFrame:
    """Data of the per-route plot: every route within the time limit of each scored mission.

    Primary reference variant only. `returned_by` names the configurations that
    returned that route.
    """
    variant = config["reference_cost"]["variants"][0]["name"]
    own_rates = rates_of(rates, variant)
    returned = judged[(judged["reference"] == variant) & judged["returned"]]
    rows = []
    for name, scenario in scenarios.items():
        if terrains_used(scenario) - set(own_rates):
            continue  # not scorable: some route of this mission has no reference cost
        predicted = costs[name]["classical_control"]
        for route in sorted(feasible_routes(scenario)):  # time limit and rules, no budget
            text = " ".join(route)
            by = returned[(returned["mission"] == name) & (returned["node_sequence"] == text)]
            rows.append({
                "reference": variant, "reference_label": label, "mission": name,
                "node_sequence": text,
                "predicted_cost_As": route_cost(route, predicted),
                "reference_cost_As": sum(own_rates[scenario.edge(u, v).terrain]
                                         * scenario.edge(u, v).length_m
                                         for u, v in zip(route, route[1:])),
                "usable_budget_As": scenario.mission.usable_budget_As,
                "returned_by": " ".join(sorted(set(by["configuration"]))),
                "note": SCENARIO_NOTE})
    return pd.DataFrame(rows, columns=POINT_COLUMNS)  # columns kept when empty


def evaluate(routes: pd.DataFrame, scenarios: dict[str, Scenario], split: dict, config: dict,
             predictor: dict, rates: pd.DataFrame, stage9: bool = False) -> dict:
    """{file name: table} for one routes table (one mission set)."""
    check_complete(routes, split, config, stage9)
    label = REFERENCE_LABELS[stage9]
    mission_set = routes["mission_set"].iloc[0]
    costs = {}
    for name, scenario in scenarios.items():
        table = {key: value for key, (_, value) in
                 planner_costs(scenario, config, predictor).items()}
        # the "beside" answers plan on the same predicted costs as the proposed one
        costs[name] = {**table, **{beside: table[PROPOSED] for beside in BESIDE}}

    judged, missions = judge_all(routes, scenarios, costs, rates, config, label)
    judged = add_r_values(judged, config)
    pairs = all_pairs(judged, config)
    planner = planner_scores(routes, scenarios, costs)
    tables = {
        "reference_rates": rates.assign(reference_label=label),
        "missions": missions,
        "judged_routes": judged,
        **{f"routes_{status}": judged[judged["mission_status"] == status]
           for status in STATUSES},
        "planner_feasible": planner[planner["feasible_predicted"]],
        "planner_infeasible": planner[~planner["feasible_predicted"]],
        "violations": violation_counts(judged),
        "score_R": score_R(judged, config),
        "pairs": pairs,
        "pairs_summary": summarize_pairs(pairs),
        "route_points": route_points(judged, scenarios, costs, rates, config, label),
    }
    return {name: table.assign(mission_set=mission_set) for name, table in tables.items()}
