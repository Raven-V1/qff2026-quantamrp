"""Write every result number of report section 5 (predictive model) into the text.

Run from the repo root (with the venv active), after pipeline steps 7 to 9:
    python scripts/report_numbers_predictor.py

Reads only files of this repo (results of steps 7 to 9, the configs, and the
training and validation rows of the segment table) and fills the blocks between
    <!-- BEGIN NUMBERS name -->  and  <!-- END NUMBERS name -->
in report/sections/05_predictive_model.md. Do not edit text between the markers
by hand: change this script and rerun it. If `git diff` shows no change after a
run, the report matches the results.

No test segment and no test mission is read.
"""

import json
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from report_numbers import md_table, replace_block, require  # noqa: E402
from qff.routes import NO_FEASIBLE_ROUTE  # noqa: E402
from qff.scenarios import TERRAINS  # noqa: E402
from qff.splits import load_dev_segments  # noqa: E402

SECTION = ROOT / "report/sections/05_predictive_model.md"
DEV = ROOT / "results/dev"
NAMES = {"ASPHALT": "asphalt", "FLOORING": "flooring", "ICE": "ice",
         "SANDY_LOAM": "sandy loam", "SNOW": "snow"}


def read_yaml(path: str) -> dict:
    return yaml.safe_load((ROOT / path).read_text())


def listed(words: list[str]) -> str:
    """['a', 'b', 'c'] -> 'a, b and c'."""
    if not words:
        return "none"
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def pm(mean: float, std: float) -> str:
    return f"{mean:.2f} ± {0 if pd.isna(std) else std:.2f}"


def bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def load() -> dict:
    d = {"selection": read_yaml("configs/predictor_selection.yaml"),
         "predictor": read_yaml("configs/predictor.yaml"),
         "grids": read_yaml("configs/grids.yaml"),
         "data": read_yaml("configs/data.yaml"),
         "seeds": read_yaml("configs/seeds.yaml")["seeds"],
         "seg": load_dev_segments(DEV / "segments.csv"),
         "exhaustive": json.loads(
             (DEV / "frozen_validation/exhaustive_check_predicted.json").read_text())}
    for name in ("predictor_val", "predictor_summary", "predictor_edge_rates",
                 "predictor_distance_range", "predictor_diagnostics",
                 "predictor_distance_sensitivity", "predictor_signed_error",
                 "predicted_routes_validation", "cost_sensitivity_validation",
                 "interim_cost_per_m"):
        d[name] = pd.read_csv(DEV / f"{name}.csv")
    d["order"] = [c["name"] for c in d["selection"]["candidates"]]
    d["models"] = d["order"] + d["selection"]["reference_only"]["models"]
    summary = d["predictor_summary"].set_index("model")
    d["summary"] = summary
    chosen = d["predictor"]["model"]
    require(list(summary.index[summary["chosen"]]) == [chosen],
            "the frozen model is not the one the rule picked")
    require(all(abs(d["predictor"]["rate_As_per_m"][t] - summary.loc[chosen, f"rate_{t}"]) < 2e-6
                for t in TERRAINS), "frozen rates differ from the selection results")
    require(d["exhaustive"]["cost_label"] == "predicted", "wrong exhaustive check file")
    return d


def label(model: str, d: dict) -> str:
    """`forest_td`, or `forest` (measured) for a reference model."""
    return f"`{model}`" if model in d["order"] else f"`{model}` (measured inputs)"


# ---------------------------------------------------------------- blocks
def conversion(d: dict) -> str:
    v, T = d["predictor"]["planned_speed_mps"], d["predictor"]["window_s"]
    return (f"Here $v = {v}$ m/s and $T = {T:g}$ s, so the model is asked about "
            f"$vT = {v * T:g}$ m.")


def candidates(d: dict) -> str:
    rows = [[f"`{c['name']}`", ", ".join(c["inputs"]) or "none", c["rule"]]
            for c in d["selection"]["candidates"]]
    lines = ["| Model | Inputs | Structure |", "|---|---|---|"]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])


def training(d: dict) -> str:
    seg = d["seg"]
    rows = []
    for terrain in (*TERRAINS, "All"):
        own = seg if terrain == "All" else seg[seg["terrain"] == terrain]
        cells = [terrain]
        for split in ("train", "val"):
            part = own[own["split"] == split]
            cells += [len(part), int(part["moving"].sum()),
                      part.loc[part["moving"], "recording_id"].nunique()]
        rows.append(cells)
    return md_table(["Terrain", "Training: all", "Training: moving", "Training: recordings (moving)",
                     "Validation: all", "Validation: moving",
                     "Validation: recordings (moving)"], rows)


