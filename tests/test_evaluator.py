"""Unit tests for the evaluator, on tiny hand-checkable graphs. Runs no QAOA.

Every number here is made up to test the code. Nothing is used for results, and
no real segment or test mission is read.

THE TINY GRAPH (a constructed scenario). Two routes from S to T:

    S-A-T   two SNOW edges of 5 m each     (A is at (3, 4))
    S-T     one ASPHALT edge of 6 m

                       ASPHALT edge   SNOW edge      S-T     S-A-T
    distance cost      10 per m       10 per m        60      100
    predicted cost     30 per m       12 per m       180      120
    reference cost     20 per m       25 per m       120      250

So the distance reference and the reference costs prefer S-T, and the predicted
costs prefer S-A-T. Three missions differ only in their usable budget:

    m200    budget 200    S-A-T is feasible as predicted, NOT under reference
    m300    budget 300    both routes feasible under reference, optimum S-T (120)
    m50     budget  50    no feasible route under any of the three costs
"""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import pandas as pd  # noqa: E402
from qiskit import QuantumCircuit  # noqa: E402

import report_numbers_test as numbers  # noqa: E402

from qff.evaluator import (CONTROL, FEASIBLE, INFEASIBLE, NOT_SCORABLE,  # noqa: E402
                           OVER_BUDGET_REFERENCE, OVER_SEEDS, PROPOSED, SIMPLE, Stage9Required,
                           check_missions, judge_route, load_config, load_segments,
                           mission_reference, r_value, rates_of, reference_rates,
                           require_frozen, savings_percent, weak_terrains)
from qff.planning import BESIDE, ROUTE_COLUMNS, plan_all, plan_exact  # noqa: E402
from qff.planning import planner_costs  # noqa: E402
from qff.plots import draw_route_plot, draw_segment_plot  # noqa: E402
from qff.qubo import decode, penalty_weight, variable_edges  # noqa: E402
from qff.report_tables import check_complete, evaluate  # noqa: E402
from qff.routes import NO_FEASIBLE_ROUTE, best_route  # noqa: E402
from qff.scenarios import parse_scenario  # noqa: E402

SEEDS = [11, 23, 37]
VIA_A, DIRECT = ["S", "A", "T"], ["S", "T"]


def graph(budget: float, name: str = "tiny"):
    return parse_scenario({
        "name": name,
        "nodes": {"S": {"x": 0, "y": 0}, "A": {"x": 3, "y": 4}, "T": {"x": 6, "y": 0}},
        "edges": [{"from": "S", "to": "A", "terrain": "SNOW", "blocked": False},
                  {"from": "A", "to": "T", "terrain": "SNOW", "blocked": False},
                  {"from": "S", "to": "T", "terrain": "ASPHALT", "blocked": False}],
        "mission": {"start": "S", "end": "T", "waypoints": [], "effort_budget_As": budget,
                    "reserve_As": 0, "time_limit_s": 100, "planned_speed_mps": 0.25}})


MISSIONS = {name: graph(budget, name) for name, budget in
            (("m200", 200), ("m300", 300), ("m50", 50))}
SPLIT = {"validation": list(MISSIONS), "test": ["secret"]}
PREDICTOR = {"planned_speed_mps": 0.25,
             "rate_As_per_m": {"ASPHALT": 30.0, "FLOORING": 1.0, "ICE": 1.0,
                               "SANDY_LOAM": 1.0, "SNOW": 12.0}}
CONFIG = load_config(ROOT / "configs/evaluator.yaml")
CONFIG = copy.deepcopy(CONFIG)
CONFIG["distance_cost"]["rate_As_per_m"] = 10.0


def segment(terrain, distance, charge, recording="r1", split="val"):
    return {"segment_id": f"{recording}_{terrain}_{distance}_{charge}", "recording_id": recording,
            "terrain": terrain, "distance_m": distance, "charge_As": charge,
            "moving": distance >= 0.5, "split": split}


def reference_segments() -> pd.DataFrame:
    """Five equal segments each, so every reference variant gives ASPHALT 20, SNOW 25."""
    return pd.DataFrame(
        [segment("ASPHALT", 2.5, 50.0, f"r{i % 2}") for i in range(5)]
        + [segment("SNOW", 2.0, 50.0, f"r{i % 2}") for i in range(5)])


