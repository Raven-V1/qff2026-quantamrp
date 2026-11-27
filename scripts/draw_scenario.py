"""Draw scenario maps and export them as GraphML.

    python scripts/draw_scenario.py configs/scenarios/showcase.yaml [more files]
    python scripts/draw_scenario.py                # every file under configs/scenarios/

For each file this writes
    report/figures/scenario_<name>.svg and .png    the map, drawn from coordinates
    results/scenarios/<name>.graphml               optional export for yEd

A file that fails validation is not drawn.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qff.figures import draw_scenario  # noqa: E402
from qff.graphml import write_graphml  # noqa: E402
from qff.provenance import write_run_record  # noqa: E402
from qff.scenarios import (DEFAULT_MAX_VARIABLES, ScenarioError, load_scenario,  # noqa: E402
                           validate)


def relative(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--max-variables", type=int, default=DEFAULT_MAX_VARIABLES)
    args = parser.parse_args()
    files = args.files or sorted((ROOT / "configs/scenarios").rglob("*.yaml"))
    if not files:
        print("No scenario files yet under configs/scenarios/.")
        return

    inputs, outputs, failed, names = [], [], [], set()
    for path in files:
        try:
            scenario = load_scenario(path)
            problems = [c for c in validate(scenario, args.max_variables) if not c.ok]
        except (ScenarioError, OSError) as err:
            problems = [err]
        if problems:
            failed.append(path)
            print(f"NOT DRAWN {path}: run validate_scenario.py to see why")
            continue
        if scenario.name in names:  # two files would overwrite each other's figures
            failed.append(path)
            print(f"NOT DRAWN {path}: another file already uses the name {scenario.name}")
            continue
        names.add(scenario.name)
        made = draw_scenario(scenario, ROOT / "report/figures" / f"scenario_{scenario.name}")
        made.append(write_graphml(scenario, ROOT / "results/scenarios" / f"{scenario.name}.graphml"))
        inputs.append(relative(path))
        outputs += [relative(p) for p in made]
        print(f"{scenario.name}: " + ", ".join(relative(p) for p in made))

    if inputs:
        write_run_record(ROOT, "scripts/draw_scenario.py", configs=inputs, outputs=outputs)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
