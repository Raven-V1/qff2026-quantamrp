"""Build the report PDF from report/sections/*.md. Run it with the PDF environment:

    .venv-pdf/bin/python scripts/build_pdf.py

(created once with
    python3.12 -m venv .venv-pdf
    .venv-pdf/bin/pip install -r report/requirements-pdf.txt
so that the pinned Qiskit environment .venv stays untouched).

Steps:
    1. join the section files in the order of their names, leaving out the tables
       listed in scripts/appendix.py, which are copied to report/appendix_tables.md;
    2. draw every display formula ($$...$$ or a ```latex block) as an SVG in
       report/build/math/ and turn inline $...$ into plain text (scripts/mathsvg.py);
    3. pandoc: Markdown -> one HTML file with a table of contents (report/pdf.css);
    4. WeasyPrint: HTML -> report/build/QuantaMRP_Challenge01_report.pdf

Prints the page count and every missing image. Exit code 1 if an image is missing.
Section numbers are the ones written in the headings; none are added here.
report/build/ is not stored in git.
"""

from __future__ import annotations

import html
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

import pypandoc
from weasyprint import HTML

sys.path.insert(0, str(Path(__file__).resolve().parent))

import appendix  # noqa: E402
import mathsvg  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = ROOT / "report/sections"
BUILD = ROOT / "report/build"
HTML_FILE = BUILD / "report.html"
PDF_FILE = BUILD / "QuantaMRP_Challenge01_report.pdf"

TITLE = "QuantaMRP: Challenge 1, Rover Energy"
SUBTITLE = "Qiskit Fall Fest 2026 (QubitHUB)"
# The video link lives in one file, shared with the results viewer (site_src/video_url.txt).
# Until the video exists the title page says so, instead of showing a placeholder.
VIDEO_FILE = ROOT / "site_src/video_url.txt"
VIDEO_URL = VIDEO_FILE.read_text(encoding="utf-8").strip() if VIDEO_FILE.is_file() else ""
TITLE_LINES = ["Team QuantaMRP", f"Video: {VIDEO_URL or 'not yet published'}",
               "Repository: https://github.com/Raven-V1/qff2026-quantamrp"]

# What pandoc reads: its own Markdown, without LaTeX handling (done here) and
# without automatic figure captions (our captions are ordinary paragraphs).
MARKDOWN = "markdown-tex_math_dollars-raw_tex-implicit_figures+lists_without_preceding_blankline"

