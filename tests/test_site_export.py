"""Unit tests for the readers and exports of scripts/build_site.py (the results viewer).

Every input here is a tiny hand-made row or file written for the test. None of it is a
result, and none of it is ever used for results (constitution IV).
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import build_site as bs  # noqa: E402

SCHEMA = Path(__file__).resolve().parents[1] / "specs/001-results-viewer/contracts/mission-data.schema.json"
LABEL = "Constructed scenario, not a real geographic path"

# A three-node graph S -> M -> T with one blocked shortcut S -> T.
GRAPHML = f"""<?xml version='1.0' encoding='utf-8'?>
<graphml xmlns="http://graphml.graphdrawing.org/xmlns">
  <key id="g_note" for="graph" attr.name="note" attr.type="string" />
  <key id="n_x" for="node" attr.name="x" attr.type="double" />
  <key id="n_y" for="node" attr.name="y" attr.type="double" />
  <key id="n_role" for="node" attr.name="role" attr.type="string" />
  <key id="n_label" for="node" attr.name="label" attr.type="string" />
  <key id="e_terrain" for="edge" attr.name="terrain" attr.type="string" />
  <key id="e_length" for="edge" attr.name="length_m" attr.type="double" />
  <key id="e_blocked" for="edge" attr.name="blocked" attr.type="boolean" />
  <graph id="tiny" edgedefault="directed">
    <data key="g_note">NOTE</data>
    <node id="S"><data key="n_x">0.0</data><data key="n_y">0.0</data><data key="n_role">start</data><data key="n_label">Lab</data></node>
    <node id="M"><data key="n_x">10.0</data><data key="n_y">0.0</data><data key="n_role" /><data key="n_label" /></node>
    <node id="T"><data key="n_x">10.0</data><data key="n_y">10.0</data><data key="n_role">end</data><data key="n_label" /></node>
    <edge source="S" target="M"><data key="e_terrain">ASPHALT</data><data key="e_length">10.0</data><data key="e_blocked">false</data></edge>
    <edge source="M" target="T"><data key="e_terrain">SNOW</data><data key="e_length">10.0</data><data key="e_blocked">false</data></edge>
    <edge source="S" target="T"><data key="e_terrain">ICE</data><data key="e_length">14.1</data><data key="e_blocked">true</data></edge>
  </graph>