RATES = reference_rates(reference_segments(), CONFIG)
PRIMARY_RATES = rates_of(RATES, "primary")


def stub_planner(scenario, cost, settings, seed):
    """Stands in for QAOA (no circuit is run): "measures" the direct route S-T
    nine times and one bit string that selects nothing once."""
    edges = variable_edges(scenario)
    rows = []
    for chosen, shots in (({("S", "T")}, 9), (set(), 1)):
        d = decode(scenario, chosen, cost)
        label = "".join("1" if e in chosen else "0" for e in reversed(edges))
        rows.append({"bitstring": label, "shots": shots, "valid": d.valid,
                     "violations": ";".join(d.violations), "walk": " ".join(d.walk),
                     "cost_As": d.cost_As, "length_m": d.length_m, "time_s": d.time_s})
    samples = pd.DataFrame(rows)
    valid = samples[samples["valid"]]
    run = {"samples": samples,
           "chosen": valid.iloc[0].to_dict() if len(valid) else None,
           "history": pd.DataFrame({"evaluation": [1]}),
           "circuit": QuantumCircuit(len(edges)), "timing": {},
           "resources": {"qubits": len(edges), "circuit_executions": 2,
                         "shots_per_execution": 10, "depth": 1, "two_qubit_gates": 0,
                         "optimizer_evaluations": 1},
           "encoding": {"penalty_weight_A": penalty_weight(cost, 1.0), "optimal_point": []}}
    return {"run": run, "exact": best_route(scenario, cost), "exact_s": 0.0, "planning_s": 0.0}


def planned_routes(folder: Path) -> pd.DataFrame:
    rows, _, _ = plan_all(MISSIONS, "validation", CONFIG, PREDICTOR,
                          {"forbid_two_cycles": True}, SEEDS, folder, with_qaoa=True,
                          planner=stub_planner, say=lambda text: None)
    # through a CSV file and back, exactly as the two scripts pass the routes on
    path = folder / "routes.csv"
    pd.DataFrame(rows, columns=ROUTE_COLUMNS).to_csv(path, index=False)
    return pd.read_csv(path, dtype={"seed": str})


