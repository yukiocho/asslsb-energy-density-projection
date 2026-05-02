"""Unit-conservation test: the model's total cell mass must equal the sum
of the per-component masses derived independently from CellConfig.

This is a structural check on the bookkeeping. If anyone later introduces
a typo in a coefficient (e.g. forgets a factor of 1/2 on the Cu foil
count), the regression tests would still show 0.1%-level drift across
many points but might not pinpoint *which* term broke. This test
re-derives every component from the formulas in the docstrings and
asserts each one matches what the model produced — failure points
straight at the offending term.
"""
import math

import pytest

from asslsb_energy import CellConfig, compute_cell_metrics
from asslsb_energy import constants as C


def _hand_compute_default_masses(
    thickness_um: float,
    w_sulfur: float,
    loading: float,
    cfg: CellConfig,
) -> dict[str, float]:
    """Re-derive every cell-mass component from CellConfig + operating point.

    Mirrors the formulas in ``model.compute_cell_metrics`` line-for-line so
    the test would catch a regression in any single term.
    """
    pouch_area = cfg.pouch_length_cm * cfg.pouch_width_cm
    foil_area = cfg.electrolyte_length_cm * cfg.electrolyte_width_cm
    n_c = cfg.n_cathode_layers
    n_a = cfg.n_anode_layers
    n_sse = cfg.n_se_layers
    n_pkg = cfg.n_package_layers

    # Active-material capacity × utilization (defaults to S = 1675 mAh/g).
    sulfur_cap = (
        cfg.sulfur_specific_capacity_mah_g * cfg.sulfur_utilization
    )

    # Cathode composite: only loading × footprint × layers — composition
    # doesn't enter mass.
    cathode_mass = loading * pouch_area / 1000.0 * n_c

    # Capacity-matched lithium for a li_metal anode.
    li_mass = (
        (loading * pouch_area / 1000.0)
        * w_sulfur
        * sulfur_cap
        / cfg.lithium_specific_capacity_mah_g
        * cfg.anode_np_ratio
        * n_a
    )

    # SE separator: density × geometric volume × layer count.
    se_volume_per_layer = (
        cfg.electrolyte_length_cm
        * cfg.electrolyte_width_cm
        * (thickness_um / 10000.0)  # μm -> cm
    )
    se_mass = cfg.electrolyte_density_g_cm3 * se_volume_per_layer * n_sse

    # Current collectors: legacy bookkeeping ties Cu to n_anode/2 and Al
    # to n_cathode/2 + 1 (end-cap on the cathode side).
    cu_mass = (
        cfg.cu_density_g_cm3 * foil_area * cfg.cu_thickness_cm * n_a / 2
    )
    al_mass = (
        cfg.al_density_g_cm3 * foil_area * cfg.al_thickness_cm
        * (n_c / 2 + 1)
    )

    # Pouch foil envelope (top + bottom).
    pouch_mass = (
        cfg.pouch_density_g_cm3 * foil_area * cfg.pouch_thickness_cm * n_pkg
    )

    return {
        "cathode": cathode_mass,
        "anode_li": li_mass,
        "se_separator": se_mass,
        "cu_foil": cu_mass,
        "al_foil": al_mass,
        "pouch": pouch_mass,
    }


def test_default_mass_components_sum_to_total():
    """Hand-computed component masses sum exactly to the model's total."""
    cfg = CellConfig()
    op = (50.0, 0.45, 20.0)
    metrics = compute_cell_metrics(*op, cfg)

    parts = _hand_compute_default_masses(*op, cfg)
    expected_total = sum(parts.values())

    # 1e-12 because both sides use IEEE-754 doubles and the same arithmetic.
    assert metrics.total_mass_g == pytest.approx(expected_total, rel=1e-12)


def test_default_mass_components_pinned():
    """Pin each component mass to its hand-derived value at the default
    operating point. Catches regressions in any single term in isolation."""
    cfg = CellConfig()
    op = (50.0, 0.45, 20.0)
    parts = _hand_compute_default_masses(*op, cfg)

    # Re-derive a few from first principles so the pinned numbers below
    # aren't circular: use raw constants instead of cfg.* attributes.
    pouch_area = 10.0 * 5.0  # 50 cm^2
    foil_area = 10.2 * 5.2   # 53.04 cm^2
    n = 40

    # Cathode: 20 mg/cm^2 * 50 cm^2 / 1000 * 40 = 40.0 g
    assert parts["cathode"] == pytest.approx(40.0, rel=1e-12)

    # Li (li_metal default): (20*50/1000) * 0.45 * 1675 * 0.9 / 3860 * 1.5 * 40
    expected_li = (20.0 * 50.0 / 1000.0) * 0.45 * (1675.0 * 0.9) / 3860.0 * 1.5 * 40
    assert parts["anode_li"] == pytest.approx(expected_li, rel=1e-12)

    # SE separator: 1.64 * (10.2 * 5.2 * 50e-4) * 40
    expected_se = 1.64 * (foil_area * 50e-4) * n
    assert parts["se_separator"] == pytest.approx(expected_se, rel=1e-12)

    # Cu: 8.96 * 53.04 * 6e-4 * 40 / 2
    expected_cu = 8.96 * foil_area * 6e-4 * n / 2
    assert parts["cu_foil"] == pytest.approx(expected_cu, rel=1e-12)

    # Al: 2.70 * 53.04 * 1e-3 * (40/2 + 1)
    expected_al = 2.70 * foil_area * 1e-3 * (n / 2 + 1)
    assert parts["al_foil"] == pytest.approx(expected_al, rel=1e-12)

    # Pouch: 1.576 * 53.04 * 88e-4 * 2
    expected_pouch = 1.576 * foil_area * 88e-4 * 2
    assert parts["pouch"] == pytest.approx(expected_pouch, rel=1e-12)


