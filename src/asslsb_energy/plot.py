"""Heatmap rendering and contour helpers.

This module is the only place in the package that imports matplotlib.
"""
from __future__ import annotations

import dataclasses
from typing import Iterable, Sequence

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.figure import Figure
from matplotlib.ticker import MultipleLocator
from scipy.interpolate import interp1d

from .composition import CathodeComposition
from .config import CellConfig
from .model import (
    MassBreakdown,
    VolumeBreakdown,
    compute_cell_metrics,
    compute_energy_density,
)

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


# ============================================================
# Phase 4 — additional outputs
# ============================================================

# Stable color palette across mass / volume / sensitivity / comparison
# panels so a reader can match a component visually across plots.
_COMPONENT_COLORS: dict[str, str] = {
    "cathode":      "#ef4444",  # red
    "anode":        "#f59e0b",  # amber
    "se_separator": "#3b82f6",  # blue
    "cu":           "#a16207",  # copper
    "al":           "#9ca3af",  # aluminum gray
    "bipolar":      "#6b7280",  # darker gray
    "pouch":        "#14b8a6",  # teal
}

_COMPONENT_DISPLAY: dict[str, str] = {
    "cathode":      "Cathode composite",
    "anode":        "Anode (Li / alloy)",
    "se_separator": "SE separator",
    "cu":           "Cu foil",
    "al":           "Al foil",
    "bipolar":      "Bipolar plate",
    "pouch":        "Pouch material",
}


def _plot_breakdown_bar(
    parts: dict[str, float],
    *,
    unit: str,
    title: str | None,
    ax: Axes | None,
) -> Figure:
    """Shared horizontal-bar renderer for mass and volume breakdowns.

    Drops zero-valued components so a non-bipolar config doesn't show an
    empty "Bipolar plate" row, etc. Bars sorted descending by value.
    """
    items = [(k, v) for k, v in parts.items() if v > 0.0]
    items.sort(key=lambda kv: kv[1], reverse=True)
    labels = [_COMPONENT_DISPLAY.get(k, k) for k, _ in items]
    values = [v for _, v in items]
    colors = [_COMPONENT_COLORS.get(k, "#9ca3af") for k, _ in items]
    total = sum(values)

    if ax is None:
        fig, ax = plt.subplots(figsize=(7, 0.5 + 0.5 * len(items)))
    else:
        fig = ax.figure

    ys = np.arange(len(labels))
    bars = ax.barh(ys, values, color=colors, edgecolor="white", linewidth=0.5)
    ax.set_yticks(ys)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlabel(unit)
    if title is not None:
        ax.set_title(title)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    pad = max(values) * 0.01 if values else 0.0
    for bar, v in zip(bars, values):
        ax.text(
            v + pad, bar.get_y() + bar.get_height() / 2,
            f"  {v:.2f} ({v / total * 100:.0f}%)" if total > 0 else f"  {v:.2f}",
            va="center", fontsize=9,
        )
    if values:
        # Headroom for the value annotations.
        ax.set_xlim(0, max(values) * 1.25)
    fig.tight_layout()
    return fig


def plot_mass_breakdown(
    breakdown: MassBreakdown,
    ax: Axes | None = None,
    *,
    title: str | None = "Cell mass breakdown",
) -> Figure:
    """Horizontal bar chart of per-component cell mass (grams).

    Components with zero mass (e.g. ``cu``/``al`` in a bipolar stack) are
    dropped so the figure stays compact. Annotated with absolute mass and
    fraction of total. Sum of bars equals ``breakdown.total``.
    """
    return _plot_breakdown_bar(
        breakdown.as_dict(drop_zero=False),
        unit="Mass (g)",
        title=title,
        ax=ax,
    )


def plot_volume_breakdown(
    breakdown: VolumeBreakdown,
    ax: Axes | None = None,
    *,
    title: str | None = "Cell volume breakdown",
) -> Figure:
    """Horizontal bar chart of per-component cell volume (cm³).

    Cathode entry is the *occupied* (post-porosity) volume."""
    return _plot_breakdown_bar(
        breakdown.as_dict(drop_zero=False),
        unit="Volume (cm³)",
        title=title,
        ax=ax,
    )


# Default parameter list for the tornado plot. Picked to span the
# operating point + the most consequential CellConfig knobs. Operating-
# point names match the function-arg names of ``compute_energy_density``.
DEFAULT_SENSITIVITY_PARAMS: tuple[str, ...] = (
    "thickness_um",
    "w_sulfur",
    "cathode_loading_mg_cm2",
    "voltage_v",
    "sulfur_utilization",
    "anode_np_ratio",
    "n_cathode_layers",
    "electrolyte_density_g_cm3",
    "cu_thickness_cm",
    "al_thickness_cm",
    "pouch_thickness_cm",
)


