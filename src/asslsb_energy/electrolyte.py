"""Solid-electrolyte material library.

Each ``Electrolyte`` carries the data needed by the energy-density model
(``density_g_cm3``) plus informational fields useful for downstream UI
(ionic conductivity, electrochemical stability window). The library at
the bottom is the source of truth for the four families typically
considered for ASSLSB design space exploration.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Electrolyte:
    """A solid-electrolyte material.

    Attributes
    ----------
    name
        Display label (e.g. ``"Li6PS5Cl"``).
    family
        Coarse class — ``"sulfide"`` / ``"oxide"`` / ``"polymer"`` / ``"halide"``.
    density_g_cm3
        Bulk density. The model uses this to compute separator mass.
    ionic_conductivity_ms_cm
        Room-temperature Li+ conductivity, mS/cm. Informational — not
        used by ``compute_energy_density``.
    stability_window_v
        ``(v_low, v_high)`` electrochemical stability window vs. Li/Li+.
        Informational.
    """

    name: str
    family: str
    density_g_cm3: float
    ionic_conductivity_ms_cm: float
    stability_window_v: tuple[float, float]


# === Library ===
# Densities and conductivities are room-temperature literature values.
# Stability windows are intrinsic (computational) windows; the practical
# windows can be wider with passivating interphases.

LI6PS5CL = Electrolyte(
    name="Li6PS5Cl",
    family="sulfide",
    density_g_cm3=1.64,
    ionic_conductivity_ms_cm=3.0,
    stability_window_v=(1.7, 2.3),
)

LLZO = Electrolyte(
    name="LLZO (Li7La3Zr2O12)",
    family="oxide",
    density_g_cm3=5.10,
    ionic_conductivity_ms_cm=0.5,
    stability_window_v=(0.05, 4.0),
)

PEO_LITFSI = Electrolyte(
    name="PEO-LiTFSI",
    family="polymer",
    density_g_cm3=1.20,
    ionic_conductivity_ms_cm=0.1,
    stability_window_v=(0.0, 4.0),
)

LI3YCL6 = Electrolyte(
    name="Li3YCl6",
    family="halide",
    density_g_cm3=2.40,
    ionic_conductivity_ms_cm=1.0,
    stability_window_v=(0.6, 4.2),
)


ELECTROLYTE_LIBRARY: dict[str, Electrolyte] = {
    LI6PS5CL.name: LI6PS5CL,
    LLZO.name: LLZO,
    PEO_LITFSI.name: PEO_LITFSI,
    LI3YCL6.name: LI3YCL6,
}


def get_electrolyte(name: str) -> Electrolyte:
    """Look up an electrolyte by name. Raises ``KeyError`` if not present."""
    if name not in ELECTROLYTE_LIBRARY:
        available = ", ".join(sorted(ELECTROLYTE_LIBRARY))
        raise KeyError(f"unknown electrolyte {name!r}; available: {available}")
    return ELECTROLYTE_LIBRARY[name]
