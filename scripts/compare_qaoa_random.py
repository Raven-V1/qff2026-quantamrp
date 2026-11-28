"""Score every finished QAOA run and compare it with a uniform random control.

    python scripts/compare_qaoa_random.py

This does NOT run QAOA. It reads the samples.csv and summary.json already saved in
results/dev/qaoa/<run>/ and scores them with qff.metrics. The control draws
random bit strings for seeds 11, 23, 37 with two shot budgets:
    random_final_shots  as many shots as QAOA's final measurement
    random_total_shots  as many shots as QAOA used in ALL its circuit executions
                        (the stricter control: same total number of measurements)
QAOA's own metrics always come from its final measurement only.

Writes
    results/dev/qaoa/<run>/metrics.json   everything, including every seed
    results/dev/qaoa_vs_random.csv        one row per run and method
and a run record in evidence/runs/.
"""

import json
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.metrics import (FLAGS, SCALARS, decode_counts, flatten, is_feasible,  # noqa: E402
                         run_metrics, summarize)
from qff.provenance import sha256_file, write_run_record  # noqa: E402
from qff.qubo import variable_edges  # noqa: E402
from qff.random_control import CONTROL_NOTE, random_control, uniform_theory  # noqa: E402
from qff.routes import NO_FEASIBLE_ROUTE, TOLERANCE  # noqa: E402
from qff.scenarios import SCENARIO_NOTE, load_scenario  # noqa: E402

RUNS = ROOT / "results/dev/qaoa"
TABLE = ROOT / "results/dev/qaoa_vs_random.csv"


def require(condition: bool, run: str, message: str) -> None:
    """Stop with a clear message if saved files and recomputed values disagree."""
    if not condition:
        sys.exit(f"{run}: {message}")


def score_run(folder: Path, scenario_files: dict, seeds: list[int]) -> tuple[dict, Path]:
    """metrics.json content for one run folder, plus the scenario file it used."""
    run = folder.name
    summary = json.loads((folder / "summary.json").read_text())
    saved = pd.read_csv(folder / "samples.csv", dtype={"bitstring": str})  # keep leading zeros

    require(summary["scenario"] in scenario_files, run, "its scenario file was not found")
    path = scenario_files[summary["scenario"]]
    scenario = load_scenario(path)
    # The costs the run itself used, so both sides are compared on identical costs.
    cost = {tuple(key.split(">")): value for key, value in summary["edge_costs_As"].items()}
    qubits = summary["resources"]["qubits"]
    require(set(cost) == {e for e in variable_edges(scenario)} and qubits == len(cost), run,
            "the scenario file no longer has the edges the run used")

    samples = decode_counts(scenario, dict(zip(saved["bitstring"], saved["shots"])), cost)
    require(list(samples["valid"]) == list(saved["valid"]), run,
            "decoding the saved bit strings gives different valid flags")
    require(int(samples["shots"].sum()) == summary["samples"]["shots"], run, "shot total differs")
    qaoa = run_metrics(samples, scenario, cost)

    saved_exact = summary["exact_optimum"]["route"]  # None: no feasible route
    require(qaoa["optimum_route"] == (" ".join(saved_exact) if saved_exact else None), run,
            "exact optimum differs from summary.json (did the scenario change?)")
    saved_route = summary["qaoa"]["route"]
    require(qaoa["route_a"]["route"] == (" ".join(saved_route) if saved_route else None), run,
            "route A differs from the route in summary.json")
    if summary["exhaustive_check"]:
        require(qaoa["valid_routes_total"] == summary["exhaustive_check"]["valid_bit_strings"],
                run, "number of valid routes differs from the exhaustive check")

    resources = summary["resources"]
    budgets = {"random_final_shots": summary["samples"]["shots"],
               "random_total_shots":
                   resources["circuit_executions"] * resources["shots_per_execution"]}
    return {
        "note": SCENARIO_NOTE,
        "cost_label": summary["cost_label"],
        "run": run,
        "scenario": scenario.name,
        "qubits": qubits,
        "qaoa": {"seed": summary["seed"], **qaoa},
        "random_control": {name: random_control(scenario, cost, qubits, shots, seeds)
                           for name, shots in budgets.items()},
        "uniform_random_theory": uniform_theory(
            qubits, qaoa["valid_routes_total"], budgets,
            sum(r["cost_As"] <= qaoa["optimum_cost_As"] + TOLERANCE for r in qaoa["routes"])),
    }, path