def _evaluate_with_perturbation(
    config: CellConfig,
    operating_point: tuple[float, float, float],
    parameter: str,
    factor: float,
) -> float:
    """Evaluate Wh/kg with a single parameter scaled by ``factor``."""
    thickness, w_sulfur, loading = operating_point
    if parameter == "thickness_um":
        return float(compute_energy_density(thickness * factor, w_sulfur, loading, config))
    if parameter == "w_sulfur":
        return float(compute_energy_density(thickness, w_sulfur * factor, loading, config))
    if parameter == "cathode_loading_mg_cm2":
        return float(compute_energy_density(thickness, w_sulfur, loading * factor, config))
    if not hasattr(config, parameter):
        raise ValueError(
            f"unknown parameter {parameter!r}; expected an operating-point "
            f"name (thickness_um / w_sulfur / cathode_loading_mg_cm2) or a "
            f"numeric CellConfig field"
        )
    current = getattr(config, parameter)
    new_value: float | int = current * factor
    # Integer-typed fields (n_cathode_layers etc.) need an int; round and
    # clamp to >= 1 so a -20% perturbation of "40 layers" gives 32, not 32.0.
    if isinstance(current, int) and not isinstance(current, bool):
        new_value = max(1, int(round(new_value)))
    new_config = dataclasses.replace(config, **{parameter: new_value})
    return float(compute_energy_density(thickness, w_sulfur, loading, new_config))


def plot_sensitivity(
    config: CellConfig,
    operating_point: tuple[float, float, float],
    parameters: Sequence[str] | None = None,
    *,
    fractional_perturbation: float = 0.20,
    ax: Axes | None = None,
    title: str | None = None,
) -> Figure:
    """Tornado plot of Wh/kg sensitivity to ±X% perturbations.

    Each parameter is scaled by ``(1 - p)`` and ``(1 + p)`` (default p=0.20)
    relative to its baseline value. Bars are ranked by the larger of the
    two |Δ Wh/kg| arms, so the most-influential parameter is at the top.
    Operating-point names (``thickness_um``, ``w_sulfur``,
    ``cathode_loading_mg_cm2``) and any numeric ``CellConfig`` field are
    valid parameter names.
    """
    if parameters is None:
        parameters = DEFAULT_SENSITIVITY_PARAMS
    p = float(fractional_perturbation)
    baseline = float(compute_energy_density(*operating_point, config))

    rows: list[tuple[str, float, float]] = []
    for param in parameters:
        try:
            low = _evaluate_with_perturbation(config, operating_point, param, 1.0 - p)
            high = _evaluate_with_perturbation(config, operating_point, param, 1.0 + p)
        except (ValueError, TypeError):
            # Skip parameters that don't accept the perturbed value (e.g.
            # int field rounding to zero, validation rejecting it).
            continue
        rows.append((param, low - baseline, high - baseline))
    # Sort: smallest impact at the bottom, largest at the top (matplotlib
    # plots barh from bottom up, so we reverse here for visual order).
    rows.sort(key=lambda r: max(abs(r[1]), abs(r[2])))

    labels = [r[0] for r in rows]
    lows = [r[1] for r in rows]
    highs = [r[2] for r in rows]

    if ax is None:
        # Minimum height of ~2.5 inches so title + xlabel + legend always
        # fit; grow with row count for many-parameter plots.
        height = max(2.5, 0.4 + 0.45 * len(rows))
        fig, ax = plt.subplots(figsize=(7, height))
    else:
        fig = ax.figure

    ys = np.arange(len(rows))
    ax.barh(ys, lows,  color="#3b82f6", height=0.7, label=f"−{int(p * 100)}%")
    ax.barh(ys, highs, color="#ef4444", height=0.7, label=f"+{int(p * 100)}%")
    ax.axvline(0, color="black", linewidth=0.7)
    ax.set_yticks(ys)
    ax.set_yticklabels(labels)
    ax.set_xlabel(f"Δ Wh/kg from baseline ({baseline:.0f} Wh/kg)")
    ax.set_title(title or f"Sensitivity (±{int(p * 100)}% perturbation)")
    ax.legend(loc="lower right", fontsize=9)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    return fig


