"""How long does one circuit execution take as the problem grows?

    python scripts/qaoa_timing_probe.py

TIMING ONLY. It builds throw-away random grids in memory to get QAOA circuits of
several sizes, runs each circuit a few times with random angles, and measures
the time. Nothing here is a route result.

A full QAOA solve costs about (optimizer evaluations + 1) circuit executions, so
the last columns estimate the solve time from the measured time per execution.

Writes results/dev/qaoa_timing_probe.csv and a run record.
"""

import statistics
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from qiskit.circuit.library import QAOAAnsatz
from qiskit.primitives import StatevectorSampler
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_aer.primitives import SamplerV2 as AerSampler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import interim_cost_per_m, interim_edge_costs  # noqa: E402
from qff.grids import random_grid  # noqa: E402
from qff.provenance import machine_specs, write_run_record  # noqa: E402
from qff.qubo import build_qubo, penalty_weight  # noqa: E402
from qff.scenarios import parse_scenario  # noqa: E402

SEED = 11
REPEATS = 3
EVALUATIONS = (50, 150)  # a typical early stop and our configured maximum
# (columns, rows, two_way_share, blocked_share) chosen to give 13, 16, 18, 20 variables
SIZES = [(3, 3, 0.25, 0.15), (3, 3, 0.50, 0.11), (3, 4, 0.25, 0.15), (3, 4, 0.35, 0.13)]


def main() -> None:
    settings = yaml.safe_load((ROOT / "configs/qaoa.yaml").read_text())
    grid_cfg = yaml.safe_load((ROOT / "configs/grids.yaml").read_text())
    per_m = interim_cost_per_m(ROOT / "results/dev/segments.csv")
    compiler = generate_preset_pass_manager(
        optimization_level=settings["transpiler_level"],
        basis_gates=settings["basis_gates"], seed_transpiler=SEED)

    rows = []
    for columns, rows_, two_way, blocked in SIZES:
        cfg = {**grid_cfg, "columns": columns, "rows": rows_,
               "two_way_share": two_way, "blocked_share": blocked}
        rng = np.random.default_rng(SEED)
        scenario = parse_scenario({"name": "probe", **random_grid(cfg, rng)})
        cost = interim_edge_costs(scenario, per_m)
        program = build_qubo(scenario, cost, penalty_weight(cost, settings["penalty_margin"]))
        operator, _ = program.to_ising()
        circuit = compiler.run(QAOAAnsatz(operator / float(np.max(np.abs(operator.coeffs))),
                                          reps=settings["reps"]))
        circuit.measure_all()
        angles = rng.uniform(0, 1, circuit.num_parameters)

        samplers = {"StatevectorSampler": StatevectorSampler(default_shots=settings["shots"], seed=SEED),
                    "Aer SamplerV2": AerSampler(default_shots=settings["shots"], seed=SEED)}
        for backend, sampler in samplers.items():
            times = []
            for _ in range(REPEATS):
                started = time.perf_counter()
                sampler.run([(circuit, angles)]).result()
                times.append(time.perf_counter() - started)
            per_run = statistics.median(times)
            rows.append({"qubits": circuit.num_qubits, "backend": backend,
                         "depth": circuit.depth(), "shots": settings["shots"],
                         "seconds_per_execution": round(per_run, 4),
                         **{f"est_solve_s_{n}_evals": round(per_run * (n + 1), 1)
                            for n in EVALUATIONS}})
            print(rows[-1], flush=True)

    table = pd.DataFrame(rows)
    table.to_csv(ROOT / "results/dev/qaoa_timing_probe.csv", index=False)
    print()
    print(table.to_string(index=False))
    write_run_record(ROOT, "scripts/qaoa_timing_probe.py",
                     configs=["configs/qaoa.yaml", "configs/grids.yaml"],
                     outputs=["results/dev/qaoa_timing_probe.csv"],
                     extra={"seed": SEED, "repeats": REPEATS, "machine": machine_specs()})


if __name__ == "__main__":
    main()
