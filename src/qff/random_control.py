"""CONTROL BASELINE: uniform random bit strings. This is not data about anything.

It answers one question: how well would we do if the quantum circuit were
replaced by coin flips? Every bit is 0 or 1 with probability one half, so all
2^n bit strings are equally likely. The strings are then decoded by the same
decoder and scored by the same metrics as the QAOA samples (qff.metrics).
"""

from __future__ import annotations

import numpy as np

from qff.metrics import decode_counts, run_metrics, summarize
from qff.routes import NO_FEASIBLE_ROUTE
from qff.scenarios import Scenario

CONTROL_NOTE = "CONTROL BASELINE: uniform random bit strings, not data"


def random_counts(qubits: int, shots: int, seed: int) -> dict[str, int]:
    """Draw `shots` random bit strings of length `qubits` and count each one.

    With the same seed and length, a smaller draw is the beginning of a larger
    one, so the two shot budgets of one seed are not independent of each other.
    """
    rng = np.random.default_rng(seed)
    # A uniformly random whole number from 0 to 2^n - 1, written in binary, is
    # the same thing as n independent coin flips.
    numbers = rng.integers(0, 2 ** qubits, size=shots)
    values, counts = np.unique(numbers, return_counts=True)
    # format(5, "04b") -> "0101": binary, padded with zeros to the full width
    return {format(int(v), f"0{qubits}b"): int(c) for v, c in zip(values, counts)}


def random_control(scenario: Scenario, edge_cost: dict, qubits: int, shots: int,
                   seeds: list[int]) -> dict:
    """One random draw of `shots` strings per seed, with metrics, mean and std."""
    per_seed = {}
    for seed in seeds:
        samples = decode_counts(scenario, random_counts(qubits, shots, seed), edge_cost)
        per_seed[str(seed)] = run_metrics(samples, scenario, edge_cost)
    return {"note": CONTROL_NOTE, "shots": shots, "seeds": list(seeds),
            "per_seed": per_seed, "summary": summarize(list(per_seed.values()))}


def uniform_theory(qubits: int, valid_routes: int, shot_budgets: dict[str, int],
                   optimal_routes: int = 1) -> dict:
    """What coin flips give on average, worked out exactly (no random numbers).

    Each valid route is exactly one of the 2^n strings, so with several routes of
    optimal cost, several strings count as the optimum. The chance to see at least
    one of them in N shots is 1 - (chance to miss all of them N times).
    """
    one = 1 / 2 ** qubits  # chance of one given string in one shot
    if valid_routes == 0:  # no feasible route: there is no optimum to hit
        return {"status": NO_FEASIBLE_ROUTE, "valid_fraction": 0.0, "p_optimum": None,
                "chance_to_sample_the_optimum_at_least_once": dict.fromkeys(shot_budgets)}
    p = optimal_routes * one
    return {"valid_fraction": valid_routes * one, "p_optimum": p,
            "chance_to_sample_the_optimum_at_least_once":
                {name: 1 - (1 - p) ** shots for name, shots in shot_budgets.items()}}