def plot_comparison(
    configs: Sequence[tuple[str, CellConfig]],
    operating_point: tuple[float, float, float],
    *,
    metrics: Sequence[str] = ("gravimetric_wh_kg", "volumetric_wh_l"),
    composition: CathodeComposition | float | None = None,
    ax: Axes | None = None,
    title: str | None = None,
) -> Figure:
    """Side-by-side bar chart of selected metrics across multiple cell configs.

    Pass a list of ``(label, CellConfig)`` pairs and the same operating
    point used in ``compute_cell_metrics``; the chart shows one bar per
    config per metric. Default metrics are gravimetric and volumetric Wh
    densities; pass any ``CellMetrics`` field name.
    """
    if not configs:
        raise ValueError("configs must contain at least one (label, CellConfig)")

    thickness, w_sulfur, loading = operating_point
    comp = composition if composition is not None else w_sulfur

    labels = [c[0] for c in configs]
    results = [
        compute_cell_metrics(thickness, comp, loading, c[1]) for c in configs
    ]

    n_metrics = len(metrics)
    if ax is None:
        fig, axes = plt.subplots(
            1, n_metrics, figsize=(4.0 * n_metrics, 4.0), squeeze=False
        )
        axes_list = list(axes[0])
    else:
        fig = ax.figure
        axes_list = [ax]
        if n_metrics > 1:
            raise ValueError(
                "passing `ax` only supports a single metric; "
                "pass `metrics=(...,)` with one entry"
            )

    pretty_metric = {
        "gravimetric_wh_kg": "Wh/kg (cell)",
        "volumetric_wh_l": "Wh/L (cell)",
        "pack_gravimetric_wh_kg": "Wh/kg (pack)",
        "pack_volumetric_wh_l": "Wh/L (pack)",
        "energy_wh": "Energy (Wh)",
        "total_mass_g": "Mass (g)",
        "total_volume_cm3": "Volume (cm³)",
    }
    bar_colors = plt.cm.Set2(np.linspace(0, 1, len(labels)))

    for a, metric in zip(axes_list, metrics):
        values = [float(getattr(r, metric)) for r in results]
        bars = a.bar(np.arange(len(labels)), values, color=bar_colors,
                     edgecolor="white", linewidth=0.5)
        a.set_xticks(np.arange(len(labels)))
        a.set_xticklabels(labels, rotation=20, ha="right")
        a.set_ylabel(pretty_metric.get(metric, metric.replace("_", " ")))
        a.spines["top"].set_visible(False)
        a.spines["right"].set_visible(False)
        for bar, v in zip(bars, values):
            a.text(
                bar.get_x() + bar.get_width() / 2,
                v + max(values) * 0.01,
                f"{v:.0f}",
                ha="center", va="bottom", fontsize=9,
            )
        if values:
            a.set_ylim(0, max(values) * 1.15)

    if title:
        fig.suptitle(title)
    fig.tight_layout()
    return fig


def plot_pareto(
    config: CellConfig,
    operating_point: tuple[float, float, float],
    parameter: str,
    values: Iterable[float],
    *,
    ax: Axes | None = None,
    label: str | None = None,
    title: str | None = None,
    annotate: bool = True,
) -> Figure:
    """Pareto sweep: Wh/L vs. Wh/kg as ``parameter`` varies over ``values``.

    Operating-point names (``thickness_um``, ``w_sulfur``,
    ``cathode_loading_mg_cm2``) sweep that input directly; any other name
    is treated as a ``CellConfig`` field and overridden via
    ``dataclasses.replace``. Each point is annotated with the swept value.
    """
    thickness, w_sulfur, loading = operating_point
    grav: list[float] = []
    vol: list[float] = []
    used_values: list[float] = []
    for v in values:
        if parameter == "thickness_um":
            t, w, l, cfg = float(v), w_sulfur, loading, config
        elif parameter == "w_sulfur":
            t, w, l, cfg = thickness, float(v), loading, config
        elif parameter == "cathode_loading_mg_cm2":
            t, w, l, cfg = thickness, w_sulfur, float(v), config
        else:
            if not hasattr(config, parameter):
                raise ValueError(f"unknown parameter {parameter!r}")
            new_value = v
            current = getattr(config, parameter)
            if isinstance(current, int) and not isinstance(current, bool):
                new_value = int(round(v))
            cfg = dataclasses.replace(config, **{parameter: new_value})
            t, w, l = thickness, w_sulfur, loading
        m = compute_cell_metrics(t, w, l, cfg)
        grav.append(float(m.gravimetric_wh_kg))
        vol.append(float(m.volumetric_wh_l))
        used_values.append(float(v))

    if ax is None:
        fig, ax = plt.subplots(figsize=(6, 5))
    else:
        fig = ax.figure

    ax.plot(grav, vol, "-o", color="#22c55e",
            markeredgecolor="white", markeredgewidth=1.0,
            label=label or f"sweep over {parameter}")
    if annotate:
        for x, y, v in zip(grav, vol, used_values):
            ax.annotate(
                f"{v:g}", (x, y),
                fontsize=8, alpha=0.7,
                xytext=(4, 4), textcoords="offset points",
            )
    ax.set_xlabel("Gravimetric energy density (Wh/kg)")
    ax.set_ylabel("Volumetric energy density (Wh/L)")
    ax.set_title(title or f"Pareto sweep: {parameter}")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if label:
        ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    return fig
