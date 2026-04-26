"""Tests for pack-level energy density (cell × cell_to_pack_ratio)."""
import pytest

from asslsb_energy import CellConfig, compute_cell_metrics


OP = (50.0, 0.45, 20.0)


def test_default_ratio_is_0_75():
    assert CellConfig().cell_to_pack_ratio == pytest.approx(0.75)


def test_pack_grav_is_cell_times_ratio():
    cfg = CellConfig()
    m = compute_cell_metrics(*OP, cfg)
    assert m.pack_gravimetric_wh_kg == pytest.approx(
        m.gravimetric_wh_kg * cfg.cell_to_pack_ratio, rel=1e-12
    )


def test_pack_vol_is_cell_times_ratio():
    cfg = CellConfig()
    m = compute_cell_metrics(*OP, cfg)
    assert m.pack_volumetric_wh_l == pytest.approx(
        m.volumetric_wh_l * cfg.cell_to_pack_ratio, rel=1e-12
    )


def test_ratio_override_propagates():
    cfg = CellConfig(cell_to_pack_ratio=0.9)
    m = compute_cell_metrics(*OP, cfg)
    assert m.pack_gravimetric_wh_kg == pytest.approx(
        m.gravimetric_wh_kg * 0.9, rel=1e-12
    )


def test_ratio_one_means_pack_equals_cell():
    cfg = CellConfig(cell_to_pack_ratio=1.0)
    m = compute_cell_metrics(*OP, cfg)
    assert m.pack_gravimetric_wh_kg == pytest.approx(m.gravimetric_wh_kg, rel=1e-12)
    assert m.pack_volumetric_wh_l == pytest.approx(m.volumetric_wh_l, rel=1e-12)
