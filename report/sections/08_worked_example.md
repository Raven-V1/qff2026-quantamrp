# 8. Worked example

> Draft. Mission `grid3x3_s11_m1` is a VALIDATION mission, used during development; it is shown apart from the test results. It was chosen after the validation development tables had been seen. Its reference rates are the stage 9 rates (Table 10.1). The route graph is a constructed scenario, not a real geographic path. Costs are a charge proxy in presumed A·s, not energy. Tables 8.1 to 8.4 are written by `scripts/report_numbers_test.py` and the tables with letters by `scripts/report_numbers_setup.py`.

The main point of this example: **a route that is within the budget under predicted costs need not be within it under reference costs.**

## 8.0 The mission, step by step

### The graph

![Scenario grid3x3_s11_m1](../figures/scenario_grid3x3_s11_m1.svg)

Figure 8.1. Mission `grid3x3_s11_m1`: a constructed scenario, not a real geographic path. Arrows show the allowed directions; crosses mark blocked edges.

<!-- BEGIN NUMBERS example_mission -->
| Item | Value |
|---|---|
| Nodes | 9 |
| Directed edges | 15 |
| Blocked edges | B->C, D->G |
| Allowed edges (one binary variable each) | 13 |
| Start | I |
| Destination | A |
| Required waypoint | H |
| Allowance A·s | 1290 |
| Reserve A·s | 129 |
| Usable budget A·s | 1161 |
| Time limit s | 208 |
| Planned speed m/s | 0.25 |

Table 8.A. Mission `grid3x3_s11_m1` (`configs/scenarios/grid/grid3x3_s11_m1.yaml`). Constructed scenario, not a real geographic path.
<!-- END NUMBERS example_mission -->

The rover must go from I to A, pass through H, stay within the usable budget and finish within the time limit. Each allowed directed edge becomes one binary variable. Blocked edges get none.

### Predicted edge costs

The cost of an edge is the frozen predictor's rate for its terrain times its length (Section 5). The measured data used for the reference play no part here.

<!-- BEGIN NUMBERS example_edges -->
| Edge | Variable (qubit) | Terrain | Length m | Predicted A·s/m | Predicted cost A·s |
|---|---:|---|---:|---:|---:|
| B>A | 0 | ICE | 10.0 | 26.485 | 264.9 |
| D>A | 1 | ICE | 10.0 | 26.485 | 264.9 |
| E>B | 2 | SANDY_LOAM | 10.0 | 30.773 | 307.7 |
| C>F | 3 | FLOORING | 10.0 | 24.308 | 243.1 |
| F>C | 4 | FLOORING | 10.0 | 24.308 | 243.1 |
| D>E | 5 | ICE | 10.0 | 26.485 | 264.9 |
| E>D | 6 | ICE | 10.0 | 26.485 | 264.9 |
| E>F | 7 | FLOORING | 10.0 | 24.308 | 243.1 |
| F>E | 8 | FLOORING | 10.0 | 24.308 | 243.1 |
| H>E | 9 | SANDY_LOAM | 10.0 | 30.773 | 307.7 |
| I>F | 10 | SANDY_LOAM | 10.0 | 30.773 | 307.7 |
| H>G | 11 | ICE | 10.0 | 26.485 | 264.9 |
| I>H | 12 | FLOORING | 10.0 | 24.308 | 243.1 |

Table 8.B. Allowed edges and the predicted costs both the exact control and QAOA used (presumed units).
<!-- END NUMBERS example_edges -->

### The QUBO

<!-- BEGIN NUMBERS example_qubo -->
| Quantity | Value |
|---|---|
| Binary variables (qubits) | 13 |
| Bit strings | 8,192 |
| Bit strings that are a valid route | 2 |
| Sum of allowed edge costs A·s | 3462.8 |
| Penalty weight A | 3463.8 |
| Pauli terms of the Ising operator | 45 |
| Lowest value of H over all bit strings | 1080.5 |
| Bit strings with that value | 1 |
| Is the minimum a valid route? | yes |

Table 8.C. The QUBO of this mission. The last four rows come from the exhaustive check stored with the runs, which is not part of the planner.
<!-- END NUMBERS example_qubo -->

The exhaustive check over every bit string is possible only because the mission is small. It confirms that on this mission the lowest value of $H$ is a valid route. Two routes obey every rule, including the budget under predicted costs, and the cheaper one is the predicted optimum.

<!-- BEGIN NUMBERS example_candidates -->
| Route | Predicted cost A·s | Budget left A·s | Valid, predicted |
|---|---:|---:|---|
| I H E D A | 1080.5 | 80.5 | yes |
| I H E B A | 1123.4 | 37.6 | yes |

