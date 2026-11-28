"""Exact classical route search on a scenario, by listing every possible route.

A route is a list of node names from start to end. It may not visit any node
twice ("simple path"), may not use blocked edges, and must visit every waypoint
(in any order).

Listing all routes is exact but grows very quickly with graph size. Our
scenarios are small (about 16 edges), where it takes milliseconds. This is also
the classical control: it receives the same edge costs as the quantum planner.
"""

from __future__ import annotations

import networkx as nx

from qff.scenarios import Scenario, build_graph

# Rounding slack when comparing sums of decimal numbers with a limit.
TOLERANCE = 1e-9

# The label for a mission on which NO route satisfies the rules under the given
# costs. This is a result, not an error: the correct plan is "do not drive".
NO_FEASIBLE_ROUTE = "no feasible route"


def route_edges(route: list[str]) -> list[tuple[str, str]]:
    """['A', 'B', 'C'] -> [('A', 'B'), ('B', 'C')]."""
    return list(zip(route, route[1:]))


def route_length_m(scenario: Scenario, route: list[str]) -> float:
    return sum(scenario.edge(u, v).length_m for u, v in route_edges(route))


def route_time_s(scenario: Scenario, route: list[str]) -> float:
    return route_length_m(scenario, route) / scenario.mission.planned_speed_mps


def route_cost(route: list[str], edge_cost: dict[tuple[str, str], float]) -> float:
    return sum(edge_cost[e] for e in route_edges(route))


def feasible_routes(scenario: Scenario,
                    edge_cost: dict[tuple[str, str], float] | None = None) -> list[list[str]]:
    """Every route that satisfies the mission rules.

    The time limit is always checked. The effort budget is checked only when
    edge costs are given, because without costs there is nothing to compare.
    """
    m = scenario.mission
    graph = build_graph(scenario)  # blocked edges are not in this graph
    if m.start not in graph or m.end not in graph:
        return []
    found = []
    for route in nx.all_simple_paths(graph, m.start, m.end):
        if not set(m.waypoints) <= set(route):
            continue
        if route_time_s(scenario, route) > m.time_limit_s + TOLERANCE:
            continue
        if edge_cost is not None and route_cost(route, edge_cost) > m.usable_budget_As + TOLERANCE:
            continue
        found.append(route)
    return found


def best_route(scenario: Scenario,
               edge_cost: dict[tuple[str, str], float]) -> list[str] | None:
    """The exact optimum: the cheapest feasible route, or None if there is none.

    Ties are broken by shorter travel time, then alphabetically, so that the
    answer never depends on the order in which routes were listed.
    """
    routes = feasible_routes(scenario, edge_cost)
    if not routes:
        return None
    return min(routes, key=lambda r: (round(route_cost(r, edge_cost), 9),
                                      round(route_time_s(scenario, r), 9), r))
