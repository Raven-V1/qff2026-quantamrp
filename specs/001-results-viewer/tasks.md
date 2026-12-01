---
description: "Task list for the QuantaMRP results viewer"
---

# Tasks: Results viewer for QuantaMRP

**Input**: Design documents from `specs/001-results-viewer/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: required by constitution principle IV (unit tests on tiny hand-made inputs for every
function that transforms data) and principle III (`check_site.py` for whole-site checks). Test
tasks come before the code they cover.

**Organization**: grouped by user story. Most code lives in one script,
`scripts/build_site.py`, so tasks that edit it are sequential; `[P]` marks tasks on other files.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: user story from spec.md (US1 to US5)

---

## Phase 1: Setup

**Purpose**: folders, design assets and the one-command build

- [X] T001 Create folders `site_src/templates/`, `site_src/css/`, `site_src/js/`, `site_src/text/`, `site_src/fonts/` and a skeleton `scripts/build_site.py` (stdlib only; `main()` with `--out` defaulting to `site`, deletes and recreates the output folder; module docstring explaining that it reads committed results only and never imports `qff`)
- [X] T002 [P] Vendor IBM Plex woff2 files (Sans 300/400/600, Sans Condensed 300, Mono 400; Latin) and `OFL.txt` from npm `@ibm/plex-sans` 2.0.0, `@ibm/plex-sans-condensed` 3.0.0, `@ibm/plex-mono` 2.5.0 into `site_src/fonts/`, with `site_src/fonts/README.md` naming package versions and license (research.md R5)
- [X] T003 [P] Write `site_src/css/belvenar.css`: Belvenar tokens as CSS variables, dark variant, `@font-face` for the vendored fonts, links Blue 40 `#78A9FF`, emphasis Purple 40 `#A56EFF`, Blue 60 / Purple 60 for graphics only, Green 50 / Red 60 for valid / invalid always with text, tables, phone layout without horizontal scrolling (research.md R4; spec SC-007)
- [X] T004 [P] Write `site_src/templates/page.html` base layout (header: QuantaMRP, Belvenar Analytics, navigation; footer: author, the exact line `Built with AI assistance (Claude, Anthropic); see About.`, MIT line, repository link) per contracts/site-structure.md
- [X] T005 Write `scripts/build_site.sh`: set `SOURCE_DATE_EPOCH` from `git log -1 --format=%ct`, run `.venv-pdf/bin/python scripts/build_pdf.py`, then `.venv/bin/python scripts/build_site.py`; stop on the first error; print file count and total size (research.md R2, R3)

---

## Phase 2: Foundational (blocks every story)

**Purpose**: readers, formatting, graph drawing, page writing, manifest and the check script

- [X] T006 [P] Write `tests/test_site_export.py` with tiny hand-made inputs: CSV reading where an empty numeric field becomes `None` and is displayed as "not defined", never 0 (data-model.md Route result.reference_cost_As, Route result.predicted_cost_As); booleans from `True`/`False`; `node_sequence` split into a list (data-model.md Route result.node_sequence); violations split into a list (data-model.md Route result.violations); configuration display names (data-model.md Configuration)
- [X] T007 [P] Write `tests/test_site_svg.py` on a hand-made 3-node graph: the SVG contains the label `Constructed scenario, not a real geographic path`, one line per edge, a terrain legend in text, start and goal labelled, the selected route drawn as a separate highlighted path, and no route drawn when the route is `None` (research.md R6)
- [X] T008 Implement readers in `scripts/build_site.py`: `read_csv_rows`, `to_number`, `to_bool`, `split_sequence`, `read_graphml` returning nodes and edges and rejecting a graph whose note differs from the scenario label (data-model.md Mission.graph, Mission.scenario note), and `source_link(path)` pinned to `f457919` (research.md R7)
- [X] T009 Implement display helpers in `scripts/build_site.py`: `fmt_number(value, decimals)` returning "not defined" for `None`, `fmt_cost` adding `A·s, charge proxy, not energy` where costs are labelled, `CONFIGURATIONS` table with display names and seeds (data-model.md Configuration)
- [X] T010 Implement `draw_graph_svg(graph, route=None)` in `scripts/build_site.py`: node positions from GraphML x/y scaled to a fixed viewBox, terrain shown by line pattern plus legend, blocked edges dashed and labelled, route in Blue 60 with arrowheads (research.md R6)
- [X] T011 Implement page output in `scripts/build_site.py`: `render(template_name, **values)` with `string.Template` and `html.escape`, `write_page`, copying `site_src/css`, `site_src/js`, `site_src/fonts` into `site/assets/` and `site/fonts/`, a `site/_headers` file (cache and basic security headers, no third-party origins), and `site/build-manifest.json` with sorted SHA-256 of every other file and `source_commit: f457919` (contracts/site-structure.md)
- [X] T012 Write `scripts/check_site.py` base checks: every file under 25 MiB; no `/home/`, `C:\Users` or em dash in any site text file; every HTML page has the footer AI line; every repository link points to a path that exists at `f457919` (`git cat-file -e f457919:<path>`); `--twice` builds into two temporary folders and compares manifests (research.md R9; spec FR-015, SC-004, SC-005)