Table 8.D. Every route within the mission rules, with its predicted cost (`results/dev/predicted_routes_validation.csv`).
<!-- END NUMBERS example_candidates -->

### QAOA output: route A, route B and the random control

<!-- BEGIN NUMBERS example_qaoa -->
| Seed | Depth | Two-qubit gates | Evaluations | Distinct final strings | Valid final shots | Shots per valid route | Route A (answer) | Route B |
|---|---:|---:|---:|---:|---:|---|---|---|
| 11 | 94 | 128 | 39 | 2151 | 25 of 4096 | I H E D A: 13, I H E B A: 12 | I H E D A | I H E D A |
| 23 | 94 | 128 | 51 | 1937 | 1 of 4096 | I H E D A: 0, I H E B A: 1 | I H E B A | I H E B A |
| 37 | 94 | 128 | 58 | 1802 | 55 of 4096 | I H E D A: 14, I H E B A: 41 | I H E D A | I H E B A |

Table 8.E. QAOA on this mission, final circuit. Noiseless simulator. Route A is the cheapest valid sample under predicted costs, route B the most frequent one.
<!-- END NUMBERS example_qaoa -->

Valid routes are rare among the measured strings. Seeds 11 and 37 measured the predicted optimum, so route A is I H E D A. Seed 23 had a single valid shot, on the other route, so its route A is I H E B A: the best valid route it **measured**, not the best one that exists. Nothing is added or repaired afterwards. Route B, the most frequent valid route, differs from route A for seed 37.

<!-- BEGIN NUMBERS example_control -->
| Seed | Shot budget | Random strings | Valid strings drawn | Route A | Route B |
|---|---|---:|---:|---|---|
| 11 | final-run shots | 4,096 | 0 | none (no valid sample) | none (no valid sample) |
| 11 | all shots | 163,840 | 36 | I H E D A | I H E D A |
| 23 | final-run shots | 4,096 | 1 | I H E D A | I H E D A |
| 23 | all shots | 212,992 | 60 | I H E D A | I H E D A |
| 37 | final-run shots | 4,096 | 0 | none (no valid sample) | none (no valid sample) |
| 37 | all shots | 241,664 | 50 | I H E D A | I H E D A |

Table 8.F. Uniform random bit strings scored with the same decoder and rules. A control, not data.
<!-- END NUMBERS example_control -->

With as many random strings as one final measurement, random guessing returned a route for seed 23 only (the optimum), while QAOA returned a route for every seed. With as many random strings as all circuit executions together, random guessing returned the optimum for all three seeds, while QAOA's route A was the optimum for two. The comparison depends on the shot budget, and this example gives **no evidence of an advantage**.

### Decoder checks

<!-- BEGIN NUMBERS example_violations -->
| Violation | Shots, seed 11 | Shots, seed 23 | Shots, seed 37 |
|---|---:|---:|---:|
| broken_route | 1909 | 1878 | 2110 |
| branching | 1883 | 1895 | 1540 |
| cycle_on_route | 728 | 872 | 763 |
| detached_cycle | 1725 | 2540 | 1257 |
| other_unused_edges | 3874 | 4011 | 3861 |
| missed_waypoint | 2251 | 3074 | 3082 |
| invalid shots (at least one violation) | 4071 | 4095 | 4041 |

Table 8.G. What the decoder found in the final shots of QAOA. One shot can break several rules, so the rows add up to more than the number of invalid shots.
<!-- END NUMBERS example_violations -->

The decoder rejects every selection that breaks a rule (Section 6.9). A route that passes is within the mission rules, the time limit and the budget **under predicted costs**. That is all the planner can know before the trip.

### Judgment under reference costs

The returned routes are now priced with the reference rates, which the planner never saw. The following subsections give the details.

<!-- BEGIN NUMBERS example_judgment -->
| Route | Distance planner's cost A·s | Predicted A·s | Reference A·s, primary | Reference A·s, median_band | Reference A·s, median_all_moving |
|---|---:|---:|---:|---:|---:|
| I H E D A | 1183.0 (over) | 1080.5 | 1056.1 (within) | 1039.1 (within) | 1143.8 (within) |
| I H E B A | 1183.0 (over) | 1123.4 | 1205.6 (over) | 1184.1 (over) | 1284.0 (over) |

Table 8.H. The returned routes under the distance planner's, predicted and reference costs. `within` and `over` refer to the usable budget of 1161 A·s.
<!-- END NUMBERS example_judgment -->

## 8.1 Reference

