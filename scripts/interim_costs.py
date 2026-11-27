"""Write the INTERIM edge costs of every scenario.

    python scripts/interim_costs.py

Interim means: used for development until the final predictor is chosen.
cost = (training-median charge per metre of the terrain) x (edge length), from
training segments only (src/qff/costs.py).

Writes
    results/dev/interim_cost_per_m.csv    the five rates and what they rest on
    results/dev/interim_edge_costs.csv    every edge of every scenario
and prints, per scenario, the cheapest and the shortest valid route.
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import COST_LABEL, interim_cost_per_m, interim_edge_costs  # noqa: E402
from qff.provenance import sha256_file, write_run_record  # noqa: E402
from qff.routes import best_route, feasible_routes, route_cost, route_length_m  # noqa: E402
from qff.scenarios import load_scenario  # noqa: E402


def main() -> None:
    segments = ROOT / "results/dev/segments.csv"
    per_m = interim_cost_per_m(segments)
    rates = per_m.round(6).assign(cost_label=COST_LABEL)
    rates.to_csv(ROOT / "results/dev/interim_cost_per_m.csv")

    files = sorted((ROOT / "configs/scenarios").rglob("*.yaml"))
    rows, summary = [], []
    for path in files:
        s = load_scenario(path)
        cost = interim_edge_costs(s, per_m)
        for e in s.edges:
            rows.append({
                "scenario": s.name, "from": e.source, "to": e.target, "terrain": e.terrain,
                "length_m": round(e.length_m, 6), "blocked": e.blocked,
                "charge_per_m_As": round(float(per_m.loc[e.terrain, "charge_per_m_As"]), 6),
                # a blocked edge cannot be used, so it has no cost
                "cost_As": None if e.blocked else round(cost[e.key], 6),
                "cost_label": COST_LABEL,
            })
        best = best_route(s, cost)
        valid = feasible_routes(s, cost)
        shortest = min(valid, key=lambda r: (route_length_m(s, r), r)) if valid else None
        summary.append({
            "scenario": s.name,
            "valid": len(valid),
            "cheapest (interim)": " ".join(best) if best else "none",
            "cost A·s": round(route_cost(best, cost), 1) if best else None,
            "shortest": " ".join(shortest) if shortest else "none",
            "shortest cost A·s": round(route_cost(shortest, cost), 1) if shortest else None,
        })

    pd.DataFrame(rows).to_csv(ROOT / "results/dev/interim_edge_costs.csv", index=False)

    pd.set_option("display.width", 200)
    print("INTERIM cost per metre (A·s/m, presumed units), moving TRAINING segments only:")
    print(per_m.round(2).to_string(), "\n")
    print("INTERIM routes within budget and time:")
    print(pd.DataFrame(summary).to_string(index=False))

    write_run_record(ROOT, "scripts/interim_costs.py",
                     configs=[str(p.relative_to(ROOT)) for p in files],
                     outputs=["results/dev/interim_cost_per_m.csv",
                              "results/dev/interim_edge_costs.csv"],
                     extra={"cost_label": COST_LABEL,
                            "input_sha256": {"results/dev/segments.csv": sha256_file(segments)}})


if __name__ == "__main__":
    main()
