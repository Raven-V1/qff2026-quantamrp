#!/usr/bin/env bash
# Run the whole pipeline in order and keep a log. From the repo root:
#     bash scripts/run_all.sh
#
# Stops at the first failing step (set -e). Everything printed is also saved to
# evidence/logs/run_all_<UTC time>.log, and each step writes its own run record
# (commit, versions, file hashes) to evidence/runs/.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -f .venv/bin/activate ]; then
  source .venv/bin/activate
fi

mkdir -p evidence/logs
log="evidence/logs/run_all_$(date -u +%Y%m%dT%H%M%SZ).log"

# The braces group the steps so one `tee` captures all of them.
# pipefail makes a failure inside the group fail the whole script.
{
  echo "== 0. environment and data checks"
  python scripts/check_repro.py
  echo
  echo "== 0b. unit tests"
  python -m unittest discover tests
  echo
  echo "== 1. segments and frozen split"
  python scripts/build_segments.py
  echo
  echo "== 2. baseline predictors (validation only)"
  python scripts/run_baselines.py
  echo
  echo "== 3. scenarios: generate grids, validate, draw, export"
  python scripts/make_grid_scenarios.py
  python scripts/validate_scenario.py
  python scripts/draw_scenario.py
  echo
  echo "== 4. INTERIM edge costs (training segments only)"
  python scripts/interim_costs.py
  echo
  echo "== 5. one development QAOA run (INTERIM costs) against the exact optimum"
  python scripts/run_qaoa.py --config configs/qaoa_pre_freeze.yaml
  echo
  echo "== 6. saved QAOA runs against a uniform random control (no new QAOA runs)"
  python scripts/compare_qaoa_random.py
  echo
  echo "== 7. final predictor selection (validation only)"
  python scripts/select_predictor.py
  python scripts/predictor_diagnostics.py
  echo
  echo "== 8. predicted edge costs (validation missions)"
  python scripts/predicted_costs.py
  echo
  echo "== 9. exhaustive check with predicted costs"
  python scripts/check_exhaustive.py --costs predicted
  echo
  echo "== 10. evaluator pipeline check, VALIDATION only (no QAOA, dev stand-in reference)"
  python scripts/plan_missions.py
  python scripts/evaluate_routes.py
  python scripts/plot_pred_vs_ref.py
  # The test missions (stage 9) are NOT part of this script: those commands are
  # run once, by hand, in the order given in README.md.
} 2>&1 | tee "$log"

echo "Log saved to $log"