CODE = re.compile(r"^```.*?^```[ \t]*$|`[^`\n]+`", re.MULTILINE | re.DOTALL)
LATEX_FENCE = re.compile(r"^```latex[ \t]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)
DISPLAY = re.compile(r"\$\$(.*?)\$\$", re.DOTALL)
INLINE = re.compile(r"(?<![\\$])\$([^$\n]+?)\$")


def equation(latex: str, name: str) -> str:
    """Draw one display formula and return the HTML that shows it."""
    formula, tag = mathsvg.split_tag(latex.strip())
    file = f"eq_{(tag or name).replace('.', '_')}.svg"
    try:
        width, _ = mathsvg.render(formula, BUILD / "math" / file)
    except Exception as error:  # say WHICH formula failed
        sys.exit(f"cannot draw formula {tag or name}: {error}\n{latex}")
    alt = html.escape(" ".join(formula.split()))  # < > and quotes would break the tag
    number = f'<span class="eqno">({tag})</span>' if tag else ""
    return (f'\n<div class="equation"><span class="formula"><img src="math/{file}" '
            f'style="width: {width:.2f}pt" alt="{alt}" /></span>{number}</div>\n')


def convert_math(text: str, section: str) -> str:
    """Replace all LaTeX in one section. Code blocks and `code` stay untouched."""
    count = 0

    def display(match: re.Match) -> str:
        nonlocal count
        count += 1
        return equation(match.group(1), f"{section}_{count}")

    text = LATEX_FENCE.sub(display, text)
    # Set code aside, so that a $ inside code is not read as math.
    saved: list[str] = []

    def hide(match: re.Match) -> str:
        saved.append(match.group(0))
        return f"\x00{len(saved) - 1}\x00"

    text = CODE.sub(hide, text)
    text = DISPLAY.sub(display, text)
    text = INLINE.sub(lambda m: f'<span class="math">{mathsvg.to_plain(m.group(1))}</span>', text)
    return re.sub(r"\x00(\d+)\x00", lambda m: saved[int(m.group(1))], text)


def breakable(cell_text: str) -> str:
    """Let long names such as reference_infeasible wrap after an underscore."""
    parts = re.split(r"(<[^>]+>)", cell_text)  # keep the tags themselves as they are
    return "".join(p if p.startswith("<") else p.replace("_", "_​") for p in parts)


def polish(page: str) -> str:
    """Small changes to pandoc's HTML for the printed layout."""
    # An image followed by a paragraph "Figure x.y. ..." becomes one block that
    # is never split across two pages.
    page = re.sub(r"<p>(<img [^>]*>)</p>\s*<p>(Figure\s.*?)</p>",
                  r"<figure>\1<figcaption>\2</figcaption></figure>", page, flags=re.DOTALL)
    page = re.sub(r"<p>(Table\s+[0-9A-Z]+\.[0-9A-Z]+\.)", r'<p class="caption">\1', page)
    # WeasyPrint ignores start="2" on a numbered list, so set its counter as well.
    page = re.sub(r'<ol start="(\d+)"',
                  lambda m: f'<ol start="{m.group(1)}" '
                            f'style="counter-reset: list-item {int(m.group(1)) - 1}"', page)

    def table(match: re.Match) -> str:
        body = match.group(0)
        columns = len(re.findall(r"<th[\s>]", body))
        kind = "wider" if columns >= 11 else "wide" if columns >= 7 else ""
        body = re.sub(r"(<t[hd][^>]*>)(.*?)(</t[hd]>)",
                      lambda m: m.group(1) + breakable(m.group(2)) + m.group(3),
                      body, flags=re.DOTALL)
        return body.replace("<table", f'<table class="{kind}"', 1) if kind else body

    page = re.sub(r"<table.*?</table>", table, page, flags=re.DOTALL)
    # A link to a file on this computer would put its full path into the PDF.
    return re.sub(r'<a href="(?!https?:|mailto:|#)[^"]*"', "<a", page)


def missing_images(page: str) -> list[str]:
    sources = re.findall(r'<img [^>]*?src="([^"]+)"', page)
    return sorted({s for s in sources if not (BUILD / unquote(s)).is_file()})


# Everything the PDF is made from. The PDF names the last commit that changed one of these,
# and takes its timestamp from that commit, so commits that change other files (such as
# the built results viewer in site/) leave the PDF byte-identical.
PDF_INPUTS = ["report", "scripts/build_pdf.py", "scripts/mathsvg.py", "scripts/appendix.py",
              "site_src/video_url.txt"]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout.strip()


def report_commit() -> str:
    """The last commit that changed a PDF input, for section 12. Untracked files are ignored."""
    dirty = git("status", "--porcelain", "--untracked-files=no", "--", *PDF_INPUTS)
    commit = git("log", "-1", "--format=%h", "--", *PDF_INPUTS)
    return f"`{commit}`" + (" with uncommitted changes" if dirty else "")


def input_timestamp() -> str:
    """Unix time of that commit. WeasyPrint writes it instead of "now" (SOURCE_DATE_EPOCH)."""
    return git("log", "-1", "--format=%ct", "--", *PDF_INPUTS)


def main() -> None:
    files = sorted(SECTIONS.glob("*.md"))
    if not files:
        sys.exit("no section files in report/sections/")
    (BUILD / "math").mkdir(parents=True, exist_ok=True)
    for old in (BUILD / "math").glob("*.svg"):
        old.unlink()
    appendix.write()
    # A fixed timestamp makes two builds byte-identical (research.md R3 of the viewer spec).
    os.environ.setdefault("SOURCE_DATE_EPOCH", input_timestamp())
    commit = report_commit()
    text = "\n\n".join(
        convert_math(appendix.strip(f.read_text(encoding="utf-8"), f.name), f.stem[:2])
        for f in files).replace("REPORT_COMMIT", commit)

    metadata = [f"--metadata=title:{TITLE}", f"--metadata=subtitle:{SUBTITLE}",
                "--metadata=lang:en", *(f"--metadata=author:{line}" for line in TITLE_LINES)]
    page = pypandoc.convert_text(
        text, "html5", format=MARKDOWN,
        extra_args=["--standalone", "--toc", "--toc-depth=2", "--css=../pdf.css", *metadata])
    page = polish(page)
    HTML_FILE.write_text(page, encoding="utf-8")

    missing = missing_images(page)
    document = HTML(filename=str(HTML_FILE)).render()
    document.write_pdf(str(PDF_FILE))

    print(f"sections: {', '.join(f.name for f in files)}")
    print(f"formulas drawn: {len(list((BUILD / 'math').glob('*.svg')))}")
    print(f"pages: {len(document.pages)}")
    print(f"written: {PDF_FILE.relative_to(ROOT)} ({PDF_FILE.stat().st_size / 1e6:.1f} MB)")
    if missing:
        print("MISSING IMAGES:")
        for source in missing:
            print(f"  {source}")
        sys.exit(1)
    print("missing images: none")


if __name__ == "__main__":
    main()
