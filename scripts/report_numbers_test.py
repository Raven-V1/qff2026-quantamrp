"""Write every number of the stage 9 results into the report.

Run from the repo root (with the venv active), after the stage 9 commands of the
README:
    python scripts/report_numbers_test.py

Reads only the saved files in results/test/ (and the scenario files, to name the
terrains of a route) and fills the blocks between
    <!-- BEGIN NUMBERS name -->  and  <!-- END NUMBERS name -->
in the three report sections below. Do not edit text between the markers by hand:
change this script and rerun it. If `git diff` shows no change after a run, the
report matches the results. It also copies the two test figures to
report/figures/.

It computes no new score: every value is read from a saved file, formatted and
put into a table. The route graphs are constructed scenarios.
"""

import json
import shutil
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from report_numbers import md_table, replace_block, require  # noqa: E402
from qff.evaluator import (CONTROL, FEASIBLE, INFEASIBLE, NOT_SCORABLE,  # noqa: E402
                           PROPOSED, SIMPLE, load_config, mission_path, terrains_used)
from qff.scenarios import SCENARIO_NOTE, load_scenario  # noqa: E402

TEST = ROOT / "results/test"
SECTIONS = ROOT / "report/sections"
FIGURES = ("pred_vs_ref_segments_test", "pred_vs_ref_routes_test")
MAIN = (SIMPLE, CONTROL, PROPOSED)
ROUTE_TABLES = ("routes", "judged_routes", "missions", "reference_rates", "score_R",
                "savings", "savings_summary", "optimality_gap", "optimality_gap_summary",
                "violations", "planner_feasible", "planner_infeasible", "planning_times")
# written by plot_pred_vs_ref.py, for the test set only
ERROR_TABLES = ("prediction_errors", "prediction_errors_summary", "training_times")


# ------------------------------------------------------------------ formatting
def num(value, digits: int = 1, missing: str = "-") -> str:
    return missing if pd.isna(value) else f"{float(value):.{digits}f}"


def yes(value) -> str:
    """A True/False cell of a CSV file; empty means it could not be decided."""
    if pd.isna(value):
        return "-"
    return "yes" if str(value) in ("True", "1", "1.0") else "no"


def text(value, missing: str = "-") -> str:
    return missing if pd.isna(value) or value == "" else str(value)


def mean_std(mean, std, digits: int = 2) -> str:
    if pd.isna(mean):
        return "not defined"
    return num(mean, digits) if pd.isna(std) else f"{mean:.{digits}f} ± {std:.{digits}f}"


def caption(number: str, words: str) -> str:
    return f"\n\nTable {number}. {words}"


# ------------------------------------------------------------------ loading
def load(folder: Path, config: dict, scenarios: dict, errors: bool = True) -> dict:
    """Every saved table of one evaluated folder (the test set or the worked example)."""
    names = ROUTE_TABLES + (ERROR_TABLES if errors else ())
    # dtype=str keeps the seed column ("11", "deterministic") as text
    d = {name: pd.read_csv(folder / f"{name}.csv", dtype={"seed": str}) for name in names}
    if errors:
        d["exhaustive"] = json.loads((folder / "exhaustive_check_predicted.json").read_text())
    d["runs"] = [
        {**json.loads((run / "summary.json").read_text()),
         "timing": json.loads((run / "timing.json").read_text())}
        for run in sorted((folder / "runs").iterdir())]
    d.update(config=config, scenarios=scenarios,
             primary=config["reference_cost"]["variants"][0]["name"],
             variants=[v["name"] for v in config["reference_cost"]["variants"]])
    missions = list(dict.fromkeys(d["routes"]["mission"]))
    require(set(missions) == set(scenarios), "routes and scenarios name different missions")
    require(len(d["runs"]) == len(missions) * len(config["seeds"]["values"]),
            "a QAOA run folder is missing or extra")
    d["names"] = missions
    return d


