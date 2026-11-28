"""Run QAOA on a scenario's QUBO and let its measured bit strings choose the route.

Final selection rule, fixed before any reference cost is looked at:
  1. decode every bit string measured from the final circuit;
  2. keep the valid ones (checked with predicted costs and mission rules);
  3. choose the lowest predicted cost; ties: shorter time, then node order;
  4. if none is valid, the mission is recorded as invalid.
No repair step is applied. The classical code only checks and ranks bit strings
that the circuit produced; it never adds a route of its own.
"""

from __future__ import annotations

import time
from itertools import product

import numpy as np
import pandas as pd
from qiskit.primitives import StatevectorSampler
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_algorithms import QAOA
from qiskit_algorithms.optimizers import COBYLA
from qiskit_algorithms.utils import algorithm_globals

from qff.qubo import (bits_from_label, build_qubo, decode, penalty_weight, variable_edges)
from qff.routes import NO_FEASIBLE_ROUTE
from qff.scenarios import Scenario


def decode_bits(scenario: Scenario, bits: list[int], edge_cost: dict):
    """Decode one list of 0/1 values (variable 0 first)."""
    edges = variable_edges(scenario)
    return decode(scenario, {e for e, bit in zip(edges, bits) if bit}, edge_cost)


def try_all_bit_strings(scenario: Scenario, edge_cost: dict, weight: float,
                        forbid_two_cycles: bool = False) -> tuple[int, float, list]:
    """Evaluate H on ALL 2^n bit strings (only possible because n is small).

    Returns (number of valid strings, lowest value of H, every string that has it).
    """
    program = build_qubo(scenario, edge_cost, weight, forbid_two_cycles)
    n = len(variable_edges(scenario))
    valid, best_h, minima = 0, float("inf"), []
    for bits in product((0, 1), repeat=n):
        h = program.objective.evaluate(list(bits))
        if h < best_h - 1e-6:
            best_h, minima = h, [list(bits)]
        elif h <= best_h + 1e-6:
            minima.append(list(bits))
        valid += decode_bits(scenario, list(bits), edge_cost).valid
    return valid, best_h, minima


def exhaustive_check(scenario: Scenario, edge_cost: dict, weight: float,
                     forbid_two_cycles: bool = False) -> dict:
    """A check on the formulation, not part of the planner: how many selections are
    valid, and is the lowest value of H a valid route?
    """
    valid, best_h, minima = try_all_bit_strings(scenario, edge_cost, weight, forbid_two_cycles)
    n = len(variable_edges(scenario))
    return {
        "bit_strings": 2 ** n,
        "valid_bit_strings": valid,
        "qubo_minimum": best_h,
        "qubo_minimum_count": len(minima),
        "qubo_minimum_is_valid": all(decode_bits(scenario, b, edge_cost).valid for b in minima),
    }


def judge_minimum(has_feasible_route: bool, minima: list[dict]) -> dict:
    """Pass or fail of the exhaustive check for one mission (stage 8 definition).

    `minima`: every bit string with the lowest H, each as {"valid": bool,
    "violations": [...]}. A mission passes if either
      (a) feasible routes exist and every minimum is a valid route, or
      (b) no feasible route exists. Then the minimum cannot be valid; its
          violations are reported, and whether the ONLY one is the budget (which
          is expected, because H has no budget term).
    """
    if not minima:
        raise ValueError("no minimum was given")
    all_valid = all(m["valid"] for m in minima)
    if has_feasible_route:
        return {"case": "a: feasible routes exist", "passes": all_valid}
    if any(m["valid"] for m in minima):
        raise ValueError("a minimum is a valid route although no feasible route exists")
    kinds = sorted({v for m in minima for v in m["violations"]})
    return {"case": f"b: {NO_FEASIBLE_ROUTE}", "passes": True, "minimum_violations": kinds,
            "only_violation_is_budget":
                all(list(m["violations"]) == ["over_budget"] for m in minima)}


