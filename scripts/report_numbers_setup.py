"""Write the numbers of report sections 4, 7, 8 and 9 into the text.

    python scripts/report_numbers_setup.py

It only READS files that are committed (manifests, configs, scenario files,
saved outputs, run records, logs and the git history). It runs no model, no
quantum circuit and no scoring. Each table sits between two marker comments

    <!-- BEGIN NUMBERS name -->
    <!-- END NUMBERS name -->

Do not edit text between the markers by hand: change this script and rerun it.
The blocks of section 8 named "worked_..." belong to scripts/report_numbers_test.py
and are not touched here. The route graphs are constructed scenarios.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from qff.costs import interim_edge_costs  # noqa: E402
from qff.provenance import sha256_file  # noqa: E402
from qff.qubo import VIOLATIONS, variable_edges  # noqa: E402
from qff.routes import feasible_routes  # noqa: E402
from qff.scenarios import TERRAINS, load_scenario  # noqa: E402
from report_numbers import md_table as number_table, replace_block, require  # noqa: E402

SECTIONS = ROOT / "report/sections"
TEST = ROOT / "results/test"
EXAMPLE = TEST / "worked_example"
REPOSITORY = "https://github.com/Raven-V1/qff2026-quantamrp"
SEEDS = [11, 23, 37]

# Saved records of particular runs. They are named here, not "the newest one",
# so that running the pipeline again does not change the report.
GENERATION_RECORD = "evidence/runs/20261128T224349Z_make_grid_scenarios.json"
PLANNING_RECORD = "evidence/runs/20261128T223925Z_plan_missions.json"   # test routes
RATES_RECORD = "evidence/runs/20261128T224059Z_evaluate_routes.json"    # test rates
CHECK_LOG = "evidence/logs/run_all_20261128T224313Z.log"
PLANNING_LOG = "evidence/logs/stage9_step2_20261128T223132Z.log"
RATES_LOG = "evidence/logs/stage9_step3_20261128T224055Z.log"
REPRODUCTION_LOG = "evidence/logs/reproduce_stage9_20261128T224543Z.log"


def read_yaml(path: str) -> dict:
    return yaml.safe_load((ROOT / path).read_text())


def read_json(path: str | Path) -> dict:
    return json.loads((ROOT / path).read_text())


def log_line(path: str, pattern: str) -> re.Match:
    """The first match of `pattern` in a saved log; stop if it is not there."""
    found = re.search(pattern, (ROOT / path).read_text(), flags=re.MULTILINE)
    require(found is not None, f"{path} has no line matching {pattern!r}")
    return found


def caption(number: str, words: str) -> str:
    return f"\n\nTable {number}. {words}"


def git(*arguments: str) -> str:
    return subprocess.run(["git", *arguments], cwd=ROOT, check=True, capture_output=True,
                          text=True).stdout.strip()


def commit_link(short: str) -> str:
    return f"[`{short}`]({REPOSITORY}/commit/{short})"


def commit_time(short: str) -> str:
    """When a commit was made, in the laptop's local time (CST, UTC-6)."""
    return git("show", "--no-patch", "--date=format:%b %d %H:%M", "--format=%ad", short)


def commit_table(entries: list[tuple[str, str]], head: str) -> str:
    rows = [[commit_link(h), commit_time(h), words] for h, words in entries]
    return md_table(["Commit", "Time (CST)", head], rows)


def grid_path(name: str) -> Path:
    folder = "configs/scenarios/grid" if name.startswith("grid") else "configs/scenarios"
    return ROOT / folder / f"{name}.yaml"


def missions() -> list[tuple[str, str]]:
    """[(mission, "validation" or "test"), ...] from configs/mission_split.yaml."""
    split = read_yaml("configs/mission_split.yaml")
    return [(m, part) for part, key in (("validation", "validation"), ("test", "test"))
            for m in split[key]]


# A cell counts as a number if it looks like "12", "-47.5", "3,492,918", "3.0 to 5.0",
# "25 of 4096", "41, 52, 67", "1183.0 (over)" or a dash for "no value".
NUMBER = re.compile(r"^(-|[+-]?\d[\d,.]*( (to|of) \d[\d,.]*|(, \d+)+| \((within|over)\))?)$")


def md_table(header: list[str], rows: list[list]) -> str:
    """The report's usual table, but with columns of words aligned to the left."""
    lines = number_table(header, rows).split("\n")
    marks = []
    for column in range(len(header)):
        numbers = all(NUMBER.match(str(row[column])) for row in rows)
        marks.append("---:" if numbers and column > 0 else "---")
    lines[1] = "|" + "|".join(marks) + "|"  # line 1 sets the alignment of each column
    return "\n".join(lines)


