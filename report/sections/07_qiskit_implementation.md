# 7. Qiskit implementation

> Draft. How the formulation of Section 6 runs in code, what it costs, and how a run can be traced and repeated. The planner is frozen at commit `4fba9b0`. The route graphs are constructed scenarios, not real geographic paths. Nothing here is evidence of a quantum advantage. Tables and the code excerpt are written by `scripts/report_numbers_setup.py`.

## 7.1 Software

<!-- BEGIN NUMBERS versions -->
| Component | Version used | `requirements.txt` | `requirements-lock.txt` |
|---|---:|---:|---:|
| Python | 3.12.16 | - | - |
| numpy | 2.5.5 | - | 2.5.5 |
| pandas | 3.1.1 | - | 3.1.1 |
| scikit-learn | 1.9.1 | - | 1.9.1 |
| pyyaml | 6.0.4 | - | 6.0.4 |
| networkx | 3.7 | - | 3.7 |
| matplotlib | 3.11.2 | - | 3.11.2 |
| qiskit | 2.6.2 | 2.6.2 | 2.6.2 |
| qiskit-aer | 0.18.4 | 0.18.4 | 0.18.4 |
| qiskit-optimization | 0.7.0 | 0.7.0 | 0.7.0 |
| qiskit-algorithms | 0.4.0 | 0.4.0 | 0.4.0 |

Table 7.1. Software of the test planning run (`evidence/runs/20261128T223925Z_plan_missions.json`, clean commit `56147ad`, platform Linux-7.0.0-43-generic-x86_64-with-glibc2.39). The last two columns are the versions pinned in those files. The saved `check_repro.py` run reports 9 checks: 0 FAIL, 0 WARN.
<!-- END NUMBERS versions -->

Software versions are listed in Section 12. The planner uses **noiseless statevector simulation (Qiskit `StatevectorSampler`)**: the quantum state is computed exactly and shots are then drawn from it. No reason for this choice was recorded. At 12 to 13 qubits without a noise model it samples the ideal output distribution. The planner has used this sampler since its first version (commit `067472d`, November 27, 16:41 CST), before any planner result. `qiskit-aer` is pinned and installed, but the planner does not use it; only the installation test (`scripts/smoke_test.py`) and an optional timing script (`scripts/qaoa_timing_probe.py`) import it.

## 7.2 Building the QUBO

<!-- BEGIN APPENDIX code_map -->
| Step | Function or class | File |
|---|---|---|
| One variable per allowed edge | `variable_edges` | `src/qff/qubo.py` |
| Penalty weight $A$ | `penalty_weight` | `src/qff/qubo.py` |
| Pairs of opposite edges | `opposite_pairs` | `src/qff/qubo.py` |
| Cost, flow and waypoint rules, two-node-loop term | `build_qubo`, using `QuadraticProgram` and `LinearEqualityToPenalty` from `qiskit-optimization` | `src/qff/qubo.py` |
| Conversion to an Ising operator | `QuadraticProgram.to_ising`, called in `run_qaoa` | `src/qff/qaoa.py` |
| Bit string to bits (Qiskit puts qubit 0 on the right) | `bits_from_label` | `src/qff/qubo.py` |
| Route rules, budget and time | `decode` | `src/qff/qubo.py` |
| Check of all bit strings | `exhaustive_check`, `try_all_bit_strings`, `judge_minimum` | `src/qff/qaoa.py` |

Table 7.A. Where each step of Section 6 lives.
<!-- END APPENDIX code_map -->

The rules are first written as equality constraints; the converter replaces each one by $A$ times the square of its violation, which is the penalty of Equation 6.5. The frozen settings (Table 6.4) are a penalty scale of 1.0 (so $A$ exceeds the sum of all edge costs), an aggregation of 1.0 (the optimizer lowers the average over all shots) and `forbid_two_cycles` on. Before the circuit is built, the operator is divided by its largest coefficient, which keeps the angles at a sensible size and does not move the minimum.

