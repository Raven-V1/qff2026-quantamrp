"""Unit tests for missions with NO feasible route, on a tiny graph. Runs no QAOA.

The graph and the numbers are made up to test the code. Nothing is used for results.
"""

import sys
import unittest
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import pandas as pd  # noqa: E402

from qff.metrics import (decode_counts, route_correct, routes_differ_in_cost,  # noqa: E402
                         run_metrics, summarize)
from qff.qaoa import judge_minimum, try_all_bit_strings  # noqa: E402
from qff.qubo import build_qubo, decode, penalty_weight, variable_edges  # noqa: E402
from qff.random_control import random_control, uniform_theory  # noqa: E402
from qff.routes import NO_FEASIBLE_ROUTE, best_route, feasible_routes  # noqa: E402
from qff.runs import build_summary  # noqa: E402
from qff.scenarios import parse_scenario  # noqa: E402
from qff.sweep import optimum_scores  # noqa: E402
from run_frozen_validation import METHODS, row_for, summary_rows  # noqa: E402


def graph(budget: float):
    """Two routes from S to T: S-A-T costs 4, S-T costs 5."""
    return parse_scenario({
        "name": "tiny",
        "nodes": {"S": {"x": 0, "y": 0}, "A": {"x": 1, "y": 1}, "T": {"x": 2, "y": 0}},
        "edges": [{"from": u, "to": v, "terrain": "ICE", "blocked": False}
                  for u, v in (("S", "A"), ("A", "T"), ("S", "T"))],
        "mission": {"start": "S", "end": "T", "waypoints": [], "effort_budget_As": budget,
                    "reserve_As": 0, "time_limit_s": 100, "planned_speed_mps": 1}})


COST = {("S", "A"): 2.0, ("A", "T"): 2.0, ("S", "T"): 5.0}
TOO_SMALL = graph(budget=3)   # below the cheapest route
ENOUGH = graph(budget=4)      # exactly the cheapest route


def bits(*edges) -> str:
    return "".join("1" if e in edges else "0" for e in reversed(variable_edges(TOO_SMALL)))


VIA_A, DIRECT = bits(("S", "A"), ("A", "T")), bits(("S", "T"))


def metrics(scenario, counts: dict) -> dict:
    return run_metrics(decode_counts(scenario, counts, COST), scenario, COST)


