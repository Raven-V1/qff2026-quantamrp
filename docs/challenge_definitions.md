# Challenge definitions: verbatim quotes and open readings

Purpose: record exactly what the official documents say about scoring, before anything is scored. Our own choices are in `configs/evaluator.yaml`. This file makes no choice.

## Sources

Repository https://github.com/qubithub/qubithub-hackathon-2026, commit `037208fe575450453613690e29d33075330f442a` (the latest commit when read on Nov 28, 2026). No copy of the PDF was in our repository.

| File | SHA-256 |
|---|---|
| `challenges/Qiskit_Fall_Fest_2026_Challenge_1_Rover_Energy.pdf` (8 pages) | `c30f2769a5856a410777c285cadc0c257ba2df911156ca404653e0b232e0fe46` |
| `EVALUATION.md` | `53591d49a96a0b60f3e1c8570354473d62edc236418f5ddbe6fac0c42d969f93` |

Quotes are copied from the PDF text. Only line breaks were changed. Formulas are written in the PDF in plain letters exactly as shown here.

## Organizer clarification that changes how to read the quotes

Brandon [ARK], Discord, Nov 27, 2026, 15:23 CST (pinned, repeated to everyone at 15:32): there is no common benchmark package, and its mention in the PDF was an oversight. Teams define their own route graphs and cost proxy, clearly explained and documented in the report. (This is our record of the message, not a quote.) So the reference costs, the evaluator and the templates that the PDF assigns to the organizers do not exist. Ours are **our own design, documented**.

## 1. Objective, formula (1), page 3

> Objective: choose P to minimize sum of predicted cost c-hat(e), for all edges e in P. (1)

## 2. Savings, formula (2), page 4

> Savings (%) = 100 x (C-reference - C-proposed) / C-reference. (2)

> Calculate savings only for matched missions where both routes are valid and the reference cost is positive. Identify the reference method and denominator. A negative value means higher cost. Describe proxy-cost savings as such; estimated Wh savings require a documented conversion.

## 3. Score R, formula (3), page 4

> The evaluator will also report R = (100/M) x sum r(i), where r(i) = C-opt(i)/C-route(i) for a valid route and r(i) = 0 for an invalid or missing route. (3) Here M includes all official missions, and C-opt is the positive optimal reference cost under the same constraints. This prevents failed missions from disappearing from the result.

Every term, as the quote defines it:

| Term | Meaning in the quote |
|---|---|
| R | the score, formula (3) |
| M | "includes all official missions" |
| r(i) | C-opt(i)/C-route(i) for a valid route; 0 for an invalid or missing route |
| C-opt | "the positive optimal reference cost under the same constraints" |
| C-route | the quote does not define it further; it is divided into a reference cost, see ambiguity A1 |
| weights | none stated: every mission counts equally, with weight 1/M |

## 4. Reference costs and the evaluator

Page 2:

> The organizers will publish a compact benchmark with a data dictionary, processing scripts, train/validation/test assignments, small directed graphs, mission constraints, a cost definition, an evaluator, and submission templates. These are challenge additions, separate from the source dataset.

> The official target will be a nonnegative, current-derived traversal-cost proxy. Its definition, normalization, units, integration procedure, and mapping to graph edges must be fixed in the benchmark.

Page 3:

> An allowance expressed in proxy units is a benchmark effort budget. Call it a battery-energy budget only when the published conversion supports that interpretation. Distinguish feasibility under predictions from feasibility under reference costs.

> Routes must use allowed directions, maintain connectivity, visit required waypoints, avoid cycles, and satisfy the published constraints.

> Work through one validation mission from input features to predicted edge costs, quantum outputs, decoded route, constraint checks, and final reference cost.

> Record invalid outputs. If classical repair is used, report validity and cost before and after repair and include the extra computation.

Page 4:

> The organizers will supply exact reference costs and optimal feasible routes for the benchmark.

The PDF gives no formula and no statistic for a reference cost.

## 5. The three configurations, page 4

> Configuration | Predictor and planner

> Simple reference | Training-fitted distance-based cost; classical optimization.

> Classical control | Your trained predictor; exact classical optimization on the small official graphs.

> Proposed solution | The identical predictor and edge predictions used by the control; Qiskit quantum optimization.

> Apply identical mission constraints to all methods. Fix the rule for selecting a final quantum output using predicted costs and known constraints, before inspecting reference costs.

