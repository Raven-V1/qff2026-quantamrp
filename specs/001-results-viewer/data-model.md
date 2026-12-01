# Data Model: Results viewer for QuantaMRP

Every entity is read from committed files; nothing is computed except formatting (rounding for
display) and grouping. Paths are relative to the repository root. All results files are pinned
to commit `f457919`.

Test missions (9): `grid3x3_s23_m0` to `m3`, `grid3x3_s37_m0` to `m3`, `showcase`.
Worked example (validation, shown apart): `grid3x3_s11_m1`.

## Mission

| Field | Source | Notes |
|---|---|---|
| id | `results/test/missions.csv` `mission` | |
| set | `mission_set` | `test` or `validation` (worked example) |
| usable_budget_As, time_limit_s | same file | same for every reference |
| status per reference | `mission_status` for `primary`, `median_band`, `median_all_moving` | `reference_feasible`, `reference_infeasible`, `not_scorable` |
| optimum route and cost per reference | `optimum_route`, `optimum_cost_As` | empty when no route fits: shown as "no route within budget" |
| weak / missing terrains | `weak_terrains`, `missing_terrains` | shown as WEAK marks |
| graph | `results/scenarios/<id>.graphml` | nodes (id, x, y, role, label), edges (from, to, terrain, length_m, blocked) |
| scenario note | GraphML `g_note` | MUST equal "Constructed scenario, not a real geographic path" |
| identity (display name, route phrase, description) | derived from the GraphML (roles, x/y, labels, edges); showcase title and story from `site_src/text/mission_stories.json`, copied from `configs/scenarios/showcase.yaml` | see research.md R11 |

Validation: exactly 9 test missions; every mission has a GraphML file and all three references.

## Configuration

Fixed list, display names in brackets:

| Key in files | Display name | Seeds |
|---|---|---|
| `simple_reference` | Distance-based reference | deterministic |
| `classical_control` | Exact classical solver (predicted costs) | deterministic |
| `proposed` | QAOA planner, route A (the answer) | 11, 23, 37 |
| `beside_route_b` | QAOA route B (reported beside) | 11, 23, 37 |
| `beside_random_total_shots` | Random control, same total shots | 11, 23, 37 |
| `beside_random_final_shots` | Random control, final-run shots | 11, 23, 37 |

## Route result

One row of `results/test/judged_routes.csv` per (reference, mission, configuration, seed).

| Field | Column | Display rule |
|---|---|---|
| status | `status` | `route` or `no feasible route` (shown as "No feasible route returned") |
| node sequence | `node_sequence` | arrows between nodes, e.g. D → A → B |
| planner cost | `predicted_cost_As` | 1 decimal, unit "A·s (charge proxy)"; this is the planner's own cost, with its basis from `cost_label` (approved 2026-12-01) |
| cost basis | `cost_label` | `distance` shown as "distance-based rate"; `predicted (forest_td@42b8583)` as "forest_td prediction, 42b8583" |
| forest_td prediction | `cost_forest_td_As` | 1 decimal; exported as `forest_td_cost_As` |
| reference cost | `reference_cost_As` | 1 decimal; empty means "not defined" |
| distance, duration | `distance_m`, `duration_s` | 1 decimal |
| valid under planner costs | `valid_planner` | Yes / No |
| valid under reference | `valid_reference` | Yes / No, with violations |
| violations | `violations` | names kept as in the file, e.g. `over_budget_reference` |
| weak terrains used | `weak_terrains_on_route` | WEAK mark |

Rule: an empty numeric field is never shown as 0; it is "not defined" with the reason from the
mission status or the route status.

## Reference

`results/test/reference_rates.csv`: reference, terrain, segments, recordings, rate_As_per_m,
available, weak. Primary is the default view; median_band and median_all_moving are shown as
sensitivities on each mission page.

## Score

- R: `results/test/score_R.csv` (reference, rule, configuration, seed, R, M, missions, feasible,
  infeasible, not_scorable, std). Empty R means not defined.
- Savings: `results/test/savings_summary.csv`; headline n (column `matched`) is 0, so savings are
  "not defined (no matched missions)".
- Optimality gap: `results/test/optimality_gap_summary.csv` (positive means QAOA dearer; the sign
  is stated next to every value).

## QAOA run

One folder `results/test/runs/<mission>_seed<seed>/` (27 runs).

| Field | Source |
|---|---|
| qubits, reps, depth, two_qubit_gates, optimizer, optimizer_evaluations, shots_per_execution | `summary.json` `resources` |
| route, cost, mission_valid, gap vs exact, repair | `summary.json` `qaoa` |
| shots, valid_shots, distinct_bit_strings, shots_on_exact_optimum, violation counts | `summary.json` `samples` |
| route A / route B / optimum rank / cost preference | `metrics.json` `qaoa` |
| random controls | `metrics.json` `random_control` (labelled "Control baseline, uniform random bit strings, not data") |
| planning time | `results/test/planning_times.csv` (CPU name not shown beyond "laptop, 4 logical cores") |
| circuit | `circuit.qasm`, copied to `site/circuits/` |

## Prediction error row

`results/test/prediction_errors_summary.csv`: model (`mean`, `distance`, `forest_td`), subset
(`all`, `moving`), terrain (`ALL` and five terrains), n, seeds, MAE_mean, MAE_std, RMSE_mean,
RMSE_std. Displayed with 2 decimals. Sandy loam is WEAK in every reference
(`reference_rates.csv` `weak`).

## Figures

`results/test/pred_vs_ref_segments_test.svg`, `results/test/pred_vs_ref_routes_test.svg`, copied
unchanged; captions state "TEST segments" and that costs are a charge proxy.

## Exported JSON (site/data)

Shape defined in `contracts/mission-data.schema.json`. Every exported value keeps the full
precision of its source; rounding happens only in HTML. Each value carries its source file path
so `check_site.py` can trace it.
