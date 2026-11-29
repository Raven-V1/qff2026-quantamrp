# 10. Results on the test missions

> Draft. Numbered tables are written by `scripts/report_numbers_test.py` and lettered tables and the summary sentences by `scripts/report_numbers_summary.py`, both from `results/test/`; do not edit text between the markers by hand. The route graphs are constructed scenarios, not real geographic paths. Costs are a charge proxy in presumed A·s, not energy. The test protocol is in Section 9.

The per-seed and per-sensitivity tables of this section are not in the PDF. They are in the file `report/appendix_tables.md` of our repository: <https://github.com/Raven-V1/qff2026-quantamrp/blob/main/report/appendix_tables.md>.

**The result in short.**

<!-- BEGIN SUMMARY headline -->
- **Prediction.** On moving test segments the mean absolute error (MAE) of `forest_td` is 16.19 A·s, against 29.52 for the training mean and 30.80 for the distance model (Table 10.D).
- **Feasibility.** A route within the budget exists on 2 of 9 missions under predicted costs and on 1 under the primary reference (4 under `median_band`, 1 under `median_all_moving`).
- **QAOA against the exact answer.** On the 2 missions with a route under predicted costs, QAOA returned the cheapest one in 6 of 6 runs. Uniform random strings with the same total number of shots did so in 6 of 6, and with the final-run shots only in 3 of 6. **No quantum advantage is shown.**
- **Score R (primary).** 0.0 for the distance planner, the exact control and every QAOA seed, over the M = 1 mission where a reference optimum exists.
- **Savings.** Not defined: no mission has two valid routes to compare (n = 0).
<!-- END SUMMARY headline -->

## 10.1 Reference rates

<!-- BEGIN NUMBERS rates -->
| Variant | Terrain | Segments | Recordings | A·s per m | Flag |
|---|---:|---:|---:|---:|---:|
| primary | ASPHALT | 9 | 2 | 30.227 | - |
| primary | FLOORING | 32 | 3 | 25.458 | - |
| primary | ICE | 25 | 3 | 21.736 | - |
| primary | SANDY_LOAM | 1 | 1 | 36.684 | WEAK |
| primary | SNOW | 8 | 3 | 46.769 | - |
| median_band | ASPHALT | 9 | 2 | 23.078 | - |
| median_band | FLOORING | 32 | 3 | 22.855 | - |
| median_band | ICE | 25 | 3 | 22.187 | - |
| median_band | SANDY_LOAM | 1 | 1 | 36.684 | WEAK |
| median_band | SNOW | 8 | 3 | 46.431 | - |
| median_all_moving | ASPHALT | 31 | 3 | 19.056 | - |
| median_all_moving | FLOORING | 50 | 4 | 32.372 | - |
| median_all_moving | ICE | 33 | 4 | 22.665 | - |
| median_all_moving | SANDY_LOAM | 1 | 1 | 36.684 | WEAK |
| median_all_moving | SNOW | 32 | 5 | 37.650 | - |

Table 10.1. Reference rates from TEST segments (moving; the band variants use 2.0 to 3.0 m). The first variant, `primary`, is the primary one.
<!-- END NUMBERS rates -->

## 10.2 Missions and feasibility

<!-- BEGIN NUMBERS status -->
| Mission | Allows a route, distance costs | Allows a route, predicted costs | Status, primary | Status, median_band | Status, median_all_moving | Reference optimum (primary) | C_opt A·s | Usable budget A·s | WEAK terrains on allowed edges |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| grid3x3_s23_m0 | no | yes | reference_infeasible | reference_feasible | reference_infeasible | - | - | 1440.0 | SANDY_LOAM |
| grid3x3_s23_m1 | no | no | reference_infeasible | reference_infeasible | reference_infeasible | - | - | 603.0 | SANDY_LOAM |
| grid3x3_s23_m2 | no | no | reference_infeasible | reference_infeasible | reference_infeasible | - | - | 1152.0 | SANDY_LOAM |
| grid3x3_s23_m3 | yes | no | reference_infeasible | reference_infeasible | reference_infeasible | - | - | 891.0 | SANDY_LOAM |
| grid3x3_s37_m0 | no | no | reference_infeasible | reference_feasible | reference_infeasible | - | - | 990.0 | SANDY_LOAM |
| grid3x3_s37_m1 | yes | yes | reference_infeasible | reference_feasible | reference_feasible | - | - | 1683.0 | SANDY_LOAM |
| grid3x3_s37_m2 | no | no | reference_infeasible | reference_infeasible | reference_infeasible | - | - | 1152.0 | SANDY_LOAM |
| grid3x3_s37_m3 | no | no | reference_feasible | reference_feasible | reference_infeasible | G D A B C | 906.7 | 990.0 | SANDY_LOAM |
| showcase | yes | no | reference_infeasible | reference_infeasible | reference_infeasible | - | - | 1450.0 | SANDY_LOAM |

Table 10.2. Every mission. Constructed scenario, not a real geographic path.
<!-- END NUMBERS status -->

<!-- BEGIN NUMBERS counts -->
| Costs | Feasible | Infeasible | Not scorable |
|---|---:|---:|---:|
| predicted (forest_td) | 2 | 7 | - |
| reference, primary | 1 | 8 | 0 |
| reference, median_band | 4 | 5 | 0 |
| reference, median_all_moving | 1 | 8 | 0 |

Table 10.3. Number of the 9 missions with at least one route within the budget.
<!-- END NUMBERS counts -->

## 10.3 Exhaustive check of the QUBO

<!-- BEGIN SUMMARY exhaustive -->
For each of the 9 missions every bit string was tried with the predicted costs, without any quantum circuit. All 9 missions pass: on 2 the lowest value of $H$ is a valid route, and on the other 7 no route is within the budget, where $H$ (which has no budget term) is lowest on a route that is over budget.
<!-- END SUMMARY exhaustive -->

<!-- BEGIN NUMBERS exhaustive -->
| Mission | Qubits | Valid bit strings | Case | QUBO minimum | Outcome |
|---|---:|---:|---:|---:|---:|
| grid3x3_s23_m0 | 13 | 1 of 8192 | a: feasible routes exist | valid | pass |
| grid3x3_s23_m1 | 13 | 0 of 8192 | b: no feasible route | invalid: over_budget | pass |
| grid3x3_s23_m2 | 13 | 0 of 8192 | b: no feasible route | invalid: over_budget | pass |
| grid3x3_s23_m3 | 13 | 0 of 8192 | b: no feasible route | invalid: over_budget | pass |
| grid3x3_s37_m0 | 13 | 0 of 8192 | b: no feasible route | invalid: over_budget | pass |
| grid3x3_s37_m1 | 13 | 2 of 8192 | a: feasible routes exist | valid | pass |
| grid3x3_s37_m2 | 13 | 0 of 8192 | b: no feasible route | invalid: over_budget | pass |
| grid3x3_s37_m3 | 13 | 0 of 8192 | b: no feasible route | invalid: over_budget | pass |
| showcase | 12 | 0 of 4096 | b: no feasible route | invalid: over_budget | pass |

Table 10.4. Exhaustive check with predicted costs: 9 of 9 pass. H has no budget term, and loops of three or more nodes carry no penalty. No quantum circuit is run here.
<!-- END NUMBERS exhaustive -->

## 10.4 Routes

<!-- BEGIN SUMMARY routes -->
Missions for which a route was returned. Distance planner (exact): 3 of 9 missions; Exact control, predicted costs: 2 of 9 missions; QAOA, route A (proposed): 2 of 9 missions with each of the 3 seeds. Under the primary reference **none of these routes is valid**: each one is over budget under reference costs. Nothing was repaired.
<!-- END SUMMARY routes -->