</graphml>
"""

# Header of results/test/judged_routes.csv, with only the columns the viewer reads filled.
JUDGED_HEADER = ("reference,reference_label,cost_label,mission,configuration,seed,status,node_sequence,"
                 "edges,mission_status,planner_allows_route,optimum_cost_As,returned,predicted_cost_As,"
                 "reference_cost_As,distance_m,duration_s,violations,valid_planner,valid_reference,"
                 "cost_forest_td_As,valid_forest_td,weak_terrains_on_route,note,r_primary,"
                 "r_ours_infeasible_r0,r_ours_correct_no_route_r1,mission_set")
MISSIONS_HEADER = ("reference,reference_label,mission,mission_status,optimum_route,optimum_cost_As,"
                   "usable_budget_As,time_limit_s,missing_terrains,weak_terrains,note,mission_set")


def judged_row(reference, configuration, seed, status, sequence, planner, ref_cost, violations,
               valid_ref, cost_label="predicted (forest_td@42b8583)"):
    """One hand-made judged route row for mission "tiny"."""
    route = status == "route"
    return ",".join([
        reference, "ref_label", cost_label, "tiny", configuration, seed, status, sequence, "",
        "reference_feasible", str(route), "", str(route), planner, ref_cost,
        "20.0" if route else "", "80.0" if route else "", violations, str(route), str(valid_ref),
        planner, str(route), "SNOW" if route else "", f'"{LABEL}"', "", "", "", "test"])


def write_tiny_results(folder):
    """Write a tiny results folder: missions.csv, judged_routes.csv and one GraphML file."""
    results = folder / "results"
    scenarios = folder / "scenarios"
    results.mkdir()
    scenarios.mkdir()
    (scenarios / "tiny.graphml").write_text(GRAPHML.replace("NOTE", LABEL), encoding="utf-8")
    (results / "missions.csv").write_text("\n".join([
        MISSIONS_HEADER,
        f'primary,ref_label,tiny,reference_feasible,S M T,200.5,250.0,90.0,,SNOW,"{LABEL}",test',
        f'median_band,ref_label,tiny,reference_infeasible,,,250.0,90.0,,,"{LABEL}",test',
        f'median_all_moving,ref_label,tiny,not_scorable,,,250.0,90.0,ICE,,"{LABEL}",test',
    ]) + "\n", encoding="utf-8")
    (results / "judged_routes.csv").write_text("\n".join([
        JUDGED_HEADER,
        judged_row("primary", "simple_reference", "deterministic", "no feasible route", "", "", "",
                   "", False, cost_label="distance"),
        judged_row("primary", "proposed", "11", "route", "S M T", "190.25", "260.0",
                   "over_budget_reference", False),
        judged_row("primary", "proposed", "23", "route", "S M T", "190.25", "", "", False),
    ]) + "\n", encoding="utf-8")
    return results, scenarios


class TestReaders(unittest.TestCase):
    def test_to_number_empty_is_none_not_zero(self):
        self.assertIsNone(bs.to_number(""))
        self.assertEqual(bs.to_number("1437.60334"), 1437.60334)
        self.assertEqual(bs.to_number("0.0"), 0.0)

    def test_to_bool(self):
        self.assertIs(bs.to_bool("True"), True)
        self.assertIs(bs.to_bool("False"), False)
        with self.assertRaises(ValueError):
            bs.to_bool("")

    def test_split_sequence(self):
        self.assertEqual(bs.split_sequence("D A B"), ["D", "A", "B"])
        self.assertIsNone(bs.split_sequence(""))

    def test_split_violations(self):
        self.assertEqual(bs.split_violations("over_budget_reference;over_time"),
                         ["over_budget_reference", "over_time"])
        self.assertEqual(bs.split_violations(""), [])

    def test_split_terrains(self):
        self.assertEqual(bs.split_terrains("SANDY_LOAM SNOW"), ["SANDY_LOAM", "SNOW"])
        self.assertEqual(bs.split_terrains(""), [])

    def test_read_csv_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.csv"
            path.write_text('a,b\n1,"x, y"\n', encoding="utf-8")
            self.assertEqual(bs.read_csv_rows(path), [{"a": "1", "b": "x, y"}])

    def test_read_graphml(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tiny.graphml"
            path.write_text(GRAPHML.replace("NOTE", LABEL), encoding="utf-8")
            graph = bs.read_graphml(path)
        self.assertEqual(graph["note"], LABEL)
        self.assertEqual([n["id"] for n in graph["nodes"]], ["S", "M", "T"])
        self.assertEqual(graph["nodes"][0], {"id": "S", "x": 0.0, "y": 0.0, "role": "start", "label": "Lab"})
        self.assertEqual(graph["edges"][2], {"from": "S", "to": "T", "terrain": "ICE",
                                             "length_m": 14.1, "blocked": True})

    def test_read_graphml_rejects_other_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tiny.graphml"
            path.write_text(GRAPHML.replace("NOTE", "A real road"), encoding="utf-8")
            with self.assertRaises(ValueError):
                bs.read_graphml(path)

    def test_source_link_is_pinned(self):
        self.assertEqual(bs.source_link("results/test/missions.csv"),
                         "https://github.com/Raven-V1/qff2026-quantamrp/blob/f457919/results/test/missions.csv")


class TestDisplay(unittest.TestCase):
    def test_fmt_number_none_is_not_defined(self):
        self.assertEqual(bs.fmt_number(None, 1), "not defined")
        self.assertEqual(bs.fmt_number(1437.60334, 1), "1437.6")
        self.assertEqual(bs.fmt_number(0.0, 1), "0.0")
        self.assertEqual(bs.fmt_number(41.873731, 2), "41.87")

    def test_fmt_cost_has_unit(self):
        self.assertEqual(bs.fmt_cost(1056.140881), "1056.1 A·s")
        self.assertEqual(bs.fmt_cost(None), "not defined")

    def test_fmt_route(self):
        self.assertEqual(bs.fmt_route(["D", "A", "B"]), "D → A → B")
        self.assertEqual(bs.fmt_route(None), "No feasible route returned")

    def test_configuration_names(self):
        self.assertEqual(bs.config_name("simple_reference"), "Distance-based reference")
        self.assertEqual(bs.config_name("classical_control"), "Exact classical solver (predicted costs)")
        self.assertEqual(bs.config_name("proposed"), "QAOA planner, route A (the answer)")
        self.assertEqual(bs.config_name("beside_route_b"), "QAOA route B (reported beside)")
        self.assertEqual(bs.config_name("beside_random_total_shots"), "Random control, same total shots")
        self.assertEqual(bs.config_name("beside_random_final_shots"), "Random control, final-run shots")
        with self.assertRaises(KeyError):
            bs.config_name("unknown")

    def test_seeded_configurations(self):
        seeded = [c["key"] for c in bs.CONFIGURATIONS if c["seeded"]]
        self.assertEqual(seeded, ["proposed", "beside_route_b", "beside_random_total_shots",
                                  "beside_random_final_shots"])


class TestExportMission(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.results, self.scenarios = write_tiny_results(Path(self.tmp.name))
        self.data = bs.export_mission("tiny", self.results, self.scenarios, "test")

    def tearDown(self):
        self.tmp.cleanup()

    def test_matches_schema_required_keys(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        for key in schema["required"]:
            self.assertIn(key, self.data)
        self.assertEqual(self.data["note"], LABEL)
        self.assertEqual(self.data["source_commit"], "f457919")
        self.assertEqual(self.data["mission_set"], "test")
        result_keys = schema["properties"]["results"]["items"]["required"]
        for row in self.data["results"]:
            for key in result_keys:
                self.assertIn(key, row)
        ref_keys = schema["properties"]["references"]["additionalProperties"]["required"]
        for ref in self.data["references"].values():
            for key in ref_keys:
                self.assertIn(key, ref)

    def test_budget_full_precision_with_source(self):
        self.assertEqual(self.data["budget"]["usable_budget_As"], 250.0)
        self.assertEqual(self.data["budget"]["time_limit_s"], 90.0)
        self.assertTrue(self.data["budget"]["source"].endswith("missions.csv"))

    def test_reference_statuses(self):
        refs = self.data["references"]
        self.assertEqual(refs["primary"]["optimum_route"], ["S", "M", "T"])
        self.assertEqual(refs["primary"]["optimum_cost_As"], 200.5)
        self.assertEqual(refs["primary"]["weak_terrains"], ["SNOW"])
        # Infeasible: no optimum route, and the cost stays null, never 0.
        self.assertIsNone(refs["median_band"]["optimum_route"])
        self.assertIsNone(refs["median_band"]["optimum_cost_As"])
        self.assertEqual(refs["median_all_moving"]["status"], "not_scorable")
        self.assertEqual(refs["median_all_moving"]["missing_terrains"], ["ICE"])

    def test_no_feasible_route_keeps_null_sequence(self):
        row = self.data["results"][0]
        self.assertEqual(row["status"], "no feasible route")
        self.assertIsNone(row["node_sequence"])
        self.assertIsNone(row["predicted_cost_As"])
        self.assertIsNone(row["distance_m"])
        self.assertEqual(row["violations"], [])
        self.assertEqual(row["cost_label"], "distance")

    def test_route_row_values(self):
        row = self.data["results"][1]
        self.assertEqual(row["seed"], "11")
        self.assertEqual(row["node_sequence"], ["S", "M", "T"])
        self.assertEqual(row["predicted_cost_As"], 190.25)
        self.assertEqual(row["forest_td_cost_As"], 190.25)
        self.assertEqual(row["reference_cost_As"], 260.0)
        self.assertEqual(row["violations"], ["over_budget_reference"])
        self.assertIs(row["valid_planner"], True)
        self.assertIs(row["valid_reference"], False)
        self.assertEqual(row["weak_terrains_on_route"], ["SNOW"])
        self.assertTrue(row["source"].endswith("judged_routes.csv"))

    def test_empty_reference_cost_is_null(self):
        self.assertIsNone(self.data["results"][2]["reference_cost_As"])

    def test_graph_included(self):
        self.assertEqual(len(self.data["graph"]["nodes"]), 3)
        self.assertEqual(len(self.data["graph"]["edges"]), 3)
        self.assertTrue(self.data["graph"]["source"].endswith("tiny.graphml"))

    def test_unknown_mission_fails(self):
        with self.assertRaises(ValueError):
            bs.export_mission("other", self.results, self.scenarios, "test")


if __name__ == "__main__":
    unittest.main()


class TestMissionIdentity(unittest.TestCase):
    """Readable names and descriptions, on a hand-made 3 by 3 grid and a labelled graph."""

    def grid(self):
        nodes = []
        for i, letter in enumerate("ABCDEFGHI"):
            role = {"D": "start", "I": "end", "A": "waypoint"}.get(letter, "")
            nodes.append({"id": letter, "x": 10.0 * (i % 3), "y": 10.0 * (i // 3), "role": role, "label": ""})
        edges = [{"from": "A", "to": "B", "terrain": "SNOW", "length_m": 10.0, "blocked": False},
                 {"from": "B", "to": "C", "terrain": "ICE", "length_m": 10.0, "blocked": True}]
        return {"note": LABEL, "nodes": nodes, "edges": edges}

    def test_position_names(self):
        graph = self.grid()
        names = {n["id"]: bs.position_name(n, graph) for n in graph["nodes"]}
        self.assertEqual(names["A"], "south-west corner")
        self.assertEqual(names["B"], "south side")
        self.assertEqual(names["D"], "west side")
        self.assertEqual(names["E"], "centre")
        self.assertEqual(names["I"], "north-east corner")

    def test_grid_identity(self):
        ident = bs.mission_identity("grid3x3_s23_m0", self.grid(), {})
        self.assertEqual(ident["display_name"], "Grid 23, mission 1")
        self.assertEqual(ident["route_phrase"], "From the west side (D) to the north-east corner (I), "
                                                "stopping at the south-west corner (A).")
        self.assertIn("A 3 by 3 grid of points 10 m apart", ident["description"])
        self.assertIn("2 one-way edges over ice and snow; 1 of them is blocked.", ident["description"])
        self.assertEqual(ident["source"], "configs/scenarios/grid/grid3x3_s23_m0.yaml")

    def test_story_identity_uses_labels(self):
        graph = self.grid()
        for node in graph["nodes"]:
            node["label"] = {"D": "Lab", "I": "Hangar", "A": "Mast"}.get(node["id"], "")
        stories = {"station": {"title": "Test station", "story": "A made-up story.", "source": "x.yaml"}}
        ident = bs.mission_identity("station", graph, stories)
        self.assertEqual(ident["display_name"], "Test station")
        self.assertEqual(ident["route_phrase"], "From the Lab (D) to the Hangar (I), stopping at the Mast (A).")
        self.assertTrue(ident["description"].startswith("A made-up story. "))

    def test_needs_one_start_and_end(self):
        graph = self.grid()
        graph["nodes"][3]["role"] = ""
        with self.assertRaises(ValueError):
            bs.mission_identity("grid3x3_s23_m0", graph, {})


class TestIcons(unittest.TestCase):
    def test_icon_is_decorative_and_inherits_colour(self):
        svg = bs.icon("map")
        self.assertTrue(svg.startswith('<svg class="icon" aria-hidden="true" focusable="false" fill="currentColor" '))
        self.assertNotIn("style=", svg)


class TestHeadlineNumbers(unittest.TestCase):
    """headline_numbers() on tiny hand-made result files (never used for results)."""

    def write(self, folder, name, text):
        (folder / f"{name}.csv").write_text(text, encoding="utf-8")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name)
        self.write(folder, "prediction_errors_summary",
                   "model,subset,terrain,n,seeds,MAE_mean,MAE_std,RMSE_mean,RMSE_std,evaluation_set\n"
                   "mean,moving,ALL,10,3,30.0,0,40,0,TEST segments\n"
                   "distance,moving,ALL,10,3,31.004,0,41,0,TEST segments\n"
                   "forest_td,moving,ALL,10,3,16.196,0.1,23,0.1,TEST segments\n"
                   "forest_td,all,ALL,12,3,99.0,0,99,0,TEST segments\n")
        self.write(folder, "missions",
                   "reference,mission,mission_status\n"
                   "primary,a,reference_feasible\nprimary,b,reference_infeasible\n"
                   "median_band,a,reference_feasible\nmedian_band,b,reference_feasible\n")
        self.write(folder, "planner_feasible",
                   "mission,configuration,seed,optimum\n"
                   "a,proposed,11,True\na,proposed,23,False\n"
                   "a,beside_random_total_shots,11,True\na,beside_random_total_shots,23,True\n")
        self.write(folder, "score_R",
                   "reference,rule,configuration,seed,R,M\n"
                   "primary,primary,simple_reference,deterministic,0.0,1.0\n"
                   "primary,primary,proposed,11,0.0,1.0\n"
                   "primary,primary,proposed,mean over seeds,0.0,\n")
        self.write(folder, "savings_summary",
                   "reference,kind,first,second,seed,missions,matched\n"
                   "primary,savings,simple_reference,proposed,11,2.0,0.0\n"
                   "primary,savings,simple_reference,proposed,mean over seeds,,\n")
        self.folder = folder

    def tearDown(self):
        self.tmp.cleanup()

    def test_values_and_sources(self):
        items = {i["key"]: i for i in bs.headline_numbers(self.folder)}
        self.assertEqual(items["mae"]["value"], "16.20 A·s")
        self.assertIn("30.00 (training average) and 31.00 (distance only)", items["mae"]["detail"])
        self.assertEqual(items["feasible"]["value"], "1 of 2")
        self.assertIn("primary test reference: 1 of 2", items["feasible"]["detail"])
        self.assertEqual(items["qaoa"]["value"], "1 of 2")
        self.assertIn("2 of 2", items["qaoa"]["detail"])
        self.assertEqual(items["score"]["value"], "0.0")
        self.assertEqual(items["savings"]["value"], "not defined")
        for item in items.values():
            self.assertTrue(item["source"].endswith(".csv"))

    def test_savings_pair_stops_the_build(self):
        self.write(self.folder, "savings_summary",
                   "reference,kind,first,second,seed,missions,matched\n"
                   "primary,savings,simple_reference,proposed,11,2.0,1.0\n")
        with self.assertRaises(ValueError):
            bs.headline_numbers(self.folder)

    def test_different_scores_stop_the_build(self):
        self.write(self.folder, "score_R",
                   "reference,rule,configuration,seed,R,M\n"
                   "primary,primary,simple_reference,deterministic,0.0,1.0\n"
                   "primary,primary,proposed,11,100.0,1.0\n")
        with self.assertRaises(ValueError):
            bs.headline_numbers(self.folder)
