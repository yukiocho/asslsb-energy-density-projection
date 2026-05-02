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
    DEFAULT_SENSITIVITY_RANGES,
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


def test_plot_sensitivity_gravimetric_default_includes_all_params():
    """Default gravimetric call sweeps every parameter in
    DEFAULT_SENSITIVITY_RANGES — even cathode_porosity (which has zero
    Wh/kg effect, so its row will sit flat at Δ = 0). Showing the flat
    row is informative — it tells the reader at a glance that the knob
    is irrelevant for gravimetric, rather than hiding it."""
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP)  # default: gravimetric
    ax = fig.axes[0]
    assert len(ax.collections) == len(DEFAULT_SENSITIVITY_RANGES)
    labels = [t.get_text() for t in ax.get_yticklabels()]
    assert any("porosity" in lbl.lower() for lbl in labels)
    # 11 markers per row (default n_points).
    for coll in ax.collections:
        assert len(coll.get_offsets()) == 11
    plt.close(fig)


def test_plot_sensitivity_gravimetric_porosity_row_is_flat():
    """The porosity row in the gravimetric plot should be a flat line
    at Δ = 0 (mass is composition-only, independent of porosity)."""
    cfg = CellConfig()
    fig = plot_sensitivity(
        cfg, OP, parameters=("cathode_porosity",), metric="gravimetric_wh_kg",
    )
    coll = fig.axes[0].collections[0]
    deltas = coll.get_offsets()[:, 0]  # Δ Wh/kg
    assert np.allclose(deltas, 0.0, atol=1e-9)
    plt.close(fig)


def test_plot_sensitivity_volumetric_keeps_cathode_porosity():
    """Volumetric mode includes every parameter, including porosity
    which affects cell volume."""
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, metric="volumetric_wh_l")
    ax = fig.axes[0]
    assert len(ax.collections) == len(DEFAULT_SENSITIVITY_RANGES)
    labels = [t.get_text() for t in ax.get_yticklabels()]
    assert any("porosity" in lbl.lower() for lbl in labels)
    # Xlabel should now mention Wh/L not Wh/kg.
    assert "Wh/L" in ax.get_xlabel()
    plt.close(fig)


def test_plot_sensitivity_volumetric_porosity_actually_moves():
    """Porosity should produce a non-trivial trajectory in the
    volumetric plot — confirms the metric dispatch is wiring through
    to compute_cell_metrics correctly."""
    cfg = CellConfig()
    fig = plot_sensitivity(
        cfg, OP, parameters=("cathode_porosity",), metric="volumetric_wh_l",
    )
    coll = fig.axes[0].collections[0]
    deltas = coll.get_offsets()[:, 0]
    # Span between extremes should be non-trivial (more than 10 Wh/L).
    assert deltas.max() - deltas.min() > 10.0
    plt.close(fig)


def test_plot_sensitivity_xlim_applied():
    """User-supplied xlim should win over matplotlib's auto-range."""
    cfg = CellConfig()
    fig = plot_sensitivity(
        cfg, OP, parameters=("voltage_v",), xlim=(-100.0, 100.0),
    )
    ax = fig.axes[0]
    assert ax.get_xlim() == (-100.0, 100.0)
    plt.close(fig)


def test_plot_sensitivity_artists_have_clip_on():
    """Markers, lines, and *especially* text annotations must have
    clip_on=True so a narrow xlim cleanly hides off-range content
    instead of rendering it in the figure margin. matplotlib's
    Axes.text() defaults to clip_on=False, hence this regression."""
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, parameters=("voltage_v", "thickness_um"))
    ax = fig.axes[0]
    for line in ax.lines:
        assert line.get_clip_on() is True, "connecting line not clipped"
    for coll in ax.collections:
        assert coll.get_clip_on() is True, "scatter not clipped"
    for txt in ax.texts:
        assert txt.get_clip_on() is True, (
            f"text annotation {txt.get_text()!r} not clipped — "
            "narrowing xlim will leak labels into the figure margin"
        )
    plt.close(fig)


def test_plot_sensitivity_figsize_stable_under_xlim():
    """Tightening xlim must NOT change the figure size or the axes
    bbox within the figure. Pin the figsize and the axes bounding box
    against (-1000, 1000) and (-10, 10) — both should match."""
    cfg = CellConfig()
    fig_wide = plot_sensitivity(cfg, OP, xlim=(-1000.0, 1000.0))
    fig_tight = plot_sensitivity(cfg, OP, xlim=(-10.0, 10.0))
    assert tuple(fig_wide.get_size_inches()) == tuple(fig_tight.get_size_inches())
    bb_wide = fig_wide.axes[0].get_position().bounds
    bb_tight = fig_tight.axes[0].get_position().bounds
    for a, b in zip(bb_wide, bb_tight):
        assert abs(a - b) < 1e-6, (
            f"axes bbox shifted: {bb_wide} -> {bb_tight}"
        )
    plt.close(fig_wide)
    plt.close(fig_tight)


