"""Compute every data number used in report section 3 and write it into the text.

Run from the repo root (with the venv active), after build_segments.py:
    python scripts/report_numbers.py

Reads only files that are part of this repo:
    manifests/borealtc_commit.txt    which dataset version
    manifests/borealtc_files.csv     one row per recording file (size, rows, hash)
    manifests/split.csv              recording -> train / val / test (frozen)
    results/dev/segments.csv         one row per segment
    configs/data.yaml                the settings used to build the segments

Writes the tables inside report/sections/03_dataset_and_target.md. Each table
sits between two marker comments (invisible when the Markdown is displayed):

    <!-- BEGIN NUMBERS name -->
    <!-- END NUMBERS name -->

Do not edit text between the markers by hand: change this script and rerun it.
If `git diff` shows no change after a run, the report matches the data.

Rule followed here: counts and durations use all recordings, but statistics of
the TARGET (the thing we predict) use TRAINING segments only, so that writing
the report never means looking at validation or test answers.
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
SECTION = ROOT / "report/sections/03_dataset_and_target.md"
SPLITS = ["train", "val", "test"]


# ---------------------------------------------------------------- small helpers
def md_table(header: list[str], rows: list[list]) -> str:
    """Build a Markdown table. The first column is text, the rest are numbers."""
    lines = ["| " + " | ".join(header) + " |",
             # "---:" right-aligns a column, which makes numbers easy to compare
             "|---|" + "---:|" * (len(header) - 1)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def require(condition: bool, message: str) -> None:
    """Stop with a clear message if the input files disagree with each other."""
    if not condition:
        sys.exit(f"Inconsistent inputs: {message}")


def replace_block(text: str, name: str, body: str) -> str:
    """Put `body` between the BEGIN and END markers called `name`."""
    begin = f"<!-- BEGIN NUMBERS {name} -->"
    end = f"<!-- END NUMBERS {name} -->"
    require(text.count(begin) == 1 and text.count(end) == 1,
            f"section file needs exactly one pair of markers for '{name}'")
    before, rest = text.split(begin)
    _, after = rest.split(end)  # the old table between the markers is thrown away
    return f"{before}{begin}\n{body}\n{end}{after}"


# ---------------------------------------------------------------- load and check
def load() -> dict:
    cfg = yaml.safe_load((ROOT / "configs/data.yaml").read_text())
    files = pd.read_csv(ROOT / "manifests/borealtc_files.csv")
    split = pd.read_csv(ROOT / "manifests/split.csv")
    seg = pd.read_csv(ROOT / "results/dev/segments.csv")
    commit = (ROOT / "manifests/borealtc_commit.txt").read_text().strip()

    # The folder name is the part before the slash: "SNOW/pro_03" -> "SNOW".
    files["folder"] = files["recording_id"].str.split("/").str[0]

    ids = set(files["recording_id"])
    require(ids == set(split["recording_id"]), "file and split manifests list different recordings")
    require(set(seg["recording_id"]) <= ids, "segments.csv has a recording missing from the manifest")

    # Each segment must carry the same split as its recording (no leakage).
    expected = seg["recording_id"].map(split.set_index("recording_id")["split"])
    require((seg["split"] == expected).all(), "segment splits differ from the split manifest")

    # All segments are the same fixed-length window.
    require(seg["n_samples"].nunique() == 1 and seg["duration_s"].nunique() == 1,
            "segments do not all have the same length")
    require(seg["duration_s"].iloc[0] == cfg["segments"]["window_s"], "window length differs from config")

    threshold = cfg["segments"]["min_distance_m"]
    require((seg["moving"] == (seg["distance_m"] >= threshold)).all(), "'moving' flag differs from config")

    # Target definition: charge = mean current x duration (allowing for rounding).
    gap = (seg["charge_As"] - seg["mean_current_A"] * seg["duration_s"]).abs()
    require(gap.max() < 1e-4, "charge_As does not equal mean current x duration")

    # Samples used by segments can never exceed the samples in the file.
    used = seg.groupby("recording_id")["n_samples"].sum()
    files["used"] = files["recording_id"].map(used).fillna(0).astype(int)
    require((files["used"] <= files["rows"]).all(), "segments use more samples than a file has")

    rate_hz = seg["n_samples"].iloc[0] / seg["duration_s"].iloc[0]
    return {"cfg": cfg, "files": files, "split": split, "seg": seg,
            "commit": commit, "rate_hz": rate_hz}


# ---------------------------------------------------------------- one function per table
def table_overview(d: dict) -> str:
    files, rate = d["files"], d["rate_hz"]
    minutes = lambda rows: rows / rate / 60  # samples -> seconds -> minutes
    single = files[files["folder"] != "MIXED"]
    return md_table(["Quantity", "Value"], [
        ["BorealTC commit", f"`{d['commit']}`"],
        ["Wheel-service files (`pro_XX.csv`) used", len(files)],
        ["Samples in those files", f"{files['rows'].sum():,}"],
        ["Sampling rate (Hz)", f"{rate:.1f}"],
        ["Total duration, all folders (min)", f"{minutes(files['rows'].sum()):.1f}"],
        ["Total duration without MIXED (min)", f"{minutes(single['rows'].sum()):.1f}"],
    ])


def table_folders(d: dict) -> str:
    files, rate = d["files"], d["rate_hz"]
    rows = []
    for folder, g in files.groupby("folder"):
        rows.append([folder, len(g), f"{g['rows'].sum():,}", f"{g['rows'].sum() / rate / 60:.1f}",
                     f"{g['rows'].min() / rate:.1f}", f"{g['rows'].max() / rate:.1f}"])
    rows.append(["All", len(files), f"{files['rows'].sum():,}", f"{files['rows'].sum() / rate / 60:.1f}",
                 f"{files['rows'].min() / rate:.1f}", f"{files['rows'].max() / rate:.1f}"])
    return md_table(["Folder", "Recordings", "Samples", "Duration (min)",
                     "Shortest recording (s)", "Longest recording (s)"], rows)


def table_coverage(d: dict) -> str:
    files = d["files"]
    rows = []
    groups = [(folder, g) for folder, g in files.groupby("folder")] + [("All", files)]
    for folder, g in groups:
        total, used = g["rows"].sum(), g["used"].sum()
        rows.append([folder, f"{total:,}", f"{used:,}", f"{total - used:,}",
                     f"{100 * (total - used) / total:.1f}"])
    return md_table(["Folder", "Samples", "In a segment", "In no segment", "In no segment (%)"], rows)


def table_settings(d: dict) -> str:
    seg, cfg = d["seg"], d["cfg"]["segments"]
    return md_table(["Setting or count", "Value"], [
        ["Window length (s)", f"{cfg['window_s']:.1f}"],
        ["Samples per window", int(seg["n_samples"].iloc[0])],
        ["Sampling step (s)", f"{1 / d['rate_hz']:.4f}"],
        ["Distance threshold for the moving flag (m)", cfg["min_distance_m"]],
        ["Segments", len(seg)],
        ["Segments at or above the threshold", int(seg["moving"].sum())],
        ["Segments below the threshold", int((~seg["moving"]).sum())],
    ])


def table_terrain(d: dict) -> str:
    seg = d["seg"]
    mixed = seg["recording_id"].str.startswith("MIXED/")
    rows = []
    groups = [(terrain, g) for terrain, g in seg.groupby("terrain")] + [("All", seg)]
    for terrain, g in groups:
        still = int((~g["moving"]).sum())
        rows.append([terrain, g["recording_id"].nunique(), len(g), int(mixed[g.index].sum()),
                     still, f"{100 * still / len(g):.1f}"])
    return md_table(["Terrain", "Recordings contributing", "Segments", "Of which from MIXED",
                     "Below threshold", "Below threshold (%)"], rows)


def table_split(d: dict) -> str:
    split, seg, files = d["split"], d["seg"], d["files"]
    # Recordings are grouped by folder; segments by their terrain label, which
    # differs from the folder only for the MIXED recording.
    names = sorted(set(split["folder"]) | set(seg["terrain"]))
    rows = []
    for name in names:
        recs = split[split["folder"] == name]["split"].value_counts()
        segs = seg[seg["terrain"] == name]["split"].value_counts()
        rows.append([name] + [int(recs.get(s, 0)) for s in SPLITS]
                    + [int(segs.get(s, 0)) for s in SPLITS])
    rows.append(["All"] + [int((split["split"] == s).sum()) for s in SPLITS]
                + [int((seg["split"] == s).sum()) for s in SPLITS])
    return md_table(["Folder or terrain", "Recordings: train", "Recordings: val", "Recordings: test",
                     "Segments: train", "Segments: val", "Segments: test"], rows)


def table_shares(d: dict) -> str:
    files, seg, cfg = d["files"], d["seg"], d["cfg"]["split"]
    part = files["recording_id"].map(d["split"].set_index("recording_id")["split"])
    rows = [["Target share by length, within each non-MIXED folder (%)"]
            + [f"{100 * cfg['fractions'][s]:.0f}" for s in SPLITS],
            ["Achieved share of samples, all folders (%)"]
            + [f"{100 * files.loc[part == s, 'rows'].sum() / files['rows'].sum():.1f}" for s in SPLITS],
            ["Achieved share of samples, without MIXED (%)"]]
    single = files["folder"] != "MIXED"
    rows[-1] += [f"{100 * files.loc[single & (part == s), 'rows'].sum() / files.loc[single, 'rows'].sum():.1f}"
                 for s in SPLITS]
    rows.append(["Achieved share of segments (%)"]
                + [f"{100 * (seg['split'] == s).mean():.1f}" for s in SPLITS])
    # The balance inside each folder, which is what the split rule controls.
    for folder, g in files[single].groupby("folder"):
        rows.append([f"{folder}: share of the folder's samples (%)"]
                    + [f"{100 * g.loc[part[g.index] == s, 'rows'].sum() / g['rows'].sum():.1f}"
                       for s in SPLITS])
    table = md_table(["Quantity", "Train", "Validation", "Test"], rows)
    return table + f"\n\nShuffle seed: {cfg['seed']}. The MIXED folder is assigned wholly to: {cfg['mixed_split']}."


def table_target(d: dict) -> str:
    train = d["seg"][d["seg"]["split"] == "train"]  # training segments ONLY
    rows = []
    groups = [(terrain, g) for terrain, g in train.groupby("terrain")] + [("All", train)]
    for terrain, g in groups:
        q = g["charge_As"]
        per_m = g.loc[g["moving"], "charge_per_m_As"]  # undefined when the robot barely moved
        rows.append([terrain, len(g), f"{q.mean():.1f}", f"{q.std():.1f}", f"{q.min():.1f}",
                     f"{q.median():.1f}", f"{q.max():.1f}", len(per_m), f"{per_m.median():.1f}"])
    return md_table(["Terrain", "Segments", "Mean q (A·s)", "Std q (A·s)", "Min q (A·s)",
                     "Median q (A·s)", "Max q (A·s)", "Moving segments",
                     "Median q per metre, moving (A·s/m)"], rows)


TABLES = {
    "overview": table_overview,
    "folders": table_folders,
    "settings": table_settings,
    "coverage": table_coverage,
    "terrain": table_terrain,
    "split": table_split,
    "shares": table_shares,
    "target": table_target,
}


def main() -> None:
    data = load()
    text = SECTION.read_text(encoding="utf-8")
    for name, build in TABLES.items():
        body = build(data)
        text = replace_block(text, name, body)
        print(f"== {name}\n{body}\n")
    SECTION.write_text(text, encoding="utf-8")
    print(f"Updated {SECTION.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
