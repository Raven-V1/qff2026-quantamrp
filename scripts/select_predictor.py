"""Score every predictor candidate on VALIDATION segments and apply the rule.

    python scripts/select_predictor.py

The rule was pre-registered in configs/predictor_selection.yaml. Models are
fitted on training segments and scored on validation segments; test rows are
never loaded. This script CHOOSES but does not freeze anything.

Writes
    results/dev/predictor_val.csv             MAE and RMSE per model, seed, subset, terrain
    results/dev/predictor_edge_rates.csv      predicted A·s per metre, interim rate beside it
    results/dev/predictor_summary.csv         one row per model, with the rule's outcome
    results/dev/predictor_distance_range.csv  training distances against v x window
and a run record in evidence/runs/.
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import interim_cost_per_m  # noqa: E402
from qff.predictors import choose, distance_range, score_all, summarize_candidates  # noqa: E402
from qff.provenance import git_state, sha256_file, write_run_record  # noqa: E402
from qff.scenarios import TERRAINS  # noqa: E402

CONFIG = "configs/predictor_selection.yaml"
OUTPUTS = ("results/dev/predictor_val.csv", "results/dev/predictor_edge_rates.csv",
           "results/dev/predictor_summary.csv", "results/dev/predictor_distance_range.csv")
SHORT = {"ASPHALT": "ASPH", "FLOORING": "FLOOR", "ICE": "ICE", "SANDY_LOAM": "SANDY",
         "SNOW": "SNOW"}


def read_yaml(path: str) -> dict:
    return yaml.safe_load((ROOT / path).read_text())


def terrain_order(rates: dict) -> str:
    """'ASPH < ICE < ...' from cheapest to most expensive; equal rates joined by '='."""
    ranked = sorted(TERRAINS, key=lambda t: (round(rates[t], 9), t))
    text = SHORT[ranked[0]]
    for before, now in zip(ranked, ranked[1:]):
        sign = " = " if abs(rates[now] - rates[before]) < 1e-9 else " < "
        text += sign + SHORT[now]
    return text


def main() -> None:
    config = read_yaml(CONFIG)
    seeds = read_yaml(config["data"]["seeds_from"])["seeds"]
    speed = read_yaml(config["edge_conversion"]["planned_speed_from"])["planned_speed_mps"]
    window = read_yaml(config["edge_conversion"]["window_from"])["segments"]["window_s"]
    segments = ROOT / config["data"]["segments"]
    state = git_state(ROOT)  # taken before this script writes anything

    error_table, rate_table = score_all(segments, config, seeds, speed, window)
    interim = interim_cost_per_m(segments)["charge_per_m_As"].to_dict()
    rate_table["interim_rate_As_per_m"] = rate_table["terrain"].map(interim)

    order = [spec["name"] for spec in config["candidates"]]
    summary = summarize_candidates(error_table, rate_table, config["metrics"]["primary"]["subset"])
    outcome = choose(summary, order, config["choice"]["tolerance"])
    summary["within_tolerance"] = summary["model"].isin(outcome["within_tolerance"])
    summary["chosen"] = summary["model"] == outcome["chosen"]
    # one rate per terrain: the mean over seeds
    mean_rates = rate_table.groupby(["model", "terrain"])["rate_As_per_m"].mean()
    for terrain in TERRAINS:
        summary[f"rate_{terrain}"] = [
            mean_rates.get((name, terrain)) for name in summary["model"]]
    summary["terrain_order"] = [
        terrain_order({t: mean_rates[(name, t)] for t in TERRAINS})
        if (name, TERRAINS[0]) in mean_rates.index else None for name in summary["model"]]
    ranges = distance_range(segments, speed, window)

    for path, table in zip(OUTPUTS, (error_table, rate_table, summary, ranges)):
        table.round(6).to_csv(ROOT / path, index=False)

    # ---------------------------------------------------------------- printing
    pd.set_option("display.width", 250)
    first = error_table[(error_table["model"] == order[0]) & (error_table["seed"] == seeds[0])
                        & (error_table["terrain"] == "ALL")].set_index("subset")["n"]
    print(f"Target charge_As (A·s per 10 s, presumed units; a cost proxy, not energy). "
          f"Fit: training. Score: VALIDATION ({first['moving']} moving, {first['all']} all). "
          f"Seeds {seeds}.")
    print(f"Planned speed {speed} m/s x window {window} s = {speed * window} m per window.\n")

    print("Distance (m) of MOVING TRAINING segments against the planning distance:")
    print(ranges.round(3).to_string(index=False))
    outside = ranges[ranges["extrapolation"]]["terrain"].tolist()
    print("Extrapolation (planning distance outside the 5th to 95th percentile): "
          + (", ".join(outside) if outside else "none") + "\n")

    table = pd.DataFrame({
        "model": summary["model"],
        "moving MAE": [f"{m:.2f} ± {s:.2f}" for m, s in
                       zip(summary["primary_MAE_mean"], summary["primary_MAE_std"])],
        "moving RMSE": summary["moving_RMSE_mean"].round(2),
        "all MAE": summary["all_MAE_mean"].round(2),
        "all RMSE": summary["all_RMSE_mean"].round(2),
        "eligible": ["yes" if e else "no" for e in summary["eligible"]],
        "within 5 %": ["yes" if w else "" for w in summary["within_tolerance"]],
        **{SHORT[t]: summary[f"rate_{t}"].round(2) for t in TERRAINS},
    })
    print("Summary (rates in A·s per metre, mean over seeds):")
    print(table.to_string(index=False, na_rep="-"))
    print(f"\n'{config['reference_only']['label']}': "
          f"{', '.join(config['reference_only']['models'])} (reference only, never chosen)")

    interim_text = terrain_order(interim)
    print(f"\nTerrain cost order, cheapest first. Interim: {interim_text}")
    print("Interim rates: " + ", ".join(f"{SHORT[t]} {interim[t]:.2f}" for t in TERRAINS))
    for row in summary.dropna(subset=["terrain_order"]).itertuples():
        same = "same as interim" if row.terrain_order == interim_text else "differs"
        print(f"  {row.model:13s} {row.terrain_order:40s} {same}")

    print(f"\nRULE: best eligible primary MAE {outcome['best_MAE']:.4f} "
          f"({outcome['best_model']}); limit {outcome['limit_MAE']:.4f}; within the limit, "
          f"simplest first: {', '.join(outcome['within_tolerance'])}.")
    print(f"RULE PICKS: {outcome['chosen']}   (nothing is frozen yet)\n")

    write_run_record(ROOT, "scripts/select_predictor.py",
                     configs=[CONFIG, config["data"]["seeds_from"],
                              config["edge_conversion"]["planned_speed_from"],
                              config["edge_conversion"]["window_from"]],
                     outputs=list(OUTPUTS), repo=state,
                     extra={"seeds": seeds, "outcome": outcome,
                            "input_sha256": {config["data"]["segments"]: sha256_file(segments)}})


if __name__ == "__main__":
    main()
