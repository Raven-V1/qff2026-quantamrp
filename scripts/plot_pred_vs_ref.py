"""Prediction errors (MAE, RMSE) and the predicted-versus-reference figures.

    python scripts/plot_pred_vs_ref.py             # VALIDATION moving segments only
    python scripts/plot_pred_vs_ref.py --stage9    # TEST segments (all, and moving)

Without --stage9 the output is a development check on validation data, which was
used to select the model: it is labelled so in every title and file name, and it
is NOT the test result. Test segments and test missions are refused.

The models (mean, distance, forest_td) are fitted on moving TRAINING segments,
once per seed. The per-route figure reads route_points.csv, written by
scripts/evaluate_routes.py, so run that first.

Writes figures and CSV tables into --out and a run record in evidence/runs/.
training_times.csv holds run times and differs between runs. Without --stage9
every file name starts with reference_dev_validation_.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.costs import load_predictor  # noqa: E402
from qff.evaluator import (REFERENCE_LABELS, check_missions, evaluation_split,  # noqa: E402
                           load_config, load_segments, output_name, prediction_errors,
                           require_frozen, summarize_errors)
from qff.plots import draw_route_plot, draw_segment_plot  # noqa: E402
from qff.provenance import git_state, machine_specs, sha256_file, write_run_record  # noqa: E402

CONFIGS = ["configs/evaluator.yaml", "configs/predictor.yaml",
           "configs/predictor_selection.yaml", "configs/mission_split.yaml"]
SEGMENTS = "results/dev/segments.csv"
DEV_OUT = "results/dev/evaluator"
TEST_OUT = "results/test"
DEV_TAG = "validation_used_for_selection_not_test"
DEV_WORDS = "validation (used for selection), not the test result"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage9", action="store_true", help="allow TEST data")
    parser.add_argument("--out", help=f"default: {DEV_OUT}, or {TEST_OUT} with --stage9")
    args = parser.parse_args()

    config = load_config(ROOT / "configs/evaluator.yaml")
    split = yaml.safe_load((ROOT / "configs/mission_split.yaml").read_text())
    predictor = load_predictor(ROOT / "configs/predictor.yaml")
    selection = yaml.safe_load((ROOT / "configs/predictor_selection.yaml").read_text())
    out = ROOT / (args.out or (TEST_OUT if args.stage9 else DEV_OUT))
    state = git_state(ROOT)  # taken before this script writes anything
    tag = "test" if args.stage9 else DEV_TAG
    words = "TEST segments" if args.stage9 else DEV_WORDS

    # ---- guard and checks, before any segment value is used ----
    points_path = out / output_name("route_points.csv", args.stage9)
    if not points_path.exists():
        sys.exit(f"{points_path} is missing: run scripts/evaluate_routes.py first")
    points = pd.read_csv(points_path)
    if len(points):
        check_missions(list(dict.fromkeys(points["mission"])), split, args.stage9)
        expected = REFERENCE_LABELS[args.stage9]
        if set(points["reference_label"]) != {expected}:
            sys.exit(f"{points_path} is not labelled {expected}: wrong folder for this mode")
    if args.stage9:
        require_frozen(ROOT)
        if (out / "prediction_errors.csv").exists():
            sys.exit(f"{out}/prediction_errors.csv exists: stage 9 results are not overwritten")
    if sha256_file(ROOT / SEGMENTS) != predictor["segments_sha256"]:
        sys.exit("the segment table is not the one the predictor was frozen on")

    segments_split = evaluation_split(args.stage9)
    train = load_segments(ROOT / SEGMENTS, "train")
    evaluation = load_segments(ROOT / SEGMENTS, segments_split, args.stage9)
    if args.stage9:
        subsets = ["all", "moving"]  # the official set is all test segments (C8)
    else:
        evaluation = evaluation[evaluation["moving"]].reset_index(drop=True)
        subsets = ["moving"]
    print(f"segment splits read: TRAIN (fitting, {len(train)} segments) and "
          f"{segments_split.upper()} (scoring, {len(evaluation)} segments"
          f"{'' if args.stage9 else ', moving only'})")
    print(f"this output: {words}")

    names = config["prediction"]["models"]
    specs = [s for s in selection["candidates"] if s["name"] in names]
    frozen = predictor["model"]
    if [s for s in specs if s["name"] == frozen][0]["settings"] != predictor["settings"]:
        sys.exit("the settings of the frozen model differ between the two yaml files")
    seeds = config["seeds"]["values"]
    errors, predictions, times = prediction_errors(train, evaluation, specs, seeds,
                                                   tuple(subsets))
    summary = summarize_errors(errors)
    label = {"evaluation_set": words}

    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, table in (("prediction_errors", errors), ("prediction_errors_summary", summary),
                        ("predictions", predictions)):
        path = out / output_name(f"{name}.csv", args.stage9)
        table.assign(**label).round(6).to_csv(path, index=False)
        written.append(path)
    pd.DataFrame(times).assign(**machine_specs()).to_csv(
        out / output_name("training_times.csv", args.stage9), index=False)

    written += draw_segment_plot(
        predictions, summary, frozen, subsets,
        f"Predicted ({frozen}) against measured charge per 10 s segment: {words}",
        out / output_name(f"pred_vs_ref_segments_{tag}", args.stage9))
    if len(points):
        reference = ("reference rates from TEST segments" if args.stage9 else
                     "DEV stand-in reference rates from validation segments")
        written += draw_route_plot(
            points, f"Predicted against reference route cost: {words}\n{reference}",
            out / output_name(f"pred_vs_ref_routes_{tag}", args.stage9))
    else:
        print("no scorable mission: the per-route figure is not drawn")

    pd.set_option("display.width", 200)
    print("\nMAE and RMSE in A·s (presumed), mean and sample std over seeds:")
    print(summary.round(3).to_string(index=False))
    for path in written:
        print(path.relative_to(ROOT))

    write_run_record(ROOT, "scripts/plot_pred_vs_ref.py", configs=CONFIGS,
                     outputs=[str(p.relative_to(ROOT)) for p in written], repo=state,
                     extra={"stage9": args.stage9, "segment_split": segments_split,
                            "subsets": subsets, "evaluation_set": words, "seeds": seeds,
                            "input_sha256": {p: sha256_file(ROOT / p) for p in
                                             (SEGMENTS,
                                              str(points_path.relative_to(ROOT)))}})


if __name__ == "__main__":
    main()
