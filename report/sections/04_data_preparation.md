# 4. Data preparation

> Draft. This section follows the data from the BorealTC files to labelled segments, the frozen split and the missions. Section 3 defines the data and the target; here we give the implementation and the record of decisions. The cost proxy, split, route graphs and budgets are **our own design, documented**. The route graphs are constructed scenarios, not real geographic paths. Tables are written by `scripts/report_numbers_setup.py`; do not edit text between the markers by hand.

## 4.1 Source data and fingerprints

We use the official subset of BorealTC (Section 3.1). The data are not stored in our repository. Two committed files pin them down: `manifests/borealtc_commit.txt` names the dataset version, and `manifests/borealtc_files.csv` lists every file we read with its size, row count and SHA-256 fingerprint. A SHA-256 fingerprint changes if a single byte of a file changes. The first step of `scripts/run_all.sh`, `scripts/check_repro.py`, recomputes the fingerprints and stops the pipeline if the version or any file differs.

<!-- BEGIN NUMBERS source -->
| Item | Value |
|---|---|
| BorealTC commit | `0146dcd9fa08c34a9075a80448ac04c0a947b568` |
| `pro_XX.csv` files listed in the manifest | 72 |
| Rows (samples) in those files | 54,151 |
| Bytes in those files | 3,492,918 |
| Files matching their SHA-256 in the saved check | 72 |
| SHA-256 of `manifests/borealtc_files.csv` | `06571f2a4ea7dc14cff53d94e6ce861b1a885b6a16baf97af6a60cbf240ea774` |
| SHA-256 of `manifests/split.csv` | `db37301e3b4b29f314bb65c99f09d251d8ec135f474cff24d8e266290464165a` |
| SHA-256 of `results/dev/segments.csv` | `456db24fbc21ee8d96e11a49375d07edacd8dbaee946b54d036c4a30b59d5317` |

Table 4.1. Source data and fingerprints. The file check is the one saved in `evidence/logs/run_all_20261128T224313Z.log`.
<!-- END NUMBERS source -->

## 4.2 From recordings to segments

The code is in `src/qff/data.py`, and `scripts/build_segments.py` writes `results/dev/segments.csv`.

1. **Load.** Each wheel-service file is read as one recording. Its terrain label is the folder name, except for `MIXED`, whose files carry a label for each sample. Some of those samples have no label.
2. **Cut by terrain.** A recording is divided into runs of consecutive samples with the same label. Unlabeled samples are dropped, so no segment mixes two terrains.
3. **Cut into windows.** Each run is cut into back-to-back windows of 10 s (`configs/data.yaml`), without overlap. The sampling step is the median time difference between samples, and the number of samples per window follows from it (Table 3.4). A leftover shorter than one window is dropped.
4. **Label.** For each window we compute the target `charge_As` (Equation 3.1) and the travelled distance

$$
d = \sum_{k=1}^{n} \left| \frac{v_{L,k} + v_{R,k}}{2} \right| \Delta t
\tag{4.1}
$$

   where $v_{L,k}$ and $v_{R,k}$ are the left and right wheel speeds of sample $k$. The result is stored as `distance_m`.

5. **Flag.** A segment is **moving** if $d$ is at least 0.5 m (`configs/data.yaml`). Other segments are kept and flagged, not removed. Charge per metre is computed only for moving segments.
6. **Assign the split.** Every segment takes the group of its recording from `manifests/split.csv`.

`distance_m` comes from wheel speeds. It is the distance the wheels report, not a surveyed path, and because it ignores the sign of the speed, a segment may include turning or reversing.

**Why the units are presumed.** We found no statement of units in the BorealTC files we read, and there is no organizer data dictionary (Section 3.2). We presume amperes for current and metres per second for wheel speed. The target is then a charge in presumed A·s. It is a traversal-cost proxy, **not energy**.

The predictor may use only what is known before a trip: the terrain label and the distance (Section 5.1). The measured current is used for the label only.

**How the two values were set.** Both entered the repository at commit `2358b75` (November 27, 14:14 CST), written during the AI-assisted build. That is before the first committed validation result (`eac146a`, 14:16 CST) and before every test run, and no other value was ever committed.

- **10 s window.** Set as a default and not tuned. No reason is recorded, and no other value is recorded in the repository or in the project's action plan.
- **0.5 m threshold.** It was set once, without a recorded reason for the number, after an exploratory check on all 72 recordings, **recordings that later went to test included**. The check came before the split was frozen (`4ab5899`, November 27, 16:27 CST); in the revision history of the project's action plan it also precedes the entry that logs the data pipeline and the first, provisional split. It counted the recordings that cover under 0.5 m of forward travel and compared charge per metre by terrain, so it used motor current from test recordings. It concluded that a cost per metre needs a minimum-distance filter and a turning feature. Its record reports no model, planner or score. The threshold was committed before the first committed validation result and never changed, and no result with another value is recorded.

