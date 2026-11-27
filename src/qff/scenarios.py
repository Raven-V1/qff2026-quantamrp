"""Route scenarios: load one YAML file, compute edge lengths, build and check the graph.

Every scenario is CONSTRUCTED by us (our own design, documented). It is not a
real map, and its edges are not recorded paths. Only the five terrain classes
measured in BorealTC may appear on edges.

One YAML file in configs/scenarios/ is the single source of truth. Validation
tables, figures, edge costs and the GraphML export are all generated from it.

File format (all coordinates in metres):

    name: demo
    description: free text
    nodes:
      A: {x: 0, y: 0}
      B: {x: 10, y: 0, label: Door}      # label is optional
    edges:                               # each entry is ONE directed edge
      - {from: A, to: B, terrain: SNOW, blocked: false}
    mission:
      start: A
      end: B
      waypoints: []
      effort_budget_As: 500              # allowance, in the cost proxy's unit
      reserve_As: 50                     # part of the allowance that must stay unused
      time_limit_s: 120
      planned_speed_mps: 0.25            # scenario assumption: travel time = length / speed

Edge lengths are never typed. They are computed from the node coordinates.
A two-way connection is written as two edges, one in each direction.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

import networkx as nx
import yaml

# The only terrain classes measured in the official BorealTC subset.
TERRAINS = ("ASPHALT", "FLOORING", "ICE", "SANDY_LOAM", "SNOW")

# Largest number of binary variables we plan to simulate with QAOA.
DEFAULT_MAX_VARIABLES = 16

SCENARIO_NOTE = "Constructed scenario, not a real geographic path"

# Letters and digits only, so that names such as x_A_B are never ambiguous.
NODE_ID = re.compile(r"[A-Za-z0-9]+")


class ScenarioError(ValueError):
    """The file cannot be read as a scenario at all (wrong format)."""


# A "frozen dataclass" is a small read-only record: Python writes __init__ for us.
@dataclass(frozen=True)
class Node:
    x: float
    y: float
    label: str = ""


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    terrain: str
    blocked: bool
    length_m: float  # computed from the node coordinates, never read from the file

    @property
    def key(self) -> tuple[str, str]:
        return (self.source, self.target)

    @property
    def name(self) -> str:
        return f"{self.source}->{self.target}"


@dataclass(frozen=True)
class Mission:
    start: str
    end: str
    waypoints: tuple[str, ...]
    effort_budget_As: float
    reserve_As: float
    time_limit_s: float
    planned_speed_mps: float

    @property
    def usable_budget_As(self) -> float:
        """Our definition: what the route may spend = allowance minus reserve."""
        return self.effort_budget_As - self.reserve_As


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str
    nodes: dict[str, Node]
    edges: tuple[Edge, ...]
    mission: Mission

    @property
    def allowed_edges(self) -> list[Edge]:
        """Edges that are not blocked. Each one becomes one binary variable."""
        return [e for e in self.edges if not e.blocked]

    def edge(self, source: str, target: str) -> Edge:
        for e in self.edges:
            if e.key == (source, target):
                return e
        raise KeyError(f"no edge {source}->{target}")


# ------------------------------------------------------------------ loading
class _StrictLoader(yaml.SafeLoader):
    """YAML loader that refuses repeated keys.

    The normal loader silently keeps the last one, so a node typed twice would
    disappear without any message.
    """


def _no_duplicate_keys(loader: _StrictLoader, node: yaml.MappingNode, deep: bool = False) -> dict:
    keys = [loader.construct_object(k, deep=deep) for k, _ in node.value]
    repeated = sorted({str(k) for k in keys if keys.count(k) > 1})
    if repeated:
        raise ScenarioError(f"line {node.start_mark.line + 1}: key written twice: {', '.join(repeated)}")
    return loader.construct_mapping(node, deep=deep)


# Tell the loader to use our function every time it builds a {key: value} block.
_StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _no_duplicate_keys)


def _require_keys(data: object, where: str, required: set[str], optional: set[str] = frozenset()) -> dict:
    """Check that `data` is a mapping with exactly the expected keys."""
    if not isinstance(data, dict):
        raise ScenarioError(f"{where}: expected a block of 'key: value' lines")
    missing = required - set(data)
    unknown = set(data) - required - set(optional)
    if missing:
        raise ScenarioError(f"{where}: missing {', '.join(sorted(missing))}")
    if unknown:
        raise ScenarioError(f"{where}: unknown key {', '.join(sorted(map(str, unknown)))} "
                            "(note: edge lengths are computed, never typed)")
    return data


def _number(value: object, where: str) -> float:
    # In Python True counts as a number, so booleans are rejected explicitly.
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ScenarioError(f"{where}: expected a number, got {value!r}")
    return float(value)


def _node_id(value: object, where: str) -> str:
    if not isinstance(value, str) or not NODE_ID.fullmatch(value):
        raise ScenarioError(f"{where}: node names must be letters and digits (quote names "
                            f"such as 'ON' or '1'), got {value!r}")
    return value


def parse_scenario(data: dict) -> Scenario:
    """Turn the dictionary read from YAML into a Scenario, computing edge lengths."""
    _require_keys(data, "file", {"name", "nodes", "edges", "mission"}, {"description"})

    nodes = {}
    if not isinstance(data["nodes"], dict) or not data["nodes"]:
        raise ScenarioError("nodes: expected at least one node")
    for raw_id, spec in data["nodes"].items():
        node_id = _node_id(raw_id, "nodes")
        _require_keys(spec, f"node {node_id}", {"x", "y"}, {"label"})
        nodes[node_id] = Node(_number(spec["x"], f"node {node_id} x"),
                              _number(spec["y"], f"node {node_id} y"),
                              str(spec.get("label", "")))

    edges = []
    seen = set()
    if not isinstance(data["edges"], list) or not data["edges"]:
        raise ScenarioError("edges: expected a list with at least one edge")
    for i, spec in enumerate(data["edges"], start=1):
        where = f"edge number {i}"
        _require_keys(spec, where, {"from", "to", "terrain", "blocked"})
        source, target = _node_id(spec["from"], where), _node_id(spec["to"], where)
        for end in (source, target):
            if end not in nodes:
                raise ScenarioError(f"{where}: node {end} is not listed under nodes")
        if source == target:
            raise ScenarioError(f"{where}: an edge cannot start and end at the same node")
        if (source, target) in seen:
            raise ScenarioError(f"{where}: edge {source}->{target} is listed twice")
        seen.add((source, target))
        if not isinstance(spec["blocked"], bool):
            raise ScenarioError(f"{where}: blocked must be true or false, got {spec['blocked']!r}")
        # Straight-line distance between the two nodes (Pythagoras).
        length = math.hypot(nodes[target].x - nodes[source].x, nodes[target].y - nodes[source].y)
        if length <= 0:
            raise ScenarioError(f"{where}: nodes {source} and {target} are at the same position")
        edges.append(Edge(source, target, str(spec["terrain"]), spec["blocked"], length))

    m = _require_keys(data["mission"], "mission", {
        "start", "end", "waypoints", "effort_budget_As", "reserve_As",
        "time_limit_s", "planned_speed_mps"})
    if not isinstance(m["waypoints"], list):
        raise ScenarioError("mission waypoints: expected a list, for example [C] or []")
    mission = Mission(
        start=_node_id(m["start"], "mission start"),
        end=_node_id(m["end"], "mission end"),
        waypoints=tuple(_node_id(w, "mission waypoints") for w in m["waypoints"]),
        **{k: _number(m[k], f"mission {k}") for k in
           ("effort_budget_As", "reserve_As", "time_limit_s", "planned_speed_mps")},
    )
    return Scenario(str(data["name"]), str(data.get("description", "")), nodes, tuple(edges), mission)


def load_scenario(path: str | Path) -> Scenario:
    try:
        data = yaml.load(Path(path).read_text(encoding="utf-8"), Loader=_StrictLoader)
    except yaml.YAMLError as err:
        raise ScenarioError(f"not valid YAML: {err}") from err
    return parse_scenario(data)


# ------------------------------------------------------------------ graph
def build_graph(scenario: Scenario, include_blocked: bool = False) -> nx.DiGraph:
    """Directed graph of the scenario. By default blocked edges are left out."""
    graph = nx.DiGraph(name=scenario.name)
    for node_id, node in scenario.nodes.items():
        graph.add_node(node_id, x=node.x, y=node.y, label=node.label)
    for e in scenario.edges:
        if include_blocked or not e.blocked:
            graph.add_edge(e.source, e.target, terrain=e.terrain, blocked=e.blocked,
                           length_m=e.length_m)
    return graph


# ------------------------------------------------------------------ checks
@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


def validate(scenario: Scenario, max_variables: int = DEFAULT_MAX_VARIABLES) -> list[Check]:
    """All checks on a scenario. The file is accepted only if every one passes."""
    from qff.routes import feasible_routes  # imported here to avoid a circular import

    m = scenario.mission
    checks: list[Check] = []

    def check(name: str, ok: bool, detail: str) -> bool:
        checks.append(Check(name, bool(ok), detail))
        return bool(ok)

    bad = sorted({e.terrain for e in scenario.edges} - set(TERRAINS))
    check("terrains", not bad,
          f"unknown terrain: {', '.join(bad)}" if bad else "only the 5 measured classes")

    start_ok = check("start exists", m.start in scenario.nodes, m.start)
    end_ok = check("end exists", m.end in scenario.nodes, m.end)
    check("start differs from end", m.start != m.end, f"{m.start} and {m.end}")

    wp = m.waypoints
    wp_ok = check("waypoints listed correctly",
                  all(w in scenario.nodes for w in wp) and len(set(wp)) == len(wp)
                  and not {m.start, m.end} & set(wp),
                  ", ".join(wp) if wp else "none")

    check("mission numbers",
          m.effort_budget_As > 0 and 0 <= m.reserve_As < m.effort_budget_As
          and m.time_limit_s > 0 and m.planned_speed_mps > 0,
          f"budget {m.effort_budget_As:g}, reserve {m.reserve_As:g}, "
          f"time limit {m.time_limit_s:g} s, speed {m.planned_speed_mps:g} m/s")

    if start_ok and end_ok and wp_ok:
        graph = build_graph(scenario)  # without blocked edges
        reachable = nx.descendants(graph, m.start) | {m.start}
        missing = [w for w in wp if w not in reachable]
        check("waypoints reachable from start", not missing,
              f"not reachable: {', '.join(missing)}" if missing else "all reachable")
        check("end reachable from start", m.end in reachable,
              "reachable" if m.end in reachable else "no way without blocked edges")
        # Reachable one by one is not enough: one route must visit all of them.
        routes = feasible_routes(scenario)  # simple routes within the time limit
        check("a route exists (all waypoints, no repeats, within time)", routes,
              f"{len(routes)} route(s)" if routes else "none")

    n = len(scenario.allowed_edges)
    check("decision variables", n <= max_variables,
          f"{n} (one per allowed directed edge; limit {max_variables})")
    return checks
