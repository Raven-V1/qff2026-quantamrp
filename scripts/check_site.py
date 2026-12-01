"""Check the built results viewer against the committed result files.

    .venv/bin/python scripts/check_site.py               # checks site/
    .venv/bin/python scripts/check_site.py --site DIR    # checks another build
    .venv/bin/python scripts/check_site.py --twice       # also builds twice and compares

Prints one PASS or FAIL line per check and exits with 1 if any check fails.

This script re-reads the SOURCE files itself (results/test/*.csv, the GraphML files) and
formats the expected values on its own. It does not reuse the formatting code of
build_site.py, so a mistake there cannot hide itself here.

Checks (spec FR-005, FR-015, SC-001, SC-004, SC-005, SC-006; research.md R9):
- sizes: every file under 25 MiB, every HTML page under 300 KB, the whole site under 15 MB;
- no personal paths (/home/, C:\\Users) in any file and no em dash in any text file;
- every HTML page: the footer AI line, no inline scripts or styles, no third-party resources;
- every link into the repository points to a file that exists at the pinned commit;
- every link inside the site points to a file that exists;
- every page with a route graph carries the scenario label; every page with costs the
  charge-proxy label;
- mission data: every JSON value equals its source row, and every value printed on a
  mission page equals the source value after the documented rounding; an empty source
  value is printed as "not defined", never as 0.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/test"
SCENARIOS = ROOT / "results/scenarios"

SOURCE_COMMIT = "f457919"
REPO_BLOB = f"https://github.com/Raven-V1/qff2026-quantamrp/blob/{SOURCE_COMMIT}/"
REPO_URL = "https://github.com/Raven-V1/qff2026-quantamrp"
SCENARIO_LABEL = "Constructed scenario, not a real geographic path"
COST_LABEL = "A·s, charge proxy, not energy"
AI_LINE = "Built with AI assistance (Claude, Anthropic); see About."
EM_DASH = "\u2014"

MAX_FILE = 25 * 1024 * 1024      # Cloudflare Pages limit per file
MAX_HTML = 300 * 1024            # plan.md: each HTML page under 300 KB
MAX_SITE = 15 * 1024 * 1024      # plan.md: whole site under 15 MB
TEXT_SUFFIXES = {".html", ".css", ".js", ".json", ".txt", ".svg", ".qasm", ""}

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
             "source", "track", "wbr"}


class Report:
    """Collects PASS / FAIL lines; a check fails if it records at least one problem."""

    def __init__(self):
        self.failed = False

    def check(self, name, problems):
        problems = list(problems)
        if problems:
            self.failed = True
            print(f"FAIL {name}: {len(problems)} problem(s)")
            for problem in problems[:20]:
                print(f"     {problem}")
            if len(problems) > 20:
                print(f"     ... and {len(problems) - 20} more")
        else:
            print(f"PASS {name}")


# ---------------------------------------------------------------- HTML reading

class PageParser(HTMLParser):
    """Reads one HTML page: its visible text, its links, and every data-field value.

    For each element with a data-field attribute it records the text inside it,
    together with the nearest data-reference, data-configuration, data-seed and
    data-mission attributes of the element or its parents.
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []          # open elements: (tag, attrs)
        self.text = []
        self.links = []          # (tag, attribute, value)
        self.fields = []         # (context dict, field, text)
        self.capturing = []      # [depth, context, field, collected text]
        self.inline_scripts = 0
        self.inline_styles = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        for name in ("href", "src"):
            if name in attrs:
                self.links.append((tag, name, attrs[name]))
        if "style" in attrs or tag == "style":
            self.inline_styles += 1
        if tag == "script" and "src" not in attrs:
            self.inline_scripts += 1
        if tag in VOID_TAGS:
            return
        self.stack.append((tag, attrs))
        if "data-field" in attrs:
            context = {}
            for _, open_attrs in reversed(self.stack):
                for key in ("data-reference", "data-configuration", "data-seed", "data-mission",
                            "data-headline"):
                    if key in open_attrs and key not in context:
                        context[key] = open_attrs[key]
            self.capturing.append([len(self.stack), context, attrs["data-field"], []])

    def handle_endtag(self, tag):
        if tag in VOID_TAGS or not self.stack:
            return
        depth = len(self.stack)
        while self.capturing and self.capturing[-1][0] == depth:
            _, context, field, parts = self.capturing.pop()
            self.fields.append((context, field, " ".join("".join(parts).split())))
        self.stack.pop()

    def handle_data(self, data):
        self.text.append(data)
        for item in self.capturing:
            item[3].append(data)

    def visible_text(self):
        return " ".join("".join(self.text).split())