class GuardTests(unittest.TestCase):
    def test_test_missions_need_stage9(self):
        check_missions(["m200"], SPLIT)
        with self.assertRaises(Stage9Required):
            check_missions(["m200", "secret"], SPLIT)
        check_missions(["secret"], SPLIT, stage9=True)
        with self.assertRaises(ValueError):
            check_missions(["unknown"], SPLIT, stage9=True)
        with self.assertRaises(ValueError):
            check_missions([], SPLIT)

    def test_test_segments_need_stage9(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "made_up_segments.csv"
            pd.DataFrame([segment("ICE", 2.5, 1.0, split=s)
                          for s in ("train", "val", "test")]).to_csv(path, index=False)
            self.assertEqual(list(load_segments(path, "val")["split"]), ["val"])
            with self.assertRaises(Stage9Required):
                load_segments(path, "test")
            self.assertEqual(list(load_segments(path, "test", stage9=True)["split"]), ["test"])
            with self.assertRaises(ValueError):
                load_segments(path, "everything", stage9=True)

    def test_the_three_scripts_refuse_test_missions(self):
        """The real scripts, given a test mission without --stage9, stop before
        opening a scenario or a segment."""
        mission = "grid3x3_s23_m0"
        with tempfile.TemporaryDirectory() as folder:
            routes = Path(folder) / "routes.csv"
            pd.DataFrame([{"mission": mission, "seed": "deterministic"}]).to_csv(routes, index=False)
            pd.DataFrame([{"mission": mission, "reference_label": "reference_test"}]).to_csv(
                Path(folder) / "reference_dev_validation_route_points.csv", index=False)
            for command in (["plan_missions.py", "--missions", mission, "--out", folder],
                            ["evaluate_routes.py", "--routes", str(routes)],
                            ["plot_pred_vs_ref.py", "--out", folder]):
                done = subprocess.run([sys.executable, str(ROOT / "scripts" / command[0]),
                                       *command[1:]], capture_output=True, text=True, cwd=ROOT)
                self.assertNotEqual(done.returncode, 0, command[0])
                self.assertIn("test missions need --stage9", done.stderr, command[0])
            self.assertEqual(sorted(p.name for p in Path(folder).iterdir()),
                             ["reference_dev_validation_route_points.csv",
                              "routes.csv"])  # nothing was written

    def test_stage9_needs_a_clean_tree_and_committed_routes(self):
        """In a throw-away git repository: the order "commit the routes, then
        look at reference costs" is enforced."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def git(*args):
                subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                                "-c", "commit.gpgsign=false", *args], cwd=root, check=True,
                               capture_output=True)

            git("init", "-q")
            (root / "code.py").write_text("1\n")
            git("add", "code.py")
            git("commit", "-q", "-m", "code")
            require_frozen(root)
            (root / "routes.csv").write_text("made up\n")  # new, not yet in git
            with self.assertRaisesRegex(ValueError, "must be committed"):
                require_frozen(root, committed=("routes.csv",))
            git("add", "routes.csv")
            git("commit", "-q", "-m", "routes")
            require_frozen(root, committed=("routes.csv",))
            (root / "routes.csv").write_text("edited afterwards\n")
            with self.assertRaisesRegex(ValueError, "clean git tree"):
                require_frozen(root, committed=("routes.csv",))


class ReferenceRateTests(unittest.TestCase):
    """ICE has 2 band segments, (2.0 m, 40) and (3.0 m, 120), plus one moving
    segment outside the band (1.0 m, 100) and one that did not move:
        primary            (40 + 120) / (2 + 3)      = 32
        median_band        median of 20, 40          = 30
        median_all_moving  median of 20, 40, 100     = 40
    SNOW has 5 segments from ONE recording (weak). ASPHALT has 5 from 2 (fine).
    FLOORING moves only outside the band. SANDY_LOAM has no segment.
    """

    def setUp(self):
        rows = [segment("ICE", 2.0, 40.0, "a"), segment("ICE", 3.0, 120.0, "b"),
                segment("ICE", 1.0, 100.0, "a"), segment("ICE", 0.2, 999.0, "a"),
                segment("FLOORING", 3.01, 30.1)]
        rows += [segment("SNOW", 2.5, 50.0) for _ in range(5)]
        rows += [segment("ASPHALT", 2.5, 50.0, f"r{i % 2}") for i in range(5)]
        self.rates = reference_rates(pd.DataFrame(rows), CONFIG)

    def test_three_variants_by_hand(self):
        for variant, expected in (("primary", 32.0), ("median_band", 30.0),
                                  ("median_all_moving", 40.0)):
            self.assertAlmostEqual(rates_of(self.rates, variant)["ICE"], expected, msg=variant)

    def test_weak_and_missing(self):
        self.assertEqual(weak_terrains(self.rates, "primary"), {"ICE", "SNOW"})
        self.assertEqual(set(rates_of(self.rates, "primary")), {"ASPHALT", "ICE", "SNOW"})
        self.assertAlmostEqual(rates_of(self.rates, "median_all_moving")["FLOORING"], 10.0)
        self.assertNotIn("SANDY_LOAM", rates_of(self.rates, "median_all_moving"))

    def test_missing_terrain_makes_the_mission_not_scorable(self):
        result = mission_reference(MISSIONS["m300"], {"ASPHALT": 20.0})  # no SNOW rate
        self.assertEqual(result["mission_status"], NOT_SCORABLE)
        self.assertEqual(result["missing_terrains"], ["SNOW"])
        self.assertIsNone(result["optimum_cost_As"])
        self.assertIsNone(r_value("ours_infeasible_r0", NOT_SCORABLE, True, True, None, 1.0))
        # a route that avoids the missing terrain still has a reference cost
        judged = judge_route(MISSIONS["m300"], DIRECT,
                             {e.key: 1.0 for e in MISSIONS["m300"].allowed_edges},
                             {"ASPHALT": 20.0})
        self.assertEqual(judged["reference_cost_As"], 120.0)
        judged = judge_route(MISSIONS["m300"], VIA_A,
                             {e.key: 1.0 for e in MISSIONS["m300"].allowed_edges},
                             {"ASPHALT": 20.0})
        self.assertEqual((judged["reference_cost_As"], judged["valid_reference"]), (None, None))


class JudgeRouteTests(unittest.TestCase):
    def costs(self, scenario, configuration):
        return planner_costs(scenario, CONFIG, PREDICTOR)[configuration][1]

    def test_feasible_as_predicted_but_not_under_reference(self):
        """m200, S-A-T: predicted 10 m x 12 = 120 <= 200, reference 10 m x 25
        = 250 > 200. Length 10 m, duration 10 / 0.25 = 40 s."""
        m = MISSIONS["m200"]
        self.assertEqual(best_route(m, self.costs(m, CONTROL)), VIA_A)
        judged = judge_route(m, VIA_A, self.costs(m, CONTROL), PRIMARY_RATES)
        self.assertAlmostEqual(judged["predicted_cost_As"], 120.0)
        self.assertAlmostEqual(judged["reference_cost_As"], 250.0)
        self.assertEqual((judged["distance_m"], judged["duration_s"]), (10.0, 40.0))
        self.assertTrue(judged["valid_planner"])
        self.assertFalse(judged["valid_reference"])
        self.assertEqual(judged["violations"], [OVER_BUDGET_REFERENCE])

    def test_over_budget_as_predicted_but_fine_under_reference(self):
        """Budget 150: S-T is predicted at 180 (over) and costs 120 under reference."""
        m = graph(150)
        judged = judge_route(m, DIRECT, self.costs(m, CONTROL), PRIMARY_RATES)
        self.assertEqual(judged["violations"], ["over_budget"])
        self.assertFalse(judged["valid_planner"])
        self.assertTrue(judged["valid_reference"])

    def test_no_route(self):
        judged = judge_route(MISSIONS["m50"], None, self.costs(MISSIONS["m50"], CONTROL),
                             PRIMARY_RATES)
        self.assertEqual((judged["returned"], judged["valid_reference"]), (False, False))
        self.assertIsNone(judged["reference_cost_As"])

    def test_infeasible_mission_in_all_three_configurations(self):
        """m50: the cheapest route costs 60 (distance), 120 (predicted) and
        120 (reference), all above 50."""
        m = MISSIONS["m50"]
        rows, _ = plan_exact("m50", "validation", m, planner_costs(m, CONFIG, PREDICTOR))
        with tempfile.TemporaryDirectory() as folder:
            routes = planned_routes(Path(folder))
        own = routes[routes["mission"] == "m50"]
        for row in rows:
            self.assertEqual((row["status"], row["node_sequence"], row["planner_allows_route"]),
                             (NO_FEASIBLE_ROUTE, None, False))
        self.assertEqual(set(own["configuration"]), {SIMPLE, CONTROL, PROPOSED, *BESIDE})
        self.assertEqual(set(own["status"]), {NO_FEASIBLE_ROUTE})
        self.assertEqual(mission_reference(m, PRIMARY_RATES)["mission_status"], INFEASIBLE)


class ScoreTests(unittest.TestCase):
    """The whole evaluator on the three tiny missions, worked out by hand.

    Routes returned (the stand-in for QAOA only ever finds S-T):
                 m200           m300           m50
        simple   S-T            S-T            none
        control  S-A-T          S-A-T          none
        proposed S-T            S-T            none
    Reference: optimum S-T = 120 on m200 and m300; m50 infeasible.
    S-A-T costs 250: over budget on m200 (r = 0), valid on m300 (r = 120/250 = 0.48).

    Formula (3), R = (100 / M) x sum r(i)
        primary (M = m200, m300):   simple 100   control 100 x 0.48 / 2 = 24
                                    proposed 100
        r = 0 on m50 (M = 3):       simple 66.667   control 16   proposed 66.667
        r = 1 for "no route" (M=3): simple 100   control 100 x 1.48 / 3 = 49.333
                                    proposed 100

    Formula (2), savings = 100 x (C_reference - C_proposed) / C_reference
        simple -> control: m200 not matched (control invalid), m50 no routes,
                           m300 100 x (120 - 250) / 120 = -108.333
        simple -> proposed: m200 and m300 both 100 x (120 - 120) / 120 = 0

    Optimality gap (not savings), 100 x (C_QAOA - C_exact) / C_exact
        predicted costs: 100 x (180 - 120) / 120 = +50 on m200 and m300
        reference costs: m300 only, 100 x (120 - 250) / 250 = -52
    """

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            cls.routes = planned_routes(Path(folder))
            cls.run_files = sorted(
                p.name for p in (Path(folder) / "runs" / "m200_seed11").iterdir())
        cls.tables = evaluate(cls.routes, MISSIONS, SPLIT, CONFIG, PREDICTOR, RATES)

    def R(self, rule, configuration):
        t = self.tables["score_R"]
        own = t[(t["reference"] == "primary") & (t["rule"] == rule)
                & (t["configuration"] == configuration)]
        seed = OVER_SEEDS if configuration == PROPOSED else "deterministic"
        return own[own["seed"] == seed].iloc[0]

    def test_R_by_hand(self):
        expected = {"primary": (100, 24, 100, 2),
                    "ours_infeasible_r0": (200 / 3, 16, 200 / 3, 3),
                    "ours_correct_no_route_r1": (100, 148 / 3, 100, 3)}
        for rule, (simple, control, proposed, M) in expected.items():
            self.assertAlmostEqual(self.R(rule, SIMPLE)["R"], simple, msg=rule)
            self.assertAlmostEqual(self.R(rule, CONTROL)["R"], control, msg=rule)
            self.assertAlmostEqual(self.R(rule, PROPOSED)["R"], proposed, msg=rule)
            self.assertEqual(self.R(rule, CONTROL)["M"], M, msg=rule)
        row = self.R("primary", CONTROL)
        self.assertEqual((row["feasible"], row["infeasible"], row["not_scorable"]), (2, 1, 0))
        self.assertAlmostEqual(self.R("primary", PROPOSED)["std"], 0.0)

    def test_savings_by_hand(self):
        self.assertAlmostEqual(savings_percent(120, 250), -108.333333, places=5)
        pairs = self.tables["savings"].rename(
            columns={CONFIG["savings"]["column"]: "percent"})
        self.assertEqual(set(pairs["kind"]), {"savings"})
        own = pairs[pairs["reference"] == "primary"]
        control = own[own["second"] == CONTROL].set_index("mission")
        self.assertEqual(list(control["matched"].sort_index()), [False, True, False])
        self.assertAlmostEqual(control.loc["m300", "percent"], -108.333333, places=5)
        proposed = own[own["second"] == PROPOSED]
        self.assertEqual((len(proposed), int(proposed["matched"].sum())), (9, 6))
        self.assertAlmostEqual(proposed["percent"].dropna().abs().max(), 0.0)
        summary = self.tables["savings_summary"]
        row = summary[(summary["reference"] == "primary")
                      & (summary["second"] == CONTROL)].iloc[0]
        self.assertEqual((row["missions"], row["matched"]), (3, 1))
        self.assertAlmostEqual(row[f"mean_{CONFIG['savings']['column']}"], -108.333333, places=5)

    def test_optimality_gap_is_kept_apart_from_savings(self):
        pairs = self.tables["optimality_gap"].rename(
            columns={CONFIG["optimality_gap"]["column"]: "percent"})
        self.assertEqual(set(pairs["kind"]),
                         {"optimality_gap_reference", "optimality_gap_predicted"})
        predicted = pairs[pairs["kind"] == "optimality_gap_predicted"]
        self.assertEqual(set(predicted["percent"].dropna().round(6)), {50.0})
        self.assertEqual(int(predicted["matched"].sum()), 6)  # 2 missions x 3 seeds
        reference = pairs[(pairs["kind"] == "optimality_gap_reference")
                          & (pairs["reference"] == "primary") & pairs["matched"]]
        self.assertEqual(set(reference["mission"]), {"m300"})
        self.assertEqual(set(reference["percent"].round(6)), {-52.0})

    def test_infeasible_and_correct_answers_are_listed_apart(self):
        infeasible = self.tables["routes_reference_infeasible"]
        self.assertEqual(set(infeasible["mission"]), {"m50"})
        self.assertEqual(set(self.tables["routes_reference_feasible"]["mission"]),
                         {"m200", "m300"})
        planner = self.tables["planner_infeasible"]
        self.assertEqual(set(planner["mission"]), {"m50"})
        self.assertTrue(planner["correct"].all())
        self.assertEqual(set(self.tables["judged_routes"]["reference_label"]),
                         {"reference_dev_validation"})

    def test_violations_and_every_mission_listed(self):
        v = self.tables["violations"]
        row = v[(v["reference"] == "primary") & (v["configuration"] == CONTROL)].iloc[0]
        self.assertEqual((row["missions"], row["returned"], row["no_feasible_route"]), (3, 2, 1))
        self.assertEqual((row["valid_under_planner_costs"], row["valid_under_reference"]), (2, 1))
        self.assertEqual(row[f"violation_{OVER_BUDGET_REFERENCE}"], 1)

    def test_mean_and_std_over_seeds(self):
        """The stand-in returns S-T in every seed: valid under reference on 2 of
        the 3 missions, never the predicted optimum (gap 50 % on the 2 feasible
        ones), and correct on the infeasible one."""
        t = self.tables["seed_summary"]
        own = t[(t["configuration"] == PROPOSED)
                & t["reference"].isin(["primary", "none (predicted costs)"])]
        found = {r.metric: (r.mean, r.std) for r in own.itertuples()}
        gap = f"feasible_mean_{CONFIG['optimality_gap']['planner_column']}"
        for metric, expected in (("valid_under_reference", 2), ("no_feasible_route", 1),
                                 ("feasible_optimum", 0), (gap, 50),
                                 ("infeasible_correct", 1)):
            self.assertAlmostEqual(found[metric][0], expected, msg=metric)
            self.assertAlmostEqual(found[metric][1], 0.0, msg=metric)
        self.assertEqual(set(t["configuration"]), {PROPOSED, *BESIDE})

    def test_every_savings_and_gap_header_states_its_sign(self):
        """S-A-T costs 120 as predicted and S-T 180: the stand-in's dearer route
        must show a POSITIVE gap under a header that says what positive means."""
        for name, table in self.tables.items():
            for column in table.columns:
                if "percent" in column:
                    self.assertIn("positive_means", column, name)
        for metric in self.tables["seed_summary"]["metric"]:
            if "percent" in metric:
                self.assertIn("positive_means", metric)
        gap = self.tables["planner_feasible"]
        column = "gap_percent_positive_means_dearer_than_exact"
        own = gap[gap["configuration"] == PROPOSED][column]
        self.assertEqual(set(own.astype(float).round(6)), {50.0})
        self.assertIn("savings_percent_positive_means_compared_route_cheaper",
                      self.tables["savings"].columns)
        self.assertIn("gap_percent_positive_means_QAOA_dearer",
                      self.tables["optimality_gap"].columns)

    def test_route_points(self):
        points = self.tables["route_points"]
        self.assertEqual(len(points), 6)  # 2 routes x 3 missions, budget not applied
        first = points[(points["mission"] == "m300") & (points["node_sequence"] == "S A T")].iloc[0]
        self.assertEqual((first["predicted_cost_As"], first["reference_cost_As"]), (120.0, 250.0))
        returned_by = first["returned_by"].split()
        self.assertIn(CONTROL, returned_by)  # the random control may list it too
        self.assertNotIn(SIMPLE, returned_by)
        self.assertNotIn(PROPOSED, returned_by)

    def test_both_figures_can_be_drawn(self):
        """Also with a segment that did not move (hollow marker, test data only)."""
        predictions = reference_segments().assign(predicted_forest_td=50.0)
        predictions.loc[0, "moving"] = False
        summary = pd.DataFrame([{"model": "forest_td", "subset": "all", "terrain": "ALL",
                                 "MAE_mean": 1.0, "RMSE_mean": 2.0, "n": 10}])
        with tempfile.TemporaryDirectory() as folder:
            paths = draw_segment_plot(predictions, summary, "forest_td", ["all"], "made up",
                                      Path(folder) / "segments")
            paths += draw_route_plot(self.tables["route_points"], "made up",
                                     Path(folder) / "routes")
            self.assertTrue(all(p.stat().st_size > 1000 for p in paths))
            self.assertEqual(len(paths), 4)

    def test_runs_were_saved_with_the_predicted_label(self):
        self.assertEqual(self.run_files, ["circuit.qasm", "history.csv", "metrics.json",
                                          "samples.csv", "summary.json", "timing.json"])
        own = self.routes[self.routes["configuration"] != SIMPLE]
        self.assertEqual(set(own["cost_label"]), {"predicted"})

    def test_distance_routes_are_also_checked_with_the_frozen_predictor(self):
        """m200: the distance reference returns S-T. Its own cost is 60 (within
        200); the predictor says 180 (within 200). Budget 150 would reject it."""
        judged = self.tables["judged_routes"]
        row = judged[(judged["reference"] == "primary") & (judged["mission"] == "m200")
                     & (judged["configuration"] == SIMPLE)].iloc[0]
        self.assertEqual((row["predicted_cost_As"], row["cost_forest_td_As"]), (60.0, 180.0))
        self.assertTrue(row["valid_forest_td"])
        tight = {"m150": graph(150, "m150")}
        rows, _ = plan_exact("m150", "validation", tight["m150"],
                             planner_costs(tight["m150"], CONFIG, PREDICTOR))
        tables = evaluate(pd.DataFrame(rows, columns=ROUTE_COLUMNS), tight,
                          {"validation": ["m150"], "test": []}, CONFIG, PREDICTOR, RATES)
        own = tables["judged_routes"].query("configuration == @SIMPLE").iloc[0]
        self.assertEqual((bool(own["valid_planner"]), bool(own["valid_forest_td"])), (True, False))

    def test_stage9_run_files_carry_the_stage9_cost_labels(self):
        """Made-up tiny missions planned with the stage9 switch: the labels name
        the frozen predictor, never "interim", and the planner tables find them."""
        with tempfile.TemporaryDirectory() as folder:
            rows, _, _ = plan_all(MISSIONS, "test", CONFIG, PREDICTOR,
                                  {"forbid_two_cycles": True}, SEEDS, Path(folder),
                                  with_qaoa=True, planner=stub_planner,
                                  say=lambda text: None, stage9=True)
            saved = [json.loads((Path(folder) / "runs/m200_seed11" / name).read_text())
                     for name in ("summary.json", "metrics.json")]
        label = "predicted (forest_td@42b8583)"
        routes = pd.DataFrame(rows, columns=ROUTE_COLUMNS)
        self.assertEqual(set(routes["cost_label"]), {"distance", label})
        self.assertEqual([s["cost_label"] for s in saved], [label, label])
        split = {"validation": [], "test": list(MISSIONS)}
        config = {**CONFIG, "score_R": {**CONFIG["score_R"],
                                        "missions": {"test": list(MISSIONS)}}}
        tables = evaluate(routes, MISSIONS, split, config, PREDICTOR, RATES, stage9=True)
        planner = pd.concat([tables["planner_feasible"], tables["planner_infeasible"]])
        self.assertEqual(set(planner["configuration"]), {CONTROL, PROPOSED, *BESIDE})
        self.assertEqual(set(tables["judged_routes"]["reference_label"]), {"reference_test"})

    def test_a_dropped_or_doubled_row_is_an_error(self):
        check_complete(self.routes, SPLIT, CONFIG, stage9=False)
        with self.assertRaises(ValueError):
            check_complete(self.routes.iloc[1:], SPLIT, CONFIG, stage9=False)
        with self.assertRaises(ValueError):
            check_complete(pd.concat([self.routes, self.routes.iloc[:1]]), SPLIT, CONFIG, False)
        classical = self.routes[self.routes["configuration"].isin([SIMPLE, CONTROL])]
        check_complete(classical, SPLIT, CONFIG, stage9=False)
        with self.assertRaises(ValueError):  # stage 9 needs the quantum planner too
            check_complete(classical, SPLIT, CONFIG, stage9=True)

    def test_stage9_needs_every_official_test_mission(self):
        routes = self.routes.assign(mission_set="test")
        split = {"validation": [], "test": list(MISSIONS)}
        config = {**CONFIG, "score_R": {**CONFIG["score_R"],
                                        "missions": {"test": [*MISSIONS, "forgotten"]}}}
        with self.assertRaisesRegex(ValueError, "forgotten"):
            check_complete(routes, split, config, stage9=True)

    def test_changed_costs_are_noticed(self):
        wrong = self.routes.copy()
        wrong.loc[wrong["node_sequence"].notna(), "planner_cost_As"] += 1
        with self.assertRaisesRegex(ValueError, "differs"):
            evaluate(wrong, MISSIONS, SPLIT, CONFIG, PREDICTOR, RATES)

    def test_statuses(self):
        status = self.tables["missions"].query("reference == 'primary'")
        self.assertEqual(dict(zip(status["mission"], status["mission_status"])),
                         {"m200": FEASIBLE, "m300": FEASIBLE, "m50": INFEASIBLE})


class ReportNumbersTests(unittest.TestCase):
    """The script that writes the report tables, fed with the tiny missions saved
    under the stage 9 file names (made-up errors and exhaustive check)."""

    @classmethod
    def setUpClass(cls):
        config = {**CONFIG, "score_R": {**CONFIG["score_R"],
                                        "missions": {"test": list(MISSIONS)}},
                  "protocol": {**CONFIG["protocol"], "worked_example_mission": "m300"}}
        split = {"validation": [], "test": list(MISSIONS)}
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            rows, times, _ = plan_all(MISSIONS, "test", config, PREDICTOR,
                                      {"forbid_two_cycles": True}, SEEDS, folder,
                                      with_qaoa=True, planner=stub_planner,
                                      say=lambda text: None, stage9=True)
            pd.DataFrame(rows, columns=ROUTE_COLUMNS).to_csv(folder / "routes.csv", index=False)
            routes = pd.read_csv(folder / "routes.csv", dtype={"seed": str})
            tables = evaluate(routes, MISSIONS, split, config, PREDICTOR, RATES, stage9=True)
            for table_name, table in tables.items():
                table.round(6).to_csv(folder / f"{table_name}.csv", index=False)
            pd.DataFrame(times).to_csv(folder / "planning_times.csv", index=False)
            one = {"model": "forest_td", "subset": "all", "terrain": "ALL", "n": 2}
            pd.DataFrame([{**one, "MAE_mean": 1.0, "MAE_std": 0.0, "RMSE_mean": 2.0,
                           "RMSE_std": 0.0}]).to_csv(folder / "prediction_errors_summary.csv")
            pd.DataFrame([{**one, "seed": 11, "MAE": 1.0, "RMSE": 2.0}]).to_csv(
                folder / "prediction_errors.csv", index=False)
            pd.DataFrame([{"model": "forest_td", "seed": 11, "fit_s": 0.1}]).to_csv(
                folder / "training_times.csv", index=False)
            (folder / "exhaustive_check_predicted.json").write_text(json.dumps({"missions": [
                {"mission": "m50", "qubits": 3, "valid_bit_strings": 2, "bit_strings": 8,
                 "case": "b", "passes": True,
                 "minima": [{"valid": False, "violations": ["over_budget"]}]}]}))
            cls.data = numbers.load(folder, config, MISSIONS)
            cls.blocks = numbers.section_10(cls.data)

    def test_every_block_has_a_marker_in_the_section_files(self):
        text = (ROOT / "report/sections/10_results.md").read_text()
        for name in self.blocks:
            self.assertIn(f"<!-- BEGIN NUMBERS {name} -->", text)
        self.assertEqual(text.count("<!-- BEGIN NUMBERS"), len(self.blocks))
        self.assertIn("<!-- BEGIN NUMBERS test_errors -->",
                      (ROOT / "report/sections/05_predictive_model.md").read_text())
        self.assertIn("1.000 ± 0.000", numbers.section_5(self.data)["test_errors"])

    def test_savings_and_gap_tables_state_their_sign(self):
        for name in ("savings_summary", "savings"):
            self.assertIn("savings_percent_positive_means_compared_route_cheaper",
                          self.blocks[name])
            self.assertIn("Sign: positive = the compared route is cheaper", self.blocks[name])
        for name in ("gap_summary", "gap"):
            self.assertIn("gap_percent_positive_means_QAOA_dearer", self.blocks[name])
            self.assertIn("NOT a saving", self.blocks[name])
        self.assertIn("-108.33", self.blocks["savings"])  # m300, worked out above
        self.assertIn("50.00", self.blocks["planner_feasible"])

    def test_every_mission_is_listed(self):
        for name in ("status", "routes", "beside", "savings"):
            for mission in MISSIONS:
                self.assertIn(mission, self.blocks[name], name)
        self.assertIn("| reference, primary | 2 | 1 | 0 |", self.blocks["counts"])
        self.assertIn("none", self.blocks["sandy"])  # the tiny graphs have no sandy loam

    def test_worked_example_blocks(self):
        one = {**self.data, "names": ["m300"]}
        for name in ("routes", "judged_routes", "missions", "savings", "optimality_gap"):
            one[name] = self.data[name][self.data[name]["mission"] == "m300"]
        blocks = numbers.section_8(one)
        text = (ROOT / "report/sections/08_worked_example.md").read_text()
        for name in blocks:
            self.assertIn(f"<!-- BEGIN NUMBERS {name} -->", text)
        self.assertIn("not a test", blocks["worked_reference"])


if __name__ == "__main__":
    unittest.main()