<!-- BEGIN NUMBERS routes -->
| Mission | Configuration | Seed | Mission status | Route | Own cost A·s | forest_td cost A·s | Reference cost A·s | Distance m | Duration s | Valid, predicted | Valid, reference | Violations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| grid3x3_s23_m0 | simple_reference | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m0 | classical_control | deterministic | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m0 | proposed | 11 | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m0 | proposed | 23 | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m0 | proposed | 37 | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m1 | simple_reference | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | classical_control | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | proposed | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | proposed | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | proposed | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | simple_reference | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | classical_control | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | proposed | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | proposed | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | proposed | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | simple_reference | deterministic | reference_infeasible | D A B C | 887.3 | 1018.2 | 1051.9 | 30.0 | 120 | no | no | over_budget_reference |
| grid3x3_s23_m3 | classical_control | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | proposed | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | proposed | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | proposed | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | simple_reference | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | classical_control | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | proposed | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | proposed | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | proposed | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m1 | simple_reference | deterministic | reference_infeasible | H I F E B A | 1478.8 | 1618.3 | 1758.2 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | classical_control | deterministic | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | proposed | 11 | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | proposed | 23 | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | proposed | 37 | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m2 | simple_reference | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | classical_control | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | proposed | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | proposed | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | proposed | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | simple_reference | deterministic | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | classical_control | deterministic | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | proposed | 11 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | proposed | 23 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | proposed | 37 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | simple_reference | deterministic | reference_infeasible | L D M H | 1305.6 | 1609.9 | 1751.4 | 44.1 | 177 | no | no | over_budget_reference |
| showcase | classical_control | deterministic | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | proposed | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | proposed | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | proposed | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |

Table 10.5. Every mission, configuration and seed, primary reference. Own cost: the costs the planner used (distance costs for simple_reference). Valid, predicted: within the rules and the budget under forest_td. Constructed scenario, not a real geographic path; costs are a charge proxy in presumed units.
<!-- END NUMBERS routes -->

<!-- BEGIN NUMBERS beside -->
| Mission | Configuration | Seed | Mission status | Route | Own cost A·s | forest_td cost A·s | Reference cost A·s | Distance m | Duration s | Valid, predicted | Valid, reference | Violations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| grid3x3_s23_m0 | beside_route_b | 11 | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m0 | beside_route_b | 23 | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m0 | beside_route_b | 37 | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m0 | beside_random_final_shots | 11 | reference_infeasible | no valid sample | - | - | - | - | - | - | - | - |
| grid3x3_s23_m0 | beside_random_final_shots | 23 | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m0 | beside_random_final_shots | 37 | reference_infeasible | no valid sample | - | - | - | - | - | - | - | - |
| grid3x3_s23_m0 | beside_random_total_shots | 11 | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m0 | beside_random_total_shots | 23 | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m0 | beside_random_total_shots | 37 | reference_infeasible | D A B E F I | 1437.6 | 1437.6 | 1507.9 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s23_m1 | beside_route_b | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | beside_route_b | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | beside_route_b | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | beside_random_final_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | beside_random_final_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | beside_random_final_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | beside_random_total_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | beside_random_total_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m1 | beside_random_total_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | beside_route_b | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | beside_route_b | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | beside_route_b | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | beside_random_final_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | beside_random_final_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | beside_random_final_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | beside_random_total_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | beside_random_total_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m2 | beside_random_total_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | beside_route_b | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | beside_route_b | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | beside_route_b | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | beside_random_final_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | beside_random_final_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | beside_random_final_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | beside_random_total_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | beside_random_total_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s23_m3 | beside_random_total_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | beside_route_b | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | beside_route_b | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | beside_route_b | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | beside_random_final_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | beside_random_final_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | beside_random_final_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | beside_random_total_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | beside_random_total_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m0 | beside_random_total_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m1 | beside_route_b | 11 | reference_infeasible | H I F E B A | 1618.3 | 1618.3 | 1758.2 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | beside_route_b | 23 | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | beside_route_b | 37 | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | beside_random_final_shots | 11 | reference_infeasible | no valid sample | - | - | - | - | - | - | - | - |
| grid3x3_s37_m1 | beside_random_final_shots | 23 | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | beside_random_final_shots | 37 | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | beside_random_total_shots | 11 | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | beside_random_total_shots | 23 | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m1 | beside_random_total_shots | 37 | reference_infeasible | H I F E D A | 1611.8 | 1611.8 | 1822.8 | 50.0 | 200 | yes | no | over_budget_reference |
| grid3x3_s37_m2 | beside_route_b | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | beside_route_b | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | beside_route_b | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | beside_random_final_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | beside_random_final_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | beside_random_final_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | beside_random_total_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | beside_random_total_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m2 | beside_random_total_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | beside_route_b | 11 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | beside_route_b | 23 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | beside_route_b | 37 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | beside_random_final_shots | 11 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | beside_random_final_shots | 23 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | beside_random_final_shots | 37 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | beside_random_total_shots | 11 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | beside_random_total_shots | 23 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| grid3x3_s37_m3 | beside_random_total_shots | 37 | reference_feasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | beside_route_b | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | beside_route_b | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | beside_route_b | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | beside_random_final_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | beside_random_final_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | beside_random_final_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | beside_random_total_shots | 11 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | beside_random_total_shots | 23 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |
| showcase | beside_random_total_shots | 37 | reference_infeasible | no feasible route | - | - | - | - | - | - | - | - |

Table 10.6. Reported beside the quantum planner, never instead of it: QAOA route B (most frequent valid sample) and the uniform random controls.
<!-- END NUMBERS beside -->

<!-- BEGIN NUMBERS validity -->
| Configuration | Seed | Missions | Returned | No feasible route | No valid sample | Valid, forest_td | Valid, reference | Not scorable | over_budget_reference |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| simple_reference | deterministic | 9 | 3 | 6 | 0 | 1 | 0 | 0 | 3 |
| classical_control | deterministic | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |
| proposed | 11 | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |
| beside_route_b | 11 | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |
| beside_random_final_shots | 11 | 9 | 0 | 7 | 2 | 0 | 0 | 0 | 0 |
| beside_random_total_shots | 11 | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |
| proposed | 23 | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |
| beside_route_b | 23 | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |
| beside_random_final_shots | 23 | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |
| beside_random_total_shots | 23 | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |
| proposed | 37 | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |
| beside_route_b | 37 | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |
| beside_random_final_shots | 37 | 9 | 1 | 7 | 1 | 1 | 0 | 0 | 1 |
| beside_random_total_shots | 37 | 9 | 2 | 7 | 0 | 2 | 0 | 0 | 2 |

Table 10.7. Valid missions over all missions and each violation type, primary reference. Nothing is repaired.
<!-- END NUMBERS validity -->

## 10.5 Score R

<!-- BEGIN SUMMARY score -->
| Reference | Planner | R, `primary` | R, `ours_infeasible_r0` | R, `ours_correct_no_route_r1` |
|---|---:|---:|---:|---:|
| `primary` | Distance planner (exact) | 0.0 | 0.0 | 55.6 |
| `primary` | Exact control, predicted costs | 0.0 | 0.0 | 66.7 |
| `primary` | **QAOA, route A (proposed)** | 0.0 ± 0.0 | 0.0 ± 0.0 | 66.7 ± 0.0 |
| `primary` | QAOA, route B | 0.0 ± 0.0 | 0.0 ± 0.0 | 66.7 ± 0.0 |
| `primary` | Random, final-run shots | 0.0 ± 0.0 | 0.0 ± 0.0 | 77.8 ± 11.1 |
| `primary` | Random, all shots | 0.0 ± 0.0 | 0.0 ± 0.0 | 66.7 ± 0.0 |
| `median_band` | Distance planner (exact) | 25.0 | 11.1 | 44.4 |
| `median_band` | Exact control, predicted costs | 25.0 | 11.1 | 66.7 |
| `median_band` | **QAOA, route A (proposed)** | 25.0 ± 0.0 | 11.1 ± 0.0 | 66.7 ± 0.0 |
| `median_band` | QAOA, route B | 33.3 ± 14.4 | 14.8 ± 6.4 | 70.4 ± 6.4 |
| `median_band` | Random, final-run shots | 8.3 ± 14.4 | 3.7 ± 6.4 | 59.3 ± 6.4 |
| `median_band` | Random, all shots | 25.0 ± 0.0 | 11.1 ± 0.0 | 66.7 ± 0.0 |
| `median_all_moving` | Distance planner (exact) | 100.0 | 11.1 | 77.8 |
| `median_all_moving` | Exact control, predicted costs | 0.0 | 0.0 | 77.8 |
| `median_all_moving` | **QAOA, route A (proposed)** | 0.0 ± 0.0 | 0.0 ± 0.0 | 77.8 ± 0.0 |
| `median_all_moving` | QAOA, route B | 33.3 ± 57.7 | 3.7 ± 6.4 | 81.5 ± 6.4 |
| `median_all_moving` | Random, final-run shots | 0.0 ± 0.0 | 0.0 ± 0.0 | 85.2 ± 6.4 |
| `median_all_moving` | Random, all shots | 0.0 ± 0.0 | 0.0 ± 0.0 | 77.8 ± 0.0 |

