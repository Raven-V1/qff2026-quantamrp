"""Edge costs and routes under the FROZEN predictor, VALIDATION missions only.

    python scripts/predicted_costs.py

Runs no QAOA and changes no scenario file. Budgets and time limits are exactly as
generated: a mission with no route within them is reported as "no feasible route".
Test missions are refused. The route graphs are constructed scenarios.

Writes
    results/dev/predicted_edge_costs.csv       frozen rate x length for every edge
    results/dev/predicted_routes_validation.csv  every route within the time limit, with
                                               predicted and interim cost
    results/dev/cost_sensitivity_validation.csv  the same missions and budgets under
                                               other rates (declared before computing
                                               it; used for no choice)
and a run record in evidence/runs/.
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import (PREDICTED_LABEL, frozen_edge_costs, interim_cost_per_m,  # noqa: E402
                       interim_edge_costs, load_predictor, predicted_edge_costs)
from qff.provenance import git_state, sha256_file, write_run_record  # noqa: E402
from qff.routes import (NO_FEASIBLE_ROUTE, best_route, feasible_routes, route_cost,  # noqa: E402
                        route_length_m, route_time_s)
from qff.scenarios import SCENARIO_NOTE, TERRAINS, load_scenario, validate  # noqa: E402
from qff.sweep import check_validation_only  # noqa: E402

PREDICTOR = "configs/predictor.yaml"
SEGMENTS = "results/dev/segments.csv"
EDGE_RATES = "results/dev/predictor_edge_rates.csv"  # written by select_predictor.py
# Rate sources of the sensitivity table. Only the frozen one is used by the planner.
SENSITIVITY = ("linear_txd", "terrain_mean")
OUTPUTS = ("results/dev/predicted_edge_costs.csv",
           "results/dev/predicted_routes_validation.csv",
           "results/dev/cost_sensitivity_validation.csv")


def rates_from_selection(table: pd.DataFrame, model: str) -> dict:
    """One rate per terrain: the mean over seeds of a candidate's edge rates."""
    own = table[table["model"] == model]
    if own.empty:
        sys.exit(f"{EDGE_RATES} has no rates for {model}")
    return own.groupby("terrain")["rate_As_per_m"].mean().to_dict()


