"""Metrics for a table of measured bit strings: which route does it choose, and how often?

The same functions score the QAOA samples and the uniform random control, so
neither side gets different rules.

Two ways of choosing the final route from the samples (both are reported):
    route A  the CHEAPEST valid sample      (the planner's rule in qff.qaoa)
    route B  the MOST FREQUENT valid sample (a tie goes to the cheaper route)

Why report both: route A only needs a route to show up once, so with enough shots
even random guessing finds it. Route B depends on WHERE the shots concentrate.

A "valid" sample selects exactly the edges of one valid route (any extra edge
makes it invalid), so each valid route corresponds to exactly one bit string.

"Optimum" means ANY valid route whose cost is within TOLERANCE of the cheapest
cost. Two different routes with the same cost are both optimal: P(optimum) counts
the shots on all of them, and "is_optimum" and the optimum rank use the same rule.

No feasible route: on some missions NO route satisfies the rules under the given
costs (for example every route is over budget). Then there is no optimum, and
everything measured against it (P(optimum), cost gap, rank, cost preference) is
left empty (None). The result carries "status": "no feasible route". The correct
answer on such a mission is to return no route (see route_correct).
"""

from __future__ import annotations

from statistics import mean, stdev

import pandas as pd

from qff.qubo import bits_from_label, decode, variable_edges
from qff.routes import (NO_FEASIBLE_ROUTE, TOLERANCE, best_route, feasible_routes, route_cost,
                        route_time_s)
from qff.scenarios import Scenario

EdgeCost = dict[tuple[str, str], float]

# Single numbers of one metrics result, in table order (see flatten below).
SCALARS = ("valid_fraction", "optimum_shots", "p_optimum",
           "route_a_gap_percent", "route_b_gap_percent",
           "optimum_rank", "valid_routes_sampled", "cost_preference")
# Yes/no answers: over several seeds we count how many said yes.
FLAGS = ("route_a_found", "route_a_is_optimum", "route_b_found", "route_b_is_optimum")


def decode_counts(scenario: Scenario, counts: dict[str, int], edge_cost: EdgeCost) -> pd.DataFrame:
    """Turn {bit string: shots} into one decoded row per bit string.

    Bit strings are written Qiskit's way (variable 0 is the RIGHTMOST character).
    """
    edges = variable_edges(scenario)
    rows = []
    for label, shots in counts.items():
        if len(label) != len(edges):
            raise ValueError(f"bit string {label!r} should have {len(edges)} characters")
        bits = bits_from_label(label)
        d = decode(scenario, {e for e, bit in zip(edges, bits) if bit}, edge_cost)
        rows.append({"bitstring": label, "shots": int(shots), "valid": d.valid,
                     "walk": " ".join(d.walk), "cost_As": d.cost_As, "time_s": d.time_s})
    return pd.DataFrame(rows, columns=["bitstring", "shots", "valid", "walk", "cost_As", "time_s"])


def routes_differ_in_cost(metrics: dict) -> bool:
    """Do the valid routes of this mission have different costs?

    If they all cost the same, "preferring the cheaper route" has no meaning: the
    cost preference is 1.0 whatever was measured. Such a mission is left out of
    averages of the cost preference.
    """
    costs = [r["cost_As"] for r in metrics["routes"]]
    return bool(costs) and max(costs) - min(costs) > TOLERANCE


def is_feasible(metrics: dict) -> bool:
    """False if the mission of this result has no feasible route."""
    return metrics.get("status") != NO_FEASIBLE_ROUTE


def route_correct(metrics: dict, key: str) -> bool:
    """Is the answer of route_a or route_b (`key`) right for this mission?

    feasible mission      right only if it is a minimum-cost valid route
    no feasible route     right only if it returns no route at all
    On an infeasible mission this is easy to satisfy: the decoder never accepts
    an over-budget route, so random strings pass too. Report the two kinds of
    mission separately.
    """
    if is_feasible(metrics):
        return bool(metrics[key]["is_optimum"])
    return not metrics[key]["found"]


def _chosen(ordered: pd.DataFrame, optimal: set[str], optimum_cost: float) -> dict:
    """Describe the first row of an already sorted table of valid samples."""
    if ordered.empty:  # no valid sample: the mission is invalid, nothing is repaired
        return {"found": False, "route": None, "cost_As": None, "shots": 0,
                "gap_percent": None, "is_optimum": False}
    first = ordered.iloc[0]
    cost = float(first["cost_As"])
    return {"found": True, "route": first["walk"], "cost_As": cost, "shots": int(first["shots"]),
            # how much more expensive than the exact optimum, in percent
            "gap_percent": 100 * (cost - optimum_cost) / optimum_cost,
            "is_optimum": first["walk"] in optimal}


