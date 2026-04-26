"""Tests for the Electrolyte dataclass and the material library."""
import pytest

from asslsb_energy import (
    CellConfig,
    ELECTROLYTE_LIBRARY,
    Electrolyte,
    compute_energy_density,
    get_electrolyte,
)
from asslsb_energy.electrolyte import LI3YCL6, LI6PS5CL, LLZO, PEO_LITFSI


def test_library_has_four_families():
    families = {e.family for e in ELECTROLYTE_LIBRARY.values()}
    assert families == {"sulfide", "oxide", "polymer", "halide"}


def test_named_lookup_returns_correct_density():
    assert get_electrolyte("Li6PS5Cl").density_g_cm3 == pytest.approx(1.64)
    assert get_electrolyte("LLZO (Li7La3Zr2O12)").density_g_cm3 == pytest.approx(5.10)


def test_unknown_electrolyte_raises():
    with pytest.raises(KeyError, match="unknown electrolyte"):
        get_electrolyte("NotARealMaterial")


def test_default_density_path_unchanged():
    """With no Electrolyte set, behavior matches the legacy bare-float path."""
    cfg = CellConfig()
    assert cfg.effective_electrolyte_density_g_cm3 == cfg.electrolyte_density_g_cm3


def test_electrolyte_overrides_bare_float():
    """If Electrolyte is set, its density wins over the bare field."""
    cfg = CellConfig(electrolyte_density_g_cm3=99.0, electrolyte=LLZO)
    assert cfg.effective_electrolyte_density_g_cm3 == LLZO.density_g_cm3


def test_lpsc_default_matches_legacy():
    """LPSC's library density (1.64) matches the legacy default — picking it
    should produce numerically identical Wh/kg to the bare-float path."""
    cfg_legacy = CellConfig()
    cfg_lpsc = CellConfig(electrolyte=LI6PS5CL)
    e_legacy = compute_energy_density(50.0, 0.45, 20.0, cfg_legacy)
    e_lpsc = compute_energy_density(50.0, 0.45, 20.0, cfg_lpsc)
    assert e_lpsc == pytest.approx(e_legacy, rel=1e-12)


def test_oxide_lowers_energy_density():
    """LLZO is ~3x denser than sulfide — heavy SE drops Wh/kg."""
    cfg_sulfide = CellConfig(electrolyte=LI6PS5CL)
    cfg_oxide = CellConfig(electrolyte=LLZO)
    e_sulfide = compute_energy_density(50.0, 0.45, 20.0, cfg_sulfide)
    e_oxide = compute_energy_density(50.0, 0.45, 20.0, cfg_oxide)
    assert e_oxide < e_sulfide


@pytest.mark.parametrize("electrolyte", [LI6PS5CL, LLZO, PEO_LITFSI, LI3YCL6])
def test_all_library_entries_produce_finite_energy(electrolyte: Electrolyte):
    cfg = CellConfig(electrolyte=electrolyte)
    e = compute_energy_density(50.0, 0.45, 20.0, cfg)
    assert e > 0
    assert e < 2000  # sanity ceiling