def table_row(result: dict, method: str, shots: int, seeds: list[int], stats: dict) -> dict:
    """One CSV row: a method on a run, with mean and std over its seeds."""
    row = {"run": result["run"], "scenario": result["scenario"], "note": result["note"],
           "cost_label": result["cost_label"], "qubits": result["qubits"], "method": method,
           "method_note": "quantum planner, final measurement" if method == "qaoa" else CONTROL_NOTE,
           "seeds": " ".join(map(str, seeds)), "n_seeds": len(seeds), "shots_per_seed": shots,
           "valid_routes_total": result["qaoa"]["valid_routes_total"]}
    for name in SCALARS:
        row[f"{name}_mean"] = stats[name]["mean"]
        row[f"{name}_std"] = stats[name]["std"]
        row[f"{name}_n"] = stats[name]["n"]
    for name in FLAGS:
        row[f"{name}_seeds"] = stats[name]["yes"]  # how many seeds said yes
    return row


def show(value, pattern: str) -> str:
    """Format a number for the printed table; '-' when it does not exist."""
    return "-" if value is None else format(value, pattern)


# Printed columns: heading, metric, number format
COLUMNS = (("valid frac", "valid_fraction", ".5f"), ("P(optimum)", "p_optimum", ".5f"),
           ("A gap %", "route_a_gap_percent", ".2f"), ("B gap %", "route_b_gap_percent", ".2f"),
           ("opt rank", "optimum_rank", ".3g"), ("cost pref", "cost_preference", ".4f"))


def printed_rows(result: dict) -> list[dict]:
    """Every single run first, then mean and std of each control."""
    def line(method, seed, shots, metrics):
        flat = flatten(metrics)
        return {"method": method, "seed": seed, "shots": shots,
                **{head: show(flat[key], fmt) for head, key, fmt in COLUMNS}}

    q = result["qaoa"]
    rows = [line("qaoa", q["seed"], q["shots"], q)]
    for method, control in result["random_control"].items():
        rows += [line(method, seed, control["shots"], m) for seed, m in control["per_seed"].items()]
        stats = control["summary"]
        for label in ("mean", "std"):
            cells = {}
            for head, key, fmt in COLUMNS:
                text = show(stats[key][label], fmt)
                if stats[key]["n"] < len(control["seeds"]):  # not defined for every seed
                    text += f" (n={stats[key]['n']})"
                cells[head] = text
            rows.append({"method": method, "seed": label, "shots": control["shots"], **cells})
    return rows


def main() -> None:
    seeds = yaml.safe_load((ROOT / "configs/seeds.yaml").read_text())["seeds"]
    scenario_files = {load_scenario(p).name: p
                      for p in sorted((ROOT / "configs/scenarios").rglob("*.yaml"))}
    folders = sorted(f for f in RUNS.iterdir()
                     if (f / "summary.json").exists() and (f / "samples.csv").exists())
    if not folders:
        sys.exit(f"no QAOA runs found in {RUNS.relative_to(ROOT)}")

    rel = lambda p: str(p.relative_to(ROOT))
    table, outputs, used, inputs = [], [], [], {}
    pd.set_option("display.width", 200)
    print(CONTROL_NOTE)
    for folder in folders:
        result, scenario_path = score_run(folder, scenario_files, seeds)
        used.append(rel(scenario_path))
        for name in ("summary.json", "samples.csv"):
            inputs[rel(folder / name)] = sha256_file(folder / name)
        (folder / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
        outputs.append(rel(folder / "metrics.json"))

        q = result["qaoa"]
        table.append(table_row(result, "qaoa", q["shots"], [q["seed"]], summarize([q])))
        for method, control in result["random_control"].items():
            table.append(table_row(result, method, control["shots"], seeds, control["summary"]))

        optimum = (f"optimum {q['optimum_route']} ({q['optimum_cost_As']:.1f} A·s)"
                   if is_feasible(q) else NO_FEASIBLE_ROUTE)
        print(f"\n{result['run']}: constructed scenario, {result['cost_label'].upper()} costs. "
              f"{result['qubits']} qubits, {q['valid_routes_total']} valid routes, {optimum}")
        print(pd.DataFrame(printed_rows(result)).to_string(index=False))
        print("QAOA shots per valid route (cheapest first): "
              + " | ".join(f"{r['cost_As']:.1f}: {r['shots']}" for r in q["routes"]))
        chance = result["uniform_random_theory"]["chance_to_sample_the_optimum_at_least_once"]
        print("Exact chance that uniform random sampling sees the optimum at least once: "
              + ", ".join(f"{name} " + ("-" if value is None else f"{100 * value:.1f} %")
                          for name, value in chance.items()))

    pd.DataFrame(table).round(6).to_csv(TABLE, index=False)
    outputs.append(rel(TABLE))
    print(f"\nA gap: cheapest valid sample. B gap: most frequent valid sample. "
          f"cost pref below 1 favours cheaper routes.\nWrote {rel(TABLE)}")

    write_run_record(ROOT, "scripts/compare_qaoa_random.py",
                     configs=["configs/seeds.yaml", *used], outputs=outputs,
                     extra={"seeds": seeds, "control": CONTROL_NOTE, "input_sha256": inputs})


if __name__ == "__main__":
    main()