**What depends on the threshold.** Every model behind the final results, the interim rates and the distance planner's rate are fitted on moving training segments only. So predictor selection, predicted edge costs, budgets, routes and **all prediction errors, the all-segment ones included**, depend on it, as do the route results built on them, the moving-segment errors and the `median_all_moving` sensitivity. The recording-level split does not depend on it (it uses only recording lengths and folder names). The `primary` and `median_band` reference rates do not either: they use segments of 2.0 to 3.0 m only, all of which count as moving under any threshold up to 2.0 m. We do not know how much the results would change with another value.

## 4.3 Recording-level split

Whole recordings go to training, validation or test, by the rule of Section 3.6 (code in `src/qff/splits.py`). The assignment was frozen in `manifests/split.csv` at commit `4ab5899`, and `scripts/build_segments.py` refuses to replace it with a different one. Development code loads segments through `load_dev_segments`, which returns only training and validation rows. The counts of test segments made before the test runs read identifiers, the moving flag or the distance, never current or charge.

<!-- BEGIN NUMBERS split_terrain -->
| Terrain label | Train: recordings | Train: segments | Train: moving | Val: recordings | Val: segments | Val: moving | Test: recordings | Test: segments | Test: moving |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ASPHALT | 2 | 33 | 33 | 3 | 10 | 10 | 3 | 33 | 31 |
| FLOORING | 5 | 120 | 117 | 2 | 42 | 39 | 4 | 51 | 50 |
| ICE | 3 | 147 | 146 | 6 | 43 | 9 | 4 | 33 | 33 |
| SANDY_LOAM | 8 | 36 | 22 | 2 | 12 | 4 | 4 | 13 | 1 |
| SNOW | 15 | 81 | 42 | 7 | 27 | 12 | 6 | 44 | 32 |
| All | 33 | 417 | 360 | 20 | 134 | 74 | 19 | 174 | 147 |

Table 4.2. Recordings that contribute at least one segment, segments and moving segments, by terrain label. Counts only: no current or charge value is read. Table 3.8 counts recordings by folder instead.
<!-- END NUMBERS split_terrain -->

**The MIXED recording.** There is only one, so it cannot be stratified. It was assigned wholly to test (`configs/data.yaml`).

<!-- BEGIN NUMBERS mixed -->
| Terrain label | MIXED segments | of which moving | MIXED segments in the 2.0 to 3.0 m band | All test segments in the band |
|---|---:|---:|---:|---:|
| ASPHALT | 22 | 22 | 8 | 9 |
| FLOORING | 3 | 3 | 3 | 32 |
| ICE | 0 | 0 | 0 | 25 |
| SANDY_LOAM | 0 | 0 | 0 | 1 |
| SNOW | 14 | 14 | 3 | 8 |

Table 4.3. What the single MIXED recording (`MIXED/pro_00`, test) contributes. Band counts from `results/dev/reference_band_counts.csv`.
<!-- END NUMBERS mixed -->

Of the 9 asphalt test segments that fall in the reference band (Section 9), 8 come from this one recording. The asphalt reference rate therefore depends mostly on a single recording.

## 4.4 Missions: graphs and budgets (our own design, documented)

BorealTC contains no route graphs or missions, so we construct them. Each mission is one file under `configs/scenarios/`. Edge lengths are computed from node positions.

**Grid missions** (`src/qff/grids.py`, `scripts/make_grid_scenarios.py`). For each of the seeds 11, 23 and 37, one random generator produces attempts:

1. Nodes are placed on a grid. A terrain class is drawn for each pair of neighbouring nodes.
2. A share of the pairs is connected in both directions; every other pair gets one direction, chosen at random. A share of the directed edges is then blocked.
3. A start and a destination far enough apart are drawn, and a waypoint on another node.
4. **Limits come from interim costs.** Let $C$ be the cost and $t$ the travel time of the cheapest route under the interim rates. The allowance is the budget factor times $C$, divided by one minus the reserve share, rounded up to a multiple of 10. The reserve is the reserve share of the allowance, rounded. The time limit is the time factor times $t$, rounded up.
5. The attempt is kept only if the exact search finds the required number of valid routes within these limits. Our settings require 2, because with 1 most missions offered no choice.