def settings(d: dict) -> str:
    forest = next(c for c in d["selection"]["candidates"] if c["name"] == "forest_td")["settings"]
    return (f"**Hyperparameters.** `forest_td`: {forest['n_estimators']} trees, at least "
            f"{forest['min_samples_leaf']} training rows per leaf, other scikit-learn settings at "
            f"their defaults. It is fitted once for each official seed "
            f"({', '.join(map(str, d['seeds']))}).")


def rule(d: dict) -> str:
    choice = d["selection"]["choice"]
    percent = f"{100 * choice['tolerance']:g} %"
    return "\n".join([
        "1. **Eligibility:** the predicted rate (Equation 5.1) must be above 0 for all five "
        "terrains, for every seed. Nothing is clipped.",
        "2. **Primary score:** MAE on moving validation segments, averaged over the seeds.",
        "3. **Best:** the lowest primary score among the eligible candidates.",
        f"4. **Choice:** among eligible candidates within {percent} of the best "
        "(inclusive, not rounded), take the one listed first in Table 5.2, that is, the "
        "simplest."])


def already_seen(d: dict) -> str:
    return bullets(d["selection"]["already_seen"])


def scores(d: dict) -> str:
    table, summary = d["predictor_val"], d["summary"]
    overall = table[table["terrain"] == "ALL"]
    rows = []
    for model in d["models"]:
        cells = [label(model, d)]
        for subset in ("moving", "all"):
            own = overall[(overall["model"] == model) & (overall["subset"] == subset)]
            cells += [int(own["n"].iloc[0]), pm(own["MAE"].mean(), own["MAE"].std()),
                      pm(own["RMSE"].mean(), own["RMSE"].std())]
        eligible = "yes" if summary.loc[model, "eligible"] else "no (reference)"
        rows.append(cells + [eligible])
    return md_table(["Model", "Moving: n", "Moving: MAE", "Moving: RMSE", "All: n", "All: MAE",
                     "All: RMSE", "Eligible"], rows)


def outcome(d: dict) -> str:
    summary, tolerance = d["summary"], d["selection"]["choice"]["tolerance"]
    allowed = summary[summary["eligible"]]["primary_MAE_mean"].sort_values()
    best, second = allowed.index[0], allowed.index[1]
    within = [m for m in d["order"] if summary.loc[m, "within_tolerance"]]
    chosen = d["predictor"]["model"]
    reference = summary.loc["forest", "primary_MAE_mean"]
    return (f"**Outcome.** The lowest eligible primary score is {allowed[best]:.2f} A·s "
            f"(`{best}`), so the limit is {(1 + tolerance) * allowed[best]:.2f} A·s. Within the "
            f"limit: {listed([f'`{m}`' for m in within])}. The next best candidate, `{second}`, "
            f"scores {allowed[second]:.2f} A·s, "
            f"{100 * (allowed[second] / allowed[best] - 1):.0f} % higher. **The rule picks "
            f"`{chosen}`.** The reference forest with measured inputs scores {reference:.2f} A·s "
            f"on the same segments, against {summary.loc[chosen, 'primary_MAE_mean']:.2f} A·s "
            f"for `{chosen}`; it cannot be used for planning.")


def by_terrain(d: dict, subset: str, metric: str) -> str:
    table = d["predictor_val"]
    table = table[table["subset"] == subset]
    columns = ["ALL", *TERRAINS]
    first = table[(table["model"] == d["models"][0]) & (table["seed"] == d["seeds"][0])]
    n = first.set_index("terrain")["n"]
    rows = [["n"] + [int(n[t]) for t in columns]]
    means = table.groupby(["model", "terrain"])[metric].mean()  # mean over seeds
    rows += [[label(m, d)] + [f"{means[(m, t)]:.2f}" for t in columns] for m in d["models"]]
    return md_table(["Model", "All terrains", *TERRAINS], rows)


