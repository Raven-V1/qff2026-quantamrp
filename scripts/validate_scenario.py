"""Validate scenario files and print their edge tables.

    python scripts/validate_scenario.py configs/scenarios/showcase.yaml [more files]
    python scripts/validate_scenario.py            # every file under configs/scenarios/

Exits with code 1 if any file fails any check, so nothing downstream can use a
broken scenario by accident. `--max-variables` raises the size limit for
scenarios that are only solved classically.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.routes import feasible_routes, route_length_m, route_time_s  # noqa: E402
from qff.scenarios import (DEFAULT_MAX_VARIABLES, SCENARIO_NOTE, Scenario,  # noqa: E402
                           ScenarioError, load_scenario, validate)


def edge_table(scenario: Scenario) -> str:
    """One line per edge; allowed edges are numbered as binary variables."""
    lines = [f"  {'edge':12s} {'terrain':11s} {'length (m)':>10s}  {'blocked':7s}  variable"]
    variable = 0
    for e in scenario.edges:
        name = "-"
        if not e.blocked:
            name = f"{variable}: x_{e.source}_{e.target}"
            variable += 1
        lines.append(f"  {e.name:12s} {e.terrain:11s} {e.length_m:10.2f}  "
                     f"{'yes' if e.blocked else 'no':7s}  {name}")
    return "\n".join(lines)


def report(path: Path, max_variables: int) -> bool:
    """Print everything about one file. Returns True if it is accepted."""
    print(f"=== {path}")
    try:
        scenario = load_scenario(path)
    except (ScenarioError, OSError) as err:
        print(f"  [FAIL] format: {err}\n  REJECTED\n")
        return False

    m = scenario.mission
    print(f"  {scenario.name}: {SCENARIO_NOTE}")
    if scenario.description:
        print(f"  {scenario.description}")
    print(f"  mission: {m.start} -> {m.end}, waypoints {list(m.waypoints) or 'none'}, "
          f"budget {m.effort_budget_As:g} - reserve {m.reserve_As:g} = {m.usable_budget_As:g} A·s, "
          f"time limit {m.time_limit_s:g} s at {m.planned_speed_mps:g} m/s")
    blocked = len(scenario.edges) - len(scenario.allowed_edges)
    print(f"  {len(scenario.nodes)} nodes, {len(scenario.edges)} directed edges, {blocked} blocked\n")
    print(edge_table(scenario), "\n")

    checks = validate(scenario, max_variables)
    for c in checks:
        print(f"  [{'PASS' if c.ok else 'FAIL'}] {c.name}: {c.detail}")
    accepted = all(c.ok for c in checks)
    if accepted:
        routes = feasible_routes(scenario)
        shortest = min(routes, key=lambda r: (route_length_m(scenario, r), r))
        print(f"  shortest route within time: {' -> '.join(shortest)} "
              f"({route_length_m(scenario, shortest):.1f} m, {route_time_s(scenario, shortest):.0f} s)")
    print(f"  {'ACCEPTED' if accepted else 'REJECTED'}\n")
    return accepted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--max-variables", type=int, default=DEFAULT_MAX_VARIABLES)
    args = parser.parse_args()
    files = args.files or sorted((ROOT / "configs/scenarios").rglob("*.yaml"))
    if not files:
        print("No scenario files yet under configs/scenarios/.")
        return
    results = [report(f, args.max_variables) for f in files]
    print(f"{sum(results)} of {len(results)} scenario file(s) accepted.")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
