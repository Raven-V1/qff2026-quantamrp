"""Recording-level train / validation / test assignment.

PROVISIONAL: the organizers promised an official split manifest. Until it is
released, this split exists only so the code can be developed and checked.
No result computed on it is reported as a final result, and the test part is
not looked at.

Why recording level: segments cut from the same recording are very similar
(same day, same robot, same patch of ground). If some went to training and
others to testing, the test score would look better than it really is. So a
whole recording always goes to exactly one part.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


SPLITS = ("train", "val", "test")


def assign_splits(sizes: dict[str, int], fractions: dict[str, float], seed: int,
                  mixed_split: str = "test") -> pd.DataFrame:
    """Return one row per recording: recording_id, folder, split.

    `sizes` maps recording_id -> its length (number of rows). Recordings differ a
    lot in length (from 10 s to 24 min), so the shares are balanced by length,
    not by how many recordings each part gets.

    Within each terrain folder:
      1. shuffle the recordings with `seed` (this is the only random step);
      2. take them one by one and give each to the part that is furthest below
         its target share of that folder's total length;
      3. folders with 3 or more recordings must end with at least one recording
         in every part; if one is empty, it takes the shortest training recording.
    MIXED holds a single recording with several terrains, so it cannot be
    stratified; it goes wholly to `mixed_split`.
    """
    rng = np.random.default_rng(seed)
    rows = []
    folders = sorted({r.split("/")[0] for r in sizes})
    for folder in folders:
        recs = sorted(r for r in sizes if r.startswith(folder + "/"))
        if folder == "MIXED":
            rows += [(r, folder, mixed_split) for r in recs]
            continue

        total = sum(sizes[r] for r in recs)
        filled = {s: 0 for s in SPLITS}
        chosen = {}
        for r in rng.permutation(recs):
            # deficit = how much length this part still needs to reach its target
            part = max(SPLITS, key=lambda s: fractions[s] * total - filled[s])
            chosen[r] = part
            filled[part] += sizes[r]

        if len(recs) >= 3:
            for part in ("val", "test"):
                if part not in chosen.values():
                    train_recs = [r for r in chosen if chosen[r] == "train"]
                    chosen[min(train_recs, key=lambda r: sizes[r])] = part

        rows += [(r, folder, chosen[r]) for r in recs]
    return pd.DataFrame(rows, columns=["recording_id", "folder", "split"])