def rates(d: dict) -> str:
    summary = d["summary"]
    interim = d["interim_cost_per_m"].set_index("terrain")["charge_per_m_As"]
    rows = [["interim rule (moving training median)"] + [f"{interim[t]:.2f}" for t in TERRAINS]
            + [order_text(interim.to_dict())]]
    for model in d["order"]:
        own = {t: summary.loc[model, f"rate_{t}"] for t in TERRAINS}
        rows.append([f"`{model}`"] + [f"{own[t]:.2f}" for t in TERRAINS] + [order_text(own)])
    return md_table(["Rates", *TERRAINS, "Cheapest to dearest"], rows)


def order_text(rates_by_terrain: dict) -> str:
    if max(rates_by_terrain.values()) - min(rates_by_terrain.values()) < 1e-9:
        return "all equal"
    return ", ".join(NAMES[t] for t in sorted(TERRAINS, key=rates_by_terrain.get))


def frozen(d: dict) -> str:
    p = d["predictor"]
    interim = d["interim_cost_per_m"].set_index("terrain")["charge_per_m_As"]
    rows = [[t] + [f"{p['per_seed_rate_As_per_m'][s][t]:.3f}" for s in p["seeds"]]
            + [f"{p['rate_As_per_m'][t]:.6f}", f"{p['rate_std_As_per_m'][t]:.3f}",
               f"{interim[t]:.3f}"] for t in TERRAINS]
    return md_table(["Terrain", *[f"Seed {s}" for s in p["seeds"]], "Mean (frozen)", "Std",
                     "Interim"], rows)


def extrapolation(d: dict) -> str:
    ranges = d["predictor_distance_range"]
    rows = [[r.terrain, r.moving_train_segments, f"{r.p5_m:.2f}", f"{r.p50_m:.2f}",
             f"{r.p95_m:.2f}", f"{r.planning_distance_m:g}",
             f"{100 * r.share_of_training_below_planning_distance:.0f}",
             "**yes**" if r.extrapolation else "no"] for r in ranges.itertuples()]
    return md_table(["Terrain", "Segments", "5th", "50th", "95th", "Planning distance",
                     "Training below it (%)", "Outside"], rows)


def diagnostics(d: dict) -> str:
    table = d["predictor_diagnostics"]
    low, high = table["near_from_m"].iloc[0], table["near_to_m"].iloc[0]
    rows = [[r.terrain, r.moving_train_segments, r.moving_train_recordings, r.near_segments,
             r.near_recordings, f"{r.max_distance_m:.2f}",
             f"{r.correlation_distance_charge:+.2f}"] for r in table.itertuples()]
    return md_table(["Terrain", "Segments", "Recordings", f"Segments at {low:g} to {high:g} m",
                     "Recordings behind those", "Longest distance (m)",
                     "Correlation distance, charge"], rows)


def distance_sensitivity(d: dict) -> str:
    table = d["predictor_distance_sensitivity"]
    wide = table.pivot(index="terrain", columns="distance_m", values="rate_As_per_m")
    rows = [[t] + [f"{wide.loc[t, x]:.1f}" for x in wide.columns] for t in TERRAINS]
    speeds = table.drop_duplicates("distance_m").set_index("distance_m")["speed_mps"]
    head = ["Terrain"] + [f"{x:g} m ({speeds[x]:g} m/s)" for x in wide.columns]
    return md_table(head, rows)


