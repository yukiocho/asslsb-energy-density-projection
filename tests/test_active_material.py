"""Tests for the cathode active-material toggle (S vs Li2S)."""
import pytest

from asslsb_energy import CellConfig, compute_energy_density


OP = (50.0, 0.45, 20.0)


def test_default_S_matches_legacy_regression():
    cfg = CellConfig()  # default cathode_active="S"
    assert compute_energy_density(*OP, cfg) == pytest.approx(590.4709004417127, rel=1e-6)


def test_li2s_lower_capacity_lowers_energy():
    """Li2S has 1167 mAh/g vs S's 1675 mAh/g -> Wh/kg drops at the
    same composition / loading / utilization."""
    cfg_s = CellConfig(cathode_active="S")
    cfg_li2s = CellConfig(cathode_active="Li2S")
    e_s = compute_energy_density(*OP, cfg_s)
    e_li2s = compute_energy_density(*OP, cfg_li2s)
    assert e_li2s < e_s


def test_li2s_pairs_with_anodeless():
    """Li2S anodeless is the canonical 'no-Li-source' design — should run."""
    cfg = CellConfig(cathode_active="Li2S", anode_type="anodeless")
    e = compute_energy_density(*OP, cfg)
    assert e > 0
    assert e < 2000


def test_unknown_cathode_active_raises():
    cfg = CellConfig(cathode_active="S2")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="unknown cathode_active"):
        compute_energy_density(*OP, cfg)


def test_capacity_ratio_drives_energy_ratio():
    """Energy scales linearly with the active-material specific capacity
    (everything else held constant) — and the lithium-mass term scales the
    same way, so anodeless is the cleanest place to verify the ratio."""
    cfg_s = CellConfig(cathode_active="S", anode_type="anodeless")
    cfg_li2s = CellConfig(cathode_active="Li2S", anode_type="anodeless")
    e_s = compute_energy_density(*OP, cfg_s)
    e_li2s = compute_energy_density(*OP, cfg_li2s)
    expected_ratio = 1166.7 / 1675.0
    assert e_li2s / e_s == pytest.approx(expected_ratio, rel=1e-3)
