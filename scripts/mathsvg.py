"""Draw LaTeX formulas with matplotlib's "mathtext" (no LaTeX installation needed).

Used by scripts/build_pdf.py (runs in .venv-pdf).

    render(latex, path)   writes one display formula to an SVG file
    to_plain(latex)       turns a short inline formula into readable text

Mathtext understands most of LaTeX math, but not \\begin{cases}, \\underbrace,
\\substack, \\Big or \\tag. Our report uses all five, so this module lays those
pieces out itself. A formula is cut into "boxes". Every box knows its width, how
far it reaches above the baseline (ascent) and below it (descent), and how to
draw itself. Boxes are then placed side by side on one baseline.

All sizes are in points (1 point = 1/72 inch).
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to files, no window

from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.patches import PathPatch  # noqa: E402
from matplotlib.path import Path as Outline  # noqa: E402
from matplotlib.textpath import TextPath  # noqa: E402
from matplotlib.transforms import Affine2D  # noqa: E402

SIZE = 11.0         # the body font size of report/pdf.css
SMALL = 0.72 * SIZE  # labels under braces and under sums
matplotlib.rcParams["mathtext.fontset"] = "stix"
matplotlib.rcParams["svg.hashsalt"] = "quantamrp"  # same input, same SVG bytes


# ------------------------------------------------------------------ boxes
class Box:
    def __init__(self, width: float, ascent: float, descent: float, draw):
        self.width, self.ascent, self.descent = width, ascent, descent
        self.draw = draw  # draw(x, baseline) -> list of outlines


def text_box(math: str, size: float = SIZE) -> Box:
    """One piece that mathtext can draw by itself."""
    math = math.strip()
    if not math:
        return Box(0.0, 0.0, 0.0, lambda x, y: [])
    path = TextPath((0, 0), f"${math}$", size=size, prop=FontProperties(size=size))
    ink = path.get_extents()

    def draw(x, y):
        return [path.transformed(Affine2D().translate(x, y))]

    return Box(max(ink.x1, 0.0), max(ink.y1, 0.0), max(-ink.y0, 0.0), draw)


def space(width: float) -> Box:
    return Box(width, 0.0, 0.0, lambda x, y: [])


def row(boxes: list[Box], gap: float = 0.0) -> Box:
    """Boxes side by side on one baseline."""
    boxes = [b for b in boxes if b.width > 0]
    width = sum(b.width for b in boxes) + gap * max(len(boxes) - 1, 0)

    def draw(x, y):
        out = []
        for b in boxes:
            out += b.draw(x, y)
            x += b.width + gap
        return out

    return Box(width, max([b.ascent for b in boxes], default=0.0),
               max([b.descent for b in boxes], default=0.0), draw)


def brace_outline(x: float, y_low: float, y_high: float, depth: float) -> Outline:
    """A curly brace "{" from y_low to y_high, drawn as a thin filled shape."""
    middle, quarter = (y_low + y_high) / 2, (y_high - y_low) / 4
    thick = 0.9
    codes, points = [Outline.MOVETO], [(x + depth, y_high)]

    def curve(a, b, c):  # a smooth bend through control points a, b to c
        codes.extend([Outline.CURVE4] * 3)
        points.extend([a, b, c])

    half = depth / 2
    curve((x, y_high), (x + depth, middle + quarter * 0.2), (x, middle))
    curve((x + depth, middle - quarter * 0.2), (x, y_low), (x + depth, y_low))
    curve((x + half * 0.4 + thick, y_low), (x + depth + thick, middle - quarter * 0.4),
          (x + thick * 1.4, middle))
    curve((x + depth + thick, middle + quarter * 0.4), (x + half * 0.4 + thick, y_high),
          (x + depth, y_high))
    codes.append(Outline.CLOSEPOLY)
    points.append((x + depth, y_high))
    return Outline(points, codes)


def cases_box(body: str) -> Box:
    """\\begin{cases} value & condition \\\\ value & condition \\end{cases}"""
    cells = [[text_box(clean(c)) for c in line.split("&")]
             for line in re.split(r"\\\\", body) if line.strip()]
    first = max(r[0].width for r in cells)
    second = max((r[1].width for r in cells if len(r) > 1), default=0.0)
    line_gap, column_gap, depth = 6.0, 14.0, 6.0
    heights = [(max(c.ascent for c in r), max(c.descent for c in r)) for r in cells]
    total = sum(a + d for a, d in heights) + line_gap * (len(cells) - 1)
    axis = SIZE * 0.3  # the height of a minus sign: the brace is centred here
    ascent, descent = total / 2 + axis, total / 2 - axis
    width = depth + 6 + first + column_gap + second

    def draw(x, y):
        out = [brace_outline(x, y - descent, y + ascent, depth)]
        top = y + ascent
        for cell, (a, d) in zip(cells, heights):
            base = top - a
            out += cell[0].draw(x + depth + 6, base)
            if len(cell) > 1:
                out += cell[1].draw(x + depth + 6 + first + column_gap, base)
            top = base - d - line_gap
        return out

    return Box(width, ascent, descent, draw)


def underbrace_box(content: Box, label: Box) -> Box:
    """A horizontal brace under `content`, with `label` centred below it."""
    gap, depth = 3.0, 5.0
    width = max(content.width, label.width)
    top = content.descent + gap  # distance from the baseline down to the brace
    descent = top + depth + gap + label.ascent + label.descent

    def draw(x, y):
        left = x + (width - content.width) / 2
        out = content.draw(left, y)
        # Draw an upright "{" as tall as the content is wide, then turn it by a
        # quarter turn so that it lies flat with its tip pointing down.
        upright = brace_outline(0, 0, content.width, depth)
        turn = Affine2D().rotate_deg(90).translate(left + content.width, y - top - depth)
        out.append(upright.transformed(turn))
        out += label.draw(x + (width - label.width) / 2, y - top - depth - gap - label.ascent)
        return out

    return Box(width, content.ascent, descent, draw)


def stacked_sum_box(lines: list[str]) -> Box:
    """A sum sign with several lines of conditions under it (\\substack)."""
    sign = text_box(r"\sum")
    rows = [text_box(clean(line), SMALL) for line in lines]
    width = max([sign.width] + [r.width for r in rows])
    descent = sign.descent + sum(r.ascent + r.descent + 2 for r in rows)

    def draw(x, y):
        out = sign.draw(x + (width - sign.width) / 2, y)
        top = y - sign.descent - 2
        for r in rows:
            out += r.draw(x + (width - r.width) / 2, top - r.ascent)
            top -= r.ascent + r.descent + 2
        return out

    return Box(width + 2, sign.ascent, descent, draw)


# ------------------------------------------------------------------ parsing
def clean(math: str) -> str:
    """Replace the few commands that mathtext does not know by ones it does."""
    math = re.sub(r"\\text\{([^{}]*)\}",
                  lambda m: r"\mathrm{" + m.group(1).replace(" ", r"\ ") + "}", math)
    # (?![a-z]) = "not followed by a letter", so \left and \lfloor are left alone
    math = re.sub(r"\\([lg])e(?![A-Za-z])", r"\\\1eq", math)  # \le, \ge -> \leq, \geq
    math = math.replace(r"\Big(", r"\left(").replace(r"\Big)", r"\right)")
    math = math.replace(r"\lvert", "|").replace(r"\rvert", "|")
    math = math.replace(r"\phantom{+}", r"\;\;")
    math = math.replace(r"\frac", r"\dfrac")  # full-size fractions in display formulas
    return " ".join(math.split())


def group(text: str, start: int) -> tuple[str, int]:
    """text[start] is "{": return what is inside and the position after the "}"."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{" and text[i - 1] != "\\":
            depth += 1
        elif text[i] == "}" and text[i - 1] != "\\":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
    raise ValueError(f"unbalanced braces in: {text}")


