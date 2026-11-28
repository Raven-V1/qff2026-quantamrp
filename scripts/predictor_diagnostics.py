"""Describe the weak points of the chosen predictor. TRAINING and VALIDATION only.

    python scripts/predictor_diagnostics.py

These checks were ADDED AFTER SEEING the validation scores of
scripts/select_predictor.py. They are reported as limitations and are used for no
choice. Test rows are never loaded.

Writes
    results/dev/predictor_diagnostics.csv           training data near the planning distance
    results/dev/predictor_distance_sensitivity.csv  forest_td rate at other distances
    results/dev/predictor_signed_error.csv          too low or too high on validation
and a run record in evidence/runs/.
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.predictors import distance_diagnostics, distance_sensitivity, signed_errors  # noqa: E402
from qff.provenance import git_state, sha256_file, write_run_record  # noqa: E402

CONFIG = "configs/predictor_selection.yaml"
DISTANCES_M = [2.0, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 3.0]  # around v x window = 2.5 m
COMPARED = ("terrain_rate", "terrain_mean", "linear_txd", "forest_td")
OUTPUTS = ("results/dev/predictor_diagnostics.csv",
           "results/dev/predictor_distance_sensitivity.csv",
           "results/dev/predictor_signed_error.csv")


def read_yaml(path: str) -> dict:
    return yaml.safe_load((ROOT / path).read_text())


def main() -> None:
    config = read_yaml(CONFIG)
    seeds = read_yaml(config["data"]["seeds_from"])["seeds"]
    window = read_yaml(config["edge_conversion"]["window_from"])["segments"]["window_s"]
    segments = ROOT / config["data"]["segments"]
    state = git_state(ROOT)  # taken before this script writes anything
    specs = {spec["name"]: spec for spec in config["candidates"]}

    tables = (distance_diagnostics(segments),
              distance_sensitivity(segments, specs["forest_td"], seeds, DISTANCES_M, window),
              signed_errors(segments, [specs[name] for name in COMPARED], seeds))
    for path, table in zip(OUTPUTS, tables):
        table.round(6).to_csv(ROOT / path, index=False)

    pd.set_option("display.width", 220)
    print("POST HOC diagnostics (added after seeing validation scores; used for no choice)\n")
    print("Moving TRAINING segments per terrain:")
    print(tables[0].round(3).to_string(index=False))
    print("\nforest_td rate (A·s/m, mean over seeds) by planning distance (m):")
    print(tables[1].pivot(index="terrain", columns="distance_m",
                          values="rate_As_per_m").round(2).to_string())
    print("\nSigned error on moving VALIDATION segments (predicted - measured, A·s):")
    print(tables[2].round(3).to_string(index=False))

    write_run_record(ROOT, "scripts/predictor_diagnostics.py",
                     configs=[CONFIG, config["data"]["seeds_from"],
                              config["edge_conversion"]["window_from"]],
                     outputs=list(OUTPUTS), repo=state,
                     extra={"seeds": seeds, "post_hoc": True,
                            "input_sha256": {config["data"]["segments"]: sha256_file(segments)}})


if __name__ == "__main__":
    main()
