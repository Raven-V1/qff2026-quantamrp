"""Exhaustive check of the QUBO with the two-node-loop penalty.

    python scripts/check_exhaustive.py                      # interim costs (stage 5)
    python scripts/check_exhaustive.py --costs predicted    # frozen predictor
    python scripts/check_exhaustive.py --stage9             # TEST missions, frozen predictor

Runs NO QAOA. For each validation mission of configs/mission_split.yaml it
evaluates H on all 2^n bit strings with penalty_scale 1.0 and forbid_two_cycles
on, and reports the string(s) with the lowest H: is that a valid route? Test
missions are refused. The route graphs are constructed scenarios.

A mission passes if (a) feasible routes exist and the lowest H is a valid route,
or (b) no route is feasible under the costs used; then the violations of the
lowest H are reported (H has no budget term, so "over budget" is expected).
Loops of three or more nodes carry no penalty, so a minimum may be invalid.

With --stage9 the TEST missions are checked with predicted costs, into
results/test/exhaustive_check_predicted.json. There a FAIL is a result to report
(exit code 0), the git tree must be clean and the file is never overwritten.

Writes results/dev/frozen_validation/exhaustive_check.json (interim) or
exhaustive_check_predicted.json, and a run record.
Exits with code 1 if any mission fails.
"""

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import (COST_LABEL, PREDICTED_LABEL, frozen_edge_costs,  # noqa: E402
                       interim_cost_per_m, interim_edge_costs, load_predictor)
from qff.evaluator import (check_missions, load_config, mission_path,  # noqa: E402
                           require_frozen)
from qff.planning import cost_labels  # noqa: E402
from qff.provenance import git_state, sha256_file, write_run_record  # noqa: E402
from qff.qaoa import decode_bits, judge_minimum, try_all_bit_strings  # noqa: E402
from qff.qubo import opposite_pairs, penalty_weight, variable_edges  # noqa: E402
from qff.routes import NO_FEASIBLE_ROUTE, feasible_routes, route_cost  # noqa: E402
from qff.runs import write_json_last  # noqa: E402
from qff.scenarios import SCENARIO_NOTE, load_scenario, validate  # noqa: E402
from qff.sweep import check_validation_only  # noqa: E402

# The formulation being checked (Carlos's stage 5 decisions).
PENALTY_SCALE = 1.0
FORBID_TWO_CYCLES = True
OUTPUTS = {COST_LABEL: ROOT / "results/dev/frozen_validation/exhaustive_check.json",
           PREDICTED_LABEL:
               ROOT / "results/dev/frozen_validation/exhaustive_check_predicted.json"}
