"""One QAOA run on one scenario, compared with the exact classical optimum.

    python scripts/run_qaoa.py                              # settings in configs/qaoa.yaml
    python scripts/run_qaoa.py --scenario FILE --seed 23    # override either one
    python scripts/run_qaoa.py --config configs/qaoa_pre_freeze.yaml   # old settings

Both planners get the same INTERIM edge costs (development only).

Writes results/dev/qaoa/<scenario>_seed<seed>/ (src/qff/runs.py); with the
two-node-loop penalty on, the folder name ends in _no2cycle, so that runs made
without it are never overwritten.
    summary.json   mission, encoding, resources, chosen route, exact optimum, violations
    samples.csv    every measured bit string with its decoded result
    history.csv    energy and angles at every optimizer evaluation
    circuit.qasm   the final transpiled circuit with the tuned angles filled in
    timing.json    run times (differ from run to run, so kept in their own file)
and a run record in evidence/runs/.
"""

import argparse
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import COST_LABEL, interim_cost_per_m, interim_edge_costs  # noqa: E402
from qff.provenance import sha256_file, write_run_record  # noqa: E402
from qff.qaoa import exhaustive_check  # noqa: E402
from qff.routes import (NO_FEASIBLE_ROUTE, TOLERANCE, feasible_routes,  # noqa: E402
                        route_cost)
from qff.runs import RUN_FILES, build_summary, plan, save_run, timing_record  # noqa: E402
from qff.scenarios import SCENARIO_NOTE, load_scenario, validate  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario", type=Path)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/qaoa.yaml")
    args = parser.parse_args()

    config = args.config.resolve()
    settings = yaml.safe_load(config.read_text())
    seeds = yaml.safe_load((ROOT / "configs/seeds.yaml").read_text())["seeds"]
    path = (args.scenario or ROOT / settings["scenario"]).resolve()
    seed = args.seed if args.seed is not None else settings["seed"]
    if seed not in seeds:
        sys.exit(f"seed {seed} is not one of the official seeds {seeds}")

    scenario = load_scenario(path)
    problems = [c.name for c in validate(scenario) if not c.ok]
    if problems:
        sys.exit(f"scenario rejected by the validator: {problems}")
    segments = ROOT / "results/dev/segments.csv"
    cost = interim_edge_costs(scenario, interim_cost_per_m(segments))

    try:
        planned = plan(scenario, cost, settings, seed)
    except ValueError as problem:
        sys.exit(str(problem))
    run, exact = planned["run"], planned["exact"]
    chosen, n = run["chosen"], run["resources"]["qubits"]

    check, extra_timing = None, {}
    if n <= settings["exhaustive_check_max_qubits"]:
        started = time.perf_counter()
        check = exhaustive_check(scenario, cost, run["encoding"]["penalty_weight_A"],
                                 settings.get("forbid_two_cycles", False))
        extra_timing["exhaustive_check_s"] = time.perf_counter() - started

    summary = build_summary(scenario, cost, seed, planned, check)
    changed = {key: settings[key] for key in ("penalty_scale", "aggregation")
               if settings.get(key, 1.0) != 1.0}
    if changed:  # say so in the results when the run does not use the plain formula
        summary["changed_settings"] = changed
    timing = timing_record(planned, extra_timing)
    suffix = "_no2cycle" if settings.get("forbid_two_cycles", False) else ""
    out = ROOT / "results/dev/qaoa" / f"{scenario.name}_seed{seed}{suffix}"
    save_run(out, planned, summary, timing)

    shots = summary["samples"]["shots"]
    optimal_shots = summary["samples"]["shots_on_exact_optimum"]
    exact_cost = summary["exact_optimum"]["cost_As"]  # None: no feasible route
    # each valid route is exactly one bit string; several may share the lowest cost
    # (the list is empty when there is no feasible route)
    cheapest_routes = sum(route_cost(route, cost) <= exact_cost + TOLERANCE
                          for route in feasible_routes(scenario, cost))
    exact_s, planning_s = planned["exact_s"], planned["planning_s"]

    r, s = run["resources"], summary["samples"]
    print(f"{scenario.name}, seed {seed}, INTERIM costs. {SCENARIO_NOTE}.")
    print(f"qubits {r['qubits']}, reps {r['reps']}, depth {r['depth']}, two-qubit gates "
          f"{r['two_qubit_gates']}, evaluations {r['optimizer_evaluations']}, shots {shots}")
    print(f"A = {run['encoding']['penalty_weight_A']:.1f} (sum of edge costs "
          f"{run['encoding']['sum_of_edge_costs']:.1f})")
    if exact:
        print(f"exact : {' '.join(exact)}   cost {exact_cost:.1f} A·s   ({exact_s * 1000:.1f} ms)")
    else:
        print(f"exact : {NO_FEASIBLE_ROUTE}   ({exact_s * 1000:.1f} ms)")
    if not exact:
        print(f"QAOA  : returned no route, which is correct: {NO_FEASIBLE_ROUTE}")
    elif chosen:
        gap = summary["qaoa"]["cost_gap_vs_exact_percent"]
        print(f"QAOA  : {chosen['walk']}   cost {chosen['cost_As']:.1f} A·s   gap {gap:.2f} %   VALID")
    else:
        print("QAOA  : INVALID mission, no measured bit string is a valid route (no repair applied)")
    if exact:
        print(f"valid shots {s['valid_shots']}/{shots}, shots on a minimum-cost route "
              f"{optimal_shots} (uniform random would expect "
              f"{cheapest_routes * shots / 2 ** n:.2f})")
    else:
        print(f"valid shots {s['valid_shots']}/{shots} (there is no minimum-cost route)")
    print(f"violations (shots, a shot can have several): {s['violation_counts_shots']}")
    if check:
        print(f"all {check['bit_strings']} strings: {check['valid_bit_strings']} valid; "
              f"QUBO minimum is {'valid' if check['qubo_minimum_is_valid'] else 'INVALID'}")
    print(f"end-to-end planning {planning_s:.1f} s (QAOA {run['timing']['qaoa_s']:.1f} s)")

    rel = lambda p: str(p.relative_to(ROOT))
    write_run_record(
        ROOT, "scripts/run_qaoa.py",
        configs=[rel(config), "configs/seeds.yaml", rel(path)],
        outputs=[rel(out / f) for f in RUN_FILES],
        extra={"seed": seed, "cost_label": COST_LABEL, "timing": timing,
               "input_sha256": {rel(segments): sha256_file(segments)}})


if __name__ == "__main__":
    main()
