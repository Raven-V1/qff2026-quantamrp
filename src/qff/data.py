"""Load the official BorealTC recordings and cut them into segments.

Only the wheel-service files (pro_XX.csv) are used here. Each row is one sample,
taken every 1/6.5 s (about 0.154 s):

    time   seconds since the recording started
    curL   left motor current  (presumed amperes, always >= 0 in the data)
    curR   right motor current (presumed amperes, always >= 0 in the data)
    velL   left wheel speed    (presumed m/s, negative = reversing)
    velR   right wheel speed   (presumed m/s)

The units are not stated in the BorealTC files; "presumed" stays in the report
until the organizers' data dictionary confirms them.

Terrain comes from the folder name (SNOW/pro_03.csv is snow), except in
MIXED/pro_00.csv, which has its own per-row `terrain` column. About 59 % of
that file's rows have no label; those rows are skipped.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

# The six folders of the official subset (python branch, data/borealtc).
FOLDERS = ["ASPHALT", "FLOORING", "ICE", "MIXED", "SANDY_LOAM", "SNOW"]


def list_pro_files(root: str | Path) -> list[Path]:
    """Every pro_XX.csv under the dataset root, in a fixed (sorted) order."""
    root = Path(root)
    files = sorted(root.glob("*/pro_*.csv"))
    if not files:
        raise FileNotFoundError(f"No pro_*.csv files under {root}")
    return files


def recording_id(path: Path) -> str:
    """'SNOW/pro_03.csv' -> 'SNOW/pro_03'. This keeps the original identifiers."""
    return f"{path.parent.name}/{path.stem}"


def load_recording(path: Path) -> pd.DataFrame:
    """Read one pro_ file and add `recording_id` and a per-row `terrain` label."""
    df = pd.read_csv(path)
    df["recording_id"] = recording_id(path)
    folder = path.parent.name
    if folder == "MIXED":
        # MIXED carries its own labels; empty cells become NaN (unlabeled).
        df["terrain"] = df["terrain"].astype("object")
    else:
        df["terrain"] = folder
    return df


def file_manifest(root: str | Path) -> pd.DataFrame:
    """SHA-256 hash, size and row count of every pro_ file.

    Saved with the results so anyone can check they used the same files.
    """
    rows = []
    for path in list_pro_files(root):
        data = path.read_bytes()
        rows.append({
            "recording_id": recording_id(path),
            "file": str(path.relative_to(Path(root))),
            "bytes": len(data),
            "rows": data.count(b"\n") - 1,  # minus the header line
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    return pd.DataFrame(rows)


def _blocks(df: pd.DataFrame) -> list[pd.DataFrame]:
    """Split one recording into runs of consecutive rows with the same terrain.

    For single-terrain recordings this returns the whole recording. For MIXED it
    returns each labeled stretch separately, so no segment mixes two terrains.
    Unlabeled rows are dropped.
    """
    change = df["terrain"].ne(df["terrain"].shift()).cumsum()
    blocks = []
    for _, block in df.groupby(change, sort=False):
        if pd.isna(block["terrain"].iloc[0]):
            continue
        blocks.append(block.reset_index(drop=True))
    return blocks


def _summarize(window: pd.DataFrame, dt: float) -> dict:
    """Numbers describing one segment.

    Each sample stands for `dt` seconds, so a sum of (value x dt) approximates
    the integral of that value over the segment.
    """
    cur_total = window["curL"] + window["curR"]           # both motors, A
    forward = (window["velL"] + window["velR"]) / 2       # robot speed, m/s
    side_gap = (window["velR"] - window["velL"]).abs()    # turning, m/s

    duration = round(len(window) * dt, 6)
    distance = float(forward.abs().sum() * dt)            # metres travelled
    return {
        # ---- identifiers ----
        "recording_id": window["recording_id"].iloc[0],
        "terrain": window["terrain"].iloc[0],
        "t_start_s": float(window["time"].iloc[0]),
        "n_samples": len(window),
        "duration_s": duration,
        # ---- candidate inputs (see FEATURE_AVAILABILITY) ----
        "distance_m": distance,
        "mean_speed_mps": float(forward.abs().mean()),
        "mean_turn_mps": float(side_gap.mean()),
        "reverse_frac": float((forward < 0).mean()),
        # ---- provisional target (measured during the traversal) ----
        "charge_As": float(cur_total.sum() * dt),          # ampere-seconds
        "mean_current_A": float(cur_total.mean()),
    }


# When could each input be known? The challenge PDF requires this for every
# input (section "Availability of inputs"). Measured wheel speeds are a stand-in
# for the planned speed and turning of a route; that assumption must be stated
# in the report, or replaced by whatever the organizers' benchmark defines.
FEATURE_AVAILABILITY = {
    "terrain": "before the trip, from the map / graph edge label",
    "distance_m": "before the trip, from the planned edge length",
    "mean_speed_mps": "before the trip only as a planned speed (measured value used as stand-in)",
    "mean_turn_mps": "before the trip only as planned turning (measured value used as stand-in)",
    "reverse_frac": "before the trip only as a planned manoeuvre (measured value used as stand-in)",
    "charge_As": "TARGET: measured during the traversal, never an input",
    "mean_current_A": "measured during the traversal, never an input",
}


def segment_recordings(root: str | Path, window_s: float, min_distance_m: float) -> pd.DataFrame:
    """Cut every recording into back-to-back windows of `window_s` seconds.

    - Windows never overlap, so no sample is shared between two segments.
    - Windows never cross a terrain change (matters for MIXED only).
    - A leftover piece shorter than a full window at the end of a block is dropped.
    - `moving` marks segments that travelled at least `min_distance_m`; segments
      where the robot mostly turned in place or stood still are kept but flagged,
      so the report can show how they are handled instead of silently removing them.
    """
    rows = []
    for path in list_pro_files(root):
        rec = load_recording(path)
        dt = float(np.median(np.diff(rec["time"].to_numpy())))
        per_window = int(round(window_s / dt))
        for block in _blocks(rec):
            for start in range(0, len(block) - per_window + 1, per_window):
                window = block.iloc[start:start + per_window]
                rows.append(_summarize(window, dt))

    seg = pd.DataFrame(rows)
    seg["moving"] = seg["distance_m"] >= min_distance_m
    seg["charge_per_m_As"] = np.where(seg["moving"], seg["charge_As"] / seg["distance_m"], np.nan)
    seg.insert(0, "segment_id", [f"{r}#{i:03d}" for r, i in
                                 zip(seg["recording_id"], seg.groupby("recording_id").cumcount())])
    return seg