Table 10.A. Score R, formula (3), 0 to 100. Seeded planners: mean ± sample std over seeds 11, 23, 37. `primary` counts the missions where a reference optimum exists (M = 1 for `primary`, 4 for `median_band`, 1 for `median_all_moving`); the two `ours_` rules are our own sensitivities over M = 9. `ours_correct_no_route_r1` gives r = 1 for returning nothing on an infeasible mission, so it rewards silence. Constructed scenarios, not real geographic paths.
<!-- END SUMMARY score -->

With the primary reference only one mission has a reference optimum, so the primary R rests on that single mission. It leaves out the other missions, although the brief says that M includes all official missions (Section 9.6).

<!-- BEGIN NUMBERS score -->
| Reference | Configuration | Seed | primary | ours_infeasible_r0 | ours_correct_no_route_r1 |
|---|---:|---:|---:|---:|---:|
| primary | simple_reference | deterministic | 0.0 (M = 1) | 0.0 (M = 9) | 55.6 (M = 9) |
| primary | classical_control | deterministic | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| primary | proposed | 11 | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| primary | beside_route_b | 11 | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| primary | beside_random_final_shots | 11 | 0.0 (M = 1) | 0.0 (M = 9) | 88.9 (M = 9) |
| primary | beside_random_total_shots | 11 | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| primary | proposed | 23 | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| primary | beside_route_b | 23 | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| primary | beside_random_final_shots | 23 | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| primary | beside_random_total_shots | 23 | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| primary | proposed | 37 | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| primary | beside_route_b | 37 | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| primary | beside_random_final_shots | 37 | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| primary | beside_random_total_shots | 37 | 0.0 (M = 1) | 0.0 (M = 9) | 66.7 (M = 9) |
| median_band | simple_reference | deterministic | 25.0 (M = 4) | 11.1 (M = 9) | 44.4 (M = 9) |
| median_band | classical_control | deterministic | 25.0 (M = 4) | 11.1 (M = 9) | 66.7 (M = 9) |
| median_band | proposed | 11 | 25.0 (M = 4) | 11.1 (M = 9) | 66.7 (M = 9) |
| median_band | beside_route_b | 11 | 50.0 (M = 4) | 22.2 (M = 9) | 77.8 (M = 9) |
| median_band | beside_random_final_shots | 11 | 0.0 (M = 4) | 0.0 (M = 9) | 55.6 (M = 9) |
| median_band | beside_random_total_shots | 11 | 25.0 (M = 4) | 11.1 (M = 9) | 66.7 (M = 9) |
| median_band | proposed | 23 | 25.0 (M = 4) | 11.1 (M = 9) | 66.7 (M = 9) |
| median_band | beside_route_b | 23 | 25.0 (M = 4) | 11.1 (M = 9) | 66.7 (M = 9) |
| median_band | beside_random_final_shots | 23 | 25.0 (M = 4) | 11.1 (M = 9) | 66.7 (M = 9) |
| median_band | beside_random_total_shots | 23 | 25.0 (M = 4) | 11.1 (M = 9) | 66.7 (M = 9) |
| median_band | proposed | 37 | 25.0 (M = 4) | 11.1 (M = 9) | 66.7 (M = 9) |
| median_band | beside_route_b | 37 | 25.0 (M = 4) | 11.1 (M = 9) | 66.7 (M = 9) |
| median_band | beside_random_final_shots | 37 | 0.0 (M = 4) | 0.0 (M = 9) | 55.6 (M = 9) |
| median_band | beside_random_total_shots | 37 | 25.0 (M = 4) | 11.1 (M = 9) | 66.7 (M = 9) |
| median_all_moving | simple_reference | deterministic | 100.0 (M = 1) | 11.1 (M = 9) | 77.8 (M = 9) |
| median_all_moving | classical_control | deterministic | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| median_all_moving | proposed | 11 | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| median_all_moving | beside_route_b | 11 | 100.0 (M = 1) | 11.1 (M = 9) | 88.9 (M = 9) |
| median_all_moving | beside_random_final_shots | 11 | 0.0 (M = 1) | 0.0 (M = 9) | 88.9 (M = 9) |
| median_all_moving | beside_random_total_shots | 11 | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| median_all_moving | proposed | 23 | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| median_all_moving | beside_route_b | 23 | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| median_all_moving | beside_random_final_shots | 23 | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| median_all_moving | beside_random_total_shots | 23 | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| median_all_moving | proposed | 37 | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| median_all_moving | beside_route_b | 37 | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| median_all_moving | beside_random_final_shots | 37 | 0.0 (M = 1) | 0.0 (M = 9) | 88.9 (M = 9) |
| median_all_moving | beside_random_total_shots | 37 | 0.0 (M = 1) | 0.0 (M = 9) | 77.8 (M = 9) |
| primary | proposed | mean over seeds | 0.0 ± 0.0 | 0.0 ± 0.0 | 66.7 ± 0.0 |
| primary | beside_route_b | mean over seeds | 0.0 ± 0.0 | 0.0 ± 0.0 | 66.7 ± 0.0 |
| primary | beside_random_final_shots | mean over seeds | 0.0 ± 0.0 | 0.0 ± 0.0 | 77.8 ± 11.1 |
| primary | beside_random_total_shots | mean over seeds | 0.0 ± 0.0 | 0.0 ± 0.0 | 66.7 ± 0.0 |
| median_band | proposed | mean over seeds | 25.0 ± 0.0 | 11.1 ± 0.0 | 66.7 ± 0.0 |
| median_band | beside_route_b | mean over seeds | 33.3 ± 14.4 | 14.8 ± 6.4 | 70.4 ± 6.4 |
| median_band | beside_random_final_shots | mean over seeds | 8.3 ± 14.4 | 3.7 ± 6.4 | 59.3 ± 6.4 |
| median_band | beside_random_total_shots | mean over seeds | 25.0 ± 0.0 | 11.1 ± 0.0 | 66.7 ± 0.0 |
| median_all_moving | proposed | mean over seeds | 0.0 ± 0.0 | 0.0 ± 0.0 | 77.8 ± 0.0 |
| median_all_moving | beside_route_b | mean over seeds | 33.3 ± 57.7 | 3.7 ± 6.4 | 81.5 ± 6.4 |
| median_all_moving | beside_random_final_shots | mean over seeds | 0.0 ± 0.0 | 0.0 ± 0.0 | 85.2 ± 6.4 |
| median_all_moving | beside_random_total_shots | mean over seeds | 0.0 ± 0.0 | 0.0 ± 0.0 | 77.8 ± 0.0 |

Table 10.8. Score R, formula (3). `primary` counts the missions where a reference optimum exists; the two `ours_` rules are our sensitivities that also count the infeasible ones (r = 0, or r = 1 for a correct 'no route').
<!-- END NUMBERS score -->

