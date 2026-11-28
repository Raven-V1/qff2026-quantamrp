"""The evaluator: judge routes and predictions as configs/evaluator.yaml says.

Our own design, documented (there is no common benchmark package), approved
before anything was scored. The route graphs are constructed scenarios, not real
geographic paths.

Words used here:
    planner cost     the cost a configuration planned with (predicted or distance)
    reference cost   our yardstick: charge per metre measured on segments that no
                     model was fitted or selected on, times edge length
    C_opt            the cheapest route under reference costs that obeys all rules
    configuration    simple_reference, classical_control or proposed (plus the
                     "beside" ones: QAOA route B and the random controls)

The guard: test missions and test segments are refused unless the caller passes
stage9=True (the --stage9 flag of the scripts).
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from qff.baselines import TARGET, errors
from qff.predictors import make_candidate
from qff.provenance import git_state
from qff.qubo import decode
from qff.routes import (TOLERANCE, best_route, route_cost, route_edges, route_length_m,
                        route_time_s)
from qff.scenarios import TERRAINS, Scenario
from qff.splits import SPLITS
from qff.sweep import mean_std

SIMPLE, CONTROL, PROPOSED = "simple_reference", "classical_control", "proposed"
DETERMINISTIC = "deterministic"      # the "seed" of a planner without randomness
OVER_SEEDS = "mean over seeds"

# status of a mission under one table of reference rates
FEASIBLE, INFEASIBLE = "reference_feasible", "reference_infeasible"
NOT_SCORABLE = "not_scorable"

OVER_BUDGET_REFERENCE = "over_budget_reference"
# label of the reference costs; the key is the value of the stage9 flag
REFERENCE_LABELS = {False: "reference_dev_validation", True: "reference_test"}


class Stage9Required(ValueError):
    """Someone asked for test data without the stage9 flag."""


def output_name(name: str, stage9: bool) -> str:
    """The file name of an output of the three evaluator scripts.

    A development output starts with its label (reference_dev_validation_...), so
    that no file made from validation data can pass for a test result. Stage 9
    files keep the plain name.
    """
    return name if stage9 else f"{REFERENCE_LABELS[False]}_{name}"


# ------------------------------------------------------------------ settings and guard
def load_config(path: str | Path) -> dict:
    """configs/evaluator.yaml. Refuses a definition that was not approved."""
    config = yaml.safe_load(Path(path).read_text())
    if config.get("status") != "APPROVED":
        raise ValueError(f"{path}: status is {config.get('status')!r}, not APPROVED")
    return config


def evaluation_split(stage9: bool) -> str:
    """Which segments give reference rates and errors: validation, or test in stage 9."""
    return "test" if stage9 else "val"


def load_segments(path: str | Path, split: str, stage9: bool = False) -> pd.DataFrame:
    """The rows of ONE split of the segment table. 'test' needs stage9=True."""
    if split not in SPLITS:
        raise ValueError(f"unknown split: {split}")
    if split == "test" and not stage9:
        raise Stage9Required("refused: test segments are read only with --stage9")
    seg = pd.read_csv(path)
    return seg[seg["split"] == split].reset_index(drop=True)


def check_missions(missions: list[str], split: dict, stage9: bool = False) -> None:
    """Every mission must be listed in configs/mission_split.yaml; test ones need stage9."""
    validation, test = set(split["validation"]), set(split["test"])
    if validation & test:
        raise ValueError(f"missions listed as validation AND test: {sorted(validation & test)}")
    if not missions:
        raise ValueError("no missions to run")
    unknown = [m for m in missions if m not in validation | test]
    if unknown:
        raise ValueError(f"not in the mission split: {', '.join(unknown)}")
    refused = [m for m in missions if m in test]
    if refused and not stage9:
        raise Stage9Required(f"refused: test missions need --stage9: {', '.join(refused)}")


def require_frozen(root: Path, committed: tuple[str, ...] = ()) -> None:
    """Stage 9 only: no uncommitted changes, and the listed files are in git.

    This enforces the order of the protocol: freeze the code, plan, COMMIT the
    routes, and only then look at test reference costs.
    """
    state = git_state(root)
    if state["commit"] is None or state["dirty"]:
        raise ValueError("stage 9 needs a clean git tree: commit or undo your changes first")
    for name in committed:
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", name], cwd=root,
                                 capture_output=True)
        if tracked.returncode != 0:
            raise ValueError(f"stage 9: {name} must be committed first")


def mission_path(root: Path, name: str) -> Path:
    """The scenario file of a mission name."""
    folder = root / "configs/scenarios"
    return folder / "grid" / f"{name}.yaml" if name.startswith("grid") else folder / f"{name}.yaml"


# ------------------------------------------------------------------ reference costs
def reference_rates(segments: pd.DataFrame, config: dict) -> pd.DataFrame:
    """One row per reference variant and terrain: how many segments, and the rate.

    `segments` must hold the rows of ONE split (see load_segments). A terrain
    with no segment gets no rate: nothing is borrowed from anywhere else.
    """
    rules = config["reference_cost"]
    low, high = rules["band_m"]
    weak_if = rules["weak_if"]
    moving = segments[segments["moving"]]
    rows = []
    for variant in rules["variants"]:
        if variant["segments"] == "band":
            chosen = moving[moving["distance_m"].between(low, high)]  # both ends included
        elif variant["segments"] == "all_moving":
            chosen = moving
        else:
            raise ValueError(f"unknown segment choice: {variant['segments']}")
        for terrain in TERRAINS:
            own = chosen[chosen["terrain"] == terrain]
            count, recordings = len(own), own["recording_id"].nunique()
            rate = None
            if count:
                if variant["statistic"] == "ratio_of_totals":
                    # all the charge divided by all the metres: long segments count more
                    rate = float(own[TARGET].sum() / own["distance_m"].sum())
                elif variant["statistic"] == "median":
                    # the middle value of the per-segment charge per metre
                    rate = float((own[TARGET] / own["distance_m"]).median())
                else:
                    raise ValueError(f"unknown statistic: {variant['statistic']}")
            weak = bool(count and (count < weak_if["segments_below"]
                                   or recordings < weak_if["recordings_below"]))
            rows.append({"reference": variant["name"], "terrain": terrain, "segments": count,
                         "recordings": recordings, "rate_As_per_m": rate,
                         "available": bool(count), "weak": weak})
    return pd.DataFrame(rows)


def rates_of(table: pd.DataFrame, variant: str) -> dict[str, float]:
    """{terrain: rate} of one variant, only for terrains that have a rate."""
    own = table[(table["reference"] == variant) & table["available"]]
    return {r.terrain: float(r.rate_As_per_m) for r in own.itertuples()}


def weak_terrains(table: pd.DataFrame, variant: str) -> set[str]:
    return set(table[(table["reference"] == variant) & table["weak"]]["terrain"])


def terrains_used(scenario: Scenario, route: list[str] | None = None) -> set[str]:
    """Terrains of a route's edges, or of every allowed edge of the mission."""
    if route is None:
        return {e.terrain for e in scenario.allowed_edges}
    return {scenario.edge(u, v).terrain for u, v in route_edges(route)}