def primary_rows(d: dict, name: str) -> pd.DataFrame:
    return d[name][d[name]["reference"] == d["primary"]]


# ------------------------------------------------------------------ blocks
def rates(d: dict) -> str:
    rows = [[r.reference, r.terrain, r.segments, r.recordings, num(r.rate_As_per_m, 3),
             "WEAK" if yes(r.weak) == "yes" else "-"]
            for r in d["reference_rates"].itertuples()]
    return md_table(["Variant", "Terrain", "Segments", "Recordings", "A·s per m", "Flag"],
                    rows) + caption("10.1", "Reference rates from TEST segments (moving; the "
                                    "band variants use 2.0 to 3.0 m). The first variant, "
                                    f"`{d['primary']}`, is the primary one.")


def predicted_feasible(d: dict, mission: str, configuration: str = CONTROL):
    own = d["routes"]
    return own[(own["mission"] == mission) &
               (own["configuration"] == configuration)]["planner_allows_route"].iloc[0]


def status(d: dict) -> str:
    table = d["missions"]
    rows = []
    for name in d["names"]:
        own = table[table["mission"] == name].set_index("reference")
        first = own.loc[d["primary"]]
        rows.append([name, yes(predicted_feasible(d, name, SIMPLE)),
                     yes(predicted_feasible(d, name)),
                     *[own.loc[v, "mission_status"] for v in d["variants"]],
                     text(first["optimum_route"]), num(first["optimum_cost_As"]),
                     num(first["usable_budget_As"]), text(first["weak_terrains"])])
    return md_table(["Mission", "Allows a route, distance costs",
                     "Allows a route, predicted costs",
                     *[f"Status, {v}" for v in d["variants"]], "Reference optimum (primary)",
                     "C_opt A·s", "Usable budget A·s", "WEAK terrains on allowed edges"],
                    rows) + caption("10.2", f"Every mission. {SCENARIO_NOTE}.")


def counts(d: dict) -> str:
    n = len(d["names"])
    allowed = sum(yes(predicted_feasible(d, m)) == "yes" for m in d["names"])
    rows = [["predicted (forest_td)", allowed, n - allowed, "-"]]
    for variant in d["variants"]:
        own = d["missions"][d["missions"]["reference"] == variant]["mission_status"]
        rows.append([f"reference, {variant}", int((own == FEASIBLE).sum()),
                     int((own == INFEASIBLE).sum()), int((own == NOT_SCORABLE).sum())])
    return md_table(["Costs", "Feasible", "Infeasible", "Not scorable"], rows) + caption(
        "10.3", f"Number of the {n} missions with at least one route within the budget.")


def exhaustive(d: dict) -> str:
    check = d["exhaustive"]
    rows = []
    for m in check["missions"]:
        what = " / ".join("valid" if x["valid"] else "invalid: " + ", ".join(x["violations"])
                          for x in m["minima"])
        rows.append([m["mission"], m["qubits"], f"{m['valid_bit_strings']} of {m['bit_strings']}",
                     m["case"], what, "pass" if m["passes"] else "FAIL"])
    passed = sum(m["passes"] for m in check["missions"])
    return md_table(["Mission", "Qubits", "Valid bit strings", "Case", "QUBO minimum",
                     "Outcome"], rows) + caption(
        "10.4", f"Exhaustive check with predicted costs: {passed} of {len(check['missions'])} "
        "pass. H has no budget term, and loops of three or more nodes carry no penalty. "
        "No quantum circuit is run here.")


def route_table(d: dict, configurations) -> str:
    judged = primary_rows(d, "judged_routes")
    rows = []
    for name in d["names"]:
        for configuration in configurations:
            own = judged[(judged["mission"] == name)
                         & (judged["configuration"] == configuration)]
            for r in own.itertuples():
                rows.append([name, configuration, r.seed, r.mission_status,
                             text(r.node_sequence, r.status), num(r.predicted_cost_As),
                             num(r.cost_forest_td_As), num(r.reference_cost_As),
                             num(r.distance_m), num(r.duration_s, 0),
                             yes(r.valid_forest_td) if pd.notna(r.node_sequence) else "-",
                             yes(r.valid_reference) if pd.notna(r.node_sequence) else "-",
                             text(r.violations)])
    return md_table(["Mission", "Configuration", "Seed", "Mission status", "Route",
                     "Own cost A·s", "forest_td cost A·s", "Reference cost A·s", "Distance m",
                     "Duration s", "Valid, predicted", "Valid, reference", "Violations"], rows)