## 10.6 Savings (positive = the compared route is cheaper)

<!-- BEGIN SUMMARY savings -->
**Matched missions: n = 0** for both pairs (`simple_reference` to `proposed` and `simple_reference` to `classical_control`), for every seed and all three reference variants. A mission counts only if both routes are returned and valid under reference, and no mission met this. Savings are therefore **not defined**, which is not the same as zero. Sign convention: positive would mean that the compared route is cheaper than the distance planner's route.
<!-- END SUMMARY savings -->

<!-- BEGIN NUMBERS savings_summary -->
| Reference | Kind | Pair | Seed | Missions | Matched (n) | Mean, savings_percent_positive_means_compared_route_cheaper |
|---|---:|---:|---:|---:|---:|---:|
| primary | savings | simple_reference to proposed | 11 | 9 | 0 | not defined |
| primary | savings | simple_reference to proposed | 23 | 9 | 0 | not defined |
| primary | savings | simple_reference to proposed | 37 | 9 | 0 | not defined |
| primary | savings | simple_reference to classical_control | deterministic | 9 | 0 | not defined |
| median_band | savings | simple_reference to proposed | 11 | 9 | 0 | not defined |
| median_band | savings | simple_reference to proposed | 23 | 9 | 0 | not defined |
| median_band | savings | simple_reference to proposed | 37 | 9 | 0 | not defined |
| median_band | savings | simple_reference to classical_control | deterministic | 9 | 0 | not defined |
| median_all_moving | savings | simple_reference to proposed | 11 | 9 | 0 | not defined |
| median_all_moving | savings | simple_reference to proposed | 23 | 9 | 0 | not defined |
| median_all_moving | savings | simple_reference to proposed | 37 | 9 | 0 | not defined |
| median_all_moving | savings | simple_reference to classical_control | deterministic | 9 | 0 | not defined |
| primary | savings | simple_reference to proposed | mean over seeds | - | - | not defined |
| median_band | savings | simple_reference to proposed | mean over seeds | - | - | not defined |
| median_all_moving | savings | simple_reference to proposed | mean over seeds | - | - | not defined |

Table 10.9. Savings, formula (2), on matched valid missions. Sign: positive = the compared route is cheaper than the reference method's route; negative = it costs more. With no matched mission the value is not defined.
<!-- END NUMBERS savings_summary -->

<!-- BEGIN NUMBERS savings -->
| Kind | Pair | Seed | Mission | Mission status | First cost A·s | Second cost A·s | Matched | savings_percent_positive_means_compared_route_cheaper |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| savings | simple_reference to proposed | 11 | grid3x3_s23_m0 | reference_infeasible | - | 1507.9 | no | - |
| savings | simple_reference to proposed | 23 | grid3x3_s23_m0 | reference_infeasible | - | 1507.9 | no | - |
| savings | simple_reference to proposed | 37 | grid3x3_s23_m0 | reference_infeasible | - | 1507.9 | no | - |
| savings | simple_reference to proposed | 11 | grid3x3_s23_m1 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 23 | grid3x3_s23_m1 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 37 | grid3x3_s23_m1 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 11 | grid3x3_s23_m2 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 23 | grid3x3_s23_m2 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 37 | grid3x3_s23_m2 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 11 | grid3x3_s23_m3 | reference_infeasible | 1051.9 | - | no | - |
| savings | simple_reference to proposed | 23 | grid3x3_s23_m3 | reference_infeasible | 1051.9 | - | no | - |
| savings | simple_reference to proposed | 37 | grid3x3_s23_m3 | reference_infeasible | 1051.9 | - | no | - |
| savings | simple_reference to proposed | 11 | grid3x3_s37_m0 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 23 | grid3x3_s37_m0 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 37 | grid3x3_s37_m0 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 11 | grid3x3_s37_m1 | reference_infeasible | 1758.2 | 1822.8 | no | - |
| savings | simple_reference to proposed | 23 | grid3x3_s37_m1 | reference_infeasible | 1758.2 | 1822.8 | no | - |
| savings | simple_reference to proposed | 37 | grid3x3_s37_m1 | reference_infeasible | 1758.2 | 1822.8 | no | - |
| savings | simple_reference to proposed | 11 | grid3x3_s37_m2 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 23 | grid3x3_s37_m2 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 37 | grid3x3_s37_m2 | reference_infeasible | - | - | no | - |
| savings | simple_reference to proposed | 11 | grid3x3_s37_m3 | reference_feasible | - | - | no | - |
| savings | simple_reference to proposed | 23 | grid3x3_s37_m3 | reference_feasible | - | - | no | - |
| savings | simple_reference to proposed | 37 | grid3x3_s37_m3 | reference_feasible | - | - | no | - |
| savings | simple_reference to proposed | 11 | showcase | reference_infeasible | 1751.4 | - | no | - |
| savings | simple_reference to proposed | 23 | showcase | reference_infeasible | 1751.4 | - | no | - |
| savings | simple_reference to proposed | 37 | showcase | reference_infeasible | 1751.4 | - | no | - |
| savings | simple_reference to classical_control | deterministic | grid3x3_s23_m0 | reference_infeasible | - | 1507.9 | no | - |
| savings | simple_reference to classical_control | deterministic | grid3x3_s23_m1 | reference_infeasible | - | - | no | - |
| savings | simple_reference to classical_control | deterministic | grid3x3_s23_m2 | reference_infeasible | - | - | no | - |
| savings | simple_reference to classical_control | deterministic | grid3x3_s23_m3 | reference_infeasible | 1051.9 | - | no | - |
| savings | simple_reference to classical_control | deterministic | grid3x3_s37_m0 | reference_infeasible | - | - | no | - |
| savings | simple_reference to classical_control | deterministic | grid3x3_s37_m1 | reference_infeasible | 1758.2 | 1822.8 | no | - |
| savings | simple_reference to classical_control | deterministic | grid3x3_s37_m2 | reference_infeasible | - | - | no | - |
| savings | simple_reference to classical_control | deterministic | grid3x3_s37_m3 | reference_feasible | - | - | no | - |
| savings | simple_reference to classical_control | deterministic | showcase | reference_infeasible | 1751.4 | - | no | - |

Table 10.10. Savings, formula (2), on matched valid missions. Primary reference, every mission. Sign: positive = the compared route is cheaper than the reference method's route; negative = it costs more.
<!-- END NUMBERS savings -->

## 10.7 Optimality gap, not savings (positive = QAOA dearer)

<!-- BEGIN SUMMARY gap -->
| Routes priced with | Matched missions per seed | Missions | Gap %, mean ± std over seeds |
|---|---:|---:|---:|
| predicted costs | 2 | 9 | 0.00 ± 0.00 |
| reference `primary` | 0 | 9 | not defined |
| reference `median_band` | 1 | 9 | 0.00 ± 0.00 |
| reference `median_all_moving` | 0 | 9 | not defined |

Table 10.B. Optimality gap from the exact classical control to QAOA route A on identical predicted costs. This is NOT a saving. Sign: positive = QAOA dearer. Under a reference, a mission is matched only if both routes are valid under it.
<!-- END SUMMARY gap -->