# ================================================================ section 4
def source_block() -> str:
    files = pd.read_csv(ROOT / "manifests/borealtc_files.csv")
    commit = (ROOT / "manifests/borealtc_commit.txt").read_text().strip()
    passed = log_line(CHECK_LOG, r"\[PASS\] (\d+) BorealTC pro_ files match their SHA-256")
    require(int(passed.group(1)) == len(files), "the saved check covers another file count")
    rows = [["BorealTC commit", f"`{commit}`"],
            ["`pro_XX.csv` files listed in the manifest", len(files)],
            ["Rows (samples) in those files", f"{files['rows'].sum():,}"],
            ["Bytes in those files", f"{files['bytes'].sum():,}"],
            ["Files matching their SHA-256 in the saved check", passed.group(1)]]
    for path in ("manifests/borealtc_files.csv", "manifests/split.csv",
                 "results/dev/segments.csv"):
        rows.append([f"SHA-256 of `{path}`", f"`{sha256_file(ROOT / path)}`"])
    frozen = read_yaml("configs/predictor.yaml")["segments_sha256"]
    require(frozen == sha256_file(ROOT / "results/dev/segments.csv"),
            "segments.csv differs from the file the predictor was frozen on")
    return md_table(["Item", "Value"], rows) + caption(
        "4.1", f"Source data and fingerprints. The file check is the one saved in "
        f"`{CHECK_LOG}`.")


def split_terrain_block() -> str:
    seg = pd.read_csv(ROOT / "results/dev/segments.csv",
                      usecols=["recording_id", "terrain", "split", "moving"])
    rows = []
    for name in [*TERRAINS, "All"]:
        own = seg if name == "All" else seg[seg["terrain"] == name]
        row = [name]
        for part in ("train", "val", "test"):
            g = own[own["split"] == part]
            row += [g["recording_id"].nunique(), len(g), int(g["moving"].sum())]
        rows.append(row)
    header = ["Terrain label"] + [f"{part}: {what}" for part in ("Train", "Val", "Test")
                                  for what in ("recordings", "segments", "moving")]
    return md_table(header, rows) + caption(
        "4.2", "Recordings that contribute at least one segment, segments and moving "
        "segments, by terrain label. Counts only: no current or charge value is read. "
        "Table 3.8 counts recordings by folder instead.")


def mixed_block() -> str:
    seg = pd.read_csv(ROOT / "results/dev/segments.csv",
                      usecols=["recording_id", "terrain", "split", "moving", "distance_m"])
    mixed = seg[seg["recording_id"].str.startswith("MIXED/")]
    require(set(mixed["split"]) == {"test"} and mixed["recording_id"].nunique() == 1,
            "MIXED is expected to be one recording, all of it in test")
    band = pd.read_csv(ROOT / "results/dev/reference_band_counts.csv").set_index("terrain")
    rows = []
    for terrain in TERRAINS:
        g = mixed[mixed["terrain"] == terrain]
        own = band.loc[terrain]
        rows.append([terrain, len(g), int(g["moving"].sum()),
                     int(own["band_segments_from_mixed"]), int(own["band_segments"])])
    return md_table(["Terrain label", "MIXED segments", "of which moving",
                     "MIXED segments in the 2.0 to 3.0 m band",
                     "All test segments in the band"], rows) + caption(
        "4.3", f"What the single MIXED recording (`{mixed['recording_id'].iloc[0]}`, test) "
        "contributes. Band counts from `results/dev/reference_band_counts.csv`.")


def grid_settings_block() -> str:
    cfg = read_yaml("configs/grids.yaml")
    mix = ", ".join(f"{k} {v}" for k, v in cfg["terrain_mix"].items())
    rows = [
        ["Grid size (columns x rows)", f"{cfg['columns']} x {cfg['rows']}"],
        ["Distance between neighbouring nodes (m)", cfg["cell_m"]],
        ["Missions per seed", cfg["missions_per_seed"]],
        ["Terrain probability per connection", mix],
        ["Share of neighbouring pairs connected both ways", cfg["two_way_share"]],
        ["Share of directed edges blocked", cfg["blocked_share"]],
        ["Required waypoints", cfg["waypoints"]],
        ["Minimum grid steps between start and destination", cfg["min_steps_start_end"]],
        ["Minimum valid routes to keep a mission", cfg["min_valid_routes"]],
        ["Planned speed (m/s)", cfg["planned_speed_mps"]],
        ["Time limit factor (times the cheapest route's travel time)", cfg["time_limit_factor"]],
        ["Budget factor (times the cheapest route's interim cost)", cfg["budget_factor"]],
        ["Reserve as a share of the allowance", cfg["reserve_share"]],
        ["Maximum binary variables", cfg["max_variables"]],
        ["Maximum attempts per seed", cfg["max_attempts_per_seed"]],
    ]
    return md_table(["Setting", "Value"], rows) + caption(
        "4.4", "Grid scenario settings (`configs/grids.yaml`). Seeds come from "
        "`configs/seeds.yaml`. Constructed scenarios, our own design.")


