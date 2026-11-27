"""One QAOA run on one scenario, compared with the exact classical optimum.

    python scripts/run_qaoa.py                              # settings in configs/qaoa.yaml
    python scripts/run_qaoa.py --scenario FILE --seed 23    # override either one

Both planners get the same INTERIM edge costs (development only).

Writes results/dev/qaoa/<scenario>_seed<seed>/
    summary.json   mission, encoding, resources, chosen route, exact optimum, violations
    samples.csv    every measured bit string with its decoded result
    history.csv    energy and angles at every optimizer evaluation
    circuit.qasm   the final transpiled circuit with the tuned angles filled in
    timing.json    run times (differ from run to run, so kept in their own file)
and a run record in evidence/runs/.
"""

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

import yaml
from qiskit import qasm3

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import COST_LABEL, interim_cost_per_m, interim_edge_costs  # noqa: E402
from qff.provenance import machine_specs, sha256_file, write_run_record  # noqa: E402
from qff.qaoa import exhaustive_check, run_qaoa  # noqa: E402
from qff.routes import best_route, route_cost, route_length_m, route_time_s  # noqa: E402
from qff.scenarios import SCENARIO_NOTE, load_scenario, validate  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario", type=Path)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()

    settings = yaml.safe_load((ROOT / "configs/qaoa.yaml").read_text())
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

    # ---- exact classical optimum on the same costs ----
    started = time.perf_counter()
    exact = best_route(scenario, cost)
    exact_s = time.perf_counter() - started
    if exact is None:
        sys.exit("no valid route exists under these costs; nothing to compare")
    exact_cost = route_cost(exact, cost)

    # ---- quantum planner ----
    started = time.perf_counter()
    run = run_qaoa(scenario, cost, settings, seed)
    planning_s = time.perf_counter() - started  # encoding + QAOA + decoding

    samples, chosen = run["samples"], run["chosen"]
    shots = int(samples["shots"].sum())
    violations_shots, violations_strings = Counter(), Counter()
    for row in samples[~samples["valid"]].itertuples():
        for kind in row.violations.split(";"):
            violations_shots[kind] += row.shots
            violations_strings[kind] += 1
    exact_walk = " ".join(exact)
    optimal_shots = int(samples.loc[samples["valid"] & (samples["walk"] == exact_walk), "shots"].sum())

    check = None
    if run["resources"]["qubits"] <= settings["exhaustive_check_max_qubits"]:
        started = time.perf_counter()
        check = exhaustive_check(scenario, cost, run["encoding"]["penalty_weight_A"])
        run["timing"]["exhaustive_check_s"] = time.perf_counter() - started

    n = run["resources"]["qubits"]
    summary = {
        "note": SCENARIO_NOTE,
        "scenario": scenario.name,
        "seed": seed,
        "cost_label": COST_LABEL,
        "edge_costs_As": {f"{u}>{v}": round(c, 6) for (u, v), c in cost.items()},
        "usable_budget_As": scenario.mission.usable_budget_As,
        "time_limit_s": scenario.mission.time_limit_s,
        "encoding": run["encoding"],
        "resources": run["resources"],
        "exact_optimum": {
            "route": exact, "cost_As": exact_cost,
            "length_m": route_length_m(scenario, exact), "time_s": route_time_s(scenario, exact)},
        "qaoa": {
            "mission_valid": chosen is not None,
            "route": chosen["walk"].split() if chosen else None,
            "cost_As": chosen["cost_As"] if chosen else None,
            "length_m": chosen["length_m"] if chosen else None,
            "time_s": chosen["time_s"] if chosen else None,
            "bitstring": chosen["bitstring"] if chosen else None,
            "cost_gap_vs_exact_percent":
                100 * (chosen["cost_As"] - exact_cost) / exact_cost if chosen else None,
            "repair": "none applied",
        },
        "samples": {
            "shots": shots,
            "distinct_bit_strings": len(samples),
            "valid_shots": int(samples.loc[samples["valid"], "shots"].sum()),
            "invalid_shots": int(samples.loc[~samples["valid"], "shots"].sum()),
            "shots_on_exact_optimum": optimal_shots,
            "violation_counts_shots": dict(violations_shots.most_common()),
            "violation_counts_bit_strings": dict(violations_strings.most_common()),
        },
        # For scale: what picking bit strings uniformly at random would give.
        "uniform_random_reference": {
            "expected_shots_on_one_given_string": shots / 2 ** n,
            "chance_to_see_a_given_string_at_least_once": 1 - (1 - 2 ** -n) ** shots,
            "expected_valid_shots":
                None if check is None else shots * check["valid_bit_strings"] / check["bit_strings"],
        },
        "exhaustive_check": check,
    }

    out = ROOT / "results/dev/qaoa" / f"{scenario.name}_seed{seed}"
    out.mkdir(parents=True, exist_ok=True)
    samples.round(6).to_csv(out / "samples.csv", index=False)
    run["history"].round(9).to_csv(out / "history.csv", index=False)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    bound = run["circuit"].assign_parameters(run["encoding"]["optimal_point"])
    (out / "circuit.qasm").write_text(qasm3.dumps(bound))
    timing = {**run["timing"], "planning_end_to_end_s": planning_s, "exact_classical_s": exact_s,
              "machine": machine_specs()}
    (out / "timing.json").write_text(json.dumps(timing, indent=2) + "\n")

    r, s = run["resources"], summary["samples"]
    print(f"{scenario.name}, seed {seed}, INTERIM costs. {SCENARIO_NOTE}.")
    print(f"qubits {r['qubits']}, reps {r['reps']}, depth {r['depth']}, two-qubit gates "
          f"{r['two_qubit_gates']}, evaluations {r['optimizer_evaluations']}, shots {shots}")
    print(f"A = {run['encoding']['penalty_weight_A']:.1f} (sum of edge costs "
          f"{run['encoding']['sum_of_edge_costs']:.1f})")
    print(f"exact : {exact_walk}   cost {exact_cost:.1f} A·s   ({exact_s * 1000:.1f} ms)")
    if chosen:
        gap = summary["qaoa"]["cost_gap_vs_exact_percent"]
        print(f"QAOA  : {chosen['walk']}   cost {chosen['cost_As']:.1f} A·s   gap {gap:.2f} %   VALID")
    else:
        print("QAOA  : INVALID mission, no measured bit string is a valid route (no repair applied)")
    print(f"valid shots {s['valid_shots']}/{shots}, shots on the exact optimum {optimal_shots} "
          f"(uniform random would expect {shots / 2 ** n:.2f})")
    print(f"violations (shots, a shot can have several): {s['violation_counts_shots']}")
    if check:
        print(f"all {check['bit_strings']} strings: {check['valid_bit_strings']} valid; "
              f"QUBO minimum is {'valid' if check['qubo_minimum_is_valid'] else 'INVALID'}")
    print(f"end-to-end planning {planning_s:.1f} s (QAOA {run['timing']['qaoa_s']:.1f} s)")

    rel = lambda p: str(p.relative_to(ROOT))
    write_run_record(
        ROOT, "scripts/run_qaoa.py",
        configs=["configs/qaoa.yaml", "configs/seeds.yaml", rel(path)],
        outputs=[rel(out / f) for f in
                 ("summary.json", "samples.csv", "history.csv", "circuit.qasm", "timing.json")],
        extra={"seed": seed, "cost_label": COST_LABEL, "timing": timing,
               "input_sha256": {rel(segments): sha256_file(segments)}})


if __name__ == "__main__":
    main()