def weaknesses(d: dict) -> str:
    diag = d["predictor_diagnostics"].set_index("terrain")
    ranges = d["predictor_distance_range"].set_index("terrain")
    asked = ranges["planning_distance_m"].iloc[0]
    low, high = diag["near_from_m"].iloc[0], diag["near_to_m"].iloc[0]
    items = []
    for t in TERRAINS:
        if diag.loc[t, "max_distance_m"] < asked:
            items.append(
                f"**{NAMES[t].capitalize()} is beyond the data.** No moving training segment "
                f"reaches {asked:g} m (the longest is {diag.loc[t, 'max_distance_m']:.2f} m). A "
                "forest does not continue a trend past its data: it repeats what it learned at "
                "the edge.")
    for t in TERRAINS:
        if diag.loc[t, "near_recordings"] == 1:
            items.append(
                f"**{NAMES[t].capitalize()} near {asked:g} m comes from a single recording** "
                f"({diag.loc[t, 'near_segments']} segments between {low:g} and {high:g} m). The "
                "percentile check of Table 5.11 does not show this.")
    sens = d["predictor_distance_sensitivity"].set_index(["distance_m", "terrain"])["rate_As_per_m"]
    distances = sorted({x for x, _ in sens.index})
    steps = [(abs(sens[(b, t)] - sens[(a, t)]), t, a, b)
             for a, b in zip(distances, distances[1:]) if b - a < 0.11 for t in TERRAINS]
    _, t, a, b = max(steps)
    items.append(
        f"**The rates jump.** Moving the planning distance from {a:g} to {b:g} m changes the "
        f"{NAMES[t]} rate from {sens[(a, t)]:.1f} to {sens[(b, t)]:.1f} A·s per metre. A forest "
        "predicts in steps.")
    falling = [t for t in TERRAINS if diag.loc[t, "correlation_distance_charge"] < -0.8]
    if falling:
        items.append(
            f"**Charge falls as distance rises** on {listed([NAMES[t] for t in falling])} (correlation "
            + listed([f"{diag.loc[t, 'correlation_distance_charge']:+.2f}" for t in falling])
            + "). So covering less ground in a window does not mean using less charge.")
    val = d["predictor_val"]
    means = val[val["subset"] == "moving"].groupby(["model", "terrain"])["MAE"].mean()
    n = val[(val["subset"] == "moving") & (val["model"] == "forest_td")
            & (val["seed"] == d["seeds"][0])].set_index("terrain")["n"]
    better = [t for t in TERRAINS if means[("terrain_mean", t)] < means[("forest_td", t)]]
    if better:
        items.append(
            "**The simpler `terrain_mean` has a lower moving MAE than `forest_td` on "
            + listed([f"{NAMES[t]} ({means[('terrain_mean', t)]:.2f} against "
                      f"{means[('forest_td', t)]:.2f} A·s, n = {n[t]})" for t in better])
            + ".** These groups are small.")
    return bullets(items)


def budget_rule(d: dict) -> str:
    g = d["grids"]
    return (f"The generator set the usable budget (allowance minus reserve) to about "
            f"{g['budget_factor']:g} times the cost of the cheapest route under interim costs, "
            f"rounded up, with a reserve of {100 * g['reserve_share']:g} % of the allowance. It "
            f"kept a mission only with at least {g['min_valid_routes']} valid routes under those "
            f"costs.")


def short(mission: str) -> str:
    return mission.rsplit("_", 1)[1]  # grid3x3_s11_m0 -> m0


def missions(d: dict) -> str:
    routes = d["predicted_routes_validation"]
    yes = lambda flag: "yes" if flag else "no"
    rows = [[r.scenario, r.route, f"{r.usable_budget_As:g}", f"{r.predicted_cost_As:.1f}",
             yes(r.valid_predicted), f"{r.interim_cost_As:.1f}", yes(r.valid_interim)]
            for r in routes.itertuples()]
    return md_table(["Mission", "Route", "Usable budget", "Predicted cost",
                     "Valid (predicted)", "Interim cost", "Valid (interim)"], rows)


def feasibility(d: dict) -> str:
    routes = d["predicted_routes_validation"]
    count = routes.groupby("scenario")["valid_predicted"].sum()
    none = [short(m) for m in count.index if count[m] == 0]
    best = {label: routes[routes[f"cheapest_valid_{label}"]].set_index("scenario")["route"]
            for label in ("predicted", "interim")}
    changed = [short(m) for m in best["predicted"].index
               if best["predicted"][m] != best["interim"][m]]
    lines = [f"Under the frozen predictor, **{len(none)} of {len(count)} validation missions have "
             f"{NO_FEASIBLE_ROUTE}** ({listed(none)})."]
    for m in count.index:
        if count[m]:
            interim = best["interim"].get(m, NO_FEASIBLE_ROUTE)
            lines.append(f"{short(m)} has {count[m]} valid route(s); the cheapest is "
                         f"{best['predicted'][m]} (interim: {interim}).")
    lines.append(f"Among missions that stay feasible, the cheapest route changes on "
                 f"{listed(changed)}.")
    return " ".join(lines)


