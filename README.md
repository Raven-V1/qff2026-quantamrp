# QuantaMRP: Rover Energy (Qiskit Fall Fest 2026, Challenge 1)

Terrain traversal-cost prediction from the BorealTC robot dataset, connected to a Qiskit QAOA route optimizer, compared with classical references on identical missions. The organizers confirmed on Nov 27, 2026 that there is no common benchmark package, so the route scenarios and the cost proxy are our own design, documented. The route graphs are constructed scenarios, not real geographic paths.

> Status: work in progress. Sections marked TBD are filled before the submission deadline (Mon Nov 30, 2026, 8:00 AM CST).

## Team

| Member | Contribution |
|---|---|
| Carlos Erick Velazquez Villaseñor | All work (solo team) |

## Quick start (clean environment)

```bash
git clone https://github.com/Raven-V1/qff2026-quantamrp
cd qff2026-quantamrp
bash scripts/setup_mint.sh   # venv, dependencies, BorealTC download, Qiskit smoke test
```

## Repository layout

| Path | Contents |
|---|---|
| `src/` | Pipeline code (data, predictor, QUBO/QAOA planner, classical controls, evaluation) |
| `notebooks/` | Exploration and worked example |
| `configs/` | Configurations and seeds; `configs/scenarios/` holds one YAML file per constructed route scenario |
| `tests/` | Unit tests (tiny hand-checkable graphs, never used for results) |
| `manifests/` | Dataset commit, split assignments, hashes |
| `artifacts/` | Frozen model and fitted preprocessing |
| `results/` | Metrics tables, routes, predictions |
| `evidence/` | Logs, circuit drawings, invalid and repaired outputs |
| `report/solution.pdf` | Solution document |

## Data

BorealTC, https://github.com/norlab-ulaval/BorealTC, branch `python`, folder `data/borealtc` (commit recorded in `manifests/borealtc_commit.txt`). Not stored in this repository. There are no organizer benchmark files.

## Reproduction commands

From the repo root, after `scripts/setup_mint.sh`:

```bash
bash scripts/run_all.sh
```

This runs, in order, stopping at the first failure:

| Step | Command | Writes |
|---|---|---|
| 0. Checks | `python scripts/check_repro.py` | nothing; exits 1 if seeds, pinned versions, BorealTC commit or file hashes differ |
| 1. Segments and split | `python scripts/build_segments.py` | `manifests/borealtc_files.csv`, `manifests/split.csv`, `results/dev/segments.csv` |
| 2. Baselines | `python scripts/run_baselines.py` | `results/dev/baselines_val.csv` |
| 0b. Unit tests | `python -m unittest discover tests` | nothing |
| 3. Scenarios | `python scripts/make_grid_scenarios.py`, `python scripts/validate_scenario.py`, `python scripts/draw_scenario.py` | `configs/scenarios/grid/`, `results/dev/grid_scenarios.csv`, `report/figures/scenario_*.svg` and `.png`, `results/scenarios/*.graphml` |
| 4. Interim edge costs | `python scripts/interim_costs.py` | `results/dev/interim_cost_per_m.csv`, `results/dev/interim_edge_costs.csv` |
| 5. One QAOA run (development, pre-freeze settings) | `python scripts/run_qaoa.py --config configs/qaoa_pre_freeze.yaml` | `results/dev/qaoa/<scenario>_seed<seed>/` (summary, every measured bit string, optimizer history, circuit) |
| 6. Metrics and random control | `python scripts/compare_qaoa_random.py` | `results/dev/qaoa/<run>/metrics.json`, `results/dev/qaoa_vs_random.csv` (scores every saved run against uniform random bit strings; runs no QAOA) |
| Optional: timing probe | `python scripts/qaoa_timing_probe.py` | `results/dev/qaoa_timing_probe.csv` |
| Optional: validation sweep (long) | `python scripts/sweep_qaoa.py` | `results/dev/sweep/`, `results/dev/sweep_runs.csv`, `results/dev/sweep_summary.csv` (18 QAOA settings on the validation missions of `configs/mission_split.yaml` only; resumable; not part of run_all) |
| Optional: exhaustive check | `python scripts/check_exhaustive.py` | `results/dev/frozen_validation/exhaustive_check.json` (all bit strings on the validation missions, with the two-node-loop penalty; runs no QAOA) |
| Optional: frozen planner on validation | `python scripts/run_frozen_validation.py` | `results/dev/frozen_validation/` (12 QAOA runs with the frozen settings in `configs/qaoa.yaml`, validation missions only, with the random control) |
| 7. Final predictor selection (validation only) | `python scripts/select_predictor.py`, `python scripts/predictor_diagnostics.py` | `results/dev/predictor_*.csv` (rule pre-registered in `configs/predictor_selection.yaml`; chosen rates frozen in `configs/predictor.yaml`; diagnostics added after seeing the scores) |
| 8. Predicted edge costs (validation missions) | `python scripts/predicted_costs.py` | `results/dev/predicted_edge_costs.csv`, `results/dev/predicted_routes_validation.csv`, `results/dev/cost_sensitivity_validation.csv` |
| 9. Exhaustive check, predicted costs | `python scripts/check_exhaustive.py --costs predicted` | `results/dev/frozen_validation/exhaustive_check_predicted.json` (runs no QAOA) |
| Optional: report numbers, section 5 | `python scripts/report_numbers_predictor.py` | tables inside `report/sections/05_predictive_model.md` |
| 10. Evaluator pipeline check (validation only) | `python scripts/plan_missions.py`, `python scripts/evaluate_routes.py`, `python scripts/plot_pred_vs_ref.py` | `results/dev/evaluator/reference_dev_validation_*` (distance reference and exact classical control only, no QAOA; reference rates from validation segments, labelled `reference_dev_validation`; a check that the pipeline works, **not a result**) |
| Optional: counts behind the reference definition | `python scripts/count_reference_band.py` | `results/dev/reference_band_counts.csv` (segment counts only, reads no current or charge) |
| Evaluation on test missions (stage 9) | run by hand, see below | `results/test/` (TBD) |