**Checkpoint**: `python -m unittest discover tests` passes (old 132 tests plus the new ones); an empty site with base layout builds and passes `check_site.py`.

---

## Phase 3: User Story 1 - Explore one test mission (Priority: P1) MVP

**Goal**: 9 mission pages with the scenario graph and every planner's result per seed.

**Independent Test**: open any mission page and compare every value with `results/test/routes.csv`, `judged_routes.csv` and `missions.csv`; `check_site.py` does this for all 9.

- [X] T013 [P] [US1] Add tests to `tests/test_site_export.py` for `export_mission` on tiny rows: output matches `contracts/mission-data.schema.json` (required keys, `note`, `source_commit`); a mission with status `reference_infeasible` and empty optimum gets `optimum_route: null` (data-model.md Mission.status per reference, Mission.optimum route and cost per reference); a `no feasible route` row keeps `node_sequence: null` (data-model.md Route result.status)
- [X] T014 [US1] Implement `export_mission(mission_id, mission_set)` in `scripts/build_site.py`, writing `site/data/missions/<id>.json` with full source precision and a `source` path on every block (data-model.md Mission.id, Mission.set, Mission.usable_budget_As, Mission.time_limit_s, Mission.weak / missing terrains, Route result.*)
- [X] T015 [P] [US1] Write `site_src/templates/mission.html`: scenario label above the graph, budget and time limit, primary-reference results table (one row per configuration, columns per data-model.md Route result), one section per seed 11 / 23 / 37 for the QAOA and control rows, sensitivity table for median_band and median_all_moving, links to the three runs on `/qaoa.html#<mission>_seed<n>`
- [X] T016 [P] [US1] Write `site_src/js/seeds.js` (about 60 lines, commented): shows one seed section at a time with three buttons; without JavaScript every seed section stays visible, stacked
- [X] T017 [US1] Render `site/missions/index.html` (9 missions, status under each reference, one-line result per planner) and `site/missions/<id>.html` for the 9 test missions in `scripts/build_site.py`
- [X] T018 [US1] Extend `scripts/check_site.py`: every value in `site/data/missions/*.json` equals its source row; every number printed on a mission page equals the JSON value after the documented rounding; every page with an SVG graph carries the scenario label; no empty numeric cell is printed as 0 (spec SC-001, SC-006)
- [X] T019 [US1] Build with `bash scripts/build_site.sh`, run `check_site.py`, and walk quickstart.md scenarios 1 and 2 in a local server, including a phone-width window and JavaScript turned off

**Checkpoint**: MVP. The 9 mission pages work and pass the checks.

**Implementation notes (MVP, 2026-12-01), for Carlos's review:**

- From /speckit-analyze H1: in `judged_routes.csv`, `predicted_cost_As` is the planner's own cost and
  its basis is `cost_label` (`distance` for the distance-based reference, the forest_td prediction for
  the others). The mission cards therefore show "Planner cost" with its basis, plus a separate
  "forest_td prediction" row from `cost_forest_td_As`. The JSON keeps `cost_label` and
  `forest_td_cost_As` beside the schema fields. data-model.md is not yet updated (needs approval).
- `export_mission(mission_id, results_dir, scenarios_dir, mission_set)` takes the source folders, so
  the worked example (T031) can read `results/test/worked_example/` (analyze U1).
- `check_site.py` also checks HTML pages under 300 KB and the site under 15 MB (analyze G1), internal
  links, inline scripts/styles and third-party resources, and fails with a clear message when commit
  `f457919` is missing from a shallow clone (analyze U2).
- `.gitignore` had `/site` (mkdocs default); removed so the built site can be committed (research R2).
- Navigation and cross-links list only pages that exist in the build (`PAGES` in `build_site.py`);
  links to `/qaoa.html`, the landing page and About appear when those phases are built.
- No-route rows show "Valid: No", as written in the source files (`valid_planner`, `valid_reference`
  are False when no route was returned).

