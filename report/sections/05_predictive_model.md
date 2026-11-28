# 5. Predictive model

> Draft. The predictor is frozen (`configs/predictor.yaml`). Every score in 5.1 to 5.10 comes from **training and validation** recordings, written before any test segment was scored. The test errors, computed afterwards on the frozen model, are in 5.11. The cost proxy, the conversion to edge costs, the selection rule, the missions and their budgets are **our own design, documented**. The route graphs are constructed scenarios, not real geographic paths. All result numbers inside the tables and the generated paragraphs are written by `scripts/report_numbers_predictor.py` from files in the repository.

## 5.1 Inputs and output

The predictor answers one question: given what we know about a piece of route **before driving it**, how large will its cost proxy be?

| Quantity | Role | Meaning | Unit (presumed) |
|---|---|---|---|
| terrain $\tau$ | input | one of the five BorealTC classes | none |
| distance $d$ | input | distance covered in one window | m |
| $q$ (`charge_As`) | output | motor current of both sides, accumulated over one window (Equation 3.1) | A·s |

Table 5.1. Inputs and output of the eligible models. $q$ is a charge, **not energy**.

The segment table also holds measured mean speed, turning and reversing. A graph edge does not have them before the trip, so the eligible models may not use them. Speed would also add nothing beyond distance here, because every window has the same duration: distance equals mean speed times that duration.

## 5.2 From a segment prediction to an edge cost

A model predicts the charge of one window of fixed duration $T$. A scenario edge has a length $\ell_e$ instead. We assume the robot drives each edge at the mission's planned speed $v$, so that one window covers the distance $vT$. The predicted rate per metre of terrain $\tau$ is

$$
r(\tau) = \frac{\hat{f}(\tau,\; vT)}{vT}
\tag{5.1}
$$

and the predicted cost of edge $e$ with terrain $\tau_e$ is

$$
\hat{c}_e = r(\tau_e)\,\ell_e
\tag{5.2}
$$

Here $\hat{f}$ is the fitted model and $\hat{c}_e$ is in A·s. In words: an edge takes $\ell_e / v$ seconds, which is $\ell_e / (vT)$ windows, and each window costs what the model predicts. This is an assumption. It treats an edge as straight, steady driving on one terrain, and it ignores turning at nodes.

<!-- BEGIN NUMBERS conversion -->
Here $v = 0.25$ m/s and $T = 10$ s, so the model is asked about $vT = 2.5$ m.
<!-- END NUMBERS conversion -->

In the code this is `edge_rate_per_m` (`src/qff/predictors.py`) and `predicted_edge_costs` (`src/qff/costs.py`). The second one refuses a rate that is zero, negative or missing instead of changing it.

## 5.3 Candidate models and baselines