def generation_block() -> str:
    record = read_json(GENERATION_RECORD)
    for path, digest in record["outputs"].items():
        require(sha256_file(ROOT / path) == digest, f"{path} differs from the generation record")
    per_seed = read_yaml("configs/grids.yaml")["missions_per_seed"]
    rows = []
    for seed, why in record["extra"]["rejected_attempts"].items():
        a = why.get("no route through the waypoints", 0)
        b = why.get("too few valid routes within the limits", 0)
        require(set(why) <= {"no route through the waypoints",
                             "too few valid routes within the limits"}, "unknown rejection")
        rows.append([seed, per_seed, a, b, per_seed + a + b])
    return md_table(["Seed", "Missions kept", "Rejected: no route through the waypoint",
                     "Rejected: too few valid routes", "Attempts"], rows) + caption(
        "4.5", f"Attempts of the generator (`{GENERATION_RECORD}`).")


def missions_block() -> str:
    csv = pd.read_csv(ROOT / "results/dev/grid_scenarios.csv").set_index("scenario")
    interim = pd.read_csv(ROOT / "results/dev/interim_cost_per_m.csv").set_index("terrain")
    rows = []
    for name, part in missions():
        s = load_scenario(grid_path(name))
        m = s.mission
        within_time = len(feasible_routes(s))
        valid = len(feasible_routes(s, interim_edge_costs(s, interim)))
        if name in csv.index:
            require(within_time == csv.loc[name, "routes_within_time"]
                    and valid == csv.loc[name, "valid_routes_interim"],
                    f"{name}: route counts differ from grid_scenarios.csv")
        rows.append([name, part, len(variable_edges(s)), f"{m.start} to {m.end}",
                     " ".join(m.waypoints), within_time, valid, f"{m.effort_budget_As:g}",
                     f"{m.reserve_As:g}", f"{m.usable_budget_As:g}", f"{m.time_limit_s:g}"])
    return md_table(["Mission", "Set", "Variables", "Start to end", "Waypoint",
                     "Routes within time", "Valid, interim", "Allowance A·s", "Reserve A·s",
                     "Usable A·s", "Time limit s"], rows) + caption(
        "4.6", "Every mission as stored in its scenario file. `Valid, interim`: routes "
        "within time and within the budget under the INTERIM rates that set the budgets. "
        "A·s are presumed units. Constructed scenarios, not real geographic paths.")


def rate_basis_block() -> str:
    interim = pd.read_csv(ROOT / "results/dev/interim_cost_per_m.csv").set_index("terrain")
    predicted = read_yaml("configs/predictor.yaml")["rate_As_per_m"]
    distance = read_yaml("configs/evaluator.yaml")["distance_cost"]["rate_As_per_m"]
    rows = [[t, f"{interim.loc[t, 'charge_per_m_As']:.3f}",
             int(interim.loc[t, "train_segments"]), int(interim.loc[t, "train_recordings"]),
             f"{predicted[t]:.3f}", f"{distance:.3f}"] for t in TERRAINS]
    return md_table(["Terrain", "Interim A·s/m (set the budgets)", "Training segments",
                     "Training recordings", "Predicted A·s/m (forest_td)",
                     "Distance planner A·s/m"], rows) + caption(
        "4.7", "Three of the cost rates in this project, in presumed units. Interim: median "
        "charge per metre of moving training segments at all speeds. The reference rates, a "
        "further basis, are in Table 10.1.")


def decisions_block() -> str:
    return commit_table([
        ("4ab5899", "Recording-level split rebalanced and frozen (`manifests/split.csv`)."),
        ("834abb9", "Scenario file format, validator and exact route search."),
        ("cd71d62", "Showcase scenario approved."),
        ("7cdf24e", "The 12 grid missions generated with seeds 11, 23, 37."),
        ("2ce40b0", "Interim edge costs from training data."),
        ("34574dc", "Validation and test missions listed; sweep ranking rule written down."),
        ("1a1c397", "Two-node-loop penalty added as a setting, after the sweep results."),
        ("4fba9b0", "FREEZE of the QAOA planner."),
        ("c54e571", "Predictor selection rule written before scoring."),
        ("b231e30", "Rule changed once, before scoring: all models fitted on moving segments."),
        ("42b8583", "FREEZE of the cost predictor; scenario files and budgets left as generated."),
        ("6852e61", "Evaluator definition proposed, with the official quotes."),
        ("c5de171", "Test segment counts in the reference band (distances only)."),
        ("c36802d", "Evaluator definition approved."),
        ("d160b7e", "Worked example mission and gap sign recorded."),
        ("c0f3bd1", "FREEZE of the evaluator, before any test result."),
    ], "Decision") + caption("4.8", "Decisions made before the test runs, with their commits.")


