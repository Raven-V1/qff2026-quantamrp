"""Checks on the planner settings, with tiny QAOA runs on a hand-made graph.

The graph tests the code only and is never used for results.
"""

import sys
import unittest
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qff.qaoa import run_qaoa  # noqa: E402
from qff.runs import build_summary, plan  # noqa: E402
from qff.scenarios import parse_scenario  # noqa: E402

SCENARIO = parse_scenario({
    "name": "tiny",
    "nodes": {n: {"x": i, "y": 0} for i, n in enumerate("SAT")},
    "edges": [{"from": u, "to": v, "terrain": "ICE", "blocked": False}
              for u, v in (("S", "A"), ("A", "T"), ("S", "T"))],
    "mission": {"start": "S", "end": "T", "waypoints": [], "effort_budget_As": 100,
                "reserve_As": 0, "time_limit_s": 100, "planned_speed_mps": 1}})
COST = {("S", "A"): 1.0, ("A", "T"): 1.0, ("S", "T"): 5.0}
OLD = {"reps": 1, "max_evaluations": 10, "shots": 256, "initial_angle_max": 1.0,
       "penalty_margin": 1.0, "transpiler_level": 1, "basis_gates": ["rz", "sx", "x", "cx"]}


class SettingsTests(unittest.TestCase):
    def setUp(self):
        # qiskit_algorithms triggers Qiskit's own deprecation notices; hide them
        # here so that the test output (and the run_all log) stays readable.
        quiet = warnings.catch_warnings()
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)
        warnings.simplefilter("ignore", DeprecationWarning)

    def test_default_values_reproduce_a_run_without_the_new_keys(self):
        old = run_qaoa(SCENARIO, COST, OLD, seed=11)
        new = run_qaoa(SCENARIO, COST, {**OLD, "penalty_scale": 1.0, "aggregation": 1.0}, seed=11)
        self.assertTrue(old["samples"].equals(new["samples"]))
        self.assertTrue(old["history"].equals(new["history"]))

    def test_summary_counts_shots_on_every_minimum_cost_route(self):
        tie = {("S", "A"): 1.0, ("A", "T"): 1.0, ("S", "T"): 2.0}  # both routes cost 2
        planned = plan(SCENARIO, tie, OLD, seed=11)
        samples = planned["run"]["samples"]
        shots = samples[samples["valid"]].set_index("walk")["shots"]
        self.assertTrue({"S A T", "S T"} <= set(shots.index))  # both were measured
        summary = build_summary(SCENARIO, tie, 11, planned, None)
        self.assertEqual(summary["samples"]["shots_on_exact_optimum"], int(shots.sum()))

    def test_two_cycle_setting_reaches_the_run(self):
        both_ways = parse_scenario({
            "name": "tiny",
            "nodes": {n: {"x": i, "y": 0} for i, n in enumerate("SAT")},
            "edges": [{"from": u, "to": v, "terrain": "ICE", "blocked": False}
                      for u, v in (("S", "A"), ("A", "S"), ("A", "T"))],
            "mission": {"start": "S", "end": "T", "waypoints": [], "effort_budget_As": 100,
                        "reserve_As": 0, "time_limit_s": 100, "planned_speed_mps": 1}})
        cost = {("S", "A"): 1.0, ("A", "S"): 1.0, ("A", "T"): 1.0}
        off = run_qaoa(both_ways, cost, OLD, seed=11)
        explicit_off = run_qaoa(both_ways, cost, {**OLD, "forbid_two_cycles": False}, seed=11)
        on = run_qaoa(both_ways, cost, {**OLD, "forbid_two_cycles": True}, seed=11)
        self.assertTrue(off["samples"].equals(explicit_off["samples"]))
        self.assertNotIn("forbid_two_cycles", off["encoding"])
        self.assertTrue(on["encoding"]["forbid_two_cycles"])
        # A = 3 + 1 = 4. Selecting S>A, A>S, A>T breaks only flow rules without the
        # term; with it, the same bit string costs exactly A more.
        def value(run):
            return run["samples"].set_index("bitstring").loc["111", "qubo_value"]
        self.assertAlmostEqual(value(on) - value(off), 4.0)

    def test_new_settings_reach_the_run(self):
        run = run_qaoa(SCENARIO, COST, {**OLD, "penalty_scale": 0.5, "aggregation": 0.25}, seed=11)
        self.assertAlmostEqual(run["encoding"]["penalty_weight_A"], 0.5 * 7 + 1)
        plain = run_qaoa(SCENARIO, COST, {**OLD, "penalty_scale": 0.5}, seed=11)
        # Same starting angles, so the first score differs only through CVaR:
        # the average of the best quarter cannot be above the average of everything.
        self.assertLess(run["history"]["energy_scaled"].iloc[0],
                        plain["history"]["energy_scaled"].iloc[0])

    def test_impossible_aggregation_is_rejected(self):
        for bad in (0.0, 1.5, -0.1):
            with self.assertRaises(ValueError):
                run_qaoa(SCENARIO, COST, {**OLD, "aggregation": bad}, seed=11)


if __name__ == "__main__":
    unittest.main()