<!-- BEGIN NUMBERS candidates -->
| Model | Inputs | Structure |
|---|---|---|
| `mean` | none | training mean charge (reference) |
| `distance` | distance_m | a + b x distance_m, least squares (the challenge's distance-based reference) |
| `terrain_mean` | terrain | training mean charge of the terrain, ignores distance |
| `terrain_rate` | terrain, distance_m | training median charge per metre of the terrain x distance_m (the interim rule) |
| `linear_td` | terrain, distance_m | one 0/1 column per terrain + distance_m, one shared slope, least squares |
| `linear_txd` | terrain, distance_m | own intercept and own slope for each terrain, least squares |
| `forest_td` | terrain, distance_m | random forest, same settings and preprocessing as the existing forest baseline |
<!-- END NUMBERS candidates -->

Table 5.2. Candidates, simplest first. The order is part of the selection rule.

`mean` and `distance` are the simple references. `distance` is the training-fitted distance-based cost that the challenge brief asks for. `terrain_rate` is the rule that produced the interim edge costs used while the planner was developed.

**Loss.** What each model minimizes on the training data:

- `mean` and `terrain_mean` use an average, which is the constant with the smallest sum of squared errors.
- `terrain_rate` takes the median charge per metre of each terrain. A median is the middle value, so a few very large values do not pull it up.
- `distance`, `linear_td` and `linear_txd` use least squares: they minimize $\sum_i (q_i - \hat{q}_i)^2$.
- `forest_td` is a random forest: many decision trees, each fitted to a random resample of the training rows, each split chosen to reduce the squared error. The prediction is the average over the trees.

**Reference only, never eligible.** The linear and forest models of `src/qff/baselines.py` also receive measured mean speed, turning and reversing share. These are **measured stand-ins, not available at planning time**. We report them to show what the extra inputs would add.

## 5.4 Training and hyperparameters

All models, the reference ones included, are fitted on **moving training segments** only. A segment is moving if it covers at least the distance threshold of Section 3.4. Every edge cost describes driving, and the primary score is measured on moving segments, so fitting on turning-in-place segments would train on a different behaviour than the one scored and used. All preprocessing (the one-hot coding of terrain and the scaling of numbers) is fitted on the training rows only. There is no refit on training plus validation.

<!-- BEGIN NUMBERS training -->
| Terrain | Training: all | Training: moving | Training: recordings (moving) | Validation: all | Validation: moving | Validation: recordings (moving) |
|---|---:|---:|---:|---:|---:|---:|
| ASPHALT | 33 | 33 | 2 | 10 | 10 | 3 |
| FLOORING | 120 | 117 | 5 | 42 | 39 | 2 |
| ICE | 147 | 146 | 2 | 43 | 9 | 2 |
| SANDY_LOAM | 36 | 22 | 5 | 12 | 4 | 1 |
| SNOW | 81 | 42 | 10 | 27 | 12 | 3 |
| All | 417 | 360 | 24 | 134 | 74 | 11 |
<!-- END NUMBERS training -->

Table 5.3. Segments available for fitting and scoring.

<!-- BEGIN NUMBERS settings -->
**Hyperparameters.** `forest_td`: 300 trees, at least 3 training rows per leaf, other scikit-learn settings at their defaults. It is fitted once for each official seed (11, 23, 37).
<!-- END NUMBERS settings -->

The forest settings are those of the earlier forest baseline. We did not tune them. Linear models have no settings.

## 5.5 Selection rule, written before scoring

The rule is in `configs/predictor_selection.yaml`. It was committed before any candidate was scored under it (commit `c54e571`) and changed once, also before scoring (commit `b231e30`: fit every model on moving segments).

<!-- BEGIN NUMBERS rule -->
1. **Eligibility:** the predicted rate (Equation 5.1) must be above 0 for all five terrains, for every seed. Nothing is clipped.
2. **Primary score:** MAE on moving validation segments, averaged over the seeds.
3. **Best:** the lowest primary score among the eligible candidates.
4. **Choice:** among eligible candidates within 5 % of the best (inclusive, not rounded), take the one listed first in Table 5.2, that is, the simplest.
<!-- END NUMBERS rule -->

The two error measures over $n$ validation segments are

$$
\text{MAE} = \frac{1}{n}\sum_{i=1}^{n} \lvert \hat{q}_i - q_i \rvert
\tag{5.3}
$$

$$
\text{RMSE} = \sqrt{\frac{1}{n}\sum_{i=1}^{n} (\hat{q}_i - q_i)^2}
\tag{5.4}
$$

Both are in A·s per window. RMSE weighs large errors more heavily.

**What had already been seen** when the rule was written:

<!-- BEGIN NUMBERS already_seen -->
- mean, distance, linear and forest baselines on this validation split, all segments (results/dev/baselines_val.csv). Those were fitted on ALL training rows, moving or not, so their numbers are not directly comparable with the models here
- an exploratory forest on terrain + distance_m only, on the earlier provisional split (action plan, Nov 27)
- the terrain_rate numbers as interim edge rates (training data only) and the planner validation runs that used them
<!-- END NUMBERS already_seen -->

## 5.6 Validation errors

<!-- BEGIN NUMBERS scores -->
| Model | Moving: n | Moving: MAE | Moving: RMSE | All: n | All: MAE | All: RMSE | Eligible |
|---|---:|---:|---:|---:|---:|---:|---:|
| `mean` | 74 | 24.78 ± 0.00 | 30.07 ± 0.00 | 134 | 40.05 ± 0.00 | 66.29 ± 0.00 | yes |
| `distance` | 74 | 27.51 ± 0.00 | 32.35 ± 0.00 | 134 | 41.07 ± 0.00 | 59.50 ± 0.00 | yes |
| `terrain_mean` | 74 | 17.18 ± 0.00 | 23.28 ± 0.00 | 134 | 34.64 ± 0.00 | 57.29 ± 0.00 | yes |
| `terrain_rate` | 74 | 37.17 ± 0.00 | 50.39 ± 0.00 | 134 | 77.69 ± 0.00 | 105.05 ± 0.00 | yes |
| `linear_td` | 74 | 18.83 ± 0.00 | 22.52 ± 0.00 | 134 | 31.83 ± 0.00 | 47.11 ± 0.00 | yes |
| `linear_txd` | 74 | 10.61 ± 0.00 | 15.34 ± 0.00 | 134 | 25.23 ± 0.00 | 51.65 ± 0.00 | yes |
| `forest_td` | 74 | 8.38 ± 0.05 | 12.10 ± 0.10 | 134 | 16.91 ± 0.29 | 32.43 ± 0.21 | yes |
| `linear` (measured inputs) | 74 | 17.57 ± 0.00 | 21.36 ± 0.00 | 134 | 28.13 ± 0.00 | 45.76 ± 0.00 | no (reference) |
| `forest` (measured inputs) | 74 | 7.53 ± 0.02 | 11.25 ± 0.03 | 134 | 16.90 ± 0.23 | 34.81 ± 0.32 | no (reference) |
<!-- END NUMBERS scores -->

Table 5.4. Validation errors of every model, in A·s per window. "Moving" is the primary subset; "all" also includes turning-in-place and standing segments. Mean and sample standard deviation over the seeds; only the forests depend on the seed. These numbers are not comparable with the earlier baselines of `results/dev/baselines_val.csv`, which were fitted on all training rows.

<!-- BEGIN NUMBERS outcome -->
**Outcome.** The lowest eligible primary score is 8.38 A·s (`forest_td`), so the limit is 8.79 A·s. Within the limit: `forest_td`. The next best candidate, `linear_txd`, scores 10.61 A·s, 27 % higher. **The rule picks `forest_td`.** The reference forest with measured inputs scores 7.53 A·s on the same segments, against 8.38 A·s for `forest_td`; it cannot be used for planning.
<!-- END NUMBERS outcome -->

<!-- BEGIN NUMBERS mae_moving -->
| Model | All terrains | ASPHALT | FLOORING | ICE | SANDY_LOAM | SNOW |
|---|---:|---:|---:|---:|---:|---:|
| n | 74 | 10 | 39 | 9 | 4 | 12 |
| `mean` | 24.78 | 25.47 | 21.13 | 19.96 | 10.18 | 44.54 |
| `distance` | 27.51 | 22.30 | 23.41 | 21.97 | 31.47 | 48.05 |
| `terrain_mean` | 17.18 | 24.11 | 21.32 | 7.58 | 3.13 | 9.82 |
| `terrain_rate` | 37.17 | 66.34 | 23.50 | 13.79 | 109.50 | 50.68 |
| `linear_td` | 18.83 | 20.31 | 18.53 | 14.55 | 29.52 | 18.23 |
| `linear_txd` | 10.61 | 30.74 | 6.20 | 9.88 | 3.44 | 11.11 |
| `forest_td` | 8.38 | 15.47 | 6.49 | 11.27 | 3.62 | 8.00 |
| `linear` (measured inputs) | 17.57 | 19.67 | 17.31 | 10.83 | 26.96 | 18.62 |
| `forest` (measured inputs) | 7.53 | 14.52 | 5.53 | 9.36 | 3.61 | 8.13 |
<!-- END NUMBERS mae_moving -->

Table 5.5. MAE (A·s) on **moving** validation segments, overall and per terrain. $n$ is the number of segments.

<!-- BEGIN NUMBERS rmse_moving -->
| Model | All terrains | ASPHALT | FLOORING | ICE | SANDY_LOAM | SNOW |
|---|---:|---:|---:|---:|---:|---:|
| n | 74 | 10 | 39 | 9 | 4 | 12 |
| `mean` | 30.07 | 38.65 | 24.10 | 20.31 | 10.68 | 45.80 |
| `distance` | 32.35 | 34.40 | 25.98 | 23.59 | 31.63 | 50.24 |
| `terrain_mean` | 23.28 | 37.42 | 24.28 | 8.45 | 3.39 | 14.26 |
| `terrain_rate` | 50.39 | 76.92 | 31.50 | 14.78 | 109.56 | 57.76 |
| `linear_td` | 22.52 | 25.90 | 21.12 | 18.20 | 29.69 | 24.00 |
| `linear_txd` | 15.34 | 33.26 | 7.54 | 11.38 | 4.34 | 15.55 |
| `forest_td` | 12.10 | 20.25 | 9.03 | 13.34 | 4.59 | 12.49 |
| `linear` (measured inputs) | 21.36 | 25.58 | 19.88 | 12.42 | 27.14 | 24.95 |
| `forest` (measured inputs) | 11.25 | 20.05 | 7.22 | 12.01 | 4.58 | 12.67 |
<!-- END NUMBERS rmse_moving -->

Table 5.6. RMSE (A·s) on **moving** validation segments.

<!-- BEGIN NUMBERS mae_all -->
| Model | All terrains | ASPHALT | FLOORING | ICE | SANDY_LOAM | SNOW |
|---|---:|---:|---:|---:|---:|---:|
| n | 134 | 10 | 42 | 43 | 12 | 27 |
| `mean` | 40.05 | 25.47 | 26.78 | 7.08 | 113.68 | 85.89 |
| `distance` | 41.07 | 22.30 | 27.49 | 19.07 | 106.18 | 75.28 |
| `terrain_mean` | 34.64 | 24.11 | 26.92 | 14.23 | 105.24 | 51.65 |
| `terrain_rate` | 77.69 | 66.34 | 33.35 | 60.48 | 192.94 | 127.08 |
| `linear_td` | 31.83 | 20.31 | 23.17 | 18.09 | 92.25 | 44.57 |
| `linear_txd` | 25.23 | 30.74 | 6.32 | 5.43 | 103.92 | 49.15 |
| `forest_td` | 16.91 | 15.47 | 7.07 | 5.92 | 53.57 | 33.93 |
| `linear` (measured inputs) | 28.13 | 19.67 | 21.94 | 7.93 | 89.40 | 45.82 |
| `forest` (measured inputs) | 16.90 | 14.52 | 5.99 | 3.29 | 45.45 | 43.74 |
<!-- END NUMBERS mae_all -->

Table 5.7. MAE (A·s) on **all** validation segments.

<!-- BEGIN NUMBERS rmse_all -->
| Model | All terrains | ASPHALT | FLOORING | ICE | SANDY_LOAM | SNOW |
|---|---:|---:|---:|---:|---:|---:|
| n | 134 | 10 | 42 | 43 | 12 | 27 |
| `mean` | 66.29 | 38.65 | 35.62 | 9.99 | 135.33 | 104.81 |
| `distance` | 59.50 | 34.40 | 33.16 | 19.60 | 118.73 | 92.45 |
| `terrain_mean` | 57.29 | 37.42 | 35.64 | 14.84 | 127.75 | 78.68 |
| `terrain_rate` | 105.05 | 76.92 | 52.94 | 65.14 | 201.84 | 152.80 |
| `linear_td` | 47.11 | 25.90 | 30.36 | 18.94 | 102.52 | 63.93 |
| `linear_txd` | 51.65 | 33.26 | 7.65 | 6.65 | 126.01 | 74.89 |
| `forest_td` | 32.43 | 20.25 | 9.87 | 7.52 | 64.42 | 54.61 |
| `linear` (measured inputs) | 45.76 | 25.58 | 29.31 | 9.41 | 99.88 | 65.12 |
| `forest` (measured inputs) | 34.81 | 20.05 | 7.89 | 5.81 | 54.54 | 66.29 |
<!-- END NUMBERS rmse_all -->

Table 5.8. RMSE (A·s) on **all** validation segments.

## 5.7 The frozen rates

<!-- BEGIN NUMBERS rates -->
| Rates | ASPHALT | FLOORING | ICE | SANDY_LOAM | SNOW | Cheapest to dearest |
|---|---:|---:|---:|---:|---:|---:|
| interim rule (moving training median) | 7.93 | 25.65 | 16.66 | 30.07 | 35.27 | asphalt, ice, flooring, sandy loam, snow |
| `mean` | 27.69 | 27.69 | 27.69 | 27.69 | 27.69 | all equal |
| `distance` | 29.58 | 29.58 | 29.58 | 29.58 | 29.58 | all equal |
| `terrain_mean` | 28.60 | 27.89 | 22.74 | 31.34 | 41.72 | ice, flooring, asphalt, sandy loam, snow |
| `terrain_rate` | 7.93 | 25.65 | 16.66 | 30.07 | 35.27 | asphalt, ice, flooring, sandy loam, snow |
| `linear_td` | 41.07 | 25.88 | 27.01 | 34.68 | 43.80 | flooring, ice, sandy loam, asphalt, snow |
| `linear_txd` | 50.24 | 14.55 | 24.17 | 31.56 | 42.19 | flooring, ice, sandy loam, snow, asphalt |
| `forest_td` | 31.42 | 24.31 | 26.49 | 30.77 | 44.56 | flooring, ice, sandy loam, asphalt, snow |
<!-- END NUMBERS rates -->

Table 5.9. Predicted rate per metre of every eligible candidate at the planning distance, in A·s per metre (mean over seeds).

<!-- BEGIN NUMBERS frozen -->
| Terrain | Seed 11 | Seed 23 | Seed 37 | Mean (frozen) | Std | Interim |
|---|---:|---:|---:|---:|---:|---:|
| ASPHALT | 31.811 | 31.735 | 30.719 | 31.421808 | 0.610 | 7.929 |
| FLOORING | 24.384 | 24.179 | 24.359 | 24.307570 | 0.112 | 25.652 |
| ICE | 26.537 | 26.450 | 26.468 | 26.485002 | 0.046 | 16.656 |
| SANDY_LOAM | 30.799 | 30.714 | 30.805 | 30.772977 | 0.051 | 30.068 |
| SNOW | 44.226 | 44.810 | 44.638 | 44.558164 | 0.300 | 35.272 |
<!-- END NUMBERS frozen -->

Table 5.10. The frozen model: rate per seed, their mean (the frozen value) and sample standard deviation, with the interim rate beside it. A·s per metre.

The small spread over seeds shows only that the random resampling matters little. It says nothing about how well the rates would hold on new recordings.

## 5.8 Extrapolation and other weaknesses

The model is asked about one distance only. The first check, planned before scoring, is whether that distance is common in training.

<!-- BEGIN NUMBERS extrapolation -->
| Terrain | Segments | 5th | 50th | 95th | Planning distance | Training below it (%) | Outside |
|---|---:|---:|---:|---:|---:|---:|---:|
| ASPHALT | 33 | 1.43 | 6.92 | 7.87 | 2.5 | 21 | no |
| FLOORING | 117 | 0.76 | 2.23 | 2.35 | 2.5 | 100 | **yes** |
| ICE | 146 | 1.35 | 3.55 | 6.02 | 2.5 | 29 | no |
| SANDY_LOAM | 22 | 2.32 | 2.36 | 5.51 | 2.5 | 59 | no |
| SNOW | 42 | 1.18 | 2.39 | 6.29 | 2.5 | 52 | no |
<!-- END NUMBERS extrapolation -->

Table 5.11. Distance (m) of moving training segments, 5th, 50th and 95th percentile. "Outside" means the planning distance is below the 5th or above the 95th percentile.

The checks below were **added after we had seen the validation scores**. They did not change the choice.

<!-- BEGIN NUMBERS diagnostics -->
| Terrain | Segments | Recordings | Segments at 2 to 3 m | Recordings behind those | Longest distance (m) | Correlation distance, charge |
|---|---:|---:|---:|---:|---:|---:|
| ASPHALT | 33 | 2 | 2 | 1 | 7.87 | -0.92 |
| FLOORING | 117 | 5 | 83 | 5 | 2.36 | -0.92 |
| ICE | 146 | 2 | 39 | 1 | 7.87 | -0.48 |
| SANDY_LOAM | 22 | 5 | 13 | 3 | 5.51 | -0.10 |
| SNOW | 42 | 10 | 17 | 5 | 6.30 | -0.10 |
<!-- END NUMBERS diagnostics -->

Table 5.12. Moving training data per terrain near the planning distance, and the correlation between distance and charge (-1 means charge falls steadily as distance rises, 0 means no straight-line trend).

<!-- BEGIN NUMBERS distance_sensitivity -->
| Terrain | 2 m (0.2 m/s) | 2.2 m (0.22 m/s) | 2.3 m (0.23 m/s) | 2.4 m (0.24 m/s) | 2.5 m (0.25 m/s) | 2.6 m (0.26 m/s) | 2.7 m (0.27 m/s) | 3 m (0.3 m/s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ASPHALT | 56.2 | 33.3 | 28.2 | 32.5 | 31.4 | 30.6 | 28.8 | 25.9 |
| FLOORING | 39.4 | 28.5 | 19.2 | 24.9 | 24.3 | 23.7 | 22.0 | 19.5 |
| ICE | 33.9 | 27.8 | 19.8 | 27.4 | 26.5 | 25.9 | 23.6 | 20.7 |
| SANDY_LOAM | 52.9 | 37.3 | 35.7 | 32.1 | 30.8 | 29.6 | 28.5 | 25.6 |
| SNOW | 59.5 | 41.5 | 37.1 | 47.1 | 44.6 | 42.8 | 41.4 | 37.4 |
<!-- END NUMBERS distance_sensitivity -->

Table 5.13. The `forest_td` rate (A·s per metre, mean over seeds) if the planning distance were different. Only the column of the planning distance is frozen and used.

<!-- BEGIN NUMBERS weaknesses -->
- **Flooring is beyond the data.** No moving training segment reaches 2.5 m (the longest is 2.36 m). A forest does not continue a trend past its data: it repeats what it learned at the edge.
- **Asphalt near 2.5 m comes from a single recording** (2 segments between 2 and 3 m). The percentile check of Table 5.11 does not show this.
- **Ice near 2.5 m comes from a single recording** (39 segments between 2 and 3 m). The percentile check of Table 5.11 does not show this.
- **The rates jump.** Moving the planning distance from 2.3 to 2.4 m changes the snow rate from 37.1 to 47.1 A·s per metre. A forest predicts in steps.
- **Charge falls as distance rises** on asphalt and flooring (correlation -0.92 and -0.92). So covering less ground in a window does not mean using less charge.
- **The simpler `terrain_mean` has a lower moving MAE than `forest_td` on ice (7.58 against 11.27 A·s, n = 9) and sandy loam (3.13 against 3.62 A·s, n = 4).** These groups are small.
<!-- END NUMBERS weaknesses -->

A possible reason for charge falling with distance is that windows with a short distance contain harder manoeuvres or a different way of driving. We have **not** shown this.

## 5.9 What the final predictor does to the missions

The grid missions were generated before the predictor was frozen. Their budgets were set **from interim costs**, and a mission was kept only if the exact search found enough valid routes under those costs.

<!-- BEGIN NUMBERS budget_rule -->
The generator set the usable budget (allowance minus reserve) to about 1.3 times the cost of the cheapest route under interim costs, rounded up, with a reserve of 10 % of the allowance. It kept a mission only with at least 2 valid routes under those costs.
<!-- END NUMBERS budget_rule -->

<!-- BEGIN NUMBERS missions -->
| Mission | Route | Usable budget | Predicted cost | Valid (predicted) | Interim cost | Valid (interim) |
|---|---:|---:|---:|---:|---:|---:|
| grid3x3_s11_m0 | I H G D A B | 810 | 1487.0 | no | 1016.5 | no |
| grid3x3_s11_m0 | I H G D E B | 810 | 1493.5 | no | 795.1 | yes |
| grid3x3_s11_m0 | I H E D A B | 810 | 1564.6 | no | 617.8 | yes |
| grid3x3_s11_m1 | I H E D A | 1161 | 1080.5 | yes | 890.3 | yes |
| grid3x3_s11_m1 | I H E B A | 1161 | 1123.4 | yes | 1024.4 | yes |
| grid3x3_s11_m2 | I H E D | 1026 | 996.4 | yes | 909.9 | yes |
| grid3x3_s11_m2 | I H G D | 1026 | 1205.4 | no | 784.7 | yes |
| grid3x3_s11_m3 | I H E D A | 882 | 1338.9 | no | 677.9 | yes |
| grid3x3_s11_m3 | I H G D A | 882 | 1338.9 | no | 677.9 | yes |
<!-- END NUMBERS missions -->

Table 5.14. Every route through the waypoint and within the time limit on the **validation** missions (constructed scenarios), with its cost under the frozen predictor and under the interim rates, in A·s.

<!-- BEGIN NUMBERS feasibility -->
Under the frozen predictor, **2 of 4 validation missions have no feasible route** (m0 and m3). m1 has 2 valid route(s); the cheapest is I H E D A (interim: I H E D A). m2 has 1 valid route(s); the cheapest is I H E D (interim: I H G D). Among missions that stay feasible, the cheapest route changes on m2.
<!-- END NUMBERS feasibility -->

**Decision: the missions stay exactly as generated.** A budget is a given of the problem, in the same A·s proxy that both predictors estimate. Where the frozen predictor finds no route within budget, "no feasible route" is the correct answer and is reported as a result. We did not recalibrate budgets or edit scenario files, because that would adjust the missions to the model. We made this decision **after** seeing that some validation missions become infeasible. On such a mission the planner is correct only if it returns no route. That is easy to achieve, since the decoder rejects every over-budget route and random strings would also pass, so results on feasible and infeasible missions are reported separately.

**Why the interim costs were different.**

<!-- BEGIN NUMBERS interim -->
At the planning distance, the interim rates are below the frozen rates on asphalt (75 % lower), ice (37 % lower), sandy loam (2 % lower) and snow (21 % lower) and above them on flooring (6 % higher). The interim rule (`terrain_rate`) had a primary score of 37.17 A·s, the worst of all candidates. On moving validation segments as a whole it predicted 94 % of the measured total, so it priced too low overall, but not on every terrain (Table 5.15). It assumes that charge grows in proportion to distance, which these windows do not support.

| Model | All terrains | ASPHALT | FLOORING | ICE | SANDY_LOAM | SNOW |
|---|---:|---:|---:|---:|---:|---:|
| n | 74 | 10 | 39 | 9 | 4 | 12 |
| `terrain_rate` | 0.94 | 0.27 | 0.88 | 0.98 | 2.38 | 1.15 |
| `terrain_mean` | 1.02 | 0.78 | 1.15 | 1.15 | 0.99 | 0.92 |
| `linear_txd` | 1.05 | 1.26 | 1.04 | 1.20 | 0.96 | 0.90 |
| `forest_td` | 1.02 | 0.93 | 1.06 | 1.23 | 0.96 | 0.95 |
<!-- END NUMBERS interim -->

Table 5.15. Direction of the error on moving validation segments, at their own measured distances: total predicted charge divided by total measured charge. Below 1 means the model predicts too little. Added after seeing the scores.

**Sensitivity check.** We declared this table before computing it (commit `b0c5cc6`) and use it for no choice: the same missions and the same fixed budgets under other rates, with the exact classical search.

<!-- BEGIN NUMBERS sensitivity -->
`forest_td`, `linear_txd` and `terrain_mean` agree on the number of valid routes and on the cheapest valid route of every validation mission.

| Mission | Rates | Usable budget | Valid routes | Cheapest valid route | Cost |
|---|---:|---:|---:|---:|---:|
| grid3x3_s11_m0 | forest_td (frozen) | 810 | 0 | no feasible route | - |
| grid3x3_s11_m0 | linear_txd | 810 | 0 | no feasible route | - |
| grid3x3_s11_m0 | terrain_mean | 810 | 0 | no feasible route | - |
| grid3x3_s11_m0 | interim | 810 | 2 | I H E D A B | 617.8 |
| grid3x3_s11_m1 | forest_td (frozen) | 1161 | 2 | I H E D A | 1080.5 |
| grid3x3_s11_m1 | linear_txd | 1161 | 2 | I H E D A | 944.5 |
| grid3x3_s11_m1 | terrain_mean | 1161 | 2 | I H E D A | 1047.1 |
| grid3x3_s11_m1 | interim | 1161 | 2 | I H E D A | 890.3 |
| grid3x3_s11_m2 | forest_td (frozen) | 1026 | 1 | I H E D | 996.4 |
| grid3x3_s11_m2 | linear_txd | 1026 | 1 | I H E D | 883.0 |
| grid3x3_s11_m2 | terrain_mean | 1026 | 1 | I H E D | 1009.6 |
| grid3x3_s11_m2 | interim | 1026 | 2 | I H G D | 784.7 |
| grid3x3_s11_m3 | forest_td (frozen) | 882 | 0 | no feasible route | - |
| grid3x3_s11_m3 | linear_txd | 882 | 0 | no feasible route | - |
| grid3x3_s11_m3 | terrain_mean | 882 | 0 | no feasible route | - |
| grid3x3_s11_m3 | interim | 882 | 2 | I H E D A | 677.9 |
<!-- END NUMBERS sensitivity -->

Table 5.16. Valid routes and cheapest valid route per validation mission under different rates (A·s).

**The routing problem with predicted costs.** The QUBO has no budget term (Section 6.10). We repeated the exhaustive check of every bit string with the predicted costs. A mission passes if feasible routes exist and the lowest value of $H$ is a valid route, or if no route is feasible, in which case we report which rules the lowest value breaks.

<!-- BEGIN NUMBERS exhaustive -->
4 of 4 validation missions pass.

| Mission | Penalty weight A | Valid bit strings | Route(s) at the lowest H | Valid | Rules broken (infeasible mission) | Result |
|---|---:|---:|---:|---:|---:|---:|
| grid3x3_s11_m0 | 4186.8 | 0 of 8192 | I H G D A B | no | over budget | pass |
| grid3x3_s11_m1 | 3463.8 | 2 of 8192 | I H E D A | yes | - | pass |
| grid3x3_s11_m2 | 4378.4 | 1 of 8192 | I H E D | yes | - | pass |
| grid3x3_s11_m3 | 4602.7 | 0 of 8192 | I H G D A and I H E D A | no | over budget | pass |
<!-- END NUMBERS exhaustive -->

Table 5.17. Exhaustive check with predicted costs, frozen formulation. No quantum circuit is run here.

## 5.10 Limitations

- The target is a charge proxy in presumed units. It is not energy, and no battery saving has been measured.
- All data come from one ground robot on Earth.
- The model was chosen on validation, so its validation score is likely to look better than its score on new recordings. Compare it with the test errors in 5.11.
- Validation holds few segments on some terrains and rests on few recordings (Table 3.8 and Table 5.5).
- The rates hold only for the planned speed and window they were computed for, and they change sharply with that speed (Table 5.13).
- The model knows only terrain and distance. Turning, slope, payload and speed changes along an edge are not modelled.
- The budgets come from interim costs and the predictor from a different rule, so feasibility on these missions partly reflects that mismatch.

## 5.11 Test errors (stage 9)

Added after the evaluator was frozen and the test routes were saved. Nothing in 5.1 to 5.10 used these segments, and nothing was changed after seeing them.

<!-- BEGIN NUMBERS test_errors -->
| Model | Segments | Terrain | n | MAE A·s | RMSE A·s |
|---|---:|---:|---:|---:|---:|
| mean | all | ALL | 174 | 41.874 ± 0.000 | 60.685 ± 0.000 |
| mean | moving | ALL | 147 | 29.525 ± 0.000 | 38.812 ± 0.000 |
| distance | all | ALL | 174 | 40.997 ± 0.000 | 55.837 ± 0.000 |
| distance | moving | ALL | 147 | 30.805 ± 0.000 | 39.068 ± 0.000 |
| forest_td | all | ALL | 174 | 24.553 ± 0.099 | 37.420 ± 0.125 |
| forest_td | moving | ALL | 147 | 16.190 ± 0.072 | 23.572 ± 0.071 |

Table 5.18. TEST segment errors over all terrains (stage 9, after the freeze), mean and sample std over seeds 11, 23, 37. Per terrain: Table 10.17.
<!-- END NUMBERS test_errors -->

![Predicted against measured charge, test segments](../figures/pred_vs_ref_segments_test.svg)

Figure 5.1. Predicted (forest_td) against measured charge of every TEST segment.

## Sources

- QubitHUB, *Qiskit Fall Fest 2026, Challenge 1: Rover Energy Challenge* (challenge brief PDF), sections 4 and 5.
- BorealTC repository, branch `python`, folder `data/borealtc` (Section 3.1).
- scikit-learn, `RandomForestRegressor` and `LinearRegression`.
