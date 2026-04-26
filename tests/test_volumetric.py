"""Tests for compute_volumetric_energy_density and compute_cell_metrics."""
import numpy as np
import pytest

from asslsb_energy import (
    CathodeComposition,
    CellConfig,
    CellMetrics,
    compute_cell_metrics,
    compute_energy_density,
    compute_volumetric_energy_density,
)


OP = (50.0, 0.45, 20.0)


def test_metrics_gravimetric_matches_compute_energy_density():
    cfg = CellConfig()
    m = compute_cell_metrics(*OP, cfg)
    assert m.gravimetric_wh_kg == pytest.approx(
        compute_energy_density(*OP, cfg), rel=1e-12
    )


def test_metrics_default_volumetric_in_sane_range():
    """Default ASSLSB at 590 Wh/kg should land in a few-hundred Wh/L window."""
    m = compute_cell_metrics(*OP, CellConfig())
    assert 200.0 < m.volumetric_wh_l < 1500.0


def test_porosity_lowers_volumetric_energy():
    """Higher cathode porosity inflates total volume -> Wh/L drops, but
    Wh/kg is unchanged (porosity adds void, not mass)."""
    cfg_dense = CellConfig(cathode_porosity=0.0)
    cfg_porous = CellConfig(cathode_porosity=0.30)
    m_dense = compute_cell_metrics(*OP, cfg_dense)
    m_porous = compute_cell_metrics(*OP, cfg_porous)
    assert m_porous.volumetric_wh_l < m_dense.volumetric_wh_l
    assert m_porous.gravimetric_wh_kg == pytest.approx(
        m_dense.gravimetric_wh_kg, rel=1e-12
    )


def test_volumetric_helper_matches_metrics():
    cfg = CellConfig()
    v_helper = compute_volumetric_energy_density(*OP, cfg)
    v_metrics = compute_cell_metrics(*OP, cfg).volumetric_wh_l
    assert v_helper == pytest.approx(v_metrics, rel=1e-12)


def test_anodeless_increases_both_metrics():
    """Removing the Li-metal anode shrinks both mass and volume."""
    m_metal = compute_cell_metrics(*OP, CellConfig(anode_type="li_metal"))
    m_none = compute_cell_metrics(*OP, CellConfig(anode_type="anodeless"))
    assert m_none.gravimetric_wh_kg > m_metal.gravimetric_wh_kg
    assert m_none.volumetric_wh_l > m_metal.volumetric_wh_l


def test_li_in_alloy_lowers_volumetric_density():
    """Indium adds ~28× the Li volume — Wh/L should drop substantially."""
    m_metal = compute_cell_metrics(*OP, CellConfig(anode_type="li_metal"))
    m_alloy = compute_cell_metrics(*OP, CellConfig(anode_type="li_in_alloy"))
    assert m_alloy.volumetric_wh_l < m_metal.volumetric_wh_l


def test_full_composition_and_bare_float_volumetric_close():
    """Bare-float path uses from_sulfur_ratio defaults; an explicit
    composition with the same w_sulfur and the default split should match."""
    cfg = CellConfig()
    m_float = compute_cell_metrics(50.0, 0.60, 20.0, cfg)
    m_obj = compute_cell_metrics(
        50.0, CathodeComposition.from_sulfur_ratio(0.60), 20.0, cfg
    )
    assert m_float.volumetric_wh_l == pytest.approx(m_obj.volumetric_wh_l, rel=1e-12)


def test_array_inputs_broadcast():
    cfg = CellConfig()
    p = np.array([0.30, 0.45, 0.60])
    x = np.array([10.0, 20.0, 30.0])
    P, X = np.meshgrid(p, x)
    m = compute_cell_metrics(50.0, P, X, cfg)
    assert m.gravimetric_wh_kg.shape == (3, 3)
    assert m.volumetric_wh_l.shape == (3, 3)


def test_cellmetrics_is_frozen_dataclass():
    m = compute_cell_metrics(*OP, CellConfig())
    assert isinstance(m, CellMetrics)
    with pytest.raises(Exception):
        m.gravimetric_wh_kg = 0.0  # type: ignore[misc]