# ================================================================ section 7
def versions_block() -> str:
    record = read_json(PLANNING_RECORD)
    require(record["repo"]["dirty"] is False, "the planning run was not on a clean commit")
    files = ("requirements.txt", "requirements-lock.txt")
    pinned = {}  # file name -> {package (lower case): version}
    for file in files:
        found = re.findall(r"^([\w-]+)==([\w.]+)", (ROOT / file).read_text(), flags=re.MULTILINE)
        pinned[file] = {name.lower(): version for name, version in found}
    rows = [["Python", record["python"], "-", "-"]]
    for name, version in record["packages"].items():
        for file in files:
            require(pinned[file].get(name, version) == version, f"{name} differs from {file}")
        rows.append([name, version, *[pinned[file].get(name, "-") for file in files]])
    checked = log_line(CHECK_LOG, r"^(\d+) checks: (\d+) FAIL, (\d+) WARN$")
    return md_table(["Component", "Version used", *[f"`{file}`" for file in files]], rows) + caption(
        "7.1", f"Software of the test planning run (`{PLANNING_RECORD}`, clean commit "
        f"`{record['repo']['commit'][:7]}`, platform {record['platform']}). The last two columns "
        "are the versions pinned in those files. The saved "
        f"`check_repro.py` run reports {checked.group(1)} checks: {checked.group(2)} FAIL, "
        f"{checked.group(3)} WARN.")


def settings_block() -> str:
    s = read_yaml("configs/qaoa.yaml")
    require(read_yaml("configs/seeds.yaml")["seeds"] == SEEDS, "unexpected seeds")
    names = ["reps", "max_evaluations", "shots", "initial_angle_max", "penalty_margin",
             "penalty_scale", "forbid_two_cycles", "aggregation", "transpiler_level",
             "basis_gates"]
    rows = [[f"`{n}`", ", ".join(s[n]) if isinstance(s[n], list) else
             str(s[n]).lower() if isinstance(s[n], bool) else s[n]] for n in names]
    rows.append(["seeds", ", ".join(map(str, SEEDS))])
    return md_table(["Setting", "Value"], rows) + caption(
        "7.2", "Frozen planner settings (`configs/qaoa.yaml`, commit `4fba9b0`).")


def excerpt_block() -> str:
    """The QAOA call, copied from the source file (full-line comments left out)."""
    path = "src/qff/qaoa.py"
    lines = (ROOT / path).read_text().splitlines()
    first = next(i for i, line in enumerate(lines) if line.strip() == "qaoa = QAOA(")
    last = next(i for i, line in enumerate(lines)
                if line.strip() == "circuit = result.optimal_circuit")
    code = [line[4:] for line in lines[first:last + 1] if not line.strip().startswith("#")]
    require(len(code) <= 25, f"the excerpt has {len(code)} lines, at most 25 are allowed")
    return (f"From `{path}`, lines {first + 1} to {last + 1}, function `run_qaoa`. "
            "Full-line comments are left out.\n\n```python\n" + "\n".join(code) + "\n```")


def run_folders(base: Path) -> list[tuple[str, int, dict, dict]]:
    """(mission, seed, summary, timing) of every saved QAOA run under `base`/runs."""
    found = []
    for folder in sorted((base / "runs").iterdir()):
        mission, seed = folder.name.rsplit("_seed", 1)
        found.append((mission, int(seed), read_json(folder / "summary.json"),
                      read_json(folder / "timing.json")))
    return found


def resources_block() -> str:
    runs = run_folders(TEST)
    test = read_yaml("configs/mission_split.yaml")["test"]
    require(len(runs) == len(test) * len(SEEDS), "unexpected number of test runs")
    rows = []
    for name in test:
        own = [r for r in runs if r[0] == name]
        require([r[1] for r in own] == SEEDS, f"{name}: seeds missing")
        res = [r[2]["resources"] for r in own]
        seconds = [r[3]["planning_end_to_end_s"] for r in own]
        for key in ("qubits", "depth", "two_qubit_gates"):
            require(len({x[key] for x in res}) == 1, f"{name}: {key} differs between seeds")
        evaluations = [x["optimizer_evaluations"] for x in res]
        rows.append([name, res[0]["qubits"], own[0][2]["encoding"]["pauli_terms"],
                     res[0]["depth"], res[0]["two_qubit_gates"],
                     ", ".join(map(str, evaluations)),
                     f"{sum(seconds) / len(seconds):.1f}",
                     f"{min(seconds):.1f} to {max(seconds):.1f}"])
    machine = runs[0][3]["machine"]
    seconds = [r[3]["planning_end_to_end_s"] for r in runs]
    return md_table(["Mission", "Qubits", "Pauli terms", "Depth", "Two-qubit gates",
                     "Evaluations (seeds 11, 23, 37)", "Mean time s", "Time range s"],
                    rows) + caption(
        "7.3", f"Circuit cost of the {len(runs)} test runs, from "
        f"`results/test/runs/`. Time is end to end (encoding, optimization, final sampling, "
        f"decoding): total {sum(seconds):.0f} s on {machine['cpu']}, "
        f"{machine['logical_cores']} logical cores, {machine['memory_total_GB']} GB memory. "
        "Times differ between runs. Every run is listed in Table 10.18.")