def main() -> None:
    split = yaml.safe_load((ROOT / "configs/mission_split.yaml").read_text())
    missions = split["validation"]
    check_validation_only(missions, split)  # before any scenario file is opened
    state = git_state(ROOT)
    predictor = load_predictor(ROOT / PREDICTOR)
    frozen = predictor["rate_As_per_m"]
    selection = pd.read_csv(ROOT / EDGE_RATES)
    # The frozen numbers must be the ones the selection run produced.
    computed = rates_from_selection(selection, predictor["model"])
    off = {t: (frozen[t], computed[t]) for t in TERRAINS if abs(frozen[t] - computed[t]) > 2e-6}
    if off:
        sys.exit(f"{PREDICTOR} disagrees with {EDGE_RATES}: {off}")
    per_m = interim_cost_per_m(ROOT / SEGMENTS)
    interim_rates = per_m["charge_per_m_As"].to_dict()
    others = {name: rates_from_selection(selection, name) for name in SENSITIVITY}

    print(f"VALIDATION missions, {PREDICTED_LABEL.upper()} costs ({predictor['model']}, frozen), "
          f"{SCENARIO_NOTE.lower()}.")
    print("Rates A·s/m  predicted: " + ", ".join(f"{t} {frozen[t]:.2f}" for t in TERRAINS))
    print("             interim:   " + ", ".join(f"{t} {interim_rates[t]:.2f}" for t in TERRAINS))

    edge_rows, route_rows, other_rows, files = [], [], [], []
    for name in missions:
        path = ROOT / "configs/scenarios/grid" / f"{name}.yaml"
        files.append(str(path.relative_to(ROOT)))
        s = load_scenario(path)
        problems = [c.name for c in validate(s) if not c.ok]
        if s.name != name or problems:
            sys.exit(f"{name} rejected: {problems or 'name differs from the file name'}")
        predicted = frozen_edge_costs(s, predictor)
        interim = interim_edge_costs(s, per_m)
        budget = s.mission.usable_budget_As
        for e in s.edges:
            edge_rows.append({
                "scenario": name, "note": SCENARIO_NOTE, "from": e.source, "to": e.target,
                "terrain": e.terrain, "length_m": round(e.length_m, 6), "blocked": e.blocked,
                "predictor": predictor["model"], "rate_As_per_m": frozen[e.terrain],
                # a blocked edge cannot be used, so it has no cost
                "cost_As": None if e.blocked else round(predicted[e.key], 6),
                "interim_cost_As": None if e.blocked else round(interim[e.key], 6),
                "cost_label": PREDICTED_LABEL})

        candidates = feasible_routes(s)  # waypoints and time limit, budget not yet checked
        valid = {"predicted": feasible_routes(s, predicted),
                 "interim": feasible_routes(s, interim)}
        best = {"predicted": best_route(s, predicted), "interim": best_route(s, interim)}
        for route in sorted(candidates, key=lambda r: (route_cost(r, predicted), r)):
            route_rows.append({
                "scenario": name, "note": SCENARIO_NOTE, "route": " ".join(route),
                "length_m": round(route_length_m(s, route), 6),
                "time_s": round(route_time_s(s, route), 6), "time_limit_s": s.mission.time_limit_s,
                "usable_budget_As": budget,
                "predicted_cost_As": round(route_cost(route, predicted), 6),
                "valid_predicted": route in valid["predicted"],
                "cheapest_valid_predicted": route == best["predicted"],
                "interim_cost_As": round(route_cost(route, interim), 6),
                "valid_interim": route in valid["interim"],
                "cheapest_valid_interim": route == best["interim"]})

        print(f"\n{name}: usable budget {budget:g} A·s, {len(candidates)} route(s) through the "
              f"waypoints within the time limit")
        for r in sorted(candidates, key=lambda r: (route_cost(r, predicted), r)):
            cells = []
            for label, cost in (("predicted", predicted), ("interim", interim)):
                value = route_cost(r, cost)
                verdict = ("valid" if r in valid[label]
                           else f"over budget by {value - budget:.1f}")
                cells.append(f"{label} {value:7.1f} ({verdict})")
            print(f"  {' '.join(r):14s} " + "   ".join(cells))
        text = {k: " ".join(v) if v else NO_FEASIBLE_ROUTE for k, v in best.items()}
        print(f"  valid routes: predicted {len(valid['predicted'])}, interim "
              f"{len(valid['interim'])}")
        print(f"  cheapest valid, predicted: {text['predicted']}")
        print(f"  cheapest valid, interim:   {text['interim']}")
        print(f"  differ: {'yes' if text['predicted'] != text['interim'] else 'no'}")

        sources = {f"{predictor['model']} (frozen)": predicted,
                   **{m: predicted_edge_costs(s, rates) for m, rates in others.items()},
                   "interim": interim}
        for source, cost in sources.items():
            routes, cheapest = feasible_routes(s, cost), best_route(s, cost)
            other_rows.append({
                "scenario": name, "note": SCENARIO_NOTE, "rates": source,
                "usable_budget_As": budget, "routes_within_time": len(candidates),
                "valid_routes": len(routes),
                "cheapest_valid_route": " ".join(cheapest) if cheapest else NO_FEASIBLE_ROUTE,
                "cost_As": round(route_cost(cheapest, cost), 6) if cheapest else None,
                "lowest_cost_ignoring_budget_As":
                    round(min(route_cost(r, cost) for r in candidates), 6)})

    for path, rows in zip(OUTPUTS, (edge_rows, route_rows, other_rows)):
        pd.DataFrame(rows).to_csv(ROOT / path, index=False)

    pd.set_option("display.width", 220)
    shown = pd.DataFrame(other_rows)[["scenario", "rates", "usable_budget_As", "valid_routes",
                                      "cheapest_valid_route", "cost_As"]]
    print("\nSENSITIVITY (same fixed budgets; exact solver; used for no choice):")
    print(shown.round(1).to_string(index=False, na_rep="-"))

    write_run_record(
        ROOT, "scripts/predicted_costs.py",
        configs=[PREDICTOR, "configs/mission_split.yaml", *files], outputs=list(OUTPUTS),
        repo=state, extra={"cost_label": PREDICTED_LABEL, "missions": missions,
                           "sensitivity_rates": list(SENSITIVITY),
                           "input_sha256": {p: sha256_file(ROOT / p)
                                            for p in (SEGMENTS, EDGE_RATES)}})


if __name__ == "__main__":
    main()
