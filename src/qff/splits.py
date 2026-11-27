"""Recording-level train / validation / test assignment (our own design).

There is no organizer split manifest, so this is our split. It was fixed on
Nov 27, 2026 and is stored in manifests/split.csv. build_segments.py refuses to
overwrite that file with a different assignment.

Why recording level: segments cut from the same recording are very similar
(same day, same robot, same patch of ground). If some went to training and
others to testing, the test score would look better than it really is. So a
whole recording always goes to exactly one part.

Only recording lengths and terrain folders are used here. No motor current, and
so no target value, is read while making the split.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


SPLITS = ("train", "val", "test")


def closest_subset(names: list[str], sizes: dict[str, int], target: float) -> list[str]:
    """The group of `names` whose total length is closest to `target`.

    The group is never empty and never contains every name, so both validation
    and training end up with at least one recording.

    How it works: `reachable` maps "a total length we can build" -> "one list of
    recordings that adds up to it". We add the recordings one at a time. This
    checks every possible total exactly, without trying all 2^n groups. When two
    groups give the same total, the one found first is kept, so the order of
    `names` (shuffled with the seed) settles ties.
    """
    reachable: dict[int, list[str]] = {0: []}
    for name in names:
        # list(...) takes a snapshot, because the loop adds entries to the dict
        for total, group in list(reachable.items()):
            new_total = total + sizes[name]
            if new_total not in reachable:
                reachable[new_total] = group + [name]
    options = [t for t, group in reachable.items() if 0 < len(group) < len(names)]
    return reachable[min(options, key=lambda t: abs(t - target))]


def assign_splits(sizes: dict[str, int], fractions: dict[str, float], seed: int,
                  mixed_split: str = "test") -> pd.DataFrame:
    """Return one row per recording: recording_id, folder, split.

    `sizes` maps recording_id -> its length (number of rows). Recordings differ a
    lot in length (from 10 s to 24 min), so the shares are balanced by length,
    not by how many recordings each part gets.

    Within each terrain folder:
      1. shuffle the recordings with `seed` (this is the only random step);
      2. take them one by one and give each to the part that is furthest below
         its target share of that folder's total length. Folders with 3 or more
         recordings must end with at least one recording in every part; if one
         is empty, it takes the shortest training recording. This step decides
         the TEST group;
      3. re-divide the recordings that are not in test: validation gets the group
         whose length is closest to its target share, training gets the rest.

    Why step 3 leaves the test group alone: step 2 was our first split, used
    during development, and its test recordings were never scored or analyzed.
    Keeping them means the rebalance moves nothing we have worked with into test.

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
        shuffled = [str(r) for r in rng.permutation(recs)]

        # step 2: greedy first pass
        filled = {s: 0 for s in SPLITS}
        chosen = {}
        for r in shuffled:
            # deficit = how much length this part still needs to reach its target
            part = max(SPLITS, key=lambda s: fractions[s] * total - filled[s])
            chosen[r] = part
            filled[part] += sizes[r]

        if len(recs) >= 3:
            for part in ("val", "test"):
                if part not in chosen.values():
                    train_recs = [r for r in chosen if chosen[r] == "train"]
                    chosen[min(train_recs, key=lambda r: sizes[r])] = part

        # step 3: rebalance train against validation
        not_test = [r for r in shuffled if chosen[r] != "test"]
        if len(not_test) >= 2:
            val = set(closest_subset(not_test, sizes, fractions["val"] * total))
            for r in not_test:
                chosen[r] = "val" if r in val else "train"

        rows += [(r, folder, chosen[r]) for r in recs]
    return pd.DataFrame(rows, columns=["recording_id", "folder", "split"])


def load_dev_segments(path: str | Path) -> pd.DataFrame:
    """The segment table WITHOUT the test rows.

    Every development step (training, validation, interim edge costs) loads the
    segments through this function, so test targets are not read by accident
    before the freeze.
    """
    seg = pd.read_csv(path)
    return seg[seg["split"].isin(["train", "val"])].reset_index(drop=True)