def memory_block() -> str:
    peak = int(log_line(PLANNING_LOG, r"peak memory of this session's cgroup \(bytes\): (\d+)")
               .group(1))
    killed = log_line(PLANNING_LOG, r"^oom_kill (\d+)$").group(1)
    return (f"Peak memory: {peak:,} bytes ({peak / 2 ** 30:.2f} GiB), the highest value "
            "recorded for the whole terminal session's Linux control group when the test "
            "planning had finished. It is an upper bound that includes other programs of that "
            f"session, not a measurement of the planner alone. Out-of-memory kills: {killed}. "
            f"Source: `{PLANNING_LOG}`.")


def reproduction_block() -> str:
    text = (ROOT / REPRODUCTION_LOG).read_text()
    log_line(REPRODUCTION_LOG, r"^Result: everything reproduced$")
    rows = []
    for title, block in re.findall(r"^(Stage 9 outputs|Frozen validation QAOA runs).*?\n((?: +\d+ .*\n)+)",
                                   text, flags=re.MULTILINE):
        counts = {label: int(n) for n, label in
                  re.findall(r"^ +(\d+)  (.*)$", block, flags=re.MULTILINE)}
        rows.append([title, counts["identical"],
                     counts["identical except provenance commit or run time columns"],
                     counts["run times, not compared"], counts["DIFFERENT"]])
    require(len(rows) == 2, "the reproduction log has another layout")
    return md_table(["Files compared", "Identical", "Identical except commit or run time fields",
                     "Run times, not compared", "Different"], rows) + caption(
        "7.4", f"Repetition in a fresh clone with `scripts/reproduce_stage9.py` "
        f"(`{REPRODUCTION_LOG}`). Same laptop and environment.")


# ================================================================ section 8
class Example:
    """Everything about the worked example mission, read once from saved files."""

    def __init__(self) -> None:
        evaluator = read_yaml("configs/evaluator.yaml")
        self.name = evaluator["protocol"]["worked_example_mission"]
        self.scenario = load_scenario(grid_path(self.name))
        self.runs = run_folders(EXAMPLE)
        require([(r[0], r[1]) for r in self.runs] == [(self.name, s) for s in SEEDS],
                "unexpected worked example runs")
        self.summaries = {r[1]: r[2] for r in self.runs}
        self.metrics = {s: read_json(EXAMPLE / f"runs/{self.name}_seed{s}/metrics.json")
                        for s in SEEDS}
        first = self.summaries[SEEDS[0]]
        for s in SEEDS:  # the problem is the same for every seed
            require(self.summaries[s]["edge_costs_As"] == first["edge_costs_As"]
                    and self.summaries[s]["exhaustive_check"] == first["exhaustive_check"],
                    "the seeds saw different problems")
        self.first = first
        self.judged = pd.read_csv(EXAMPLE / "judged_routes.csv")
        self.rates = pd.read_csv(EXAMPLE / "reference_rates.csv")
        self.variants = [v["name"] for v in evaluator["reference_cost"]["variants"]]
        self.predicted_rate = read_yaml("configs/predictor.yaml")["rate_As_per_m"]


def example_mission_block(x: Example) -> str:
    s, m = x.scenario, x.scenario.mission
    rows = [["Nodes", len(s.nodes)], ["Directed edges", len(s.edges)],
            ["Blocked edges", ", ".join(e.name for e in s.edges if e.blocked)],
            ["Allowed edges (one binary variable each)", len(s.allowed_edges)],
            ["Start", m.start], ["Destination", m.end],
            ["Required waypoint", " ".join(m.waypoints)],
            ["Allowance A·s", f"{m.effort_budget_As:g}"], ["Reserve A·s", f"{m.reserve_As:g}"],
            ["Usable budget A·s", f"{m.usable_budget_As:g}"],
            ["Time limit s", f"{m.time_limit_s:g}"],
            ["Planned speed m/s", m.planned_speed_mps]]
    return md_table(["Item", "Value"], rows) + caption(
        "8.A", f"Mission `{x.name}` (`{grid_path(x.name).relative_to(ROOT)}`). Constructed "
        "scenario, not a real geographic path.")


def example_edges_block(x: Example) -> str:
    cost = x.first["edge_costs_As"]
    rows = []
    for number, (u, v) in enumerate(variable_edges(x.scenario)):
        e = x.scenario.edge(u, v)
        value = cost[f"{u}>{v}"]
        require(abs(value - x.predicted_rate[e.terrain] * e.length_m) < 1e-4,
                f"{e.name}: cost is not rate x length")
        rows.append([f"{u}>{v}", number, e.terrain, f"{e.length_m:.1f}",
                     f"{x.predicted_rate[e.terrain]:.3f}", f"{value:.1f}"])
    return md_table(["Edge", "Variable (qubit)", "Terrain", "Length m", "Predicted A·s/m",
                     "Predicted cost A·s"], rows) + caption(
        "8.B", "Allowed edges and the predicted costs both the exact control and QAOA used "
        "(presumed units).")