SPECIAL = re.compile(r"\\underbrace\{|\\begin\{cases\}|\\sum_\{\\substack\{|\\qquad")


def parse(math: str) -> Box:
    """Cut a formula at the pieces that need our own layout."""
    boxes, position = [], 0
    while True:
        found = SPECIAL.search(math, position)
        if not found:
            boxes.append(text_box(clean(math[position:])))
            return row(boxes, gap=2.0)
        boxes.append(text_box(clean(math[position:found.start()])))
        token = found.group(0)
        if token == r"\qquad":
            boxes.append(space(2 * SIZE))
            position = found.end()
        elif token == r"\begin{cases}":
            end = math.index(r"\end{cases}", found.end())
            boxes.append(cases_box(math[found.end():end]))
            position = end + len(r"\end{cases}")
        elif token == r"\underbrace{":
            content, after = group(math, found.end() - 1)
            if math[after] != "_":
                raise ValueError("\\underbrace without a label")
            label, position = group(math, after + 1)
            boxes.append(underbrace_box(parse(content), parse_label(label)))
        else:  # \sum_{\substack{ ... }}
            inner, after = group(math, found.end() - 1)
            boxes.append(stacked_sum_box([s for s in inner.split(r"\\")]))
            position = math.index("}", after) + 1


def parse_label(label: str) -> Box:
    return text_box(clean(label), SMALL)


