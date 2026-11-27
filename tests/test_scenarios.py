"""Unit tests for scenario loading, checks and the exact route search.

Run from the repo root:  python -m unittest discover tests

The graphs here are tiny and hand-checkable. They exist only to test the code
and are never used for results.
"""

import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qff.routes import best_route, feasible_routes, route_cost, route_length_m  # noqa: E402
from qff.scenarios import ScenarioError, load_scenario, parse_scenario, validate  # noqa: E402

# A 3 x 4 right triangle:  A=(0,0), B=(3,0), C=(3,4).  So |AB|=3, |BC|=4, |AC|=5.
TRIANGLE = {
    "name": "triangle",
    "nodes": {"A": {"x": 0, "y": 0}, "B": {"x": 3, "y": 0}, "C": {"x": 3, "y": 4}},
    "edges": [
        {"from": "A", "to": "B", "terrain": "SNOW", "blocked": False},
        {"from": "B", "to": "C", "terrain": "ICE", "blocked": False},
        {"from": "A", "to": "C", "terrain": "ASPHALT", "blocked": False},
    ],
    "mission": {"start": "A", "end": "C", "waypoints": [], "effort_budget_As": 100,
                "reserve_As": 10, "time_limit_s": 100, "planned_speed_mps": 1.0},
}


def triangle(**mission) -> dict:
    """A fresh copy of the triangle, with some mission values replaced."""
    data = copy.deepcopy(TRIANGLE)
    data["mission"].update(mission)
    return data


def failed(data: dict, **kwargs) -> list[str]:
    return [c.name for c in validate(parse_scenario(data), **kwargs) if not c.ok]


class LoadingTests(unittest.TestCase):
    def test_lengths_come_from_coordinates(self):
        s = parse_scenario(TRIANGLE)
        self.assertEqual([e.length_m for e in s.edges], [3.0, 4.0, 5.0])

    def test_typed_length_is_rejected(self):
        data = triangle()
        data["edges"][0]["length_m"] = 99
        with self.assertRaises(ScenarioError):
            parse_scenario(data)

    def test_unknown_node_and_non_boolean_blocked_are_rejected(self):
        for key, value in (("to", "Z"), ("blocked", "no way")):
            data = triangle()
            data["edges"][0][key] = value
            with self.assertRaises(ScenarioError):
                parse_scenario(data)

    def test_node_written_twice_is_rejected(self):
        text = "name: d\nnodes:\n  A: {x: 0, y: 0}\n  A: {x: 1, y: 0}\nedges: []\nmission: {}\n"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "twice.yaml"
            path.write_text(text)
            with self.assertRaisesRegex(ScenarioError, "written twice"):
                load_scenario(path)


class CheckTests(unittest.TestCase):
    def test_good_file_passes(self):
        self.assertEqual(failed(triangle()), [])

    def test_unknown_terrain(self):
        data = triangle()
        data["edges"][0]["terrain"] = "GRAVEL"
        self.assertIn("terrains", failed(data))

    def test_missing_start(self):
        self.assertIn("start exists", failed(triangle(start="Z")))

    def test_blocked_edges_cut_reachability(self):
        data = triangle(waypoints=["B"])
        data["edges"][0]["blocked"] = True  # A->B was the only way into B
        self.assertIn("waypoints reachable from start", failed(data))

    def test_time_limit_too_short(self):
        self.assertIn("a route exists (all waypoints, no repeats, within time)",
                      failed(triangle(time_limit_s=4)))

    def test_too_many_variables(self):
        self.assertIn("decision variables", failed(triangle(), max_variables=2))


class RouteTests(unittest.TestCase):
    cost = {("A", "B"): 10.0, ("B", "C"): 10.0, ("A", "C"): 30.0}

    def test_cheapest_is_not_shortest(self):
        s = parse_scenario(TRIANGLE)
        best = best_route(s, self.cost)
        self.assertEqual(best, ["A", "B", "C"])
        self.assertEqual(route_cost(best, self.cost), 20.0)
        self.assertEqual(route_length_m(s, best), 7.0)

    def test_time_limit_changes_the_answer(self):
        # 6 s at 1 m/s allows only the direct 5 m edge.
        self.assertEqual(best_route(parse_scenario(triangle(time_limit_s=6)), self.cost), ["A", "C"])

    def test_budget_minus_reserve(self):
        s = parse_scenario(triangle(effort_budget_As=25, reserve_As=10))
        self.assertIsNone(best_route(s, self.cost))  # 15 usable, cheapest needs 20

    def test_waypoint_must_be_visited(self):
        s = parse_scenario(triangle(waypoints=["B"]))
        self.assertEqual(feasible_routes(s), [["A", "B", "C"]])


if __name__ == "__main__":
    unittest.main()
