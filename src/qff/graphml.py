"""Export a scenario as GraphML, so the map can optionally be opened in yEd.

The export is generated from the YAML file and is never edited by hand: changes
made in yEd do not flow back into the scenario.

GraphML is an XML text format. It carries two kinds of information here:
  - plain attributes (x, y, terrain, length_m, blocked) that any graph tool reads;
  - "y:" drawing instructions that only yEd understands, so that nodes appear at
    their map positions instead of on top of each other.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from qff.figures import STYLES
from qff.scenarios import SCENARIO_NOTE, Scenario

G = "http://graphml.graphdrawing.org/xmlns"
Y = "http://www.yworks.com/xml/graphml"

# yEd only offers a few line patterns.
YED_LINES = {"ASPHALT": "line", "FLOORING": "dashed", "ICE": "dotted",
             "SANDY_LOAM": "dashed_dotted", "SNOW": "dashed_dotted"}


def _el(parent: ET.Element, tag: str, namespace: str = G, **attributes: str) -> ET.Element:
    """Add one XML element under `parent`."""
    return ET.SubElement(parent, f"{{{namespace}}}{tag}", attributes)


def write_graphml(scenario: Scenario, path: Path) -> Path:
    ET.register_namespace("", G)
    ET.register_namespace("y", Y)
    root = ET.Element(f"{{{G}}}graphml")

    # Declare every attribute before using it.
    keys = [
        ("g_note", "graph", "note", "string"),
        ("n_x", "node", "x", "double"), ("n_y", "node", "y", "double"),
        ("n_role", "node", "role", "string"), ("n_label", "node", "label", "string"),
        ("e_terrain", "edge", "terrain", "string"), ("e_length", "edge", "length_m", "double"),
        ("e_blocked", "edge", "blocked", "boolean"),
    ]
    for key_id, owner, name, kind in keys:
        _el(root, "key", id=key_id, **{"for": owner, "attr.name": name, "attr.type": kind})
    _el(root, "key", id="n_graphics", **{"for": "node", "yfiles.type": "nodegraphics"})
    _el(root, "key", id="e_graphics", **{"for": "edge", "yfiles.type": "edgegraphics"})

    graph = _el(root, "graph", id=scenario.name, edgedefault="directed")
    _el(graph, "data", key="g_note").text = SCENARIO_NOTE

    m = scenario.mission
    scale = 150 / min(e.length_m for e in scenario.edges)  # shortest edge = 150 pixels
    for name, node in scenario.nodes.items():
        role = ("start" if name == m.start else "end" if name == m.end
                else "waypoint" if name in m.waypoints else "")
        element = _el(graph, "node", id=name)
        for key, value in (("n_x", node.x), ("n_y", node.y), ("n_role", role), ("n_label", node.label)):
            _el(element, "data", key=key).text = str(value)
        shape = _el(_el(element, "data", key="n_graphics"), "ShapeNode", Y)
        # Screen coordinates grow downwards, map coordinates grow upwards: flip y.
        _el(shape, "Geometry", Y, x=f"{node.x * scale:.1f}", y=f"{-node.y * scale:.1f}",
            width="46", height="46")
        _el(shape, "Fill", Y, color="#FFE08A" if role else "#FFFFFF", transparent="false")
        _el(shape, "NodeLabel", Y).text = f"{name}\n{role}" if role else name
        _el(shape, "Shape", Y, type={"start": "rectangle", "waypoint": "diamond"}.get(role, "ellipse"))

    for i, e in enumerate(scenario.edges):
        element = _el(graph, "edge", id=f"e{i}", source=e.source, target=e.target)
        blocked = "true" if e.blocked else "false"
        for key, value in (("e_terrain", e.terrain), ("e_length", f"{e.length_m:.6f}"),
                           ("e_blocked", blocked)):
            _el(element, "data", key=key).text = value
        line = _el(_el(element, "data", key="e_graphics"), "PolyLineEdge", Y)
        code, colour, _ = STYLES[e.terrain]
        _el(line, "LineStyle", Y, color=colour.upper(), type=YED_LINES[e.terrain], width="3.0")
        _el(line, "Arrows", Y, source="none", target="standard")
        _el(line, "EdgeLabel", Y).text = (f"{code} {e.length_m:.1f} m"
                                          + (" BLOCKED" if e.blocked else ""))

    ET.indent(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
    return path
