# 9. Experimental design

> Draft. How the test comparison was set up, fixed before the test runs. Results are in Section 10 and none are given here. The definitions are **our own design, documented** in `configs/evaluator.yaml`, because there is no common evaluator. The route graphs are constructed scenarios, not real geographic paths. Costs are a charge proxy in presumed A·s, not energy. Tables and lists between markers are written by `scripts/report_numbers_setup.py`.

## 9.1 Order of work

Carlos approved the evaluator definition (commit `c36802d`) before the evaluator code was written and before anything was scored under it. Code and definition were frozen at commit `c0f3bd1`, before any test route under predicted costs, any test reference rate and any test error. The test routes were then committed and pushed (`92ed045`) before any reference rate was computed (`922fcad`). Scores followed (`f457919`).

The scripts refuse to read test missions or test segments without an explicit flag (`--stage9`). With it, they require a clean repository, require the routes to be committed before any reference cost is computed, and never overwrite an existing result.

<!-- BEGIN NUMBERS protocol -->
| Commit | Time (CST) | Content |
|---|---|---|
| [`6852e61`](https://github.com/Raven-V1/qff2026-quantamrp/commit/6852e61) | Nov 28 15:09 | Evaluator definition proposed. |
| [`c5de171`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c5de171) | Nov 28 15:14 | Band counts of test segments (distance column only). |
| [`c36802d`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c36802d) | Nov 28 15:16 | Definition approved. |
| [`c0f3bd1`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c0f3bd1) | Nov 28 16:30 | FREEZE of the evaluator, planning, plot and report code. |
| [`92ed045`](https://github.com/Raven-V1/qff2026-quantamrp/commit/92ed045) | Nov 28 16:40 | Test routes, planned with planner-side costs only. |
| [`922fcad`](https://github.com/Raven-V1/qff2026-quantamrp/commit/922fcad) | Nov 28 16:41 | Test reference rates. |
| [`f457919`](https://github.com/Raven-V1/qff2026-quantamrp/commit/f457919) | Nov 28 16:43 | Test scores, errors, figures and report tables. |

Table 9.1. The order of the test protocol in the git history.

Before the rates were computed, the saved log `evidence/logs/stage9_step3_20261128T224055Z.log` records: "freeze c0f3bd1, routes 92ed045, HEAD 92ed045, on origin: 92ed045". The run record `evidence/runs/20261128T224059Z_evaluate_routes.json` shows that the rates were computed on commit `92ed045` with a clean tree.
<!-- END NUMBERS protocol -->

## 9.2 What had already been seen

Pre-registration does not mean that nothing was known. The definition records the following, quoted from `configs/evaluator.yaml`:

<!-- BEGIN NUMBERS seen -->
- validation errors of every predictor candidate, and the choice of forest_td (report section 5)
- planner runs and routes on validation missions (interim and predicted costs); validation m0 and m3 have no feasible route under predicted costs
- training-only interim rates (median charge per metre, moving segments) against the frozen rates: asphalt 7.93 vs 31.42, ice 16.66 vs 26.49, snow 35.27 vs 44.56, sandy loam 30.07 vs 30.77, flooring 25.65 vs 24.31 A·s/m
- exploratory per-terrain current and charge per metre over ALL recordings, before any split existed (report section 3.6)
- interim-cost routes and budgets of ALL missions, test ones included: they set the budgets when the scenarios were generated (results/dev/grid_scenarios.csv); the showcase was also run once with QAOA on interim costs
- segment COUNTS per terrain and split, test included (report section 3 and step0_count). No test reference rate, test error or test route under predicted costs had been computed
<!-- END NUMBERS seen -->

The rules for the primary segments and for weak rates (Section 9.4) were written before the band counts of test segments were seen, and were not changed afterwards. In addition, two planner choices were made after seeing validation results: the two-node-loop penalty (Section 6.8) and the confirmation of route A as the planner's answer (Section 6.11).

## 9.3 Test set, seeds and planners

The evaluation set has M = 9 missions: 8 seeded grid missions and the showcase. **The showcase had been run once** with the default planner settings (commit `c2de202`), and its result was seen before the split into validation and test missions was written.

<!-- BEGIN NUMBERS test_missions -->
| Test mission | Kind |
|---|---|
| grid3x3_s23_m0 | seeded grid |
| grid3x3_s23_m1 | seeded grid |
| grid3x3_s23_m2 | seeded grid |
| grid3x3_s23_m3 | seeded grid |
| grid3x3_s37_m0 | seeded grid |
| grid3x3_s37_m1 | seeded grid |
| grid3x3_s37_m2 | seeded grid |
| grid3x3_s37_m3 | seeded grid |
| showcase | hand-designed showcase |

Table 9.2. The test set: 9 missions (8 grid missions and 1 showcase). Constructed scenarios. Validation missions (grid3x3_s11_m0, grid3x3_s11_m1, grid3x3_s11_m2, grid3x3_s11_m3) are not part of it.
<!-- END NUMBERS test_missions -->

<!-- BEGIN NUMBERS configurations -->
| Configuration | Cost used for planning | Planner |
|---|---|---|
| `simple_reference` | distance | exact classical search (qff.routes.best_route) |
| `classical_control` | predicted | exact classical search (qff.routes.best_route) |
| `proposed` | predicted | frozen QAOA (configs/qaoa.yaml, frozen at 4fba9b0), answer = route A |
| `beside_route_b` | predicted | reported beside `proposed`, never instead of it |
| `beside_random_final_shots` | predicted | reported beside `proposed`, never instead of it |
| `beside_random_total_shots` | predicted | reported beside `proposed`, never instead of it |

Table 9.3. The planners compared (`configs/evaluator.yaml`).
<!-- END NUMBERS configurations -->

The classical control and the proposed planner receive identical predicted costs. Every stochastic component uses seeds 11, 23 and 37. All runs are reported with their mean and sample standard deviation, and no seed is selected by looking at reference costs. The exact planners and the frozen predicted rates do not depend on the seed; they are reported once.

Every planner faces the same scenario files, budgets, reserves and time limits, exactly as generated. The usable budget is the allowance minus the reserve. A route's duration is its length divided by the planned speed of 0.25 m/s, a scenario assumption.

## 9.4 Reference costs

The brief assigns reference costs to the organizers, who confirmed that there is no common package. Ours is a measured-data reference, **not the true cost** of a constructed edge. The reference cost of a route $P$ is a rate per terrain times the edge length:

$$
C^{\text{ref}}(P) = \sum_{e \in P} \kappa(\tau_e) \, \ell_e
\tag{9.1}
$$

Here $\tau_e$ is the terrain of edge $e$, $\ell_e$ its length, and $\kappa(\tau)$ the reference rate of terrain $\tau$. The **primary** rate is total charge divided by total distance over a set $S_\tau$ of segments:

$$
\kappa(\tau) = \frac{\sum_{j \in S_\tau} q_j}{\sum_{j \in S_\tau} d_j}
\tag{9.2}
$$

$S_\tau$ holds the moving **test** segments of terrain $\tau$ with $2.0 \le d_j \le 3.0$ m, both ends included, with the `MIXED` recording included. Here $q_j$ is the charge of segment $j$ and $d_j$ its distance. The band matches the planned speed: 0.25 m/s over a 10 s window is 2.5 m, and the band corresponds to 0.2 to 0.3 m/s. No model was fitted or selected on these recordings.

Two sensitivities use the median of $q_j / d_j$: `median_band` over $S_\tau$, and `median_all_moving` over all moving test segments of the terrain.

<!-- BEGIN NUMBERS variants -->
| Reference variant | Segments | Rate |
|---|---|---|
| `primary` | moving test segments in the band | sum of charge_As / sum of distance_m over the segments |
| `median_band` | moving test segments in the band | median over the segments of (charge_As / distance_m) |
| `median_all_moving` | all moving test segments | median over the segments of (charge_As / distance_m) |

Table 9.5. Reference rate variants. The first is the primary one; the others are sensitivities that never replace it.

| Score variant | Missions counted (M) | Missions with no feasible route under reference |
|---|---|---|
| `primary` | scorable missions where C_opt exists | left out, counted and listed |
| `ours_infeasible_r0` | all scorable missions | r = 0 |
| `ours_correct_no_route_r1` | all scorable missions | r = 1 if no route is returned, else 0 |

Table 9.6. Variants of the score R. `primary` leaves out missions for which formula (3) defines no reference optimum; the two `ours_` rules are our own sensitivities.
<!-- END NUMBERS variants -->

**Weak rates.** A rate is flagged WEAK if it rests on fewer than 5 segments or fewer than 2 recordings. A weak rate is still used and is marked. There is **no fallback** to training or validation data, to interim rates, to another terrain or to another band. A terrain with no segment at all would make every mission that can use it "not scorable"; such missions are listed, never silently removed.

<!-- BEGIN NUMBERS band_counts -->
| Terrain | Test segments | Moving | Moving recordings | In the band | Band recordings | Band segments from MIXED | Flag |
|---|---:|---:|---:|---:|---:|---:|---|
| ASPHALT | 33 | 31 | 3 | 9 | 2 | 8 | - |
| FLOORING | 51 | 50 | 4 | 32 | 3 | 3 | - |
| ICE | 33 | 33 | 4 | 25 | 3 | 0 | - |
| SANDY_LOAM | 13 | 1 | 1 | 1 | 1 | 0 | WEAK |
| SNOW | 44 | 32 | 5 | 8 | 3 | 3 | - |

Table 9.4. Test segment counts available to the reference, counted before the definition was approved. WEAK: fewer than 5 segments or fewer than 2 recordings in the band (`results/dev/reference_band_counts.csv`).
<!-- END NUMBERS band_counts -->

Sandy loam is WEAK: its band holds 1 segment from 1 recording. Other counts are small too (asphalt and snow). These counts were made from identifiers and distances only, before the definition was approved.

## 9.5 Judging a route

Every returned route, from every configuration, is priced with the reference costs and checked against the **same fixed budget**. It is **valid under reference** if it obeys the route rules and the time limit and its reference cost is within the usable budget. A route that breaks only the last condition is recorded with the violation `over_budget_reference`. Validity under predicted costs is reported separately. Missing routes are recorded as `no feasible route` (none exists under the planner's own costs) or `no valid sample`. Nothing is repaired.

For each mission, an exact search with reference costs under the same constraints gives the best reference cost, $C^{\text{opt}}$. A mission is **reference feasible** if such a route exists, **reference infeasible** if none exists, and **not scorable** if a needed rate does not exist.

## 9.6 Route metrics

The brief's two formulas, copied from our record of the official documents (`docs/challenge_definitions.md`):

<!-- BEGIN NUMBERS quotes -->
Savings, formula (2) (page 4 of the brief):

> Savings (%) = 100 x (C-reference - C-proposed) / C-reference. (2)

Score R, formula (3) (page 4 of the brief):

> The evaluator will also report R = (100/M) x sum r(i), where r(i) = C-opt(i)/C-route(i) for a valid route and r(i) = 0 for an invalid or missing route. (3) Here M includes all official missions, and C-opt is the positive optimal reference cost under the same constraints. This prevents failed missions from disappearing from the result.
<!-- END NUMBERS quotes -->

**Savings, formula (2).** Two pairs: distance planner to QAOA (the headline) and distance planner to exact classical control. Both costs are reference costs, and a mission counts only if both routes are returned and valid under reference and the reference method's cost is positive. **Positive means that the compared route is cheaper** than the reference method's route. Savings are averaged over matched missions for each seed, with the number of missions, then across seeds. With no matched mission the value is **not defined**, never zero.

**Optimality gap, which is not a saving.** From the exact classical control to QAOA:

$$
G = 100 \times \frac{C^{\text{QAOA}} - C^{\text{exact}}}{C^{\text{exact}}}
\tag{9.3}
$$

**Positive means that the QAOA route is dearer.** This is the opposite sign convention to savings. The gap is given with predicted costs, where the exact route is optimal and the gap cannot be negative, and with reference costs on routes valid under reference, where it can be negative.

**Score R, formula (3).** $r_i = C^{\text{opt}}_i / C^{\text{route}}_i$ if the route is valid under reference, and 0 if it is invalid or missing, with equal weight for each mission. $C^{\text{opt}}_i$ does not exist for a reference-infeasible mission, so:

- the **primary** R averages over the scorable missions where $C^{\text{opt}}$ exists, and lists the infeasible ones;
- `ours_infeasible_r0` counts every scorable mission and gives an infeasible one 0;
- `ours_correct_no_route_r1` counts every scorable mission and gives an infeasible one 1 if no route is returned.

**Two disclosures.** First, the primary R **drops infeasible missions, although the brief says that M includes all official missions**. Second, `ours_correct_no_route_r1` **rewards returning nothing**: a planner that never returns a route would receive full marks on every infeasible mission. It shows how much of a score comes from silence, and it is not a meaningful score of planning quality.

Planner behaviour under predicted costs (was the predicted optimum found, with what gap, and was "no route" correct) is tabulated separately for missions that are feasible and infeasible under those costs. On an infeasible one, a correct answer is automatic, because the decoder never accepts a route over budget.

## 9.7 Prediction metrics

MAE and RMSE (Equations 5.3 and 5.4), in presumed A·s per 10 s segment, on **all test segments** (the official set) and, beside it, on the moving ones; overall and per terrain. The frozen predictor `forest_td` is compared with two baselines, the training mean and the distance model, all fitted on moving training segments. Each is evaluated at the segment's own measured distance, a stand-in for the planned distance. Errors are given for each seed, then as mean and sample standard deviation. Two plots show predicted against measured charge per segment, and predicted against reference cost per route.

## Sources

- `configs/evaluator.yaml`, `configs/mission_split.yaml`, `docs/challenge_definitions.md`.
- QubitHUB, *Qiskit Fall Fest 2026, Challenge 1: Rover Energy Challenge* (challenge brief PDF), pages 3 and 4, as quoted in `docs/challenge_definitions.md`.
