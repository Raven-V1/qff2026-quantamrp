"""Record exactly what produced each result, so any run can be checked later.

Every script calls `write_run_record(...)` at the end. That writes one small
JSON file to evidence/runs/, named after the time and the script, holding:

    - the git commit of this repo, and whether there were uncommitted changes
      ("dirty"); a result from a dirty tree cannot be reproduced from the commit
    - the BorealTC dataset commit
    - Python and package versions
    - the SHA-256 of every config file the script read
    - the SHA-256 of every output file the script wrote

SHA-256 is a fingerprint of a file's bytes: if even one byte changes, the
fingerprint changes. Two runs that print the same output hashes produced
identical files, which is the simplest proof that a run is reproducible.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

# Packages whose versions can change our numbers. Missing ones are recorded as null.
PACKAGES = ["numpy", "pandas", "scikit-learn", "pyyaml", "networkx", "matplotlib",
            "qiskit", "qiskit-aer", "qiskit-optimization", "qiskit-algorithms"]


def sha256_file(path: str | Path) -> str:
    """Fingerprint of a file's contents (read in chunks so big files are fine)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _git(args: list[str], cwd: Path) -> str | None:
    """Run a git command and return its output, or None if git is unavailable."""
    try:
        out = subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                             text=True, check=True)
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def git_state(repo: Path) -> dict:
    """Current commit and whether tracked files have uncommitted changes."""
    commit = _git(["rev-parse", "HEAD"], repo)
    # --untracked-files=no: new untracked files (like fresh outputs) don't count.
    status = _git(["status", "--porcelain", "--untracked-files=no"], repo)
    return {"commit": commit, "dirty": None if status is None else bool(status)}


def machine_specs() -> dict:
    """Processor, core count and memory, needed to interpret run times."""
    def first_value(path: str, key: str) -> str | None:
        try:
            for line in Path(path).read_text().splitlines():
                if line.startswith(key):
                    return line.split(":", 1)[1].strip()
        except OSError:  # these files exist on Linux only
            pass
        return None

    memory = first_value("/proc/meminfo", "MemTotal")
    return {"cpu": first_value("/proc/cpuinfo", "model name"), "logical_cores": os.cpu_count(),
            "memory_total_GB": round(int(memory.split()[0]) / 1024 ** 2, 1) if memory else None}


def package_versions() -> dict:
    versions = {}
    for name in PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return versions


def write_run_record(root: Path, script: str, configs: list[str],
                     outputs: list[str], extra: dict | None = None,
                     repo: dict | None = None) -> Path:
    """Write evidence/runs/<UTC time>_<script>.json and return its path.

    `configs` and `outputs` are paths relative to the repo root.
    `extra` is for anything script-specific (for example the seeds used).
    `repo` is the git state the script saw when it STARTED (from git_state). A
    script that rewrites files tracked by git must pass it, otherwise its own new
    outputs make a run of clean code look "dirty".
    """
    now = datetime.now(timezone.utc)
    borealtc = root / "data/BorealTC"
    record = {
        "script": script,
        "finished_utc": now.isoformat(timespec="seconds"),
        "repo": repo or git_state(root),
        "borealtc_commit": _git(["rev-parse", "HEAD"], borealtc) if borealtc.exists() else None,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": package_versions(),
        "configs": {p: sha256_file(root / p) for p in configs},
        "outputs": {p: sha256_file(root / p) for p in outputs},
        "extra": extra or {},
    }
    out_dir = root / "evidence/runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{now.strftime('%Y%m%dT%H%M%SZ')}_{Path(script).stem}.json"
    path.write_text(json.dumps(record, indent=2) + "\n")
    if record["repo"]["dirty"]:
        print("NOTE: uncommitted changes in the repo; this run is not tied to a clean commit.")
    print(f"Run record: {path.relative_to(root)}")
    return path
