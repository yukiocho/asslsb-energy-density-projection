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
from matplotlib.ticker import AutoMinorLocator, MultipleLocator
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


def _apply_box_frame(
    ax: Axes,
    *,
    x_minor: bool = True,
    y_minor: bool = True,
) -> None:
    """Apply paper-figure box styling: 4 spines visible, ticks facing
    inside, optional minor ticks. Matches the heatmap's look so the new
    Phase-4 panels feel like part of the same figure family.
    """
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(0.7)
    ax.tick_params(
        which="both", direction="in", width=0.7,
        top=True, right=True, bottom=True, left=True,
    )
    if x_minor:
        ax.xaxis.set_minor_locator(AutoMinorLocator())
    if y_minor:
        ax.yaxis.set_minor_locator(AutoMinorLocator())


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
    # Box frame: minor ticks make sense on the numeric x-axis only;
    # categorical y-axis would just produce noise.
    _apply_box_frame(ax, x_minor=True, y_minor=False)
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


# Realistic per-parameter sensitivity ranges. Each entry is
# ``(low_value, high_value, display_label)`` — the bars in the tornado
# plot show Wh/kg with the parameter set to the low / high value
# (absolute, not multiplicative). Replaces the old ±X% perturbation
# default, which was misleading for parameters with hard physical
# bounds (sulfur_utilization ≤ 1.0) or low integer counts (n_layers).
DEFAULT_SENSITIVITY_RANGES: dict[str, tuple[float, float, str]] = {
    "thickness_um":              (10.0,    100.0,  "Electrolyte thickness (μm)"),
    "w_sulfur":                  (0.20,    0.70,   "Sulfur weight ratio"),
    "cathode_loading_mg_cm2":    (10.0,    40.0,   "Cathode loading (mg/cm²)"),
    "voltage_v":                 (1.5,     2.0,    "Average voltage (V)"),
    "sulfur_utilization":        (0.70,    1.00,   "Active utilization"),
    "anode_np_ratio":            (1.0,     2.5,    "N/P ratio"),
    "n_cathode_layers":          (1,       50,     "Cathode layer count"),
    # `separator_density` and `catholyte_density` are *virtual* sweep
    # parameters: they don't correspond directly to CellConfig fields.
    # `_evaluate_at` recognizes them and updates both the bare-float
    # field AND clears the Electrolyte object so the override actually
    # takes effect (the `effective_*_density_g_cm3` property prefers
    # the Electrolyte instance when one is set, which is always the
    # case when the streamlit app builds the config).
    "separator_density":         (1.20,    5.10,   "Separator SE density (g/cm³)"),
    "catholyte_density":         (1.20,    5.10,   "Catholyte density (g/cm³)"),
    # cu/al/pouch thicknesses are stored on CellConfig in cm (the model's
    # native unit). The (low, high) values here are also in cm — but the
    # marker annotations and y-axis label are displayed in μm via
    # DEFAULT_SENSITIVITY_DISPLAY_SCALES below, since μm is the unit
    # researchers actually quote in papers.
    "cu_thickness_cm":           (1e-4,    50e-4,  "Cu foil thickness (μm)"),
    "al_thickness_cm":           (5e-4,    50e-4,  "Al foil thickness (μm)"),
    "pouch_thickness_cm":        (50e-4,   500e-4, "Pouch material thickness (μm)"),
    "cathode_porosity":          (0.05,    0.25,   "Cathode porosity"),
}


# Optional per-parameter display scaling for the marker annotations.
# Maps parameter name -> (multiplier, unit_label). When a parameter has
# an entry here, sweep values are multiplied by `multiplier` before
# being formatted into the in-figure label, so e.g. cm-stored foil
# thicknesses can render as "1", "5", "50" (μm) instead of "1e-4",
# "5e-4", "5e-3" (cm). The underlying value passed to the model is
# unchanged — this is presentation only.
DEFAULT_SENSITIVITY_DISPLAY_SCALES: dict[str, tuple[float, str]] = {
    "cu_thickness_cm":    (1e4, "μm"),  # cm → μm
    "al_thickness_cm":    (1e4, "μm"),
    "pouch_thickness_cm": (1e4, "μm"),
}


def _fmt_param_value(v: float) -> str:
    """Compact value formatter for in-figure annotations.

    Picks 0-3 decimal digits depending on the magnitude so that 0.05,
    1.7, 25, and 100 all render cleanly. Scientific notation is used
    for sub-0.01 values (foil thicknesses are measured in cm here, so
    1e-3 etc. show up).
    """
    if v == int(v):
        return f"{int(v)}"
    av = abs(v)
    if av >= 100:
        return f"{v:.0f}"
    if av >= 10:
        return f"{v:.1f}"
    if av >= 1:
        return f"{v:.2f}"
    if av >= 0.01:
        return f"{v:.3g}"
    return f"{v:.1e}"

