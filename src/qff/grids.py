"""Seeded grid scenarios (constructed, our own design; not real geographic paths).

One attempt builds a random grid and a random mission. The attempt is kept only
if the exact classical solver confirms that a valid route exists. Everything
random comes from one generator per seed, so the same settings and seed always
give the same scenarios.
"""

from __future__ import annotations

import math
from collections import Counter

import numpy as np
import pandas as pd

from qff.costs import interim_edge_costs
from qff.routes import best_route, feasible_routes, route_cost, route_time_s
from qff.scenarios import TERRAINS, Scenario, parse_scenario


def node_name(index: int, count: int) -> str:
    """A, B, C, ... for small grids; N0, N1, ... when there are more than 26 nodes."""
    return chr(ord("A") + index) if count <= 26 else f"N{index}"


def random_grid(cfg: dict, rng: np.random.Generator) -> dict:
    """A random grid and mission as a plain dictionary (same shape as the YAML)."""
    cols, rows, cell = cfg["columns"], cfg["rows"], cfg["cell_m"]
    count = cols * rows
    names = [node_name(i, count) for i in range(count)]
    # Node number i sits in column i % cols and row i // cols.
    nodes = {names[i]: {"x": (i % cols) * cell, "y": (i // cols) * cell} for i in range(count)}

    # Neighbouring pairs: each node with its right and its upper neighbour.
    pairs = []
    for i in range(count):
        if i % cols < cols - 1:
            pairs.append((i, i + 1))
        if i // cols < rows - 1:
            pairs.append((i, i + cols))

    mix = np.array([cfg["terrain_mix"].get(t, 0) for t in TERRAINS], dtype=float)
    terrains = rng.choice(TERRAINS, size=len(pairs), p=mix / mix.sum())
    n_two_way = round(cfg["two_way_share"] * len(pairs))
    two_way = set(rng.choice(len(pairs), size=n_two_way, replace=False).tolist())

    edges = []
    for k, (a, b) in enumerate(pairs):
        if k not in two_way and rng.random() < 0.5:
            a, b = b, a  # one-way connections point in a random direction
        directions = [(a, b), (b, a)] if k in two_way else [(a, b)]
        for u, v in directions:
            edges.append({"from": names[u], "to": names[v], "terrain": str(terrains[k]),
                          "blocked": False})
    n_blocked = round(cfg["blocked_share"] * len(edges))
    for k in rng.choice(len(edges), size=n_blocked, replace=False):
        edges[k]["blocked"] = True

    # Mission: start and end far enough apart, waypoints on other nodes.
    steps = lambda i, j: abs(i % cols - j % cols) + abs(i // cols - j // cols)
    far = [(i, j) for i in range(count) for j in range(count)
           if steps(i, j) >= cfg["min_steps_start_end"]]
    start, end = far[rng.integers(len(far))]
    others = [i for i in range(count) if i not in (start, end)]
    waypoints = rng.choice(others, size=cfg["waypoints"], replace=False)

    return {"nodes": nodes, "edges": edges,
            "mission": {"start": names[start], "end": names[end],
                        "waypoints": [names[int(w)] for w in waypoints],
                        # placeholders: replaced by set_limits()
                        "effort_budget_As": 1e9, "reserve_As": 0, "time_limit_s": 1e9,
                        "planned_speed_mps": cfg["planned_speed_mps"]}}


def set_limits(scenario: Scenario, cfg: dict, cost: dict) -> dict | None:
    """Budget, reserve and time limit relative to the cheapest route, or None if no route."""
    cheapest = best_route(scenario, cost)  # limits are still unlimited here
    if cheapest is None:
        return None
    usable = cfg["budget_factor"] * route_cost(cheapest, cost)
    # allowance - reserve = usable, then rounded up to a multiple of 10
    budget = math.ceil(usable / (1 - cfg["reserve_share"]) / 10) * 10
    return {"effort_budget_As": budget,
            "reserve_As": round(budget * cfg["reserve_share"]),
            "time_limit_s": math.ceil(cfg["time_limit_factor"] * route_time_s(scenario, cheapest))}


def generate(cfg: dict, seed: int, per_m: pd.DataFrame) -> tuple[list[dict], Counter]:
    """`missions_per_seed` accepted scenarios for one seed, plus why others were rejected."""
    rng = np.random.default_rng(seed)
    kept, rejected = [], Counter()
    for attempt in range(1, cfg["max_attempts_per_seed"] + 1):
        if len(kept) == cfg["missions_per_seed"]:
            break
        name = f"grid{cfg['columns']}x{cfg['rows']}_s{seed}_m{len(kept)}"
        data = {"name": name,
                "description": (f"Constructed grid scenario, seed {seed}, attempt {attempt} "
                                "(scripts/make_grid_scenarios.py, configs/grids.yaml)."),
                **random_grid(cfg, rng)}
        scenario = parse_scenario(data)
        if len(scenario.allowed_edges) > cfg["max_variables"]:
            rejected["too many variables"] += 1
            continue
        cost = interim_edge_costs(scenario, per_m)
        limits = set_limits(scenario, cfg, cost)
        if limits is None:
            rejected["no route through the waypoints"] += 1
            continue
        data["mission"].update(limits)
        scenario = parse_scenario(data)
        # The exact solver must confirm a valid route under the final limits.
        valid = feasible_routes(scenario, cost)
        if len(valid) < cfg["min_valid_routes"]:
            rejected["too few valid routes within the limits"] += 1
            continue
        kept.append(data)
    if len(kept) < cfg["missions_per_seed"]:
        raise RuntimeError(f"seed {seed}: only {len(kept)} missions after "
                           f"{cfg['max_attempts_per_seed']} attempts ({dict(rejected)})")
    return kept, rejected


def to_yaml(data: dict) -> str:
    """Write a scenario dictionary in the same compact style as the hand-written files."""
    m = data["mission"]
    lines = ["# CONSTRUCTED SCENARIO (our own design, documented). Not a real geographic path.",
             "# GENERATED by scripts/make_grid_scenarios.py from configs/grids.yaml. Do not edit.",
             f"name: {data['name']}",
             f"description: \"{data['description']}\"",
             "", "nodes:"]
    # Quotes around names keep YAML from reading a name such as ON as true.
    lines += [f"  \"{k}\": {{x: {v['x']}, y: {v['y']}}}" for k, v in data["nodes"].items()]
    lines += ["", "edges:"]
    lines += [f"  - {{from: \"{e['from']}\", to: \"{e['to']}\", terrain: {e['terrain']}, "
              f"blocked: {'true' if e['blocked'] else 'false'}}}" for e in data["edges"]]
    waypoints = ", ".join(f"\"{w}\"" for w in m["waypoints"])
    lines += ["", "mission:",
              f"  start: \"{m['start']}\"",
              f"  end: \"{m['end']}\"",
              f"  waypoints: [{waypoints}]",
              f"  effort_budget_As: {m['effort_budget_As']}",
              f"  reserve_As: {m['reserve_As']}",
              f"  time_limit_s: {m['time_limit_s']}",
              f"  planned_speed_mps: {m['planned_speed_mps']}"]
    return "\n".join(lines) + "\n"