def parse_page(path):
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


# ---------------------------------------------------------------- source reading

def read_rows(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def number(text):
    return None if text.strip() == "" else float(text)


def cost_text(value):
    return f"{value:.1f} A·s"


# ---------------------------------------------------------------- checks

def check_files(site, report):
    files = sorted(p for p in site.rglob("*") if p.is_file())
    report.check("site has files", [] if files else ["the site folder is empty"])
    sizes = []
    total = 0
    for path in files:
        size = path.stat().st_size
        total += size
        if size >= MAX_FILE:
            sizes.append(f"{path.relative_to(site)}: {size} bytes, limit 25 MiB")
        if path.suffix == ".html" and size >= MAX_HTML:
            sizes.append(f"{path.relative_to(site)}: {size} bytes, HTML limit 300 KB")
    if total >= MAX_SITE:
        sizes.append(f"whole site: {total} bytes, limit 15 MB")
    report.check(f"sizes ({len(files)} files, {total / 1024:.0f} KB in total)", sizes)

    personal, dashes = [], []
    for path in files:
        data = path.read_bytes()
        for marker in (b"/home/", b"C:\\Users", b"C:/Users"):
            if marker in data:
                personal.append(f"{path.relative_to(site)} contains {marker.decode()}")
        if path.suffix in TEXT_SUFFIXES and EM_DASH in data.decode("utf-8"):
            dashes.append(f"{path.relative_to(site)} contains an em dash")
    report.check("no personal paths", personal)
    report.check("no em dashes in text files", dashes)
    return files


def check_pages(site, files, report):
    pages = {p: parse_page(p) for p in files if p.suffix == ".html"}
    footer, inline, external, graph_label, cost_label = [], [], [], [], []
    repo_paths, internal = set(), []
    for path, page in pages.items():
        name = path.relative_to(site).as_posix()
        text = page.visible_text()
        html = path.read_text(encoding="utf-8")
        if AI_LINE not in text:
            footer.append(name)
        if page.inline_scripts or page.inline_styles:
            inline.append(f"{name}: {page.inline_scripts} inline scripts, {page.inline_styles} inline styles")
        graphs = re.findall(r'<svg class="scenario-graph".*?</svg>', html, flags=re.DOTALL)
        if graphs and SCENARIO_LABEL not in text:
            graph_label.append(name)
        # Every graph must carry the label itself, not only the page around it.
        for svg in graphs:
            if SCENARIO_LABEL not in svg:
                graph_label.append(f"{name}: a graph without the label")
        # Icons are decoration next to words: they must be hidden from screen readers.
        for svg in re.findall(r"<svg[^>]*>", html):
            if 'class="scenario-graph"' not in svg and 'aria-hidden="true"' not in svg:
                inline.append(f"{name}: an icon without aria-hidden")
        if "A·s" in text and COST_LABEL not in text:
            cost_label.append(name)
        for tag, attr, value in page.links:
            if value.startswith(("http://", "https://")):
                # Only plain links (<a href>) may leave the site; resources may not.
                if tag != "a":
                    external.append(f"{name}: <{tag} {attr}={value}>")
                elif value.startswith(REPO_BLOB):
                    repo_paths.add(value[len(REPO_BLOB):].split("#")[0])
                elif value.startswith(REPO_URL) and value.rstrip("/") != REPO_URL:
                    external.append(f"{name}: repository link not pinned to {SOURCE_COMMIT}: {value}")
            elif value.startswith("/"):
                target = value.split("#")[0]
                target = target + "index.html" if target.endswith("/") else target
                if not (site / target.lstrip("/")).is_file():
                    internal.append(f"{name}: {value}")
            elif not value.startswith(("#", "mailto:")):
                internal.append(f"{name}: relative link {value} (use paths from the site root)")
    report.check(f"footer AI line on every page ({len(pages)} pages)", footer)
    report.check("no inline scripts or styles", inline)
    report.check("no third-party resources", external)
    report.check("scenario label with every route graph", graph_label)
    report.check("charge-proxy label wherever costs appear", cost_label)
    report.check("internal links point to existing files", internal)

    # Links into the repository must exist at the pinned commit (they are also what
    # FR-012 is about: they only work once the repository is public).
    have_commit = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{SOURCE_COMMIT}^{{commit}}"],
                                 capture_output=True).returncode == 0
    if not have_commit:
        report.check("repository links exist at the pinned commit",
                     [f"commit {SOURCE_COMMIT} is not in this clone (shallow clone?): run "
                      f"`git fetch --depth=200 origin main` and check again"])
    else:
        missing = [p for p in sorted(repo_paths)
                   if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{SOURCE_COMMIT}:{p}"],
                                     capture_output=True).returncode != 0]
        report.check(f"repository links exist at {SOURCE_COMMIT} ({len(repo_paths)} files)", missing)
    return pages