def routes_main(d: dict) -> str:
    return route_table(d, MAIN) + caption(
        "10.5", "Every mission, configuration and seed, primary reference. Own cost: the "
        "costs the planner used (distance costs for simple_reference). Valid, predicted: "
        "within the rules and the budget under forest_td. "
        f"{SCENARIO_NOTE}; costs are a charge proxy in presumed units.")


def routes_beside(d: dict) -> str:
    beside = [c for c in dict.fromkeys(d["routes"]["configuration"]) if c not in MAIN]
    return route_table(d, beside) + caption(
        "10.6", "Reported beside the quantum planner, never instead of it: QAOA route B "
        "(most frequent valid sample) and the uniform random controls.")


def validity(d: dict) -> str:
    table = primary_rows(d, "violations")
    kinds = [c for c in table.columns if c.startswith("violation_")]
    rows = [[r["configuration"], r["seed"], r["missions"], r["returned"],
             r["no_feasible_route"], r["no_valid_sample"], r["valid_under_forest_td"],
             r["valid_under_reference"], r["not_scorable"], *[r[k] for k in kinds]]
            for r in table.to_dict("records")]
    return md_table(["Configuration", "Seed", "Missions", "Returned", "No feasible route",
                     "No valid sample", "Valid, forest_td", "Valid, reference",
                     "Not scorable", *[k.removeprefix("violation_") for k in kinds]],
                    rows) + caption("10.7", "Valid missions over all missions and each "
                                    "violation type, primary reference. Nothing is repaired.")


def score(d: dict) -> str:
    table = d["score_R"]
    rules = [v["name"] for v in d["config"]["score_R"]["variants"]]
    rows = []
    for (variant, configuration, seed), own in table.groupby(
            ["reference", "configuration", "seed"], sort=False):
        own = own.set_index("rule")
        cells = []
        for rule in rules:
            r = own.loc[rule]
            if "std" in own and pd.notna(r["std"]):
                cells.append(mean_std(r["R"], r["std"], 1))
            else:
                m = "" if pd.isna(r["M"]) else f" (M = {int(r['M'])})"
                cells.append(num(r["R"], 1, "not defined") + m)
        rows.append([variant, configuration, seed, *cells])
    return md_table(["Reference", "Configuration", "Seed", *rules], rows) + caption(
        "10.8", "Score R, formula (3). `primary` counts the missions where a reference "
        "optimum exists; the two `ours_` rules are our sensitivities that also count the "
        "infeasible ones (r = 0, or r = 1 for a correct 'no route').")


def pair_summary(d: dict, name: str, number: str, words: str) -> str:
    column = d["config"][name]["column"]
    table = d[f"{name}_summary"]
    rows = []
    for r in table.to_dict("records"):
        rows.append([r["reference"], r["kind"], f"{r['first']} to {r['second']}", r["seed"],
                     "-" if pd.isna(r["missions"]) else int(r["missions"]),
                     "-" if pd.isna(r["matched"]) else int(r["matched"]),
                     mean_std(r[f"mean_{column}"], r.get("std"), 2)])
    sign = d["config"][name]["sign"]
    return md_table(["Reference", "Kind", "Pair", "Seed", "Missions", "Matched (n)",
                     f"Mean, {column}"], rows) + caption(
        number, f"{words} Sign: {sign}. With no matched mission the value is not defined.")


