"""The predicted-versus-reference figures (configs/evaluator.yaml, "prediction").

Two figures:
  per segment   measured charge of a 10 s segment against the frozen model's
                prediction, one panel per terrain
  per route     reference route cost against predicted route cost, one panel per
                mission (constructed scenarios, not real geographic paths)

In both, a point on the dashed line y = x is predicted exactly. All panels of a
figure share the same limits, so distances from the line can be compared.
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to files only; no window is opened
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from qff.figures import INK, MUTED, STYLES  # noqa: E402
from qff.scenarios import SCENARIO_NOTE, TERRAINS  # noqa: E402

GRID, AXIS, OTHER_ROUTE = "#ececec", "#c2c2c2", "#a8a8a8"
# colour AND shape per configuration, so the plot also reads without colour
RETURNED = {  # configuration: (label, marker, colour, size)
    "simple_reference": ("distance reference", "s", "#257de0", 190),
    "classical_control": ("exact search, predicted costs", "o", "#f47230", 90),
    "proposed": ("QAOA, predicted costs (any seed)", "X", "#00b894", 45),
}
RC = {"svg.hashsalt": "qff", "font.family": "DejaVu Sans"}


def _dress(ax, low: float, high: float) -> None:
    """The same limits on both axes, the line y = x, and a quiet grid."""
    ax.plot([low, high], [low, high], color=MUTED, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
    ax.set_xlim(low, high)
    ax.set_ylim(low, high)
    ax.set_aspect("equal", adjustable="box")
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)


def _limits(values: pd.Series) -> tuple[float, float]:
    low, high = float(values.min()), float(values.max())
    pad = 0.07 * (high - low) if high > low else 1.0
    return max(0.0, low - pad), high + pad


def _save(fig, out_stem: Path) -> list[Path]:
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    paths = [out_stem.with_suffix(".svg"), out_stem.with_suffix(".png")]
    # Date: None keeps the creation time out of the file, so it can be reproduced
    fig.savefig(paths[0], metadata={"Date": None})
    fig.savefig(paths[1], dpi=170)
    plt.close(fig)
    return paths


def _error_line(summary: pd.DataFrame, model: str, subset: str, terrain: str) -> str:
    row = summary[(summary["model"] == model) & (summary["subset"] == subset)
                  & (summary["terrain"] == terrain)]
    if row.empty:
        return f"{subset}: no segment"
    r = row.iloc[0]
    return (f"{subset}: MAE {r['MAE_mean']:.2f}, RMSE {r['RMSE_mean']:.2f}, "
            f"n = {int(r['n'])}")


def draw_segment_plot(predictions: pd.DataFrame, summary: pd.DataFrame, model: str,
                      subsets: list[str], title: str, out_stem: Path) -> list[Path]:
    """Measured (x) against predicted (y) charge, one panel per terrain."""
    predicted = f"predicted_{model}"
    low, high = _limits(pd.concat([predictions["charge_As"], predictions[predicted]]))
    with plt.rc_context(RC):
        fig, axes = plt.subplots(2, 3, figsize=(11, 8.4))
        panels = list(axes.flat)
        for ax, terrain in zip(panels, TERRAINS):
            _, colour, _ = STYLES[terrain]
            own = predictions[predictions["terrain"] == terrain]
            _dress(ax, low, high)
            for moving, face, edge in ((True, colour, "white"), (False, "none", colour)):
                part = own[own["moving"] == moving]
                ax.scatter(part["charge_As"], part[predicted], s=28, facecolors=face,
                           edgecolors=edge, linewidths=0.7 if moving else 1.1, zorder=3)
            lines = [_error_line(summary, model, s, terrain) for s in subsets]
            ax.set_title(terrain + "\n" + "\n".join(lines), fontsize=8.5, color=INK, loc="left")
            ax.set_xlabel("measured charge (A·s, presumed)", fontsize=8, color=MUTED)
            ax.set_ylabel("predicted charge (A·s, presumed)", fontsize=8, color=MUTED)

        # the sixth panel holds the legend and the numbers over all terrains
        legend = panels[len(TERRAINS)]
        legend.axis("off")
        handles = [Line2D([], [], marker="o", linestyle="none", ms=7, mfc=STYLES[t][1],
                          mec=STYLES[t][1], label=t) for t in TERRAINS]
        if predictions["moving"].any():
            handles.append(Line2D([], [], marker="o", linestyle="none", ms=7, mfc=MUTED,
                                  mec=MUTED, label="filled: moving segment"))
        if not predictions["moving"].all():
            handles.append(Line2D([], [], marker="o", linestyle="none", ms=7, mfc="none",
                                  mec=MUTED, label="hollow: not moving"))
        handles.append(Line2D([], [], color=MUTED, linestyle=(0, (4, 3)),
                              label="predicted = measured"))
        legend.legend(handles=handles, loc="upper left", frameon=False, fontsize=8.5)
        overall = "\n".join(_error_line(summary, model, s, "ALL") for s in subsets)
        legend.text(0.02, 0.18, f"All terrains\n{overall}\n\nMAE, RMSE in A·s: mean over\n"
                    "seeds of the per-seed errors.\nPoints: mean prediction over seeds.",
                    fontsize=8.5, color=INK, va="center", transform=legend.transAxes)
        fig.suptitle(title, fontsize=11, color=INK, x=0.02, ha="left")
        fig.tight_layout(rect=(0, 0, 1, 0.96), h_pad=2.0, w_pad=1.5)
        return _save(fig, out_stem)


def draw_route_plot(points: pd.DataFrame, title: str, out_stem: Path) -> list[Path]:
    """Reference (x) against predicted (y) cost of every route, one panel per mission."""
    missions = list(dict.fromkeys(points["mission"]))
    low, high = _limits(pd.concat([points["reference_cost_As"], points["predicted_cost_As"]]))
    columns = 2 if len(missions) <= 4 else 3
    rows = math.ceil(len(missions) / columns)
    with plt.rc_context(RC):
        height = 3.6 * rows + 1.9
        fig, axes = plt.subplots(rows, columns, figsize=(3.9 * columns, height), squeeze=False)
        for ax in axes.flat[len(missions):]:
            ax.axis("off")
        used = set()
        for ax, mission in zip(axes.flat, missions):
            own = points[points["mission"] == mission]
            _dress(ax, low, high)
            ax.scatter(own["reference_cost_As"], own["predicted_cost_As"], s=22,
                       color=OTHER_ROUTE, edgecolors="white", linewidths=0.6, zorder=2)
            for configuration, (_, marker, colour, size) in RETURNED.items():
                # returned_by is a space separated list of configuration names
                marked = own[[configuration in str(v).split() for v in own["returned_by"]]]
                if len(marked):
                    used.add(configuration)
                    ax.scatter(marked["reference_cost_As"], marked["predicted_cost_As"],
                               s=size, marker=marker, facecolors=colour, edgecolors="white",
                               linewidths=0.8, zorder=3)
            budget = own["usable_budget_As"].iloc[0]
            ax.set_title(f"{mission}\nusable budget {budget:g} A·s", fontsize=8.5, color=INK,
                         loc="left")
            ax.set_xlabel("reference route cost (A·s, presumed)", fontsize=8, color=MUTED)
            ax.set_ylabel("predicted route cost (A·s, presumed)", fontsize=8, color=MUTED)
        handles = [Line2D([], [], marker="o", linestyle="none", ms=6, color=OTHER_ROUTE,
                          label="route within the time limit")]
        handles += [Line2D([], [], marker=m, linestyle="none", ms=9, color=c,
                           label=f"returned by: {label}")
                    for key, (label, m, c, _) in RETURNED.items() if key in used]
        handles.append(Line2D([], [], color=MUTED, linestyle=(0, (4, 3)),
                              label="predicted = reference"))
        fig.legend(handles=handles, loc="lower left", frameon=False, fontsize=8.5, ncols=2)
        fig.suptitle(f"{title}\n{SCENARIO_NOTE}", fontsize=10, color=INK, x=0.02, ha="left")
        fig.tight_layout(rect=(0, 1.1 / height, 1, 1 - 0.2 / height), h_pad=1.8)
        return _save(fig, out_stem)
