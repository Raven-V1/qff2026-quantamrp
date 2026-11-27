"""Build the segment table from the real BorealTC recordings.

Run from the repo root (with the venv active):
    python scripts/build_segments.py

Writes:
    manifests/borealtc_files.csv      SHA-256 of every pro_ file used
    manifests/split_provisional.csv   recording -> train / val / test (PROVISIONAL)
    results/dev/segments.csv          one row per segment, with its split
and prints a short summary. Nothing here trains a model.
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.data import FEATURE_AVAILABILITY, file_manifest, segment_recordings  # noqa: E402
from qff.provenance import write_run_record  # noqa: E402
from qff.splits import assign_splits  # noqa: E402


def main() -> None:
    cfg = yaml.safe_load((ROOT / "configs/data.yaml").read_text())
    data_root = ROOT / cfg["dataset_root"]

    manifest = file_manifest(data_root)
    manifest.to_csv(ROOT / "manifests/borealtc_files.csv", index=False)

    seg = segment_recordings(data_root, **cfg["segments"])

    sp = cfg["split"]
    sizes = dict(zip(manifest["recording_id"], manifest["rows"]))
    splits = assign_splits(sizes, sp["fractions"], sp["seed"], sp["mixed_split"])
    splits.to_csv(ROOT / "manifests/split_provisional.csv", index=False)
    seg = seg.merge(splits[["recording_id", "split"]], on="recording_id", how="left")

    out = ROOT / "results/dev"
    out.mkdir(parents=True, exist_ok=True)
    seg.round(6).to_csv(out / "segments.csv", index=False)

    # ---- summary (development only; the test part is counted, not analyzed) ----
    pd.set_option("display.width", 160)
    print(f"{len(manifest)} recordings, {len(seg)} segments of {cfg['segments']['window_s']} s\n")
    print("Segments per terrain and split:")
    print(pd.crosstab(seg["terrain"], seg["split"], margins=True), "\n")
    print("Recordings per terrain and split:")
    print(pd.crosstab(splits["folder"], splits["split"], margins=True), "\n")
    train = seg[seg["split"] == "train"]
    print("Training segments only: share moving, median charge per metre (A*s/m):")
    print(train.groupby("terrain").agg(
        segments=("segment_id", "size"),
        moving_share=("moving", "mean"),
        median_charge_per_m=("charge_per_m_As", "median"),
    ).round(2), "\n")
    print("Input availability:")
    for name, when in FEATURE_AVAILABILITY.items():
        print(f"  {name:16s} {when}")

    write_run_record(ROOT, "scripts/build_segments.py",
                     configs=["configs/data.yaml"],
                     outputs=["manifests/borealtc_files.csv", "manifests/split_provisional.csv",
                              "results/dev/segments.csv"],
                     extra={"recordings": len(manifest), "segments": len(seg)})


if __name__ == "__main__":
    main()