def route_reference_cost(scenario: Scenario, route: list[str],
                         rates: dict[str, float]) -> float | None:
    """Sum of (reference rate x length) over the route; None if a rate is missing."""
    edges = [scenario.edge(u, v) for u, v in route_edges(route)]
    if any(e.terrain not in rates for e in edges):
        return None
    return float(sum(rates[e.terrain] * e.length_m for e in edges))


def mission_reference(scenario: Scenario, rates: dict[str, float]) -> dict:
    """Is the mission scorable, is any route feasible under reference, and what is C_opt?"""
    missing = sorted(terrains_used(scenario) - set(rates))
    result = {"mission_status": NOT_SCORABLE, "optimum_route": None, "optimum_cost_As": None,
              "missing_terrains": missing}
    if missing:  # without every rate we cannot know which route is cheapest
        return result
    cost = {e.key: rates[e.terrain] * e.length_m for e in scenario.allowed_edges}
    best = best_route(scenario, cost)  # same exact search and same rules as the planners
    if best is None:
        result["mission_status"] = INFEASIBLE
    else:
        result.update(mission_status=FEASIBLE, optimum_route=best,
                      optimum_cost_As=route_cost(best, cost))
    return result


# ------------------------------------------------------------------ judging one route
def judge_route(scenario: Scenario, route: list[str] | None,
                planner_cost: dict, rates: dict[str, float]) -> dict:
    """Check one returned route under the planner's costs and under reference costs.

    route=None means the planner returned no route. Nothing is ever repaired.
    valid_reference is None when the route has no reference cost.
    """
    if route is None:
        return {"returned": False, "predicted_cost_As": None, "reference_cost_As": None,
                "distance_m": None, "duration_s": None, "violations": [],
                "valid_planner": False, "valid_reference": False}
    edges = route_edges(route)
    # decode() is the planners' own rule checker; it lists every rule broken
    decoded = decode(scenario, set(edges), planner_cost)
    violations = list(decoded.violations)
    reference = route_reference_cost(scenario, route, rates)
    budget = scenario.mission.usable_budget_As
    over = reference is not None and reference > budget + TOLERANCE
    if over:
        violations.append(OVER_BUDGET_REFERENCE)
    # "over_budget" concerns the planner's costs only, so it does not decide
    # whether the route is valid under REFERENCE costs
    breaks_rules = bool(set(decoded.violations) - {"over_budget"})
    return {
        "returned": True,
        "predicted_cost_As": (route_cost(route, planner_cost)
                              if all(e in planner_cost for e in edges) else None),
        "reference_cost_As": reference,
        "distance_m": route_length_m(scenario, route),
        "duration_s": route_time_s(scenario, route),
        "violations": violations,
        "valid_planner": decoded.valid,
        "valid_reference": None if reference is None else not (breaks_rules or over),
    }


