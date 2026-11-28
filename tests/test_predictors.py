"""Unit tests for the predictor stage: edge conversion, refusals, the choice rule,
and that test rows are never loaded.

Every number here is made up to test the code. Nothing is used for results.
"""

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import frozen_edge_costs, predicted_edge_costs  # noqa: E402
from qff.predictors import (choose, distance_range, edge_rate_per_m, score_all,  # noqa: E402
                            summarize_candidates)
from qff.scenarios import TERRAINS, parse_scenario  # noqa: E402

# Two edges of 3 m and 4 m: A -> B -> C.
TOY = parse_scenario({
    "name": "toy",
    "nodes": {"A": {"x": 0, "y": 0}, "B": {"x": 3, "y": 0}, "C": {"x": 3, "y": 4}},
    "edges": [{"from": "A", "to": "B", "terrain": "ICE", "blocked": False},
              {"from": "B", "to": "C", "terrain": "SNOW", "blocked": False}],
    "mission": {"start": "A", "end": "C", "waypoints": [], "effort_budget_As": 100,
                "reserve_As": 0, "time_limit_s": 100, "planned_speed_mps": 0.25}})
RATES = {"ASPHALT": 1.0, "FLOORING": 2.0, "ICE": 12.0, "SANDY_LOAM": 4.0, "SNOW": 20.0}


class StraightLine:
    """A pretend model: charge = intercept[terrain] + 10 x distance."""

    intercept = {"ICE": 5.0, "SNOW": 25.0}

    def predict(self, table):
        return np.array([self.intercept[t] + 10 * d
                         for t, d in zip(table["terrain"], table["distance_m"])])


class EdgeConversionTests(unittest.TestCase):
    def test_rate_uses_one_window_at_planned_speed(self):
        # 0.25 m/s x 10 s = 2.5 m; ICE: (5 + 25) / 2.5 = 12; SNOW: (25 + 25) / 2.5 = 20
        self.assertAlmostEqual(edge_rate_per_m(StraightLine(), "ICE", 0.25, 10), 12.0)
        self.assertAlmostEqual(edge_rate_per_m(StraightLine(), "SNOW", 0.25, 10), 20.0)

    def test_edge_cost_is_rate_times_length_on_a_two_edge_toy(self):
        rates = {**RATES, **{t: edge_rate_per_m(StraightLine(), t, 0.25, 10)
                             for t in ("ICE", "SNOW")}}
        self.assertEqual(predicted_edge_costs(TOY, rates),
                         {("A", "B"): 36.0, ("B", "C"): 80.0})  # 12 x 3 and 20 x 4

    def test_speed_and_window_must_be_positive(self):
        for speed, window in ((0, 10), (0.25, 0), (-1, 10)):
            with self.assertRaises(ValueError):
                edge_rate_per_m(StraightLine(), "ICE", speed, window)

    def test_rate_of_zero_or_below_or_not_a_number_is_refused(self):
        for bad in (0.0, -0.001, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                # ASPHALT is not even on the toy: every frozen rate must be sound
                predicted_edge_costs(TOY, {**RATES, "ASPHALT": bad})

    def test_missing_terrain_is_refused(self):
        without = {t: r for t, r in RATES.items() if t != "SANDY_LOAM"}
        with self.assertRaisesRegex(ValueError, "SANDY_LOAM"):
            predicted_edge_costs(TOY, without)

    def test_frozen_rates_are_refused_for_another_speed(self):
        predictor = {"planned_speed_mps": 0.25, "rate_As_per_m": RATES}
        self.assertEqual(frozen_edge_costs(TOY, predictor)[("A", "B")], 36.0)
        with self.assertRaises(ValueError):
            frozen_edge_costs(TOY, {**predictor, "planned_speed_mps": 0.5})


def table(*rows) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["model", "primary_MAE_mean", "eligible"])


ORDER = ["simple", "middle", "complex"]  # simplest first


