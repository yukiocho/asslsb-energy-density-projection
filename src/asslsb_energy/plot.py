"""Heatmap rendering and contour helpers.

This module is the only place in the package that imports matplotlib.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.figure import Figure
from matplotlib.ticker import MultipleLocator
from scipy.interpolate import interp1d

from .config import CellConfig

# === Default styling: matches legacy/original_heatmap.py ===
_HOT_PUNCH_STOPS: list[tuple[float, str]] = [
    (0.00, "#fdf2f2"),  # near-white pink
    (0.40, "#fca5a5"),  # light red
    (0.65, "#f43f5e"),  # vivid rose-red
    (0.85, "#dc2626"),  # strong red
    (1.00, "#b91c1c"),  # deep saturated red
]
HOT_PUNCH_CMAP = LinearSegmentedColormap.from_list("hot_punch", _HOT_PUNCH_STOPS)

DEFAULT_NORM = Normalize(vmin=-200, vmax=1300)
DEFAULT_CONTOUR_LEVELS: tuple[float, ...] = (300.0, 400.0, 500.0)
DEFAULT_CONTOUR_COLORS: tuple[str, ...] = ("#6c91bf", "#487ca0", "#2d5d73")
DEFAULT_LABEL_POSITIONS: tuple[tuple[float, float], ...] = (
    (15, 30), (17.5, 32.5), (20, 35),
)


def plot_heatmap(
    Z: np.ndarray,
    X: np.ndarray,
    P: np.ndarray,
    config: CellConfig,
    ax: Axes | None = None,
    *,
    levels: Sequence[float] = DEFAULT_CONTOUR_LEVELS,
    level_colors: Sequence = DEFAULT_CONTOUR_COLORS,
    label_positions: Sequence[tuple[float, float]] | None = DEFAULT_LABEL_POSITIONS,
    cmap: LinearSegmentedColormap = HOT_PUNCH_CMAP,
    norm: Normalize = DEFAULT_NORM,
    annotation: str | None = "Sulfur utilization = 90%",
    label_fontsize: float = 7,
    tick_fontsize: float = 6,
    clabel_fontsize: float = 6,
    annotation_fontsize: float = 7,
) -> Figure:
    """Render an energy-density heatmap with iso-energy contours.

    Defaults reproduce the legacy figure styling.

    Parameters
    ----------
    Z, X, P
        ``compute_energy_density`` output and the meshgrid axes used to
        produce it. ``X`` is cathode loading (mg/cm^2); ``P`` is sulfur
        weight ratio (%).
    config
        Cell configuration (currently informational; reserved for future use).
    ax
        Matplotlib axes to draw into. If ``None``, a new figure is created.
    """
    plt.rcParams["font.family"] = "Arial"
    plt.rcParams["axes.labelsize"] = label_fontsize
    plt.rcParams["xtick.labelsize"] = tick_fontsize
    plt.rcParams["ytick.labelsize"] = tick_fontsize

    if ax is None:
        fig, ax = plt.subplots(figsize=(2.45, 2.355))
    else:
        fig = ax.figure

    # Filled background
    ax.contourf(X, P, Z, levels=1000, cmap=cmap, norm=norm)

    # Iso-energy contours. Manual label positions are used when provided
    # (legacy paper-figure path); otherwise matplotlib auto-places labels,
    # which is the right behavior for the >3-level streamlit view.
    for i, (level, color) in enumerate(zip(levels, level_colors)):
        cs = ax.contour(X, P, Z, levels=[level], colors=color, linewidths=1.0)
        clabel_kwargs = dict(fmt=f"{int(level)} Wh/kg", colors=color, fontsize=clabel_fontsize)
        if label_positions is not None and i < len(label_positions):
            clabel_kwargs["manual"] = [label_positions[i]]
        ax.clabel(cs, **clabel_kwargs)

    # Axis formatting (matches legacy)
    ax.set_xlabel("Total cathode loading (mg/cm²)", fontsize=label_fontsize, labelpad=4)
    ax.set_ylabel("Sulfur weight ratio (%)", fontsize=label_fontsize, labelpad=7)
    ax.tick_params(labelsize=tick_fontsize, direction="in", width=0.5)
    ax.tick_params(axis="x", which="both", pad=3)
    ax.tick_params(axis="y", which="both", pad=2)
    ax.xaxis.set_minor_locator(MultipleLocator(5))
    ax.yaxis.set_minor_locator(MultipleLocator(5))
    ax.tick_params(axis="both", which="minor", direction="in", width=0.5, length=2)
    for spine in ax.spines.values():
        spine.set_linewidth(0.5)
    ax.tick_params(width=0.5, direction="in")

    if annotation:
        ax.text(
            0.98, 0.97,
            annotation,
            ha="right", va="top",
            fontsize=annotation_fontsize,
            color="white",
            transform=ax.transAxes,
        )

    fig.tight_layout()
    return fig


def find_isocontour_points(
    Z: np.ndarray,
    X: np.ndarray,
    P: np.ndarray,
    level: float,
    y_targets: Sequence[float],
) -> list[tuple[float, float]]:
    """Find ``(x, y)`` crossings of the ``level`` iso-contour at each ``y`` in ``y_targets``.

    Returns one ``(x, y)`` tuple per requested ``y``. If the contour cannot be
    extracted or no single segment spans all requested ``y`` values, returns
    an empty list. Uses an off-screen axes to extract contour vertices and
    closes it before returning.
    """
    targets = list(y_targets)
    if not targets:
        return []

    fig, ax = plt.subplots()
    try:
        cs = ax.contour(X, P, Z, levels=[level], colors="none")
        # cs.allsegs[i] is the list of polyline arrays at levels[i].
        segments = cs.allsegs[0] if getattr(cs, "allsegs", None) else []
    finally:
        plt.close(fig)

    if not segments:
        return []

    y_min, y_max = min(targets), max(targets)
    for seg in segments:
        if seg.size == 0:
            continue
        xs, ys = seg[:, 0], seg[:, 1]
        if ys.min() <= y_min and ys.max() >= y_max:
            f_interp = interp1d(ys, xs, bounds_error=False)
            return [(float(f_interp(y)), float(y)) for y in targets]
    return []
