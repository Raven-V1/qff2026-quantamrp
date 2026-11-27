# QuantaMRP: Rover Energy (Qiskit Fall Fest 2026, Challenge 1)

Terrain traversal-cost prediction from the BorealTC robot dataset, connected to a Qiskit QAOA route optimizer, compared with classical references on the official missions.

> Status: work in progress. Sections marked TBD are filled before the submission deadline (Mon Nov 30, 2026, 8:00 AM CST).

## Team

| Member | Contribution |
|---|---|
| Carlos Erick Velazquez Villaseñor | All work (solo team) |

## Quick start (clean environment)

```bash
git clone https://github.com/Raven-V1/qff2026-quantamrp
cd qff2026-quantamrp
bash scripts/setup_mint.sh   # venv, dependencies, BorealTC download, Qiskit smoke test
```

## Repository layout

| Path | Contents |
|---|---|
| `src/` | Pipeline code (data, predictor, QUBO/QAOA planner, classical controls, evaluation) |
| `notebooks/` | Exploration and worked example |
| `configs/` | Configurations and seeds |
| `manifests/` | Dataset commit, split assignments, hashes |
| `artifacts/` | Frozen model and fitted preprocessing |
| `results/` | Metrics tables, routes, predictions |
| `evidence/` | Logs, circuit drawings, invalid and repaired outputs |
| `report/solution.pdf` | Solution document |

## Data

BorealTC, https://github.com/norlab-ulaval/BorealTC, branch `python`, folder `data/borealtc` (commit recorded in `manifests/borealtc_commit.txt`). Not stored in this repository. Organizer benchmark files: TBD on release.

## Reproduction commands

TBD: data preparation, training, planning, evaluation.

## Frozen version

TBD: commit hash and configuration hashes.

## Report and video

- Report: `report/solution.pdf` (TBD)
- Video: TBD (link must play without sign-in)

## Known limitations

TBD.

## Attribution

- BorealTC dataset: LaRocque et al., "Proprioception Is All You Need: Terrain Classification for Boreal Forests", IROS 2024. Repository MIT license; data folder CC0 1.0.
- Qiskit, Qiskit Aer, qiskit-optimization, qiskit-algorithms (Apache 2.0).
- AI assistance: Claude (Anthropic) was used for planning, code scaffolding and review; details listed in report section 12.

## License

Original code: MIT (see `LICENSE`). Third-party data and libraries keep their own licenses.
