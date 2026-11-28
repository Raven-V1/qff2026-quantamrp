"""Tune QAOA settings on the VALIDATION missions only.

    python scripts/sweep_qaoa.py                          # every run, then the summary
    python scripts/sweep_qaoa.py --setting ps1.0_agg1.0_reps3 \\
        --mission grid3x3_s11_m1 --seed 11                # one run (for timing)

Settings and missions come from configs/sweep_validation.yaml. All costs are
INTERIM and all route graphs are constructed scenarios. Nothing is frozen.

The sweep can be stopped and started again: a run whose folder already holds a
complete summary.json is skipped, so a crash only loses the run in progress.

Writes
    results/dev/sweep/<setting>/<mission>_seed<seed>/   the run_qaoa files + metrics.json
    results/dev/sweep/exhaustive/                       one exhaustive check per mission and A
and, when every run is finished,
    results/dev/sweep_runs.csv        one row per run
    results/dev/sweep_summary.csv     one row per setting, plus the random control
    results/dev/sweep/random_control.json
and a run record in evidence/runs/.
"""

import argparse
import json
import resource
import sys
import time
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import COST_LABEL, interim_cost_per_m, interim_edge_costs  # noqa: E402
from qff.metrics import decode_counts, run_metrics  # noqa: E402
from qff.provenance import git_state, sha256_file, write_run_record  # noqa: E402
from qff.qaoa import exhaustive_check  # noqa: E402
from qff.qubo import penalty_weight, variable_edges  # noqa: E402
from qff.random_control import CONTROL_NOTE, random_counts  # noqa: E402
from qff.runs import (RUN_FILES, build_summary, plan, save_run, timing_record,  # noqa: E402
                      write_json_last)
from qff.scenarios import SCENARIO_NOTE, load_scenario, validate  # noqa: E402
from qff.sweep import (VARIED, check_validation_only, expand_settings, is_complete,  # noqa: E402
                       mean_std, optimum_scores, rank_settings, setting_name)

CONFIG = "configs/sweep_validation.yaml"
SPLIT = "configs/mission_split.yaml"
SWEEP = ROOT / "results/dev/sweep"
SEGMENTS = ROOT / "results/dev/segments.csv"
# Entries of the base config that the sweep replaces with its own values.
NOT_SETTINGS = ("scenario", "seed", "exhaustive_check_max_qubits")
# Quantities averaged in the summary table.
AVERAGED = ("route_b_optimum", "p_optimum", "cost_preference", "valid_fraction",
            "route_a_optimum", "runtime_s", "route_b_exact_walk")


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def read_yaml(path: str) -> dict:
    return yaml.safe_load((ROOT / path).read_text())


def cached_check(mission: str, scenario, cost: dict, weight: float, scale: float) -> dict:
    """The exhaustive check for one mission and one A, computed once and reused."""
    path = SWEEP / "exhaustive" / f"{mission}_ps{scale}.json"
    if path.exists():
        saved = json.loads(path.read_text())
        if abs(saved["penalty_weight_A"] - weight) < 1e-9:
            return saved["check"]
    check = exhaustive_check(scenario, cost, weight)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json_last(path, {"note": SCENARIO_NOTE, "mission": mission, "cost_label": COST_LABEL,
                           "penalty_scale": scale, "penalty_weight_A": weight, "check": check})
    return check


def one_run(folder: Path, scenario, cost: dict, settings: dict, seed: int,
            expected: dict) -> None:
    """Run QAOA once and save it. summary.json goes last (see qff.runs)."""
    planned = plan(scenario, cost, settings, seed)
    weight = planned["run"]["encoding"]["penalty_weight_A"]
    check = cached_check(scenario.name, scenario, cost, weight, settings["penalty_scale"])
    summary = build_summary(scenario, cost, seed, planned, check)
    summary["sweep"] = expected
    summary["provenance"] = git_state(ROOT)
    metrics = run_metrics(planned["run"]["samples"], scenario, cost)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "metrics.json").write_text(json.dumps(
        {"note": SCENARIO_NOTE, "cost_label": COST_LABEL, **metrics}, indent=2) + "\n")
    save_run(folder, planned, summary, timing_record(planned))