def interim(d: dict) -> str:
    frozen_rates = d["predictor"]["rate_As_per_m"]
    old = d["interim_cost_per_m"].set_index("terrain")["charge_per_m_As"]
    ratio = {t: old[t] / frozen_rates[t] for t in TERRAINS}
    lower = [f"{NAMES[t]} ({100 * (1 - ratio[t]):.0f} % lower)" for t in TERRAINS if ratio[t] < 1]
    higher = [f"{NAMES[t]} ({100 * (ratio[t] - 1):.0f} % higher)" for t in TERRAINS if ratio[t] > 1]
    errors = d["predictor_signed_error"].set_index(["model", "terrain"])
    total = errors.loc[("terrain_rate", "ALL"), "predicted_total_over_measured_total"]
    score = d["summary"].loc["terrain_rate", "primary_MAE_mean"]
    worst = d["summary"].loc[d["order"], "primary_MAE_mean"].idxmax()
    text = (f"At the planning distance, the interim rates are below the frozen rates on "
            f"{listed(lower)} and above them on {listed(higher)}. The interim rule "
            f"(`terrain_rate`) had a primary score of {score:.2f} A·s"
            + (", the worst of all candidates" if worst == "terrain_rate" else "")
            + f". On moving validation segments as a whole it predicted "
            f"{100 * total:.0f} % of the measured total, so it priced too low overall, but not on "
            f"every terrain (Table 5.15). It assumes that charge grows in proportion to distance, "
            f"which these windows do not support.")
    columns = ["ALL", *TERRAINS]
    models = d["predictor_signed_error"]["model"].unique()
    rows = [["n"] + [int(errors.loc[(models[0], t), "n"]) for t in columns]]
    rows += [[f"`{m}`"] + [f"{errors.loc[(m, t), 'predicted_total_over_measured_total']:.2f}"
                          for t in columns] for m in models]
    return text + "\n\n" + md_table(["Model", "All terrains", *TERRAINS], rows)


def sensitivity(d: dict) -> str:
    table = d["cost_sensitivity_validation"]
    rows = [[r.scenario, r.rates, f"{r.usable_budget_As:g}", r.valid_routes,
             r.cheapest_valid_route, "-" if pd.isna(r.cost_As) else f"{r.cost_As:.1f}"]
            for r in table.itertuples()]
    body = md_table(["Mission", "Rates", "Usable budget", "Valid routes", "Cheapest valid route",
                     "Cost"], rows)
    others = table[table["rates"] != "interim"]
    agree = (others.groupby("scenario")[["valid_routes", "cheapest_valid_route"]]
             .nunique().max().max() == 1)
    names = listed([f"`{r.split()[0]}`" for r in others["rates"].unique()])
    verdict = ("agree" if agree else "do not all agree")
    return (f"{names} {verdict} on the number of valid routes and on the cheapest valid route of "
            f"every validation mission.\n\n{body}")


def exhaustive(d: dict) -> str:
    check = d["exhaustive"]
    rows = []
    for m in check["missions"]:
        feasible = bool(m["valid_routes"])
        breaks = "-" if feasible else ", ".join(v.replace("_", " ") for v in m["minimum_violations"])
        walks = " and ".join(x["walk"] for x in m["minima"])
        rows.append([m["mission"], f"{m['penalty_weight_A']:.1f}",
                     f"{m['valid_bit_strings']} of {m['bit_strings']}", walks,
                     "yes" if m["qubo_minimum_is_valid"] else "no", breaks,
                     "pass" if m["passes"] else "FAIL"])
    body = md_table(["Mission", "Penalty weight A", "Valid bit strings",
                     "Route(s) at the lowest H", "Valid", "Rules broken (infeasible mission)",
                     "Result"], rows)
    passed = sum(m["passes"] for m in check["missions"])
    return f"{passed} of {len(check['missions'])} validation missions pass.\n\n{body}"


def main() -> None:
    d = load()
    blocks = {
        "conversion": conversion, "candidates": candidates, "training": training,
        "settings": settings, "rule": rule, "already_seen": already_seen, "scores": scores,
        "outcome": outcome,
        "mae_moving": lambda d: by_terrain(d, "moving", "MAE"),
        "rmse_moving": lambda d: by_terrain(d, "moving", "RMSE"),
        "mae_all": lambda d: by_terrain(d, "all", "MAE"),
        "rmse_all": lambda d: by_terrain(d, "all", "RMSE"),
        "rates": rates, "frozen": frozen, "extrapolation": extrapolation,
        "diagnostics": diagnostics, "distance_sensitivity": distance_sensitivity,
        "weaknesses": weaknesses, "budget_rule": budget_rule, "missions": missions,
        "feasibility": feasibility, "interim": interim, "sensitivity": sensitivity,
        "exhaustive": exhaustive,
    }
    text = SECTION.read_text()
    for name, build in blocks.items():
        text = replace_block(text, name, build(d))
    SECTION.write_text(text)
    print(f"Wrote {len(blocks)} blocks into {SECTION.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
