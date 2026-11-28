"""The routing problem as a QUBO, and the decoder that checks its bit strings.

Formulation (report Section 6, our own design, documented):

  - one binary variable x_e for every allowed (not blocked) directed edge;
  - H(x) = sum of edge costs x x_e                              (cost)
         + A x sum over nodes (edges out - edges in - b_v)^2    (flow conservation)
         + A x sum over waypoints (edges in - 1)^2              (waypoints)
         + A x sum over opposite pairs x_uv x x_vu              (two-node loops,
                                                  only with forbid_two_cycles)
    with b_v = +1 at the start, -1 at the end, 0 elsewhere. An "opposite pair" is
    two nodes u, v where both edges u>v and v>u are allowed; each pair counts once;
  - by default A is larger than the sum of all edge costs, so that breaking
    either rule always costs more than any saving it could buy. The setting
    penalty_scale can make A smaller; see penalty_weight below.

Why the two-node-loop term (added after the stage 4 validation sweep): going
u>v and straight back v>u enters and leaves both nodes equally often, so flow
conservation costs nothing, and if one of the two is a waypoint the loop also
satisfies the waypoint rule. On validation mission grid3x3_s11_m0 the lowest
value of H was such a selection: a route plus a loop through the waypoint. No
route that visits each node once uses both directions of a pair, so the term adds
exactly 0 to every valid route.

H has NO budget term and NO time term. The mission's budget and time limit are
checked only by the decoder, after measuring. So if the cheapest route is over
budget, it can still be the lowest value of H, and the decoder rejects it.

The penalties still do NOT forbid every invalid selection (for example a loop of
three or more nodes that is separate from the route), so every bit string is
decoded and checked.
"""

from __future__ import annotations

from dataclasses import dataclass

import networkx as nx
from qiskit_optimization import QuadraticProgram
from qiskit_optimization.converters import LinearEqualityToPenalty

from qff.routes import TOLERANCE, route_cost, route_length_m, route_time_s
from qff.scenarios import Scenario

EdgeKey = tuple[str, str]


def variable_edges(scenario: Scenario) -> list[EdgeKey]:
    """The allowed edges, in file order. Variable number i (= qubit i) is edge i."""
    return [e.key for e in scenario.allowed_edges]


def penalty_weight(edge_cost: dict[EdgeKey, float], margin: float, scale: float = 1.0) -> float:
    """A = scale x (sum of all allowed edge costs) + margin, with scale, margin > 0.

    With scale >= 1, A is larger than any saving a broken rule could buy. With
    scale < 1 that argument no longer holds: the lowest value of H may be an
    INVALID selection. A smaller A may be used only after checking every bit
    string (qff.qaoa.exhaustive_check says whether the minimum is still valid).
    """
    if margin <= 0:
        raise ValueError("the margin must be positive")
    if scale <= 0:
        raise ValueError("the penalty scale must be positive")
    if min(edge_cost.values()) < 0:
        raise ValueError("the penalty argument needs nonnegative edge costs")
    return scale * sum(edge_cost.values()) + margin


def opposite_pairs(edges: list[EdgeKey]) -> list[tuple[EdgeKey, EdgeKey]]:
    """Every (u>v, v>u) with BOTH edges in the list, each pair of nodes once."""
    present = set(edges)
    # "u < v" compares the node names; it keeps (A>B, B>A) and drops the mirror
    # image (B>A, A>B), so no pair is counted twice.
    return [((u, v), (v, u)) for u, v in edges if u < v and (v, u) in present]


