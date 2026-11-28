"""Run the FROZEN planner on the VALIDATION missions, beside the random control.

    python scripts/run_frozen_validation.py

4 validation missions of configs/mission_split.yaml x seeds 11, 23, 37 = 12 QAOA
runs, with the settings in configs/qaoa.yaml. Test missions are refused. Costs
are INTERIM and the route graphs are constructed scenarios.

Every run is scored the same way as the control (qff.metrics):
    route A   cheapest valid measured bit string. THE PLANNER'S ANSWER
    route B   most frequent valid sample, reported beside it
    random_final_shots   uniform random strings, as many as QAOA's final measurement
    random_total_shots   as many as QAOA used in all its circuit executions on
                         that mission and seed

Writes results/dev/frozen_validation/
    <mission>_seed<seed>/   the run_qaoa files + metrics.json (QAOA and control)
    runs.csv                every run: one row per mission, seed and method
    summary.csv             mean, sample std and count per method, over all
                            missions and per mission
and a run record in evidence/runs/.
"""

import json
import resource
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import COST_LABEL, interim_cost_per_m, interim_edge_costs  # noqa: E402
from qff.metrics import (decode_counts, is_feasible, route_correct,  # noqa: E402
                         routes_differ_in_cost, run_metrics)
from qff.provenance import git_state, sha256_file, write_run_record  # noqa: E402
from qff.qaoa import exhaustive_check  # noqa: E402
from qff.qubo import variable_edges  # noqa: E402
from qff.random_control import CONTROL_NOTE, random_counts  # noqa: E402
from qff.routes import NO_FEASIBLE_ROUTE  # noqa: E402
from qff.runs import RUN_FILES, build_summary, plan, save_run, timing_record  # noqa: E402
from qff.scenarios import SCENARIO_NOTE, load_scenario, validate  # noqa: E402
from qff.sweep import check_validation_only, mean_std, optimum_scores  # noqa: E402

OUT = ROOT / "results/dev/frozen_validation"
SEGMENTS = ROOT / "results/dev/segments.csv"
METHODS = ("qaoa", "random_final_shots", "random_total_shots")
# Columns of runs.csv that are averaged in summary.csv.
AVERAGED = ("route_a_found", "route_a_optimum", "route_a_gap_percent",
            "route_b_optimum", "route_b_gap_percent", "p_optimum", "cost_preference",
            "valid_fraction", "runtime_s")
# Columns that exist only when some mission has no feasible route.
INFEASIBLE_COLUMNS = ("feasibility", "route_a_correct", "route_b_correct")


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def row_for(mission: str, seed: int, method: str, shots: int, m: dict,
            runtime_s: float | None, cost_label: str = COST_LABEL) -> dict:
    """One line of runs.csv from one metrics result."""
    return {
        "mission": mission, "seed": seed, "method": method,
        "method_note": "quantum planner, final measurement" if method == "qaoa" else CONTROL_NOTE,
        "cost_label": cost_label, "note": SCENARIO_NOTE, "shots": shots,
        "valid_shots": m["valid_shots"], "valid_fraction": m["valid_fraction"],
        "optimum_shots": m["optimum_shots"], **optimum_scores(m),
        "route_a_found": int(m["route_a"]["found"]), "route_a": m["route_a"]["route"],
        "route_a_gap_percent": m["route_a"]["gap_percent"],
        "route_b": m["route_b"]["route"], "route_b_gap_percent": m["route_b"]["gap_percent"],
        # empty where all valid routes cost the same: nothing to prefer
        "cost_preference": m["cost_preference"] if routes_differ_in_cost(m) else None,
        # cheapest first (equal costs: shorter time, then name)
        "shots_per_valid_route": " | ".join(f"{r['route']}: {r['shots']}" for r in m["routes"]),
        "runtime_s": runtime_s,
        "feasibility": "feasible" if is_feasible(m) else NO_FEASIBLE_ROUTE,
        # infeasible mission: correct only if no route was returned (qff.metrics)
        "route_a_correct": int(route_correct(m, "route_a")),
        "route_b_correct": int(route_correct(m, "route_b")),
    }