def run_qaoa(scenario: Scenario, edge_cost: dict, settings: dict, seed: int) -> dict:
    """One QAOA solve. Returns the samples table, the chosen route, logs and timings."""
    clock = {}
    started = time.perf_counter()

    # ---- encoding: scenario -> QUBO -> Ising operator (sum of Z and ZZ terms) ----
    # .get(key, default): older settings without these keys behave as before.
    weight = penalty_weight(edge_cost, settings["penalty_margin"],
                            settings.get("penalty_scale", 1.0))
    aggregation = settings.get("aggregation", 1.0)
    if not 0 < aggregation <= 1:
        raise ValueError(f"aggregation must be above 0 and at most 1, got {aggregation}")
    forbid_two_cycles = settings.get("forbid_two_cycles", False)
    program = build_qubo(scenario, edge_cost, weight, forbid_two_cycles)
    operator, offset = program.to_ising()
    # Divide by the largest coefficient so the circuit angles have a sensible size.
    # Multiplying a function by a positive number does not move its minimum.
    scale = float(np.max(np.abs(operator.coeffs)))
    scaled = operator / scale
    clock["encoding_s"] = time.perf_counter() - started

    # ---- quantum optimization ----
    algorithm_globals.random_seed = seed
    rng = np.random.default_rng(seed)
    reps = settings["reps"]
    initial_point = rng.uniform(0, settings["initial_angle_max"], size=2 * reps)
    history = []

    def remember(count, parameters, energy, _metadata):
        """Called by QAOA after every evaluation of the circuit."""
        history.append({"evaluation": count, "energy_scaled": float(np.real(energy)),
                        **{f"angle_{i}": float(a) for i, a in enumerate(parameters)}})

    qaoa = QAOA(
        sampler=StatevectorSampler(default_shots=settings["shots"], seed=seed),
        optimizer=COBYLA(maxiter=settings["max_evaluations"]),
        reps=reps,
        initial_point=initial_point,
        callback=remember,
        # What number the optimizer tries to lower. 1.0: the average energy of all
        # shots. Below 1.0: CVaR ("conditional value at risk"), the average of
        # only the BEST share of the shots, for 0.25 the lowest-energy quarter. The
        # optimizer then rewards circuits that produce some very good strings and
        # ignores how bad the rest are. It changes only the training signal: the
        # final route is still picked from all measured strings.
        aggregation=aggregation,
        # The transpiler rewrites the circuit into a small set of basic gates, so
        # that depth and gate counts can be reported.
        transpiler=generate_preset_pass_manager(
            optimization_level=settings["transpiler_level"],
            basis_gates=settings["basis_gates"], seed_transpiler=seed),
    )
    started = time.perf_counter()
    result = qaoa.compute_minimum_eigenvalue(scaled)
    clock["qaoa_s"] = time.perf_counter() - started  # optimization + final sampling
    clock["optimizer_s"] = float(result.optimizer_time)
    circuit = result.optimal_circuit

    # ---- decoding: the measured strings of the final circuit ----
    started = time.perf_counter()
    edges = variable_edges(scenario)
    rows = []
    # result.eigenstate maps each measured bit string to its share of the shots.
    for label, share in result.eigenstate.items():
        bits = bits_from_label(label)
        d = decode_bits(scenario, bits, edge_cost)
        rows.append({
            "bitstring": label,
            "shots": round(share * settings["shots"]),
            "qubo_value": program.objective.evaluate(bits),
            "selected_edges": " ".join(f"{u}>{v}" for (u, v), bit in zip(edges, bits) if bit),
            "valid": d.valid,
            "violations": ";".join(d.violations),
            "walk": " ".join(d.walk),
            "cost_As": d.cost_As,
            "length_m": d.length_m,
            "time_s": d.time_s,
        })
    samples = (pd.DataFrame(rows).sort_values(["shots", "bitstring"], ascending=[False, True])
               .reset_index(drop=True))
    valid = samples[samples["valid"]]
    chosen = None
    if len(valid):
        order = valid.assign(c=valid["cost_As"].round(9), t=valid["time_s"].round(9))
        chosen = order.sort_values(["c", "t", "walk"]).iloc[0][samples.columns].to_dict()
    clock["decoding_s"] = time.perf_counter() - started

    return {
        "samples": samples,
        "chosen": chosen,
        "history": pd.DataFrame(history),
        "circuit": circuit,
        "timing": clock,
        "resources": {
            "qubits": circuit.num_qubits,
            "reps": reps,
            "depth": circuit.depth(),
            "two_qubit_gates": sum(1 for g in circuit.data if len(g.qubits) == 2
                                   and g.operation.name != "barrier"),
            "gate_counts": dict(sorted(circuit.count_ops().items())),
            "basis_gates": settings["basis_gates"],
            "optimizer": "COBYLA",
            "optimizer_evaluations": int(result.cost_function_evals),
            "circuit_executions": int(result.cost_function_evals) + 1,  # + final sampling
            "shots_per_execution": settings["shots"],
            "backend": "qiskit StatevectorSampler (noiseless simulator)",
        },
        "encoding": {
            "penalty_weight_A": weight,
            "sum_of_edge_costs": sum(edge_cost.values()),
            "ising_scale": scale,
            "ising_offset": float(offset),
            "pauli_terms": len(operator),
            "initial_point": initial_point.tolist(),
            "optimal_point": np.asarray(result.optimal_point).tolist(),
            # Written only when the term is on, so that files from runs without
            # it stay byte for byte the same when reproduced.
            **({"forbid_two_cycles": True} if forbid_two_cycles else {}),
        },
    }
