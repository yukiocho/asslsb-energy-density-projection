"""Tests for the MassBreakdown / VolumeBreakdown public API.

Conservation versus the totals on ``CellMetrics`` is the headline
guarantee. The hand-derived per-component values live in
``test_mass_conservation.py``; here we just check the new public-facing
shape (the dataclasses + their helpers) and that variant configs route
the right components to / from zero.
"""
import pytest

from asslsb_energy import (
    CellConfig,
    MassBreakdown,
    VolumeBreakdown,
    compute_cell_metrics,
    compute_mass_breakdown,
    compute_volume_breakdown,
)


OP = (50.0, 0.45, 20.0)


def test_mass_breakdown_total_matches_metrics():
    """Sum of MassBreakdown components equals CellMetrics.total_mass_g."""
    cfg = CellConfig()
    mb = compute_mass_breakdown(*OP, cfg)
    metrics = compute_cell_metrics(*OP, cfg)
    assert mb.total == pytest.approx(metrics.total_mass_g, rel=1e-12)


def test_volume_breakdown_total_matches_metrics():
    cfg = CellConfig()
    vb = compute_volume_breakdown(*OP, cfg)
    metrics = compute_cell_metrics(*OP, cfg)
    assert vb.total == pytest.approx(metrics.total_volume_cm3, rel=1e-12)


def test_breakdown_returns_dataclass_instances():
    cfg = CellConfig()
    assert isinstance(compute_mass_breakdown(*OP, cfg), MassBreakdown)
    assert isinstance(compute_volume_breakdown(*OP, cfg), VolumeBreakdown)


def test_anodeless_zeros_anode_mass_and_volume():
    cfg = CellConfig(cathode_active="Li2S", anode_type="anodeless")
    mb = compute_mass_breakdown(*OP, cfg)
    vb = compute_volume_breakdown(*OP, cfg)
    assert mb.anode == 0.0
    assert vb.anode == 0.0
    # And the rest are nonzero so the dataclass isn't trivially zero.
    assert mb.cathode > 0.0
    assert mb.se_separator > 0.0
    assert vb.pouch > 0.0


def test_bipolar_zeros_cu_al_and_populates_bipolar():
    cfg = CellConfig(bipolar=True)
    mb = compute_mass_breakdown(*OP, cfg)
    vb = compute_volume_breakdown(*OP, cfg)
    assert mb.cu == 0.0
    assert mb.al == 0.0
    assert vb.cu == 0.0
    assert vb.al == 0.0
    assert mb.bipolar > 0.0
    assert vb.bipolar > 0.0


def test_non_bipolar_zeros_bipolar_term():
    cfg = CellConfig()
    mb = compute_mass_breakdown(*OP, cfg)
    assert mb.bipolar == 0.0
    assert mb.cu > 0.0
    assert mb.al > 0.0


def test_as_dict_drop_zero_filters_inactive_components():
    """as_dict(drop_zero=True) hides components that don't apply, so a
    plot helper can iterate without checking each name."""
    cfg = CellConfig()  # not bipolar
    mb = compute_mass_breakdown(*OP, cfg)
    full = mb.as_dict()
    nonzero = mb.as_dict(drop_zero=True)
    assert "bipolar" in full
    assert "bipolar" not in nonzero
    assert sum(nonzero.values()) == pytest.approx(mb.total, rel=1e-12)


def test_breakdown_rejects_array_inputs():
    """compute_mass_breakdown is scalar-only — array inputs should raise."""
    import numpy as np
    cfg = CellConfig()
    with pytest.raises(ValueError, match="scalar"):
        compute_mass_breakdown(
            np.array([20.0, 50.0]), 0.45, 20.0, cfg
        )
    with pytest.raises(ValueError, match="scalar"):
        compute_volume_breakdown(
            50.0, 0.45, np.array([10.0, 20.0]), cfg
        )


def test_fes2_volume_uses_fes2_density():
    """FeS2 active material is denser than S; the cathode-volume term
    must reflect that. This is a regression on the active-material
    dispatch in _component_volumes_cm3."""
    cfg_s = CellConfig(cathode_active="S")
    cfg_fes2 = CellConfig(cathode_active="FeS2")
    vb_s = compute_volume_breakdown(*OP, cfg_s)
    vb_fes2 = compute_volume_breakdown(*OP, cfg_fes2)
    # FeS2 (5.0 g/cm³) is much denser than S (2.07) so the cathode
    # composite occupies less volume at the same mass.
    assert vb_fes2.cathode < vb_s.cathode
