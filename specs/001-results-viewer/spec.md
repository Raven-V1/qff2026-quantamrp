# Feature Specification: Results viewer for QuantaMRP

**Feature Branch**: `001-results-viewer` (work happens on `main`; the name labels the spec folder only)

**Created**: 2026-12-01

**Status**: Draft

**Input**: User description: "A public, read-only website that shows the frozen QuantaMRP results (Challenge 1, Rover Energy): the test missions, the routes each planner returned, the prediction errors and the honest negative result, with the report available, so the project can be shown as a portfolio piece and used as the demo in the video. This is stage 8c of the hackathon plan, postponed before the deadline."

## Clarifications

### Session 2026-12-01

- Q: Where will the project video be hosted? → A: YouTube, unlisted (FR-016).
- Q: Should the site carry the Belvenar Analytics brand? → A: Yes, the Belvenar name and visual style (FR-017).
- Q: The 7 committed run logs show the Linux username in a home path. → A: Keep them as they are; evidence stays untouched. FR-015 applies to the built site, which does not include the logs.

### Session 2026-12-01 (after the MVP review)

- Q: Cost columns: `predicted_cost_As` is the planner's own cost, whose basis depends on the planner. → A: Approved: show "Planner cost" with its basis, plus a separate forest_td prediction (FR-004).
- Q: No-route rows are marked invalid in the source files. → A: Approved: show them as written ("Valid: No").
- Q: Mission ids such as `grid3x3_s23_m0` are hard to read. → A: Add readable names and short descriptions, derived from the scenario data (FR-018).
- Q: Which design? → A: The Carbon direction Carlos uses since Nov 10, 2026 (Carbon white body, Gray 100 header, hero and footer, Carbon icons, three-square motif, Plex Sans Bold headings), branded Belvenar Analytics. The viewer is not part of the IBM Z UACJ Chapter or the IBM Z Student Ambassador program: the Belvenar logo is the only logo; no Chapter, YBY, IBM Z, UACJ or IIT logos (FR-017).

## User Scenarios & Testing *(mandatory)*

Visitors: (a) a recruiter or reviewer with basic programming knowledge and no quantum background, who has a few minutes; (b) a technical reader who wants to check a specific number against the repository. The video uses the viewer as its live demo.

### User Story 1 - Explore one test mission (Priority: P1)

A visitor picks one of the 9 test missions and sees the constructed route scenario, its start, goal and budget, whether any route fits the budget, and, side by side, the route each configuration returned: the distance-based reference, the exact classical solver, and the QAOA planner for each of the seeds 11, 23 and 37 (with route B and the random-sampling control beside it). For each returned route the visitor sees its predicted cost, its reference cost, its distance and duration, and whether it is valid, with the violation named when it is not.

**Why this priority**: this is the core of the project and the thing the video demonstrates. On its own it shows the full learning-to-planning pipeline working on real outputs.

**Independent Test**: open the viewer, choose any mission, and check every displayed value for that mission against `results/test/routes.csv`, `results/test/judged_routes.csv` and `results/test/missions.csv`.

**Acceptance Scenarios**:

1. **Given** the viewer is open, **When** the visitor selects mission `grid3x3_s37_m1`, **Then** the scenario graph is drawn with the returned routes highlighted and a visible label says the graph is a constructed scenario, not a real geographic path.
2. **Given** a mission where a planner returned no route, **When** it is displayed, **Then** the viewer says "no feasible route" for that planner instead of drawing a route or leaving a blank.
3. **Given** a route that is over budget under the reference costs, **When** it is displayed, **Then** it is marked invalid with the violation name taken from the results (for example `over_budget_reference`).
4. **Given** any mission, **When** the visitor switches between seeds 11, 23 and 37, **Then** the QAOA route and its numbers change to that seed's run, and the deterministic planners stay the same.

---

### User Story 2 - Understand the headline result in under two minutes (Priority: P2)

A visitor lands on the first page and reads, in plain language, what was tried and what came out: the cost predictor beats its baselines on held-out data; QAOA matches the exact optimum where a route exists; random sampling with the same number of shots does as well, so no quantum advantage is shown; and the budgets left almost no mission with a feasible route at the planned speed. Each headline number links to the file it comes from. The visitor can open the full report.

