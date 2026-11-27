"""Draw a scenario map from its node coordinates.

Terrain is shown three ways, so the map stays readable printed in black and
white or by a colour-blind reader: line colour, line style, and a short text
code on every edge. (The colours were checked with a colour-blindness
validator; asphalt is deliberately near-black.)
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to files only; no window is opened
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from qff.scenarios import SCENARIO_NOTE, Edge, Scenario  # noqa: E402

# A dash pattern is (start offset, (ink, gap, ink, gap, ...)) in line widths.
STYLES = {
    # terrain:     (short code, colour,    dash pattern)
    "ASPHALT":    ("ASP", "#191919", "solid"),
    "FLOORING":   ("FLR", "#a3286b", (0, (4.0, 1.6))),
    "ICE":        ("ICE", "#257de0", (0, (1.0, 1.0))),
    "SANDY_LOAM": ("SND", "#f47230", (0, (4.0, 1.4, 1.0, 1.4))),
    "SNOW":       ("SNW", "#00b894", (0, (6.0, 1.4, 1.0, 1.4, 1.0, 1.4))),
}
INK, MUTED, BLOCKED_RED = "#191919", "#666666", "#dc3c3d"
LINE_WIDTH = 3.0


def _point(p: tuple, q: tuple, t: float) -> tuple[float, float]:
    """The point a fraction `t` of the way from p to q (0 = p, 1 = q)."""
    return (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))


def _edge_groups(edges: tuple[Edge, ...]) -> list[tuple[list[Edge], float]]:
    """Decide how to draw each connection: (edges sharing one line, sideways shift).

    A two-way connection with the same terrain and blocked state in both
    directions is drawn as one line with two arrows. If the two directions
    differ, they are drawn as two parallel lines, shifted apart.
    """
    by_pair: dict[frozenset, list[Edge]] = {}
    for e in edges:
        by_pair.setdefault(frozenset(e.key), []).append(e)
    groups = []
    for pair in by_pair.values():
        same = len(pair) == 2 and (pair[0].terrain, pair[0].blocked) == (pair[1].terrain, pair[1].blocked)
        if len(pair) == 1 or same:
            groups.append((pair, 0.0))
        else:
            groups += [([e], 1.0) for e in pair]  # each shifted to its own left side
    return groups


def draw_scenario(scenario: Scenario, out_stem: Path,
                  highlight: list[str] | None = None) -> list[Path]:
    """Write <out_stem>.svg and <out_stem>.png and return the two paths.

    `highlight` optionally marks one route (list of node names) with a wide grey
    band underneath its edges.
    """
    xs = [n.x for n in scenario.nodes.values()]
    ys = [n.y for n in scenario.nodes.values()]
    span_x, span_y = max(xs) - min(xs), max(ys) - min(ys)
    span = max(span_x, span_y)
    shortest = min(e.length_m for e in scenario.edges)
    # Figure size in inches follows the shape of the map (with sensible limits).
    inches_per_m = min(9.0 / span, 2.6 / shortest)
    width = max(5.0, span_x * inches_per_m + 1.6)
    height = max(4.5, span_y * inches_per_m + 1.6)

    # svg.hashsalt makes the SVG file byte-identical every time it is drawn.
    with plt.rc_context({"svg.hashsalt": "qff", "font.family": "DejaVu Sans"}):
        fig, ax = plt.subplots(figsize=(width + 2.2, height))
        pos = {name: (n.x, n.y) for name, n in scenario.nodes.items()}

        if highlight:
            ax.plot([pos[n][0] for n in highlight], [pos[n][1] for n in highlight],
                    color="#d0d0d0", linewidth=11, solid_capstyle="round", zorder=1)

        for group, shifted in _edge_groups(scenario.edges):
            e = group[0]
            p, q = pos[e.source], pos[e.target]
            # Unit vector pointing to the left of the travel direction.
            nx_, ny_ = -(q[1] - p[1]) / e.length_m, (q[0] - p[0]) / e.length_m
            shift = shifted * 0.055 * shortest
            p = (p[0] + nx_ * shift, p[1] + ny_ * shift)
            q = (q[0] + nx_ * shift, q[1] + ny_ * shift)
            code, colour, dashes = STYLES[e.terrain]
            ax.plot([p[0], q[0]], [p[1], q[1]], color=colour, linestyle=dashes,
                    linewidth=LINE_WIDTH, zorder=2)

            # Arrow heads show the allowed direction(s).
            for edge in group:
                a, b = (p, q) if edge.source == e.source else (q, p)
                ax.annotate("", xy=_point(a, b, 0.80), xytext=_point(a, b, 0.74),
                            arrowprops={"arrowstyle": "-|>", "color": INK, "lw": 0.8,
                                        "mutation_scale": 15, "shrinkA": 0, "shrinkB": 0},
                            zorder=3)

            # Text label in the middle of the edge. Shifted lines get it outside.
            # A blocked edge has the red X in the middle instead, with its label
            # beside the line (offset in points, further for steep edges because
            # the text is wider than it is tall).
            mx, my = _point(p, q, 0.5)
            mx, my = mx + nx_ * shift * 1.6, my + ny_ * shift * 1.6
            text = f"{code} {e.length_m:.1f} m"
            offset = (0.0, 0.0)
            if e.blocked:
                ax.plot(*_point(p, q, 0.5), marker="X", markersize=15, color=BLOCKED_RED,
                        markeredgecolor="white", markeredgewidth=1.2, zorder=4)
                text += "\nblocked"
                offset = (nx_ * 38, ny_ * 21)
            ax.annotate(text, (mx, my), xytext=offset, textcoords="offset points", fontsize=7,
                        color=INK, ha="center", va="center", zorder=5,
                        bbox={"boxstyle": "round,pad=0.2", "fc": "white", "ec": "none", "alpha": 0.92})

        m = scenario.mission
        for name, node in scenario.nodes.items():
            here = (node.x, node.y)
            if name == m.start:
                ax.plot(*here, "s", ms=23, mfc=INK, mec=INK, zorder=6)
                tag, text_colour = "START", "white"
            elif name == m.end:
                ax.plot(*here, "o", ms=27, mfc="white", mec=INK, mew=2, zorder=6)
                ax.plot(*here, "o", ms=19, mfc="white", mec=INK, mew=2, zorder=6)
                tag, text_colour = "END", INK
            elif name in m.waypoints:
                ax.plot(*here, "D", ms=21, mfc="#ffe08a", mec=INK, mew=2, zorder=6)
                tag, text_colour = "WAYPOINT", INK
            else:
                ax.plot(*here, "o", ms=18, mfc="white", mec=INK, mew=1.2, zorder=6)
                tag, text_colour = "", INK
            ax.text(*here, name, ha="center", va="center", fontsize=8, fontweight="bold",
                    color=text_colour, zorder=7)
            # offset is measured in points from the node, so it does not depend on map scale
            if tag:
                ax.annotate(tag, here, xytext=(13, 12), textcoords="offset points", fontsize=8,
                            fontweight="bold", color=INK, zorder=8,
                            bbox={"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none"})
            if node.label:
                ax.annotate(node.label, here, xytext=(13, -17), textcoords="offset points",
                            fontsize=8, color=INK, zorder=8,
                            bbox={"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none"})

        handles = [Line2D([], [], color=c, linestyle=d, linewidth=LINE_WIDTH, label=f"{code}  {t}")
                   for t, (code, c, d) in STYLES.items()]
        mark = {"linestyle": "none", "markeredgecolor": INK}
        handles += [
            Line2D([], [], marker="X", ms=11, linestyle="none", color=BLOCKED_RED, label="blocked edge"),
            Line2D([], [], marker="s", ms=11, markerfacecolor=INK, label="start", **mark),
            Line2D([], [], marker="o", ms=12, markerfacecolor="white", markeredgewidth=2.5,
                   label="end", **mark),
            Line2D([], [], marker="D", ms=10, markerfacecolor="#ffe08a", label="waypoint", **mark),
            Line2D([], [], marker=">", ms=8, markerfacecolor=INK, label="allowed direction", **mark),
        ]
        if highlight:
            handles.append(Line2D([], [], color="#d0d0d0", linewidth=9, label="highlighted route"))
        ax.legend(handles=handles, loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=False,
                  fontsize=8.5, handlelength=3.8, labelspacing=0.9)

        pad = 0.22 * shortest
        ax.set_xlim(min(xs) - pad, max(xs) + pad)
        ax.set_ylim(min(ys) - pad, max(ys) + pad)
        ax.set_aspect("equal", adjustable="box")  # 1 m looks the same in x and y
        ax.set_xlabel("x (m)", color=MUTED)
        ax.set_ylabel("y (m)", color=MUTED)
        ax.tick_params(colors=MUTED, labelsize=8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#c2c2c2")

        title = (f"Scenario {scenario.name}\n{SCENARIO_NOTE}\n"
                 f"budget {m.effort_budget_As:g} A·s, reserve {m.reserve_As:g} A·s, "
                 f"time limit {math.floor(m.time_limit_s)} s at {m.planned_speed_mps:g} m/s")
        ax.set_title(title, fontsize=9.5, color=INK, loc="left")

        out_stem.parent.mkdir(parents=True, exist_ok=True)
        paths = [out_stem.with_suffix(".svg"), out_stem.with_suffix(".png")]
        # Date: None keeps the creation time out of the file, again for reproducibility.
        fig.savefig(paths[0], bbox_inches="tight", metadata={"Date": None})
        fig.savefig(paths[1], bbox_inches="tight", dpi=170)
        plt.close(fig)
    return paths