**After the MVP review (2026-12-01)**: Carlos approved the two points above and asked for readable
mission names and the Carbon design (Belvenar logo only). Done as:

- [X] T038 [US1] Readable names: `mission_identity()` and `position_name()` in `scripts/build_site.py`
  (research.md R11; spec FR-018), `site_src/text/mission_stories.json` for the showcase, tests in
  `tests/test_site_export.py`, story check in `scripts/check_site.py`
- [X] T039 [US1] Carbon design: `site_src/css/site.css` (replaces `belvenar.css`), new page, mission and
  missions templates (hero, tiles, status tiles, Carbon tags), Carbon icons in `site_src/icons/`,
  Belvenar logo and favicons in `site_src/brand/`, Plex Sans Bold added, Light and Condensed removed
  (research.md R4, R5, R10; spec FR-017)
- [X] T040 [US1] Rebuild, `check_site.py --twice`, Chrome check at 360, 1056, 1366 and 1920 px

---

## Phase 4: User Story 2 - Understand the headline result (Priority: P2)

**Goal**: a landing page that states the negative result in plain language, with sourced numbers and the PDF.

**Independent Test**: every headline number opens its source file at `f457919`; the required sentences are present.

- [X] T020 [P] [US2] Write `site_src/text/index.html`: plain-language summary for a reader without quantum background, containing verbatim "This is a negative result." and "No quantum advantage is claimed.", the scenario and charge-proxy labels, and slots for the headline numbers
- [X] T021 [P] [US2] Add tests to `tests/test_site_export.py` for `headline_numbers` on tiny rows: R with an empty value shown as "not defined" (data-model.md Score.R); savings with `matched` 0 shown as "not defined (no matched missions)" (data-model.md Score.savings); each number carries its source path
- [X] T022 [US2] Implement `headline_numbers()` in `scripts/build_site.py`: forest_td vs `mean` and `distance` MAE on moving test segments (data-model.md Prediction error row.MAE_mean), R primary per configuration (data-model.md Score.R), headline savings (data-model.md Score.savings), QAOA vs random control with the same total shots on predicted-feasible missions (data-model.md QAOA run.random controls), number of missions with a route within budget under each reference (data-model.md Mission.status per reference)
- [X] T023 [US2] Render `site/index.html`; copy `report/build/QuantaMRP_Challenge01_report.pdf` to `site/report/`; video link appears only when `site_src/video_url.txt` exists and is not empty (research.md R8; spec FR-016)
- [X] T024 [US2] Extend `scripts/check_site.py`: required landing sentences present; each headline number equals its source; the PDF exists and is under 25 MiB; then walk quickstart.md scenario 3

---

**Implementation notes (US2, 2026-12-01):** the landing text lives in `site_src/templates/index.html`
(not `site_src/text/`), with the headline tiles filled by `headline_numbers()`; `check_site.py` recounts
every headline number from the source files. `scripts/build_pdf.py` now reads the video link from
`site_src/video_url.txt` and prints "Video: not yet published" on the title page until it exists,
instead of the literal placeholder `VIDEO_URL` (build script only; no report prose changed). T033 (About
page) was done early because the footer disclosure points to it and the site is about to go public.

---

## Phase 5: User Story 3 - Inspect the prediction errors (Priority: P3)

**Goal**: prediction error table and the two test figures.

**Independent Test**: compare the table with `results/test/prediction_errors_summary.csv`.

- [ ] T025 [P] [US3] Add tests to `tests/test_site_export.py` for `prediction_table` on tiny rows: 2 decimals, mean and std shown together, a terrain marked WEAK when `weak` is `True` in the reference rates (data-model.md Prediction error row.MAE_mean, Prediction error row.MAE_std, Prediction error row.RMSE_mean, Prediction error row.RMSE_std, Reference.weak)
- [ ] T026 [US3] Implement `prediction_table()` and render `site/prediction.html`; copy `results/test/pred_vs_ref_segments_test.svg` and `pred_vs_ref_routes_test.svg` to `site/figures/` with captions stating TEST segments and the charge-proxy label (data-model.md Figures)
- [ ] T027 [US3] Extend `scripts/check_site.py` to compare every prediction cell with its source row; walk quickstart.md scenario 4

---

## Phase 6: User Story 4 - Inspect a QAOA run (Priority: P4)

**Goal**: one table of the 27 runs with anchors, random-control comparison and circuit downloads.

**Independent Test**: compare one run with its `summary.json` and `metrics.json`.