**Why this priority**: most visitors will not explore missions. The honest negative result is the main message and must be readable without any quantum background.

**Independent Test**: show the landing page to a reader without quantum background and check that they can state the main result correctly; check every number on the page against its linked file.

**Acceptance Scenarios**:

1. **Given** the landing page, **When** it loads, **Then** it states that the results are a negative result, that the route graphs are constructed scenarios, that costs are a charge proxy and not energy, and that no quantum advantage is claimed.
2. **Given** a headline number, **When** the visitor follows its source link, **Then** the link opens the committed file in the public repository that contains that number.
3. **Given** the landing page, **When** the visitor chooses to read the report, **Then** the full report PDF opens.

---

### User Story 3 - Inspect the prediction errors (Priority: P3)

A visitor sees how the cost predictor compares with its two baselines on the test segments, overall and per terrain (asphalt, flooring, ice, sandy loam, snow), with mean and spread over the three seeds, and sees the two test figures (predicted vs reference per segment and per route). Terrains whose reference rests on too few segments are marked WEAK.

**Why this priority**: it is the machine-learning half of the project, and it has a positive result worth showing.

**Independent Test**: compare the displayed table with `results/test/prediction_errors_summary.csv` and the figures with the committed images.

**Acceptance Scenarios**:

1. **Given** the prediction page, **When** it loads, **Then** MAE and RMSE for `forest_td`, `distance` and `mean` are shown for all segments and moving segments, with the number of segments.
2. **Given** the sandy loam row, **When** it is shown, **Then** it carries a WEAK mark and a one-line explanation (1 test segment).

---

### User Story 4 - Inspect a QAOA run (Priority: P4)

A technical visitor opens one QAOA run and sees its size and cost: number of qubits, circuit depth, two-qubit gates, shots, optimizer evaluations, planning time, the share of valid samples, and how the random-sampling control did on the same mission. The visitor can download the circuit file.

**Why this priority**: useful for technical readers and for the video, but not needed to understand the result.

**Independent Test**: compare the displayed values for one run with that run's `summary.json` and `metrics.json` in `results/test/runs/`.

**Acceptance Scenarios**:

1. **Given** mission `grid3x3_s23_m0`, seed 11, **When** the visitor opens the run, **Then** the values match `results/test/runs/grid3x3_s23_m0_seed11/summary.json` and `metrics.json`, and the circuit file can be downloaded.

---

### User Story 5 - Follow the worked example (Priority: P5)

A visitor follows mission `grid3x3_s11_m1` step by step, shown apart from the test results and labelled as a VALIDATION mission used during development.

**Why this priority**: it mirrors report section 8 and helps the video narration, but the report already covers it.

**Independent Test**: compare with `results/test/worked_example/` and report section 8.

**Acceptance Scenarios**:

1. **Given** the worked example page, **When** it loads, **Then** it is labelled as a validation mission, separate from the test results, and shows the optimum I H E D A at 1056.1 against the budget of 1161.

---

### Edge Cases