# Kept for backward compatibility with anything still importing the old
# tuple-of-names. Mirrors DEFAULT_SENSITIVITY_RANGES' keys.
DEFAULT_SENSITIVITY_PARAMS: tuple[str, ...] = tuple(DEFAULT_SENSITIVITY_RANGES.keys())


def _get_param_baseline(
    config: CellConfig,
    operating_point: tuple[float, float, float],
    parameter: str,
) -> float:
    """Return the *baseline* value of a parameter — what its current
    value would be at this op + config. Operating-point variables come
    from the op tuple; everything else is a ``CellConfig`` field."""
    thickness, w_sulfur, loading = operating_point
    if parameter == "thickness_um":
        return float(thickness)
    if parameter == "w_sulfur":
        return float(w_sulfur)
    if parameter == "cathode_loading_mg_cm2":
        return float(loading)
    return float(getattr(config, parameter))


def _evaluate_at(
    config: CellConfig,
    operating_point: tuple[float, float, float],
    parameter: str,
    value: float,
    *,
    metric: str = "gravimetric_wh_kg",
) -> float:
    """Evaluate the requested energy-density metric with ``parameter``
    set to the absolute ``value``.

    ``metric`` selects gravimetric (``"gravimetric_wh_kg"``, the default —
    Wh/kg) or volumetric (``"volumetric_wh_l"`` — Wh/L) energy density.
    Volumetric goes through ``compute_cell_metrics`` since it needs the
    full volume bookkeeping.
    """
    thickness, w_sulfur, loading = operating_point
    if parameter == "thickness_um":
        t, w, l, cfg = float(value), w_sulfur, loading, config
    elif parameter == "w_sulfur":
        t, w, l, cfg = thickness, float(value), loading, config
    elif parameter == "cathode_loading_mg_cm2":
        t, w, l, cfg = thickness, w_sulfur, float(value), config
    elif parameter == "separator_density":
        # Virtual sweep target: SE separator film density. We must clear
        # `electrolyte` so the bare-float field has effect — the property
        # `effective_electrolyte_density_g_cm3` prefers the Electrolyte
        # instance when one is set, which silently nullifies any sweep
        # of the bare field.
        cfg = dataclasses.replace(
            config,
            electrolyte_density_g_cm3=float(value),
            electrolyte=None,
        )
        t, w, l = thickness, w_sulfur, loading
    elif parameter == "catholyte_density":
        # Same trick for the catholyte (the SE mixed inside the
        # composite cathode). `effective_catholyte_density_g_cm3`
        # prefers `catholyte` when set, so we clear it.
        cfg = dataclasses.replace(
            config,
            catholyte_density_g_cm3=float(value),
            catholyte=None,
        )
        t, w, l = thickness, w_sulfur, loading
    else:
        if not hasattr(config, parameter):
            raise ValueError(
                f"unknown parameter {parameter!r}; expected an operating-point "
                f"name (thickness_um / w_sulfur / cathode_loading_mg_cm2) or a "
                f"numeric CellConfig field"
            )
        current = getattr(config, parameter)
        new_value: float | int = value
        if isinstance(current, int) and not isinstance(current, bool):
            new_value = max(1, int(round(value)))
        cfg = dataclasses.replace(config, **{parameter: new_value})
        t, w, l = thickness, w_sulfur, loading

    if metric == "gravimetric_wh_kg":
        return float(compute_energy_density(t, w, l, cfg))
    if metric == "volumetric_wh_l":
        return float(compute_cell_metrics(t, w, l, cfg).volumetric_wh_l)
    raise ValueError(
        f"unknown metric {metric!r}; expected 'gravimetric_wh_kg' or "
        f"'volumetric_wh_l'"
    )