def read_run(folder: Path) -> dict:
    """One table row, rebuilt from the saved files (so resumed runs count the same)."""
    summary = json.loads((folder / "summary.json").read_text())
    metrics = json.loads((folder / "metrics.json").read_text())
    timing = json.loads((folder / "timing.json").read_text())
    sweep, r = summary["sweep"], summary["resources"]
    return {
        "setting": sweep["setting"], **{key: sweep["settings"][key] for key in VARIED},
        "mission": sweep["mission"], "seed": sweep["seed"], "cost_label": summary["cost_label"],
        "qubits": r["qubits"], "penalty_weight_A": summary["encoding"]["penalty_weight_A"],
        "qubo_min_valid": summary["exhaustive_check"]["qubo_minimum_is_valid"],
        "valid_routes": metrics["valid_routes_total"],
        "valid_fraction": metrics["valid_fraction"], **optimum_scores(metrics),
        "route_a_gap_percent": metrics["route_a"]["gap_percent"],
        "route_b_gap_percent": metrics["route_b"]["gap_percent"],
        "cost_preference": metrics["cost_preference"],
        "evaluations": r["optimizer_evaluations"],
        "total_shots": r["circuit_executions"] * r["shots_per_execution"],
        "depth": r["depth"], "two_qubit_gates": r["two_qubit_gates"],
        "runtime_s": timing["planning_end_to_end_s"],
        "commit": summary["provenance"]["commit"][:7], "dirty": summary["provenance"]["dirty"],
    }


def random_runs(missions: dict, seeds: list[int], final_shots: int,
                current: pd.DataFrame) -> list[dict]:
    """The control: random strings scored like the QAOA runs, per mission and seed.

    random_total_shots uses as many shots as the CURRENT setting used in all its
    circuit executions on that same mission and seed.
    """
    rows = []
    for mission, (scenario, cost) in missions.items():
        qubits = len(variable_edges(scenario))
        for seed in seeds:
            total = int(current.loc[(current["mission"] == mission)
                                    & (current["seed"] == seed), "total_shots"].iloc[0])
            for method, shots in (("random_final_shots", final_shots),
                                  ("random_total_shots", total)):
                samples = decode_counts(scenario, random_counts(qubits, shots, seed), cost)
                m = run_metrics(samples, scenario, cost)
                rows.append({"setting": method, "mission": mission, "seed": seed, "shots": shots,
                             "valid_fraction": m["valid_fraction"], **optimum_scores(m),
                             "cost_preference": m["cost_preference"],
                             "route_a_gap_percent": m["route_a"]["gap_percent"],
                             "route_b_gap_percent": m["route_b"]["gap_percent"],
                             "runtime_s": None})
    return rows


def summary_row(runs: pd.DataFrame) -> dict:
    """Averages over the runs of one setting (or one random control)."""
    row = {"n_runs": len(runs)}
    for name in AVERAGED:
        values = [None if pd.isna(v) else float(v) for v in runs[name]]
        row[f"{name}_mean"], row[f"{name}_std"], row[f"{name}_n"] = mean_std(values)
    return row