The full console output is saved to `evidence/logs/`. Each step also writes a run record to `evidence/runs/` with the repo commit (and whether it had uncommitted changes), the BorealTC commit, Python and package versions, and SHA-256 hashes of its configs and outputs. Two runs reproduce each other when their output hashes match.

Checked Nov 27, 2026: steps 1 and 2 give byte-identical outputs on a second machine (Python 3.13, newer numpy, pandas and scikit-learn) as on the development laptop (Python 3.12).

## Evaluation on the test missions (stage 9, run once)

The definitions are in `configs/evaluator.yaml` (approved before anything was scored) and `docs/challenge_definitions.md`. Without the `--stage9` flag the planning, evaluation and plot scripts refuse test missions and test segments. With it, the git tree must be clean, the routes must be committed before any reference cost is computed, and existing results are never overwritten. In this order:

```bash
python scripts/plan_missions.py --stage9          # test missions, three configurations, QAOA seeds 11, 23, 37
git add results/test evidence/runs && git commit  # save the routes BEFORE any reference cost
python scripts/evaluate_routes.py --stage9        # test reference rates, scores, tables
python scripts/plot_pred_vs_ref.py --stage9       # MAE, RMSE and both figures on test data
git add results/test evidence/runs && git commit
```

The worked example (validation mission `grid3x3_s11_m1`, scored with the same test reference rates, kept apart from the test results):

```bash
python scripts/plan_missions.py --stage9 --missions grid3x3_s11_m1 --out results/test/worked_example
git add results/test/worked_example evidence/runs && git commit
python scripts/evaluate_routes.py --stage9 --routes results/test/worked_example/routes.csv
```

## Frozen version

Planner: frozen at commit `4fba9b0` (Nov 27, 2026), named at the top of `configs/qaoa.yaml`. Settings from before the freeze are kept in `configs/qaoa_pre_freeze.yaml`.

Predictor, final commit and configuration hashes: TBD.

## Report and video

- Report: `report/solution.pdf` (TBD)
- Video: TBD (link must play without sign-in)

## Known limitations

TBD.

## Attribution

- BorealTC dataset: LaRocque et al., "Proprioception Is All You Need: Terrain Classification for Boreal Forests", IROS 2024. Repository MIT license; data folder CC0 1.0.
- Qiskit, Qiskit Aer, qiskit-optimization, qiskit-algorithms (Apache 2.0).
- AI assistance: Claude (Anthropic) was used for planning, code scaffolding and review; details listed in report section 12.

## License

Original code: MIT (see `LICENSE`). Third-party data and libraries keep their own licenses.
