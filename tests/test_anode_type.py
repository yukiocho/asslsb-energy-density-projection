"""Tests for the anode architecture toggle."""
import pytest

from asslsb_energy import CellConfig, compute_energy_density


OP = (50.0, 0.45, 20.0)  # thickness, sulfur ratio, loading


def test_li_metal_default_matches_legacy_regression():
    cfg = CellConfig()  # default anode_type="li_metal"
    assert compute_energy_density(*OP, cfg) == pytest.approx(590.4709004417127, rel=1e-6)


def test_anodeless_increases_energy_density():
    """Anode-less drops anode mass to zero -> Wh/kg goes up."""
    cfg_metal = CellConfig(anode_type="li_metal")
    cfg_none = CellConfig(anode_type="anodeless")
    e_metal = compute_energy_density(*OP, cfg_metal)
    e_none = compute_energy_density(*OP, cfg_none)
    assert e_none > e_metal


def test_li_in_alloy_decreases_energy_density():
    """LiIn drags >16x extra indium per gram of Li -> Wh/kg goes down sharply."""
    cfg_metal = CellConfig(anode_type="li_metal")
    cfg_alloy = CellConfig(anode_type="li_in_alloy")
    e_metal = compute_energy_density(*OP, cfg_metal)
    e_alloy = compute_energy_density(*OP, cfg_alloy)
    assert e_alloy < e_metal
    # Should be substantially worse — anode is an order of magnitude heavier.
    assert e_alloy < 0.7 * e_metal


def test_unknown_anode_type_raises():
    cfg = CellConfig(anode_type="nonsense")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="unknown anode_type"):
        compute_energy_density(*OP, cfg)


def test_indium_ratio_override_works():
    """Lower indium loading -> Wh/kg recovers toward Li-metal."""
    cfg_default = CellConfig(anode_type="li_in_alloy")
    cfg_lean = CellConfig(anode_type="li_in_alloy", indium_to_lithium_mass_ratio=2.0)
    e_default = compute_energy_density(*OP, cfg_default)
    e_lean = compute_energy_density(*OP, cfg_lean)
    assert e_lean > e_default