## 6. Prediction metrics and the predicted-versus-reference plot, page 4

> Report MAE and RMSE on every official evaluation example, using the declared target units. Include the baseline, sample counts, predicted-versus-reference plots, and errors by terrain or other relevant condition. Do not remove difficult cases from the official evaluation.

## 7. Routing metrics, page 4

> • Valid missions / total missions, and each type of constraint violation.

> • Reference cost, distance, and duration for every returned route.

> • Training time and planning time separately; include encoding, optimization, decoding, and repair in end-to-end planning time.

> • Qubits, circuit depth, circuit evaluations, measurement shots where applicable, simulator/backend, machine specifications, and software versions.

## 8. Repetition and test protocol, page 4

> Use seeds 11, 23, and 37 for stochastic components. Report all runs, their mean, and standard deviation. Apply the same predefined selection policy to each run; never select the best run using test reference costs.

> Freeze the code, model, preprocessing, hyperparameters, and decoding rule before final test evaluation. Record the commit and configuration.

## 9. Outputs and completeness

Page 6:

> Predictions and routes in organizer-provided templates. Include mission ID, method, seed, ordered node sequence, and the required prediction identifiers.

Page 8:

> Report every assigned evaluation mission, including invalid or missing outputs.

## 10. The same formulas in EVALUATION.md

> Required metrics: MAE and RMSE with counts and condition-specific errors; valid missions/total and constraint violations; reference cost, distance and duration for every returned route; training/planning times and quantum resources. Compare distance-based classical reference, exact classical control and quantum planner with identical trained predictions for the latter two. Savings = 100 × (reference cost − proposed cost) / reference cost on matched valid missions with positive reference cost. Evaluator score R = 100/M × sum(r_i), where r_i = optimal reference cost / returned route reference cost for valid routes, zero for invalid/missing routes; M includes all official missions. Report all seeds 11, 23, 37.

No difference in meaning from the PDF was found.

## Ambiguities and their possible readings

**A1. "Valid route" in (2) and (3): valid under which costs?**
- (i) Valid under the reference costs: all route rules, and the reference cost within the budget.
- (ii) Valid as the planner saw it: all route rules, and the predicted cost within the budget.

Under (ii) a route over budget under reference costs still scores r(i) above 0. Page 3 asks to distinguish the two kinds of feasibility, and (3) says C-opt is "under the same constraints".

**A2. "C-reference" in (2): which cost?**
- (i) The cost of the route of a reference *method* (page 4: "Identify the reference method and denominator"), with both routes priced by reference costs.
- (ii) The reference cost of the optimal route, with C-proposed the cost of ours.
- (iii) The reference method's own predicted cost of its route, against the proposed method's predicted cost.

**A3. A mission with no feasible route under reference costs.** C-opt does not exist.
- (i) r(i) = 0 (a "missing route"), and the mission stays in M. Then even a correct "do not drive" lowers R.
- (ii) r(i) = 1 when the method correctly returns no route. The PDF does not say this.
- (iii) Leave it out of M. This conflicts with "M includes all official missions".

**A4. "All official missions".** There is no organizer set.
- (i) Our test missions only.
- (ii) All our missions, validation included.
- (iii) Test grid missions, with the showcase reported apart (it was run once before the mission split).

**A5. "Every official evaluation example" in the prediction metrics.**
- (i) All test segments.
- (ii) Only test segments of the same kind the model was fitted on and is used for (moving segments).

**A6. "Predicted-versus-reference plots": reference of what?**
- (i) Per segment: measured target against predicted target.
- (ii) Per route: reference route cost against predicted route cost.
- (iii) Both.

**A7. "Training-fitted distance-based cost".**
- (i) A model of the target on distance only, fitted on training data, turned into a cost per metre.
- (ii) A single median or mean charge per metre of all training segments.
- (iii) Plain distance (shortest route), without a budget check.

**A8. Seeds when a method is deterministic.** The exact planners and our frozen edge rates (a mean over the three seeds) do not change with the seed.
- (i) Report them once and say they are deterministic.
- (ii) Also re-plan with each seed's own forest rates, which would be a different predictor from the frozen one.

**A9. How to average savings over missions.** The PDF defines (2) per matched pair only.
- (i) Mean of the per-mission percentages.
- (ii) Percentage computed from summed costs.