<!-- BEGIN NUMBERS gap_summary -->
| Reference | Kind | Pair | Seed | Missions | Matched (n) | Mean, gap_percent_positive_means_QAOA_dearer |
|---|---:|---:|---:|---:|---:|---:|
| primary | optimality_gap_reference | classical_control to proposed | 11 | 9 | 0 | not defined |
| primary | optimality_gap_reference | classical_control to proposed | 23 | 9 | 0 | not defined |
| primary | optimality_gap_reference | classical_control to proposed | 37 | 9 | 0 | not defined |
| none (predicted costs) | optimality_gap_predicted | classical_control to proposed | 11 | 9 | 2 | 0.00 |
| none (predicted costs) | optimality_gap_predicted | classical_control to proposed | 23 | 9 | 2 | 0.00 |
| none (predicted costs) | optimality_gap_predicted | classical_control to proposed | 37 | 9 | 2 | 0.00 |
| median_band | optimality_gap_reference | classical_control to proposed | 11 | 9 | 1 | 0.00 |
| median_band | optimality_gap_reference | classical_control to proposed | 23 | 9 | 1 | 0.00 |
| median_band | optimality_gap_reference | classical_control to proposed | 37 | 9 | 1 | 0.00 |
| median_all_moving | optimality_gap_reference | classical_control to proposed | 11 | 9 | 0 | not defined |
| median_all_moving | optimality_gap_reference | classical_control to proposed | 23 | 9 | 0 | not defined |
| median_all_moving | optimality_gap_reference | classical_control to proposed | 37 | 9 | 0 | not defined |
| primary | optimality_gap_reference | classical_control to proposed | mean over seeds | - | - | not defined |
| none (predicted costs) | optimality_gap_predicted | classical_control to proposed | mean over seeds | - | - | 0.00 ± 0.00 |
| median_band | optimality_gap_reference | classical_control to proposed | mean over seeds | - | - | 0.00 ± 0.00 |
| median_all_moving | optimality_gap_reference | classical_control to proposed | mean over seeds | - | - | not defined |

Table 10.11. Optimality gap from the exact classical control to QAOA on identical predicted costs. This is NOT a saving. Sign: positive = QAOA dearer than the exact route. With no matched mission the value is not defined.
<!-- END NUMBERS gap_summary -->

<!-- BEGIN NUMBERS gap -->
| Kind | Pair | Seed | Mission | Mission status | First cost A·s | Second cost A·s | Matched | gap_percent_positive_means_QAOA_dearer |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| optimality_gap_reference | classical_control to proposed | 11 | grid3x3_s23_m0 | reference_infeasible | 1507.9 | 1507.9 | no | - |
| optimality_gap_reference | classical_control to proposed | 23 | grid3x3_s23_m0 | reference_infeasible | 1507.9 | 1507.9 | no | - |
| optimality_gap_reference | classical_control to proposed | 37 | grid3x3_s23_m0 | reference_infeasible | 1507.9 | 1507.9 | no | - |
| optimality_gap_reference | classical_control to proposed | 11 | grid3x3_s23_m1 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 23 | grid3x3_s23_m1 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 37 | grid3x3_s23_m1 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 11 | grid3x3_s23_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 23 | grid3x3_s23_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 37 | grid3x3_s23_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 11 | grid3x3_s23_m3 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 23 | grid3x3_s23_m3 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 37 | grid3x3_s23_m3 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 11 | grid3x3_s37_m0 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 23 | grid3x3_s37_m0 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 37 | grid3x3_s37_m0 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 11 | grid3x3_s37_m1 | reference_infeasible | 1822.8 | 1822.8 | no | - |
| optimality_gap_reference | classical_control to proposed | 23 | grid3x3_s37_m1 | reference_infeasible | 1822.8 | 1822.8 | no | - |
| optimality_gap_reference | classical_control to proposed | 37 | grid3x3_s37_m1 | reference_infeasible | 1822.8 | 1822.8 | no | - |
| optimality_gap_reference | classical_control to proposed | 11 | grid3x3_s37_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 23 | grid3x3_s37_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 37 | grid3x3_s37_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 11 | grid3x3_s37_m3 | reference_feasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 23 | grid3x3_s37_m3 | reference_feasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 37 | grid3x3_s37_m3 | reference_feasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 11 | showcase | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 23 | showcase | reference_infeasible | - | - | no | - |
| optimality_gap_reference | classical_control to proposed | 37 | showcase | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 11 | grid3x3_s23_m0 | reference_infeasible | 1437.6 | 1437.6 | yes | 0.00 |
| optimality_gap_predicted | classical_control to proposed | 23 | grid3x3_s23_m0 | reference_infeasible | 1437.6 | 1437.6 | yes | 0.00 |
| optimality_gap_predicted | classical_control to proposed | 37 | grid3x3_s23_m0 | reference_infeasible | 1437.6 | 1437.6 | yes | 0.00 |
| optimality_gap_predicted | classical_control to proposed | 11 | grid3x3_s23_m1 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 23 | grid3x3_s23_m1 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 37 | grid3x3_s23_m1 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 11 | grid3x3_s23_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 23 | grid3x3_s23_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 37 | grid3x3_s23_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 11 | grid3x3_s23_m3 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 23 | grid3x3_s23_m3 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 37 | grid3x3_s23_m3 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 11 | grid3x3_s37_m0 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 23 | grid3x3_s37_m0 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 37 | grid3x3_s37_m0 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 11 | grid3x3_s37_m1 | reference_infeasible | 1611.8 | 1611.8 | yes | 0.00 |
| optimality_gap_predicted | classical_control to proposed | 23 | grid3x3_s37_m1 | reference_infeasible | 1611.8 | 1611.8 | yes | 0.00 |
| optimality_gap_predicted | classical_control to proposed | 37 | grid3x3_s37_m1 | reference_infeasible | 1611.8 | 1611.8 | yes | 0.00 |
| optimality_gap_predicted | classical_control to proposed | 11 | grid3x3_s37_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 23 | grid3x3_s37_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 37 | grid3x3_s37_m2 | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 11 | grid3x3_s37_m3 | reference_feasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 23 | grid3x3_s37_m3 | reference_feasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 37 | grid3x3_s37_m3 | reference_feasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 11 | showcase | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 23 | showcase | reference_infeasible | - | - | no | - |
| optimality_gap_predicted | classical_control to proposed | 37 | showcase | reference_infeasible | - | - | no | - |

Table 10.12. Optimality gap from the exact classical control to QAOA on identical predicted costs. This is NOT a saving. Primary reference and predicted costs. Sign: positive = QAOA dearer than the exact route.
<!-- END NUMBERS gap -->

A gap of zero under predicted costs means that QAOA returned a route as cheap as the exact one on the matched missions. It says nothing about the missions where no route was returned, and random strings reach the same result with enough shots (Table 10.C).

## 10.8 Planner scores under predicted costs

<!-- BEGIN SUMMARY versus_random -->
| Planner (predicted costs) | 2 missions with a route: route returned | cheapest route returned | 7 missions without: correctly none |
|---|---:|---:|---:|
| Exact control, predicted costs | 2 of 2 | 2 of 2 | 7 of 7 |
| **QAOA, route A (proposed)** | 6 of 6 | 6 of 6 | 21 of 21 |
| QAOA, route B | 6 of 6 | 5 of 6 | 21 of 21 |
| Random, final-run shots | 3 of 6 | 3 of 6 | 21 of 21 |
| Random, all shots | 6 of 6 | 6 of 6 | 21 of 21 |

Table 10.C. Planner behaviour under predicted costs, counted in runs (one per mission, and per seed where the planner has seeds). A correct 'no route' is automatic: the decoder never accepts a route over budget, so random strings get it too. In the QAOA runs on the missions with a route, 161 of 24576 final shots were valid. Constructed scenarios, not real geographic paths.
<!-- END SUMMARY versus_random -->