class ChoiceRuleTests(unittest.TestCase):
    def test_simplest_model_within_five_percent_wins(self):
        # best 10.0, limit 10.5: "simple" (10.6) is outside, "middle" (10.4) inside
        out = choose(table(("complex", 10.0, True), ("middle", 10.4, True),
                           ("simple", 10.6, True)), ORDER, 0.05)
        self.assertEqual((out["chosen"], out["best_model"]), ("middle", "complex"))
        self.assertEqual(out["within_tolerance"], ["middle", "complex"])
        self.assertAlmostEqual(out["limit_MAE"], 10.5)

    def test_the_limit_itself_counts_and_just_above_does_not(self):
        at = choose(table(("simple", 21.0, True), ("complex", 20.0, True)), ORDER, 0.05)
        self.assertEqual(at["chosen"], "simple")      # exactly 1.05 x 20
        above = choose(table(("simple", 21.0001, True), ("complex", 20.0, True)), ORDER, 0.05)
        self.assertEqual(above["chosen"], "complex")  # nothing is rounded

    def test_ineligible_model_is_dropped_before_best_is_found(self):
        # "simple" has by far the lowest error but is ineligible: it neither wins
        # nor sets the 5 % limit
        out = choose(table(("simple", 1.0, False), ("middle", 10.4, True),
                           ("complex", 10.0, True)), ORDER, 0.05)
        self.assertEqual((out["chosen"], out["best_MAE"]), ("middle", 10.0))

    def test_models_outside_the_candidate_list_never_win(self):
        out = choose(table(("reference", 1.0, True), ("complex", 10.0, True)), ORDER, 0.05)
        self.assertEqual(out["chosen"], "complex")

    def test_nothing_eligible_raises(self):
        with self.assertRaises(ValueError):
            choose(table(("simple", 1.0, False)), ORDER, 0.05)

    def test_one_rate_at_zero_on_one_seed_makes_a_model_ineligible(self):
        errors = pd.DataFrame([{"model": m, "role": "eligible candidate", "seed": seed,
                                "subset": subset, "terrain": "ALL", "n": 4, "MAE": 1.0,
                                "RMSE": 1.0}
                               for m in ("good", "bad") for seed in (11, 23)
                               for subset in ("moving", "all")])
        rates = pd.DataFrame([{"model": m, "seed": seed, "terrain": "ICE",
                               "rate_As_per_m": 0.0 if (m, seed) == ("bad", 23) else 2.0}
                              for m in ("good", "bad") for seed in (11, 23)])
        summary = summarize_candidates(errors, rates).set_index("model")
        self.assertEqual(summary["eligible"].to_dict(), {"good": True, "bad": False})


def tiny_segments(test_charge: float | None) -> pd.DataFrame:
    """A few made-up segment rows. test_charge None: the file has no test rows."""
    rows = []
    splits = ["train"] * 4 + ["val"] * 2 + ([] if test_charge is None else ["test"] * 3)
    for terrain_number, terrain in enumerate(TERRAINS):
        for i, split in enumerate(splits):
            charge = test_charge if split == "test" else 20.0 + 5 * terrain_number + i
            distance = 1.0 + 0.5 * i
            rows.append({"segment_id": f"{terrain}_{i}", "recording_id": f"{terrain}_{split}",
                         "terrain": terrain, "split": split, "distance_m": distance,
                         "mean_speed_mps": distance / 10, "mean_turn_mps": 0.01 * i,
                         "reverse_frac": 0.0, "charge_As": charge,
                         "charge_per_m_As": charge / distance, "moving": True})
    return pd.DataFrame(rows)


class NoTestRowsTests(unittest.TestCase):
    config = yaml.safe_load((ROOT / "configs/predictor_selection.yaml").read_text())

    def score(self, frame: pd.DataFrame):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "segments.csv"
            frame.to_csv(path, index=False)
            errors, rates = score_all(path, self.config, [11], 0.25, 10.0)
            return errors, rates, distance_range(path, 0.25, 10.0)

    def test_test_rows_change_nothing(self):
        # If any test row were fitted or scored, a charge of a billion would show.
        without = self.score(tiny_segments(None))
        with_test = self.score(tiny_segments(1e9))
        for a, b in zip(without, with_test):
            pd.testing.assert_frame_equal(a, b)
        errors = with_test[0]
        overall = errors[(errors["terrain"] == "ALL") & (errors["subset"] == "all")]
        self.assertEqual(set(overall["n"]), {10})  # 5 terrains x 2 validation rows

    def test_scripts_read_segments_only_through_the_development_loader(self):
        for name in ("scripts/select_predictor.py", "scripts/predictor_diagnostics.py",
                     "src/qff/predictors.py"):
            self.assertNotIn("read_csv", (ROOT / name).read_text(), name)


if __name__ == "__main__":
    unittest.main()
