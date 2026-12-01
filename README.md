# QuantaMRP: Rover Energy (Qiskit Fall Fest 2026, Challenge 1)

**Team:** QuantaMRP. **Challenge:** 1, Rover Energy. **Project title:** QuantaMRP: Challenge 1, Rover Energy. **Repository:** https://github.com/Raven-V1/qff2026-quantamrp

Terrain traversal-cost prediction from the BorealTC robot dataset, connected to a Qiskit QAOA route optimizer, compared with classical references on identical missions. The organizers confirmed on Nov 27, 2026 that there is no common benchmark package, so the route scenarios and the cost proxy are our own design, documented. The route graphs are constructed scenarios, not real geographic paths.

> Status (Dec 1, 2026): code, results and report are complete and frozen. The hackathon deadline (Mon Nov 30, 2026, 8:00 AM CST) passed without a submission; the project is finished as a portfolio piece. Results viewer: https://quantamrp.pages.dev. Open item: the video (marked TODO).

## Team

| Member | Contribution |
|---|---|
| Carlos Erick Velazquez Villaseñor | Only team member: decisions, approval of the evaluator before scoring, review of results. Code, scripts, tests and report drafts were mostly written with AI assistance (see Attribution) |

## Quick start (clean environment)

Linux, Python 3.12:

```bash
git clone https://github.com/Raven-V1/qff2026-quantamrp
cd qff2026-quantamrp
bash scripts/setup_mint.sh   # venv, dependencies, BorealTC download, Qiskit smoke test
source .venv/bin/activate
# setup rewrites two tracked files: restore them, then use the recorded versions
git checkout -- requirements-lock.txt manifests/borealtc_commit.txt
git -C data/BorealTC fetch --depth 1 origin $(cat manifests/borealtc_commit.txt)
git -C data/BorealTC checkout $(cat manifests/borealtc_commit.txt)
pip install -r requirements-lock.txt
python scripts/check_repro.py
```

This sequence has not been tried from a new clone on a second machine.

## Software and hardware

- Pipeline environment `.venv`: Python 3.12.16, qiskit 2.6.2, qiskit-aer 0.18.4 (installed, not used by the planner), qiskit-optimization 0.7.0, qiskit-algorithms 0.4.0. All versions: `requirements-lock.txt`.
- Separate PDF environment `.venv-pdf` (pins in `report/requirements-pdf.txt`), so that the pipeline environment is not changed.
- All results were produced on one laptop: Intel Core i3-7020U, 4 logical cores, 7.7 GB memory, Linux. No quantum hardware: noiseless statevector simulation (Qiskit StatevectorSampler).

## Repository layout

| Path | Contents |
|---|---|
| `src/` | Pipeline code (data, predictor, QUBO/QAOA planner, classical controls, evaluation) |
| `scripts/` | One command per pipeline step, the report scripts and the PDF build |
| `configs/` | Configurations and seeds; `configs/scenarios/` holds one YAML file per constructed route scenario |
| `tests/` | Unit tests (tiny hand-checkable graphs, never used for results) |
| `manifests/` | Dataset commit, split assignments, hashes |
| `results/` | Metrics tables, routes, predictions, QAOA runs with their circuits; `results/test/` holds the test results |
| `evidence/` | Logs and run records |
| `report/` | Report sections, figures, `appendix_tables.md` |
| `docs/` | Quotes of the official challenge definitions |

There are no notebooks: the worked example is section 8 of the report, produced by scripts. No model file is saved: the frozen predictor is `configs/predictor.yaml` (rates per terrain), and the scripts refit the forest from the data.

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
| 0b. Unit tests | `python -m unittest discover tests` | nothing |
| 1. Segments and split | `python scripts/build_segments.py` | `manifests/borealtc_files.csv`, `manifests/split.csv`, `results/dev/segments.csv` |
| 2. Baselines | `python scripts/run_baselines.py` | `results/dev/baselines_val.csv` |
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
| Evaluation on test missions (stage 9) | run by hand, see below | `results/test/`, report sections 5.11, 8 and 10 |

The full console output is saved to `evidence/logs/`. Each step also writes a run record to `evidence/runs/` with the repo commit (and whether it had uncommitted changes), the BorealTC commit, Python and package versions, and SHA-256 hashes of its configs and outputs. Two runs reproduce each other when their output hashes match.