class InfeasibleTests(unittest.TestCase):
    def test_no_route_and_no_optimum(self):
        self.assertEqual(feasible_routes(TOO_SMALL, COST), [])
        self.assertIsNone(best_route(TOO_SMALL, COST))
        self.assertEqual(len(feasible_routes(TOO_SMALL)), 2)  # both are fine without budget
        self.assertEqual(best_route(ENOUGH, COST), ["S", "A", "T"])

    def test_metrics_record_it_and_returning_no_route_is_correct(self):
        m = metrics(TOO_SMALL, {VIA_A: 7, DIRECT: 3})
        self.assertEqual(m["status"], NO_FEASIBLE_ROUTE)
        self.assertEqual((m["shots"], m["valid_shots"], m["valid_fraction"]), (10, 0, 0.0))
        for name in ("optimum_route", "optimum_cost_As", "optimum_shots", "p_optimum",
                     "optimum_rank", "cost_preference"):
            self.assertIsNone(m[name], name)
        for key in ("route_a", "route_b"):
            self.assertFalse(m[key]["found"])
            self.assertIsNone(m[key]["route"])
            self.assertIsNone(m[key]["gap_percent"])
            self.assertIsNone(m[key]["is_optimum"])
            self.assertTrue(route_correct(m, key))
        self.assertFalse(routes_differ_in_cost(m))

    def test_returning_a_route_would_be_wrong(self):
        m = metrics(TOO_SMALL, {VIA_A: 1})
        m["route_a"]["found"] = True  # what a broken planner would claim
        self.assertFalse(route_correct(m, "route_a"))

    def test_samples_marked_valid_under_other_limits_are_rejected(self):
        wrong = decode_counts(ENOUGH, {VIA_A: 1}, COST)  # valid under the larger budget
        with self.assertRaises(ValueError):
            run_metrics(wrong, TOO_SMALL, COST)

    def test_feasible_results_keep_their_old_keys(self):
        m = metrics(ENOUGH, {VIA_A: 1})
        self.assertNotIn("status", m)
        self.assertTrue(route_correct(m, "route_a"))
        self.assertFalse(route_correct(metrics(ENOUGH, {DIRECT: 1}), "route_a"))  # no route
        self.assertNotIn("route_a_correct", summarize([m]))

    def test_summary_counts_the_two_kinds_of_mission_apart(self):
        s = summarize([metrics(ENOUGH, {VIA_A: 1}), metrics(TOO_SMALL, {VIA_A: 1})])
        self.assertEqual(s["route_a_is_optimum"], {"yes": 1, "n": 1})  # feasible one only
        self.assertEqual(s["route_a_correct"], {"yes": 2, "n": 2})
        self.assertEqual(s["no_feasible_route"], {"yes": 1, "n": 2})
        self.assertEqual(s["p_optimum"]["n"], 1)

    def test_optimum_scores_are_empty_not_true(self):
        # route B and the optimum are both None: that must not count as a match
        s = optimum_scores(metrics(TOO_SMALL, {VIA_A: 1}))
        self.assertEqual(set(s.values()), {None})

    def test_random_control_and_theory(self):
        control = random_control(TOO_SMALL, COST, qubits=3, shots=64, seeds=[11, 23, 37])
        self.assertEqual(control["summary"]["route_a_correct"], {"yes": 3, "n": 3})
        theory = uniform_theory(3, 0, {"final": 64})
        self.assertEqual((theory["valid_fraction"], theory["p_optimum"]), (0.0, None))
        self.assertEqual(theory["chance_to_sample_the_optimum_at_least_once"], {"final": None})

    def test_run_summary_records_it(self):
        """build_summary with a hand-made "planned" result instead of a QAOA run."""
        rows = []
        for label in (VIA_A, DIRECT):
            d = decode(TOO_SMALL, {e for e, c in zip(variable_edges(TOO_SMALL), reversed(label))
                                   if c == "1"}, COST)
            rows.append({"bitstring": label, "shots": 5, "valid": d.valid,
                         "violations": ";".join(d.violations), "cost_As": d.cost_As})
        planned = {"exact": None, "run": {"samples": pd.DataFrame(rows), "chosen": None,
                                          "resources": {"qubits": 3}, "encoding": {}}}
        summary = build_summary(TOO_SMALL, COST, 11, planned, None)
        self.assertEqual(summary["exact_optimum"]["status"], NO_FEASIBLE_ROUTE)
        self.assertIsNone(summary["exact_optimum"]["route"])
        self.assertEqual((summary["qaoa"]["status"], summary["qaoa"]["correct"]),
                         (NO_FEASIBLE_ROUTE, True))
        self.assertIsNone(summary["qaoa"]["cost_gap_vs_exact_percent"])
        self.assertIsNone(summary["samples"]["shots_on_exact_optimum"])
        self.assertEqual(summary["samples"]["violation_counts_shots"], {"over_budget": 10})

    def test_validation_tables_average_quality_over_feasible_runs_only(self):
        runs = pd.DataFrame(
            [row_for(mission, 11, method, 1, metrics(s, {VIA_A: 1}), 1.0)
             for mission, s in (("ok", ENOUGH), ("none", TOO_SMALL)) for method in METHODS])
        row = summary_rows(runs)[0]  # method qaoa, all missions
        self.assertEqual((row["n_runs"], row["n_runs_no_feasible_route"]), (2, 1))
        self.assertEqual((row["route_a_optimum_mean"], row["route_a_optimum_n"]), (1.0, 1))
        self.assertEqual(row["route_a_found_mean"], 1.0)
        self.assertEqual((row["route_a_correct_runs"], row["runtime_s_n"]), (2, 2))


class ExhaustiveCheckTests(unittest.TestCase):
    def test_h_has_no_budget_term(self):
        weight = penalty_weight(COST, margin=1.0)
        small = build_qubo(TOO_SMALL, COST, weight, True).objective
        large = build_qubo(graph(budget=1000), COST, weight, True).objective
        for x in product((0, 1), repeat=3):
            self.assertEqual(small.evaluate(list(x)), large.evaluate(list(x)))

    def test_minimum_of_an_infeasible_mission_breaks_only_the_budget(self):
        valid, _, minima = try_all_bit_strings(TOO_SMALL, COST, penalty_weight(COST, 1.0), True)
        self.assertEqual(valid, 0)
        described = []
        for x in minima:
            d = decode(TOO_SMALL, {e for e, b in zip(variable_edges(TOO_SMALL), x) if b}, COST)
            described.append({"valid": d.valid, "violations": list(d.violations)})
        verdict = judge_minimum(False, described)
        self.assertTrue(verdict["passes"])
        self.assertTrue(verdict["only_violation_is_budget"])
        self.assertEqual(verdict["minimum_violations"], ["over_budget"])

    def test_the_two_pass_cases(self):
        ok = {"valid": True, "violations": []}
        broken = {"valid": False, "violations": ["detached_cycle", "over_budget"]}
        self.assertTrue(judge_minimum(True, [ok])["passes"])
        self.assertFalse(judge_minimum(True, [ok, broken])["passes"])
        verdict = judge_minimum(False, [broken])
        self.assertTrue(verdict["passes"])
        self.assertFalse(verdict["only_violation_is_budget"])
        with self.assertRaises(ValueError):
            judge_minimum(False, [ok])


if __name__ == "__main__":
    unittest.main()
