"""Which report tables are left out of the PDF, and where they go instead.

    python scripts/appendix.py

writes report/appendix_tables.md. scripts/build_pdf.py imports this file, so the
PDF and the appendix file always follow the same list.

How it works. The other report scripts keep writing their tables between markers
in report/sections/*.md, exactly as before. Nothing is moved inside those files.
This script only READS them:
    - strip(): the section text for the PDF, with the listed tables replaced by a
      one-line pointer to the appendix file (sentences around a table stay);
    - build(): the appendix file, with the listed tables copied unchanged.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = ROOT / "report/sections"
APPENDIX = ROOT / "report/appendix_tables.md"
URL = "https://github.com/Raven-V1/qff2026-quantamrp/blob/main/report/appendix_tables.md"

# section file -> names of the marked blocks whose tables leave the PDF
MOVED = {
    "03_dataset_and_target.md": ["folders", "coverage", "target", "shares"],
    "04_data_preparation.md": ["source", "split_terrain", "grid_settings", "generation",
                               "decisions"],
    "05_predictive_model.md": ["training", "mae_moving", "rmse_moving", "mae_all",
                               "rmse_all", "rates", "extrapolation", "diagnostics",
                               "distance_sensitivity", "missions", "interim",
                               "sensitivity", "exhaustive", "test_errors"],
    "07_qiskit_implementation.md": ["versions", "code_map", "settings", "resources"],
    "08_worked_example.md": ["worked_routes", "worked_gap", "worked_savings"],
    "09_experimental_design.md": ["test_missions", "variants"],
    "10_results.md": ["exhaustive", "routes", "beside", "validity", "score",
                      "savings_summary", "savings", "gap_summary", "gap",
                      "planner_feasible", "planner_infeasible", "errors",
                      "errors_terrain", "qaoa", "timing", "sandy"],
}
# blocks that are a list rather than a table: the whole block moves, under this name
WHOLE = {("10_results.md", "sandy"): "the sandy loam mission lists"}


def paragraphs(text: str) -> list[str]:
    return [p.strip("\n") for p in re.split(r"\n\s*\n", text.strip("\n")) if p.strip()]


def is_table_part(paragraph: str) -> bool:
    """A Markdown table, or the caption "Table x.y. ..." that goes with it."""
    return paragraph.startswith("|") or re.match(r"Table \d+\.\w+\.", paragraph) is not None


def find_block(text: str, name: str) -> re.Match:
    """One marked block, plus a caption written just below its closing marker."""
    pattern = (rf"<!-- BEGIN (NUMBERS|APPENDIX) {name} -->\n(?P<body>.*?)"
               rf"<!-- END \1 {name} -->"
               r"(?P<caption>\n\s*\nTable \d+\.\w+\.[^\n]*)?")
    matches = list(re.finditer(pattern, text, re.DOTALL))
    if len(matches) != 1:
        raise ValueError(f"expected one block named {name}, found {len(matches)}")
    return matches[0]


def take_apart(section: str, name: str, match: re.Match) -> tuple[list[str], list[str], str]:
    """(parts that move, sentences that stay, text left after the block)."""
    body = paragraphs(match["body"])
    outside = match["caption"].strip() if match["caption"] else ""
    if (section, name) in WHOLE:
        return body, [], match["caption"] or ""
    moved = [p for p in body if is_table_part(p)]
    kept = [p for p in body if not is_table_part(p)]
    if not any(p.startswith("|") for p in moved):
        raise ValueError(f"block {name} of {section} holds no table")
    # The outside caption belongs to this block only if its last table has none inside.
    if outside and moved[-1].startswith("|"):
        moved.append(outside)
        return moved, kept, ""
    return moved, kept, match["caption"] or ""


def table_names(section: str, name: str, moved: list[str]) -> list[str]:
    found = [m.group(1) for p in moved
             if (m := re.match(r"Table (\d+\.\w+)\.", p)) is not None]
    return found or [WHOLE[(section, name)]]


def pointer(names: list[str]) -> str:
    numbers = [n for n in names if n[0].isdigit()]
    words = [n for n in names if not n[0].isdigit()]
    listed = []
    if numbers:
        joined = (numbers[0] if len(numbers) == 1
                  else ", ".join(numbers[:-1]) + " and " + numbers[-1])
        listed.append(("Table " if len(numbers) == 1 else "Tables ") + joined)
    listed += words
    text = " and ".join(listed)
    return f"*{text[0].upper()}{text[1:]}: see [`report/appendix_tables.md`]({URL}).*"


def strip(text: str, section: str) -> str:
    """The text of one section as it appears in the PDF."""
    for name in MOVED.get(section, []):
        match = find_block(text, name)
        moved, kept, after = take_apart(section, name, match)
        # \x01 ... \x01 is a temporary tag, so neighbouring pointers can be joined
        tag = "\x01" + "|".join(table_names(section, name, moved)) + "\x01"
        new = "\n\n".join([*kept, tag]) + after
        text = text[:match.start()] + new + text[match.end():]
    joined = re.compile(r"\x01([^\x01]*)\x01\s*\x01([^\x01]*)\x01")
    while joined.search(text):
        text = joined.sub("\x01\\1|\\2\x01", text, count=1)
    return re.sub(r"\x01([^\x01]*)\x01", lambda m: pointer(m.group(1).split("|")), text)


def build() -> str:
    """The whole appendix file."""
    parts = [
        "# Appendix tables (not part of the PDF)",
        "These tables belong to the report `QuantaMRP_Challenge01_report.pdf` and are left "
        "out of it to keep it short. They are copied unchanged from the generated blocks in "
        "`report/sections/` by `scripts/appendix.py`: do not edit this file by hand. Table "
        "numbers are those the report refers to. The route graphs are **constructed "
        "scenarios, not real geographic paths**. Costs are a charge proxy in **presumed "
        "A·s**, not energy.",
    ]
    for section in sorted(MOVED):
        text = (SECTIONS / section).read_text(encoding="utf-8")
        title = re.search(r"^# (.+)$", text, re.MULTILINE).group(1)
        parts.append(f"## Section {title}")
        for name in sorted(MOVED[section], key=lambda n: find_block(text, n).start()):
            moved, _, _ = take_apart(section, name, find_block(text, name))
            if (section, name) in WHOLE:
                parts.append("### " + WHOLE[(section, name)].removeprefix("the ").capitalize())
            parts += moved
    return "\n\n".join(parts) + "\n"


def write() -> None:
    APPENDIX.write_text(build(), encoding="utf-8")
    print(f"written: {APPENDIX.relative_to(ROOT)}")


if __name__ == "__main__":
    write()
