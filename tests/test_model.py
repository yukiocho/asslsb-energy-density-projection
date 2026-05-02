"""Regression tests pinning compute_energy_density to legacy reference values."""
import numpy as np
import pytest

from asslsb_energy import CathodeComposition, CellConfig, compute_energy_density


# Reference values produced by `legacy/original_heatmap.py` (with default
# CellConfig). Pinned to within 0.1% relative tolerance per the project
# regression rule in CLAUDE.md. Format: (thickness_um, sulfur_ratio, loading)
LEGACY_REFERENCES = {
    (50.0, 0.45, 20.0): 590.4709004417127,
    (50.0, 0.60, 5.0):  374.18374324969676,
    (30.0, 0.30, 35.0): 522.8992193082485,
    (100.0, 0.80, 10.0): 551.5090983870041,
    (50.0, 0.15, 1.0):  25.83912595339452,
}


# Pinned references for *non-default* configurations. These guard against
# silent regressions in the variant-specific code paths (bipolar bookkeeping,
# anodeless = no Li mass, etc.). Keys = a label; values = (config_kwargs,
# operating_point, expected_wh_kg).
VARIANT_REFERENCES: dict[str, tuple[dict, tuple[float, float, float], float]] = {
    # Anodeless + Li2S is the canonical "all Li sourced from cathode" design.
    "anodeless_li2s": (
        dict(cathode_active="Li2S", anode_type="anodeless"),
        (50.0, 0.45, 20.0),
        475.46029731463364,
    ),
    # Bipolar replaces the per-cell Cu+Al pair with one Al-equivalent plate
    # per inter-cell interface; should raise Wh/kg vs. the default stack.
    "bipolar_default": (
        dict(bipolar=True),
        (50.0, 0.45, 20.0),
        612.7353684228334,
    ),
    # High-energy corner near the 1000 Wh/kg iso-contour — the upper end
    # of the design window, which is exactly where the heatmap user is
    # likely to be reading off claims.
    "high_corner": (
        dict(),
        (25.0, 0.70, 30.0),
        1040.1146421236413,
    ),
    # Low-energy edge near the 0 Wh/kg side: thick separator + low loading
    # + low sulfur. Catches sign / bookkeeping bugs in the inactive-mass
    # terms that would otherwise hide on high-energy cells.
    "low_edge": (
        dict(),
        (200.0, 0.20, 2.0),
        24.338021729879607,
    ),
}


@pytest.mark.parametrize("inputs,expected", LEGACY_REFERENCES.items())
def test_legacy_regression_scalar(inputs, expected):
    """Bare-float (legacy) form reproduces pinned reference values."""
    t, p, x = inputs
    cfg = CellConfig()
    got = compute_energy_density(t, p, x, cfg)
    assert got == pytest.approx(expected, rel=1e-3)


@pytest.mark.parametrize("inputs,expected", LEGACY_REFERENCES.items())
def test_composition_object_matches_bare_float(inputs, expected):
    """Passing a CathodeComposition with the same w_sulfur is numerically
    equivalent to passing a bare float."""
    t, p, x = inputs
    cfg = CellConfig()
    via_obj = compute_energy_density(
        t, CathodeComposition.from_sulfur_ratio(p), x, cfg
    )
    via_float = compute_energy_density(t, p, x, cfg)
    assert via_obj == pytest.approx(via_float, rel=1e-12)
    assert via_obj == pytest.approx(expected, rel=1e-3)


def test_array_input_broadcasts():
    """Array inputs broadcast correctly and match scalar results pointwise."""
    cfg = CellConfig()
    t = 50.0
    p_vals = np.array([0.30, 0.45, 0.60])
    x_vals = np.array([10.0, 20.0, 30.0])
    P, X = np.meshgrid(p_vals, x_vals)
    Z = compute_energy_density(t, P, X, cfg)
    assert Z.shape == (3, 3)
    # Spot-check one cell
    expected = compute_energy_density(t, 0.45, 20.0, cfg)
    # P[1, 1] = 0.45, X[1, 1] = 20.0 (meshgrid index)
    assert Z[1, 1] == pytest.approx(expected, rel=1e-12)


def test_zero_loading_zero_energy():
    """At zero cathode loading, energy density is zero (numerator vanishes)."""
    cfg = CellConfig()
    got = compute_energy_density(50.0, 0.45, 0.0, cfg)
    assert got == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize("label", list(VARIANT_REFERENCES))
def test_variant_regression(label):
    """Pin Wh/kg for non-default configs (anodeless / bipolar / corners)
    to within 0.1% — the same regression bar as the legacy baseline."""
    cfg_kwargs, op, expected = VARIANT_REFERENCES[label]
    cfg = CellConfig(**cfg_kwargs)
    got = compute_energy_density(*op, cfg)
    assert got == pytest.approx(expected, rel=1e-3)
