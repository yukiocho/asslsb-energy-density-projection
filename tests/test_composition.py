"""Tests for CathodeComposition validation and the from_sulfur_ratio factory."""
import math

import pytest

from asslsb_energy import CathodeComposition


def test_valid_composition_constructs():
    c = CathodeComposition(
        w_sulfur=0.60, w_carbon=0.15, w_binder=0.05, w_catholyte=0.20
    )
    assert math.isclose(
        c.w_sulfur + c.w_carbon + c.w_binder + c.w_catholyte, 1.0
    )


def test_sum_must_equal_one():
    with pytest.raises(ValueError, match="sum to 1.0"):
        CathodeComposition(
            w_sulfur=0.50, w_carbon=0.30, w_binder=0.30, w_catholyte=0.30
        )


def test_negative_fraction_rejected():
    with pytest.raises(ValueError, match="must be in"):
        CathodeComposition(
            w_sulfur=-0.1, w_carbon=0.5, w_binder=0.3, w_catholyte=0.3
        )


def test_fraction_above_one_rejected():
    with pytest.raises(ValueError, match="must be in"):
        CathodeComposition(
            w_sulfur=1.5, w_carbon=0.0, w_binder=0.0, w_catholyte=-0.5
        )


def test_from_sulfur_ratio_default_split():
    c = CathodeComposition.from_sulfur_ratio(0.60)
    assert c.w_sulfur == 0.60
    assert c.w_carbon == 0.10
    assert c.w_binder == 0.05
    assert math.isclose(c.w_catholyte, 0.25)


def test_from_sulfur_ratio_custom_carbon_binder():
    c = CathodeComposition.from_sulfur_ratio(0.50, w_carbon=0.20, w_binder=0.10)
    assert math.isclose(c.w_catholyte, 0.20)


def test_from_sulfur_ratio_overflow_rejected():
    """If w_sulfur + w_carbon + w_binder > 1, implied w_catholyte goes negative."""
    with pytest.raises(ValueError, match="must be in"):
        CathodeComposition.from_sulfur_ratio(0.90, w_carbon=0.10, w_binder=0.10)
