"""Check that this machine can reproduce our results, before running anything.

Run from the repo root (with the venv active):
    python scripts/check_repro.py

Each check prints PASS, WARN or FAIL:
    FAIL  something that would change the numbers (wrong data, wrong seeds,
          wrong package version). The script exits with code 1.
    WARN  worth knowing but does not change the numbers (for example
          uncommitted changes while still developing).

Checks:
  1. seeds in configs/seeds.yaml are exactly 11, 23, 37 (RULE.md section 2)
  2. every package pinned with == in requirements.txt is installed at that version
  3. the BorealTC clone is at the commit in manifests/borealtc_commit.txt
  4. every BorealTC pro_ file matches its SHA-256 in manifests/borealtc_files.csv,
     and there are no extra or missing files
  5. the repo has no uncommitted changes (WARN only)
"""

import subprocess
import sys
from importlib import metadata
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.data import file_manifest  # noqa: E402
from qff.provenance import git_state  # noqa: E402

OFFICIAL_SEEDS = [11, 23, 37]
results = []  # (status, message) for the final summary


def report(status: str, message: str) -> None:
    results.append((status, message))
    print(f"[{status}] {message}")


def check_seeds() -> None:
    seeds = yaml.safe_load((ROOT / "configs/seeds.yaml").read_text())["seeds"]
    if seeds == OFFICIAL_SEEDS:
        report("PASS", f"seeds {seeds}")
    else:
        report("FAIL", f"seeds are {seeds}, expected {OFFICIAL_SEEDS}")


def check_packages() -> None:
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if "==" not in line:
            continue  # unpinned packages are frozen in requirements-lock.txt instead
        name, wanted = (part.strip() for part in line.split("=="))
        try:
            found = metadata.version(name)
        except metadata.PackageNotFoundError:
            report("FAIL", f"{name} not installed (need {wanted})")
            continue
        status = "PASS" if found == wanted else "FAIL"
        report(status, f"{name} {found}" + ("" if found == wanted else f", need {wanted}"))
    py = ".".join(map(str, sys.version_info[:3]))
    # Tested on 3.12; another version is allowed but flagged.
    report("PASS" if sys.version_info[:2] == (3, 12) else "WARN", f"python {py} (tested on 3.12)")


def check_borealtc() -> None:
    clone = ROOT / "data/BorealTC"
    if not clone.exists():
        report("FAIL", "data/BorealTC missing; run scripts/setup_mint.sh")
        return
    wanted = (ROOT / "manifests/borealtc_commit.txt").read_text().strip()
    found = subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"],
                           capture_output=True, text=True).stdout.strip()
    if found == wanted:
        report("PASS", f"BorealTC commit {found[:12]}")
    else:
        report("FAIL", f"BorealTC commit {found[:12] or '?'}, expected {wanted[:12]}")

    # Compare fresh fingerprints with the committed manifest, file by file.
    expected = pd.read_csv(ROOT / "manifests/borealtc_files.csv").set_index("recording_id")["sha256"]
    current = file_manifest(clone / "data/borealtc").set_index("recording_id")["sha256"]
    missing = sorted(set(expected.index) - set(current.index))
    extra = sorted(set(current.index) - set(expected.index))
    changed = sorted(r for r in expected.index.intersection(current.index)
                     if expected[r] != current[r])
    if not (missing or extra or changed):
        report("PASS", f"{len(current)} BorealTC pro_ files match their SHA-256")
    for label, items in (("missing", missing), ("unexpected", extra), ("changed", changed)):
        if items:
            report("FAIL", f"{len(items)} {label} BorealTC files: {', '.join(items[:5])}")


def check_git() -> None:
    state = git_state(ROOT)
    if state["commit"] is None:
        report("WARN", "not a git checkout; results cannot be tied to a commit")
    elif state["dirty"]:
        report("WARN", f"uncommitted changes on top of {state['commit'][:12]}")
    else:
        report("PASS", f"clean checkout at {state['commit'][:12]}")


def main() -> None:
    check_seeds()
    check_packages()
    check_borealtc()
    check_git()
    fails = sum(s == "FAIL" for s, _ in results)
    warns = sum(s == "WARN" for s, _ in results)
    print(f"\n{len(results)} checks: {fails} FAIL, {warns} WARN")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