<!-- BEGIN NUMBERS planner_feasible -->
| Mission | Configuration | Seed | Status | Optimum | gap_percent_positive_means_dearer_than_exact | Correct |
|---|---:|---:|---:|---:|---:|---:|
| grid3x3_s23_m0 | classical_control | deterministic | route | yes | 0.00 | - |
| grid3x3_s23_m0 | proposed | 11 | route | yes | 0.00 | - |
| grid3x3_s23_m0 | beside_route_b | 11 | route | yes | 0.00 | - |
| grid3x3_s23_m0 | beside_random_final_shots | 11 | no valid sample | no | - | - |
| grid3x3_s23_m0 | beside_random_total_shots | 11 | route | yes | 0.00 | - |
| grid3x3_s23_m0 | proposed | 23 | route | yes | 0.00 | - |
| grid3x3_s23_m0 | beside_route_b | 23 | route | yes | 0.00 | - |
| grid3x3_s23_m0 | beside_random_final_shots | 23 | route | yes | 0.00 | - |
| grid3x3_s23_m0 | beside_random_total_shots | 23 | route | yes | 0.00 | - |
| grid3x3_s23_m0 | proposed | 37 | route | yes | 0.00 | - |
| grid3x3_s23_m0 | beside_route_b | 37 | route | yes | 0.00 | - |
| grid3x3_s23_m0 | beside_random_final_shots | 37 | no valid sample | no | - | - |
| grid3x3_s23_m0 | beside_random_total_shots | 37 | route | yes | 0.00 | - |
| grid3x3_s37_m1 | classical_control | deterministic | route | yes | 0.00 | - |
| grid3x3_s37_m1 | proposed | 11 | route | yes | 0.00 | - |
| grid3x3_s37_m1 | beside_route_b | 11 | route | no | 0.40 | - |
| grid3x3_s37_m1 | beside_random_final_shots | 11 | no valid sample | no | - | - |
| grid3x3_s37_m1 | beside_random_total_shots | 11 | route | yes | 0.00 | - |
| grid3x3_s37_m1 | proposed | 23 | route | yes | 0.00 | - |
| grid3x3_s37_m1 | beside_route_b | 23 | route | yes | 0.00 | - |
| grid3x3_s37_m1 | beside_random_final_shots | 23 | route | yes | 0.00 | - |
| grid3x3_s37_m1 | beside_random_total_shots | 23 | route | yes | 0.00 | - |
| grid3x3_s37_m1 | proposed | 37 | route | yes | 0.00 | - |
| grid3x3_s37_m1 | beside_route_b | 37 | route | yes | 0.00 | - |
| grid3x3_s37_m1 | beside_random_final_shots | 37 | route | yes | 0.00 | - |
| grid3x3_s37_m1 | beside_random_total_shots | 37 | route | yes | 0.00 | - |

Table 10.13. Planner scores on missions feasible under PREDICTED costs. Sign of the gap: positive = dearer than the exact route.
<!-- END NUMBERS planner_feasible -->

<!-- BEGIN NUMBERS planner_infeasible -->
| Mission | Configuration | Seed | Status | Optimum | gap_percent_positive_means_dearer_than_exact | Correct |
|---|---:|---:|---:|---:|---:|---:|
| grid3x3_s23_m1 | classical_control | deterministic | no feasible route | - | - | yes |
| grid3x3_s23_m1 | proposed | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | beside_route_b | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | beside_random_final_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | beside_random_total_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | proposed | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | beside_route_b | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | beside_random_final_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | beside_random_total_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | proposed | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | beside_route_b | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | beside_random_final_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m1 | beside_random_total_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | classical_control | deterministic | no feasible route | - | - | yes |
| grid3x3_s23_m2 | proposed | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | beside_route_b | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | beside_random_final_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | beside_random_total_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | proposed | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | beside_route_b | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | beside_random_final_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | beside_random_total_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | proposed | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | beside_route_b | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | beside_random_final_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m2 | beside_random_total_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | classical_control | deterministic | no feasible route | - | - | yes |
| grid3x3_s23_m3 | proposed | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | beside_route_b | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | beside_random_final_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | beside_random_total_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | proposed | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | beside_route_b | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | beside_random_final_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | beside_random_total_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | proposed | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | beside_route_b | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | beside_random_final_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s23_m3 | beside_random_total_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | classical_control | deterministic | no feasible route | - | - | yes |
| grid3x3_s37_m0 | proposed | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | beside_route_b | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | beside_random_final_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | beside_random_total_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | proposed | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | beside_route_b | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | beside_random_final_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | beside_random_total_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | proposed | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | beside_route_b | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | beside_random_final_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m0 | beside_random_total_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | classical_control | deterministic | no feasible route | - | - | yes |
| grid3x3_s37_m2 | proposed | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | beside_route_b | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | beside_random_final_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | beside_random_total_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | proposed | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | beside_route_b | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | beside_random_final_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | beside_random_total_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | proposed | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | beside_route_b | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | beside_random_final_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m2 | beside_random_total_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | classical_control | deterministic | no feasible route | - | - | yes |
| grid3x3_s37_m3 | proposed | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | beside_route_b | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | beside_random_final_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | beside_random_total_shots | 11 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | proposed | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | beside_route_b | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | beside_random_final_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | beside_random_total_shots | 23 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | proposed | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | beside_route_b | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | beside_random_final_shots | 37 | no feasible route | - | - | yes |
| grid3x3_s37_m3 | beside_random_total_shots | 37 | no feasible route | - | - | yes |
| showcase | classical_control | deterministic | no feasible route | - | - | yes |
| showcase | proposed | 11 | no feasible route | - | - | yes |
| showcase | beside_route_b | 11 | no feasible route | - | - | yes |
| showcase | beside_random_final_shots | 11 | no feasible route | - | - | yes |
| showcase | beside_random_total_shots | 11 | no feasible route | - | - | yes |
| showcase | proposed | 23 | no feasible route | - | - | yes |
| showcase | beside_route_b | 23 | no feasible route | - | - | yes |
| showcase | beside_random_final_shots | 23 | no feasible route | - | - | yes |
| showcase | beside_random_total_shots | 23 | no feasible route | - | - | yes |
| showcase | proposed | 37 | no feasible route | - | - | yes |
| showcase | beside_route_b | 37 | no feasible route | - | - | yes |
| showcase | beside_random_final_shots | 37 | no feasible route | - | - | yes |
| showcase | beside_random_total_shots | 37 | no feasible route | - | - | yes |

Table 10.14. Planner scores on missions infeasible under PREDICTED costs. Correct means that no route was returned, which is automatic for a decoder-checked planner.
<!-- END NUMBERS planner_infeasible -->

## 10.9 Prediction errors

<!-- BEGIN SUMMARY errors -->
| Segments | Terrain | n | MAE mean | MAE distance | MAE forest_td | RMSE mean | RMSE distance | RMSE forest_td |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all | all terrains | 174 | 41.87 | 41.00 | 24.55 ± 0.10 | 60.69 | 55.84 | 37.42 ± 0.13 |
| all | ASPHALT | 33 | 38.78 | 36.73 | 24.30 ± 0.17 | 54.86 | 49.57 | 29.60 ± 0.07 |
| all | FLOORING | 51 | 22.79 | 21.60 | 11.69 ± 0.06 | 28.30 | 26.80 | 18.67 ± 0.15 |
| all | ICE | 33 | 16.41 | 22.65 | 5.31 ± 0.10 | 17.54 | 23.34 | 6.63 ± 0.12 |
| all | SANDY_LOAM | 13 | 149.01 | 128.35 | 67.80 ± 0.89 | 154.48 | 133.51 | 71.74 ± 0.87 |
| all | SNOW | 44 | 53.76 | 54.63 | 41.31 ± 0.28 | 64.00 | 63.08 | 54.06 ± 0.28 |
| moving | all terrains | 147 | 29.52 | 30.80 | 16.19 ± 0.07 | 38.81 | 39.07 | 23.57 ± 0.07 |
| moving | ASPHALT | 31 | 34.49 | 33.72 | 24.46 ± 0.18 | 49.57 | 46.22 | 29.84 ± 0.09 |
| moving | FLOORING | 50 | 21.13 | 20.30 | 11.58 ± 0.08 | 24.35 | 24.12 | 18.70 ± 0.17 |
| moving | ICE | 33 | 16.41 | 22.65 | 5.31 ± 0.10 | 17.54 | 23.34 | 6.63 ± 0.12 |
| moving | SANDY_LOAM | 1 | 17.07 | 11.34 | 4.10 ± 0.49 | 17.07 | 11.34 | 4.10 ± 0.49 |
| moving | SNOW | 32 | 51.75 | 53.41 | 26.99 ± 0.17 | 57.33 | 58.88 | 33.13 ± 0.15 |