<!-- BEGIN NUMBERS worked_reference -->
Mission `grid3x3_s11_m1` (VALIDATION, used during development; not a test result). Status under the primary reference: reference_feasible. Reference optimum: I H E D A, 1056.1 A·s; usable budget 1161.0 A·s.
<!-- END NUMBERS worked_reference -->

An exact search with the reference costs shows that the mission can be satisfied under reference, and that I H E D A is the best way to do it.

## 8.2 Routes

<!-- BEGIN NUMBERS worked_routes -->
| Mission | Configuration | Seed | Mission status | Route | Own cost A·s | forest_td cost A·s | Reference cost A·s | Distance m | Duration s | Valid, predicted | Valid, reference | Violations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| grid3x3_s11_m1 | simple_reference | deterministic | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s11_m1 | classical_control | deterministic | reference_feasible | I H E D A | 1080.5 | 1080.5 | 1056.1 | 40.0 | 160 | yes | yes | - |
| grid3x3_s11_m1 | proposed | 11 | reference_feasible | I H E D A | 1080.5 | 1080.5 | 1056.1 | 40.0 | 160 | yes | yes | - |
| grid3x3_s11_m1 | proposed | 23 | reference_feasible | I H E B A | 1123.4 | 1123.4 | 1205.6 | 40.0 | 160 | yes | no | over_budget_reference |
| grid3x3_s11_m1 | proposed | 37 | reference_feasible | I H E D A | 1080.5 | 1080.5 | 1056.1 | 40.0 | 160 | yes | yes | - |
| grid3x3_s11_m1 | beside_route_b | 11 | reference_feasible | I H E D A | 1080.5 | 1080.5 | 1056.1 | 40.0 | 160 | yes | yes | - |
| grid3x3_s11_m1 | beside_route_b | 23 | reference_feasible | I H E B A | 1123.4 | 1123.4 | 1205.6 | 40.0 | 160 | yes | no | over_budget_reference |
| grid3x3_s11_m1 | beside_route_b | 37 | reference_feasible | I H E B A | 1123.4 | 1123.4 | 1205.6 | 40.0 | 160 | yes | no | over_budget_reference |
| grid3x3_s11_m1 | beside_random_final_shots | 11 | reference_feasible | no valid sample | - | - | - | - | - | - | - | - |
| grid3x3_s11_m1 | beside_random_final_shots | 23 | reference_feasible | I H E D A | 1080.5 | 1080.5 | 1056.1 | 40.0 | 160 | yes | yes | - |
| grid3x3_s11_m1 | beside_random_final_shots | 37 | reference_feasible | no valid sample | - | - | - | - | - | - | - | - |
| grid3x3_s11_m1 | beside_random_total_shots | 11 | reference_feasible | I H E D A | 1080.5 | 1080.5 | 1056.1 | 40.0 | 160 | yes | yes | - |
| grid3x3_s11_m1 | beside_random_total_shots | 23 | reference_feasible | I H E D A | 1080.5 | 1080.5 | 1056.1 | 40.0 | 160 | yes | yes | - |
| grid3x3_s11_m1 | beside_random_total_shots | 37 | reference_feasible | I H E D A | 1080.5 | 1080.5 | 1056.1 | 40.0 | 160 | yes | yes | - |

Table 8.1. Worked example: every route, primary reference. Constructed scenario, not a real geographic path.
<!-- END NUMBERS worked_routes -->

Reading the answers (Table 8.1):

- The **exact classical control** and **QAOA with seeds 11 and 37** return I H E D A. It is within the budget under both predicted and reference costs.
- **QAOA with seed 23** returns I H E B A. It is within the budget under predicted costs and **over it under the primary reference** (violation `over_budget_reference`). **Predicted-feasible is not reference-feasible.**
- The **distance planner** returns no route: at its single rate per metre, both candidate routes cost more than the usable budget (Table 8.H), although a route within the budget exists under reference.

**Why the two costs differ.** The edge-by-edge comparison shows it.

<!-- BEGIN NUMBERS example_rates -->
| Route | Edge | Terrain | Predicted A·s | Reference A·s (primary) | Reference minus predicted A·s |
|---|---|---|---:|---:|---:|
| I H E D A | I>H | FLOORING | 243.1 | 254.6 | +11.5 |
| I H E D A | H>E | SANDY_LOAM (WEAK) | 307.7 | 366.8 | +59.1 |
| I H E D A | E>D | ICE | 264.9 | 217.4 | -47.5 |
| I H E D A | D>A | ICE | 264.9 | 217.4 | -47.5 |
| I H E D A | total | - | 1080.5 | 1056.1 | -24.4 |
| I H E B A | I>H | FLOORING | 243.1 | 254.6 | +11.5 |
| I H E B A | H>E | SANDY_LOAM (WEAK) | 307.7 | 366.8 | +59.1 |
| I H E B A | E>B | SANDY_LOAM (WEAK) | 307.7 | 366.8 | +59.1 |
| I H E B A | B>A | ICE | 264.9 | 217.4 | -47.5 |
| I H E B A | total | - | 1123.4 | 1205.6 | +82.2 |