def summary_rows(runs: pd.DataFrame, cost_label: str = COST_LABEL) -> list[dict]:
    """Per method: over all runs first ("all"), then mission by mission.

    Route quality (found, optimum, gap, P(optimum), ...) is averaged over runs on
    FEASIBLE missions only; the run time over all runs. If some mission has no
    feasible route, extra columns count those runs and the correct answers.
    """
    rows = []
    any_infeasible = (runs["feasibility"] == NO_FEASIBLE_ROUTE).any()
    for scope in ("all", *runs["mission"].unique()):
        for method in METHODS:
            own = runs[(runs["method"] == method)
                       & ((scope == "all") | (runs["mission"] == scope))]
            row = {"missions": scope, "method": method, "cost_label": cost_label,
                   "note": SCENARIO_NOTE, "n_runs": len(own)}
            feasible = own[own["feasibility"] != NO_FEASIBLE_ROUTE]
            for name in AVERAGED:
                source = own if name == "runtime_s" else feasible
                values = [None if pd.isna(v) else float(v) for v in source[name]]
                row[f"{name}_mean"], row[f"{name}_std"], row[f"{name}_n"] = mean_std(values)
            if any_infeasible:
                row["n_runs_no_feasible_route"] = len(own) - len(feasible)
                row["route_a_correct_runs"] = int(own["route_a_correct"].sum())
                row["route_b_correct_runs"] = int(own["route_b_correct"].sum())
            rows.append(row)
    return rows


