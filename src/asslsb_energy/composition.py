"""Composite-cathode mass-fraction breakdown."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import ClassVar

from . import constants as C


@dataclass(frozen=True)
class CathodeComposition:
    """Mass fractions of components in the composite cathode (must sum to 1.0).

    A real ASSLSB composite cathode is a four-component mixture: active sulfur,
    conductive carbon, polymer binder, and *catholyte* (the portion of solid
    electrolyte mixed inside the cathode layer to provide ionic transport).
    The catholyte here is distinct from the SE separator layer — that one is
    tracked separately on `CellConfig`.

    All four fields are scalar weight fractions in ``[0, 1]`` and must sum to
    1.0 within ``SUM_TOLERANCE``. Sweep studies that vary the sulfur fraction
    across many points should pass a bare ``float`` / ``np.ndarray`` to
    ``compute_energy_density`` instead of constructing one of these per grid
    cell — see the polymorphic ``composition`` parameter on that function.
    """

    w_sulfur: float
    w_carbon: float
    w_binder: float
    w_catholyte: float

    SUM_TOLERANCE: ClassVar[float] = 1e-6

    def __post_init__(self) -> None:
        for name, val in (
            ("w_sulfur", self.w_sulfur),
            ("w_carbon", self.w_carbon),
            ("w_binder", self.w_binder),
            ("w_catholyte", self.w_catholyte),
        ):
            if not (0.0 <= val <= 1.0):
                raise ValueError(f"{name} must be in [0, 1]; got {val!r}")
        total = self.w_sulfur + self.w_carbon + self.w_binder + self.w_catholyte
        if not math.isclose(total, 1.0, abs_tol=self.SUM_TOLERANCE):
            raise ValueError(
                "Cathode mass fractions must sum to 1.0 "
                f"(within {self.SUM_TOLERANCE}); got {total:.8f} "
                f"(w_sulfur={self.w_sulfur}, w_carbon={self.w_carbon}, "
                f"w_binder={self.w_binder}, w_catholyte={self.w_catholyte})"
            )

    @classmethod
    def from_sulfur_ratio(
        cls,
        w_sulfur: float,
        *,
        w_carbon: float = 0.10,
        w_binder: float = 0.05,
    ) -> "CathodeComposition":
        """Construct a composition from a single sulfur fraction.

        Holds ``w_carbon`` and ``w_binder`` at typical lab values and lets
        ``w_catholyte`` absorb the remainder. This is the backward-compatible
        bridge for callers that previously used a single sulfur ratio.

        Raises
        ------
        ValueError
            If the implied ``w_catholyte`` is negative — i.e., if
            ``w_sulfur + w_carbon + w_binder > 1``.
        """
        w_catholyte = 1.0 - float(w_sulfur) - w_carbon - w_binder
        return cls(
            w_sulfur=float(w_sulfur),
            w_carbon=w_carbon,
            w_binder=w_binder,
            w_catholyte=w_catholyte,
        )

    def composite_solid_density_g_cm3(
        self,
        electrolyte_density_g_cm3: float,
        *,
        active_density_g_cm3: float = C.DEFAULT_SULFUR_DENSITY_G_CM3,
        carbon_density_g_cm3: float = C.DEFAULT_CARBON_DENSITY_G_CM3,
        binder_density_g_cm3: float = C.DEFAULT_BINDER_DENSITY_G_CM3,
    ) -> float:
        """Solid-only density of the composite cathode (no porosity).

        Mass-fraction harmonic rule: 1/ρ = Σ (w_i / ρ_i). Pass
        ``active_density_g_cm3=DEFAULT_LI2S_DENSITY_G_CM3`` if the cathode
        active is Li2S instead of S.
        """
        return 1.0 / (
            self.w_sulfur / active_density_g_cm3
            + self.w_carbon / carbon_density_g_cm3
            + self.w_binder / binder_density_g_cm3
            + self.w_catholyte / electrolyte_density_g_cm3
        )