def example_qubo_block(x: Example) -> str:
    encoding, check = x.first["encoding"], x.first["exhaustive_check"]
    rows = [["Binary variables (qubits)", x.first["resources"]["qubits"]],
            ["Bit strings", f"{check['bit_strings']:,}"],
            ["Bit strings that are a valid route", check["valid_bit_strings"]],
            ["Sum of allowed edge costs A·s", f"{encoding['sum_of_edge_costs']:.1f}"],
            ["Penalty weight A", f"{encoding['penalty_weight_A']:.1f}"],
            ["Pauli terms of the Ising operator", encoding["pauli_terms"]],
            ["Lowest value of H over all bit strings", f"{check['qubo_minimum']:.1f}"],
            ["Bit strings with that value", check["qubo_minimum_count"]],
            ["Is the minimum a valid route?",
             "yes" if check["qubo_minimum_is_valid"] else "no"]]
    return md_table(["Quantity", "Value"], rows) + caption(
        "8.C", "The QUBO of this mission. The last four rows come from the exhaustive check "
        "stored with the runs, which is not part of the planner.")


def example_candidates_block(x: Example) -> str:
    table = pd.read_csv(ROOT / "results/dev/predicted_routes_validation.csv")
    own = table[table.iloc[:, 0] == x.name]
    budget = x.scenario.mission.usable_budget_As
    rows = [[r["route"], f"{r['predicted_cost_As']:.1f}", f"{budget - r['predicted_cost_As']:.1f}",
             "yes" if r["predicted_cost_As"] <= budget else "no"]
            for r in own.to_dict("records")]
    require(len(rows) == x.first["exhaustive_check"]["valid_bit_strings"],
            "route list and exhaustive check disagree")
    return md_table(["Route", "Predicted cost A·s", "Budget left A·s", "Valid, predicted"],
                    rows) + caption(
        "8.D", "Every route within the mission rules, with its predicted cost "
        "(`results/dev/predicted_routes_validation.csv`).")


def chosen(entry: dict) -> str:
    return entry["route"] if entry["found"] else "none (no valid sample)"


def example_qaoa_block(x: Example) -> str:
    rows = []
    for s in SEEDS:
        res, q = x.summaries[s]["resources"], x.metrics[s]["qaoa"]
        shots = {r["route"]: r["shots"] for r in q["routes"]}
        rows.append([s, res["depth"], res["two_qubit_gates"], res["optimizer_evaluations"],
                     x.summaries[s]["samples"]["distinct_bit_strings"],
                     f"{q['valid_shots']} of {q['shots']}",
                     ", ".join(f"{route}: {n}" for route, n in shots.items()),
                     chosen(q["route_a"]), chosen(q["route_b"])])
    return md_table(["Seed", "Depth", "Two-qubit gates", "Evaluations",
                     "Distinct final strings", "Valid final shots", "Shots per valid route",
                     "Route A (answer)", "Route B"], rows) + caption(
        "8.E", "QAOA on this mission, final circuit. Noiseless simulator. Route A is the "
        "cheapest valid sample under predicted costs, route B the most frequent one.")


def example_control_block(x: Example) -> str:
    rows = []
    for s in SEEDS:
        for key, words in (("random_final_shots", "final-run shots"),
                           ("random_total_shots", "all shots")):
            c = x.metrics[s]["random_control"][key]
            rows.append([s, words, f"{c['shots']:,}", c["valid_shots"],
                         chosen(c["route_a"]), chosen(c["route_b"])])
    return md_table(["Seed", "Shot budget", "Random strings", "Valid strings drawn",
                     "Route A", "Route B"], rows) + caption(
        "8.F", "Uniform random bit strings scored with the same decoder and rules. A control, "
        "not data.")


def example_violations_block(x: Example) -> str:
    rows = []
    for kind in VIOLATIONS:
        counts = [x.summaries[s]["samples"]["violation_counts_shots"].get(kind, 0)
                  for s in SEEDS]
        if any(counts):
            rows.append([kind, *counts])
    rows.append(["invalid shots (at least one violation)",
                 *[x.summaries[s]["samples"]["invalid_shots"] for s in SEEDS]])
    return md_table(["Violation", *[f"Shots, seed {s}" for s in SEEDS]], rows) + caption(
        "8.G", "What the decoder found in the final shots of QAOA. One shot can break several "
        "rules, so the rows add up to more than the number of invalid shots.")


def example_routes_found(x: Example) -> list[str]:
    own = x.judged[x.judged["node_sequence"].notna()]
    return list(dict.fromkeys(own["node_sequence"]))


