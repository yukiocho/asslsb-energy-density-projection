"""Pure-function energy-density model. No matplotlib, no module-level state."""
from __future__ import annotations

import numpy as np

from .composition import CathodeComposition
from .config import CellConfig


def compute_energy_density(
    thickness_um: float | np.ndarray,
    composition: CathodeComposition | float | np.ndarray,
    cathode_loading_mg_cm2: float | np.ndarray,
    config: CellConfig,
) -> float | np.ndarray:
    """Cell-level gravimetric energy density (Wh/kg).

    Inputs may be scalar or numpy arrays of mutually broadcastable shape.

    Parameters
    ----------
    thickness_um
        Catholyte (solid-electrolyte separator) thickness, micrometers.
    composition
        Cathode composition. Pass a ``CathodeComposition`` for the explicit
        4-fraction breakdown (validated to sum to 1.0), or a bare ``float`` /
        ``np.ndarray`` of sulfur weight fractions for the legacy single-value
        form (back-compat — useful for sweep studies that vary sulfur ratio
        across a grid).
    cathode_loading_mg_cm2
        Total composite-cathode areal loading, mg/cm^2.
    config
        Cell configuration (geometry, materials, stack counts).

    Returns
    -------
    Wh/kg as ``float`` for scalar inputs, or ``np.ndarray`` for array inputs.

    Notes
    -----
    Cathode mass depends only on the *total* areal loading, not the
    composition — so the bare-float form is numerically equivalent to a
    ``CathodeComposition`` with the same ``w_sulfur``. The other three
    fractions are stored for downstream features (volumetric energy density,
    cathode porosity, etc.) added in later phases.
    """
    if isinstance(composition, CathodeComposition):
        w_sulfur: float | np.ndarray = composition.w_sulfur
    else:
        w_sulfur = composition

    cfg = config

    pouch_area = cfg.pouch_area_cm2
    foil_area = cfg.foil_area_cm2
    # Active-material capacity × utilization. Dispatches on cfg.cathode_active
    # (S: 1675 mAh/g, Li2S: 1167 mAh/g). The legacy default "S" reproduces the
    # historical sulfur_cap value exactly.
    sulfur_cap = cfg.effective_active_specific_capacity_mah_g

    # --- Energy (Wh) ---
    energy_wh = (
        cfg.voltage_v
        * (sulfur_cap / 1000.0)               # Ah/g
        * (cathode_loading_mg_cm2 / 1000.0)   # g/cm^2
        * w_sulfur                            # sulfur fraction
        * pouch_area                          # cm^2
        * cfg.n_cathode_layers
    )

    # --- Component masses (g) ---
    cathode_mass = cathode_loading_mg_cm2 * pouch_area / 1000.0 * cfg.n_cathode_layers

    # Capacity-matched lithium mass per cell, before architecture adjustment.
    li_mass_per_stack = (
        (cathode_loading_mg_cm2 * pouch_area / 1000.0)
        * w_sulfur
        * sulfur_cap
        / cfg.lithium_specific_capacity_mah_g
        * cfg.anode_np_ratio
        * cfg.n_anode_layers
    )
    if cfg.anode_type == "li_metal":
        anode_mass = li_mass_per_stack
    elif cfg.anode_type == "anodeless":
        # No pre-deposited Li; the only anode-side mass is the Cu foil
        # (already accounted for as `cu_mass` below).
        anode_mass = li_mass_per_stack * 0.0  # preserves array shape if any input is an ndarray
    elif cfg.anode_type == "li_in_alloy":
        # 1:1 atomic LiIn alloy: each gram of capacity-matched Li carries
        # M(In)/M(Li) ≈ 16.5 g of indium along with it.
        anode_mass = li_mass_per_stack * (1.0 + cfg.indium_to_lithium_mass_ratio)
    else:
        raise ValueError(f"unknown anode_type {cfg.anode_type!r}")

    se_volume_cm3 = (
        cfg.electrolyte_length_cm
        * cfg.electrolyte_width_cm
        * (thickness_um / 10000.0)  # um -> cm
    )
    se_mass = cfg.effective_electrolyte_density_g_cm3 * se_volume_cm3 * cfg.n_se_layers

    if cfg.bipolar:
        # One bipolar plate per inter-cell interface, plus 2 end caps:
        # n_cathode_layers + 1 plates total. Replaces the Cu/Al pair.
        cu_mass = 0.0
        al_mass = 0.0
        bipolar_mass = (
            cfg.bipolar_density_g_cm3 * foil_area * cfg.bipolar_thickness_cm
            * (cfg.n_cathode_layers + 1)
        )
    else:
        cu_mass = (
            cfg.cu_density_g_cm3 * foil_area * cfg.cu_thickness_cm * cfg.n_anode_layers / 2
        )
        al_mass = (
            cfg.al_density_g_cm3 * foil_area * cfg.al_thickness_cm
            * (cfg.n_cathode_layers / 2 + 1)
        )
        bipolar_mass = 0.0
    pouch_mass = (
        cfg.pouch_density_g_cm3 * foil_area * cfg.pouch_thickness_cm
        * cfg.n_package_layers
    )

    total_mass_g = (
        cathode_mass + anode_mass + se_mass
        + cu_mass + al_mass + bipolar_mass + pouch_mass
    )

    return energy_wh / total_mass_g * 1000.0  # Wh/kg