def plot_sensitivity(
    config: CellConfig,
    operating_point: tuple[float, float, float],
    parameters: Sequence[str] | None = None,
    *,
    parameter_ranges: dict[str, tuple[float, float]] | None = None,
    n_points: int = 11,
    metric: str = "gravimetric_wh_kg",
    xlim: tuple[float, float] | None = None,
    ax: Axes | None = None,
    title: str | None = None,
) -> Figure:
    """Sensitivity plot — for each parameter, sweep ``n_points`` evenly
    across its realistic ``(low, high)`` range and plot the change in
    the chosen energy-density metric (Wh/kg or Wh/L) from baseline as a
    connected sequence of markers per row.

    Parameters
    ----------
    metric
        Either ``"gravimetric_wh_kg"`` (default — Wh/kg) or
        ``"volumetric_wh_l"`` (Wh/L).
    xlim
        Optional ``(lo, hi)`` x-axis clamp in Δ-metric units. If
        omitted, matplotlib auto-scales to the data extent. Applied
        AFTER ``tight_layout`` so the figure margins are stable
        regardless of how narrow the user clamps the range.

    Each marker is annotated with the parameter value used, so the
    reader can read the rate of change directly (e.g. how much Wh/kg is
    gained going from sulfur 0.30 → 0.35 vs 0.65 → 0.70). Markers are
    colored on a blue→red gradient: leftmost (blue) = parameter at its
    low value, rightmost (red) = high value.

    Rows are sorted bottom-up by the maximum |Δ| any sweep point
    reaches — most-sensitive parameters at the top. Bar lengths are
    NOT directly comparable across parameters (each knob moves through
    a different absolute range); within a row the spacing exposes
    non-linearity (uneven marker spacing along x = non-linear response).
    """
    if metric not in ("gravimetric_wh_kg", "volumetric_wh_l"):
        raise ValueError(
            f"metric must be 'gravimetric_wh_kg' or 'volumetric_wh_l'; "
            f"got {metric!r}"
        )

    ranges: dict[str, tuple[float, float, str]] = dict(DEFAULT_SENSITIVITY_RANGES)
    if parameter_ranges:
        for k, (lo, hi) in parameter_ranges.items():
            display = ranges.get(k, (0.0, 0.0, k))[2]
            ranges[k] = (float(lo), float(hi), display)

    if parameters is None:
        params = list(ranges.keys())
    else:
        params = list(parameters)

    if metric == "gravimetric_wh_kg":
        baseline = float(compute_energy_density(*operating_point, config))
        unit_label = "Wh/kg"
    else:
        baseline = float(
            compute_cell_metrics(*operating_point, config).volumetric_wh_l
        )
        unit_label = "Wh/L"

    rows: list[tuple[str, np.ndarray, np.ndarray, str]] = []
    for param in params:
        if param not in ranges:
            continue
        lo_val, hi_val, display = ranges[param]
        x_vals = np.linspace(float(lo_val), float(hi_val), n_points)
        try:
            y_vals = np.array([
                _evaluate_at(
                    config, operating_point, param, float(x), metric=metric,
                ) - baseline
                for x in x_vals
            ])
        except (ValueError, TypeError):
            continue
        rows.append((param, x_vals, y_vals, display))

    # Sort smallest-impact at the bottom, largest at the top.
    rows.sort(key=lambda r: max(abs(r[2].max()), abs(r[2].min())))

    if ax is None:
        height = max(3.5, 0.6 + 0.65 * len(rows))
        fig, ax = plt.subplots(figsize=(10.0, height))
    else:
        fig = ax.figure

    for i, (param, x_vals, y_vals, _display) in enumerate(rows):
        # Connecting line through the sweep — lets the reader trace the
        # response from low → high parameter value. clip_on=True so a
        # narrow xlim cleanly hides off-range segments instead of
        # rendering them in the figure margin.
        ax.plot(
            y_vals, np.full_like(y_vals, i, dtype=float),
            "-", color="lightgray", linewidth=0.8, zorder=1,
            clip_on=True,
        )
        # Markers colored on a coolwarm gradient: blue = low parameter
        # value, red = high parameter value (regardless of which side of
        # zero the marker lands on, so "inverse" parameters like pouch
        # thickness still read naturally).
        ax.scatter(
            y_vals, np.full_like(y_vals, i, dtype=float),
            c=np.linspace(0.0, 1.0, len(x_vals)),
            cmap="coolwarm", s=42, vmin=0.0, vmax=1.0,
            edgecolor="white", linewidth=0.5, zorder=2,
            clip_on=True,
        )
        # Optional per-parameter display rescaling — e.g. cm-stored foil
        # thicknesses get multiplied by 1e4 so they read as "1, 5, 50"
        # μm instead of "1e-4, 5e-4, 5e-3" cm.
        scale, _unit = DEFAULT_SENSITIVITY_DISPLAY_SCALES.get(param, (1.0, ""))
        # Annotate every marker with its parameter value — alternating
        # above / below to give vertical breathing room. clip_on=True is
        # CRUCIAL: matplotlib's Axes.text defaults to clip_on=False, so
        # without this, labels for off-range markers get drawn beyond
        # the axes box and pollute the figure margin (which then drags
        # tight_layout's axes-position calculation around when xlim
        # narrows).
        for j, (yv, xv) in enumerate(zip(y_vals, x_vals)):
            offset_y = 0.22 if j % 2 == 0 else -0.22
            va = "bottom" if offset_y > 0 else "top"
            ax.text(
                yv, i + offset_y, _fmt_param_value(float(xv) * scale),
                ha="center", va=va, fontsize=6, color="#374151",
                clip_on=True,
            )

    ax.set_yticks(np.arange(len(rows)))
    ax.set_yticklabels([r[3] for r in rows])
    ax.axvline(0, color="black", linewidth=0.8, zorder=3)
    ax.set_xlabel(f"Δ {unit_label} from baseline ({baseline:.0f} {unit_label})")
    ax.set_title(
        title or f"Sensitivity sweep — {unit_label}, each parameter "
        "across its realistic range"
    )
    ax.set_ylim(-0.7, len(rows) - 0.3)
    _apply_box_frame(ax, x_minor=True, y_minor=False)
    # tight_layout BEFORE set_xlim so the figure margins are computed
    # against the natural data extent — narrowing xlim afterwards just
    # zooms the visible region without resizing the figure.
    fig.tight_layout()
    if xlim is not None:
        ax.set_xlim(*xlim)
    return fig


