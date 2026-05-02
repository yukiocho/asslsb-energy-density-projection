"""Smoke + structural tests for the Phase 4 plot helpers.

Visual rendering is hard to assert against, so each test exercises the
code path enough to catch regressions: returned object types, axis
labels, bar counts, parameter dispatch.
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")  # headless for CI
import matplotlib.pyplot as plt
import numpy as np
import pytest

from asslsb_energy import (
    CellConfig,
    compute_mass_breakdown,
    compute_volume_breakdown,
)
from asslsb_energy.plot import (
    DEFAULT_SENSITIVITY_PARAMS,
    plot_comparison,
    plot_mass_breakdown,
    plot_pareto,
    plot_sensitivity,
    plot_volume_breakdown,
)


OP = (50.0, 0.45, 20.0)


# ---------- breakdown plots ----------


def test_plot_mass_breakdown_returns_figure_with_bars():
    cfg = CellConfig()
    mb = compute_mass_breakdown(*OP, cfg)
    fig = plot_mass_breakdown(mb)
    ax = fig.axes[0]
    # One bar per non-zero component (default config: 6 — bipolar is 0).
    n_bars = sum(1 for p in ax.patches if p.get_width() > 0)
    assert n_bars == 6
    assert "Mass" in ax.get_xlabel()
    plt.close(fig)


def test_plot_mass_breakdown_bipolar_drops_cu_al():
    cfg = CellConfig(bipolar=True)
    mb = compute_mass_breakdown(*OP, cfg)
    fig = plot_mass_breakdown(mb)
    labels = [t.get_text() for t in fig.axes[0].get_yticklabels()]
    # Cu and Al are zero in bipolar configs and should be dropped.
    assert not any("Cu" in lbl for lbl in labels)
    assert not any("Al foil" in lbl for lbl in labels)
    assert any("Bipolar" in lbl for lbl in labels)
    plt.close(fig)


def test_plot_volume_breakdown_returns_figure():
    cfg = CellConfig()
    vb = compute_volume_breakdown(*OP, cfg)
    fig = plot_volume_breakdown(vb)
    assert "Volume" in fig.axes[0].get_xlabel()
    plt.close(fig)


# ---------- sensitivity tornado ----------


def test_plot_sensitivity_default_params_runs():
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP)
    ax = fig.axes[0]
    # Two horizontal bars per parameter (low + high arm).
    n_params = len(DEFAULT_SENSITIVITY_PARAMS)
    n_bars = len(ax.patches)
    assert n_bars == 2 * n_params
    plt.close(fig)


def test_plot_sensitivity_custom_params_subset():
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, parameters=("voltage_v", "n_cathode_layers"))
    n_bars = len(fig.axes[0].patches)
    assert n_bars == 4  # 2 params * 2 arms
    plt.close(fig)


def test_plot_sensitivity_unknown_param_raises_or_skips():
    """Passing a nonsense param name shouldn't crash — the helper either
    raises ValueError (caught for the whole-list path) or silently skips
    that row. Currently we silently skip; assert no rows survive."""
    cfg = CellConfig()
    fig = plot_sensitivity(
        cfg, OP, parameters=("not_a_real_field",)
    )
    assert len(fig.axes[0].patches) == 0
    plt.close(fig)


def test_plot_sensitivity_baseline_in_xlabel():
    """The baseline Wh/kg should be visible in the xlabel — readers
    will look there to convert deltas into absolute Wh/kg."""
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, parameters=("voltage_v",))
    assert "baseline" in fig.axes[0].get_xlabel().lower()
    plt.close(fig)


# ---------- comparison ----------


def test_plot_comparison_two_configs_two_metrics():
    configs = [
        ("default S", CellConfig()),
        ("Li2S anodeless", CellConfig(cathode_active="Li2S",
                                      anode_type="anodeless")),
    ]
    fig = plot_comparison(configs, OP)
    assert len(fig.axes) == 2  # two metrics → two panels
    for ax in fig.axes:
        # Two bars per panel (one per config).
        assert len(ax.patches) == 2
    plt.close(fig)


def test_plot_comparison_single_metric_uses_one_axes():
    configs = [
        ("a", CellConfig()),
        ("b", CellConfig(bipolar=True)),
        ("c", CellConfig(cathode_active="FeS2", voltage_v=1.5)),
    ]
    fig = plot_comparison(configs, OP, metrics=("gravimetric_wh_kg",))
    assert len(fig.axes) == 1
    assert len(fig.axes[0].patches) == 3
    plt.close(fig)


def test_plot_comparison_empty_raises():
    with pytest.raises(ValueError, match="at least one"):
        plot_comparison([], OP)


# ---------- Pareto ----------


def test_plot_pareto_sweep_thickness():
    cfg = CellConfig()
    fig = plot_pareto(cfg, OP, "thickness_um", values=[20.0, 50.0, 100.0, 200.0])
    ax = fig.axes[0]
    # Single line with 4 markers.
    line = ax.lines[0]
    assert len(line.get_xdata()) == 4
    # Wh/kg drops as thickness rises (more SE mass).
    ys = line.get_xdata()  # x-axis is gravimetric Wh/kg
    assert ys[0] > ys[-1]
    plt.close(fig)


def test_plot_pareto_sweep_cellconfig_field():
    """Sweeping a CellConfig field (porosity) should also work — values
    get patched in via dataclasses.replace."""
    cfg = CellConfig()
    fig = plot_pareto(
        cfg, OP, "cathode_porosity",
        values=np.linspace(0.0, 0.30, 4),
    )
    line = fig.axes[0].lines[0]
    assert len(line.get_xdata()) == 4
    plt.close(fig)


def test_plot_pareto_unknown_param_raises():
    cfg = CellConfig()
    with pytest.raises(ValueError, match="unknown parameter"):
        plot_pareto(cfg, OP, "no_such_field", values=[1.0, 2.0])