Table 10.D. Errors on TEST segments in presumed A·s per 10 s segment. `all` is the official set, `moving` is shown beside it. `forest_td`: mean ± sample std over seeds 11, 23, 37; the two baselines do not depend on the seed.
<!-- END SUMMARY errors -->

<!-- BEGIN NUMBERS errors -->
| Model | Segments | Terrain | n | MAE A·s | RMSE A·s |
|---|---:|---:|---:|---:|---:|
| mean | all | ALL | 174 | 41.874 ± 0.000 | 60.685 ± 0.000 |
| mean | moving | ALL | 147 | 29.525 ± 0.000 | 38.812 ± 0.000 |
| distance | all | ALL | 174 | 40.997 ± 0.000 | 55.837 ± 0.000 |
| distance | moving | ALL | 147 | 30.805 ± 0.000 | 39.068 ± 0.000 |
| forest_td | all | ALL | 174 | 24.553 ± 0.099 | 37.420 ± 0.125 |
| forest_td | moving | ALL | 147 | 16.190 ± 0.072 | 23.572 ± 0.071 |

Table 10.15. TEST segment errors over all terrains, mean and sample std over seeds. `all` is the official set; `moving` is shown beside it.

| Model | Segments | Seed | n | MAE A·s | RMSE A·s |
|---|---:|---:|---:|---:|---:|
| mean | all | 11 | 174 | 41.874 | 60.685 |
| mean | moving | 11 | 147 | 29.525 | 38.812 |
| mean | all | 23 | 174 | 41.874 | 60.685 |
| mean | moving | 23 | 147 | 29.525 | 38.812 |
| mean | all | 37 | 174 | 41.874 | 60.685 |
| mean | moving | 37 | 147 | 29.525 | 38.812 |
| distance | all | 11 | 174 | 40.997 | 55.837 |
| distance | moving | 11 | 147 | 30.805 | 39.068 |
| distance | all | 23 | 174 | 40.997 | 55.837 |
| distance | moving | 23 | 147 | 30.805 | 39.068 |
| distance | all | 37 | 174 | 40.997 | 55.837 |
| distance | moving | 37 | 147 | 30.805 | 39.068 |
| forest_td | all | 11 | 174 | 24.639 | 37.552 |
| forest_td | moving | 11 | 147 | 16.197 | 23.530 |
| forest_td | all | 23 | 174 | 24.575 | 37.405 |
| forest_td | moving | 23 | 147 | 16.259 | 23.654 |
| forest_td | all | 37 | 174 | 24.444 | 37.303 |
| forest_td | moving | 37 | 147 | 16.115 | 23.532 |

Table 10.16. The same errors, seed by seed.
<!-- END NUMBERS errors -->

<!-- BEGIN NUMBERS errors_terrain -->
| Model | Segments | Terrain | n | MAE A·s | RMSE A·s |
|---|---:|---:|---:|---:|---:|
| mean | all | ASPHALT | 33 | 38.782 ± 0.000 | 54.856 ± 0.000 |
| mean | all | FLOORING | 51 | 22.789 ± 0.000 | 28.297 ± 0.000 |
| mean | all | ICE | 33 | 16.407 ± 0.000 | 17.539 ± 0.000 |
| mean | all | SANDY_LOAM | 13 | 149.007 ± 0.000 | 154.484 ± 0.000 |
| mean | all | SNOW | 44 | 53.760 ± 0.000 | 64.005 ± 0.000 |
| mean | moving | ASPHALT | 31 | 34.492 ± 0.000 | 49.572 ± 0.000 |
| mean | moving | FLOORING | 50 | 21.130 ± 0.000 | 24.353 ± 0.000 |
| mean | moving | ICE | 33 | 16.407 ± 0.000 | 17.539 ± 0.000 |
| mean | moving | SANDY_LOAM | 1 | 17.075 ± 0.000 | 17.075 ± 0.000 |
| mean | moving | SNOW | 32 | 51.748 ± 0.000 | 57.325 ± 0.000 |
| distance | all | ASPHALT | 33 | 36.732 ± 0.000 | 49.569 ± 0.000 |
| distance | all | FLOORING | 51 | 21.604 ± 0.000 | 26.801 ± 0.000 |
| distance | all | ICE | 33 | 22.645 ± 0.000 | 23.341 ± 0.000 |
| distance | all | SANDY_LOAM | 13 | 128.346 ± 0.000 | 133.512 ± 0.000 |
| distance | all | SNOW | 44 | 54.630 ± 0.000 | 63.077 ± 0.000 |
| distance | moving | ASPHALT | 31 | 33.723 ± 0.000 | 46.220 ± 0.000 |
| distance | moving | FLOORING | 50 | 20.300 ± 0.000 | 24.124 ± 0.000 |
| distance | moving | ICE | 33 | 22.645 ± 0.000 | 23.341 ± 0.000 |
| distance | moving | SANDY_LOAM | 1 | 11.344 ± 0.000 | 11.344 ± 0.000 |
| distance | moving | SNOW | 32 | 53.414 ± 0.000 | 58.879 ± 0.000 |
| forest_td | all | ASPHALT | 33 | 24.304 ± 0.165 | 29.601 ± 0.074 |
| forest_td | all | FLOORING | 51 | 11.687 ± 0.062 | 18.670 ± 0.154 |
| forest_td | all | ICE | 33 | 5.307 ± 0.096 | 6.629 ± 0.125 |
| forest_td | all | SANDY_LOAM | 13 | 67.797 ± 0.893 | 71.738 ± 0.874 |
| forest_td | all | SNOW | 44 | 41.309 ± 0.275 | 54.060 ± 0.284 |
| forest_td | moving | ASPHALT | 31 | 24.461 ± 0.176 | 29.841 ± 0.087 |
| forest_td | moving | FLOORING | 50 | 11.577 ± 0.080 | 18.697 ± 0.169 |
| forest_td | moving | ICE | 33 | 5.307 ± 0.096 | 6.629 ± 0.125 |
| forest_td | moving | SANDY_LOAM | 1 | 4.103 ± 0.491 | 4.103 ± 0.491 |
| forest_td | moving | SNOW | 32 | 26.988 ± 0.173 | 33.131 ± 0.149 |

Table 10.17. TEST segment errors per terrain.
<!-- END NUMBERS errors_terrain -->

![Predicted against measured charge, test segments](../figures/pred_vs_ref_segments_test.svg)

Figure 10.1. Predicted (forest_td) against measured charge of every TEST segment.

![Predicted against reference route cost, test missions](../figures/pred_vs_ref_routes_test.svg)

Figure 10.2. Predicted against reference route cost, test missions (constructed scenarios).

## 10.10 Quantum resources and times

<!-- BEGIN SUMMARY circuit -->
| Quantity | Value |
|---|---:|
| QAOA runs (9 missions x 3 seeds) | 27 |
| Qubits | 12 to 13 |
| QAOA repetitions | 2 |
| Transpiled circuit depth | 73 to 100 |
| Two-qubit gates | 92 to 128 |
| Optimizer evaluations per run | 36 to 67 |
| Shots per circuit execution | 4096 |
| Shots per run, all executions | 151552 to 278528 |
| QAOA run time s: mean; range; total | 12.6; 8.1 to 17.8; 340 |
| Exact classical planning time s: mean | 0.00017 |

Table 10.E. Circuit cost and time of the test runs, noiseless statevector simulation (Qiskit StatevectorSampler), on Intel(R) Core(TM) i3-7020U CPU @ 2.30GHz with 7.7 GB memory. Times differ between runs. Per mission: Table 7.3; per run: Table 10.18.
<!-- END SUMMARY circuit -->