def build_qubo(scenario: Scenario, edge_cost: dict[EdgeKey, float], weight: float,
               forbid_two_cycles: bool = False) -> QuadraticProgram:
    """Build H(x). Written as a program with equality rules, then turned into penalties.

    Qiskit's converter replaces each rule  "sum = b"  by  weight x (sum - b)^2,
    which is exactly the penalty in the formula above.

    The two-node-loop term is already a product of two variables, so it goes
    straight into the function to minimize. The default (False) is the formula
    used before the freeze, so earlier runs can be reproduced exactly.
    """
    m = scenario.mission
    edges = variable_edges(scenario)
    name = {e: f"x_{e[0]}_{e[1]}" for e in edges}

    program = QuadraticProgram(scenario.name)
    for e in edges:
        program.binary_var(name[e])
    # x_uv x x_vu is 1 only when BOTH directions are selected: then H grows by weight.
    loops = ({(name[a], name[b]): weight for a, b in opposite_pairs(edges)}
             if forbid_two_cycles else {})
    program.minimize(linear={name[e]: edge_cost[e] for e in edges}, quadratic=loops)

    for v in scenario.nodes:
        # +1 for every edge leaving v, -1 for every edge entering it
        flow = {name[e]: (1 if e[0] == v else -1) for e in edges if v in e}
        b = 1 if v == m.start else -1 if v == m.end else 0
        if flow:  # a node with no allowed edge has nothing to balance
            program.linear_constraint(flow, "==", b, f"flow_{v}")
    for w in m.waypoints:
        entering = {name[e]: 1 for e in edges if e[1] == w}
        program.linear_constraint(entering, "==", 1, f"waypoint_{w}")

    return LinearEqualityToPenalty(penalty=weight).convert(program)


def bits_from_label(label: str) -> list[int]:
    """Qiskit writes qubit 0 at the RIGHT end of a bit string; reverse it."""
    return [int(character) for character in reversed(label)]


# ------------------------------------------------------------------ decoder
# Violation types, in the order of report Table 6.2.
VIOLATIONS = ("broken_route", "branching", "cycle_on_route", "detached_cycle",
              "other_unused_edges", "missed_waypoint", "blocked_edge",
              "over_budget", "over_time")


@dataclass(frozen=True)
class Decoded:
    walk: tuple[str, ...]          # nodes followed from the start
    reaches_end: bool
    violations: tuple[str, ...]    # empty means the selection is a valid route
    cost_As: float | None          # only when the walk reaches the end
    length_m: float | None
    time_s: float | None

    @property
    def valid(self) -> bool:
        return not self.violations


def decode(scenario: Scenario, selected: set[EdgeKey],
           edge_cost: dict[EdgeKey, float]) -> Decoded:
    """Turn a set of selected edges into a route and list every rule it breaks.

    `edge_cost` holds the PREDICTED costs (here: interim). Nothing is repaired.
    """
    m = scenario.mission
    found: set[str] = set()

    # 1. Follow the selected edges from the start.
    walk = [m.start]
    used: set[EdgeKey] = set()
    while walk[-1] != m.end:
        out = sorted(e for e in selected if e[0] == walk[-1])
        if not out:
            found.add("broken_route")
            break
        if len(out) > 1:
            found.add("branching")
            break
        used.add(out[0])
        if out[0][1] in walk:
            found.add("cycle_on_route")
            break
        walk.append(out[0][1])
    reaches_end = walk[-1] == m.end

    # 2. Loops anywhere in the selection. A "strongly connected component" with
    #    two or more nodes is a group where you can go round and come back.
    chosen = nx.DiGraph(list(selected))
    loops = [c for c in nx.strongly_connected_components(chosen) if len(c) > 1]
    for loop in loops:
        found.add("cycle_on_route" if loop & set(walk) else "detached_cycle")
    # 3. Selected edges that are neither on the walk nor part of a loop.
    if any(not any(u in loop and v in loop for loop in loops) for u, v in selected - used):
        found.add("other_unused_edges")

    # 4. Mission rules.
    if not set(m.waypoints) <= set(walk):
        found.add("missed_waypoint")
    if any(scenario.edge(*e).blocked for e in selected):
        found.add("blocked_edge")  # impossible by construction, checked anyway

    cost = length = time = None
    # Cost, budget and time only make sense for a complete route without repeats.
    if reaches_end and "blocked_edge" not in found:
        cost = route_cost(walk, edge_cost)
        length = route_length_m(scenario, walk)
        time = route_time_s(scenario, walk)
        if cost > m.usable_budget_As + TOLERANCE:
            found.add("over_budget")
        if time > m.time_limit_s + TOLERANCE:
            found.add("over_time")

    ordered = tuple(v for v in VIOLATIONS if v in found)
    return Decoded(tuple(walk), reaches_end, ordered, cost, length, time)
