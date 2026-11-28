"""Judge saved routes with reference costs, as configs/evaluator.yaml says.

    python scripts/evaluate_routes.py             # development: VALIDATION only
    python scripts/evaluate_routes.py --stage9 --rates-only    # step 3: TEST rates only
    python scripts/evaluate_routes.py --stage9    # step 4: judge the test routes

Without --stage9 the reference rates come from VALIDATION segments and every
table is labelled reference_dev_validation: a check that the pipeline works, NOT
a result. Test missions are refused. With --stage9 the reference rates come from
TEST segments, the routes file must be committed, and nothing is overwritten.
--rates-only writes the rates (step3_reference_rates.csv) and judges no route.
A full --stage9 run needs that file committed and stops if its own rates differ.

No planner runs here. The route graphs are constructed scenarios.

Writes CSV tables next to the routes file (or into --out) and a run record.
Without --stage9 every file name starts with reference_dev_validation_.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import load_predictor  # noqa: E402
from qff.evaluator import (REFERENCE_LABELS, check_missions, evaluation_split,  # noqa: E402
                           load_config, load_segments, mission_path, output_name,
                           reference_rates, require_frozen)
from qff.provenance import git_state, sha256_file, write_run_record  # noqa: E402
from qff.report_tables import evaluate  # noqa: E402
from qff.scenarios import SCENARIO_NOTE, load_scenario  # noqa: E402

CONFIGS = ["configs/evaluator.yaml", "configs/predictor.yaml", "configs/mission_split.yaml"]
SEGMENTS = "results/dev/segments.csv"
DEV_ROUTES = "results/dev/evaluator/reference_dev_validation_routes.csv"
TEST_ROUTES = "results/test/routes.csv"
TEST_OUT = "results/test"
RATES_FILE = "step3_reference_rates.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage9", action="store_true", help="allow TEST data")
    parser.add_argument("--routes", help=f"default: {DEV_ROUTES}, or {TEST_ROUTES} with --stage9")
    parser.add_argument("--out", help="default: the folder of the routes file")
    parser.add_argument("--rates-only", action="store_true",
                        help="step 3: compute and save the reference rates, judge nothing")
    args = parser.parse_args()

    config = load_config(ROOT / "configs/evaluator.yaml")
    split = yaml.safe_load((ROOT / "configs/mission_split.yaml").read_text())
    routes_path = ROOT / (args.routes or (TEST_ROUTES if args.stage9 else DEV_ROUTES))
    out = ROOT / args.out if args.out else routes_path.parent
    # dtype=str keeps the seed column ("11", "deterministic") as text
    routes = pd.read_csv(routes_path, dtype={"seed": str})
    names = list(dict.fromkeys(routes["mission"]))
    check_missions(names, split, args.stage9)  # before any scenario file is opened
    state = git_state(ROOT)
    # in stage 9 one rates file serves the test missions and the worked example
    rates_path = (ROOT / TEST_OUT / RATES_FILE if args.stage9
                  else out / output_name(RATES_FILE, False))
    if args.stage9:
        committed = [routes_path] if args.rates_only else [routes_path, rates_path]
        require_frozen(ROOT, committed=tuple(str(p.relative_to(ROOT)) for p in committed))
        first = rates_path if args.rates_only else out / "judged_routes.csv"
        if first.exists():
            sys.exit(f"{first} exists: stage 9 results are not overwritten")

    predictor = load_predictor(ROOT / "configs/predictor.yaml")
    if sha256_file(ROOT / SEGMENTS) != predictor["segments_sha256"]:
        sys.exit("the segment table is not the one the predictor was frozen on")
    scenarios = {name: load_scenario(mission_path(ROOT, name)) for name in names}
    segments_split = evaluation_split(args.stage9)
    label = REFERENCE_LABELS[args.stage9]
    segments = load_segments(ROOT / SEGMENTS, segments_split, args.stage9)
    print(f"segment split read for reference costs: {segments_split.upper()} "
          f"({len(segments)} segments), label {label}")
    print(f"missions read: {', '.join(names)}")
    if not args.stage9:
        print("DEVELOPMENT STAND-IN: reference rates from validation data. Not a result.")
    print(f"{SCENARIO_NOTE}. commit {state['commit'][:7]}, dirty {state['dirty']}\n")

    rates = reference_rates(segments, config)
    saved = rates.assign(reference_label=label).round(6).to_csv(index=False)
    inputs = [SEGMENTS, str(routes_path.relative_to(ROOT))]
    if args.rates_only:
        rates_path.parent.mkdir(parents=True, exist_ok=True)
        rates_path.write_text(saved)
        print("Reference rates (A·s per metre), all variants. WEAK: fewer than "
              f"{config['reference_cost']['weak_if']['segments_below']} segments or "
              f"{config['reference_cost']['weak_if']['recordings_below']} recordings")
        print(rates.to_string(index=False, na_rep="-"))
        write_run_record(ROOT, "scripts/evaluate_routes.py", configs=CONFIGS,
                         outputs=[str(rates_path.relative_to(ROOT))], repo=state,
                         extra={"stage9": args.stage9, "rates_only": True,
                                "segment_split": segments_split, "reference_label": label,
                                "input_sha256": {p: sha256_file(ROOT / p) for p in inputs}})
        return
    if args.stage9:
        if rates_path.read_text() != saved:
            sys.exit(f"the rates differ from the committed {rates_path.name}: stop and report")
        inputs.append(str(rates_path.relative_to(ROOT)))
    tables = evaluate(routes, scenarios, split, config, predictor, rates, args.stage9)
    out.mkdir(parents=True, exist_ok=True)
    outputs = []
    for name, table in tables.items():
        path = out / output_name(f"{name}.csv", args.stage9)
        table.round(6).to_csv(path, index=False)
        outputs.append(str(path.relative_to(ROOT)))
    show(tables, config)

    write_run_record(ROOT, "scripts/evaluate_routes.py",
                     configs=CONFIGS + [str(mission_path(ROOT, n).relative_to(ROOT))
                                        for n in names],
                     outputs=outputs, repo=state,
                     extra={"stage9": args.stage9, "segment_split": segments_split,
                            "reference_label": label, "missions": names,
                            "input_sha256": {p: sha256_file(ROOT / p) for p in inputs}})


def show(tables: dict, config: dict) -> None:
    """Print the main tables. The CSV files hold every column and every variant."""
    pd.set_option("display.width", 250)
    primary = config["reference_cost"]["variants"][0]["name"]

    def block(title: str, table: pd.DataFrame, columns: list[str]) -> None:
        print(f"\n{title}")
        if table.empty:
            print("  (none)")
        else:
            print(table[columns].round(3).to_string(index=False, na_rep="-"))

    block("Reference rates (A·s per metre), all variants", tables["reference_rates"],
          ["reference", "terrain", "segments", "recordings", "rate_As_per_m", "weak"])
    block("Missions, primary reference", tables["missions"].query("reference == @primary"),
          ["mission", "mission_status", "optimum_route", "optimum_cost_As", "usable_budget_As",
           "weak_terrains"])
    for status in ("reference_feasible", "reference_infeasible", "not_scorable"):
        table = tables[f"routes_{status}"].query("reference == @primary")
        block(f"Routes on {status.upper()} missions, primary reference", table,
              ["mission", "configuration", "seed", "status", "node_sequence",
               "planner_allows_route", "predicted_cost_As", "cost_forest_td_As",
               "reference_cost_As", "distance_m", "duration_s", "violations",
               "valid_forest_td", "valid_reference"])
    gap = config["optimality_gap"]
    for kind in ("feasible", "infeasible"):
        block(f"Planner scores on missions {kind.upper()} under predicted costs "
              "(gap sign: positive = dearer than the exact route)",
              tables[f"planner_{kind}"],
              ["mission", "configuration", "seed", "status", "optimum", gap["planner_column"],
               "correct"])
    block("Valid missions and violations, primary reference",
          tables["violations"].query("reference == @primary"),
          [c for c in tables["violations"].columns if c != "reference"])
    block("Mean and sample std over seeds (primary reference and planner scores; "
          "gap sign: positive = dearer than the exact route)",
          tables["seed_summary"][tables["seed_summary"]["reference"].isin(
              [primary, "none (predicted costs)"])],
          ["reference", "configuration", "metric", "mean", "std", "seeds_with_value"])
    block("Score R, formula (3)", tables["score_R"],
          ["reference", "rule", "configuration", "seed", "R", "M", "feasible", "infeasible",
           "not_scorable", "std"] if "std" in tables["score_R"] else
          ["reference", "rule", "configuration", "seed", "R", "M", "feasible", "infeasible",
           "not_scorable"])
    for name, title in (("savings", "Savings, formula (2)"),
                        ("optimality_gap", "Optimality gap, exact to QAOA (NOT savings)")):
        table = tables[f"{name}_summary"]
        block(f"{title}. Sign: {config[name]['sign']}", table,
              [c for c in table.columns if c != "mission_set"])


if __name__ == "__main__":
    main()
