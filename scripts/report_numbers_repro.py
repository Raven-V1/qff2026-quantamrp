"""Write the tables of section 12 (reproduction) and the hash list of the README.

    python scripts/report_numbers_repro.py        (venv active; .venv-pdf must exist)

Fills the blocks between
    <!-- BEGIN REPRO name -->  and  <!-- END REPRO name -->
in report/sections/12_reproduction.md and README.md. Nothing is run or scored.
Every value is read from:
    - the run record of the test planning run (versions, platform, config hashes);
    - the saved timing file of one test run (processor and memory);
    - the installed packages' own metadata (licences);
    - the configuration files themselves (SHA-256);
    - git (commit times).
It stops if a configuration file or a package differs from the run record.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from report_numbers import require  # noqa: E402
# the table helper that keeps columns of words aligned to the left
from report_numbers_setup import md_table  # noqa: E402

SECTION = ROOT / "report/sections/12_reproduction.md"
README = ROOT / "README.md"
RECORD = ROOT / "evidence/runs/20261128T223925Z_plan_missions.json"
TIMING = ROOT / "results/test/runs/grid3x3_s23_m0_seed11/timing.json"
REPO = "https://github.com/Raven-V1/qff2026-quantamrp"
PDF_PACKAGES = ["pypandoc_binary", "weasyprint", "matplotlib"]

FROZEN = [  # (commit, what it fixed)
    ("4ab5899", "Recording-level split (`manifests/split.csv`)"),
    ("4fba9b0", "QAOA planner and its settings"),
    ("42b8583", "Cost predictor `forest_td`"),
    ("c36802d", "Evaluator definition approved"),
    ("c0f3bd1", "**Freeze** of evaluator, planning, plot and report code"),
    ("92ed045", "Test routes (before any reference cost)"),
    ("922fcad", "Test reference rates"),
    ("f457919", "Test scores, errors and figures"),
    ("31d5cb8", "Evidence: `run_all.sh` and the repetition check"),
]
BEFORE_FREEZE = [  # (commit, change)
    ("d39e24a", "Savings and optimality gap in separate tables, signs in the headers"),
    ("5695f6f", "Cost labels `predicted (forest_td@42b8583)` and `distance` in the test files"),
    ("5695f6f", "Exhaustive QUBO check extended to the test missions"),
    ("5695f6f", "Reference rates as a separate step that the scoring run must match"),
    ("5695f6f", "Every returned route, distance routes too, also costed and checked under "
                "`forest_td`"),
    ("5695f6f", "Report-number script for the test results and the repetition script"),
    (None, "Dress rehearsal in a throwaway clone on validation data relabelled as test "
           "(no commit of its own; recorded in the Decisions log, Nov 28, 16:31)"),
    ("c0f3bd1", "Development tables regenerated with the new columns; this commit is the freeze"),
    ("56147ad", "Freeze commit hash written into `configs/evaluator.yaml`"),
]
HASHED = ["configs/seeds.yaml", "configs/mission_split.yaml", "configs/qaoa.yaml",
          "configs/predictor.yaml", "configs/evaluator.yaml", "configs/data.yaml",
          "configs/grids.yaml", "manifests/split.csv", "manifests/borealtc_files.csv"]


def sha256(path: str) -> str:
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def commit_link(commit: str | None) -> str:
    return "-" if commit is None else f"[`{commit}`]({REPO}/commit/{commit})"


def commit_time(commit: str) -> str:
    """When the commit was made, in the time zone the team worked in (CST)."""
    out = subprocess.run(
        ["git", "log", "-1", "--format=%cd", "--date=format-local:%b %d %H:%M", commit],
        cwd=ROOT, env={"TZ": "America/Chicago", "PATH": "/usr/bin:/bin"},
        capture_output=True, text=True, check=True)
    return out.stdout.strip()


def licence(info) -> str:
    """The licence a package declares about itself, as short as it states it."""
    if info.get("License-Expression"):
        return info["License-Expression"]
    declared = (info.get("License") or "").strip()
    if declared and "\n" not in declared and len(declared) < 40:
        return declared
    classes = [c.split("::")[-1].strip() for c in info.get_all("Classifier") or []
               if c.startswith("License")]
    require(bool(classes), f"{info['Name']} declares no licence")
    return ", ".join(classes)


def record() -> dict:
    return json.loads(RECORD.read_text())


def versions() -> str:
    run = record()
    rows = [["Python", run["python"], "PSF"]]
    for name, version in run["packages"].items():
        installed = metadata.metadata(name)
        require(installed["Version"] == version,
                f"{name} {installed['Version']} is installed, the test run used {version}")
        rows.append([name, version, licence(installed)])
    machine = json.loads(TIMING.read_text())["machine"]
    return md_table(["Component", "Version", "Licence it declares"], rows) + (
        f"\n\nTable 12.1. Software of the test planning run (`{RECORD.relative_to(ROOT)}`). "
        f"Machine: {machine['cpu']}, {machine['logical_cores']} logical cores, "
        f"{machine['memory_total_GB']} GB memory, platform `{run['platform']}`. Python's "
        f"licence is the Python Software Foundation licence; the others are read from the "
        f"installed packages.")


def pdf_tools() -> str:
    site = list((ROOT / ".venv-pdf/lib").glob("python*/site-packages"))
    require(len(site) == 1, "build .venv-pdf first (see scripts/build_pdf.py)")
    found = {d.metadata["Name"].lower(): d
             for d in metadata.distributions(path=[str(site[0])])}
    parts = []
    for name in PDF_PACKAGES:
        info = found[name.lower()].metadata
        parts.append(f"{name} {info['Version']} ({licence(info)})")
    notice = (site[0] / "pypandoc/files/copyright.pandoc").read_text()
    require("version 2 or later" in notice, "the pandoc licence text changed")
    return ("The PDF is built in a separate environment (`.venv-pdf`, pins in "
            "`report/requirements-pdf.txt`): " + ", ".join(parts) + ". `pypandoc_binary` "
            "bundles the program Pandoc, which has its own licence (GPL version 2 or "
            "later). These tools are used to build the PDF and are not part of our code.")


def dataset() -> str:
    commit = (ROOT / "manifests/borealtc_commit.txt").read_text().strip()
    require(commit == record()["borealtc_commit"], "dataset commit differs from the run")
    seeds = ", ".join(str(s) for s in yaml.safe_load(
        (ROOT / "configs/seeds.yaml").read_text())["seeds"])
    return (f"- **Official seeds:** {seeds}, for every stochastic component "
            f"(`configs/seeds.yaml`). Every run is reported.\n"
            f"- **Data:** BorealTC, branch `python`, folder `data/borealtc`, commit "
            f"`{commit}`. `manifests/borealtc_files.csv` holds a SHA-256 fingerprint of every "
            f"file read.")


def commits() -> str:
    rows = [[commit_link(c), commit_time(c), what] for c, what in FROZEN]
    return md_table(["Commit", "Time (CST)", "What it fixed"], rows) + (
        "\n\nTable 12.2. Frozen versions, in order. The commit this PDF was built from is "
        "printed below.")


def hashes() -> str:
    used = record()["configs"]
    rows = []
    for path in HASHED:
        digest = sha256(path)
        require(used.get(path, digest) == digest, f"{path} differs from the test run")
        rows.append([f"`{path}`", f"`{digest}`"])
    return md_table(["File", "SHA-256"], rows) + (
        "\n\nTable 12.3. Fingerprints of the configuration and manifest files. Where the test "
        "planning run read a file, its run record holds the same value.")


def before_freeze() -> str:
    rows = [[commit_link(c), "-" if c is None else commit_time(c), what]
            for c, what in BEFORE_FREEZE]
    return md_table(["Commit", "Time (CST)", "Change made before the freeze"], rows) + (
        "\n\nTable 12.4. Changes of the last preparation step, made before any test output "
        "existed.")


def readme_hashes() -> str:
    frozen = md_table(["Commit", "What it fixed"],
                      [[commit_link(c), what] for c, what in FROZEN])
    files = md_table(["File", "SHA-256"], [[f"`{p}`", f"`{sha256(p)}`"] for p in HASHED])
    return frozen + "\n\n" + files


def fill(path: Path, blocks: dict) -> None:
    content = path.read_text()
    for name, make in blocks.items():
        begin, end = f"<!-- BEGIN REPRO {name} -->", f"<!-- END REPRO {name} -->"
        require(content.count(begin) == 1 and content.count(end) == 1,
                f"{path.name} needs exactly one pair of markers for {name}")
        head, rest = content.split(begin)
        _, tail = rest.split(end)
        content = f"{head}{begin}\n{make()}\n{end}{tail}"
    path.write_text(content)
    print(f"Wrote {len(blocks)} blocks into {path.relative_to(ROOT)}")


def main() -> None:
    fill(SECTION, {"versions": versions, "pdf_tools": pdf_tools, "dataset": dataset,
                   "commits": commits, "hashes": hashes, "before_freeze": before_freeze})
    fill(README, {"frozen": readme_hashes})


if __name__ == "__main__":
    main()
