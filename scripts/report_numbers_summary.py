"""Write the short summary tables and sentences of section 10.

    python scripts/report_numbers_summary.py

The long per-seed tables of section 10 go to report/appendix_tables.md. This
script puts the headline numbers back into the PDF in a few compact tables
(10.A to 10.E). It fills the blocks between
    <!-- BEGIN SUMMARY name -->  and  <!-- END SUMMARY name -->
in report/sections/10_results.md. It reads only saved files in results/test/ and
computes no new score: it selects values, counts rows and formats them. Do not
edit text between the markers by hand.

The markers are called SUMMARY, not NUMBERS, because the NUMBERS blocks of that
file belong to the frozen script scripts/report_numbers_test.py.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from report_numbers import md_table as plain_table, require  # noqa: E402

TEST = ROOT / "results/test"
SECTION = ROOT / "report/sections/10_results.md"

MAIN = ["simple_reference", "classical_control", "proposed"]
PLANNERS = MAIN + ["beside_route_b", "beside_random_final_shots",
                   "beside_random_total_shots"]
NAMES = {
    "simple_reference": "Distance planner (exact)",
    "classical_control": "Exact control, predicted costs",
    "proposed": "**QAOA, route A (proposed)**",
    "beside_route_b": "QAOA, route B",
    "beside_random_final_shots": "Random, final-run shots",
    "beside_random_total_shots": "Random, all shots",
}
REFERENCES = ["primary", "median_band", "median_all_moving"]
RULES = ["primary", "ours_infeasible_r0", "ours_correct_no_route_r1"]
TERRAINS = ["ALL", "ASPHALT", "FLOORING", "ICE", "SANDY_LOAM", "SNOW"]
MODELS = ["mean", "distance", "forest_td"]
SCENARIOS = "Constructed scenarios, not real geographic paths."


# a cell that reads as a number: 12, 0.5 ± 0.1, 6 of 6, 12 to 13, not defined
NUMERIC = re.compile(r"^(-?\d[\d.]*( (±|of|to) -?\d[\d.]*)?|not defined)$")


def md_table(header: list[str], rows: list[list]) -> str:
    """Numbers aligned to the right, columns that hold words to the left."""
    lines = plain_table(header, rows).split("\n")
    marks = ["---:" if i and all(NUMERIC.match(str(row[i])) for row in rows) else "---"
             for i in range(len(header))]
    lines[1] = "|" + "|".join(marks) + "|"  # line 1 sets the alignment of each column
    return "\n".join(lines)


def read(name: str) -> pd.DataFrame:
    # dtype=str keeps the seed column ("11", "deterministic") as text
    return pd.read_csv(TEST / f"{name}.csv", dtype={"seed": str})


def one(table: pd.DataFrame) -> pd.Series:
    """The single row of a selection. Stops if there is none or more than one."""
    require(len(table) == 1, f"expected one row, found {len(table)}")
    return table.iloc[0]


def caption(number: str, words: str) -> str:
    return f"\n\nTable {number}. {words}"


def plus_minus(mean: float, std: float, digits: int) -> str:
    return f"{mean:.{digits}f} ± {std:.{digits}f}"


def runs() -> list[dict]:
    files = sorted((TEST / "runs").glob("*/summary.json"))
    require(bool(files), "no QAOA run summaries in results/test/runs")
    out = []
    for file in files:
        run = json.loads(file.read_text())
        run["timing"] = json.loads(file.with_name("timing.json").read_text())
        out.append(run)
    return out


# ------------------------------------------------------------------ the numbers
def feasible_counts() -> dict:
    """Missions with a route within the budget: under predicted costs and per reference."""
    missions = read("missions")
    out = {ref: int((missions[missions["reference"] == ref]["mission_status"]
                     == "reference_feasible").sum()) for ref in REFERENCES}
    out["total"] = missions["mission"].nunique()
    feasible = read("planner_feasible")["mission"].nunique()
    require(feasible + read("planner_infeasible")["mission"].nunique() == out["total"],
            "feasible and infeasible missions do not add up")
    out["predicted"] = feasible
    return out


def planner_counts() -> dict:
    """Per planner: what it did on missions with and without a route (predicted costs)."""
    feasible, infeasible = read("planner_feasible"), read("planner_infeasible")
    out = {}
    for name in PLANNERS[1:]:  # the distance planner does not use predicted costs
        yes_ = feasible[feasible["configuration"] == name]
        no = infeasible[infeasible["configuration"] == name]
        out[name] = {
            "feasible_runs": len(yes_),
            "returned": int((yes_["status"] == "route").sum()),
            "optimum": int((yes_["optimum"] == True).sum()),  # noqa: E712
            "infeasible_runs": len(no),
            "correct": int((no["correct"] == True).sum()),  # noqa: E712
        }
    return out


# ------------------------------------------------------------------ blocks
def headline() -> str:
    count, planners = feasible_counts(), planner_counts()
    errors = read("prediction_errors_summary")
    mae = {m: one(errors[(errors["model"] == m) & (errors["subset"] == "moving")
                         & (errors["terrain"] == "ALL")])["MAE_mean"] for m in MODELS}
    scores = read("score_R")
    main_primary = scores[(scores["reference"] == "primary") & (scores["rule"] == "primary")
                          & scores["configuration"].isin(MAIN)
                          & (scores["seed"] != "mean over seeds")]
    require((main_primary["R"] == 0).all() and main_primary["M"].nunique() == 1,
            "the primary score is no longer 0 for every main planner: rewrite the text")
    require((read("savings")["matched"] == False).all(),  # noqa: E712
            "a savings pair exists: rewrite the text")
    qaoa, rand = planners["proposed"], planners["beside_random_total_shots"]
    final = planners["beside_random_final_shots"]
    return "\n".join([
        f"- **Prediction.** On moving test segments the mean absolute error (MAE) of "
        f"`forest_td` is {mae['forest_td']:.2f} A·s, against {mae['mean']:.2f} for the "
        f"training mean and {mae['distance']:.2f} for the distance model (Table 10.D).",
        f"- **Feasibility.** A route within the budget exists on {count['predicted']} of "
        f"{count['total']} missions under predicted costs and on {count['primary']} under the "
        f"primary reference ({count['median_band']} under `median_band`, "
        f"{count['median_all_moving']} under `median_all_moving`).",
        f"- **QAOA against the exact answer.** On the {count['predicted']} missions with a "
        f"route under predicted costs, QAOA returned the cheapest one in {qaoa['optimum']} of "
        f"{qaoa['feasible_runs']} runs. Uniform random strings with the same total number of "
        f"shots did so in {rand['optimum']} of {rand['feasible_runs']}, and with the "
        f"final-run shots only in {final['optimum']} of {final['feasible_runs']}. **No "
        f"quantum advantage is shown.**",
        f"- **Score R (primary).** 0.0 for the distance planner, the exact control and every "
        f"QAOA seed, over the M = {int(main_primary['M'].iloc[0])} mission where a reference "
        f"optimum exists.",
        "- **Savings.** Not defined: no mission has two valid routes to compare (n = 0).",
    ])


def exhaustive() -> str:
    check = json.loads((TEST / "exhaustive_check_predicted.json").read_text())
    missions = check["missions"]
    valid = sum(bool(m["qubo_minimum_is_valid"]) for m in missions)
    require(check["all_missions_pass"], "not every mission passes: rewrite the text")
    return (f"For each of the {len(missions)} missions every bit string was tried with the "
            f"predicted costs, without any quantum circuit. All {len(missions)} "
            f"missions pass: on {valid} the lowest value of $H$ is a valid route, and on the "
            f"other {len(missions) - valid} no route is within the budget, where $H$ (which "
            f"has no budget term) is lowest on a route that is over budget.")


def routes() -> str:
    table = read("violations")
    table = table[(table["reference"] == "primary") & table["configuration"].isin(MAIN)]
    require((table["valid_under_reference"] == 0).all(),
            "a main planner has a valid route under the primary reference: rewrite the text")
    require((table["returned"] == table["violation_over_budget_reference"]).all(),
            "a returned route breaks something else than the reference budget")
    parts = []
    for name in MAIN:
        own = table[table["configuration"] == name]
        values = sorted(set(own["returned"]))
        require(len(values) == 1, f"{name} returns a different number of routes per seed")
        seeds = "" if name != "proposed" else f" with each of the {len(own)} seeds"
        plain = NAMES[name].replace("*", "")
        parts.append(f"{plain}: {int(values[0])} of {int(own['missions'].iloc[0])} "
                     f"missions{seeds}")
    return ("Missions for which a route was returned. " + "; ".join(parts) + ". Under the "
            "primary reference **none of these routes is valid**: each one is over budget "
            "under reference costs. Nothing was repaired.")


def score() -> str:
    table = read("score_R")
    rows = []
    for reference in REFERENCES:
        for name in PLANNERS:
            own = table[(table["reference"] == reference) & (table["configuration"] == name)]
            cells = []
            for rule in RULES:
                these = own[own["rule"] == rule]
                if name in MAIN[:2]:  # exact planners: one run, no seed
                    row = one(these[these["seed"] == "deterministic"])
                    cells.append(f"{row['R']:.1f}")
                else:
                    row = one(these[these["seed"] == "mean over seeds"])
                    cells.append(plus_minus(row["R"], row["std"], 1))
            rows.append([f"`{reference}`", NAMES[name], *cells])
    sizes = {}  # M of each (reference, rule), from the single-seed rows
    for (reference, rule), own in table.dropna(subset=["M"]).groupby(["reference", "rule"]):
        require(own["M"].nunique() == 1, "M differs between planners")
        sizes[reference, rule] = int(own["M"].iloc[0])
    listed = ", ".join(f"{sizes[ref, 'primary']} for `{ref}`" for ref in REFERENCES)
    all_m = {sizes[ref, rule] for ref in REFERENCES for rule in RULES[1:]}
    require(len(all_m) == 1, "M of the ours_ rules differs between references")
    return md_table(["Reference", "Planner", *[f"R, `{r}`" for r in RULES]], rows) + caption(
        "10.A", f"Score R, formula (3), 0 to 100. Seeded planners: mean ± sample std over "
        f"seeds 11, 23, 37. `primary` counts the missions where a reference optimum exists "
        f"(M = {listed}); the two `ours_` rules are our own sensitivities over M = "
        f"{all_m.pop()}. `ours_correct_no_route_r1` gives r = 1 for returning nothing on an "
        f"infeasible mission, so it rewards silence. {SCENARIOS}")


def savings() -> str:
    table = read("savings")
    require((table["matched"] == False).all(), "a savings pair exists")  # noqa: E712
    pairs = table[["first", "second"]].drop_duplicates()
    listed = " and ".join(f"`{r.first}` to `{r.second}`" for r in pairs.itertuples())
    return (f"**Matched missions: n = 0** for both pairs ({listed}), for every seed and all "
            f"three reference variants. A mission counts only if both routes are returned and "
            f"valid under reference, and no mission met this. Savings are therefore **not "
            f"defined**, which is not the same as zero. Sign convention: positive would mean "
            f"that the compared route is cheaper than the distance planner's route.")


def gap() -> str:
    table = read("optimality_gap_summary")
    rows = []
    for reference, label in [("none (predicted costs)", "predicted costs")] + [
            (r, f"reference `{r}`") for r in REFERENCES]:
        own = table[table["reference"] == reference]
        seeds = own[own["seed"] != "mean over seeds"]
        require(seeds["matched"].nunique() == 1, "matched count differs between seeds")
        mean = one(own[own["seed"] == "mean over seeds"])
        value = mean.get("mean_gap_percent_positive_means_QAOA_dearer")
        value = ("not defined" if pd.isna(value)
                 else plus_minus(value, mean["std"], 2))
        rows.append([label, int(seeds["matched"].iloc[0]), int(seeds["missions"].iloc[0]),
                     value])
    return md_table(["Routes priced with", "Matched missions per seed", "Missions",
                     "Gap %, mean ± std over seeds"], rows) + caption(
        "10.B", "Optimality gap from the exact classical control to QAOA route A on identical "
        "predicted costs. This is NOT a saving. Sign: positive = QAOA dearer. Under a "
        "reference, a mission is matched only if both routes are valid under it.")


def versus_random() -> str:
    rows = []
    for name, own in planner_counts().items():
        rows.append([NAMES[name], f"{own['returned']} of {own['feasible_runs']}",
                     f"{own['optimum']} of {own['feasible_runs']}",
                     f"{own['correct']} of {own['infeasible_runs']}"])
    count = feasible_counts()
    names = set(read("planner_feasible")["mission"])
    own = [r for r in runs() if r["scenario"] in names]
    valid = sum(r["samples"]["valid_shots"] for r in own)
    drawn = sum(r["samples"]["shots"] for r in own)
    require(len(own) == 3 * count["predicted"], "expected three seeds per mission")
    return md_table(
        ["Planner (predicted costs)",
         f"{count['predicted']} missions with a route: route returned",
         "cheapest route returned",
         f"{count['total'] - count['predicted']} missions without: correctly none"], rows
    ) + caption(
        "10.C", f"Planner behaviour under predicted costs, counted in runs (one per mission, "
        f"and per seed where the planner has seeds). A correct 'no route' is automatic: the "
        f"decoder never accepts a route over budget, so random strings get it too. In the QAOA "
        f"runs on the missions with a route, {valid} of {drawn} final shots were valid. "
        f"{SCENARIOS}")


def errors() -> str:
    table = read("prediction_errors_summary")
    require((table[table["model"] != "forest_td"][["MAE_std", "RMSE_std"]] == 0).all().all(),
            "a baseline differs between seeds")
    rows = []
    for subset in ("all", "moving"):
        for terrain in TERRAINS:
            here = table[(table["subset"] == subset) & (table["terrain"] == terrain)]
            cells = {m: one(here[here["model"] == m]) for m in MODELS}
            forest = cells["forest_td"]
            rows.append([
                subset, "all terrains" if terrain == "ALL" else terrain, int(forest["n"]),
                f"{cells['mean']['MAE_mean']:.2f}", f"{cells['distance']['MAE_mean']:.2f}",
                plus_minus(forest["MAE_mean"], forest["MAE_std"], 2),
                f"{cells['mean']['RMSE_mean']:.2f}", f"{cells['distance']['RMSE_mean']:.2f}",
                plus_minus(forest["RMSE_mean"], forest["RMSE_std"], 2)])
    return md_table(["Segments", "Terrain", "n", "MAE mean", "MAE distance", "MAE forest_td",
                     "RMSE mean", "RMSE distance", "RMSE forest_td"], rows) + caption(
        "10.D", "Errors on TEST segments in presumed A·s per 10 s segment. `all` is the "
        "official set, `moving` is shown beside it. `forest_td`: mean ± sample std over seeds "
        "11, 23, 37; the two baselines do not depend on the seed.")


def circuit() -> str:
    own = runs()
    column = lambda key: [r["resources"][key] for r in own]
    span = lambda values: (f"{min(values)}" if min(values) == max(values)
                           else f"{min(values)} to {max(values)}")
    seconds = pd.Series([r["timing"]["planning_end_to_end_s"] for r in own])
    times = read("planning_times")
    exact = times[times["configuration"] == "classical_control"]["planning_s"]
    machine = own[0]["timing"]["machine"]
    shots = [r["resources"]["circuit_executions"] * r["resources"]["shots_per_execution"]
             for r in own]
    rows = [
        ["QAOA runs (9 missions x 3 seeds)" if len(own) == 27 else "QAOA runs", len(own)],
        ["Qubits", span(column("qubits"))],
        ["QAOA repetitions", span(column("reps"))],
        ["Transpiled circuit depth", span(column("depth"))],
        ["Two-qubit gates", span(column("two_qubit_gates"))],
        ["Optimizer evaluations per run", span(column("optimizer_evaluations"))],
        ["Shots per circuit execution", span(column("shots_per_execution"))],
        ["Shots per run, all executions", span(shots)],
        ["QAOA run time s: mean; range; total",
         f"{seconds.mean():.1f}; {seconds.min():.1f} to {seconds.max():.1f}; "
         f"{seconds.sum():.0f}"],
        ["Exact classical planning time s: mean", f"{exact.mean():.2g}"],
    ]
    return md_table(["Quantity", "Value"], rows) + caption(
        "10.E", f"Circuit cost and time of the test runs, noiseless statevector simulation "
        f"(Qiskit StatevectorSampler), on {machine['cpu']} with {machine['memory_total_GB']} "
        f"GB memory. Times differ between runs. Per mission: Table 7.3; per run: Table 10.18.")


def sandy() -> str:
    rates = read("reference_rates")
    rate = one(rates[(rates["reference"] == "primary") & (rates["terrain"] == "SANDY_LOAM")])
    missions = read("missions")
    missions = missions[missions["reference"] == "primary"]
    uses = int(missions["weak_terrains"].fillna("").str.contains("SANDY_LOAM").sum())
    judged = read("judged_routes")
    judged = judged[judged["reference"] == "primary"]
    returned = judged[judged["node_sequence"].notna()]
    on_route = returned["weak_terrains_on_route"].fillna("").str.contains("SANDY_LOAM")
    optimum = judged[(judged["mission_status"] == "reference_feasible")]
    require(bool(len(optimum)), "no reference-feasible mission")
    return (f"The primary sandy loam reference rate rests on **{int(rate['segments'])} test "
            f"segment from {int(rate['recordings'])} recording** and is flagged WEAK. It enters "
            f"the status of {uses} of {len(missions)} missions (they have a sandy loam edge "
            f"that may be used), and {int(on_route.sum())} of {len(returned)} returned routes "
            f"(all planners and seeds) use a sandy loam edge. No reference optimum uses one. "
            f"Both sensitivities use the same single segment, so they do not check it.")


BLOCKS = {"headline": headline, "exhaustive": exhaustive, "routes": routes, "score": score,
          "savings": savings, "gap": gap, "versus_random": versus_random, "errors": errors,
          "circuit": circuit, "sandy": sandy}


def no_optimum_uses_sandy() -> None:
    """The sentence in sandy() says so; check it against the list in the section file."""
    text = SECTION.read_text()
    require("- Reference optimum uses a sandy loam edge, 0: none." in text,
            "a reference optimum uses sandy loam: rewrite the text")


def main() -> None:
    no_optimum_uses_sandy()
    content = SECTION.read_text()
    for name, make in BLOCKS.items():
        begin, end = f"<!-- BEGIN SUMMARY {name} -->", f"<!-- END SUMMARY {name} -->"
        require(content.count(begin) == 1 and content.count(end) == 1,
                f"{SECTION.name} needs exactly one pair of markers for {name}")
        head, rest = content.split(begin)
        _, tail = rest.split(end)
        content = f"{head}{begin}\n{make()}\n{end}{tail}"
    SECTION.write_text(content)
    print(f"Wrote {len(BLOCKS)} summary blocks into {SECTION.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