- [ ] T028 [P] [US4] Add tests to `tests/test_site_export.py` for `export_run` on a tiny hand-made summary and metrics dictionary: fields per data-model.md QAOA run.qubits, QAOA run.depth, QAOA run.two_qubit_gates, QAOA run.optimizer_evaluations, QAOA run.valid_shots; random controls carry the label "Control baseline, uniform random bit strings, not data" (data-model.md QAOA run.random controls)
- [ ] T029 [US4] Implement `export_run()` writing `site/data/runs/<mission>_seed<n>.json`, copy each `circuit.qasm` to `site/circuits/<mission>_seed<n>.qasm`, read planning time from `results/test/planning_times.csv` showing only "laptop, 4 logical cores" for hardware (data-model.md QAOA run.planning time), and render `site/qaoa.html` with anchors `#<mission>_seed<n>`
- [ ] T030 [US4] Extend `scripts/check_site.py` to compare all 27 runs with their sources and check every circuit file is byte-identical to its source; walk quickstart.md scenario 5

---

## Phase 7: User Story 5 - Follow the worked example (Priority: P5)

**Goal**: mission `grid3x3_s11_m1` shown apart, labelled VALIDATION.

**Independent Test**: compare with `results/test/worked_example/` and report section 8.

- [ ] T031 [US5] Render `site/worked-example.html` from `results/test/worked_example/` reusing `export_mission` with `mission_set="validation"` and a VALIDATION banner (data-model.md Mission.set); not listed among the test missions
- [ ] T032 [US5] Extend `scripts/check_site.py` for the worked example (banner present, values equal sources, page not linked from `/missions/`); walk quickstart.md scenario 6

---

## Phase 8: Polish and cross-cutting

- [X] T033 [P] Write `site_src/text/about.html` and render `site/about.html`: method in short, what is our own design, BorealTC credit and licenses, Qiskit and other libraries, IBM Plex (OFL), AI assistance, MIT license (spec FR-013; constitution VI)
- [X] T034 [P] Add a "Results viewer" section to `README.md`: what the site is, `bash scripts/build_site.sh`, `check_site.py`, where it is hosted (address added after publishing)
- [ ] T035 Run the full gate: `python -m unittest discover tests`, `bash scripts/build_site.sh`, `python scripts/check_site.py --twice`; commit `site/` and the sources with a message listing the result
- [ ] T036 Update the action plan doc (Status, Decisions log) and `claude/qff2026-publishing-handoff.md` in the project
- [X] T037 Manual gate (Carlos): make the repository public, connect Cloudflare Pages per quickstart.md "Publish", then walk scenarios 1 to 6 on the live `*.pages.dev` address and add the address to `README.md`

---

**Publishing notes (2026-12-01):** repository made public in Carlos's browser after his GitHub
confirmation; before that, a scan of all files and all commits found no tokens or keys, and every
commit uses the GitHub no-reply email (the 7 run logs with a home path were kept, by decision).
Cloudflare Pages project `quantamrp` in the Belvenar Analytics account, Git integration with
Raven-V1/qff2026-quantamrp, production branch `main`, framework None, no build command, output
directory `site`; first deploy succeeded. Cloudflare's GitHub sign-in was switched from the Chapter
account (ibmzuacjchapter-hash) to Raven-V1 with Carlos's approval; both accounts still appear in the
account list. Live pages checked in Chrome (landing, missions list, a mission page, fonts, logo, CSS),
and a pinned source link opens the file at f457919. T037 walk of scenarios 1 to 6 partly done: 1, 2,
3 and the PDF link; 4 to 6 belong to stories not built yet.

## Dependencies and execution order

- Phase 1 then Phase 2 (T008 to T011 build on each other in `scripts/build_site.py`; T006, T007 first).
- After Phase 2, the stories depend only on the foundation, but they all edit `scripts/build_site.py` and `scripts/check_site.py`, so run them in priority order: US1, US2, US3, US4, US5.
- US2's headline "QAOA vs random" (T022) reads run data directly from source files, so it does not wait for US4.
- Phase 8 after all stories; T037 needs Carlos.

## Parallel examples

- Setup: T002, T003, T004 together (fonts, CSS, base template).
- Foundation: T006 and T007 together (two test files).
- US1: T013, T015, T016 together (tests, template, JavaScript), then T014, T017, T018 in order.
- US2: T020 and T021 together, then T022 to T024.

## Implementation strategy

1. MVP first: Phases 1 to 3, then stop and show Carlos the 9 mission pages locally.
2. Add US2 (landing page): this is the version that can be published.
3. Add US3 to US5, then Polish.
4. Publish only after T035 passes and the repository is public (T037).