**The two-node-loop penalty is a fix of the formulation.** The validation sweep showed that the lowest value of $H$ could be a route plus a loop that goes to a waypoint and straight back (Section 6.8). The added term is zero for every valid route, needs no extra qubit and leaves the penalty argument of Section 6.7 intact. It changes only which invalid selections are penalized. We added it **after seeing the validation results** (commit `1a1c397`), before the planner was frozen.

**There is no budget or time term in the QUBO.** After measurement, `decode` follows the selected edges from the start and checks the route rules, the waypoint, the budget and the time limit (Sections 6.9 and 6.10). A selection that breaks any rule is rejected; nothing is repaired.

## 7.3 The QAOA run

<!-- BEGIN NUMBERS settings -->
| Setting | Value |
|---|---|
| `reps` | 2 |
| `max_evaluations` | 150 |
| `shots` | 4096 |
| `initial_angle_max` | 1.0 |
| `penalty_margin` | 1.0 |
| `penalty_scale` | 1.0 |
| `forbid_two_cycles` | true |
| `aggregation` | 1.0 |
| `transpiler_level` | 1 |
| `basis_gates` | rz, sx, x, cx |
| seeds | 11, 23, 37 |

Table 7.2. Frozen planner settings (`configs/qaoa.yaml`, commit `4fba9b0`).
<!-- END NUMBERS settings -->

`reps` is the number of cost and mixer layers, and the classical optimizer is COBYLA. After the optimization the circuit is sampled once more with the tuned angles, so one solve uses one circuit execution per optimizer evaluation plus one. Each seed (11, 23, 37) sets four sources of randomness: the Qiskit algorithms generator, the NumPy generator that draws the starting angles, the sampler and the transpiler.

<!-- BEGIN NUMBERS excerpt -->
From `src/qff/qaoa.py`, lines 127 to 150, function `run_qaoa`. Full-line comments are left out.

```python
qaoa = QAOA(
    sampler=StatevectorSampler(default_shots=settings["shots"], seed=seed),
    optimizer=COBYLA(maxiter=settings["max_evaluations"]),
    reps=reps,
    initial_point=initial_point,
    callback=remember,
    aggregation=aggregation,
    transpiler=generate_preset_pass_manager(
        optimization_level=settings["transpiler_level"],
        basis_gates=settings["basis_gates"], seed_transpiler=seed),
)
started = time.perf_counter()
result = qaoa.compute_minimum_eigenvalue(scaled)
clock["qaoa_s"] = time.perf_counter() - started  # optimization + final sampling
clock["optimizer_s"] = float(result.optimizer_time)
circuit = result.optimal_circuit
```
<!-- END NUMBERS excerpt -->

## 7.4 From measured strings to a route

Only bit strings measured from the final circuit are candidates. Each is decoded and checked against the predicted costs and the mission rules.

- **Route A, the planner's answer** (`run_qaoa`): the valid route with the lowest predicted cost; ties go to the shorter time, then to the node names in alphabetical order.
- **Route B** (`run_metrics` in `src/qff/metrics.py`): the valid route measured most often; ties go to the lower cost, then the shorter time, then the node names. It is reported beside route A and never replaces it.
- **No route.** If no measured string is valid, the row says `no valid sample`, or `no feasible route` when no route can satisfy the mission under those costs (`route_row` in `src/qff/planning.py`). The classical code never adds a route that the circuit did not produce.

**Uniform random control** (`src/qff/random_control.py`). The same number of qubits, but every bit is a fair coin flip, drawn with the same seed. It is scored by the same decoder at two budgets: as many strings as the final measurement, and as many as the planner used in all its circuit executions on that mission and seed. With one seed, the smaller draw is the beginning of the larger one, so the two budgets are not independent.

The exact classical planners (`best_route` in `src/qff/routes.py`) list every route that visits no node twice, keep those that satisfy the rules, and return the cheapest.

## 7.5 Circuit cost

The circuit sizes and times of the test runs are summarised in Table 10.E.