def split_tag(latex: str) -> tuple[str, str | None]:
    """Take \\tag{6.3} out of a formula: (formula, "6.3")."""
    found = re.search(r"\\tag\{([^{}]*)\}", latex)
    if not found:
        return latex, None
    return (latex[:found.start()] + latex[found.end():]), found.group(1)


def render(latex: str, path: Path) -> tuple[float, float]:
    """Write the formula (without its \\tag) to `path`. Returns (width, height) in points."""
    box = parse(" ".join(latex.split()))
    pad = 1.5
    width, height = box.width + 2 * pad, box.ascent + box.descent + 2 * pad
    figure = plt.figure(figsize=(width / 72, height / 72))
    axes = figure.add_axes((0, 0, 1, 1))
    axes.set_xlim(0, width)
    axes.set_ylim(0, height)
    axes.axis("off")
    for outline in box.draw(pad, box.descent + pad):
        axes.add_patch(PathPatch(outline, facecolor="black", edgecolor="none"))
    figure.savefig(path, format="svg", transparent=True, metadata={"Date": None})
    plt.close(figure)
    return width, height


# ------------------------------------------------------------------ inline math as text
SYMBOLS = {
    "Delta": "Δ", "Lambda": "Λ", "Omega": "Ω", "Phi": "Φ", "Pi": "Π", "beta": "β",
    "delta": "δ", "kappa": "κ", "rho": "ρ", "tau": "τ", "ell": "ℓ", "sum": "Σ", "ge": "≥", "le": "≤",
    "times": "×", "lceil": "⌈", "rceil": "⌉", "lfloor": "⌊", "rfloor": "⌋", "in": "∈",
    "{": "{", "}": "}", ",": " ", ";": " ",
}


def to_plain(latex: str) -> str:
    """A short formula as text, with HTML <sub> and <sup> for the small letters."""

    def argument(i: int) -> tuple[str, int]:
        """The thing right after position i: a {group}, a command, or one character."""
        if latex[i] == "{":
            inner, after = group(latex, i)
            return to_plain(inner), after
        if latex[i] == "\\":
            return command(i)
        return escape(latex[i]), i + 1

    def command(i: int) -> tuple[str, int]:
        name = re.match(r"\\([A-Za-z]+|.)", latex[i:]).group(1)
        after = i + 1 + len(name)
        if name in ("hat", "text", "mathcal"):
            inner, after = group(latex, after) if latex[after] == "{" else (latex[after], after + 1)
            if name == "text":
                return html.escape(inner, quote=False), after
            if name == "hat":  # the combining accent sits on the letter before it
                letter = to_plain(inner)
                if letter.endswith("</i>"):  # the accent must be inside the same tag
                    return letter[:-4] + "\u0302</i>", after
                return letter + "\u0302", after
            if inner != "F":
                raise ValueError(f"no plain form for \\mathcal{{{inner}}}")
            return "ℱ", after
        if name not in SYMBOLS:
            raise ValueError(f"no plain form for \\{name} in inline math: {latex}")
        return SYMBOLS[name], after

    def escape(character: str) -> str:
        # &#42; and friends stop Markdown from reading * _ | as formatting
        if character.isascii() and character.isalpha():
            return f"<i>{character}</i>"  # variables are italic, digits are not
        return {"<": "&lt;", ">": "&gt;", "*": "&#42;", "'": "′", "-": "−",
                "|": "&#124;"}.get(character, character)

    out, i = [], 0
    while i < len(latex):
        c = latex[i]
        if c in "_^":
            inner, i = argument(i + 1)
            tag = "sub" if c == "_" else "sup"
            out.append(f"<{tag}>{inner}</{tag}>")
        elif c == "\\":
            piece, i = command(i)
            out.append(piece)
        elif c == "{":
            inner, i = group(latex, i)
            out.append(to_plain(inner))
        else:
            out.append(escape(c))
            i += 1
    return "".join(out).replace("</i><i>", "")
