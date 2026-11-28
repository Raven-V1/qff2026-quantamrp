"""Count the TEST segments available for the reference cost, using distances only.

    python scripts/count_reference_band.py

Step 0 of stage 8b (asked by Carlos): how many moving test segments of each
terrain travelled 2.0 to 3.0 m in their 10 s window? This is a COUNT. The script
loads only the columns named in COLUMNS, so no current and no charge value of any
segment is ever read. Nothing is predicted or scored.

Writes results/dev/reference_band_counts.csv and a run record in evidence/runs/.
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.provenance import sha256_file, write_run_record  # noqa: E402
from qff.scenarios import TERRAINS  # noqa: E402

SEGMENTS = "results/dev/segments.csv"
OUTPUT = "results/dev/reference_band_counts.csv"
# usecols below makes pandas skip every other column of the file
COLUMNS = ["recording_id", "terrain", "split", "distance_m"]
BAND_M = (2.0, 3.0)  # both ends included


def main() -> None:
    min_moving = yaml.safe_load((ROOT / "configs/data.yaml").read_text())["segments"]["min_distance_m"]
    seg = pd.read_csv(ROOT / SEGMENTS, usecols=COLUMNS)
    test = seg[seg["split"] == "test"]
    print(f"split read: TEST, columns loaded: {', '.join(seg.columns)} (counts only)")

    rows = []
    for terrain in TERRAINS:
        own = test[test["terrain"] == terrain]
        moving = own[own["distance_m"] >= min_moving]
        band = moving[moving["distance_m"].between(*BAND_M)]
        mixed = band["recording_id"].str.startswith("MIXED/")
        rows.append({"terrain": terrain, "test_segments": len(own),
                     "moving_segments": len(moving),
                     "moving_recordings": moving["recording_id"].nunique(),
                     "band_from_m": BAND_M[0], "band_to_m": BAND_M[1],
                     "band_segments": len(band),
                     "band_recordings": band["recording_id"].nunique(),
                     "band_segments_from_mixed": int(mixed.sum())})
    table = pd.DataFrame(rows)
    table.to_csv(ROOT / OUTPUT, index=False)
    pd.set_option("display.width", 200)
    print(table.to_string(index=False))

    write_run_record(ROOT, "scripts/count_reference_band.py", configs=["configs/data.yaml"],
                     outputs=[OUTPUT],
                     extra={"split": "test", "columns_loaded": COLUMNS, "counts_only": True,
                            "input_sha256": {SEGMENTS: sha256_file(ROOT / SEGMENTS)}})


if __name__ == "__main__":
    main()