def test_plot_sensitivity_invalid_metric_raises():
    cfg = CellConfig()
    with pytest.raises(ValueError, match="metric must be"):
        plot_sensitivity(cfg, OP, metric="foo")


def test_plot_sensitivity_separator_density_actually_moves_wh_kg():
    """Regression: sweeping separator_density must move Wh/kg even when
    an Electrolyte object is set on the config. The bare-float field
    `electrolyte_density_g_cm3` is hidden by the Electrolyte instance
    via the `effective_*` property, so the virtual `separator_density`
    parameter must clear the instance before applying the sweep."""
    from asslsb_energy import ELECTROLYTE_LIBRARY
    cfg = CellConfig(electrolyte=ELECTROLYTE_LIBRARY["LLZO"])  # forces issue
    fig = plot_sensitivity(
        cfg, OP, parameters=("separator_density",), metric="gravimetric_wh_kg",
    )
    deltas = fig.axes[0].collections[0].get_offsets()[:, 0]
    # Sweep from 1.20 → 5.10 g/cm³ should shift Wh/kg meaningfully (the
    # SE mass is non-trivial in the cell).
    assert deltas.max() - deltas.min() > 30.0, (
        "separator_density sweep should change Wh/kg by >30 across "
        f"the realistic range; got span = {deltas.max() - deltas.min():.1f}"
    )
    plt.close(fig)


def test_plot_sensitivity_catholyte_density_moves_wh_l_not_wh_kg():
    """Catholyte density affects only the cathode-composite volume,
    not its mass — so it should move Wh/L but leave Wh/kg unchanged."""
    from asslsb_energy import ELECTROLYTE_LIBRARY
    cfg = CellConfig(catholyte=ELECTROLYTE_LIBRARY["Li6PS5Cl"])
    fig_grav = plot_sensitivity(
        cfg, OP, parameters=("catholyte_density",), metric="gravimetric_wh_kg",
    )
    fig_vol = plot_sensitivity(
        cfg, OP, parameters=("catholyte_density",), metric="volumetric_wh_l",
    )
    grav_deltas = fig_grav.axes[0].collections[0].get_offsets()[:, 0]
    vol_deltas = fig_vol.axes[0].collections[0].get_offsets()[:, 0]
    # Wh/kg unaffected — flat row at 0.
    assert np.allclose(grav_deltas, 0.0, atol=1e-9)
    # Wh/L moves.
    assert vol_deltas.max() - vol_deltas.min() > 5.0
    plt.close(fig_grav)
    plt.close(fig_vol)


def test_plot_sensitivity_custom_params_subset():
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, parameters=("voltage_v", "n_cathode_layers"))
    ax = fig.axes[0]
    assert len(ax.collections) == 2
    plt.close(fig)


def test_plot_sensitivity_n_points_override():
    """``n_points`` controls the number of incremental samples per row."""
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, parameters=("voltage_v",), n_points=21)
    coll = fig.axes[0].collections[0]
    assert len(coll.get_offsets()) == 21
    plt.close(fig)


def test_plot_sensitivity_parameter_ranges_override():
    """User-supplied ranges win over the realistic-range defaults."""
    cfg = CellConfig()
    fig = plot_sensitivity(
        cfg, OP,
        parameter_ranges={"voltage_v": (1.6, 1.8)},
        parameters=("voltage_v",),
        n_points=5,
    )
    offsets = fig.axes[0].collections[0].get_offsets()
    assert len(offsets) == 5
    plt.close(fig)


def test_plot_sensitivity_unknown_param_skips():
    """A name with no realistic range is silently skipped — the figure
    ends up empty."""
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, parameters=("not_a_real_field",))
    assert len(fig.axes[0].collections) == 0
    plt.close(fig)


def test_plot_sensitivity_baseline_in_xlabel():
    """The baseline Wh/kg should be visible in the xlabel — readers
    will look there to convert Δ Wh/kg into absolute numbers."""
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, parameters=("voltage_v",))
    assert "baseline" in fig.axes[0].get_xlabel().lower()
    plt.close(fig)


def test_plot_sensitivity_voltage_sweep_is_linear():
    """Voltage scales energy linearly with no mass effect → the ΔWh/kg
    markers should land on a perfectly linear ramp from baseline ×
    (V_lo / V_base) − baseline at the low end to baseline ×
    (V_hi / V_base) − baseline at the high end. Verifying the slope
    constant across consecutive marker pairs catches both the formula
    and the 11-point sampling."""
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, parameters=("voltage_v",), n_points=11)
    coll = fig.axes[0].collections[0]
    offsets = coll.get_offsets()
    deltas = np.diff(offsets[:, 0])  # x = ΔWh/kg
    assert np.allclose(deltas, deltas[0], rtol=1e-9)
    plt.close(fig)