Table 8.J. Edge by edge: where the two costs differ. WEAK: the reference rate of that terrain rests on too few segments (Section 9).
<!-- END NUMBERS example_rates -->

Against the predicted rates, the primary reference is higher on flooring and sandy loam and lower on ice. On I H E D A the two ice edges more than make up for the increases, so the route gets cheaper. On I H E B A one of those ice edges is replaced by a second sandy loam edge, and the route ends above the budget. The verdict on seed 23 therefore depends on the sandy loam reference rate, which is **WEAK**: it rests on a single test segment (Section 9, Table 9.4). Both sensitivities use that same segment for sandy loam, so they are not an independent check of it (Table 8.H).

## 8.3 Score r(i)

<!-- BEGIN NUMBERS worked_r -->
| Configuration | Seed | r, primary | r, ours_infeasible_r0 | r, ours_correct_no_route_r1 |
|---|---:|---:|---:|---:|
| simple_reference | deterministic | 0.000 | 0.000 | 0.000 |
| classical_control | deterministic | 1.000 | 1.000 | 1.000 |
| proposed | 11 | 1.000 | 1.000 | 1.000 |
| proposed | 23 | 0.000 | 0.000 | 0.000 |
| proposed | 37 | 1.000 | 1.000 | 1.000 |

Table 8.2. r(i) of this mission.
<!-- END NUMBERS worked_r -->

A route that is invalid under reference scores 0, however close it came to the budget. A missing route also scores 0 on a mission where a valid route exists.

## 8.4 Optimality gap, not savings (positive = QAOA dearer)

<!-- BEGIN NUMBERS worked_gap -->
| Kind | Pair | Seed | Mission | Mission status | First cost A·s | Second cost A·s | Matched | gap_percent_positive_means_QAOA_dearer |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| optimality_gap_reference | classical_control to proposed | 11 | grid3x3_s11_m1 | reference_feasible | 1056.1 | 1056.1 | yes | 0.00 |
| optimality_gap_reference | classical_control to proposed | 23 | grid3x3_s11_m1 | reference_feasible | 1056.1 | 1205.6 | no | - |
| optimality_gap_reference | classical_control to proposed | 37 | grid3x3_s11_m1 | reference_feasible | 1056.1 | 1056.1 | yes | 0.00 |
| optimality_gap_predicted | classical_control to proposed | 11 | grid3x3_s11_m1 | reference_feasible | 1080.5 | 1080.5 | yes | 0.00 |
| optimality_gap_predicted | classical_control to proposed | 23 | grid3x3_s11_m1 | reference_feasible | 1080.5 | 1123.4 | yes | 3.97 |
| optimality_gap_predicted | classical_control to proposed | 37 | grid3x3_s11_m1 | reference_feasible | 1080.5 | 1080.5 | yes | 0.00 |

Table 8.3. Optimality gap, exact to QAOA (NOT savings). Sign: positive = QAOA dearer than the exact route.
<!-- END NUMBERS worked_gap -->

Under predicted costs, seed 23 returns a dearer route than the exact control. Under reference costs there is no gap to report for that seed, because its route is not valid.

## 8.5 Savings (positive = the compared route is cheaper)

<!-- BEGIN NUMBERS worked_savings -->
| Kind | Pair | Seed | Mission | Mission status | First cost A·s | Second cost A·s | Matched | savings_percent_positive_means_compared_route_cheaper |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| savings | simple_reference to proposed | 11 | grid3x3_s11_m1 | reference_feasible | - | 1056.1 | no | - |
| savings | simple_reference to proposed | 23 | grid3x3_s11_m1 | reference_feasible | - | 1205.6 | no | - |
| savings | simple_reference to proposed | 37 | grid3x3_s11_m1 | reference_feasible | - | 1056.1 | no | - |
| savings | simple_reference to classical_control | deterministic | grid3x3_s11_m1 | reference_feasible | - | 1056.1 | no | - |

Table 8.4. Savings, formula (2), this mission only. Sign: positive = the compared route is cheaper than the reference method's route; negative = it costs more.
<!-- END NUMBERS worked_savings -->

No savings value is defined on this mission: the distance planner returned no route, so there is no pair to compare. An undefined value is not a saving of zero.