def run_metrics(samples: pd.DataFrame, scenario: Scenario, edge_cost: EdgeCost) -> dict:
    """All metrics for one samples table (columns: shots, valid, walk, cost_As, time_s)."""
    # The "all valid routes" side comes from listing every route that satisfies
    # the mission. This is the same set that trying all 2^n bit strings finds
    # (tests/test_metrics.py checks that), only much faster.
    routes = feasible_routes(scenario, edge_cost)  # empty list: no feasible route
    optimum = best_route(scenario, edge_cost)      # then None
    feasible = optimum is not None
    optimum_walk = " ".join(optimum) if feasible else None
    optimum_cost = route_cost(optimum, edge_cost) if feasible else None

    total = int(samples["shots"].sum())
    valid = samples[samples["valid"].astype(bool)]
    shots_of = valid.groupby("walk")["shots"].sum().to_dict()  # route -> shots
    unknown = set(shots_of) - {" ".join(r) for r in routes}
    if unknown:
        raise ValueError(f"samples contain valid routes the route search does not know: {unknown}")
    valid_shots = int(sum(shots_of.values()))
    # every route that costs as little as the optimum (usually just that one)
    optimal = {" ".join(r) for r in routes
               if route_cost(r, edge_cost) <= optimum_cost + TOLERANCE}
    optimum_shots = int(sum(shots_of.get(walk, 0) for walk in optimal))

    # Round before sorting so that tiny floating point differences do not break ties.
    ranked = valid.assign(c=valid["cost_As"].astype(float).round(9),
                          t=valid["time_s"].astype(float).round(9))
    cheapest_first = ranked.sort_values(["c", "t", "walk"])
    frequent_first = ranked.sort_values(["shots", "c", "t", "walk"],
                                        ascending=[False, True, True, True])

    # Rank of the optimum by shot count among valid routes: 1 means no valid
    # route was measured more often. Equal counts share the better rank. With
    # several optimal routes, the most measured one of them sets the rank.
    rank = None
    if optimum_shots:
        best_count = max(shots_of.get(walk, 0) for walk in optimal)
        rank = 1 + sum(1 for s in shots_of.values() if s > best_count)

    # Cost preference = (average cost of a valid SHOT) / (average cost of a valid ROUTE).
    # If every valid route is equally likely the two averages agree and the ratio
    # is about 1. Below 1: shots lean to cheap routes. Above 1: to expensive ones.
    preference = None
    if valid_shots:
        per_shot = sum(float(r.cost_As) * r.shots for r in valid.itertuples()) / valid_shots
        per_route = mean(route_cost(r, edge_cost) for r in routes)
        preference = per_shot / per_route

    by_cost = sorted(routes, key=lambda r: (round(route_cost(r, edge_cost), 9),
                                            round(route_time_s(scenario, r), 9), r))
    result = {
        "shots": total,
        "valid_shots": valid_shots,
        "valid_fraction": valid_shots / total,
        "optimum_route": optimum_walk,
        "optimum_cost_As": optimum_cost,
        "optimum_shots": optimum_shots,
        "p_optimum": optimum_shots / total,
        "route_a": _chosen(cheapest_first, optimal, optimum_cost),
        "route_b": _chosen(frequent_first, optimal, optimum_cost),
        "valid_routes_total": len(routes),
        "valid_routes_sampled": sum(1 for s in shots_of.values() if s > 0),
        "optimum_rank": rank,
        "cost_preference": preference,
        "routes": [{"route": " ".join(r), "cost_As": route_cost(r, edge_cost),
                    "shots": int(shots_of.get(" ".join(r), 0))} for r in by_cost],
    }
    if not feasible:
        # No optimum exists, so "zero shots on it" would be misleading: leave empty.
        result.update(status=NO_FEASIBLE_ROUTE, optimum_shots=None, p_optimum=None)
        result["route_a"]["is_optimum"] = result["route_b"]["is_optimum"] = None
    # The status key is written only for infeasible missions, so that files of
    # earlier (all feasible) runs stay byte for byte the same when rescored.
    return result


def flatten(metrics: dict) -> dict:
    """The single numbers and yes/no answers of one result, as a flat dictionary."""
    flat = {name: metrics.get(name) for name in SCALARS}
    for key in ("route_a", "route_b"):
        flat[f"{key}_gap_percent"] = metrics[key]["gap_percent"]
        flat[f"{key}_found"] = metrics[key]["found"]
        flat[f"{key}_is_optimum"] = metrics[key]["is_optimum"]
    return flat


def summarize(results: list[dict]) -> dict:
    """Mean and std over several seeds.

    Some numbers do not exist for every seed (for example the cost gap when no
    valid route was sampled). Those seeds are left out of that mean, and "n"
    says how many seeds the mean rests on, so that nothing disappears silently.
    "std" is the sample standard deviation and needs at least two values.
    The cost preference only counts results whose valid routes differ in cost.
    """
    flat = [flatten(r) for r in results]
    summary = {}
    for name in SCALARS:
        values = [f[name] for f, result in zip(flat, results) if f[name] is not None
                  and (name != "cost_preference" or routes_differ_in_cost(result))]
        summary[name] = {"mean": mean(values) if values else None,
                         "std": stdev(values) if len(values) > 1 else None,
                         "n": len(values)}
    for name in FLAGS:
        # None: the question has no answer (no optimum on an infeasible mission)
        answers = [bool(f[name]) for f in flat if f[name] is not None]
        summary[name] = {"yes": sum(answers), "n": len(answers)}
    infeasible = sum(not is_feasible(r) for r in results)
    if infeasible:  # added only then, for the same reason as the status key
        summary["no_feasible_route"] = {"yes": infeasible, "n": len(results)}
        for key in ("route_a", "route_b"):
            summary[f"{key}_correct"] = {"yes": sum(route_correct(r, key) for r in results),
                                         "n": len(results)}
    return summary
