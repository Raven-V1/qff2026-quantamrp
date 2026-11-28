"""Unit tests for the sample metrics and the random control, on a tiny graph.

The graph and the shot counts are made up to test the code. They are never used
for results.
"""

import sys
import unittest
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qff.metrics import decode_counts, run_metrics, summarize  # noqa: E402
from qff.qubo import variable_edges  # noqa: E402
from qff.random_control import random_counts, uniform_theory  # noqa: E402
from qff.routes import feasible_routes  # noqa: E402
from qff.scenarios import parse_scenario  # noqa: E402

# Three routes from S to T: via A, via B, and direct. A is placed off the line,
# so S-A-T takes longer than S-B-T.
NODES = {"S": (0, 0), "A": (1, 2), "B": (1, 0), "T": (2, 0)}
EDGES = [("S", "A"), ("A", "T"), ("S", "B"), ("B", "T"), ("S", "T")]
SCENARIO = parse_scenario({
    "name": "tiny",
    "nodes": {name: {"x": x, "y": y} for name, (x, y) in NODES.items()},
    "edges": [{"from": u, "to": v, "terrain": "ICE", "blocked": False} for u, v in EDGES],
    "mission": {"start": "S", "end": "T", "waypoints": [], "effort_budget_As": 100,
                "reserve_As": 0, "time_limit_s": 100, "planned_speed_mps": 1}})
# Route costs: S A T = 4, S B T = 6, S T = 10. Average over the three = 20/3.
COST = {("S", "A"): 2.0, ("A", "T"): 2.0, ("S", "B"): 3.0, ("B", "T"): 3.0, ("S", "T"): 10.0}


def bits(*edges) -> str:
    """The bit string that selects exactly these edges (variable 0 rightmost)."""
    return "".join("1" if e in edges else "0" for e in reversed(variable_edges(SCENARIO)))


VIA_A = bits(("S", "A"), ("A", "T"))
VIA_B = bits(("S", "B"), ("B", "T"))
DIRECT = bits(("S", "T"))
NOTHING = bits()  # invalid: broken route


def metrics(counts: dict, cost: dict = COST) -> dict:
    return run_metrics(decode_counts(SCENARIO, counts, cost), SCENARIO, cost)


