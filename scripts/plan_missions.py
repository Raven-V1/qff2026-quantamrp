"""Plan missions with the three configurations of configs/evaluator.yaml.

    python scripts/plan_missions.py             # development: VALIDATION, classical only
    python scripts/plan_missions.py --stage9    # TEST missions, all three configurations

Without --stage9 test missions are refused and no QAOA is run: only the distance
reference and the exact classical control are planned. With --stage9 the frozen
QAOA planner also runs (seeds 11, 23, 37), the git tree must be clean, and an
existing result is never overwritten.

This script never looks at reference costs. It saves routes.csv, which must be
committed before scripts/evaluate_routes.py judges it. The route graphs are
constructed scenarios, not real geographic paths.

Writes <out>/routes.csv, <out>/planning_times.csv (run times, not
reproducible), <out>/runs/ (QAOA runs only) and a run record in evidence/runs/.
Without --stage9 both file names start with reference_dev_validation_.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import load_predictor  # noqa: E402
from qff.evaluator import (check_missions, load_config, mission_path, output_name,  # noqa: E402
                           require_frozen)
from qff.planning import ROUTE_COLUMNS, plan_all  # noqa: E402
from qff.provenance import git_state, machine_specs, write_run_record  # noqa: E402
from qff.scenarios import SCENARIO_NOTE, load_scenario, validate  # noqa: E402

CONFIGS = ["configs/evaluator.yaml", "configs/predictor.yaml", "configs/qaoa.yaml",
           "configs/seeds.yaml", "configs/mission_split.yaml"]
DEV_OUT = "results/dev/evaluator"
TEST_OUT = "results/test"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage9", action="store_true",
                        help="allow TEST missions and run the frozen QAOA planner")
    parser.add_argument("--missions", nargs="+",
                        help="default: all validation missions, or all test ones with --stage9")
    parser.add_argument("--out", help=f"default: {DEV_OUT}, or {TEST_OUT} with --stage9")
    args = parser.parse_args()

    config = load_config(ROOT / "configs/evaluator.yaml")
    split = yaml.safe_load((ROOT / "configs/mission_split.yaml").read_text())
    names = args.missions or split["test" if args.stage9 else "validation"]
    check_missions(names, split, args.stage9)  # before any scenario file is opened
    sets = {"test" if name in split["test"] else "validation" for name in names}
    if len(sets) != 1:
        sys.exit("plan validation and test missions in separate runs (separate --out folders)")
    mission_set = sets.pop()
    out = ROOT / (args.out or (TEST_OUT if args.stage9 else DEV_OUT))
    state = git_state(ROOT)  # taken before this script writes anything
    if args.stage9:
        require_frozen(ROOT)
        if (out / "routes.csv").exists():
            sys.exit(f"{out}/routes.csv exists: stage 9 results are not overwritten")

    predictor = load_predictor(ROOT / "configs/predictor.yaml")
    settings = yaml.safe_load((ROOT / "configs/qaoa.yaml").read_text())
    seeds = yaml.safe_load((ROOT / "configs/seeds.yaml").read_text())["seeds"]
    if seeds != config["seeds"]["values"]:
        sys.exit("configs/seeds.yaml and configs/evaluator.yaml name different seeds")
    if not settings.get("forbid_two_cycles"):
        sys.exit("configs/qaoa.yaml is not the frozen planner (forbid_two_cycles is off)")

    scenarios, scenario_files = {}, []
    for name in names:
        path = mission_path(ROOT, name)
        scenarios[name] = load_scenario(path)
        problems = [c.name for c in validate(scenarios[name]) if not c.ok]
        if scenarios[name].name != name or problems:
            sys.exit(f"{name} rejected: {problems or 'name differs from the file name'}")
        scenario_files.append(str(path.relative_to(ROOT)))

    print(f"missions read: {mission_set.upper()} ({', '.join(names)})")
    print(f"{SCENARIO_NOTE}. QAOA: {'ON' if args.stage9 else 'off'}. No reference cost is read.")
    print(f"commit {state['commit'][:7]}, dirty {state['dirty']}")
    out.mkdir(parents=True, exist_ok=True)
    routes, times, run_files = plan_all(
        scenarios, mission_set, config, predictor, settings, seeds, out,
        with_qaoa=args.stage9, state=state, stage9=args.stage9)

    routes_path = out / output_name("routes.csv", args.stage9)
    pd.DataFrame(routes, columns=ROUTE_COLUMNS).to_csv(routes_path, index=False)
    pd.DataFrame(times).assign(**machine_specs()).to_csv(
        out / output_name("planning_times.csv", args.stage9), index=False)
    outputs = [str(p.relative_to(ROOT)) for p in [routes_path, *run_files]]
    write_run_record(ROOT, "scripts/plan_missions.py", configs=CONFIGS + scenario_files,
                     outputs=outputs, repo=state,
                     extra={"stage9": args.stage9, "mission_set": mission_set,
                            "missions": names, "qaoa": args.stage9, "seeds": seeds})
    if args.stage9:
        print(f"\nNEXT: commit {out.relative_to(ROOT)} before running evaluate_routes.py")


if __name__ == "__main__":
    main()
