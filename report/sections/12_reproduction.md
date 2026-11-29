# 12. Reproduction and attribution

> Draft. How to repeat the work, what was repeated, what changed and when, and who and what contributed. Tables between markers are written by `scripts/report_numbers_repro.py`. The route graphs are constructed scenarios, not real geographic paths.

## 12.1 Commands

Repository: <https://github.com/Raven-V1/qff2026-quantamrp>. From a clean clone, on Linux with Python 3.12:

```bash
git clone https://github.com/Raven-V1/qff2026-quantamrp
cd qff2026-quantamrp
bash scripts/setup_mint.sh                  # .venv, packages, BorealTC download, smoke test
source .venv/bin/activate
# setup rewrites two tracked files: restore them, then use the recorded versions
git checkout -- requirements-lock.txt manifests/borealtc_commit.txt
git -C data/BorealTC fetch --depth 1 origin $(cat manifests/borealtc_commit.txt)
git -C data/BorealTC checkout $(cat manifests/borealtc_commit.txt)
pip install -r requirements-lock.txt
python scripts/check_repro.py               # seeds, versions, dataset commit, file hashes
bash scripts/run_all.sh                     # development pipeline; log in evidence/logs/
python scripts/reproduce_stage9.py --stage9 # repeats the test runs in a throwaway clone
python3.12 -m venv .venv-pdf
.venv-pdf/bin/pip install -r report/requirements-pdf.txt
.venv-pdf/bin/python scripts/build_pdf.py   # report/build/QuantaMRP_Challenge01_report.pdf
```

`run_all.sh` does not run the test commands of stage 9, which were run once, by hand, in the order given in the README. `reproduce_stage9.py` repeats them in a separate clone and compares every file; it changes nothing in the repository. `run_all.sh` rewrites three tracked files that hold run times. **This sequence of commands has not been tried from a new clone on a second machine.**

## 12.2 Versions, seeds and data

<!-- BEGIN REPRO versions -->
| Component | Version | Licence it declares |
|---|---:|---|
| Python | 3.12.16 | PSF |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| pandas | 3.1.1 | BSD-3-Clause |
| scikit-learn | 1.9.1 | BSD-3-Clause |
| pyyaml | 6.0.4 | MIT |
| networkx | 3.7 | BSD-3-Clause |
| matplotlib | 3.11.2 | Python Software Foundation License |
| qiskit | 2.6.2 | Apache-2.0 |
| qiskit-aer | 0.18.4 | Apache 2.0 |
| qiskit-optimization | 0.7.0 | Apache-2.0 |
| qiskit-algorithms | 0.4.0 | Apache-2.0 |

Table 12.1. Software of the test planning run (`evidence/runs/20261128T223925Z_plan_missions.json`). Machine: Intel(R) Core(TM) i3-7020U CPU @ 2.30GHz, 4 logical cores, 7.7 GB memory, platform `Linux-7.0.0-43-generic-x86_64-with-glibc2.39`. Python's licence is the Python Software Foundation licence; the others are read from the installed packages.
<!-- END REPRO versions -->

<!-- BEGIN REPRO pdf_tools -->
The PDF is built in a separate environment (`.venv-pdf`, pins in `report/requirements-pdf.txt`): pypandoc_binary 1.17 (MIT), weasyprint 70.0 (BSD License), matplotlib 3.11.2 (Python Software Foundation License). `pypandoc_binary` bundles the program Pandoc, which has its own licence (GPL version 2 or later). These tools are used to build the PDF and are not part of our code.
<!-- END REPRO pdf_tools -->

<!-- BEGIN REPRO dataset -->
- **Official seeds:** 11, 23, 37, for every stochastic component (`configs/seeds.yaml`). Every run is reported.
- **Data:** BorealTC, branch `python`, folder `data/borealtc`, commit `0146dcd9fa08c34a9075a80448ac04c0a947b568`. `manifests/borealtc_files.csv` holds a SHA-256 fingerprint of every file read.
<!-- END REPRO dataset -->