def example_judgment_block(x: Example) -> str:
    budget = x.scenario.mission.usable_budget_As
    distance_rate = read_yaml("configs/evaluator.yaml")["distance_cost"]["rate_As_per_m"]
    rows = []
    for route in example_routes_found(x):
        own = x.judged[x.judged["node_sequence"] == route]
        predicted = own["predicted_cost_As"].round(6).unique()
        require(len(predicted) == 1, "one route has two predicted costs")
        nodes = route.split()
        by_distance = distance_rate * sum(x.scenario.edge(u, v).length_m
                                          for u, v in zip(nodes, nodes[1:]))
        row = [route, f"{by_distance:.1f} ({'within' if by_distance <= budget else 'over'})",
               f"{predicted[0]:.1f}"]
        for variant in x.variants:
            value = own[own["reference"] == variant]["reference_cost_As"].round(6).unique()
            require(len(value) == 1, "one route has two reference costs")
            row.append(f"{value[0]:.1f} ({'within' if value[0] <= budget else 'over'})")
        rows.append(row)
    return md_table(["Route", "Distance planner's cost A·s", "Predicted A·s",
                     *[f"Reference A·s, {v}" for v in x.variants]], rows) + caption(
        "8.H", f"The returned routes under the distance planner's, predicted and reference "
        f"costs. `within` and `over` refer to the usable budget of {budget:g} A·s.")


def example_rate_block(x: Example) -> str:
    primary = x.rates[x.rates["reference"] == x.variants[0]].set_index("terrain")
    rows = []
    for route in example_routes_found(x):
        total_p = total_r = 0.0
        nodes = route.split()
        for u, v in zip(nodes, nodes[1:]):
            e = x.scenario.edge(u, v)
            p = x.predicted_rate[e.terrain] * e.length_m
            r = primary.loc[e.terrain, "rate_As_per_m"] * e.length_m
            total_p, total_r = total_p + p, total_r + r
            weak = " (WEAK)" if bool(primary.loc[e.terrain, "weak"]) else ""
            rows.append([route, f"{u}>{v}", e.terrain + weak, f"{p:.1f}", f"{r:.1f}",
                         f"{r - p:+.1f}"])
        saved = x.judged[(x.judged["node_sequence"] == route)
                         & (x.judged["reference"] == x.variants[0])]["reference_cost_As"].iloc[0]
        require(abs(total_r - saved) < 1e-3, f"{route}: edge sum differs from the saved cost")
        rows.append([route, "total", "-", f"{total_p:.1f}", f"{total_r:.1f}",
                     f"{total_r - total_p:+.1f}"])
    return md_table(["Route", "Edge", "Terrain", "Predicted A·s", "Reference A·s (primary)",
                     "Reference minus predicted A·s"], rows) + caption(
        "8.J", "Edge by edge: where the two costs differ. WEAK: the reference rate of that "
        "terrain rests on too few segments (Section 9).")


# ================================================================ section 9
def protocol_block() -> str:
    table = commit_table([
        ("6852e61", "Evaluator definition proposed."),
        ("c5de171", "Band counts of test segments (distance column only)."),
        ("c36802d", "Definition approved."),
        ("c0f3bd1", "FREEZE of the evaluator, planning, plot and report code."),
        ("92ed045", "Test routes, planned with planner-side costs only."),
        ("922fcad", "Test reference rates."),
        ("f457919", "Test scores, errors, figures and report tables."),
    ], "Content")
    frozen = read_yaml("configs/evaluator.yaml")["frozen"]["commit"]
    require(frozen == "c0f3bd1", "unexpected freeze commit")
    order = ["c0f3bd1", "92ed045", "922fcad", "f457919"]
    for older, newer in zip(order, order[1:]):
        subprocess.run(["git", "merge-base", "--is-ancestor", older, newer], cwd=ROOT, check=True)
    state = log_line(RATES_LOG, r"^freeze (\w+), routes (\w+), HEAD (\w+), on origin: (\w+)$")
    record = read_json(RATES_RECORD)
    require(state.group(2) == state.group(4) == "92ed045"
            and record["repo"]["commit"].startswith("92ed045")
            and record["repo"]["dirty"] is False, "the rates run does not sit on the routes commit")
    return table + caption("9.1", "The order of the test protocol in the git history.") + (
        f"\n\nBefore the rates were computed, the saved log `{RATES_LOG}` records: "
        f"\"{state.group(0)}\". The run record `{RATES_RECORD}` shows that the rates were "
        f"computed on commit `{record['repo']['commit'][:7]}` with a clean tree.")


def test_missions_block() -> str:
    split = read_yaml("configs/mission_split.yaml")
    rows = []
    for name in split["test"]:
        kind = "seeded grid" if name.startswith("grid") else "hand-designed showcase"
        rows.append([name, kind])
    grid = sum(name.startswith("grid") for name in split["test"])
    return md_table(["Test mission", "Kind"], rows) + caption(
        "9.2", f"The test set: {len(rows)} missions ({grid} grid missions and "
        f"{len(rows) - grid} showcase). Constructed scenarios. Validation missions "
        f"({', '.join(split['validation'])}) are not part of it.")


def configurations_block() -> str:
    e = read_yaml("configs/evaluator.yaml")
    rows = [[f"`{name}`", c["cost"], c["planner"]] for name, c in e["configurations"].items()]
    rows += [[f"`{name}`", "predicted", "reported beside `proposed`, never instead of it"]
             for name in e["beside_the_proposed_never_instead_of_it"]]
    return md_table(["Configuration", "Cost used for planning", "Planner"], rows) + caption(
        "9.3", "The planners compared (`configs/evaluator.yaml`).")