def main() -> None:
    settings = yaml.safe_load((ROOT / "configs/qaoa.yaml").read_text())
    seeds = yaml.safe_load((ROOT / "configs/seeds.yaml").read_text())["seeds"]
    split = yaml.safe_load((ROOT / "configs/mission_split.yaml").read_text())
    missions = split["validation"]
    check_validation_only(missions, split)  # before any scenario file is opened
    if not settings.get("forbid_two_cycles"):
        sys.exit("configs/qaoa.yaml is not the frozen planner (forbid_two_cycles is off)")
    state = git_state(ROOT)  # taken before this script writes anything
    per_m = interim_cost_per_m(SEGMENTS)
    segments_hash = sha256_file(SEGMENTS)

    print(f"Frozen planner, VALIDATION missions, {COST_LABEL.upper()} costs, "
          f"{SCENARIO_NOTE.lower()}.")
    print(f"commit {state['commit'][:7]}, dirty {state['dirty']}")
    rows, outputs, scenario_files = [], [], []
    for mission in missions:
        path = ROOT / "configs/scenarios/grid" / f"{mission}.yaml"
        scenario_files.append(rel(path))
        scenario = load_scenario(path)
        problems = [c.name for c in validate(scenario) if not c.ok]
        if scenario.name != mission or problems:
            sys.exit(f"{mission} rejected: {problems or 'name differs from the file name'}")
        cost = interim_edge_costs(scenario, per_m)
        qubits = len(variable_edges(scenario))
        check = None
        for seed in seeds:
            planned = plan(scenario, cost, settings, seed)
            run = planned["run"]
            if check is None:  # same for every seed, so computed once per mission
                check = exhaustive_check(scenario, cost, run["encoding"]["penalty_weight_A"],
                                         settings["forbid_two_cycles"])
            summary = build_summary(scenario, cost, seed, planned, check)
            summary["provenance"] = state
            qaoa = run_metrics(run["samples"], scenario, cost)

            shots = summary["samples"]["shots"]
            total = (run["resources"]["circuit_executions"]
                     * run["resources"]["shots_per_execution"])
            control = {}
            for method, n_shots in zip(METHODS[1:], (shots, total)):
                samples = decode_counts(scenario, random_counts(qubits, n_shots, seed), cost)
                control[method] = {"shots": n_shots,
                                   **run_metrics(samples, scenario, cost)}

            folder = OUT / f"{mission}_seed{seed}"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "metrics.json").write_text(json.dumps(
                {"note": SCENARIO_NOTE, "cost_label": COST_LABEL, "qaoa": qaoa,
                 "control_note": CONTROL_NOTE, "random_control": control}, indent=2) + "\n")
            save_run(folder, planned, summary, timing_record(planned))
            outputs += [rel(folder / name) for name in (*RUN_FILES, "metrics.json")]

            rows.append(row_for(mission, seed, "qaoa", shots, qaoa, planned["planning_s"]))
            rows += [row_for(mission, seed, method, m["shots"], m, None)
                     for method, m in control.items()]
            a = qaoa["route_a"]
            if not is_feasible(qaoa):
                verdict = "none returned, correct" if not a["found"] else "returned a route, WRONG"
                answer = f"{NO_FEASIBLE_ROUTE} ({verdict})"
            elif a["found"]:
                answer = f"{a['route']}, gap {a['gap_percent']:.2f} %"
            else:
                answer = "NONE (mission invalid, no repair)"
            print(f"{mission} seed {seed}: route A {answer}, {planned['planning_s']:.1f} s",
                  flush=True)

    runs = pd.DataFrame(rows)
    summary_table = pd.DataFrame(summary_rows(runs))
    if not (runs["feasibility"] == NO_FEASIBLE_ROUTE).any():
        # all feasible: same columns as the stage 5 files
        runs = runs.drop(columns=list(INFEASIBLE_COLUMNS))
    runs.round(6).to_csv(OUT / "runs.csv", index=False)
    summary_table.round(6).to_csv(OUT / "summary.csv", index=False)
    outputs += [rel(OUT / "runs.csv"), rel(OUT / "summary.csv")]

    pd.set_option("display.width", 220)
    shown = runs[["mission", "seed", "method", "shots", "valid_fraction", "route_a_optimum",
                  "route_a_gap_percent", "route_b_optimum", "route_b_gap_percent",
                  "p_optimum", "cost_preference"]].round(5)
    shown.columns = ["mission", "seed", "method", "shots", "valid", "A opt", "A gap %",
                     "B opt", "B gap %", "P(opt)", "cost pref"]
    print("\nEvery run:")
    print(shown.to_string(index=False, na_rep="-"))
    overall = summary_table[summary_table["missions"] == "all"]
    print("\nAll 12 runs, mean (sample std, number of runs it rests on):")
    for name in AVERAGED[:-1]:
        cells = [f"{r['method']}: " + ("-" if pd.isna(r[f'{name}_mean']) else
                 f"{r[f'{name}_mean']:.5f} ({r[f'{name}_std']:.5f}, n={r[f'{name}_n']})")
                 for _, r in overall.iterrows()]
        print(f"  {name:20s} " + " | ".join(cells))
    if "n_runs_no_feasible_route" in overall:
        for _, r in overall.iterrows():
            print(f"  {r['method']}: {r['n_runs_no_feasible_route']} of {r['n_runs']} runs on "
                  f"missions with {NO_FEASIBLE_ROUTE}; route A correct on "
                  f"{r['route_a_correct_runs']}, route B on {r['route_b_correct_runs']} of all runs")
    print("\nCost preference leaves out missions whose valid routes cost the same. "
          "Below 1 favours cheaper routes.")
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 ** 2  # KiB -> GiB
    print(f"peak process memory {peak:.2f} GiB")

    write_run_record(ROOT, "scripts/run_frozen_validation.py",
                     configs=["configs/qaoa.yaml", "configs/seeds.yaml",
                              "configs/mission_split.yaml", *scenario_files],
                     outputs=outputs, repo=state,
                     extra={"seeds": seeds, "missions": missions, "cost_label": COST_LABEL,
                            "control": CONTROL_NOTE,
                            "input_sha256": {rel(SEGMENTS): segments_hash}})


if __name__ == "__main__":
    main()
