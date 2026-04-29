"""Tests for cathode porosity field and the composite-density helper."""
import pytest

from asslsb_energy import CathodeComposition, CellConfig, compute_energy_density


OP = (50.0, 0.45, 20.0)


def test_default_porosity_is_10_percent():
    assert CellConfig().cathode_porosity == pytest.approx(0.10)


def test_porosity_does_not_affect_gravimetric_energy():
    """Porosity is a volume-only effect — Wh/kg must be unchanged."""
    cfg_dense = CellConfig(cathode_porosity=0.0)
    cfg_porous = CellConfig(cathode_porosity=0.30)
    assert compute_energy_density(*OP, cfg_dense) == pytest.approx(
        compute_energy_density(*OP, cfg_porous), rel=1e-12
    )


def test_composite_density_pure_sulfur_returns_sulfur_density():
    """w_sulfur=1 -> harmonic-mean density collapses to active density."""
    c = CathodeComposition(w_sulfur=1.0, w_carbon=0.0, w_binder=0.0, w_catholyte=0.0)
    rho = c.composite_solid_density_g_cm3(electrolyte_density_g_cm3=1.64)
    assert rho == pytest.approx(2.07, rel=1e-12)


def test_composite_density_harmonic_rule():
    """1/ρ = w_S/ρ_S + w_C/ρ_C + w_B/ρ_B + w_E/ρ_E"""
    from asslsb_energy import constants as C
    c = CathodeComposition(
        w_sulfur=0.60, w_carbon=0.15, w_binder=0.05, w_catholyte=0.20
    )
    rho_e = 1.64  # sulfide
    expected = 1.0 / (
        0.60 / C.DEFAULT_SULFUR_DENSITY_G_CM3
        + 0.15 / C.DEFAULT_CARBON_DENSITY_G_CM3
        + 0.05 / C.DEFAULT_BINDER_DENSITY_G_CM3
        + 0.20 / rho_e
    )
    assert c.composite_solid_density_g_cm3(electrolyte_density_g_cm3=rho_e) == pytest.approx(
        expected, rel=1e-12
    )


def test_composite_density_li2s_override():
    """Passing the Li2S density should make composite lighter than the
    sulfur default (1.66 < 2.07)."""
    c = CathodeComposition.from_sulfur_ratio(0.60)
    rho_s = c.composite_solid_density_g_cm3(electrolyte_density_g_cm3=1.64)
    rho_li2s = c.composite_solid_density_g_cm3(
        electrolyte_density_g_cm3=1.64, active_density_g_cm3=1.66
    )
    assert rho_li2s < rho_s


def test_porosity_field_passes_through_cellconfig():
    cfg = CellConfig(cathode_porosity=0.25)
    assert cfg.cathode_porosity == 0.25
