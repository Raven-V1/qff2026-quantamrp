"""Check that stage 9 and the frozen validation QAOA runs can be reproduced.

    python scripts/reproduce_stage9.py --stage9 [--work FOLDER]

Run it from a repository in which the stage 9 results are committed. It clones
the repository into a new folder, goes back to the commit just before the test
routes were added, and runs the stage 9 commands of the README again THERE
(committing inside the clone where the protocol asks for it). Then it compares
every committed file of results/test/ with the clone's, repeats the 12 frozen
validation QAOA runs and compares those too. Nothing in this repository is
changed. It takes about as long as the QAOA runs themselves.

Files must be byte for byte identical, except for what cannot repeat:
    timing.json, planning_times.csv, training_times.csv   run times: not compared
    summary.json     compared without its "provenance" entry (it names the commit)
    runs.csv         compared without the column runtime_s
    summary.csv      compared without the columns runtime_s_*
Exit code 1 if anything else differs. The route graphs are constructed scenarios.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
TIMES = {"timing.json", "planning_times.csv", "training_times.csv"}
SAME, SAME_EXCEPT, SKIPPED, DIFFERENT = (
    "identical", "identical except provenance commit or run time columns",
    "run times, not compared", "DIFFERENT")


def git(folder: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True,
                          text=True).stdout.strip()


def compare(original: Path, copy: Path) -> str:
    """One file of this repository against the same file made in the clone."""
    if original.name in TIMES:
        return SKIPPED if copy.exists() else DIFFERENT
    if not copy.exists():
        return DIFFERENT
    if original.read_bytes() == copy.read_bytes():
        return SAME
    if original.name == "summary.json":
        pair = [json.loads(p.read_text()) for p in (original, copy)]
        for content in pair:
            content.pop("provenance", None)
        return SAME_EXCEPT if pair[0] == pair[1] else DIFFERENT
    if original.name in ("runs.csv", "summary.csv"):
        # dtype=str: compare the written text of every other cell
        pair = [pd.read_csv(p, dtype=str) for p in (original, copy)]
        pair = [t.drop(columns=[c for c in t.columns if c.startswith("runtime_s")])
                for t in pair]
        return SAME_EXCEPT if pair[0].equals(pair[1]) else DIFFERENT
    return DIFFERENT


def report(title: str, clone: Path, files: list[str]) -> bool:
    results = {name: compare(ROOT / name, clone / name) for name in files}
    print(f"\n{title}: {len(files)} files")
    for verdict in (SAME, SAME_EXCEPT, SKIPPED, DIFFERENT):
        names = [n for n, v in results.items() if v == verdict]
        print(f"  {len(names):4d}  {verdict}")
        if verdict == DIFFERENT:
            for name in names:
                print(f"        {name}")
    return DIFFERENT not in results.values()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage9", action="store_true", help="required: reads TEST data")
    parser.add_argument("--work", help="an empty or new folder for the clone")
    args = parser.parse_args()
    if not args.stage9:
        sys.exit("refused: this reruns the test missions, so it needs --stage9")

    added = git(ROOT, "log", "--diff-filter=A", "--format=%H", "--", "results/test/routes.csv")
    if not added:
        sys.exit("results/test/routes.csv is not committed: nothing to reproduce")
    start = git(ROOT, "rev-parse", added.split()[-1] + "~1")
    worked = yaml.safe_load((ROOT / "configs/evaluator.yaml").read_text())[
        "protocol"]["worked_example_mission"]

    work = Path(args.work) if args.work else Path(tempfile.mkdtemp(prefix="qff_repro_"))
    clone = work / "clone"
    if clone.exists():
        sys.exit("the work folder already holds a clone: give a new folder")
    work.mkdir(parents=True, exist_ok=True)
    git(ROOT, "clone", "--quiet", str(ROOT), str(clone))
    git(clone, "checkout", "--quiet", "--detach", start)
    (clone / "data").symlink_to(ROOT / "data")  # the dataset is not in git
    print(f"clone made at commit {start[:7]} (the commit before the test routes)")

    def run(*command: str) -> None:
        print("  $ python scripts/" + " ".join(command), flush=True)
        done = subprocess.run([sys.executable, str(clone / "scripts" / command[0]),
                               *command[1:]], cwd=clone, capture_output=True, text=True)
        if done.returncode != 0:
            sys.exit(f"{command[0]} failed in the clone:\n{done.stdout}\n{done.stderr}")

    def commit(message: str) -> None:
        git(clone, "add", "results/test")
        git(clone, "-c", "user.name=reproduction", "-c", "user.email=repro@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", message)

    example = "results/test/worked_example"
    run("check_exhaustive.py", "--stage9")
    run("plan_missions.py", "--stage9")
    run("plan_missions.py", "--stage9", "--missions", worked, "--out", example)
    commit("routes")
    run("evaluate_routes.py", "--stage9", "--rates-only")
    commit("reference rates")
    run("evaluate_routes.py", "--stage9")
    run("evaluate_routes.py", "--stage9", "--routes", f"{example}/routes.csv")
    run("plot_pred_vs_ref.py", "--stage9")

    here = git(ROOT, "ls-files", "results/test").split("\n")
    made = {str(p.relative_to(clone)) for p in (clone / "results/test").rglob("*")
            if p.is_file()}
    ok = report("Stage 9 outputs (results/test)", clone, here)
    extra = sorted(made - set(here))
    if extra:
        ok = False
        print("  made by the clone but not committed here:", ", ".join(extra))

    run("run_frozen_validation.py")
    folder = "results/dev/frozen_validation"
    frozen = [name for name in git(ROOT, "ls-files", folder).split("\n")
              if "_seed" in name or Path(name).name in ("runs.csv", "summary.csv")]
    runs = len({Path(name).parent.name for name in frozen if "_seed" in name})
    ok = report(f"Frozen validation QAOA runs ({runs} runs, interim costs)", clone,
                frozen) and ok
    print(f"\nResult: {'everything reproduced' if ok else 'SOMETHING DIFFERS'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