STAGE9_OUTPUT = ROOT / "results/test/exhaustive_check_predicted.json"
PREDICTOR = ROOT / "configs/predictor.yaml"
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
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--costs", choices=(COST_LABEL, PREDICTED_LABEL), default=COST_LABEL)
    parser.add_argument("--stage9", action="store_true",
                        help="check the TEST missions, with predicted costs")
    args = parser.parse_args()
    label = PREDICTED_LABEL if args.stage9 else args.costs
    out = STAGE9_OUTPUT if args.stage9 else OUTPUTS[label]
    # the words written into the file; stage 9 names the frozen predictor
    shown = (cost_labels(load_config(ROOT / "configs/evaluator.yaml"), True)[1]
             if args.stage9 else label)
    mission_set = "test" if args.stage9 else "validation"
    split = yaml.safe_load((ROOT / "configs/mission_split.yaml").read_text())
    margin = yaml.safe_load((ROOT / "configs/qaoa.yaml").read_text())["penalty_margin"]
    missions = split[mission_set]
    if args.stage9:  # before any scenario file is opened
        check_missions(missions, split, stage9=True)
    else:
        check_validation_only(missions, split)
    state = git_state(ROOT)
    if args.stage9:
        require_frozen(ROOT)
        if out.exists():
            sys.exit(f"{out} exists: stage 9 results are not overwritten")
    if label == PREDICTED_LABEL:
        predictor = load_predictor(PREDICTOR)
        costs_of = lambda scenario: frozen_edge_costs(scenario, predictor)
    else:
        per_m = interim_cost_per_m(SEGMENTS)
        costs_of = lambda scenario: interim_edge_costs(scenario, per_m)

    results, judged, files = [], [], []
    print(f"Exhaustive check, {mission_set.upper()} missions, {shown.upper()} costs, "
          f"{SCENARIO_NOTE.lower()}.")
    print(f"penalty_scale {PENALTY_SCALE}, forbid_two_cycles {FORBID_TWO_CYCLES}")
    for name in missions:
        path = mission_path(ROOT, name)
        files.append(rel(path))
        scenario = load_scenario(path)
        problems = [c.name for c in validate(scenario) if not c.ok]
        if scenario.name != name or problems:
            sys.exit(f"{name} rejected: {problems or 'name differs from the file name'}")
        cost = costs_of(scenario)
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
        verdict_of_mission = judge_minimum(bool(routes), minima)
        judged.append(verdict_of_mission)
        if label == PREDICTED_LABEL:  # the interim file keeps its stage 5 layout
            results[-1].update(usable_budget_As=scenario.mission.usable_budget_As,
                               **verdict_of_mission)
        print(f"\n{name}: A = {weight:.1f}, {valid} of {results[-1]['bit_strings']} strings valid")
        print("  valid routes: " + (" | ".join(f"{walk} = {c:.1f}" for c, walk in routes)
                                    or NO_FEASIBLE_ROUTE))
        for m in minima:
            verdict = "VALID" if m["valid"] else f"INVALID ({', '.join(m['violations'])})"
            what = m["walk"] if m["valid"] else "edges " + " ".join(m["selected_edges"])
            print(f"  QUBO minimum H = {minimum:.1f}: {what}   {verdict}")
            if not routes:
                print(f"    walk {m['walk']}: edge costs {m['sum_of_selected_costs_As']:.1f} "
                      f"A·s, usable budget {scenario.mission.usable_budget_As:g} A·s")
        outcome = "PASS" if verdict_of_mission["passes"] else "FAIL"
        extra = ("" if routes else ", only violation is the budget: "
                 + ("yes" if verdict_of_mission["only_violation_is_budget"] else "NO"))
        print(f"  {outcome}, case {verdict_of_mission['case']}{extra}")

    passed = all(v["passes"] for v in judged)
    every_minimum_valid = all(r["qubo_minimum_is_valid"] for r in results)
    out.parent.mkdir(parents=True, exist_ok=True)
    top = {"note": SCENARIO_NOTE, "cost_label": shown, "penalty_scale": PENALTY_SCALE,
           "forbid_two_cycles": FORBID_TWO_CYCLES, "all_minima_valid": every_minimum_valid}
    if label == PREDICTED_LABEL:
        top.update(qubo_has_budget_term=False, all_missions_pass=passed)
    write_json_last(out, {**top, "missions": results})
    print(f"\nQUBO minimum valid on {sum(r['qubo_minimum_is_valid'] for r in results)} of "
          f"{len(results)} {mission_set} missions; "
          f"{sum(not r['valid_routes'] for r in results)} have {NO_FEASIBLE_ROUTE}. "
          f"{sum(v['passes'] for v in judged)} of {len(judged)} pass: "
          f"{'PASS' if passed else 'FAIL'}")
    configs = ["configs/qaoa.yaml", "configs/mission_split.yaml", *files]
    if label == PREDICTED_LABEL:
        configs.append(rel(PREDICTOR))
    write_run_record(ROOT, "scripts/check_exhaustive.py", configs=configs,
                     outputs=[rel(out)], repo=state,
                     extra={"penalty_scale": PENALTY_SCALE,
                            "forbid_two_cycles": FORBID_TWO_CYCLES, "cost_label": shown,
                            "input_sha256": {rel(SEGMENTS): sha256_file(SEGMENTS)}})
    if not passed and not args.stage9:  # in stage 9 a FAIL is reported, not an error
        sys.exit(1)


if __name__ == "__main__":
    main()
