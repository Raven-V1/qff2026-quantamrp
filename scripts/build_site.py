"""Build the QuantaMRP results viewer: a static website in site/.

    .venv/bin/python scripts/build_site.py            # writes site/
    .venv/bin/python scripts/build_site.py --out DIR  # writes DIR instead

Normally run through `bash scripts/build_site.sh`, which first builds the report PDF.

What this script does, and what it never does:
- It READS committed result files only (results/test/, results/scenarios/) and writes
  finished HTML, JSON and copies of files into the output folder.
- It NEVER imports the pipeline package `qff`, and never runs the predictor, the QAOA
  planner or the evaluator. Every number on the site is copied from a committed file;
  the only change is rounding for display (constitution principle I).
- Standard library only, so it runs in the pinned .venv without new dependencies.

The output folder is deleted and recreated on every run, so nothing old can survive
in it. Two runs on the same commit give byte-identical files (no dates, sorted output).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/test"
SCENARIOS = ROOT / "results/scenarios"
SITE_SRC = ROOT / "site_src"

# All result files the site shows are taken from this commit (the frozen test results).
# `git diff f457919 HEAD -- results/test results/scenarios` was empty on 2026-12-01.
SOURCE_COMMIT = "f457919"
REPO_URL = "https://github.com/Raven-V1/qff2026-quantamrp"

SCENARIO_LABEL = "Constructed scenario, not a real geographic path"
COST_LABEL = "A·s, charge proxy, not energy"

REFERENCES = ["primary", "median_band", "median_all_moving"]
REFERENCE_NAMES = {
    "primary": "Primary test reference",
    "median_band": "Sensitivity: median_band",
    "median_all_moving": "Sensitivity: median_all_moving",
}
SEEDS = ["11", "23", "37"]

# The planners, in the order the files and the report use. "seeded" planners have one
# result per seed (11, 23, 37); the others are deterministic.
CONFIGURATIONS = [
    {"key": "simple_reference", "name": "Distance-based reference", "seeded": False},
    {"key": "classical_control", "name": "Exact classical solver (predicted costs)", "seeded": False},
    {"key": "proposed", "name": "QAOA planner, route A (the answer)", "seeded": True},
    {"key": "beside_route_b", "name": "QAOA route B (reported beside)", "seeded": True},
    {"key": "beside_random_total_shots", "name": "Random control, same total shots", "seeded": True},
    {"key": "beside_random_final_shots", "name": "Random control, final-run shots", "seeded": True},
]
RANDOM_CONTROL_NOTE = "Control baseline, uniform random bit strings, not data"

# Pages that exist in this build. The navigation and the cross-links only point to
# pages in this list, so the site never links to a page that is not built yet.
PAGES = {
    "missions": "/missions/",
}
NAV = [("Missions", "missions")]

GRAPHML_NS = "{http://graphml.graphdrawing.org/xmlns}"


# ---------------------------------------------------------------- readers

def read_csv_rows(path):
    """All rows of a CSV file as dictionaries of strings (no conversion)."""
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def to_number(text):
    """A number from a CSV cell. An empty cell means "no value" and becomes None.

    It must never become 0: an empty reference cost is "not defined", which is a
    different statement from "costs nothing".
    """
    text = text.strip()
    return None if text == "" else float(text)


def to_bool(text):
    """True/False as written by pandas. Anything else is an error, not a guess."""
    if text == "True":
        return True
    if text == "False":
        return False
    raise ValueError(f"expected True or False, got {text!r}")


def split_sequence(text):
    """A node sequence "D A B" as a list, or None when no route was returned."""
    return text.split() if text.strip() else None


def split_violations(text):
    """Violation names are joined with ";" in the files (see src/qff/report_tables.py)."""
    return [name for name in text.split(";") if name]


def split_terrains(text):
    """Terrain lists are joined with spaces in the files."""
    return text.split()


def repo_path(path):
    """A path relative to the repository root, written with "/" (for links and JSON)."""
    path = Path(path).resolve()
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        # Only happens in the unit tests, which use a temporary folder.
        return path.as_posix()


def source_link(path):
    """Link to a file on GitHub at the pinned results commit (research.md R7)."""
    return f"{REPO_URL}/blob/{SOURCE_COMMIT}/{path}"


def read_graphml(path):
    """Nodes and edges of a scenario graph written by scripts/draw_scenario.py.

    The file maps its attributes to keys such as "n_x"; the <key> elements say which
    key holds which attribute, so we read those first instead of trusting the key ids.
    The graph's note must be the scenario label: a graph without it is refused.
    """
    root = ET.parse(path).getroot()
    names = {key.get("id"): key.get("attr.name") for key in root.findall(f"{GRAPHML_NS}key")}
    graph = root.find(f"{GRAPHML_NS}graph")

    def data(element):
        values = {}
        for item in element.findall(f"{GRAPHML_NS}data"):
            name = names.get(item.get("key"))
            if name:  # skips the yEd drawing keys, which have no attribute name
                values[name] = item.text or ""
        return values

    note = data(graph).get("note", "")
    if note != SCENARIO_LABEL:
        raise ValueError(f"{path}: graph note is {note!r}, expected {SCENARIO_LABEL!r}")
    nodes = []
    for node in graph.findall(f"{GRAPHML_NS}node"):
        values = data(node)
        nodes.append({"id": node.get("id"), "x": float(values["x"]), "y": float(values["y"]),
                      "role": values.get("role", ""), "label": values.get("label", "")})
    edges = []
    for edge in graph.findall(f"{GRAPHML_NS}edge"):
        values = data(edge)
        edges.append({"from": edge.get("source"), "to": edge.get("target"),
                      "terrain": values["terrain"], "length_m": float(values["length_m"]),
                      "blocked": values["blocked"] == "true"})
    return {"note": note, "nodes": nodes, "edges": edges}


# ---------------------------------------------------------------- display helpers

def fmt_number(value, decimals):
    """A number rounded for display; a missing value is written "not defined"."""
    return "not defined" if value is None else f"{value:.{decimals}f}"


def fmt_cost(value):
    """A cost with its unit. The "charge proxy, not energy" label sits in the headers."""
    return "not defined" if value is None else f"{value:.1f} A·s"


def fmt_route(sequence, status="no feasible route"):
    """A route as "D → A → B", or the reason why there is none."""
    if sequence:
        return " → ".join(sequence)
    if status == "no feasible route":
        return "No feasible route returned"
    return f"No route returned ({status})"


def config_name(key):
    """Display name of a configuration key such as "proposed"."""
    for config in CONFIGURATIONS:
        if config["key"] == key:
            return config["name"]
    raise KeyError(key)


def esc(text):
    """Escape text for HTML. Every value from a file goes through this."""
    return html.escape(str(text), quote=True)


def terrain_name(terrain):
    """"SANDY_LOAM" -> "sandy loam"."""
    return terrain.lower().replace("_", " ")


# ---------------------------------------------------------------- graph drawing

SVG_WIDTH = 640
SVG_MARGIN = 56
TERRAINS = ["ASPHALT", "FLOORING", "ICE", "SANDY_LOAM", "SNOW"]


def _layout(graph):
    """Scale the scenario coordinates (metres) into the SVG box.

    The scenario's y axis points up (as in the report figures), the SVG's y axis points
    down, so y is flipped. Both axes use the same scale, so distances keep their shape.
    """
    xs = [n["x"] for n in graph["nodes"]]
    ys = [n["y"] for n in graph["nodes"]]
    span = max(max(xs) - min(xs), max(ys) - min(ys)) or 1.0
    scale = (SVG_WIDTH - 2 * SVG_MARGIN) / span
    height = (max(ys) - min(ys)) * scale + 2 * SVG_MARGIN
    points = {n["id"]: (SVG_MARGIN + (n["x"] - min(xs)) * scale,
                        SVG_MARGIN + (max(ys) - n["y"]) * scale) for n in graph["nodes"]}
    return points, height


def _f(value):
    """Coordinates with one decimal: enough for the screen, and stable text output."""
    return f"{value:.1f}"


def _arrowhead(tip, tail, size, css_class):
    """A small triangle at `tip`, pointing away from `tail`."""
    (x1, y1), (x2, y2) = tail, tip
    length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1.0
    ux, uy = (x2 - x1) / length, (y2 - y1) / length  # unit vector along the edge
    px, py = -uy, ux                                  # perpendicular to it
    base_x, base_y = x2 - ux * size, y2 - uy * size
    points = [(x2, y2), (base_x + px * size * 0.5, base_y + py * size * 0.5),
              (base_x - px * size * 0.5, base_y - py * size * 0.5)]
    return f'<polygon class="{css_class}" points="{" ".join(_f(x) + "," + _f(y) for x, y in points)}"/>'


def _towards(start, end, distance):
    """The point `distance` pixels from `start` on the way to `end`."""
    (x1, y1), (x2, y2) = start, end
    length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1.0
    return (x1 + (x2 - x1) / length * distance, y1 + (y2 - y1) / length * distance)


def draw_graph_svg(graph, route=None, title=""):
    """The scenario graph as inline SVG, with `route` (a node list) drawn on top.

    - One line per connected pair of nodes. Small grey arrowheads near the end show the
      allowed direction; a pair that can be driven both ways gets one at each end.
    - Terrain is shown by the line pattern (CSS class t-<terrain>) and by the legend,
      not by colour alone. Blocked edges get a red cross and the word "blocked".
    - The route is one separate polyline with a blue arrowhead per step.
    - The scenario label is written inside the picture and in its <title>.
    Styling is done with CSS classes only (no style="..."), because the site's
    Content-Security-Policy does not allow inline styles.
    """
    points, height = _layout(graph)
    legend_y = height + 8
    total_height = legend_y + 40
    radius = 15
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SVG_WIDTH} {_f(total_height)}" '
             f'role="img" aria-label="{esc(title or SCENARIO_LABEL)}">',
             f"<title>{esc((title + '. ') if title else '')}{esc(SCENARIO_LABEL)}</title>",
             f'<rect class="g-bg" x="0" y="0" width="{SVG_WIDTH}" height="{_f(total_height)}"/>',
             f'<text class="g-label" x="12" y="22">{esc(SCENARIO_LABEL)}</text>']

    # Group directed edges into node pairs, keeping the order of the file.
    pairs = {}
    for edge in graph["edges"]:
        key = tuple(sorted((edge["from"], edge["to"])))
        pairs.setdefault(key, []).append(edge)

    for (a, b), edges in pairs.items():
        first = edges[0]
        classes = f"g-edge t-{first['terrain'].lower()}" + (" blocked" if first["blocked"] else "")
        (x1, y1), (x2, y2) = points[a], points[b]
        parts.append(f'<line class="{classes}" x1="{_f(x1)}" y1="{_f(y1)}" x2="{_f(x2)}" y2="{_f(y2)}"/>')
        for edge in edges:
            # Direction mark just outside the target node's circle.
            start, end = points[edge["from"]], points[edge["to"]]
            tip = _towards(end, start, radius + 3)
            parts.append(_arrowhead(tip, start, 9, "g-dir"))
        if first["blocked"]:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            parts.append(f'<path class="g-blocked-mark" d="M{_f(mx - 6)},{_f(my - 6)} L{_f(mx + 6)},{_f(my + 6)} '
                         f'M{_f(mx - 6)},{_f(my + 6)} L{_f(mx + 6)},{_f(my - 6)}"/>')
            parts.append(f'<text class="g-small" x="{_f(mx + 9)}" y="{_f(my - 8)}">blocked</text>')

    if route:
        coords = [points[node] for node in route]  # KeyError for an unknown node, on purpose
        parts.append('<polyline class="g-route" points="'
                     + " ".join(f"{_f(x)},{_f(y)}" for x, y in coords) + '"/>')
        for start, end in zip(coords, coords[1:]):
            # Arrowhead at the middle of each step, so it is not hidden by the node circle.
            middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
            tip = _towards(middle, end, 7)
            parts.append(_arrowhead(tip, start, 14, "g-route-arrow"))

    role_text = {"start": "start", "end": "goal", "waypoint": "waypoint"}
    for node in graph["nodes"]:
        x, y = points[node["id"]]
        role = node["role"]
        classes = "g-node" + (f" {esc(role)}" if role else "")
        parts.append(f'<circle class="{classes}" data-node="{esc(node["id"])}" '
                     f'cx="{_f(x)}" cy="{_f(y)}" r="{radius}"/>')
        parts.append(f'<text class="g-text" x="{_f(x)}" y="{_f(y + 4.5)}" text-anchor="middle">'
                     f'{esc(node["id"])}</text>')
        caption = " ".join(t for t in (node["label"], role_text.get(role, "")) if t)
        if caption:
            parts.append(f'<text class="g-small" x="{_f(x)}" y="{_f(y + radius + 14)}" '
                         f'text-anchor="middle">{esc(caption)}</text>')

    # Legend: one short sample line per terrain that appears, with its name in text.
    used = [t for t in TERRAINS if any(e["terrain"] == t for e in graph["edges"])]
    x = 12
    for terrain in used:
        parts.append(f'<line class="g-key t-{terrain.lower()}" x1="{x}" y1="{_f(legend_y + 16)}" '
                     f'x2="{x + 34}" y2="{_f(legend_y + 16)}"/>')
        parts.append(f'<text class="g-small" x="{x + 40}" y="{_f(legend_y + 20)}">{esc(terrain_name(terrain))}</text>')
        x += 40 + 8 * len(terrain_name(terrain)) + 26
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------- exports

def route_result(row, source):
    """One judged route row as a plain dictionary (full precision, None for empty)."""
    return {
        "reference": row["reference"],
        "configuration": row["configuration"],
        "seed": row["seed"],
        "status": row["status"],
        "node_sequence": split_sequence(row["node_sequence"]),
        # predicted_cost_As is the planner's own cost; its basis is in cost_label
        # ("distance" for the distance-based reference, the forest_td prediction for
        # the others). The forest_td prediction of every route is cost_forest_td_As.
        "cost_label": row["cost_label"],
        "predicted_cost_As": to_number(row["predicted_cost_As"]),
        "forest_td_cost_As": to_number(row["cost_forest_td_As"]),
        "reference_cost_As": to_number(row["reference_cost_As"]),
        "distance_m": to_number(row["distance_m"]),
        "duration_s": to_number(row["duration_s"]),
        "valid_planner": to_bool(row["valid_planner"]),
        "valid_reference": to_bool(row["valid_reference"]),
        "violations": split_violations(row["violations"]),
        "weak_terrains_on_route": split_terrains(row["weak_terrains_on_route"]),
        "source": source,
    }


def export_mission(mission_id, results_dir, scenarios_dir, mission_set):
    """All data of one mission page, in the shape of contracts/mission-data.schema.json.

    `results_dir` is results/test for the 9 test missions and results/test/worked_example
    for the worked example, which has its own files.
    """
    missions_path = Path(results_dir) / "missions.csv"
    judged_path = Path(results_dir) / "judged_routes.csv"
    graph_path = Path(scenarios_dir) / f"{mission_id}.graphml"
    mission_rows = [r for r in read_csv_rows(missions_path) if r["mission"] == mission_id]
    if not mission_rows:
        raise ValueError(f"mission {mission_id} not in {missions_path}")
    for row in mission_rows:
        if row["mission_set"] != mission_set:
            raise ValueError(f"{mission_id} is in set {row['mission_set']}, not {mission_set}")

    first = mission_rows[0]
    references = {}
    for row in mission_rows:
        references[row["reference"]] = {
            "status": row["mission_status"],
            "optimum_route": split_sequence(row["optimum_route"]),
            "optimum_cost_As": to_number(row["optimum_cost_As"]),
            "weak_terrains": split_terrains(row["weak_terrains"]),
            "missing_terrains": split_terrains(row["missing_terrains"]),
            "source": repo_path(missions_path),
        }
    results = [route_result(r, repo_path(judged_path))
               for r in read_csv_rows(judged_path) if r["mission"] == mission_id]
    graph = read_graphml(graph_path)
    return {
        "mission": mission_id,
        "mission_set": mission_set,
        "note": SCENARIO_LABEL,
        "source_commit": SOURCE_COMMIT,
        "cost_unit": COST_LABEL,
        "budget": {"usable_budget_As": to_number(first["usable_budget_As"]),
                   "time_limit_s": to_number(first["time_limit_s"]),
                   "source": repo_path(missions_path)},
        "references": references,
        "graph": {"nodes": graph["nodes"], "edges": graph["edges"], "source": repo_path(graph_path)},
        "results": results,
    }


def test_mission_ids():
    """The 9 test missions, in the order of results/test/missions.csv."""
    ids = []
    for row in read_csv_rows(RESULTS / "missions.csv"):
        if row["mission"] not in ids:
            ids.append(row["mission"])
    if len(ids) != 9:
        raise ValueError(f"expected 9 test missions, found {len(ids)}")
    return ids


# ---------------------------------------------------------------- HTML pieces

def render(template_name, **values):
    """Fill a template from site_src/templates with string.Template.

    `substitute` (not `safe_substitute`) raises an error when a placeholder is left
    unfilled, so a forgotten value can never reach the site silently. Values must
    already be escaped HTML.
    """
    text = (SITE_SRC / "templates" / template_name).read_text(encoding="utf-8")
    return Template(text).substitute(values)


def nav_html(current):
    items = []
    for label, page in NAV:
        mark = ' aria-current="page"' if page == current else ""
        items.append(f'<li><a href="{PAGES[page]}"{mark}>{esc(label)}</a></li>\n')
    return "".join(items)


def page_html(title, description, content, current="", scripts=""):
    about = f'<a href="{PAGES["about"]}">About</a>' if "about" in PAGES else "About"
    return render("page.html", title=esc(title), description=esc(description), content=content,
                  nav=nav_html(current), home_href=PAGES.get("home", PAGES["missions"]),
                  scripts=scripts, about_link=about, repo_url=REPO_URL, source_commit=SOURCE_COMMIT)


def write_text(path, text):
    """Write UTF-8 with "\\n" line ends on every system, so builds are byte-identical."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def write_json(path, data):
    write_text(path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def mark(ok, yes="Yes", no="No"):
    """Valid / invalid as text plus colour (the colour is never the only signal)."""
    return (f'<span class="mark mark-valid">{yes}</span>' if ok
            else f'<span class="mark mark-invalid">{no}</span>')


def weak_marks(terrains):
    if not terrains:
        return '<span class="mark-none">none</span>'
    return " ".join(f'<span class="mark mark-weak">{esc(terrain_name(t))} WEAK</span>' for t in terrains)


def source_item(path, what):
    return f'<li><a href="{esc(source_link(path))}"><code>{esc(path)}</code></a>: {esc(what)}</li>'


def not_defined_reason(result, short=False):
    """Why a value of a route result is missing, for the "not defined (...)" text."""
    if result["node_sequence"] is None:
        return "no route" if short else "no route returned"
    return "empty in source" if short else "empty in the source file"


def value_or_reason(result, field, formatter, short=False):
    """A value of a route result, or "not defined (reason)" when it is empty.

    `short` gives a shorter reason for narrow table cells.
    """
    value = result[field]
    if value is None:
        return f"not defined ({not_defined_reason(result, short)})"
    return formatter(value)


def status_cell(status):
    names = {"reference_feasible": "route within budget",
             "reference_infeasible": "no route within budget",
             "not_scorable": "not scorable"}
    return esc(names.get(status, status))


# ---------------------------------------------------------------- mission pages

def result_card(data, result, heading):
    """One planner result: its route on the graph and its values.

    Every value sits in a <dd data-field="..."> inside a card that names its
    reference, configuration and seed, so scripts/check_site.py can compare each
    printed value with the source row.
    """
    sequence = result["node_sequence"]
    graph = {"nodes": data["graph"]["nodes"], "edges": data["graph"]["edges"]}
    svg = draw_graph_svg(graph, route=sequence, title=f"{data['mission']}, {heading}")
    if result["violations"]:
        violations = " ".join(f"<code>{esc(v)}</code>" for v in result["violations"])
    else:
        violations = '<span class="mark-none">none</span>'
    # Short name of the planner's cost basis, e.g. "predicted (forest_td@42b8583)"
    # becomes "forest_td prediction, 42b8583"; the full label is in the JSON.
    label = result["cost_label"]
    if label == "distance":
        basis = "distance-based rate"
    elif label.startswith("predicted (forest_td@"):
        basis = "forest_td prediction, " + label[len("predicted (forest_td@"):].rstrip(")")
    else:
        basis = label
    rows = [
        ("Route", "node_sequence", f'<span class="{"mono" if sequence else "no-route"}">'
                                   f'{esc(fmt_route(sequence, result["status"]))}</span>'),
        ("Planner cost", "predicted_cost_As",
         esc(value_or_reason(result, "predicted_cost_As", fmt_cost))
         + (f' <span class="muted">({esc(basis)})</span>' if sequence else "")),
        ("forest_td prediction", "forest_td_cost_As",
         esc(value_or_reason(result, "forest_td_cost_As", fmt_cost))),
        (f"Reference cost ({result['reference']})", "reference_cost_As",
         esc(value_or_reason(result, "reference_cost_As", fmt_cost))),
        ("Distance", "distance_m",
         esc(value_or_reason(result, "distance_m", lambda v: f"{fmt_number(v, 1)} m"))),
        ("Duration", "duration_s",
         esc(value_or_reason(result, "duration_s", lambda v: f"{fmt_number(v, 1)} s"))),
        ("Valid under planner costs", "valid_planner", mark(result["valid_planner"])),
        (f"Valid under {result['reference']} reference", "valid_reference", mark(result["valid_reference"])),
        ("Violations", "violations", violations),
        ("Terrains on route", "weak_terrains_on_route", weak_marks(result["weak_terrains_on_route"])),
    ]
    facts = "".join(f'<dt>{esc(label)}</dt><dd data-field="{field}">{value}</dd>'
                    for label, field, value in rows)
    return (f'<article class="card" data-reference="{esc(result["reference"])}" '
            f'data-configuration="{esc(result["configuration"])}" data-seed="{esc(result["seed"])}">'
            f'<h3>{esc(heading)}</h3>'
            f'<figure class="graph">{svg}</figure>'
            f'<dl class="facts">{facts}</dl></article>')


def find_result(data, reference, configuration, seed):
    matches = [r for r in data["results"] if r["reference"] == reference
               and r["configuration"] == configuration and r["seed"] == seed]
    if len(matches) != 1:
        raise ValueError(f"{data['mission']}: {len(matches)} rows for {reference} {configuration} {seed}")
    return matches[0]


def status_table(data):
    rows = []
    for ref in REFERENCES:
        info = data["references"][ref]
        rows.append(
            f'<tr data-reference="{ref}"><td>{esc(REFERENCE_NAMES[ref])}</td>'
            f'<td data-field="status">{status_cell(info["status"])}</td>'
            f'<td class="route" data-field="optimum_route">'
            f'{esc(fmt_route(info["optimum_route"]) if info["optimum_route"] else "no route within budget")}</td>'
            f'<td class="num" data-field="optimum_cost_As">'
            f'{esc(fmt_cost(info["optimum_cost_As"]) if info["optimum_cost_As"] is not None else "not defined (no route within budget)")}</td>'
            f'<td>{weak_marks(info["weak_terrains"])}</td></tr>')
    return ('<div class="table-wrap"><table><caption>Best possible route under each reference, '
            f'after the fact. Costs in {esc(COST_LABEL)}.</caption>'
            '<thead><tr><th>Reference</th><th>Status</th><th>Optimum route</th>'
            '<th class="num">Optimum cost</th><th>Terrains with few segments</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def sensitivity_table(data):
    """Reference cost and validity of every result under the two sensitivity references."""
    rows = []
    for config in CONFIGURATIONS:
        seeds = SEEDS if config["seeded"] else ["deterministic"]
        for seed in seeds:
            cells = []
            for ref in ("median_band", "median_all_moving"):
                result = find_result(data, ref, config["key"], seed)
                cells.append(f'<td class="num" data-reference="{ref}" data-field="reference_cost_As">'
                             f'{esc(value_or_reason(result, "reference_cost_As", fmt_cost, short=True))}</td>'
                             f'<td data-reference="{ref}" data-field="valid_reference">'
                             f'{mark(result["valid_reference"])}</td>')
            primary = find_result(data, "primary", config["key"], seed)
            rows.append(f'<tr data-configuration="{config["key"]}" data-seed="{seed}">'
                        f'<td>{esc(config["name"])}</td><td class="num">{esc("fixed" if seed == "deterministic" else seed)}</td>'
                        f'<td class="mono">{esc(fmt_route(primary["node_sequence"], primary["status"]))}</td>'
                        f'{"".join(cells)}</tr>')
    return ('<div class="table-wrap"><table><caption>The same routes costed under the two '
            f'sensitivity references. Costs in {esc(COST_LABEL)}. Seed "fixed" marks a deterministic planner.</caption>'
            '<thead><tr><th>Configuration</th><th class="num">Seed</th><th>Route</th>'
            '<th class="num">median_band cost</th><th>Valid</th>'
            '<th class="num">median_all_moving cost</th><th>Valid</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def mission_page(data):
    mission = data["mission"]
    graph = {"nodes": data["graph"]["nodes"], "edges": data["graph"]["edges"]}
    deterministic = "".join(result_card(data, find_result(data, "primary", c["key"], "deterministic"), c["name"])
                            for c in CONFIGURATIONS if not c["seeded"])
    seed_sections = []
    for seed in SEEDS:
        cards = "".join(result_card(data, find_result(data, "primary", c["key"], seed), c["name"])
                        for c in CONFIGURATIONS if c["seeded"])
        runs = ""
        if "qaoa" in PAGES:
            runs = (f'<p>Run details: <a href="{PAGES["qaoa"]}#{esc(mission)}_seed{seed}">'
                    f'QAOA run {esc(mission)}, seed {seed}</a>.</p>')
        seed_sections.append(f'<section class="seed-section" id="seed-{seed}" data-seed="{seed}">'
                             f'<h3>Seed {seed}</h3>{runs}<div class="cards">{cards}</div></section>')
    sources = "".join([
        source_item(data["budget"]["source"], "budget, time limit, status and optimum per reference"),
        source_item(data["results"][0]["source"], "every route, cost and validity on this page"),
        source_item(data["graph"]["source"], "the scenario graph"),
    ])
    content = render(
        "mission.html",
        mission=esc(mission),
        scenario_label=esc(SCENARIO_LABEL),
        cost_label=esc(COST_LABEL),
        random_note=esc(RANDOM_CONTROL_NOTE),
        budget=esc(fmt_cost(data["budget"]["usable_budget_As"])),
        time_limit=esc(f"{fmt_number(data['budget']['time_limit_s'], 1)} s"),
        status_table=status_table(data),
        graph_svg=draw_graph_svg(graph, title=f"{mission}, scenario graph"),
        deterministic_cards=deterministic,
        seed_sections="".join(seed_sections),
        sensitivity_table=sensitivity_table(data),
        sources=sources,
        json_href=f"/data/missions/{esc(mission)}.json",
    )
    return page_html(f"Mission {mission}", f"QuantaMRP test mission {mission}: routes returned by each planner.",
                     content, current="missions", scripts='<script src="/assets/seeds.js" defer></script>\n')


def short_result(result):
    """One line per planner on the missions list, e.g. "Route, invalid"."""
    if result["node_sequence"] is None:
        return "No route"
    return "Route, valid" if result["valid_reference"] else "Route, invalid"


def missions_index(all_data):
    rows = []
    for data in all_data:
        mission = data["mission"]
        short = {"reference_feasible": "yes", "reference_infeasible": "no", "not_scorable": "not scorable"}
        statuses = "".join(f'<td data-reference="{ref}">{esc(short[data["references"][ref]["status"]])}</td>'
                           for ref in REFERENCES)
        planners = []
        for key in ("simple_reference", "classical_control"):
            planners.append(f'<td>{esc(short_result(find_result(data, "primary", key, "deterministic")))}</td>')
        qaoa = "<br>".join(f"{seed}: {esc(short_result(find_result(data, 'primary', 'proposed', seed)))}"
                           for seed in SEEDS)
        rows.append(f'<tr data-mission="{esc(mission)}"><td><a href="/missions/{esc(mission)}.html">'
                    f'{esc(mission)}</a></td><td class="num">{esc(fmt_cost(data["budget"]["usable_budget_As"]))}</td>'
                    f'{statuses}{"".join(planners)}<td>{qaoa}</td></tr>')
    content = render("missions.html", scenario_label=esc(SCENARIO_LABEL), cost_label=esc(COST_LABEL),
                     rows="".join(rows),
                     sources=source_item("results/test/missions.csv", "status per reference")
                     + source_item("results/test/judged_routes.csv", "results per planner"))
    return page_html("Test missions", "The 9 QuantaMRP test missions and what each planner returned.",
                     content, current="missions")


# ---------------------------------------------------------------- site files

def copy_assets(out):
    """CSS, JavaScript and fonts are copied unchanged."""
    shutil.copyfile(SITE_SRC / "css/belvenar.css", out / "assets/belvenar.css")
    shutil.copyfile(SITE_SRC / "js/seeds.js", out / "assets/seeds.js")
    (out / "fonts").mkdir(parents=True, exist_ok=True)
    for font in sorted((SITE_SRC / "fonts").iterdir()):
        if font.suffix in (".woff2", ".txt"):  # the README stays in site_src
            shutil.copyfile(font, out / "fonts" / font.name)


# Cloudflare Pages reads this file and sends these headers with every response.
# The Content-Security-Policy allows files from this site only: no third-party
# scripts, fonts or frames, and no inline scripts or styles.
HEADERS = """/*
  Content-Security-Policy: default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'; frame-ancestors 'none'
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
/fonts/*
  Cache-Control: public, max-age=31536000, immutable
"""


def write_manifest(out):
    """SHA-256 of every file in the site, sorted by path.

    The build commit is not recorded: it does not exist yet when the site is built,
    because site/ is committed afterwards. Two builds of one commit must give the
    same manifest (scripts/check_site.py --twice).
    """
    files = {}
    for path in sorted(p for p in out.rglob("*") if p.is_file()):
        rel = path.relative_to(out).as_posix()
        if rel != "build-manifest.json":
            files[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {
        "source_commit": SOURCE_COMMIT,
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "files": files,
    }
    write_json(out / "build-manifest.json", manifest)


def build(out):
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    copy_assets(out)
    write_text(out / "_headers", HEADERS)

    all_data = []
    for mission in test_mission_ids():
        data = export_mission(mission, RESULTS, SCENARIOS, "test")
        all_data.append(data)
        write_json(out / "data/missions" / f"{mission}.json", data)
        write_text(out / "missions" / f"{mission}.html", mission_page(data))
    write_text(out / "missions/index.html", missions_index(all_data))

    write_manifest(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="site", help="output folder (deleted and rebuilt)")
    args = parser.parse_args(argv)
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    build(out)
    count = sum(1 for p in out.rglob("*") if p.is_file())
    print(f"site written to {repo_path(out)}: {count} files")


if __name__ == "__main__":
    main()
