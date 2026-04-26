"""Tests for the bipolar-stacking option."""
import pytest

from asslsb_energy import CellConfig, compute_energy_density


OP = (50.0, 0.45, 20.0)


def test_default_non_bipolar_matches_legacy():
    cfg = CellConfig()  # default bipolar=False
    assert compute_energy_density(*OP, cfg) == pytest.approx(590.4709004417127, rel=1e-6)


def test_bipolar_increases_energy_density_at_default_plate_spec():
    """Default bipolar plate (Al, 10 μm) is lighter than the Cu+Al sandwich
    in the standard stack, so Wh/kg goes up."""
    cfg_std = CellConfig(bipolar=False)
    cfg_bip = CellConfig(bipolar=True)
    e_std = compute_energy_density(*OP, cfg_std)
    e_bip = compute_energy_density(*OP, cfg_bip)
    assert e_bip > e_std


def test_heavy_bipolar_plate_can_lose():
    """Push the bipolar plate to thick stainless and the savings vanish."""
    cfg_std = CellConfig(bipolar=False)
    cfg_heavy = CellConfig(
        bipolar=True,
        bipolar_density_g_cm3=7.85,   # stainless steel
        bipolar_thickness_cm=3e-3,    # 30 μm
    )
    e_std = compute_energy_density(*OP, cfg_std)
    e_heavy = compute_energy_density(*OP, cfg_heavy)
    assert e_heavy < e_std


def test_bipolar_skips_cu_al_accounting():
    """Doubling Cu thickness should NOT change Wh/kg when bipolar=True."""
    cfg_a = CellConfig(bipolar=True)
    cfg_b = CellConfig(bipolar=True, cu_thickness_cm=10e-3)  # 16x thicker
    e_a = compute_energy_density(*OP, cfg_a)
    e_b = compute_energy_density(*OP, cfg_b)
    assert e_a == pytest.approx(e_b, rel=1e-12)


def test_bipolar_with_anodeless_and_li2s():
    """All three Phase 2 toggles flipped at once should still produce
    a finite, sensible Wh/kg."""
    cfg = CellConfig(
        bipolar=True, anode_type="anodeless", cathode_active="Li2S",
    )
    e = compute_energy_density(*OP, cfg)
    assert e > 0
    assert e < 2000
