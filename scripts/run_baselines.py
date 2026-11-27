"""Fit the baseline predictors on training segments, score them on validation.

Run from the repo root after build_segments.py:
    python scripts/run_baselines.py

Writes results/dev/baselines_val.csv (every model, seed and terrain) and prints
a summary. Development only: the test part is not loaded.
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.baselines import CATEGORICAL, NUMERIC, TARGET, errors, make_models  # noqa: E402
from qff.provenance import sha256_file, write_run_record  # noqa: E402
from qff.splits import load_dev_segments  # noqa: E402


def main() -> None:
    seeds = yaml.safe_load((ROOT / "configs/seeds.yaml").read_text())["seeds"]
    seg = load_dev_segments(ROOT / "results/dev/segments.csv")  # no test rows
    train = seg[seg["split"] == "train"]
    val = seg[seg["split"] == "val"]
    X_cols = CATEGORICAL + NUMERIC

    rows = []
    for seed in seeds:
        for name, model in make_models(seed).items():
            model.fit(train[X_cols], train[TARGET])
            pred = model.predict(val[X_cols])
            groups = [("ALL", val.index)] + list(val.groupby("terrain").groups.items())
            for terrain, idx in groups:
                where = val.index.get_indexer(idx)
                rows.append({"model": name, "seed": seed, "terrain": terrain,
                             **errors(val.loc[idx, TARGET], pred[where])})

    res = pd.DataFrame(rows)
    out = ROOT / "results/dev/baselines_val.csv"
    res.round(4).to_csv(out, index=False)

    pd.set_option("display.width", 160)
    print(f"Train {len(train)} segments, validation {len(val)} segments. Target: {TARGET} (A*s per 10 s)")
    print(f"Validation target: mean {val[TARGET].mean():.1f}, std {val[TARGET].std():.1f}\n")
    overall = res[res["terrain"] == "ALL"].groupby("model")[["MAE", "RMSE"]].agg(["mean", "std"])
    print("All validation segments, mean and std over seeds", seeds, "(std 0 = not random):")
    print(overall.loc[["mean", "distance", "linear", "forest"]].round(1), "\n")
    by_t = res[res["terrain"] != "ALL"].groupby(["terrain", "model"])["MAE"].mean().unstack()
    n = res[(res["terrain"] != "ALL") & (res["model"] == "mean") & (res["seed"] == seeds[0])].set_index("terrain")["n"]
    print("MAE by terrain (mean over seeds):")
    print(by_t[["mean", "distance", "linear", "forest"]].assign(n=n).round(1))
    print(f"\nSaved {out.relative_to(ROOT)}")

    write_run_record(ROOT, "scripts/run_baselines.py",
                     configs=["configs/seeds.yaml"],
                     outputs=["results/dev/baselines_val.csv"],
                     extra={"seeds": seeds,
                            # the segment table this run read, so it can be matched to its build run
                            "input_sha256": {"results/dev/segments.csv":
                                             sha256_file(ROOT / "results/dev/segments.csv")}})


if __name__ == "__main__":
    main()