# ------------------------------------------------------------------ score R, formula (3)
def r_value(rule: str, mission_status: str, returned: bool, valid_reference: bool | None,
            optimum_cost: float | None, cost: float | None) -> float | None:
    """r(i) of one mission under one rule of the yaml; None = mission not counted in M."""
    if mission_status == NOT_SCORABLE:
        return None
    if mission_status == INFEASIBLE:  # C_opt does not exist, formula (3) is silent
        if rule == "primary":
            return None
        if rule == "ours_infeasible_r0":
            return 0.0
        if rule == "ours_correct_no_route_r1":
            return 0.0 if returned else 1.0
        raise ValueError(f"unknown rule: {rule}")
    # a missing or invalid route on a mission where C_opt exists scores 0
    return float(optimum_cost / cost) if returned and valid_reference else 0.0


def r_column(rule: str) -> str:
    return f"r_{rule}"


def add_r_values(judged: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Add one r(i) column per rule to the table of judged routes."""
    judged = judged.copy()
    for rule in (v["name"] for v in config["score_R"]["variants"]):
        judged[r_column(rule)] = [
            r_value(rule, r.mission_status, r.returned, r.valid_reference,
                    r.optimum_cost_As, r.reference_cost_As)
            for r in judged.itertuples()]
    return judged


def _with_seed_means(rows: list[dict], keys: list[str], value: str) -> list[dict]:
    """Append, for every group with several seeds, a row with their mean and std."""
    extra = []
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        if row["seed"] != DETERMINISTIC:
            groups.setdefault(tuple(row[k] for k in keys), []).append(row)
    for group in groups.values():
        average, std, count = mean_std([row[value] for row in group])
        extra.append({**{k: group[0][k] for k in keys}, "seed": OVER_SEEDS,
                      value: average, "std": std, "seeds_with_value": count})
    return rows + extra


def score_R(judged: pd.DataFrame, config: dict) -> pd.DataFrame:
    """R = (100 / M) x sum r(i), per reference variant, rule, configuration and seed.

    `judged` needs the columns made by add_r_values. If M is 0, R is empty.
    """
    rows = []
    rules = [v["name"] for v in config["score_R"]["variants"]]
    for (reference, configuration, seed), own in judged.groupby(
            ["reference", "configuration", "seed"], sort=False):
        status = own["mission_status"]
        for rule in rules:
            values = own[r_column(rule)].dropna()
            count = len(values)
            rows.append({"reference": reference, "rule": rule, "configuration": configuration,
                         "seed": seed, "R": 100 * values.sum() / count if count else None,
                         "M": count,
                         "missions": len(own),
                         "feasible": int((status == FEASIBLE).sum()),
                         "infeasible": int((status == INFEASIBLE).sum()),
                         "not_scorable": int((status == NOT_SCORABLE).sum())})
    return pd.DataFrame(_with_seed_means(rows, ["reference", "rule", "configuration"], "R"))


# ------------------------------------------------------------------ savings, formula (2)
def savings_percent(reference_method_cost: float, compared_cost: float) -> float:
    """Formula (2): positive means the compared route is cheaper."""
    return 100 * (reference_method_cost - compared_cost) / reference_method_cost


def gap_percent(exact_cost: float, qaoa_cost: float) -> float:
    """Optimality gap: positive means the QAOA route is DEARER than the exact one."""
    return 100 * (qaoa_cost - exact_cost) / exact_cost


# kind -> (which cost is compared, formula, does validity under reference count?)
KINDS = {
    "savings": ("reference_cost_As", savings_percent, True),
    "optimality_gap_reference": ("reference_cost_As", gap_percent, True),
    "optimality_gap_predicted": ("predicted_cost_As", gap_percent, False),
}


def compare(judged: pd.DataFrame, first: str, second: str, kind: str) -> list[dict]:
    """One row per mission and seed comparing configuration `second` with `first`.

    `judged` holds the routes of ONE reference variant. `first` is the reference
    method of formula (2) (or the exact control); it has no randomness. Every
    mission is listed; only matched ones get a value.
    """
    column, formula, needs_reference = KINDS[kind]
    base = {r.mission: r for r in judged[judged["configuration"] == first].itertuples()}
    rows = []
    for r in judged[judged["configuration"] == second].itertuples():
        a = base[r.mission]
        matched = bool(a.returned and r.returned)
        if matched and needs_reference:
            matched = (r.mission_status != NOT_SCORABLE
                       and a.valid_reference is True and r.valid_reference is True)
        cost_a, cost_b = getattr(a, column), getattr(r, column)
        matched = matched and cost_a > 0
        rows.append({"reference": r.reference if needs_reference else "none (predicted costs)",
                     "kind": kind, "first": first, "second": second, "seed": r.seed,
                     "mission": r.mission, "mission_status": r.mission_status,
                     "first_cost_As": cost_a if a.returned else None,
                     "second_cost_As": cost_b if r.returned else None,
                     "matched": matched,
                     "percent": formula(cost_a, cost_b) if matched else None})
    return rows


def all_pairs(judged: pd.DataFrame, config: dict) -> pd.DataFrame:
    """The savings pairs and the optimality gaps of the yaml, for every reference variant.

    Pairs whose configurations were not planned give no row. The gap under
    PREDICTED costs does not depend on the reference, so it is computed once.
    """
    present = set(judged["configuration"])
    variants = list(dict.fromkeys(judged["reference"]))  # unique, in the given order
    rows = []
    for variant in variants:
        own = judged[judged["reference"] == variant]
        for first, second in config["savings"]["pairs"]:
            if {first, second} <= present:
                rows += compare(own, first, second, "savings")
        first, second = config["optimality_gap"]["pair"]
        if {first, second} <= present:
            rows += compare(own, first, second, "optimality_gap_reference")
            if variant == variants[0]:
                rows += compare(own, first, second, "optimality_gap_predicted")
    columns = ["reference", "kind", "first", "second", "seed", "mission", "mission_status",
               "first_cost_As", "second_cost_As", "matched", "percent"]
    return pd.DataFrame(rows, columns=columns)


def summarize_pairs(pairs: pd.DataFrame) -> pd.DataFrame:
    """Per seed: the mean over matched missions. Then mean and std over the seeds.

    With no matched mission the mean is empty ("not defined"), never 0.
    """
    keys = ["reference", "kind", "first", "second"]
    rows = []
    for group, own in pairs.groupby(keys + ["seed"], sort=False):
        matched = own[own["matched"]]
        rows.append({**dict(zip(keys + ["seed"], group)), "missions": len(own),
                     "matched": len(matched),
                     "mean_percent": matched["percent"].mean() if len(matched) else None})
    return pd.DataFrame(_with_seed_means(rows, keys, "mean_percent"))


def violation_counts(judged: pd.DataFrame) -> pd.DataFrame:
    """Valid missions over total and each violation type, per configuration and seed."""
    kinds = sorted({k for text in judged["violations"] for k in text.split(";") if k})
    rows = []
    for (reference, configuration, seed), own in judged.groupby(
            ["reference", "configuration", "seed"], sort=False):
        row = {"reference": reference, "configuration": configuration, "seed": seed,
               "missions": len(own), "returned": int(own["returned"].sum()),
               "no_feasible_route": int((own["status"] == "no feasible route").sum()),
               "no_valid_sample": int((own["status"] == "no valid sample").sum()),
               "valid_under_planner_costs": int(own["valid_planner"].sum()),
               "valid_under_forest_td": int(own["valid_forest_td"].sum()),
               "valid_under_reference": int((own["valid_reference"] == True).sum()),  # noqa: E712
               "not_scorable": int((own["mission_status"] == NOT_SCORABLE).sum())}
        for kind in kinds:
            row[f"violation_{kind}"] = int(sum(kind in text.split(";")
                                              for text in own["violations"]))
        rows.append(row)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ prediction errors
def prediction_errors(train: pd.DataFrame, evaluation: pd.DataFrame, specs: list[dict],
                      seeds: list[int], subsets: tuple[str, ...] = ("all", "moving"),
                      ) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    """MAE and RMSE of each model on the evaluation segments, per seed.

    `train`: training rows only (the models fit on the moving ones).
    `evaluation`: the rows to score (validation, or test in stage 9).
    `specs`: candidate entries of configs/predictor_selection.yaml.
    Returns (errors, predictions averaged over seeds, fitting times).
    """
    if set(train["split"]) != {"train"}:
        raise ValueError("models are fitted on training rows only")
    fit_rows = train[train["moving"]]
    error_rows, times = [], []
    predictions = evaluation[["segment_id", "recording_id", "terrain", "moving", "distance_m",
                              TARGET]].copy()
    for spec in specs:
        per_seed = []
        for seed in seeds:
            started = time.perf_counter()
            model = make_candidate(spec, seed).fit(fit_rows, fit_rows[TARGET])
            times.append({"model": spec["name"], "seed": seed, "fit_rows": len(fit_rows),
                          "fit_s": time.perf_counter() - started})
            predicted = np.asarray(model.predict(evaluation))
            per_seed.append(predicted)
            scored = evaluation.assign(prediction=predicted)
            for subset in subsets:
                part = scored[scored["moving"]] if subset == "moving" else scored
                for terrain, group in [("ALL", part)] + list(part.groupby("terrain")):
                    error_rows.append({"model": spec["name"], "seed": seed, "subset": subset,
                                       "terrain": terrain,
                                       **errors(group[TARGET], group["prediction"])})
        predictions[f"predicted_{spec['name']}"] = np.mean(per_seed, axis=0)
    return pd.DataFrame(error_rows), predictions, times


def summarize_errors(table: pd.DataFrame) -> pd.DataFrame:
    """Mean and sample std over the seeds of MAE and RMSE."""
    grouped = table.groupby(["model", "subset", "terrain"], sort=False)
    return grouped.agg(n=("n", "first"), seeds=("seed", "size"),
                       MAE_mean=("MAE", "mean"), MAE_std=("MAE", "std"),
                       RMSE_mean=("RMSE", "mean"), RMSE_std=("RMSE", "std")).reset_index()
