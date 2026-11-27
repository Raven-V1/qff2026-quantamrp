"""Generate the seeded grid scenarios.

    python scripts/make_grid_scenarios.py

Reads configs/grids.yaml, configs/seeds.yaml and the training segments (for the
interim costs that set each mission's limits). Writes
    configs/scenarios/grid/<name>.yaml     one constructed scenario per mission
    results/dev/grid_scenarios.csv         size and exact interim optimum of each
Old generated grid files are replaced. Validate and draw them with
validate_scenario.py and draw_scenario.py.
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import interim_cost_per_m, interim_edge_costs  # noqa: E402
from qff.grids import generate, to_yaml  # noqa: E402
from qff.provenance import sha256_file, write_run_record  # noqa: E402
from qff.routes import (best_route, feasible_routes, route_cost, route_length_m,  # noqa: E402
                        route_time_s)
from qff.scenarios import load_scenario, validate  # noqa: E402


def main() -> None:
    cfg = yaml.safe_load((ROOT / "configs/grids.yaml").read_text())
    seeds = yaml.safe_load((ROOT / "configs/seeds.yaml").read_text())["seeds"]
    segments = ROOT / "results/dev/segments.csv"
    per_m = interim_cost_per_m(segments)

    out = ROOT / "configs/scenarios/grid"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("grid*_s*_m*.yaml"):  # only files this script generates
        old.unlink()

    rows, written, rejections = [], [], {}
    for seed in seeds:
        scenarios, rejected = generate(cfg, seed, per_m)
        rejections[seed] = dict(rejected)
        for data in scenarios:
            path = out / f"{data['name']}.yaml"
            path.write_text(to_yaml(data), encoding="utf-8")
            written.append(str(path.relative_to(ROOT)))

            # Check the file that was actually written, not the data in memory.
            s = load_scenario(path)
            failed = [c.name for c in validate(s, cfg["max_variables"]) if not c.ok]
            if failed:
                sys.exit(f"{path.name} failed validation: {failed}")
            cost = interim_edge_costs(s, per_m)
            best = best_route(s, cost)
            if best is None:
                sys.exit(f"{path.name}: the exact solver finds no valid route")
            valid = feasible_routes(s, cost)
            shortest = min(valid, key=lambda r: (route_length_m(s, r), r))
            rows.append({
                "scenario": s.name, "seed": seed, "nodes": len(s.nodes), "edges": len(s.edges),
                "variables": len(s.allowed_edges), "start": s.mission.start, "end": s.mission.end,
                "waypoints": " ".join(s.mission.waypoints),
                "routes_within_time": len(feasible_routes(s)), "valid_routes_interim": len(valid),
                "interim_optimal_route": " ".join(best),
                "interim_optimal_cost_As": round(route_cost(best, cost), 3),
                "interim_optimal_time_s": round(route_time_s(s, best), 1),
                "shortest_valid_route": " ".join(shortest),
                "shortest_differs_from_cheapest": route_cost(shortest, cost) > route_cost(best, cost) + 1e-9,
                "usable_budget_As": s.mission.usable_budget_As,
                "time_limit_s": s.mission.time_limit_s,
            })

    table = pd.DataFrame(rows)
    summary = ROOT / "results/dev/grid_scenarios.csv"
    table.to_csv(summary, index=False)

    pd.set_option("display.width", 200)
    print(table[["scenario", "variables", "start", "end", "waypoints", "valid_routes_interim",
                 "interim_optimal_route", "interim_optimal_cost_As",
                 "shortest_differs_from_cheapest"]].to_string(index=False))
    for seed, why in rejections.items():
        print(f"seed {seed}: rejected attempts: {why or 'none'}")
    print(f"{len(table)} scenarios written to {out.relative_to(ROOT)}")

    write_run_record(ROOT, "scripts/make_grid_scenarios.py",
                     configs=["configs/grids.yaml", "configs/seeds.yaml"],
                     outputs=written + ["results/dev/grid_scenarios.csv"],
                     extra={"seeds": seeds, "rejected_attempts": rejections,
                            "interim_cost_per_m_As": per_m["charge_per_m_As"].round(6).to_dict(),
                            "input_sha256": {"results/dev/segments.csv": sha256_file(segments)}})


if __name__ == "__main__":
    main()