<!-- BEGIN NUMBERS qaoa -->
| Mission | Seed | Qubits | Depth | Two-qubit gates | Optimizer evaluations | Circuit executions | Shots each | Valid final shots | Shots on the predicted optimum | Run time s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| grid3x3_s23_m0 | 11 | 13 | 85 | 104 | 41 | 42 | 4096 | 22 of 4096 | 22 | 11.6 |
| grid3x3_s23_m0 | 23 | 13 | 85 | 104 | 52 | 53 | 4096 | 31 of 4096 | 31 | 14.2 |
| grid3x3_s23_m0 | 37 | 13 | 85 | 104 | 67 | 68 | 4096 | 79 of 4096 | 79 | 16.6 |
| grid3x3_s23_m1 | 11 | 13 | 76 | 104 | 36 | 37 | 4096 | 0 of 4096 | - | 10.3 |
| grid3x3_s23_m1 | 23 | 13 | 76 | 104 | 58 | 59 | 4096 | 0 of 4096 | - | 14.8 |
| grid3x3_s23_m1 | 37 | 13 | 76 | 104 | 62 | 63 | 4096 | 0 of 4096 | - | 15.2 |
| grid3x3_s23_m2 | 11 | 13 | 82 | 108 | 40 | 41 | 4096 | 0 of 4096 | - | 11.1 |
| grid3x3_s23_m2 | 23 | 13 | 82 | 108 | 55 | 56 | 4096 | 0 of 4096 | - | 13.5 |
| grid3x3_s23_m2 | 37 | 13 | 82 | 108 | 42 | 43 | 4096 | 0 of 4096 | - | 11.4 |
| grid3x3_s23_m3 | 11 | 13 | 82 | 108 | 39 | 40 | 4096 | 0 of 4096 | - | 11.1 |
| grid3x3_s23_m3 | 23 | 13 | 82 | 108 | 43 | 44 | 4096 | 0 of 4096 | - | 13.4 |
| grid3x3_s23_m3 | 37 | 13 | 82 | 108 | 65 | 66 | 4096 | 0 of 4096 | - | 17.8 |
| grid3x3_s37_m0 | 11 | 13 | 76 | 104 | 42 | 43 | 4096 | 0 of 4096 | - | 11.5 |
| grid3x3_s37_m0 | 23 | 13 | 76 | 104 | 52 | 53 | 4096 | 0 of 4096 | - | 12.3 |
| grid3x3_s37_m0 | 37 | 13 | 76 | 104 | 47 | 48 | 4096 | 0 of 4096 | - | 13.1 |
| grid3x3_s37_m1 | 11 | 13 | 100 | 128 | 48 | 49 | 4096 | 23 of 4096 | 11 | 13.9 |
| grid3x3_s37_m1 | 23 | 13 | 100 | 128 | 50 | 51 | 4096 | 2 of 4096 | 2 | 14.9 |
| grid3x3_s37_m1 | 37 | 13 | 100 | 128 | 37 | 38 | 4096 | 4 of 4096 | 3 | 12.3 |
| grid3x3_s37_m2 | 11 | 13 | 73 | 92 | 38 | 39 | 4096 | 0 of 4096 | - | 10.3 |
| grid3x3_s37_m2 | 23 | 13 | 73 | 92 | 62 | 63 | 4096 | 0 of 4096 | - | 14.9 |
| grid3x3_s37_m2 | 37 | 13 | 73 | 92 | 52 | 53 | 4096 | 0 of 4096 | - | 13.0 |
| grid3x3_s37_m3 | 11 | 13 | 91 | 112 | 37 | 38 | 4096 | 0 of 4096 | - | 10.1 |
| grid3x3_s37_m3 | 23 | 13 | 91 | 112 | 45 | 46 | 4096 | 0 of 4096 | - | 10.8 |
| grid3x3_s37_m3 | 37 | 13 | 91 | 112 | 58 | 59 | 4096 | 0 of 4096 | - | 14.9 |
| showcase | 11 | 12 | 91 | 104 | 43 | 44 | 4096 | 0 of 4096 | - | 8.3 |
| showcase | 23 | 12 | 91 | 104 | 62 | 63 | 4096 | 0 of 4096 | - | 10.6 |
| showcase | 37 | 12 | 91 | 104 | 42 | 43 | 4096 | 0 of 4096 | - | 8.1 |

Table 10.18. The 27 QAOA runs on a noiseless simulator. Run time: mean 12.6 s, min 8.1 s, max 17.8 s, total 340 s, on Intel(R) Core(TM) i3-7020U CPU @ 2.30GHz with 7.7 GB memory. Times differ between runs.
<!-- END NUMBERS qaoa -->

<!-- BEGIN NUMBERS timing -->
| Configuration | Runs | Mean planning s | Max s |
|---|---:|---:|---:|
| simple_reference | 9 | 0.0002022 | 0.0002872 |
| classical_control | 9 | 0.0001747 | 0.0002295 |
| proposed | 27 | 12.59 | 17.77 |

Table 10.19. Planning time per mission and run.

| Model | Fits | Mean training s | Max s |
|---|---:|---:|---:|
| mean | 3 | 0.01038 | 0.02955 |
| distance | 3 | 0.005582 | 0.006371 |
| forest_td | 3 | 1.168 | 1.19 |

Table 10.20. Training time of the predictors (once per seed).
<!-- END NUMBERS timing -->

## 10.11 Dependence on the sandy loam reference

<!-- BEGIN SUMMARY sandy -->
The primary sandy loam reference rate rests on **1 test segment from 1 recording** and is flagged WEAK. It enters the status of 9 of 9 missions (they have a sandy loam edge that may be used), and 26 of 26 returned routes (all planners and seeds) use a sandy loam edge. No reference optimum uses one. Both sensitivities use the same single segment, so they do not check it.
<!-- END SUMMARY sandy -->

<!-- BEGIN NUMBERS sandy -->
The primary sandy loam reference rests on 1 segment(s) from 1 recording(s).

- Mission status and C_opt computed with it (an allowed edge is sandy loam), 9: grid3x3_s23_m0, grid3x3_s23_m1, grid3x3_s23_m2, grid3x3_s23_m3, grid3x3_s37_m0, grid3x3_s37_m1, grid3x3_s37_m2, grid3x3_s37_m3, showcase.
- Reference optimum uses a sandy loam edge, 0: none.
- Returned routes that use a sandy loam edge, 26: grid3x3_s23_m0 (classical_control, seed deterministic), grid3x3_s23_m0 (proposed, seed 11), grid3x3_s23_m0 (beside_route_b, seed 11), grid3x3_s23_m0 (beside_random_total_shots, seed 11), grid3x3_s23_m0 (proposed, seed 23), grid3x3_s23_m0 (beside_route_b, seed 23), grid3x3_s23_m0 (beside_random_final_shots, seed 23), grid3x3_s23_m0 (beside_random_total_shots, seed 23), grid3x3_s23_m0 (proposed, seed 37), grid3x3_s23_m0 (beside_route_b, seed 37), grid3x3_s23_m0 (beside_random_total_shots, seed 37), grid3x3_s23_m3 (simple_reference, seed deterministic), grid3x3_s37_m1 (simple_reference, seed deterministic), grid3x3_s37_m1 (classical_control, seed deterministic), grid3x3_s37_m1 (proposed, seed 11), grid3x3_s37_m1 (beside_route_b, seed 11), grid3x3_s37_m1 (beside_random_total_shots, seed 11), grid3x3_s37_m1 (proposed, seed 23), grid3x3_s37_m1 (beside_route_b, seed 23), grid3x3_s37_m1 (beside_random_final_shots, seed 23), grid3x3_s37_m1 (beside_random_total_shots, seed 23), grid3x3_s37_m1 (proposed, seed 37), grid3x3_s37_m1 (beside_route_b, seed 37), grid3x3_s37_m1 (beside_random_final_shots, seed 37), grid3x3_s37_m1 (beside_random_total_shots, seed 37), showcase (simple_reference, seed deterministic).
<!-- END NUMBERS sandy -->