def pair_missions(d: dict, name: str, number: str, words: str) -> str:
    column = d["config"][name]["column"]
    table = d[name]
    own = table[table["reference"].isin([d["primary"], "none (predicted costs)"])]
    rows = [[r["kind"], f"{r['first']} to {r['second']}", r["seed"], r["mission"],
             r["mission_status"], num(r["first_cost_As"]), num(r["second_cost_As"]),
             yes(r["matched"]), num(r[column], 2)] for r in own.to_dict("records")]
    sign = d["config"][name]["sign"]
    return md_table(["Kind", "Pair", "Seed", "Mission", "Mission status", "First cost A·s",
                     "Second cost A·s", "Matched", column], rows) + caption(
        number, f"{words} Sign: {sign}.")


def planner_table(d: dict, kind: str, number: str) -> str:
    column = d["config"]["optimality_gap"]["planner_column"]
    table = d[f"planner_{kind}"]
    if table.empty:
        return f"No mission is {kind} under predicted costs."
    rows = [[r["mission"], r["configuration"], r["seed"], r["status"], yes(r["optimum"]),
             num(r[column], 2), yes(r["correct"])] for r in table.to_dict("records")]
    extra = (" Correct means that no route was returned, which is automatic for a "
             "decoder-checked planner." if kind == "infeasible" else
             " Sign of the gap: positive = dearer than the exact route.")
    return md_table(["Mission", "Configuration", "Seed", "Status", "Optimum", column,
                     "Correct"], rows) + caption(
        number, f"Planner scores on missions {kind} under PREDICTED costs.{extra}")


def error_table(d: dict, terrains: bool) -> str:
    table = d["prediction_errors_summary"]
    own = table[(table["terrain"] != "ALL") if terrains else (table["terrain"] == "ALL")]
    rows = [[r.model, r.subset, r.terrain, r.n, mean_std(r.MAE_mean, r.MAE_std, 3),
             mean_std(r.RMSE_mean, r.RMSE_std, 3)] for r in own.itertuples()]
    return md_table(["Model", "Segments", "Terrain", "n", "MAE A·s", "RMSE A·s"], rows)


def errors_all(d: dict) -> str:
    per_seed = d["prediction_errors"]
    per_seed = per_seed[per_seed["terrain"] == "ALL"]
    rows = [[r.model, r.subset, r.seed, r.n, num(r.MAE, 3), num(r.RMSE, 3)]
            for r in per_seed.itertuples()]
    return (error_table(d, False)
            + caption("10.15", "TEST segment errors over all terrains, mean and sample std "
                      "over seeds. `all` is the official set; `moving` is shown beside it.")
            + "\n\n" + md_table(["Model", "Segments", "Seed", "n", "MAE A·s", "RMSE A·s"], rows)
            + caption("10.16", "The same errors, seed by seed."))


def errors_terrain(d: dict) -> str:
    return error_table(d, True) + caption("10.17", "TEST segment errors per terrain.")


def qaoa(d: dict) -> str:
    rows = []
    for run in d["runs"]:
        res, samples = run["resources"], run["samples"]
        rows.append([run["scenario"], run["seed"], res["qubits"], res["depth"],
                     res["two_qubit_gates"], res["optimizer_evaluations"],
                     res["circuit_executions"], res["shots_per_execution"],
                     f"{samples['valid_shots']} of {samples['shots']}",
                     text(samples["shots_on_exact_optimum"]),
                     num(run["timing"]["planning_end_to_end_s"], 1)])
    seconds = pd.Series([run["timing"]["planning_end_to_end_s"] for run in d["runs"]])
    machine = d["runs"][0]["timing"].get("machine", {})
    return md_table(["Mission", "Seed", "Qubits", "Depth", "Two-qubit gates",
                     "Optimizer evaluations", "Circuit executions", "Shots each",
                     "Valid final shots", "Shots on the predicted optimum", "Run time s"],
                    rows) + caption(
        "10.18", f"The {len(d['runs'])} QAOA runs on a noiseless simulator. Run time: mean "
        f"{seconds.mean():.1f} s, min {seconds.min():.1f} s, max {seconds.max():.1f} s, total "
        f"{seconds.sum():.0f} s, on {machine.get('cpu', 'unknown CPU')} with "
        f"{machine.get('memory_total_GB', '?')} GB memory. Times differ between runs.")