Checked early on Nov 27, 2026: steps 1 and 2 gave byte-identical outputs on a second machine (Python 3.13, newer numpy, pandas and scikit-learn) as on the development laptop (Python 3.12). That was before the split was rebalanced and frozen (`4ab5899`), and no later step has been repeated on another machine.

## Evaluation on the test missions (stage 9, run once)

The definitions are in `configs/evaluator.yaml` (approved before anything was scored) and `docs/challenge_definitions.md`. Without the `--stage9` flag the planning, evaluation and plot scripts refuse test missions and test segments. With it, the git tree must be clean, the routes must be committed before any reference cost is computed, and existing results are never overwritten. In this order:

Each commit is part of the protocol: the next command refuses to run without it.

```bash
# 1. planner-side costs only; no reference cost exists yet
python scripts/check_exhaustive.py --stage9       # QUBO minima on all 2^n bit strings
python scripts/plan_missions.py --stage9          # test missions, three configurations, QAOA seeds 11, 23, 37
python scripts/plan_missions.py --stage9 --missions grid3x3_s11_m1 --out results/test/worked_example
git add results/test evidence/runs && git commit && git push   # save the routes BEFORE any reference cost

# 2. only now: the reference rates from TEST segments
python scripts/evaluate_routes.py --stage9 --rates-only
git add results/test evidence/runs && git commit

# 3. scores, errors, figures and report numbers
python scripts/evaluate_routes.py --stage9
python scripts/evaluate_routes.py --stage9 --routes results/test/worked_example/routes.csv
python scripts/plot_pred_vs_ref.py --stage9       # MAE, RMSE and both figures on test data
python scripts/report_numbers_test.py             # report sections 5.11, 8 and 10
git add results/test report evidence/runs && git commit
```

The worked example is the VALIDATION mission `grid3x3_s11_m1`, scored with the same test reference rates and kept apart from the test results (`results/test/worked_example/`).

To check that everything above, and the 12 frozen validation QAOA runs, can be reproduced, run `python scripts/reproduce_stage9.py --stage9`. It repeats the steps in a throwaway clone and compares the files; it changes nothing here. `scripts/run_all.sh` does not run the stage 9 steps.

## Frozen version

Final version: the commit printed in section 12.4 of the submitted PDF. TODO: tag that commit after the video link is in.

Official seeds: 11, 23, 37.

Planner: frozen at commit `4fba9b0` (Nov 27, 2026), named at the top of `configs/qaoa.yaml`. Settings from before the freeze are kept in `configs/qaoa_pre_freeze.yaml`.

Predictor: `forest_td`, frozen at `42b8583` (`configs/predictor.yaml`). Evaluator and test code: frozen at `c0f3bd1` (`configs/evaluator.yaml`). All frozen commits and file fingerprints (written by `scripts/report_numbers_repro.py`):

