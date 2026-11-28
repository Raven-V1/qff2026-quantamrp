"""Exhaustive check of the QUBO with the two-node-loop penalty, VALIDATION only.

    python scripts/check_exhaustive.py

Runs NO QAOA. For each validation mission of configs/mission_split.yaml it
evaluates H on all 2^n bit strings with penalty_scale 1.0 and forbid_two_cycles
on, and reports the string(s) with the lowest H: is that a valid route? Test
missions are refused. Costs are INTERIM; the route graphs are constructed
scenarios.

Writes results/dev/frozen_validation/exhaustive_check.json and a run record.
Exits with code 1 if the minimum is invalid on any mission.
"""

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import COST_LABEL, interim_cost_per_m, interim_edge_costs  # noqa: E402
from qff.provenance import git_state, sha256_file, write_run_record  # noqa: E402
from qff.qaoa import decode_bits, try_all_bit_strings  # noqa: E402
from qff.qubo import opposite_pairs, penalty_weight, variable_edges  # noqa: E402
from qff.routes import feasible_routes, route_cost  # noqa: E402
from qff.runs import write_json_last  # noqa: E402
from qff.scenarios import SCENARIO_NOTE, load_scenario, validate  # noqa: E402
from qff.sweep import check_validation_only  # noqa: E402

# The formulation being checked (Carlos's stage 5 decisions).
PENALTY_SCALE = 1.0
FORBID_TWO_CYCLES = True
OUT = ROOT / "results/dev/frozen_validation/exhaustive_check.json"
SEGMENTS = ROOT / "results/dev/segments.csv"


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def describe(scenario, bits: list[int], cost: dict) -> dict:
    """One bit string in words: its edges, and what the decoder says about it."""
    decoded = decode_bits(scenario, bits, cost)
    selected = [e for e, bit in zip(variable_edges(scenario), bits) if bit]
    return {"selected_edges": [f"{u}>{v}" for u, v in selected],
            "sum_of_selected_costs_As": sum(cost[e] for e in selected),
            "valid": decoded.valid, "violations": list(decoded.violations),
            "walk": " ".join(decoded.walk)}


def main() -> None:
    split = yaml.safe_load((ROOT / "configs/mission_split.yaml").read_text())
    margin = yaml.safe_load((ROOT / "configs/qaoa.yaml").read_text())["penalty_margin"]
    missions = split["validation"]
    check_validation_only(missions, split)  # before any scenario file is opened
    state = git_state(ROOT)
    per_m = interim_cost_per_m(SEGMENTS)

    results, files = [], []
    print(f"Exhaustive check, VALIDATION missions, {COST_LABEL.upper()} costs, "
          f"{SCENARIO_NOTE.lower()}.")
    print(f"penalty_scale {PENALTY_SCALE}, forbid_two_cycles {FORBID_TWO_CYCLES}")
    for name in missions:
        path = ROOT / "configs/scenarios/grid" / f"{name}.yaml"
        files.append(rel(path))
        scenario = load_scenario(path)
        problems = [c.name for c in validate(scenario) if not c.ok]
        if scenario.name != name or problems:
            sys.exit(f"{name} rejected: {problems or 'name differs from the file name'}")
        cost = interim_edge_costs(scenario, per_m)
        weight = penalty_weight(cost, margin, PENALTY_SCALE)
        valid, minimum, strings = try_all_bit_strings(scenario, cost, weight, FORBID_TWO_CYCLES)
        minima = [describe(scenario, bits, cost) for bits in strings]
        routes = sorted((route_cost(r, cost), " ".join(r)) for r in feasible_routes(scenario, cost))
        all_valid = all(m["valid"] for m in minima)
        results.append({
            "mission": name, "qubits": len(variable_edges(scenario)),
            "penalty_weight_A": weight,
            "opposite_pairs": [f"{a[0]}<->{a[1]}"
                               for a, _ in opposite_pairs(variable_edges(scenario))],
            "bit_strings": 2 ** len(variable_edges(scenario)), "valid_bit_strings": valid,
            "valid_routes": [{"route": walk, "cost_As": c} for c, walk in routes],
            "qubo_minimum": minimum, "qubo_minimum_count": len(minima),
            "qubo_minimum_is_valid": all_valid, "minima": minima})
        print(f"\n{name}: A = {weight:.1f}, {valid} of {results[-1]['bit_strings']} strings valid")
        print("  valid routes: " + " | ".join(f"{walk} = {c:.1f}" for c, walk in routes))
        for m in minima:
            verdict = "VALID" if m["valid"] else f"INVALID ({', '.join(m['violations'])})"
            what = m["walk"] if m["valid"] else "edges " + " ".join(m["selected_edges"])
            print(f"  QUBO minimum H = {minimum:.1f}: {what}   {verdict}")

    passed = all(r["qubo_minimum_is_valid"] for r in results)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    write_json_last(OUT, {"note": SCENARIO_NOTE, "cost_label": COST_LABEL,
                          "penalty_scale": PENALTY_SCALE,
                          "forbid_two_cycles": FORBID_TWO_CYCLES,
                          "all_minima_valid": passed, "missions": results})
    print(f"\nQUBO minimum valid on {sum(r['qubo_minimum_is_valid'] for r in results)} of "
          f"{len(results)} validation missions: {'PASS' if passed else 'FAIL, do not freeze'}")
    write_run_record(ROOT, "scripts/check_exhaustive.py",
                     configs=["configs/qaoa.yaml", "configs/mission_split.yaml", *files],
                     outputs=[rel(OUT)], repo=state,
                     extra={"penalty_scale": PENALTY_SCALE,
                            "forbid_two_cycles": FORBID_TWO_CYCLES, "cost_label": COST_LABEL,
                            "input_sha256": {rel(SEGMENTS): sha256_file(SEGMENTS)}})
    if not passed:
        sys.exit(1)


if __name__ == "__main__":
    main()
