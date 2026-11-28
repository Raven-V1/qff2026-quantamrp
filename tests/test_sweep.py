"""Unit tests for the rules of the validation sweep (mission refusal, resume, ranking).

All numbers here are made up to test the code. They are never used for results.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.runs import RUN_FILES  # noqa: E402
from qff.sweep import (check_validation_only, expand_settings, is_complete,  # noqa: E402
                       mean_std, optimum_scores, rank_settings, setting_name)

CONFIG = yaml.safe_load((ROOT / "configs/sweep_validation.yaml").read_text())
SPLIT = yaml.safe_load((ROOT / "configs/mission_split.yaml").read_text())


class MissionTests(unittest.TestCase):
    def test_configured_missions_are_all_validation_missions(self):
        check_validation_only(CONFIG["missions"], SPLIT)  # no error

    def test_every_test_mission_is_refused(self):
        for mission in SPLIT["test"] + ["unknown_mission"]:
            with self.assertRaises(ValueError):
                check_validation_only(["grid3x3_s11_m0", mission], SPLIT)
        self.assertIn("showcase", SPLIT["test"])
        self.assertFalse(any("_s23_" in m or "_s37_" in m for m in SPLIT["validation"]))

    def test_overlapping_lists_and_empty_requests_are_refused(self):
        with self.assertRaises(ValueError):
            check_validation_only(["a"], {"validation": ["a"], "test": ["a"]})
        with self.assertRaises(ValueError):
            check_validation_only([], SPLIT)


class SettingTests(unittest.TestCase):
    def test_eighteen_distinct_settings_including_the_current_one(self):
        names = [setting_name(s) for s in expand_settings(CONFIG["grid"])]
        self.assertEqual((len(names), len(set(names))), (18, 18))
        self.assertIn(setting_name(CONFIG["current"]), names)


class ResumeTests(unittest.TestCase):
    def test_only_a_finished_run_with_the_same_settings_is_skipped(self):
        expected = {"setting": "x", "seed": 11}
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            self.assertFalse(is_complete(folder, expected))           # nothing yet
            (folder / "summary.json").write_text('{"sweep": {"sett')   # cut off
            self.assertFalse(is_complete(folder, expected))
            for name in (*RUN_FILES, "metrics.json"):
                (folder / name).write_text("")
            (folder / "summary.json").write_text(json.dumps({"sweep": expected}))
            self.assertTrue(is_complete(folder, expected))
            with self.assertRaises(ValueError):                       # other settings
                is_complete(folder, {**expected, "seed": 23})
            (folder / "samples.csv").unlink()
            self.assertFalse(is_complete(folder, expected))           # a file is missing


def metrics(shots_by_cost: list[tuple[float, int]], b_cost, b_found=True) -> dict:
    return {"shots": 100,
            "routes": [{"cost_As": c, "shots": n} for c, n in shots_by_cost],
            "route_a": {"found": b_found, "cost_As": shots_by_cost[0][0] if b_found else None},
            "route_b": {"found": b_found, "cost_As": b_cost, "is_optimum": False}}


class ScoreTests(unittest.TestCase):
    def test_two_routes_of_equal_cost_both_count_as_optimum(self):
        s = optimum_scores(metrics([(5.0, 3), (5.0, 7), (9.0, 1)], b_cost=5.0))
        self.assertEqual((s["route_b_optimum"], s["route_b_exact_walk"]), (1, 0))
        self.assertAlmostEqual(s["p_optimum"], 0.10)

    def test_dearer_route_and_invalid_mission_count_as_no(self):
        self.assertEqual(optimum_scores(metrics([(5.0, 3), (9.0, 7)], 9.0))["route_b_optimum"], 0)
        empty = optimum_scores(metrics([(5.0, 0), (9.0, 0)], None, b_found=False))
        self.assertEqual((empty["route_a_optimum"], empty["route_b_optimum"]), (0, 0))

    def test_mean_std_ignores_missing_values(self):
        self.assertEqual(mean_std([None, None]), (None, None, 0))
        average, spread, n = mean_std([1.0, None, 3.0])
        self.assertEqual((average, n), (2.0, 2))
        self.assertAlmostEqual(spread, 2 ** 0.5)


def row(name, b, p, preference, time, eligible=True):
    return {"setting": name, "eligible": eligible, "route_b_optimum_mean": b,
            "p_optimum_mean": p, "cost_preference_mean": preference, "runtime_s_mean": time}


class RankingTests(unittest.TestCase):
    def test_rule_order_and_rejection(self):
        rows = [row("slow", 0.5, 0.2, 0.95, 20), row("fast", 0.5, 0.2, 0.95, 10),
                row("pref", 0.5, 0.2, 0.94, 30), row("prob", 0.5, 0.3, 1.20, 90),
                row("top", 0.75, 0.01, 1.30, 99), row("no_pref", 0.5, 0.2, None, 1),
                row("rejected", 1.0, 0.9, 0.5, 1, eligible=False)]
        ranked = rank_settings(rows)
        self.assertEqual([r["setting"] for r in ranked],
                         ["top", "prob", "pref", "fast", "slow", "no_pref"])
        self.assertEqual([r["rank"] for r in ranked], [1, 2, 3, 4, 5, 6])


if __name__ == "__main__":
    unittest.main()
