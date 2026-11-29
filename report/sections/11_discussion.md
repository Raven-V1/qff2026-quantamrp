# 11. Discussion

> Draft. Our reading of the results of Section 10. The route graphs are constructed scenarios, not real geographic paths. Costs are a charge proxy in presumed A·s, not energy.

## 11.1 The main result

The pipeline runs from recorded data to a route chosen by a quantum circuit, and the predictor does better than both baselines on held-out recordings. **The routing comparison gave no positive result.** Under the primary reference no returned route of any planner is valid, the primary score R is 0.0 for every planner (on a single mission), savings are not defined, and nothing shows a quantum advantage.

## 11.2 Prediction

On the moving test segments the mean absolute error of `forest_td` is 16.19 A·s per 10 s segment, against 29.52 for the training mean and 30.80 for the distance model. On all test segments the values are 24.55, 41.87 and 41.00. Its MAE and RMSE are below both baselines on every terrain, in both sets (Table 10.D). Only these two baselines were scored on test, so the test results do not show how much a simpler model that also knows the terrain, such as `terrain_mean`, would have achieved.

The error is **about double** that on validation: moving MAE 8.38 A·s on validation, 16.19 on test. The change is not the same everywhere:

| Terrain | Validation MAE (n) | Test MAE (n) |
|---|---:|---:|
| SNOW | 8.00 (12) | 26.99 (32) |
| ASPHALT | 15.47 (10) | 24.46 (31) |
| FLOORING | 6.49 (39) | 11.58 (50) |
| SANDY_LOAM | 3.62 (4) | 4.10 (1) |
| ICE | 11.27 (9) | 5.31 (33) |

Table 11.1. `forest_td` MAE on moving segments, presumed A·s (Tables 5.5 and 10.D).

Validation and test hold different recordings. The table is what one would expect if recordings of the same terrain differ in ways that terrain and distance do not describe, a **distribution shift between recordings**. Two other things also play a part: the model was chosen on validation, which tends to make the validation score look better, and the two sets mix the terrains in different proportions. Our data do not show which of these matters most, nor why recordings differ.

## 11.3 The quantum planner

Under predicted costs 2 of the 9 missions have a route within budget. On these, QAOA returned the exact optimum in 6 of 6 runs (Table 10.C). The uniform random control did **as well** when it drew as many strings as QAOA used in all its circuit executions (6 of 6). With only as many strings as the final measurement it found the optimum in 3 of 6.

The second comparison favours QAOA only if the shots spent on tuning its angles are ignored. The first one is the fair one for total effort, and it is easy for random sampling: these problems have 12 to 13 binary variables, at most 8,192 strings, and a run uses at least 151,552 shots. At that budget random sampling is close to trying everything. The exhaustive check of Section 10.3 does try everything, and the exact classical planner took 0.00017 s on average against 12.6 s for a QAOA run on our noiseless simulator (Table 10.E; simulator time says nothing about quantum hardware). **No quantum advantage is shown or claimed.** What the runs do show is that the whole chain, from predicted costs through the QUBO and circuit to a decoded and checked route, works as specified on these sizes.

On the 7 missions without a route under predicted costs, returning nothing is correct (21 of 21 QAOA runs). This is automatic, because the decoder never accepts a route over budget.

## 11.4 Why the routing result looks like this: the budgets

The scored routing result is dominated by the budgets.

- Each grid mission's usable budget was set at about 1.3 times the cost of its cheapest route under **interim** rates: training medians over **all speeds**. The showcase budget was also chosen under these rates (Section 4.4).
- Routes are priced at rates for the **planned speed** of 0.25 m/s. On asphalt the interim rate is 7.93 A·s per metre, the predicted rate 31.42 and the primary reference 30.23: **about 4 times** higher (3.96 and 3.81). On the other terrains the primary reference is between 0.99 and 1.33 times the interim rate, so there the gap is much smaller (Tables 4.7 and 10.1).
- As a result, most missions have no route within budget at the planned speed: a route exists on 2 of 9 missions under predicted costs, on 1 under the primary reference and on 4 under the `median_band` sensitivity. The `median_all_moving` sensitivity, which is not limited to the planned speed, gives 1.

Prediction error near the limit decides the rest. The only mission with a route under the primary reference is `grid3x3_s37_m3`: its best route, G D A B C, costs 906.7 A·s under reference against a usable budget of 990, but 1037.6 under predicted costs. The planners that use predictions therefore reported that no route exists, which is correct by their own costs, and the distance planner returned none either. The two missions where they did return a route have none under the primary reference. Hence R = 0.0 and no pair for savings.

We kept the budgets **as given** and did not recalibrate them. This was a choice, made after seeing that some validation missions become infeasible (Section 5.9): to solve the problem as it was posed rather than adjust the missions to the model. Its price is that this experiment can say very little about which planner picks better routes.

## 11.5 Limits

- **Constructed scenarios**, not real geographic paths. One ground robot on Earth. A charge proxy in **presumed** units; not energy, and no battery saving measured.
- **Sandy loam is WEAK**: its primary reference rate rests on 1 test segment. It enters the status of all 9 missions and all 26 returned routes use a sandy loam edge (Section 10.11). Both sensitivities use the same segment.
- **Asphalt** in the reference band is 9 segments, 8 of them from the single `MIXED` recording (Table 4.3).
- **Small M.** There are 9 missions. The primary R averages only over missions where a reference optimum exists: 1 under the primary reference, 4 under `median_band`, 1 under `median_all_moving`. One mission can move it by 25 to 100 points. The value 100.0 of the distance planner under `median_all_moving` is one mission and is not evidence that distance is the better cost. The brief's M includes all official missions (Section 9.6).
- **The r = 1 variant rewards returning nothing.** Under the primary reference its highest value, 77.8 ± 11.1, belongs to random sampling with final-run shots, the planner that returned a route least often (3 of its 27 runs; score in Table 10.A).
- The rates hold for one planned speed and change sharply with it (Table 5.13).
- The circuits ran without noise. No quantum hardware was used.

## 11.6 What could change the result (future work, not done)

- Set budgets on the **same cost basis** as the one used to price routes, and fix that before any test run.
- Record or obtain **more test segments** for the weak terrains, so that reference rates do not rest on one or a few segments.
- Use **larger graphs**, where listing all routes or sampling all strings is no longer possible. Only there can a comparison between QAOA, random sampling and classical methods say something about the optimizer.
- Test the predictor on more recordings, with further inputs that are known before a trip.
