"""Unit tests for the interim costs and the grid generator.

The numbers here are tiny and made up to be hand-checkable. They test the code
only and are never used for results.
"""

import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import interim_cost_per_m, interim_edge_costs  # noqa: E402
from qff.grids import generate, to_yaml  # noqa: E402
from qff.routes import best_route  # noqa: E402
from qff.scenarios import TERRAINS, parse_scenario, validate  # noqa: E402


def fake_segments(path: Path) -> None:
    """Each terrain: moving training values 1, 2, 9 (median 2). Everything else is a trap."""
    rows = []
    for terrain in TERRAINS:
        for value in (1.0, 2.0, 9.0):
            rows.append((terrain, "train", True, value))
        rows.append((terrain, "train", False, None))  # not moving: ignored
        rows.append((terrain, "val", True, 500.0))    # validation: ignored
        rows.append((terrain, "test", True, 900.0))   # test: ignored
    table = pd.DataFrame(rows, columns=["terrain", "split", "moving", "charge_per_m_As"])
    table["recording_id"] = table["terrain"] + "/x"
    table.to_csv(path, index=False)


class CostAndGridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        path = Path(cls.folder.name) / "segments.csv"
        fake_segments(path)
        cls.per_m = interim_cost_per_m(path)
        cls.cfg = yaml.safe_load((ROOT / "configs/grids.yaml").read_text())

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_median_uses_moving_training_segments_only(self):
        self.assertEqual(list(self.per_m["charge_per_m_As"]), [2.0] * 5)

    def test_edge_cost_is_rate_times_length_and_skips_blocked(self):
        s = parse_scenario({
            "name": "t", "nodes": {"A": {"x": 0, "y": 0}, "B": {"x": 3, "y": 4}},
            "edges": [{"from": "A", "to": "B", "terrain": "SNOW", "blocked": False},
                      {"from": "B", "to": "A", "terrain": "SNOW", "blocked": True}],
            "mission": {"start": "A", "end": "B", "waypoints": [], "effort_budget_As": 100,
                        "reserve_As": 0, "time_limit_s": 100, "planned_speed_mps": 1}})
        self.assertEqual(interim_edge_costs(s, self.per_m), {("A", "B"): 10.0})

    def test_same_seed_same_scenarios(self):
        first, _ = generate(self.cfg, 11, self.per_m)
        second, _ = generate(self.cfg, 11, self.per_m)
        self.assertEqual([to_yaml(d) for d in first], [to_yaml(d) for d in second])

    def test_kept_missions_are_valid_and_survive_the_yaml_round_trip(self):
        kept, _ = generate(self.cfg, 23, self.per_m)
        self.assertEqual(len(kept), self.cfg["missions_per_seed"])
        for data in kept:
            s = parse_scenario(yaml.safe_load(to_yaml(data)))
            self.assertTrue(all(c.ok for c in validate(s, self.cfg["max_variables"])))
            self.assertIsNotNone(best_route(s, interim_edge_costs(s, self.per_m)))


if __name__ == "__main__":
    unittest.main()