def plot_comparison(
    configs: Sequence[tuple],
    operating_point: tuple[float, float, float] | None = None,
    *,
    metrics: Sequence[str] = ("gravimetric_wh_kg", "volumetric_wh_l"),
    composition: CathodeComposition | float | None = None,
    ax: Axes | None = None,
    title: str | None = None,
    xtick_rotation: float = 60.0,
) -> Figure:
    """Side-by-side bar chart of selected metrics across cell configs.

    Each entry in ``configs`` is either ``(label, CellConfig)`` — uses
    the global ``operating_point`` — or ``(label, CellConfig, op_tuple)``
    where ``op_tuple = (thickness_um, w_sulfur, cathode_loading_mg_cm2)``
    overrides the operating point for that one config. The mixed form
    is the right way to build "trade-off" comparisons (e.g. one bar
    with thinner SE *and* lower loading).

    Default metrics are gravimetric and volumetric Wh densities; pass
    any ``CellMetrics`` field name.
    """
    if not configs:
        raise ValueError("configs must contain at least one (label, CellConfig)")

    labels: list[str] = []
    results = []
    for entry in configs:
        if len(entry) == 3:
            label, cfg, op = entry
        elif len(entry) == 2:
            label, cfg = entry
            if operating_point is None:
                raise ValueError(
                    "operating_point is required when configs uses 2-tuples"
                )
            op = operating_point
        else:
            raise ValueError(
                f"each entry must be (label, cfg) or (label, cfg, op); "
                f"got {len(entry)} elements"
            )
        thickness, w_sulfur, loading = op
        comp = composition if composition is not None else w_sulfur
        results.append(
            compute_cell_metrics(thickness, comp, loading, cfg)
        )
        labels.append(label)

    n_metrics = len(metrics)
    if ax is None:
        # Wider footprint per panel + extra height so tilted xticks
        # don't overlap the metric label below.
        fig, axes = plt.subplots(
            1, n_metrics,
            figsize=(4.5 * n_metrics, 5.5),
            squeeze=False,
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
        # rotation_mode="anchor" pins the right end of each label to its
        # tick — the tilted text doesn't drift left as labels lengthen.
        a.set_xticklabels(
            labels, rotation=xtick_rotation, ha="right",
            rotation_mode="anchor", fontsize=9,
        )
        a.set_ylabel(pretty_metric.get(metric, metric.replace("_", " ")))
        for bar, v in zip(bars, values):
            a.text(
                bar.get_x() + bar.get_width() / 2,
                v + max(values) * 0.01,
                f"{v:.0f}",
                ha="center", va="bottom", fontsize=9,
            )
        if values:
            a.set_ylim(0, max(values) * 1.15)
        _apply_box_frame(a, x_minor=False, y_minor=True)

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

    # Use the parameter's display label from DEFAULT_SENSITIVITY_RANGES
    # (falls back to the raw name) so titles read naturally.
    display_param = (
        DEFAULT_SENSITIVITY_RANGES.get(parameter, (0, 0, parameter))[2]
    )

    ax.plot(grav, vol, "-o", color="#22c55e",
            markeredgecolor="white", markeredgewidth=1.0,
            label=label or f"sweep over {display_param}")
    if annotate:
        for x, y, v in zip(grav, vol, used_values):
            ax.annotate(
                f"{v:g}", (x, y),
                fontsize=8, alpha=0.7,
                xytext=(4, 4), textcoords="offset points",
            )
    ax.set_xlabel("Gravimetric energy density (Wh/kg)")
    ax.set_ylabel("Volumetric energy density (Wh/L)")
    ax.set_title(title or f"Pareto sweep: {display_param}")
    if label:
        ax.legend(loc="best", fontsize=9)
    _apply_box_frame(ax, x_minor=True, y_minor=True)
    fig.tight_layout()
    return fig
