#!/usr/bin/env bash
# One-time setup on the Linux Mint laptop. Run from the repo root:  bash scripts/setup_mint.sh
set -euo pipefail
cd "$(dirname "$0")/.."

# 1. Python environment
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip freeze > requirements-lock.txt

# 2. BorealTC dataset (official subset only: python branch, data/borealtc)
if [ ! -d data/BorealTC ]; then
  git clone --depth 1 --filter=blob:none --sparse -b python \
    https://github.com/norlab-ulaval/BorealTC data/BorealTC
  git -C data/BorealTC sparse-checkout set data/borealtc
fi
git -C data/BorealTC rev-parse HEAD > manifests/borealtc_commit.txt

# 3. Smoke test: tiny QAOA must pick x = [0, 1]
python scripts/smoke_test.py
echo "Setup complete."
