"""Tests for the electrolyte (separator) binder mass fraction."""
import pytest

from asslsb_energy import CellConfig, compute_energy_density, compute_cell_metrics
from asslsb_energy import constants as C


OP = (50.0, 0.45, 20.0)


def test_default_separator_binder_is_zero():
    assert CellConfig().electrolyte_binder_mass_ratio == 0.0


def test_zero_binder_preserves_legacy_se_density():
    cfg = CellConfig(electrolyte_binder_mass_ratio=0.0)
    assert cfg.effective_se_separator_density_g_cm3 == pytest.approx(
        cfg.effective_electrolyte_density_g_cm3, rel=1e-12
    )


def test_zero_binder_preserves_gravimetric():
    """The legacy regression target must hold when binder = 0."""
    cfg_zero = CellConfig(electrolyte_binder_mass_ratio=0.0)
    cfg_nonzero = CellConfig(electrolyte_binder_mass_ratio=0.05)
    assert compute_energy_density(*OP, cfg_zero) == pytest.approx(590.47, abs=1.0)
    # Adding binder must change the SE mass and therefore Wh/kg.
    assert compute_energy_density(*OP, cfg_nonzero) != pytest.approx(
        compute_energy_density(*OP, cfg_zero), rel=1e-6
    )


def test_separator_binder_harmonic_rule():
    """1/ρ = (1−w)/ρ_SE + w/ρ_binder, using the *separator* binder density
    (hydrocarbon polymer, 1.0 g/cm³) — not the cathode-side PTFE (2.2)."""
    cfg = CellConfig(electrolyte_binder_mass_ratio=0.10)
    rho_se = cfg.effective_electrolyte_density_g_cm3
    expected = 1.0 / (
        0.90 / rho_se + 0.10 / C.DEFAULT_SEPARATOR_BINDER_DENSITY_G_CM3
    )
    assert cfg.effective_se_separator_density_g_cm3 == pytest.approx(
        expected, rel=1e-12
    )


def test_separator_binder_changes_gravimetric_not_volumetric():
    """Separator binder shifts SE mass (-> Wh/kg) but not the geometric SE
    volume (-> Wh/L unchanged)."""
    cfg_zero = CellConfig(electrolyte_binder_mass_ratio=0.0)
    cfg_heavy = CellConfig(electrolyte_binder_mass_ratio=0.20)
    m_zero = compute_cell_metrics(*OP, cfg_zero)
    m_heavy = compute_cell_metrics(*OP, cfg_heavy)
    assert m_heavy.gravimetric_wh_kg != pytest.approx(
        m_zero.gravimetric_wh_kg, rel=1e-6
    )
    assert m_heavy.volumetric_wh_l == pytest.approx(
        m_zero.volumetric_wh_l, rel=1e-12
    )