class MetricsTests(unittest.TestCase):
    def test_all_numbers_on_one_small_table(self):
        m = metrics({VIA_A: 2, VIA_B: 5, DIRECT: 3, NOTHING: 10})
        self.assertEqual((m["shots"], m["valid_shots"], m["valid_fraction"]), (20, 10, 0.5))
        self.assertEqual((m["optimum_route"], m["optimum_shots"], m["p_optimum"]),
                         ("S A T", 2, 0.1))
        a, b = m["route_a"], m["route_b"]
        self.assertEqual((a["route"], a["gap_percent"], a["is_optimum"]), ("S A T", 0.0, True))
        self.assertEqual((b["route"], b["shots"], b["is_optimum"]), ("S B T", 5, False))
        self.assertAlmostEqual(b["gap_percent"], 50.0)  # 6 is 50 % more than 4
        self.assertEqual(m["optimum_rank"], 3)          # two routes have more shots
        self.assertEqual((m["valid_routes_total"], m["valid_routes_sampled"]), (3, 3))
        # per shot: (2x4 + 5x6 + 3x10) / 10 = 6.8; per route: 20/3; ratio 1.02
        self.assertAlmostEqual(m["cost_preference"], 1.02)

    def test_route_table_is_sorted_by_cost_and_keeps_unsampled_routes(self):
        m = metrics({DIRECT: 3, VIA_A: 1})
        self.assertEqual([(r["route"], r["cost_As"], r["shots"]) for r in m["routes"]],
                         [("S A T", 4.0, 1), ("S B T", 6.0, 0), ("S T", 10.0, 3)])
        self.assertEqual(m["valid_routes_sampled"], 2)

    def test_most_frequent_tie_goes_to_the_cheaper_route(self):
        # listed with the expensive one first, so file order cannot decide
        m = metrics({VIA_B: 4, VIA_A: 4})
        self.assertEqual(m["route_b"]["route"], "S A T")
        self.assertEqual(m["optimum_rank"], 1)  # equal counts share the better rank

    def test_tie_between_two_non_optimal_routes(self):
        m = metrics({DIRECT: 5, VIA_B: 5, VIA_A: 1})
        self.assertEqual(m["route_b"]["route"], "S B T")
        self.assertEqual(m["optimum_rank"], 3)

    def test_cheapest_tie_goes_to_the_shorter_time(self):
        same = {**COST, ("S", "B"): 2.0, ("B", "T"): 2.0}  # both detours cost 4
        m = metrics({VIA_A: 9, VIA_B: 1}, same)
        self.assertEqual(m["route_a"]["route"], "S B T")  # shorter, although A < B
        self.assertEqual(m["optimum_route"], "S B T")
        self.assertEqual(m["route_b"]["route"], "S A T")  # more shots still win for B
        self.assertEqual(m["route_b"]["gap_percent"], 0.0)
        self.assertFalse(m["route_b"]["is_optimum"])      # same cost, different route

    def test_cost_preference_values(self):
        # every route equally often: no preference
        self.assertAlmostEqual(metrics({VIA_A: 7, VIA_B: 7, DIRECT: 7})["cost_preference"], 1.0)
        # only the cheapest: 4 / (20/3) = 0.6
        self.assertAlmostEqual(metrics({VIA_A: 3, NOTHING: 3})["cost_preference"], 0.6)
        # only the most expensive: 10 / (20/3) = 1.5
        self.assertAlmostEqual(metrics({DIRECT: 3})["cost_preference"], 1.5)

    def test_optimum_never_sampled(self):
        m = metrics({VIA_B: 1, DIRECT: 8})
        self.assertEqual((m["optimum_shots"], m["optimum_rank"]), (0, None))
        self.assertEqual(m["route_a"]["route"], "S B T")
        self.assertAlmostEqual(m["route_a"]["gap_percent"], 50.0)
        self.assertEqual(m["route_b"]["route"], "S T")
        self.assertAlmostEqual(m["route_b"]["gap_percent"], 150.0)

    def test_no_valid_sample(self):
        m = metrics({NOTHING: 8})
        self.assertEqual((m["valid_fraction"], m["p_optimum"]), (0.0, 0.0))
        for key in ("route_a", "route_b"):
            self.assertEqual((m[key]["found"], m[key]["route"], m[key]["gap_percent"]),
                             (False, None, None))
        self.assertIsNone(m["cost_preference"])
        self.assertIsNone(m["optimum_rank"])

    def test_route_list_equals_the_exhaustive_check(self):
        n = len(variable_edges(SCENARIO))
        every = {format(i, f"0{n}b"): 1 for i in range(2 ** n)}
        table = decode_counts(SCENARIO, every, COST)
        valid_walks = sorted(table[table["valid"]]["walk"])
        self.assertEqual(valid_walks,
                         sorted(" ".join(r) for r in feasible_routes(SCENARIO, COST)))
        self.assertAlmostEqual(run_metrics(table, SCENARIO, COST)["cost_preference"], 1.0)

    def test_wrong_length_bit_string_is_rejected(self):
        with self.assertRaises(ValueError):
            decode_counts(SCENARIO, {"101": 1}, COST)

    def test_summary_over_seeds_skips_missing_values_and_counts_them(self):
        s = summarize([metrics({VIA_B: 1}), metrics({VIA_A: 1}), metrics({NOTHING: 1})])
        gap = s["route_a_gap_percent"]
        self.assertEqual(gap["n"], 2)                  # the third seed has no route
        self.assertAlmostEqual(gap["mean"], 25.0)      # (50 + 0) / 2
        self.assertAlmostEqual(gap["std"], 35.355339, places=5)  # sample std
        self.assertEqual(s["route_a_found"], {"yes": 2, "n": 3})
        self.assertEqual(s["route_a_is_optimum"], {"yes": 1, "n": 3})
        self.assertAlmostEqual(s["valid_fraction"]["mean"], 2 / 3)
        self.assertIsNone(summarize([metrics({VIA_A: 1})])["p_optimum"]["std"])


class RandomControlTests(unittest.TestCase):
    def test_shot_total_width_and_reproducibility(self):
        first = random_counts(5, 1000, seed=11)
        self.assertEqual(sum(first.values()), 1000)
        self.assertTrue(all(len(label) == 5 and set(label) <= {"0", "1"} for label in first))
        self.assertEqual(first, random_counts(5, 1000, seed=11))
        self.assertNotEqual(first, random_counts(5, 1000, seed=23))

    def test_every_string_appears_with_enough_shots(self):
        expected = {"".join(p) for p in product("01", repeat=3)}
        self.assertEqual(set(random_counts(3, 1000, seed=37)), expected)

    def test_exact_theory(self):
        t = uniform_theory(2, valid_routes=3, shot_budgets={"two": 2})
        self.assertEqual((t["valid_fraction"], t["p_optimum"]), (0.75, 0.25))
        # chance to see it at least once in 2 shots: 1 - (3/4)^2
        self.assertAlmostEqual(t["chance_to_sample_the_optimum_at_least_once"]["two"], 0.4375)


if __name__ == "__main__":
    unittest.main()
