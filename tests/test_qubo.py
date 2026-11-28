"""Unit tests for the QUBO and the decoder, on tiny hand-checkable graphs.

These graphs test the code only and are never used for results.
"""

import sys
import unittest
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qff.qubo import (bits_from_label, build_qubo, decode, penalty_weight,  # noqa: E402
                      variable_edges)
from qff.scenarios import parse_scenario  # noqa: E402


def scenario(edges: list[tuple], waypoints=(), budget=1000, time_limit=1000):
    """Nodes on a line, 1 m apart in the order S, A, B, C, T."""
    names = ["S", "A", "B", "C", "T"]
    return parse_scenario({
        "name": "tiny",
        "nodes": {n: {"x": i, "y": 0} for i, n in enumerate(names)},
        "edges": [{"from": u, "to": v, "terrain": "ICE", "blocked": False} for u, v in edges],
        "mission": {"start": "S", "end": "T", "waypoints": list(waypoints),
                    "effort_budget_As": budget, "reserve_As": 0,
                    "time_limit_s": time_limit, "planned_speed_mps": 1}})


# S -> A -> T and S -> B -> T, plus a loop between B and C.
EDGES = [("S", "A"), ("A", "T"), ("S", "B"), ("B", "T"), ("B", "C"), ("C", "B")]
COST = {("S", "A"): 2.0, ("A", "T"): 2.0, ("S", "B"): 3.0, ("B", "T"): 3.0,
        ("B", "C"): 1.0, ("C", "B"): 1.0}


def hand_made_h(s, x: dict, weight: float) -> float:
    """H(x) written out directly from report equation 6.5."""
    m = s.mission
    total = sum(COST[e] * x[e] for e in x)
    for v in s.nodes:
        b = 1 if v == m.start else -1 if v == m.end else 0
        out = sum(x[e] for e in x if e[0] == v)
        into = sum(x[e] for e in x if e[1] == v)
        total += weight * (out - into - b) ** 2
    for w in m.waypoints:
        total += weight * (sum(x[e] for e in x if e[1] == w) - 1) ** 2
    return total


class QuboTests(unittest.TestCase):
    def test_penalty_weight_exceeds_total_cost(self):
        self.assertEqual(penalty_weight(COST, 1.0), 13.0)
        with self.assertRaises(ValueError):
            penalty_weight(COST, 0.0)

    def test_penalty_scale_multiplies_the_sum_only(self):
        # sum of COST = 12, so A = scale x 12 + margin
        self.assertEqual(penalty_weight(COST, 1.0, 1.0), penalty_weight(COST, 1.0))
        self.assertAlmostEqual(penalty_weight(COST, 1.0, 0.3), 4.6)
        self.assertAlmostEqual(penalty_weight(COST, 1.0, 0.1), 2.2)
        self.assertAlmostEqual(penalty_weight(COST, 2.0, 2.0), 26.0)
        for bad in (0.0, -0.1):
            with self.assertRaises(ValueError):
                penalty_weight(COST, 1.0, bad)

    def test_a_small_penalty_scale_can_make_an_invalid_string_the_minimum(self):
        # With A far below the costs, selecting nothing is cheaper than any route.
        s = scenario(EDGES)
        edges = variable_edges(s)
        program = build_qubo(s, COST, penalty_weight(COST, 0.01, 0.01))
        lowest = min(product((0, 1), repeat=len(edges)),
                     key=lambda bits: program.objective.evaluate(list(bits)))
        self.assertFalse(decode(s, {e for e, b in zip(edges, lowest) if b}, COST).valid)

    def test_qubo_equals_the_formula_for_every_bit_string(self):
        s = scenario(EDGES, waypoints=["A"])
        edges = variable_edges(s)
        program = build_qubo(s, COST, 13.0)
        operator, offset = program.to_ising()
        for bits in product((0, 1), repeat=len(edges)):
            expected = hand_made_h(s, dict(zip(edges, bits)), 13.0)
            self.assertAlmostEqual(program.objective.evaluate(list(bits)), expected)
        self.assertEqual(operator.num_qubits, len(edges))

    def test_ising_operator_matches_the_qubo_including_bit_order(self):
        s = scenario(EDGES, waypoints=["A"])
        program = build_qubo(s, COST, 13.0)
        operator, offset = program.to_ising()
        diagonal = operator.to_matrix().diagonal().real + offset
        n = len(variable_edges(s))
        for index in range(2 ** n):
            label = format(index, f"0{n}b")
            self.assertAlmostEqual(diagonal[index],
                                   program.objective.evaluate(bits_from_label(label)))

    def test_detached_cycle_through_a_waypoint_beats_the_valid_route(self):
        # Report section 6.8: waypoint C is only on the loop B<->C.
        s = scenario(EDGES, waypoints=["C"])
        edges = variable_edges(s)
        program = build_qubo(s, COST, 13.0)
        selection = {("S", "A"), ("A", "T"), ("B", "C"), ("C", "B")}
        h = program.objective.evaluate([int(e in selection) for e in edges])
        self.assertAlmostEqual(h, 6.0)  # no penalty at all, only the cost
        self.assertEqual(decode(s, selection, COST).violations,
                         ("detached_cycle", "missed_waypoint"))


class DecoderTests(unittest.TestCase):
    def check(self, selection, expected, **kwargs):
        d = decode(scenario(EDGES, **kwargs), set(selection), COST)
        self.assertEqual(d.violations, expected)
        return d

    def test_valid_route(self):
        d = self.check([("S", "A"), ("A", "T")], ())
        self.assertEqual((d.walk, d.cost_As, d.length_m), (("S", "A", "T"), 4.0, 4.0))

    def test_empty_selection(self):
        self.check([], ("broken_route",))

    def test_broken_route(self):
        self.check([("S", "A")], ("broken_route",))

    def test_branching(self):
        self.check([("S", "A"), ("S", "B")], ("branching", "other_unused_edges"))

    def test_cycle_touching_the_route(self):
        self.check([("S", "B"), ("B", "T"), ("B", "C"), ("C", "B")],
                   ("branching", "cycle_on_route", "other_unused_edges"))

    def test_detached_cycle(self):
        self.check([("S", "A"), ("A", "T"), ("B", "C"), ("C", "B")], ("detached_cycle",))

    def test_unused_edge(self):
        self.check([("S", "A"), ("A", "T"), ("B", "T")], ("other_unused_edges",))

    def test_missed_waypoint(self):
        self.check([("S", "A"), ("A", "T")], ("missed_waypoint",), waypoints=["B"])

    def test_budget_and_time(self):
        self.check([("S", "A"), ("A", "T")], ("over_budget", "over_time"),
                   budget=3, time_limit=3)

    def test_walk_that_loops_back(self):
        d = decode(scenario([("S", "A"), ("A", "S"), ("A", "T")]), {("S", "A"), ("A", "S")},
                   {("S", "A"): 1.0, ("A", "S"): 1.0})
        self.assertEqual(d.violations, ("cycle_on_route",))


if __name__ == "__main__":
    unittest.main()
