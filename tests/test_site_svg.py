"""Unit tests for the scenario graph drawing of scripts/build_site.py.

The 3-node graph is hand-made for the test and never used for results.
"""

import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import build_site as bs  # noqa: E402

SVG_NS = "{http://www.w3.org/2000/svg}"
LABEL = "Constructed scenario, not a real geographic path"

# S -> M -> T, plus T -> M (so M - T can be driven both ways) and a blocked S -> T.
GRAPH = {
    "note": LABEL,
    "nodes": [
        {"id": "S", "x": 0.0, "y": 0.0, "role": "start", "label": "Lab"},
        {"id": "M", "x": 10.0, "y": 0.0, "role": "", "label": ""},
        {"id": "T", "x": 10.0, "y": 10.0, "role": "end", "label": ""},
    ],
    "edges": [
        {"from": "S", "to": "M", "terrain": "ASPHALT", "length_m": 10.0, "blocked": False},
        {"from": "M", "to": "T", "terrain": "SNOW", "length_m": 10.0, "blocked": False},
        {"from": "T", "to": "M", "terrain": "SNOW", "length_m": 10.0, "blocked": False},
        {"from": "S", "to": "T", "terrain": "ICE", "length_m": 14.1, "blocked": True},
    ],
}


def parse(svg_text):
    return ET.fromstring(svg_text)


def with_class(root, name):
    return [el for el in root.iter() if name in (el.get("class") or "").split()]


class TestDrawGraph(unittest.TestCase):
    def test_scenario_label_in_svg(self):
        svg = bs.draw_graph_svg(GRAPH)
        root = parse(svg)
        texts = "".join(root.itertext())
        self.assertIn(LABEL, texts)
        self.assertIn(LABEL, root.find(f"{SVG_NS}title").text)

    def test_one_line_per_connected_pair(self):
        # 4 directed edges over 3 node pairs: M - T is one line with arrows both ways.
        root = parse(bs.draw_graph_svg(GRAPH))
        self.assertEqual(len(with_class(root, "g-edge")), 3)

    def test_direction_marks(self):
        # S>M and S>T one way (1 mark each), M<->T both ways (2 marks): 4 in total.
        root = parse(bs.draw_graph_svg(GRAPH))
        self.assertEqual(len(with_class(root, "g-dir")), 4)

    def test_terrain_classes_and_blocked(self):
        root = parse(bs.draw_graph_svg(GRAPH))
        classes = [el.get("class") for el in with_class(root, "g-edge")]
        self.assertIn("g-edge t-asphalt", classes)
        self.assertIn("g-edge t-snow", classes)
        self.assertIn("g-edge t-ice blocked", classes)
        self.assertEqual(len(with_class(root, "g-blocked-mark")), 1)
        self.assertIn("blocked", "".join(root.itertext()))

    def test_terrain_legend_in_text(self):
        texts = "".join(parse(bs.draw_graph_svg(GRAPH)).itertext())
        for name in ("asphalt", "snow", "ice"):
            self.assertIn(name, texts)
        self.assertNotIn("flooring", texts)  # only terrains that appear are listed

    def test_start_and_goal_labelled(self):
        root = parse(bs.draw_graph_svg(GRAPH))
        texts = "".join(root.itertext())
        self.assertIn("start", texts)
        self.assertIn("goal", texts)
        self.assertIn("Lab", texts)
        self.assertEqual(len(with_class(root, "start")), 1)
        self.assertEqual(len(with_class(root, "end")), 1)

    def test_route_drawn_as_separate_path(self):
        root = parse(bs.draw_graph_svg(GRAPH, route=["S", "M", "T"]))
        routes = with_class(root, "g-route")
        self.assertEqual(len(routes), 1)
        self.assertEqual(routes[0].tag, f"{SVG_NS}polyline")
        self.assertEqual(len(routes[0].get("points").split()), 3)
        # One arrowhead per route step.
        self.assertEqual(len(with_class(root, "g-route-arrow")), 2)

    def test_no_route_when_none(self):
        root = parse(bs.draw_graph_svg(GRAPH, route=None))
        self.assertEqual(with_class(root, "g-route"), [])
        self.assertEqual(with_class(root, "g-route-arrow"), [])

    def test_route_with_unknown_node_fails(self):
        with self.assertRaises(KeyError):
            bs.draw_graph_svg(GRAPH, route=["S", "X"])

    def test_y_axis_points_up(self):
        # T has the larger y in the scenario, so it must be drawn higher (smaller SVG y).
        root = parse(bs.draw_graph_svg(GRAPH))
        circles = {c.get("data-node"): float(c.get("cy")) for c in with_class(root, "g-node")}
        self.assertLess(circles["T"], circles["M"])

    def test_no_inline_style_attributes(self):
        # The site's Content-Security-Policy blocks inline styles, so the SVG uses classes only.
        self.assertNotIn("style=", bs.draw_graph_svg(GRAPH, route=["S", "M", "T"]))

    def test_deterministic(self):
        self.assertEqual(bs.draw_graph_svg(GRAPH, route=["S", "M", "T"]),
                         bs.draw_graph_svg(GRAPH, route=["S", "M", "T"]))


if __name__ == "__main__":
    unittest.main()
