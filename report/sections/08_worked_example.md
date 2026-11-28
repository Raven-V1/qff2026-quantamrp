# 8. Worked example

> Draft. Mission `grid3x3_s11_m1` is a VALIDATION mission, used during development; it is shown apart from the test results. It was chosen after the validation development tables had been seen. Its reference rates are the stage 9 rates (Table 10.1). The route graph is a constructed scenario, not a real geographic path. Tables are written by `scripts/report_numbers_test.py`.

## 8.1 Reference

<!-- BEGIN NUMBERS worked_reference -->
Mission `grid3x3_s11_m1` (VALIDATION, used during development; not a test result). Status under the primary reference: reference_feasible. Reference optimum: I H E D A, 1056.1 A·s; usable budget 1161.0 A·s.
<!-- END NUMBERS worked_reference -->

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