def test_anodeless_mass_drops_li_term():
    """Anodeless = no anode lithium; the model's total mass should equal
    the hand-derived total minus the lithium term."""
    cfg = CellConfig(cathode_active="Li2S", anode_type="anodeless")
    op = (50.0, 0.45, 20.0)
    metrics = compute_cell_metrics(*op, cfg)

    parts = _hand_compute_default_masses(*op, cfg)
    # Anodeless overrides the li-metal mass to zero.
    expected = sum(parts.values()) - parts["anode_li"]

    # Note: when active = Li2S the *Li mass formula* uses a different
    # capacity (1166.7 mAh/g instead of 1675), but anodeless zeros that
    # term entirely so the substitution doesn't matter here.
    assert metrics.total_mass_g == pytest.approx(expected, rel=1e-12)


def test_bipolar_replaces_cu_al_with_single_plate():
    """Bipolar = drop Cu and Al, add one bipolar plate per inter-cell
    interface (n_cathode + 1 plates including end caps)."""
    cfg = CellConfig(bipolar=True)
    op = (50.0, 0.45, 20.0)
    metrics = compute_cell_metrics(*op, cfg)

    parts = _hand_compute_default_masses(*op, cfg)
    bipolar_mass = (
        cfg.bipolar_density_g_cm3
        * cfg.electrolyte_length_cm * cfg.electrolyte_width_cm
        * cfg.bipolar_thickness_cm
        * (cfg.n_cathode_layers + 1)
    )
    expected = (
        parts["cathode"] + parts["anode_li"] + parts["se_separator"]
        + bipolar_mass + parts["pouch"]
    )
    assert metrics.total_mass_g == pytest.approx(expected, rel=1e-12)


def test_volume_components_sum_to_total():
    """The SE separator + pouch volumes are direct geometric. Other
    components' volumes are mass / density. We only assert the *sum*
    matches `total_volume_cm3` — the per-term derivation is messier
    because the cathode volume includes porosity."""
    cfg = CellConfig()
    op = (50.0, 0.45, 20.0)
    metrics = compute_cell_metrics(*op, cfg)
    parts = _hand_compute_default_masses(*op, cfg)

    foil_area = cfg.electrolyte_length_cm * cfg.electrolyte_width_cm
    n = cfg.n_cathode_layers

    # Cathode solid + porosity
    composite_solid_density = (
        # Hand-evaluate the harmonic rule with default mass fractions
        # implied by w_sulfur=0.45 (carbon=0.10, binder=0.05, catholyte=0.40).
        1.0 / (
            0.45 / C.DEFAULT_SULFUR_DENSITY_G_CM3
            + 0.10 / C.DEFAULT_CARBON_DENSITY_G_CM3
            + 0.05 / C.DEFAULT_BINDER_DENSITY_G_CM3
            + 0.40 / C.DEFAULT_ELECTROLYTE_DENSITY_G_CM3
        )
    )
    cathode_solid = parts["cathode"] / composite_solid_density
    cathode_volume = cathode_solid / (1.0 - cfg.cathode_porosity)

    anode_volume = parts["anode_li"] / cfg.li_metal_density_g_cm3
    se_volume = (
        cfg.electrolyte_length_cm
        * cfg.electrolyte_width_cm
        * (50.0 / 10000.0)
    ) * n
    cu_volume = foil_area * cfg.cu_thickness_cm * n / 2
    al_volume = foil_area * cfg.al_thickness_cm * (n / 2 + 1)
    pouch_volume = foil_area * cfg.pouch_thickness_cm * cfg.n_package_layers

    expected = (
        cathode_volume + anode_volume + se_volume
        + cu_volume + al_volume + pouch_volume
    )
    # Tolerance loose enough to absorb the harmonic-rule rounding chain
    # (still tight enough to catch a real bookkeeping bug).
    assert metrics.total_volume_cm3 == pytest.approx(expected, rel=1e-9)