def check_mission_json(site, report):
    """Every value in site/data/missions/*.json equals the source rows (SC-001)."""
    mission_rows = read_rows(RESULTS / "missions.csv")
    judged_rows = read_rows(RESULTS / "judged_routes.csv")
    missions = sorted({r["mission"] for r in mission_rows})
    problems = []
    found = sorted(p.stem for p in (site / "data/missions").glob("*.json"))
    if found != missions:
        problems.append(f"mission JSON files {found} differ from missions.csv {missions}")
    for mission in missions:
        path = site / "data/missions" / f"{mission}.json"
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        where = f"{mission}.json"
        if data["note"] != SCENARIO_LABEL or data["source_commit"] != SOURCE_COMMIT:
            problems.append(f"{where}: note or source_commit wrong")
        for row in (r for r in mission_rows if r["mission"] == mission):
            ref = data["references"].get(row["reference"])
            if ref is None:
                problems.append(f"{where}: reference {row['reference']} missing")
                continue
            expected = {
                "status": row["mission_status"],
                "optimum_route": row["optimum_route"].split() or None,
                "optimum_cost_As": number(row["optimum_cost_As"]),
                "weak_terrains": row["weak_terrains"].split(),
            }
            for key, value in expected.items():
                if ref[key] != value:
                    problems.append(f"{where} {row['reference']} {key}: {ref[key]!r} != {value!r}")
            if data["budget"]["usable_budget_As"] != number(row["usable_budget_As"]):
                problems.append(f"{where}: budget differs")
            if data["budget"]["time_limit_s"] != number(row["time_limit_s"]):
                problems.append(f"{where}: time limit differs")
        rows = [r for r in judged_rows if r["mission"] == mission]
        if len(rows) != len(data["results"]):
            problems.append(f"{where}: {len(data['results'])} results, source has {len(rows)}")
        for row, result in zip(rows, data["results"]):
            expected = {
                "reference": row["reference"], "configuration": row["configuration"],
                "seed": row["seed"], "status": row["status"],
                "node_sequence": row["node_sequence"].split() or None,
                "cost_label": row["cost_label"],
                "predicted_cost_As": number(row["predicted_cost_As"]),
                "forest_td_cost_As": number(row["cost_forest_td_As"]),
                "reference_cost_As": number(row["reference_cost_As"]),
                "distance_m": number(row["distance_m"]), "duration_s": number(row["duration_s"]),
                "valid_planner": row["valid_planner"] == "True",
                "valid_reference": row["valid_reference"] == "True",
                "violations": [v for v in row["violations"].split(";") if v],
                "weak_terrains_on_route": row["weak_terrains_on_route"].split(),
            }
            for key, value in expected.items():
                if result.get(key) != value:
                    problems.append(f"{where} {row['reference']} {row['configuration']} {row['seed']} "
                                    f"{key}: {result.get(key)!r} != {value!r}")
        # Graph: node ids and edge list equal the GraphML file.
        root = ET.parse(SCENARIOS / f"{mission}.graphml").getroot()
        ns = "{http://graphml.graphdrawing.org/xmlns}"
        nodes = [n.get("id") for n in root.iter(f"{ns}node")]
        edges = [(e.get("source"), e.get("target")) for e in root.iter(f"{ns}edge")]
        if [n["id"] for n in data["graph"]["nodes"]] != nodes:
            problems.append(f"{where}: graph nodes differ from the GraphML file")
        if [(e["from"], e["to"]) for e in data["graph"]["edges"]] != edges:
            problems.append(f"{where}: graph edges differ from the GraphML file")
    report.check(f"mission JSON equals source rows ({len(missions)} missions)", problems)
    return missions