def test_plot_sensitivity_yaxis_uses_display_names():
    """Y-axis labels should be the human-readable name from
    DEFAULT_SENSITIVITY_RANGES, not the raw parameter id."""
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, parameters=("voltage_v", "thickness_um"))
    labels = [t.get_text() for t in fig.axes[0].get_yticklabels()]
    assert any("voltage" in lbl.lower() for lbl in labels)
    assert any("thickness" in lbl.lower() for lbl in labels)
    assert not any(lbl == "voltage_v" for lbl in labels)
    plt.close(fig)


def test_plot_sensitivity_marker_annotations_per_step():
    """Each sweep point gets a value annotation — verify the count
    matches markers exactly (one label per marker)."""
    cfg = CellConfig()
    fig = plot_sensitivity(cfg, OP, parameters=("w_sulfur",), n_points=11)
    ax = fig.axes[0]
    # 11 annotations expected — one per marker.
    annotation_texts = [
        t.get_text() for t in ax.texts
        if t.get_text() and "Wh" not in t.get_text()
    ]
    assert len(annotation_texts) == 11
    plt.close(fig)


def test_plot_sensitivity_foil_thickness_displayed_in_um():
    """Cu / Al / pouch thicknesses are stored on CellConfig in cm but
    displayed in μm on the sensitivity plot — bracket values like
    1e-4 cm show up as '1' (μm) in the marker labels."""
    cfg = CellConfig()
    fig = plot_sensitivity(
        cfg, OP, parameters=("cu_thickness_cm",), n_points=11,
    )
    ax = fig.axes[0]
    # Range is 1e-4 → 50e-4 cm, displayed in μm as 1 → 50.
    annotation_texts = sorted(
        [t.get_text() for t in ax.texts if t.get_text() != ""],
        key=lambda s: float(s) if s.replace(".", "").replace("-", "").isdigit() else 1e9,
    )
    # First annotation should be "1" (μm), last should be "50" (μm).
    numeric = [t for t in annotation_texts if t.replace(".", "").isdigit()]
    assert "1" in numeric, f"expected '1' in {numeric!r}"
    assert "50" in numeric, f"expected '50' in {numeric!r}"
    # The y-axis label should now read "(μm)" not "(cm)".
    yticklabels = [t.get_text() for t in ax.get_yticklabels()]
    assert any("(μm)" in lbl for lbl in yticklabels), (
        f"expected '(μm)' unit label, got {yticklabels}"
    )
    plt.close(fig)


def test_plot_sensitivity_foil_thickness_model_still_uses_cm():
    """The display scaling is presentation only — the underlying model
    evaluation must still receive cm values. Verify by sweeping cu
    thickness and checking that the deltas are non-trivial (which they
    only are if the cm units flow through correctly)."""
    cfg = CellConfig()
    fig = plot_sensitivity(
        cfg, OP, parameters=("cu_thickness_cm",), n_points=11,
    )
    deltas = fig.axes[0].collections[0].get_offsets()[:, 0]
    # Sweep from 1 to 50 μm should produce non-trivial Δ Wh/kg.
    assert deltas.max() - deltas.min() > 5.0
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


def test_plot_comparison_per_config_op_tuple():
    """3-tuple ``(label, cfg, op)`` overrides the global op for that bar.
    This is how trade-off scenarios get encoded — e.g. a "thinner SE +
    less loading" bar uses a different op than the "current" bar."""
    base = CellConfig()
    configs = [
        ("Current", base, OP),
        ("Thinner SE", base, (25.0, 0.45, 20.0)),
        ("Half loading", base, (50.0, 0.45, 10.0)),
    ]
    # No global operating_point passed — every entry must supply its own.
    fig = plot_comparison(configs)
    assert len(fig.axes) == 2  # default 2 metrics
    assert len(fig.axes[0].patches) == 3
    plt.close(fig)


def test_plot_comparison_mixed_tuple_lengths_raises():
    """A 2-tuple with no global op should raise — the function can't
    invent one."""
    with pytest.raises(ValueError, match="operating_point"):
        plot_comparison([("a", CellConfig())])  # missing both


def test_plot_comparison_xtick_rotation_default_60():
    """Long trade-off labels need steep rotation to avoid overlap;
    default tuned to 60° (was 70°, then dialed back per user feedback)."""
    fig = plot_comparison(
        [("Long label A", CellConfig()), ("Long label B", CellConfig())],
        OP,
    )
    ax = fig.axes[0]
    rotations = [t.get_rotation() for t in ax.get_xticklabels()]
    assert all(abs(r - 60.0) < 1e-9 for r in rotations)
    plt.close(fig)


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