<!-- BEGIN NUMBERS resources -->
| Mission | Qubits | Pauli terms | Depth | Two-qubit gates | Evaluations (seeds 11, 23, 37) | Mean time s | Time range s |
|---|---:|---:|---:|---:|---:|---:|---:|
| grid3x3_s23_m0 | 13 | 39 | 85 | 104 | 41, 52, 67 | 14.1 | 11.6 to 16.6 |
| grid3x3_s23_m1 | 13 | 39 | 76 | 104 | 36, 58, 62 | 13.4 | 10.3 to 15.2 |
| grid3x3_s23_m2 | 13 | 40 | 82 | 108 | 40, 55, 42 | 12.0 | 11.1 to 13.5 |
| grid3x3_s23_m3 | 13 | 40 | 82 | 108 | 39, 43, 65 | 14.1 | 11.1 to 17.8 |
| grid3x3_s37_m0 | 13 | 39 | 76 | 104 | 42, 52, 47 | 12.3 | 11.5 to 13.1 |
| grid3x3_s37_m1 | 13 | 45 | 100 | 128 | 48, 50, 37 | 13.7 | 12.3 to 14.9 |
| grid3x3_s37_m2 | 13 | 36 | 73 | 92 | 38, 62, 52 | 12.7 | 10.3 to 14.9 |
| grid3x3_s37_m3 | 13 | 41 | 91 | 112 | 37, 45, 58 | 11.9 | 10.1 to 14.9 |
| showcase | 12 | 38 | 91 | 104 | 43, 62, 42 | 9.0 | 8.1 to 10.6 |

Table 7.3. Circuit cost of the 27 test runs, from `results/test/runs/`. Time is end to end (encoding, optimization, final sampling, decoding): total 340 s on Intel(R) Core(TM) i3-7020U CPU @ 2.30GHz, 4 logical cores, 7.7 GB memory. Times differ between runs. Every run is listed in Table 10.18.
<!-- END NUMBERS resources -->

<!-- BEGIN NUMBERS memory -->
Peak memory: 1,717,821,440 bytes (1.60 GiB), the highest value recorded for the whole terminal session's Linux control group when the test planning had finished. It is an upper bound that includes other programs of that session, not a measurement of the planner alone. Out-of-memory kills: 0. Source: `evidence/logs/stage9_step2_20261128T223132Z.log`.
<!-- END NUMBERS memory -->

## 7.6 Provenance and repetition

- **Run records** (`src/qff/provenance.py`). The pipeline scripts that produce results write a file to `evidence/runs/` with the repository commit and whether it had uncommitted changes, the dataset commit, Python and package versions, and SHA-256 fingerprints of the configuration files it read and the outputs it wrote.
- **`scripts/check_repro.py`** checks the seeds, the pinned package versions, the dataset commit and the dataset file fingerprints, and exits with an error if any differs.
- **`scripts/run_all.sh`** runs the development pipeline in order, stops at the first failure and saves the console output to `evidence/logs/`. It does not run the test commands of stage 9: those were run by hand, in the order given in the README. It does regenerate earlier outputs that use interim costs, including those of test missions.
- **`scripts/reproduce_stage9.py`** repeats the test commands and the frozen validation runs in a throwaway clone and compares the files.

<!-- BEGIN NUMBERS reproduction -->
| Files compared | Identical | Identical except commit or run time fields | Run times, not compared | Different |
|---|---:|---:|---:|---:|
| Stage 9 outputs | 193 | 0 | 33 | 0 |
| Frozen validation QAOA runs | 48 | 14 | 12 | 0 |

Table 7.4. Repetition in a fresh clone with `scripts/reproduce_stage9.py` (`evidence/logs/reproduce_stage9_20261128T224543Z.log`). Same laptop and environment.
<!-- END NUMBERS reproduction -->

## Sources

- Repository files named in the text.
- Qiskit, Qiskit Aer, qiskit-optimization and qiskit-algorithms (versions in Table 7.1).