def expected_field_ok(field, row, shown):
    """Is `shown` (the text on the page) the right display of `row`'s value for `field`?"""
    def numeric(column, suffix):
        value = number(row[column])
        if value is None:
            # SC: an empty value is never printed as a number, in particular not as 0.
            return shown.startswith("not defined")
        return shown == f"{value:.1f}{suffix}" or shown.startswith(f"{value:.1f}{suffix} (")

    if field == "node_sequence":
        sequence = row["node_sequence"].split()
        return shown == " → ".join(sequence) if sequence else shown.startswith("No ")
    if field == "predicted_cost_As":
        return numeric("predicted_cost_As", " A·s")
    if field == "forest_td_cost_As":
        return numeric("cost_forest_td_As", " A·s")
    if field == "reference_cost_As":
        return numeric("reference_cost_As", " A·s")
    if field == "distance_m":
        return numeric("distance_m", " m")
    if field == "duration_s":
        return numeric("duration_s", " s")
    if field in ("valid_planner", "valid_reference"):
        return shown == ("Yes" if row[field] == "True" else "No")
    if field == "violations":
        names = [v for v in row["violations"].split(";") if v]
        return shown.split() == names if names else shown == "none"
    if field == "weak_terrains_on_route":
        terrains = row["weak_terrains_on_route"].split()
        expected = " ".join(f"{t.lower().replace('_', ' ')} WEAK" for t in terrains)
        return shown == expected if terrains else shown == "none"
    raise KeyError(field)


def check_mission_pages(site, missions, pages, report):
    """Every value printed on a mission page equals its source row (SC-001)."""
    mission_rows = read_rows(RESULTS / "missions.csv")
    judged_rows = read_rows(RESULTS / "judged_routes.csv")
    problems = []
    for mission in missions:
        path = site / "missions" / f"{mission}.html"
        if path not in pages:
            problems.append(f"missions/{mission}.html missing")
            continue
        page = pages[path]
        rows = {(r["reference"], r["configuration"], r["seed"]): r
                for r in judged_rows if r["mission"] == mission}
        seen = set()
        for context, field, shown in page.fields:
            ref = context.get("data-reference")
            config = context.get("data-configuration")
            seed = context.get("data-seed")
            if config is None:
                # Mission-level values: budget, time limit, status table.
                source = [r for r in mission_rows if r["mission"] == mission]
                first = source[0]
                if field == "usable_budget_As":
                    ok = shown == cost_text(float(first["usable_budget_As"]))
                elif field == "time_limit_s":
                    ok = shown == f"{float(first['time_limit_s']):.1f} s"
                else:
                    row = next(r for r in source if r["reference"] == ref)
                    if field == "status":
                        ok = shown == {"reference_feasible": "route within budget",
                                       "reference_infeasible": "no route within budget",
                                       "not_scorable": "not scorable"}[row["mission_status"]]
                    elif field == "optimum_route":
                        route = row["optimum_route"].split()
                        ok = shown == (" → ".join(route) if route else "no route within budget")
                    elif field == "optimum_cost_As":
                        value = number(row["optimum_cost_As"])
                        ok = shown == cost_text(value) if value is not None else shown.startswith("not defined")
                    else:
                        ok = False
                if not ok:
                    problems.append(f"{mission} {ref or ''} {field}: shown {shown!r}")
                continue
            row = rows.get((ref, config, seed))
            if row is None:
                problems.append(f"{mission}: no source row for {ref} {config} {seed}")
                continue
            seen.add((ref, config, seed))
            if not expected_field_ok(field, row, shown):
                problems.append(f"{mission} {ref} {config} {seed} {field}: shown {shown!r}")
        # Every source row is shown somewhere on the page (cards for primary, table for the others).
        unseen = set(rows) - seen
        if unseen:
            problems.append(f"{mission}: {len(unseen)} source rows not shown, e.g. {sorted(unseen)[0]}")
        cards = sum(1 for ctx, field, _ in page.fields if field == "node_sequence")
        if cards != 14:
            problems.append(f"{mission}: {cards} result cards, expected 14 (2 deterministic + 4 x 3 seeds)")
    report.check(f"mission pages show the source values ({len(missions)} pages)", problems)

    index = site / "missions/index.html"
    problems = []
    if index not in pages:
        problems.append("missions/index.html missing")
    else:
        links = {v for tag, attr, v in pages[index].links if v.startswith("/missions/")}
        for mission in missions:
            if f"/missions/{mission}.html" not in links:
                problems.append(f"index does not link to {mission}")
    report.check("missions list links all 9 missions", problems)


def check_stories(site, report):
    """A hand-written mission story must be word for word in its scenario file (at f457919)."""
    stories = json.loads((ROOT / "site_src/text/mission_stories.json").read_text(encoding="utf-8"))
    problems = []
    for mission, story in sorted(stories.items()):
        done = subprocess.run(["git", "-C", str(ROOT), "show", f"{SOURCE_COMMIT}:{story['source']}"],
                              capture_output=True, text=True)
        if done.returncode != 0:
            problems.append(f"{mission}: {story['source']} not found at {SOURCE_COMMIT}")
            continue
        # YAML folds the description over several lines; compare with spaces normalised.
        source_text = " ".join(done.stdout.split())
        if " ".join(story["story"].split()) not in source_text:
            problems.append(f"{mission}: story is not word for word in {story['source']}")
        page = site / "missions" / f"{mission}.html"
        if page.is_file() and story["title"] not in page.read_text(encoding="utf-8"):
            problems.append(f"{mission}: title missing on its page")
    report.check(f"mission stories match their scenario files ({len(stories)})", problems)