<!-- BEGIN NUMBERS grid_settings -->
| Setting | Value |
|---|---|
| Grid size (columns x rows) | 3 x 3 |
| Distance between neighbouring nodes (m) | 10 |
| Missions per seed | 4 |
| Terrain probability per connection | ASPHALT 0.2, FLOORING 0.2, ICE 0.2, SANDY_LOAM 0.2, SNOW 0.2 |
| Share of neighbouring pairs connected both ways | 0.25 |
| Share of directed edges blocked | 0.15 |
| Required waypoints | 1 |
| Minimum grid steps between start and destination | 3 |
| Minimum valid routes to keep a mission | 2 |
| Planned speed (m/s) | 0.25 |
| Time limit factor (times the cheapest route's travel time) | 1.3 |
| Budget factor (times the cheapest route's interim cost) | 1.3 |
| Reserve as a share of the allowance | 0.1 |
| Maximum binary variables | 16 |
| Maximum attempts per seed | 2000 |

Table 4.4. Grid scenario settings (`configs/grids.yaml`). Seeds come from `configs/seeds.yaml`. Constructed scenarios, our own design.
<!-- END NUMBERS grid_settings -->

<!-- BEGIN NUMBERS generation -->
| Seed | Missions kept | Rejected: no route through the waypoint | Rejected: too few valid routes | Attempts |
|---|---:|---:|---:|---:|
| 11 | 4 | 136 | 24 | 164 |
| 23 | 4 | 42 | 10 | 56 |
| 37 | 4 | 334 | 75 | 413 |

Table 4.5. Attempts of the generator (`evidence/runs/20261128T224349Z_make_grid_scenarios.json`).
<!-- END NUMBERS generation -->

**Showcase.** One further mission, a winter research station, was not generated: its file was written for this project, designed with Carlos and approved by Carlos (commit `cd71d62`). Its budget was chosen so that it allows the routes over snow; under the interim costs, neither limit excludes a route that visits the required node.

**Used exactly as generated.** Scenario files and budgets were not edited, regenerated with other settings or filtered after the predictor was frozen, nor for the test runs. Four grid missions of seed 11 form the validation set; the other grid missions and the showcase form the test set (`configs/mission_split.yaml`).

<!-- BEGIN NUMBERS missions -->
| Mission | Set | Variables | Start to end | Waypoint | Routes within time | Valid, interim | Allowance A·s | Reserve A·s | Usable A·s | Time limit s |
|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| grid3x3_s11_m0 | validation | 13 | I to B | D | 3 | 2 | 900 | 90 | 810 | 260 |
| grid3x3_s11_m1 | validation | 13 | I to A | H | 2 | 2 | 1290 | 129 | 1161 | 208 |
| grid3x3_s11_m2 | validation | 13 | I to D | H | 2 | 2 | 1140 | 114 | 1026 | 156 |
| grid3x3_s11_m3 | validation | 13 | I to A | D | 2 | 2 | 980 | 98 | 882 | 208 |
| grid3x3_s23_m0 | test | 13 | D to I | A | 2 | 2 | 1600 | 160 | 1440 | 260 |
| grid3x3_s23_m1 | test | 13 | H to A | D | 2 | 2 | 670 | 67 | 603 | 156 |
| grid3x3_s23_m2 | test | 13 | C to D | H | 2 | 2 | 1280 | 128 | 1152 | 260 |
| grid3x3_s23_m3 | test | 13 | D to C | B | 2 | 2 | 990 | 99 | 891 | 156 |
| grid3x3_s37_m0 | test | 13 | I to A | F | 2 | 2 | 1100 | 110 | 990 | 208 |
| grid3x3_s37_m1 | test | 13 | H to A | I | 2 | 2 | 1870 | 187 | 1683 | 260 |
| grid3x3_s37_m2 | test | 13 | D to I | F | 2 | 2 | 1280 | 128 | 1152 | 260 |
| grid3x3_s37_m3 | test | 13 | G to C | D | 2 | 2 | 1100 | 110 | 990 | 208 |
| showcase | test | 12 | L to H | M | 6 | 6 | 1600 | 150 | 1450 | 430 |

Table 4.6. Every mission as stored in its scenario file. `Valid, interim`: routes within time and within the budget under the INTERIM rates that set the budgets. A·s are presumed units. Constructed scenarios, not real geographic paths.
<!-- END NUMBERS missions -->

**How the three limit settings were set.** The budget factor (1.3), the time limit factor (1.3) and the reserve share (0.1) were set once, as defaults chosen by the AI assistant during the build (`configs/grids.yaml`, commit `7cdf24e`, November 27, 16:38 CST). That is before any grid mission had been routed by the planner and before every test run; the validation errors of the first predictor baselines (`eac146a`) already existed. The three values were not tuned, and we did not test other values.

## 4.5 Budgets rest on a different cost basis

The interim rate of a terrain is the median charge per metre of moving **training** segments at **all speeds**. It set every budget (Table 4.6). It was later replaced:

- the planners that use our predictor price edges with the frozen forest rates, computed for one planned speed (Section 5);
- the distance planner uses one rate for every terrain;
- routes are judged with reference rates from test segments in a speed band (Section 9, Table 10.1).

<!-- BEGIN NUMBERS rate_basis -->
| Terrain | Interim A·s/m (set the budgets) | Training segments | Training recordings | Predicted A·s/m (forest_td) | Distance planner A·s/m |
|---|---:|---:|---:|---:|---:|
| ASPHALT | 7.929 | 33 | 2 | 31.422 | 29.576 |
| FLOORING | 25.652 | 117 | 5 | 24.308 | 29.576 |
| ICE | 16.656 | 146 | 2 | 26.485 | 29.576 |
| SANDY_LOAM | 30.068 | 22 | 5 | 30.773 | 29.576 |
| SNOW | 35.272 | 42 | 10 | 44.558 | 29.576 |

Table 4.7. Three of the cost rates in this project, in presumed units. Interim: median charge per metre of moving training segments at all speeds. The reference rates, a further basis, are in Table 10.1.
<!-- END NUMBERS rate_basis -->

So a budget that left room under the interim rates can be tight, or impossible to meet, under the predicted or the reference rates. The interim asphalt rate is about a quarter of the frozen one. We kept the budgets anyway, so that no mission was adjusted to a model or to a result. A consequence we disclose: the interim-cost routes and budgets of every mission, test missions included, had been seen when the budgets were generated.

## 4.6 Decisions made before the test runs

<!-- BEGIN NUMBERS decisions -->
| Commit | Time (CST) | Decision |
|---|---|---|
| [`4ab5899`](https://github.com/Raven-V1/qff2026-quantamrp/commit/4ab5899) | Nov 27 16:27 | Recording-level split rebalanced and frozen (`manifests/split.csv`). |
| [`834abb9`](https://github.com/Raven-V1/qff2026-quantamrp/commit/834abb9) | Nov 27 16:31 | Scenario file format, validator and exact route search. |
| [`cd71d62`](https://github.com/Raven-V1/qff2026-quantamrp/commit/cd71d62) | Nov 27 16:35 | Showcase scenario approved. |
| [`7cdf24e`](https://github.com/Raven-V1/qff2026-quantamrp/commit/7cdf24e) | Nov 27 16:38 | The 12 grid missions generated with seeds 11, 23, 37. |
| [`2ce40b0`](https://github.com/Raven-V1/qff2026-quantamrp/commit/2ce40b0) | Nov 27 16:38 | Interim edge costs from training data. |
| [`34574dc`](https://github.com/Raven-V1/qff2026-quantamrp/commit/34574dc) | Nov 27 18:50 | Validation and test missions listed; sweep ranking rule written down. |
| [`1a1c397`](https://github.com/Raven-V1/qff2026-quantamrp/commit/1a1c397) | Nov 27 20:17 | Two-node-loop penalty added as a setting, after the sweep results. |
| [`4fba9b0`](https://github.com/Raven-V1/qff2026-quantamrp/commit/4fba9b0) | Nov 27 20:21 | FREEZE of the QAOA planner. |
| [`c54e571`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c54e571) | Nov 27 20:37 | Predictor selection rule written before scoring. |
| [`b231e30`](https://github.com/Raven-V1/qff2026-quantamrp/commit/b231e30) | Nov 28 01:13 | Rule changed once, before scoring: all models fitted on moving segments. |
| [`42b8583`](https://github.com/Raven-V1/qff2026-quantamrp/commit/42b8583) | Nov 28 01:51 | FREEZE of the cost predictor; scenario files and budgets left as generated. |
| [`6852e61`](https://github.com/Raven-V1/qff2026-quantamrp/commit/6852e61) | Nov 28 15:09 | Evaluator definition proposed, with the official quotes. |
| [`c5de171`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c5de171) | Nov 28 15:14 | Test segment counts in the reference band (distances only). |
| [`c36802d`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c36802d) | Nov 28 15:16 | Evaluator definition approved. |
| [`d160b7e`](https://github.com/Raven-V1/qff2026-quantamrp/commit/d160b7e) | Nov 28 15:59 | Worked example mission and gap sign recorded. |
| [`c0f3bd1`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c0f3bd1) | Nov 28 16:30 | FREEZE of the evaluator, before any test result. |

Table 4.8. Decisions made before the test runs, with their commits.
<!-- END NUMBERS decisions -->

## Sources

- BorealTC repository, branch `python`, folder `data/borealtc`.
- Repository files named in the text.