def band_counts_block() -> str:
    e = read_yaml("configs/evaluator.yaml")["reference_cost"]
    low, high = e["weak_if"]["segments_below"], e["weak_if"]["recordings_below"]
    counts = pd.read_csv(ROOT / "results/dev/reference_band_counts.csv")
    require(list(e["band_m"]) == [counts["band_from_m"].iloc[0], counts["band_to_m"].iloc[0]],
            "the counted band is not the band of the definition")
    rows = []
    for r in counts.to_dict("records"):
        weak = r["band_segments"] < low or r["band_recordings"] < high
        rows.append([r["terrain"], r["test_segments"], r["moving_segments"],
                     r["moving_recordings"], r["band_segments"], r["band_recordings"],
                     r["band_segments_from_mixed"], "WEAK" if weak else "-"])
    return md_table(["Terrain", "Test segments", "Moving", "Moving recordings", "In the band",
                     "Band recordings", "Band segments from MIXED", "Flag"], rows) + caption(
        "9.4", f"Test segment counts available to the reference, counted before the "
        f"definition was approved. WEAK: fewer than {low} segments or fewer than {high} "
        "recordings in the band (`results/dev/reference_band_counts.csv`).")


def variants_block() -> str:
    e = read_yaml("configs/evaluator.yaml")
    ref = [[f"`{v['name']}`", "moving test segments in the band" if v["segments"] == "band"
            else "all moving test segments", e["reference_cost"]["statistics"][v["statistic"]]]
           for v in e["reference_cost"]["variants"]]
    score = [[f"`{v['name']}`", v["M"], v["infeasible"]] for v in e["score_R"]["variants"]]
    return (md_table(["Reference variant", "Segments", "Rate"], ref)
            + caption("9.5", "Reference rate variants. The first is the primary one; the "
                             "others are sensitivities that never replace it.")
            + "\n\n" + md_table(["Score variant", "Missions counted (M)",
                                 "Missions with no feasible route under reference"], score)
            + caption("9.6", "Variants of the score R. `primary` leaves out missions for "
                             "which formula (3) defines no reference optimum; the two `ours_` "
                             "rules are our own sensitivities."))


def quotes_block() -> str:
    """The official quotes of formulas (2) and (3), copied character for character."""
    text = (ROOT / "docs/challenge_definitions.md").read_text()
    parts = []
    for heading in ("## 2. Savings, formula (2), page 4", "## 3. Score R, formula (3), page 4"):
        require(text.count(heading) == 1, f"missing heading {heading}")
        body = text.split(heading)[1].split("\n## ")[0]
        quoted = []
        for line in body.splitlines():
            if line.startswith(">"):
                quoted.append(line)
            elif quoted:
                break
        require(bool(quoted), f"no quote under {heading}")
        parts.append(f"{heading[3:].split(', page')[0][3:]} (page 4 of the brief):\n\n"
                     + "\n".join(quoted))
    return "\n\n".join(parts)


def seen_block() -> str:
    seen = read_yaml("configs/evaluator.yaml")["already_seen"]
    return "\n".join(f"- {item}" for item in seen)


# ================================================================ write
def blocks() -> dict[str, dict[str, str]]:
    x = Example()
    return {
        "04_data_preparation.md": {
            "source": source_block(), "split_terrain": split_terrain_block(),
            "mixed": mixed_block(), "grid_settings": grid_settings_block(),
            "generation": generation_block(), "missions": missions_block(),
            "rate_basis": rate_basis_block(), "decisions": decisions_block()},
        "07_qiskit_implementation.md": {
            "versions": versions_block(), "settings": settings_block(),
            "excerpt": excerpt_block(), "resources": resources_block(),
            "memory": memory_block(), "reproduction": reproduction_block()},
        "08_worked_example.md": {
            "example_mission": example_mission_block(x), "example_edges": example_edges_block(x),
            "example_qubo": example_qubo_block(x),
            "example_candidates": example_candidates_block(x),
            "example_qaoa": example_qaoa_block(x), "example_control": example_control_block(x),
            "example_violations": example_violations_block(x),
            "example_judgment": example_judgment_block(x),
            "example_rates": example_rate_block(x)},
        "09_experimental_design.md": {
            "protocol": protocol_block(), "test_missions": test_missions_block(),
            "configurations": configurations_block(), "band_counts": band_counts_block(),
            "quotes": quotes_block(), "variants": variants_block(), "seen": seen_block()},
    }


def main() -> None:
    for file, own in blocks().items():
        path = SECTIONS / file
        text = path.read_text(encoding="utf-8")
        for name, body in own.items():
            text = replace_block(text, name, body)
        path.write_text(text, encoding="utf-8")
        print(f"Wrote {len(own)} blocks into {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