def check_landing(site, pages, report):
    """Landing page: required sentences, every headline number recounted from its source,
    and the report PDF (spec FR-006, FR-007, FR-008)."""
    problems = []
    index = site / "index.html"
    if index not in pages:
        report.check("landing page", ["index.html missing"])
        return
    text = pages[index].visible_text()
    for sentence in ("This is a negative result.", "No quantum advantage is claimed.",
                     SCENARIO_LABEL, COST_LABEL):
        if sentence not in text:
            problems.append(f"missing: {sentence!r}")

    # Recount every headline number from the source files, independently of build_site.py.
    errors = read_rows(RESULTS / "prediction_errors_summary.csv")
    mae = {r["model"]: float(r["MAE_mean"]) for r in errors
           if r["subset"] == "moving" and r["terrain"] == "ALL"}
    feasible_rows = read_rows(RESULTS / "planner_feasible.csv")
    missions = read_rows(RESULTS / "missions.csv")
    hits = sum(1 for r in feasible_rows if r["configuration"] == "proposed" and r["optimum"] == "True")
    runs = sum(1 for r in feasible_rows if r["configuration"] == "proposed")
    scores = {float(r["R"]) for r in read_rows(RESULTS / "score_R.csv")
              if r["reference"] == "primary" and r["rule"] == "primary"
              and r["configuration"] in ("simple_reference", "classical_control", "proposed")
              and r["seed"] != "mean over seeds"}
    matched = [float(r["matched"]) for r in read_rows(RESULTS / "savings_summary.csv")
               if r["reference"] == "primary" and r["matched"]]
    expected = {
        "mae": f"{mae['forest_td']:.2f} A·s",
        "feasible": f"{len({r['mission'] for r in feasible_rows})} of {len({r['mission'] for r in missions})}",
        "qaoa": f"{hits} of {runs}",
        "score": f"{scores.pop():.1f}" if len(scores) == 1 else "<differs between planners>",
        "savings": "not defined" if not any(m > 0 for m in matched) else "<a savings pair exists>",
    }
    shown = {ctx.get("data-headline"): value for ctx, field, value in pages[index].fields
             if field == "headline"}
    for key, value in expected.items():
        if shown.get(key) != value:
            problems.append(f"headline {key}: shown {shown.get(key)!r}, source gives {value!r}")
    if set(shown) != set(expected):
        problems.append(f"headline keys {sorted(k for k in shown if k)} differ from {sorted(expected)}")

    pdf = site / "report/QuantaMRP_Challenge01_report.pdf"
    if not pdf.is_file():
        problems.append("report PDF missing")
    elif not pdf.read_bytes().startswith(b"%PDF"):
        problems.append("report file is not a PDF")
    report.check("landing page: sentences, headline numbers, report PDF", problems)


def check_twice(report):
    """Build twice into temporary folders; the two manifests must be byte-identical (SC-005)."""
    with tempfile.TemporaryDirectory() as tmp:
        manifests = []
        for name in ("a", "b"):
            out = Path(tmp) / name
            done = subprocess.run(["bash", str(ROOT / "scripts/build_site.sh"), str(out)],
                                  cwd=ROOT, capture_output=True, text=True)
            if done.returncode != 0:
                report.check("two builds are identical", [f"build {name} failed:\n{done.stdout}{done.stderr}"])
                return
            manifests.append((out / "build-manifest.json").read_bytes())
        problems = [] if manifests[0] == manifests[1] else ["the two build manifests differ"]
        site_manifest = ROOT / "site/build-manifest.json"
        if site_manifest.is_file() and site_manifest.read_bytes() != manifests[0]:
            problems.append("site/ differs from a fresh build of this commit: rebuild and commit site/")
        report.check("two builds are identical, and equal to site/", problems)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", default="site", help="built site folder to check")
    parser.add_argument("--twice", action="store_true", help="also build twice and compare")
    args = parser.parse_args(argv)
    site = Path(args.site)
    if not site.is_absolute():
        site = ROOT / site
    report = Report()
    files = check_files(site, report)
    pages = check_pages(site, files, report)
    missions = check_mission_json(site, report)
    check_mission_pages(site, missions, pages, report)
    check_stories(site, report)
    check_landing(site, pages, report)
    if args.twice:
        check_twice(report)
    print("RESULT:", "FAIL" if report.failed else "PASS")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