## 12.3 Machine, and what was repeated

- **All results were produced on one laptop** (Table 12.1).
- The test outputs and the frozen validation QAOA runs were repeated in a fresh clone **on the same laptop and environment**; nothing differed except run times and the fields that name a commit or a time (Table 7.4).
- **A second machine was used only for the data steps**, early on November 27: segments, split, file manifest and baseline outputs were byte-identical there (Python 3.13, newer numpy, pandas and scikit-learn). That was **before the split was rebalanced and frozen** (`4ab5899`, 16:27), so the frozen split and the files made from it have not been checked on a second machine. No model selection, quantum run or test step has been repeated on another machine.
- Run times differ between runs and machines.

## 12.4 Frozen versions

<!-- BEGIN REPRO commits -->
| Commit | Time (CST) | What it fixed |
|---|---|---|
| [`4ab5899`](https://github.com/Raven-V1/qff2026-quantamrp/commit/4ab5899) | Nov 27 16:27 | Recording-level split (`manifests/split.csv`) |
| [`4fba9b0`](https://github.com/Raven-V1/qff2026-quantamrp/commit/4fba9b0) | Nov 27 20:21 | QAOA planner and its settings |
| [`42b8583`](https://github.com/Raven-V1/qff2026-quantamrp/commit/42b8583) | Nov 28 01:51 | Cost predictor `forest_td` |
| [`c36802d`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c36802d) | Nov 28 15:16 | Evaluator definition approved |
| [`c0f3bd1`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c0f3bd1) | Nov 28 16:30 | **Freeze** of evaluator, planning, plot and report code |
| [`92ed045`](https://github.com/Raven-V1/qff2026-quantamrp/commit/92ed045) | Nov 28 16:40 | Test routes (before any reference cost) |
| [`922fcad`](https://github.com/Raven-V1/qff2026-quantamrp/commit/922fcad) | Nov 28 16:41 | Test reference rates |
| [`f457919`](https://github.com/Raven-V1/qff2026-quantamrp/commit/f457919) | Nov 28 16:43 | Test scores, errors and figures |
| [`31d5cb8`](https://github.com/Raven-V1/qff2026-quantamrp/commit/31d5cb8) | Nov 28 16:58 | Evidence: `run_all.sh` and the repetition check |

Table 12.2. Frozen versions, in order. The commit this PDF was built from is printed below.
<!-- END REPRO commits -->

This PDF was built from commit REPORT_COMMIT.

<!-- BEGIN REPRO hashes -->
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

Table 12.3. Fingerprints of the configuration and manifest files. Where the test planning run read a file, its run record holds the same value.
<!-- END REPRO hashes -->

## 12.5 Changes made before the freeze

<!-- BEGIN REPRO before_freeze -->
| Commit | Time (CST) | Change made before the freeze |
|---|---|---|
| [`d39e24a`](https://github.com/Raven-V1/qff2026-quantamrp/commit/d39e24a) | Nov 28 16:00 | Savings and optimality gap in separate tables, signs in the headers |
| [`5695f6f`](https://github.com/Raven-V1/qff2026-quantamrp/commit/5695f6f) | Nov 28 16:20 | Cost labels `predicted (forest_td@42b8583)` and `distance` in the test files |
| [`5695f6f`](https://github.com/Raven-V1/qff2026-quantamrp/commit/5695f6f) | Nov 28 16:20 | Exhaustive QUBO check extended to the test missions |
| [`5695f6f`](https://github.com/Raven-V1/qff2026-quantamrp/commit/5695f6f) | Nov 28 16:20 | Reference rates as a separate step that the scoring run must match |
| [`5695f6f`](https://github.com/Raven-V1/qff2026-quantamrp/commit/5695f6f) | Nov 28 16:20 | Every returned route, distance routes too, also costed and checked under `forest_td` |
| [`5695f6f`](https://github.com/Raven-V1/qff2026-quantamrp/commit/5695f6f) | Nov 28 16:20 | Report-number script for the test results and the repetition script |
| - | - | Dress rehearsal in a throwaway clone on validation data relabelled as test (no commit of its own; recorded in the Decisions log, Nov 28, 16:31) |
| [`c0f3bd1`](https://github.com/Raven-V1/qff2026-quantamrp/commit/c0f3bd1) | Nov 28 16:30 | Development tables regenerated with the new columns; this commit is the freeze |
| [`56147ad`](https://github.com/Raven-V1/qff2026-quantamrp/commit/56147ad) | Nov 28 16:30 | Freeze commit hash written into `configs/evaluator.yaml` |

Table 12.4. Changes of the last preparation step, made before any test output existed.
<!-- END REPRO before_freeze -->

**A setting to disclose, not a change:** the moving threshold of 0.5 m (`2358b75`, November 27, 14:14 CST) was set once, without a recorded reason for the number, after an exploratory check on all recordings, test recordings included, and was never changed. Predictions, budgets, routes and both sets of prediction errors depend on it; the primary reference rates do not (full statement in Section 4.2).

## 12.6 Changes after results

**No frozen code, model, configuration or result was changed after any test result was seen**, and nothing was tuned or scored again because of one. The one edit to a frozen file after the freeze commit, the hash block added to `configs/evaluator.yaml` (`56147ad`), was made before the test runs. What changed afterwards is the report, its tooling and the README:

- With the scores (`f457919`): in sections 5 and 6, the sentences that said that no test segment had been read and no test mission checked; the empty test-error part of 5.11, and sections 8 and 10, were filled by the frozen report script.
- Afterwards: sections 4, 7 and 9, the step-by-step part of section 8, sections 11 and 12; statements on how the window, threshold, limit factors and sampler were set (4.2, 4.4, 7.1); long tables moved to `report/appendix_tables.md`, long passages shortened (sections 2, 5, 6 and 7) and section 10 rebuilt around summary tables.
- New scripts that only read saved files: `report_numbers_setup.py`, `report_numbers_summary.py`, `report_numbers_repro.py`, `appendix.py`, `build_pdf.py` and `mathsvg.py`.
- The sentences of Table 12.5, which still described the test runs or the license notice as pending.
- Left as it is, a cosmetic fault: the title of the route figure (Figure 10.2) begins "TEST segments" although it shows routes.

| Section | Sentence before | Sentence now |
|---|---|---|
| 1.2 | Whether this helps on our scenario missions is a question for our experiments. This section does not assume the answer. | Whether this helps on our scenario missions was the question of our experiments (results in Section 10). This section does not assume the answer. |
| 1.4 | How the reference cost of an edge is computed will be fixed before the test run. | How the reference cost of an edge is computed was fixed before the test runs (Section 9.4). |
| 1.8 | Still to be fixed before the test run: 1. How the reference cost of an edge is computed, so that routes can be evaluated. 2. How predicted costs per time window become the final costs per edge. | Two choices were still open when this section was first drafted, and both were fixed before the test runs: the reference cost of an edge (Section 9.4) and the conversion of predicted costs per time window into costs per edge (Section 5.2). The test results are in Section 10. |
| 2, note | Descriptions of pipeline parts that are not yet run are plans. | The test runs and their results are in Section 10. |
| 2.1 | Our current plan uses a classical predictor. Quantum machine learning is optional in this challenge and we do not plan to use it. | We used a classical predictor (Section 5). Quantum machine learning is optional in this challenge and we did not use it. |
| 2.5 | We plan to run the circuits on a simulator, an ordinary program on a laptop that imitates a quantum computer. | We ran the circuits on a simulator, an ordinary program on a laptop that imitates a quantum computer, here without noise (Section 7; test results in Section 10). |
| 2.7 | Our planned selection rule is fixed before any reference cost is looked at: | Our selection rule was fixed before any reference cost was looked at (Section 6.11). (Shortened further with the list that followed it.) |
| 2.7 | 5. If none remains, record the mission as invalid. If we then apply a classical repair, we report validity and cost both before and after it. | If none remains, the mission is recorded as invalid. No classical repair step was applied. |
| 2.8 | 1. How should we show how much the tuned circuit contributes compared with picking strings at random? A random-string comparison with the same number of shots is one option, not yet adopted. | Section 2.8 removed; section 2.7 now says: We therefore compare with uniformly random strings at two shot budgets (Section 6.11; test results in Section 10). |
| 3.6 | No model has been scored on the test group, and from the freeze of the split onwards development code does not load test rows. | No model was scored on the test group before the test runs (Section 10), and from the freeze of the split onwards development code does not load test rows. |
| 6, note | The planner has not yet been run with the frozen predicted costs, and no test result is given here. | The planner was later run with the frozen predicted costs on the test missions; those results are in Section 10, and none are given here. |
| 6.7 | How to handle that must be fixed before testing (open question). | This was settled before the test runs: only a predictor whose rates are positive for every terrain was eligible (Section 5.5), and the code refuses any other rate (Section 5.2). |
| 6.17 | 1. How should negative predicted costs be handled? The current code refuses them. 2. The frozen predictor changed the edge costs, and therefore $A$. The exhaustive check with those costs passes on the validation missions (Table 5.17); its result on the test missions is in Table 10.4. 3. A loop of three or more nodes can still be the minimum on some mission. The decoder records such selections as invalid. The planner is frozen, so such a case would be reported as it is. 4. What causes the bias between equal routes (Section 6.14)? | 1. The frozen predictor changed the edge costs, and therefore $A$. The exhaustive check with those costs passed on the validation missions (Table 5.17) and on the test missions (Table 10.4). 2. A loop of three or more nodes can still be the minimum on some mission. This did not happen at the minimum on any test mission (Table 10.4); the decoder would record such a selection as invalid. 3. What causes the bias between equal routes (Section 6.14)? |
| 3.1 | The MIT copyright and license notice must accompany the submission (to be added when it is packaged). | The MIT copyright and license notice is in `THIRD_PARTY_NOTICES.md`. |

Table 12.5. Sentences brought up to date after the test runs (section, before, after).

## 12.7 Reused code and data

- **Data:** BorealTC, by the BorealTC authors (citation in Section 3.1). The challenge brief cites the repository's MIT license; the data folder states CC0 1.0. We credit both, and the MIT notice is in `THIRD_PARTY_NOTICES.md`. We read the data files; we did not reuse BorealTC's code.
- **Challenge documents:** the brief's formulas and sentences quoted in `docs/challenge_definitions.md` belong to their authors (QubitHUB).
- **Libraries:** Qiskit and the other packages of Table 12.1, used through their public interfaces, under their own licenses.
- **Our code:** MIT license (`LICENSE`, Copyright 2026 Carlos Erick Velazquez Villaseñor, Team QuantaMRP).

## 12.8 AI assistance and contributions

The organizers allow AI assistance (Brandon, Discord, November 27, 2026). The official rules (`RULE.md`) require disclosure of reused code, manual interventions, patches, external tools and AI assistance.

- **Claude (Anthropic), used through Claude Code and claude.ai, wrote most of the code, scripts, tests and report drafts, and proposed default parameter values**, including the window length, the moving threshold, the scenario limit factors and the simulator of Sections 4 and 7.
- **Carlos Erick Velazquez Villaseñor**, the only team member, made the decisions recorded in the project's Decisions log, approved the pre-registered evaluator before anything was scored, and reviewed the results.
- **Manual interventions:** the showcase mission was not generated: its file was designed with Carlos and approved by Carlos (Section 4.4); the test commands of stage 9 were started by hand in a fixed order (Section 12.1). Routes, costs and scores come from the scripts: the test files were reproduced by rerunning them (Table 7.4). No repair step was applied to the quantum output.
- **Patches:** the repository contains no patch to a third-party package.
- **External tools** besides the packages above: git and GitHub; Pandoc and WeasyPrint to build the PDF.
