"""Solid-electrolyte material library.

Each ``Electrolyte`` carries the data needed by the energy-density model
(``density_g_cm3``) plus informational fields useful for downstream UI
(ionic conductivity, electrochemical stability window). The library
covers the four families typically considered for ASSLSB design space
exploration: argyrodite/thio-LISICON sulfides, halides (Li3MX6),
oxides (LLZO-class), and polymer (PEO-LiTFSI).

Densities follow widely-cited literature values; ionic conductivities
and stability windows are intrinsic / computational and indicative only.
Override ``density_g_cm3`` on an instance — or pass a custom
``Electrolyte`` to ``CellConfig.electrolyte`` / ``CellConfig.catholyte`` —
for material-specific tuning.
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
        Bulk density. The model uses this to compute separator and
        catholyte mass.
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
# Densities are user-supplied / literature; conductivities and stability
# windows are indicative literature values for orientation.

# --- Sulfides (argyrodite & thio-LISICON family) ---
LI6PS5CL = Electrolyte(
    name="Li6PS5Cl",
    family="sulfide",
    density_g_cm3=1.64,
    ionic_conductivity_ms_cm=3.0,
    stability_window_v=(1.7, 2.3),
)

LI55PS5CL15 = Electrolyte(
    name="Li5.5PS5Cl1.5",
    family="sulfide",
    density_g_cm3=1.64,
    ionic_conductivity_ms_cm=8.0,  # Cl-rich argyrodite, ~8 mS/cm reported
    stability_window_v=(1.7, 2.3),
)

LI6PS5BR = Electrolyte(
    name="Li6PS5Br",
    family="sulfide",
    density_g_cm3=1.90,
    ionic_conductivity_ms_cm=1.5,
    stability_window_v=(1.7, 2.3),
)

LI6PS5I = Electrolyte(
    name="Li6PS5I",
    family="sulfide",
    density_g_cm3=2.15,
    ionic_conductivity_ms_cm=0.4,
    stability_window_v=(1.7, 2.3),
)

BETA_LI3PS4 = Electrolyte(
    name="β-Li3PS4",
    family="sulfide",
    density_g_cm3=1.83,
    ionic_conductivity_ms_cm=0.2,
    stability_window_v=(1.7, 2.4),
)

LI10SNP2S12 = Electrolyte(
    name="Li10SnP2S12",
    family="sulfide",
    density_g_cm3=1.80,
    ionic_conductivity_ms_cm=4.0,
    stability_window_v=(1.7, 2.3),
)

LI10GEP2S12 = Electrolyte(
    name="Li10GeP2S12",
    family="sulfide",
    density_g_cm3=2.04,
    ionic_conductivity_ms_cm=12.0,
    stability_window_v=(1.7, 2.3),
)

# --- Halides (Li3MX6) ---
LI3INCL6 = Electrolyte(
    name="Li3InCl6",
    family="halide",
    density_g_cm3=2.59,
    ionic_conductivity_ms_cm=1.5,
    stability_window_v=(2.0, 4.2),
)

LI3YCL6 = Electrolyte(
    name="Li3YCl6",
    family="halide",
    density_g_cm3=1.80,
    ionic_conductivity_ms_cm=1.0,
    stability_window_v=(0.6, 4.2),
)

# --- Oxides ---
LLZO = Electrolyte(
    name="LLZO",
    family="oxide",
    density_g_cm3=5.01,
    ionic_conductivity_ms_cm=0.5,
    stability_window_v=(0.05, 4.0),
)

# --- Polymer ---
PEO_LITFSI = Electrolyte(
    name="PEO-LiTFSI",
    family="polymer",
    density_g_cm3=1.30,
    ionic_conductivity_ms_cm=0.1,
    stability_window_v=(0.0, 4.0),
)


# Insertion order is the UI display order: sulfides → halides → oxide → polymer.
ELECTROLYTE_LIBRARY: dict[str, Electrolyte] = {
    LI6PS5CL.name: LI6PS5CL,
    LI55PS5CL15.name: LI55PS5CL15,
    LI6PS5BR.name: LI6PS5BR,
    LI6PS5I.name: LI6PS5I,
    BETA_LI3PS4.name: BETA_LI3PS4,
    LI10SNP2S12.name: LI10SNP2S12,
    LI10GEP2S12.name: LI10GEP2S12,
    LI3INCL6.name: LI3INCL6,
    LI3YCL6.name: LI3YCL6,
    LLZO.name: LLZO,
    PEO_LITFSI.name: PEO_LITFSI,
}


def get_electrolyte(name: str) -> Electrolyte:
    """Look up an electrolyte by name. Raises ``KeyError`` if not present."""
    if name not in ELECTROLYTE_LIBRARY:
        available = ", ".join(sorted(ELECTROLYTE_LIBRARY))
        raise KeyError(f"unknown electrolyte {name!r}; available: {available}")
    return ELECTROLYTE_LIBRARY[name]