def timing(d: dict) -> str:
    planning = d["planning_times"].groupby("configuration", sort=False)["planning_s"]
    rows = [[name, len(values), f"{values.mean():.4g}", f"{values.max():.4g}"]
            for name, values in planning]
    training = d["training_times"].groupby("model", sort=False)["fit_s"]
    fits = [[name, len(values), f"{values.mean():.4g}", f"{values.max():.4g}"]
            for name, values in training]
    return (md_table(["Configuration", "Runs", "Mean planning s", "Max s"], rows)
            + caption("10.19", "Planning time per mission and run.") + "\n\n"
            + md_table(["Model", "Fits", "Mean training s", "Max s"], fits)
            + caption("10.20", "Training time of the predictors (once per seed)."))


def sandy_lists(d: dict) -> tuple[list[str], list[str], list[str]]:
    """Missions that depend on the sandy loam reference rate, by name.

    (a) an allowed edge is sandy loam: the mission status and C_opt are computed
    with that rate; (b) the reference optimum uses it; (c) a returned route uses it.
    """
    terrain = "SANDY_LOAM"
    allowed, optimum, returned = [], [], []
    judged = primary_rows(d, "judged_routes")
    missions = primary_rows(d, "missions").set_index("mission")
    for name in d["names"]:
        scenario = d["scenarios"][name]
        if terrain in terrains_used(scenario):
            allowed.append(name)
        route = missions.loc[name, "optimum_route"]
        if pd.notna(route) and terrain in terrains_used(scenario, route.split()):
            optimum.append(name)
        for r in judged[(judged["mission"] == name) & judged["node_sequence"].notna()
                        ].itertuples():
            if terrain in terrains_used(scenario, r.node_sequence.split()):
                returned.append(f"{name} ({r.configuration}, seed {r.seed})")
    return allowed, optimum, returned


def sandy(d: dict) -> str:
    allowed, optimum, returned = sandy_lists(d)
    rate = primary_rows(d, "reference_rates")
    own = rate[rate["terrain"] == "SANDY_LOAM"].iloc[0]
    listed = lambda items: ", ".join(items) if items else "none"
    return (f"The primary sandy loam reference rests on {int(own['segments'])} segment(s) from "
            f"{int(own['recordings'])} recording(s).\n\n"
            f"- Mission status and C_opt computed with it (an allowed edge is sandy loam), "
            f"{len(allowed)}: {listed(allowed)}.\n"
            f"- Reference optimum uses a sandy loam edge, {len(optimum)}: {listed(optimum)}.\n"
            f"- Returned routes that use a sandy loam edge, {len(returned)}: "
            f"{listed(returned)}.")


def section_10(d: dict) -> dict:
    savings_words = "Savings, formula (2), on matched valid missions."
    gap_words = ("Optimality gap from the exact classical control to QAOA on identical "
                 "predicted costs. This is NOT a saving.")
    return {
        "rates": rates(d), "status": status(d), "counts": counts(d),
        "exhaustive": exhaustive(d), "routes": routes_main(d), "beside": routes_beside(d),
        "validity": validity(d), "score": score(d),
        "savings_summary": pair_summary(d, "savings", "10.9", savings_words),
        "savings": pair_missions(d, "savings", "10.10",
                                 savings_words + " Primary reference, every mission."),
        "gap_summary": pair_summary(d, "optimality_gap", "10.11", gap_words),
        "gap": pair_missions(d, "optimality_gap", "10.12",
                             gap_words + " Primary reference and predicted costs."),
        "planner_feasible": planner_table(d, "feasible", "10.13"),
        "planner_infeasible": planner_table(d, "infeasible", "10.14"),
        "errors": errors_all(d), "errors_terrain": errors_terrain(d),
        "qaoa": qaoa(d), "timing": timing(d), "sandy": sandy(d),
    }