def summarize(runs: pd.DataFrame, settings: list[dict], current: str, missions: dict,
              seeds: list[int], final_shots: int) -> list[Path]:
    """Write the three summary files and print the ranking."""
    rows = []
    for setting in settings:
        name = setting_name(setting)
        own = runs[runs["setting"] == name]
        by_mission = own.groupby("mission")["qubo_min_valid"].all()
        rows.append({"setting": name, "method": "qaoa", **setting, "is_current": name == current,
                     "qubo_min_valid_missions": int(by_mission.sum()),
                     "missions": len(by_mission), "eligible": bool(by_mission.all()),
                     **summary_row(own),
                     "evaluations_mean": own["evaluations"].mean(),
                     "total_shots_mean": own["total_shots"].mean(),
                     "runs_without_valid_sample": int((own["valid_fraction"] == 0).sum())})
    rank_of = {r["setting"]: r["rank"] for r in rank_settings(rows)}
    for row in rows:
        row["rank"] = rank_of.get(row["setting"])  # empty for rejected settings
    rows.sort(key=lambda r: (r["rank"] is None, r["rank"] or 0, r["setting"]))

    control = pd.DataFrame(random_runs(missions, seeds, final_shots,
                                       runs[runs["setting"] == current]))
    for method in ("random_final_shots", "random_total_shots"):
        own = control[control["setting"] == method]
        rows.append({"setting": method, "method": "CONTROL: random strings, not data",
                     **summary_row(own), "total_shots_mean": own["shots"].mean(),
                     "runs_without_valid_sample": int((own["valid_fraction"] == 0).sum())})

    table = pd.DataFrame(rows)
    table.insert(1, "cost_label", COST_LABEL)
    table.insert(2, "note", SCENARIO_NOTE)
    for column in ("rank", "reps", "qubo_min_valid_missions", "missions"):
        table[column] = table[column].astype("Int64")  # whole numbers that may be empty
    paths = [ROOT / "results/dev/sweep_runs.csv", ROOT / "results/dev/sweep_summary.csv",
             SWEEP / "random_control.json"]
    runs.round(6).to_csv(paths[0], index=False)
    table.round(6).to_csv(paths[1], index=False)
    paths[2].write_text(json.dumps({"note": CONTROL_NOTE, "cost_label": COST_LABEL,
                                    "runs": json.loads(control.to_json(orient="records"))},
                                   indent=2) + "\n")

    print(f"\nVALIDATION missions, constructed scenarios, {COST_LABEL.upper()} costs. "
          f"Means over {len(missions) * len(seeds)} runs per row.")
    shown = ["rank", "setting", "qubo_min_valid_missions", "route_b_optimum_mean",
             "p_optimum_mean", "cost_preference_mean", "valid_fraction_mean",
             "route_a_optimum_mean", "runtime_s_mean"]
    top = table[table["rank"].notna()].head(5)
    reference = table[(table["setting"] == current) | (table["method"] != "qaoa")]
    pd.set_option("display.width", 220)
    headings = ["rank", "setting", "QUBO ok", "B opt", "P(opt)", "cost pref", "valid",
                "A opt", "time s"]
    for title, part in (("Top 5 by the pre-registered rule:", top),
                        ("Current setting and random control:", reference)):
        printed = part[shown].round(4)
        printed.columns = headings
        print(f"\n{title}")
        print(printed.to_string(index=False, na_rep="-"))
    rejected = table[(table["method"] == "qaoa") & (table["eligible"] == False)]  # noqa: E712
    print("\nRejected (QUBO minimum invalid on some mission): "
          + (", ".join(f"{r.setting} ({r.qubo_min_valid_missions}/{r.missions} valid)"
                       for r in rejected.itertuples()) if len(rejected) else "none"))
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--setting", help="run only this setting")
    parser.add_argument("--mission", help="run only this mission")
    parser.add_argument("--seed", type=int, help="run only this seed")
    args = parser.parse_args()

    config, split = read_yaml(CONFIG), read_yaml(SPLIT)
    seeds = read_yaml("configs/seeds.yaml")["seeds"]
    wanted = config["missions"] if args.mission is None else [args.mission]
    try:  # before any scenario file is opened
        check_validation_only(config["missions"], split)
        check_validation_only(wanted, split)
    except ValueError as problem:
        sys.exit(str(problem))

    settings = expand_settings(config["grid"])
    current = setting_name(config["current"])
    names = [setting_name(s) for s in settings]
    if args.setting and args.setting not in names:
        sys.exit(f"unknown setting {args.setting}; choose from {', '.join(names)}")
    if args.seed is not None and args.seed not in seeds:
        sys.exit(f"seed {args.seed} is not one of the official seeds {seeds}")
    base = {k: v for k, v in read_yaml(config["base"]).items() if k not in NOT_SETTINGS}

    per_m = interim_cost_per_m(SEGMENTS)
    segments_hash = sha256_file(SEGMENTS)
    missions, scenario_files = {}, []
    for name in config["missions"]:
        path = ROOT / "configs/scenarios/grid" / f"{name}.yaml"
        scenario = load_scenario(path)
        if scenario.name != name:
            sys.exit(f"{rel(path)} is named {scenario.name}, expected {name}")
        problems = [c.name for c in validate(scenario) if not c.ok]
        if problems:
            sys.exit(f"{name} rejected by the validator: {problems}")
        missions[name] = (scenario, interim_edge_costs(scenario, per_m))
        scenario_files.append(rel(path))

    todo = [(s, m, seed) for s in settings for m in config["missions"] for seed in seeds
            if args.setting in (None, setting_name(s))
            and args.mission in (None, m) and args.seed in (None, seed)]
    full = len(todo) == len(settings) * len(missions) * len(seeds)
    state = git_state(ROOT)
    print(f"Sweep on validation missions only, {COST_LABEL.upper()} costs, {SCENARIO_NOTE.lower()}.")
    print(f"commit {state['commit'][:7]}, dirty {state['dirty']}, {len(todo)} runs requested")

    started, ran, skipped, folders = time.perf_counter(), 0, 0, []
    for count, (setting, mission, seed) in enumerate(todo, start=1):
        name = setting_name(setting)
        scenario, cost = missions[mission]
        run_settings = {**base, **setting}
        folder = SWEEP / name / f"{mission}_seed{seed}"
        folders.append(folder)
        expected = {"setting": name, "mission": mission, "seed": seed, "settings": run_settings,
                    "segments_sha256": segments_hash}
        label = f"[{count:3d}/{len(todo)}] {name:22s} {mission} seed {seed}:"
        if is_complete(folder, expected):
            skipped += 1
            print(f"{label} already complete, skipped", flush=True)
            continue
        run_started = time.perf_counter()
        # Check the penalty weight first, so the cached check exists for this A.
        weight = penalty_weight(cost, run_settings["penalty_margin"], run_settings["penalty_scale"])
        cached_check(mission, scenario, cost, weight, run_settings["penalty_scale"])
        check_s = time.perf_counter() - run_started
        one_run(folder, scenario, cost, run_settings, seed, expected)
        ran += 1
        row = read_run(folder)
        extra = f" (+ exhaustive check {check_s:.1f} s)" if check_s > 0.5 else ""
        print(f"{label} {time.perf_counter() - run_started - check_s:5.1f} s{extra}, route B "
              f"optimum {'yes' if row['route_b_optimum'] else 'no'}", flush=True)

    outputs = [f / n for f in folders for n in (*RUN_FILES, "metrics.json")]
    outputs += sorted((SWEEP / "exhaustive").glob("*.json"))
    rows = [read_run(f) for f in folders]
    if full:
        outputs += summarize(pd.DataFrame(rows), settings, current, missions, seeds, base["shots"])
    else:
        print("Partial run: no summary written.")
    wall = time.perf_counter() - started
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 ** 2  # Linux: kB
    commits = sorted({f"{r['commit']}{' (dirty)' if r['dirty'] else ''}" for r in rows})
    print(f"\n{ran} runs made, {skipped} skipped, {wall / 60:.1f} minutes, "
          f"peak process memory {peak:.2f} GiB, run commits: {', '.join(commits)}")

    write_run_record(
        ROOT, "scripts/sweep_qaoa.py",
        configs=[CONFIG, SPLIT, config["base"], "configs/seeds.yaml", *scenario_files],
        outputs=[rel(p) for p in outputs],
        extra={"complete_sweep": full, "runs_made": ran, "runs_skipped": skipped,
               "wall_s": wall, "peak_rss_GiB": peak, "run_commits": commits, "seeds": seeds,
               "cost_label": COST_LABEL,
               "input_sha256": {rel(SEGMENTS): segments_hash}})


if __name__ == "__main__":
    main()
