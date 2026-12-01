# Contract: site structure

The public interface of the feature is the set of URLs below and what each must show. Paths are
relative to the site root (`site/`). Every page has the same header (QuantaMRP, Belvenar
Analytics, navigation) and footer (author, AI disclosure line, license line, link to the
repository and to the About page).

| URL | Must show | Spec |
|---|---|---|
| `/` | Plain-language summary of the project and the negative result; 4 to 6 headline numbers, each with a source link; links to missions, prediction, report PDF, video (once it exists) | US2, FR-006, FR-007, FR-008 |
| `/missions/` | List of the 9 test missions with status under each reference and a one-line summary per planner | US1, FR-002, SC-003 |
| `/missions/<mission>.html` | Scenario graph (SVG) with label; budget and time limit; table of route results per configuration; seed switch 11 / 23 / 37 (without JS: all seeds stacked); sensitivities for median_band and median_all_moving; links to the 3 QAOA runs | US1, FR-003, FR-004, FR-005 |
| `/worked-example.html` | Mission `grid3x3_s11_m1`, labelled VALIDATION and kept apart from test results | US5, FR-011 |
| `/prediction.html` | MAE and RMSE table (model x subset x terrain, mean and std over seeds), WEAK marks, the two test figures | US3, FR-009 |
| `/qaoa.html` | Table of all 27 QAOA runs (mission, seed, qubits, depth, two-qubit gates, evaluations, valid share, planning time) with anchors `#<mission>_seed<n>`, random-control comparison, circuit downloads | US4, FR-010 |
| `/about.html` | Method in short, what is our own design, attribution (BorealTC, Qiskit and other libraries, IBM Plex), AI assistance, MIT license | FR-013 |
| `/report/QuantaMRP_Challenge01_report.pdf` | The report, built from the same commit | FR-008 |
| `/data/missions/<mission>.json` | Data for that mission page, schema in `mission-data.schema.json` | FR-001 |
| `/circuits/<mission>_seed<n>.qasm` | Copy of `results/test/runs/<mission>_seed<n>/circuit.qasm` | FR-010 |
| `/build-manifest.json` | Input commit of the results (`f457919`), build commit is NOT included (it does not exist yet at build time), SHA-256 of every other site file | SC-005 |

Labels that must appear verbatim:

- On every page with a route graph: `Constructed scenario, not a real geographic path`
- Next to costs (table header or caption): `A·s, charge proxy, not energy`
- On the landing page: the sentences "This is a negative result." and "No quantum advantage is claimed."
- In the footer: `Built with AI assistance (Claude, Anthropic); see About.`