<!-- BEGIN REPRO frozen -->
| Commit | What it fixed |
|---|---|
| [`4ab5899`](https://github.com/Raven-V1/qff2026-quantamrp/commit/4ab5899) | Recording-level split (`manifests/split.csv`) |
| [`4fba9b0`](https://github.com/Raven-V1/qff2026-quantamrp/commit/4fba9b0) | QAOA planner and its settings |
| [`42b8583`](https://github.com/Raven-V1/qff2026-quantamrp/commit/42b8583) | Cost predictor `forest_td` |
| [`c36802d`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c36802d) | Evaluator definition approved |
| [`c0f3bd1`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c0f3bd1) | **Freeze** of evaluator, planning, plot and report code |
| [`92ed045`](https://github.com/Raven-V1/qff2026-quantamrp/commit/92ed045) | Test routes (before any reference cost) |
| [`922fcad`](https://github.com/Raven-V1/qff2026-quantamrp/commit/922fcad) | Test reference rates |
| [`f457919`](https://github.com/Raven-V1/qff2026-quantamrp/commit/f457919) | Test scores, errors and figures |
| [`31d5cb8`](https://github.com/Raven-V1/qff2026-quantamrp/commit/31d5cb8) | Evidence: `run_all.sh` and the repetition check |

| File | SHA-256 |
|---|---|
| `configs/seeds.yaml` | `9fb753f43fdfb40d36e462f664b67495bea75bb1b31066cc3b3c1eca70a84a2d` |
| `configs/mission_split.yaml` | `e6cdc0269f192af9c5d546a349745a73d2baa180025065ec9717cda690b8b6c9` |
| `configs/qaoa.yaml` | `f5489b333e67a9c14f00d6ea9b21aad88316179e64d97736cd1b07c1f4c513c8` |
| `configs/predictor.yaml` | `24175485c640f7e2fc26e3b6fb9ab49e18d5e3a83b206d9896c0362fed6775b9` |
| `configs/evaluator.yaml` | `1a48faa8ef91772cee6e28a562eaef9cc6321f3dd31ada1291e592323d38bd58` |
| `configs/data.yaml` | `00934fa5ff8f64e2eb62713bb7ae293c4a12e9aa9e4bfe328c365b62d9764d30` |
| `configs/grids.yaml` | `2b18f877559dccf1fad1b884ca7873965f2be780fdad14ba89d366ff51b457b1` |
| `manifests/split.csv` | `db37301e3b4b29f314bb65c99f09d251d8ec135f474cff24d8e266290464165a` |
| `manifests/borealtc_files.csv` | `06571f2a4ea7dc14cff53d94e6ce861b1a885b6a16baf97af6a60cbf240ea774` |
<!-- END REPRO frozen -->

## Report and video

- Report: `QuantaMRP_Challenge01_report.pdf`. It is not stored in git: build it (below) into `report/build/`; the same file goes into the submission folder.
- Tables left out of the PDF: `report/appendix_tables.md`.
- Video: VIDEO_URL (TODO: a narrated screen recording with a demo of one mission, made with AI assistance; Carlos does not appear on camera, so it does not meet the challenge's on-camera rule. Test that it plays without sign-in).

Report commands (they read saved files only; none of them scores anything again):

```bash
python scripts/report_numbers.py              # section 3
python scripts/report_numbers_predictor.py    # section 5
python scripts/report_numbers_test.py         # sections 5.11, 8 and 10
python scripts/report_numbers_setup.py        # sections 4, 7, 8 and 9
python scripts/report_numbers_summary.py      # summary tables of section 10
python scripts/report_numbers_repro.py        # section 12 and the hash list above (needs .venv-pdf)
python3.12 -m venv .venv-pdf
.venv-pdf/bin/pip install -r report/requirements-pdf.txt
.venv-pdf/bin/python scripts/build_pdf.py     # PDF and report/appendix_tables.md
```

## Known limitations

- Route graphs are constructed scenarios, not real geographic paths. The cost is a charge proxy in presumed units, not energy. No measured battery saving, no Mars data, no quantum advantage is claimed.
- Under the primary reference no returned route is valid, the primary score R is 0.0 for every planner (one mission) and savings are not defined. Random sampling with the same total shots did as well as QAOA under predicted costs.
- Budgets were set from interim rates and kept as given; most missions have no route within budget at the planned speed.
- The sandy loam reference rate rests on 1 test segment; most asphalt reference segments come from one recording; the number of missions is small.
- One laptop, noiseless simulation, 12 to 13 qubits. Details: report section 11.5.

## Results viewer

A static website that shows the frozen test results: a landing page with the headline numbers, each
linked to its source file, the 9 test missions with every planner's route drawn on its constructed
scenario graph, an About page, and the report PDF. It is built from the committed result files only
(spec, plan and tasks in `specs/001-results-viewer/`).

```bash
bash scripts/build_site.sh                       # report PDF, then the site into site/
.venv/bin/python scripts/check_site.py --twice   # every shown value vs its source, two identical builds
python3 -m http.server 8000 --directory site     # look at it on http://localhost:8000
```

Live at **https://quantamrp.pages.dev** (Cloudflare Pages, served from the committed `site/` folder; every push to `main` redeploys it).

## Attribution

- BorealTC dataset: LaRocque et al., "Proprioception Is All You Need: Terrain Classification for Boreal Forests", IROS 2024. Repository MIT license (notice in `THIRD_PARTY_NOTICES.md`); data folder CC0 1.0. No BorealTC code is reused.
- Qiskit, Qiskit Aer, qiskit-optimization, qiskit-algorithms (Apache 2.0) and the other libraries listed with their licenses in report section 12.2.
- AI assistance (allowed by the organizers): Claude (Anthropic), used through Claude Code and claude.ai, wrote most of the code, scripts, tests and report drafts and proposed default parameter values. Carlos made the decisions recorded in the project's Decisions log, approved the pre-registered evaluator before scoring and reviewed the results (report section 12.8).

## License

Original code: MIT (see `LICENSE`). Third-party data and libraries keep their own licenses.