def section_8(d: dict) -> dict:
    """The worked example: one VALIDATION mission, kept apart from the test results."""
    column = d["config"]["savings"]["column"]
    mission = d["config"]["protocol"]["worked_example_mission"]
    require(d["names"] == [mission], "the worked example folder holds another mission")
    own = primary_rows(d, "missions").iloc[0]
    reference = (f"Mission `{mission}` (VALIDATION, used during development; not a test "
                 f"result). Status under the primary reference: {own['mission_status']}. "
                 f"Reference optimum: {text(own['optimum_route'])}, "
                 f"{num(own['optimum_cost_As'])} A·s; usable budget "
                 f"{num(own['usable_budget_As'])} A·s.")
    rules = [v["name"] for v in d["config"]["score_R"]["variants"]]
    judged = primary_rows(d, "judged_routes")
    r_rows = [[r["configuration"], r["seed"],
               *[num(r[f"r_{rule}"], 3, "not counted") for rule in rules]]
              for r in judged.to_dict("records") if r["configuration"] in MAIN]
    savings = pair_missions(d, "savings", "8.4", "Savings, formula (2), this mission only.")
    require(column in savings, "the savings table lost its sign header")
    return {
        "worked_reference": reference,
        "worked_routes": (route_table(d, [c for c in dict.fromkeys(d["routes"]["configuration"])])
                          + caption("8.1", "Worked example: every route, primary reference. "
                                    f"{SCENARIO_NOTE}.")),
        "worked_r": md_table(["Configuration", "Seed", *[f"r, {rule}" for rule in rules]],
                             r_rows) + caption("8.2", "r(i) of this mission."),
        "worked_gap": pair_missions(d, "optimality_gap", "8.3",
                                    "Optimality gap, exact to QAOA (NOT savings)."),
        "worked_savings": savings,
    }


def section_5(d: dict) -> dict:
    return {"test_errors": error_table(d, False) + caption(
        "5.18", "TEST segment errors over all terrains (stage 9, after the freeze), mean and "
        "sample std over seeds 11, 23, 37. Per terrain: Table 10.17.")}


def fill(path: Path, blocks: dict) -> None:
    content = path.read_text()
    for name, body in blocks.items():
        content = replace_block(content, name, body)
    path.write_text(content)
    print(f"Wrote {len(blocks)} blocks into {path.relative_to(ROOT)}")


def main() -> None:
    config = load_config(ROOT / "configs/evaluator.yaml")
    split = yaml.safe_load((ROOT / "configs/mission_split.yaml").read_text())
    worked = config["protocol"]["worked_example_mission"]
    scenarios = lambda names: {n: load_scenario(mission_path(ROOT, n)) for n in names}
    test = load(TEST, config, scenarios(split["test"]))
    example = load(TEST / "worked_example", config, scenarios([worked]), errors=False)
    require(set(test["judged_routes"]["reference_label"]) == {"reference_test"}
            and set(example["judged_routes"]["reference_label"]) == {"reference_test"},
            "results/test holds something that is not labelled reference_test")
    require(not (test["routes"]["cost_label"] == "interim").any(), "an interim cost label")

    fill(SECTIONS / "10_results.md", section_10(test))
    fill(SECTIONS / "08_worked_example.md", section_8(example))
    fill(SECTIONS / "05_predictive_model.md", section_5(test))
    for name in FIGURES:
        for suffix in (".svg", ".png"):
            source = TEST / (name + suffix)
            if source.exists():  # the route figure needs at least one scorable mission
                shutil.copyfile(source, ROOT / "report/figures" / source.name)
                print(f"copied report/figures/{source.name}")
            else:
                print(f"{source.relative_to(ROOT)} does not exist: nothing copied")


if __name__ == "__main__":
    main()
