"""Input validation at the model entry points.

The bookkeeping arithmetic happily accepts unphysical inputs (e.g. negative
thickness, w_sulfur > 1) and produces a meaningless number. The model's
public functions guard against this so a typo or off-by-1000 mistake in a
caller's units gets surfaced immediately as a ValueError instead of
silently propagating into a paper.
"""
import numpy as np
import pytest

from asslsb_energy import (
    CathodeComposition,
    CellConfig,
    compute_cell_metrics,
    compute_energy_density,
)


CFG = CellConfig()
OP = (50.0, 0.45, 20.0)


# --- Thickness ---


@pytest.mark.parametrize("bad_thickness", [-50.0, -1e-9, 0.0])
def test_nonpositive_thickness_raises(bad_thickness):
    """SE separator thickness must be strictly > 0."""
    with pytest.raises(ValueError, match="thickness_um"):
        compute_energy_density(bad_thickness, 0.45, 20.0, CFG)
    with pytest.raises(ValueError, match="thickness_um"):
        compute_cell_metrics(bad_thickness, 0.45, 20.0, CFG)


def test_negative_thickness_in_array_raises():
    """An array sweep with a single negative entry should still raise."""
    bad = np.array([10.0, 50.0, -1.0, 200.0])
    with pytest.raises(ValueError, match="thickness_um"):
        compute_energy_density(bad, 0.45, 20.0, CFG)


# --- Composition (bare-float / array path) ---


@pytest.mark.parametrize("bad_w_sulfur", [-0.01, 1.01, 1.5, -1.0])
def test_sulfur_fraction_out_of_range_raises(bad_w_sulfur):
    """Bare-float w_sulfur must be in [0, 1]."""
    with pytest.raises(ValueError, match="composition"):
        compute_energy_density(50.0, bad_w_sulfur, 20.0, CFG)


def test_composition_array_with_out_of_range_value_raises():
    """An array sweep with a single out-of-range entry should raise."""
    bad = np.array([0.20, 0.45, 1.50, 0.70])
    with pytest.raises(ValueError, match="composition"):
        compute_energy_density(50.0, bad, 20.0, CFG)


# --- Cathode loading ---


@pytest.mark.parametrize("bad_loading", [-0.1, -20.0])
def test_negative_loading_raises(bad_loading):
    """Loading must be >= 0; the existing zero-loading test asserts the
    boundary itself stays valid."""
    with pytest.raises(ValueError, match="cathode_loading"):
        compute_energy_density(50.0, 0.45, bad_loading, CFG)


def test_negative_loading_in_array_raises():
    bad = np.array([0.0, 5.0, 20.0, -0.5])
    with pytest.raises(ValueError, match="cathode_loading"):
        compute_energy_density(50.0, 0.45, bad, CFG)


# --- CathodeComposition path: dataclass __post_init__ catches sums ---


def test_unsummed_composition_raises():
    """Weight fractions that don't sum to 1.0 must be caught at the
    composition level (pre-existing rule, locked in here)."""
    with pytest.raises(ValueError, match="sum to 1.0"):
        CathodeComposition(
            w_sulfur=0.45, w_carbon=0.20, w_binder=0.05, w_catholyte=0.40
        )  # sums to 1.10


def test_composition_object_path_still_validates_thickness():
    """Validation runs even when composition is a CathodeComposition."""
    comp = CathodeComposition.from_sulfur_ratio(0.45)
    with pytest.raises(ValueError, match="thickness_um"):
        compute_energy_density(-50.0, comp, 20.0, CFG)


# --- Boundary cases that must NOT raise ---


def test_zero_loading_is_allowed():
    """The model must accept zero loading (returns zero energy)."""
    e = compute_energy_density(50.0, 0.45, 0.0, CFG)
    assert e == pytest.approx(0.0, abs=1e-12)


def test_unit_thickness_is_allowed():
    """Tiny but positive thickness is valid (no lower physical bound)."""
    e = compute_energy_density(0.5, 0.45, 20.0, CFG)
    assert e > 0.0


@pytest.mark.parametrize("w", [0.0, 1.0])
def test_composition_endpoints_are_allowed(w):
    """The closed interval [0, 1] is valid; only strict overflow raises."""
    e = compute_energy_density(50.0, w, 20.0, CFG)
    assert e >= 0.0