- A mission where no planner returns a route under any cost: the mission page still shows the scenario, the budget and the reason, and says no route was returned.
- A mission marked not scorable under a reference: the viewer shows "not scorable" with the reason instead of a score.
- Values that are undefined (headline savings with n = 0, R where no optimum exists): shown as "not defined" with the reason, never as 0 and never left blank.
- The visitor opens the site on a phone: all pages are readable without horizontal scrolling; the graph can be viewed at full width.
- The visitor has JavaScript turned off: the landing page text, the headline numbers and the report link are still readable.
- A source link points to a file in a private repository: this must not happen in the published site (see FR-012).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The viewer MUST show only values read from committed result files; it MUST NOT run the predictor, planner or evaluator, or compute new scores.
- **FR-002**: The viewer MUST list all 9 test missions and let the visitor open each one.
- **FR-003**: For each mission, the viewer MUST draw the scenario graph with node labels, start and goal, and highlight the selected route.
- **FR-004**: For each mission, the viewer MUST show, per configuration and per seed: status, node sequence, predicted cost, reference cost, distance, duration, validity and named violations.
- **FR-005**: Every page that shows a route graph MUST carry the label "Constructed scenario, not a real geographic path"; every cost MUST be labelled as a charge proxy in A·s, not energy.
- **FR-006**: The landing page MUST state the negative result in plain language (no quantum background needed), including that random sampling with the same shots did as well as QAOA and that no quantum advantage is claimed.
- **FR-007**: Every headline number MUST link to the committed file it comes from.
- **FR-008**: The viewer MUST offer the full report PDF.
- **FR-009**: The viewer MUST show prediction errors (MAE, RMSE, mean and std over seeds) by model, subset and terrain, and mark WEAK terrains.
- **FR-010**: The viewer MUST show per-run QAOA figures (qubits, depth, two-qubit gates, shots, evaluations, planning time, valid-sample share) and the random-control comparison, and offer the circuit file for download.
- **FR-011**: The worked example MUST be shown apart from test results and labelled as a validation mission.
- **FR-012**: The site MUST NOT be published with links into the repository until the repository is public.
- **FR-013**: The viewer MUST disclose AI assistance and credit the BorealTC dataset and the main libraries, with licenses.
- **FR-014**: The site content MUST be rebuilt from the repository by one command, and two builds of the same commit MUST be identical.
- **FR-015**: The site MUST contain no personal paths, secrets or raw BorealTC data.
- **FR-016**: The viewer MUST link to the project video once it exists. The video is hosted on YouTube as unlisted and MUST play for a visitor who is signed out; the video file itself is not part of the site.
- **FR-017**: The site MUST carry the project name QuantaMRP, the author's name, the Belvenar Analytics name and the Belvenar logo (the only logo on the site), and MUST follow the Carbon Design System direction recorded in research.md R4 and R10 (Carbon white body with Gray 100 header, hero and footer; Carbon icons; flat fills; IBM Plex).
- **FR-018**: Every mission MUST show a readable name, a one-line route description and a short description beside its id. Names and descriptions MUST be derived from the scenario data (node roles, positions, labels, edges) or copied word for word from an approved scenario description, never invented.

### Key Entities

- **Mission**: one constructed route scenario with start, goal, usable budget, time limit and status per reference (feasible, infeasible, not scorable); 9 test missions plus the worked example.
- **Configuration**: one of the planners: distance-based reference, exact classical control, QAOA (proposed), with QAOA route B and two random-sampling controls beside it.
- **Route result**: what one configuration returned for one mission and seed: status, node sequence, costs, distance, duration, validity, violations.
- **Reference**: a way of costing routes after the fact (primary, median_band, median_all_moving), with its rates per terrain and WEAK marks.
- **QAOA run**: one planner run (mission, seed) with circuit size, shots, evaluations, time and sample statistics.
- **Prediction error row**: model, subset, terrain, number of segments, MAE and RMSE with mean and std over seeds.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100 % of numbers shown in the viewer match the committed source files (checked automatically for every mission, run and table).
- **SC-002**: A reader without quantum background can state the main result correctly (negative result, no advantage, budgets dominated) after at most 2 minutes on the landing page.
- **SC-003**: A visitor can reach any of the 9 missions from the landing page in at most 2 clicks.
- **SC-004**: Every page shows its first content within 2 seconds on a typical home connection, and the whole site stays under 25 MB per file.
- **SC-005**: Two builds of the same commit produce byte-identical site files.
- **SC-006**: Every page that shows a route graph carries the constructed-scenario label (checked automatically).
- **SC-007**: The site works on a phone screen without horizontal scrolling.

## Assumptions

- The repository Raven-V1/qff2026-quantamrp will be made public before the site is published (Carlos's decision; FR-012 blocks publishing otherwise).
- The site is hosted free on Cloudflare Pages at a `*.pages.dev` address; a custom domain is out of scope for this feature.
- English only, as required by the constitution.
- The report PDF is built from the repository by the existing PDF script and included in the site.
- Only the 9 test missions and the worked example are shown; validation sweep results and development outputs are out of scope.
- No visitor accounts, comments, analytics or tracking.
- The video is a separate deliverable made after the viewer; the viewer is its demo.
