"""Pure-function energy-density model. No matplotlib, no module-level state."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .composition import CathodeComposition
from .config import CellConfig


@dataclass(frozen=True)
class CellMetrics:
    """Result of ``compute_cell_metrics``.

    Each field is either a ``float`` (scalar inputs) or ``np.ndarray``
    (broadcast inputs), matching the input shape. ``pack_*`` fields are
    cell-level values multiplied by ``CellConfig.cell_to_pack_ratio``.
    """

    gravimetric_wh_kg: Any
    volumetric_wh_l: Any
    energy_wh: Any
    total_mass_g: Any
    total_volume_cm3: Any
    pack_gravimetric_wh_kg: Any
    pack_volumetric_wh_l: Any


def _validate_inputs(
    thickness_um: float | np.ndarray,
    composition: CathodeComposition | float | np.ndarray,
    cathode_loading_mg_cm2: float | np.ndarray,
) -> None:
    """Sanity-check the three runtime inputs.

    Catches the obvious unphysical values at the entry point so the
    bookkeeping never silently produces a meaningless number. Array
    inputs are checked with ``np.any(... < threshold)`` to handle the
    heatmap path. ``CathodeComposition`` already validates itself in
    ``__post_init__`` — the bare-float / array path is checked here.
    """
    if np.any(np.asarray(thickness_um) <= 0.0):
        raise ValueError(
            f"thickness_um must be > 0; got {thickness_um!r}"
        )
    if np.any(np.asarray(cathode_loading_mg_cm2) < 0.0):
        raise ValueError(
            "cathode_loading_mg_cm2 must be >= 0; got "
            f"{cathode_loading_mg_cm2!r}"
        )
    if not isinstance(composition, CathodeComposition):
        comp_arr = np.asarray(composition)
        if np.any(comp_arr < 0.0) or np.any(comp_arr > 1.0):
            raise ValueError(
                "composition (sulfur weight fraction) must be in [0, 1]; "
                f"got {composition!r}"
            )


def _resolve_composition(
    composition: CathodeComposition | float | np.ndarray,
) -> tuple[Any, CathodeComposition | None]:
    """Return ``(w_sulfur, full_composition_or_None)``.

    Bare-float / array callers don't supply the carbon/binder/catholyte
    breakdown; we synthesize a ``CathodeComposition`` from
    ``from_sulfur_ratio`` only when the value is a scalar so the volume
    helpers (which need composite density) have a fixed reference. Array
    sweeps never need it because the volumetric path takes its own scalar.
    """
    if isinstance(composition, CathodeComposition):
        return composition.w_sulfur, composition
    full: CathodeComposition | None = None
    if np.isscalar(composition):
        try:
            full = CathodeComposition.from_sulfur_ratio(float(composition))
        except ValueError:
            # If the implied catholyte fraction is negative the user just
            # gets None for the full composition; volumetric paths will
            # raise if they need it.
            full = None
    return composition, full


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
    _validate_inputs(thickness_um, composition, cathode_loading_mg_cm2)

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
    # Composite (SE + electrolyte-side binder) density. Reduces to bare
    # SE density when electrolyte_binder_mass_ratio == 0 (legacy default).
    se_mass = cfg.effective_se_separator_density_g_cm3 * se_volume_cm3 * cfg.n_se_layers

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


def compute_cell_metrics(
    thickness_um: float | np.ndarray,
    composition: CathodeComposition | float | np.ndarray,
    cathode_loading_mg_cm2: float | np.ndarray,
    config: CellConfig,
) -> CellMetrics:
    """Gravimetric and volumetric energy densities in one pass.

    The gravimetric value is bit-identical to ``compute_energy_density`` —
    this function just additionally computes total cell volume by summing
    component volumes (cathode/SE/anode/foils/pouch), accounting for
    cathode porosity. Active-material density defaults to S (2.07 g/cm³)
    or Li2S (1.66) based on ``config.cathode_active``.
    """
    _validate_inputs(thickness_um, composition, cathode_loading_mg_cm2)
    cfg = config
    w_sulfur, full_comp = _resolve_composition(composition)

    pouch_area = cfg.pouch_area_cm2
    foil_area = cfg.foil_area_cm2
    sulfur_cap = cfg.effective_active_specific_capacity_mah_g

    energy_wh = (
        cfg.voltage_v
        * (sulfur_cap / 1000.0)
        * (cathode_loading_mg_cm2 / 1000.0)
        * w_sulfur
        * pouch_area
        * cfg.n_cathode_layers
    )

    # --- Masses (g): same arithmetic as compute_energy_density ---
    cathode_mass = cathode_loading_mg_cm2 * pouch_area / 1000.0 * cfg.n_cathode_layers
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
        anode_density = cfg.li_metal_density_g_cm3
    elif cfg.anode_type == "anodeless":
        anode_mass = li_mass_per_stack * 0.0
        anode_density = cfg.li_metal_density_g_cm3  # unused (mass is 0)
    elif cfg.anode_type == "li_in_alloy":
        anode_mass = li_mass_per_stack * (1.0 + cfg.indium_to_lithium_mass_ratio)
        anode_density = cfg.li_in_alloy_density_g_cm3
    else:
        raise ValueError(f"unknown anode_type {cfg.anode_type!r}")

    se_volume_cm3 = (
        cfg.electrolyte_length_cm * cfg.electrolyte_width_cm
        * (thickness_um / 10000.0)
    )
    se_mass = cfg.effective_se_separator_density_g_cm3 * se_volume_cm3 * cfg.n_se_layers

    if cfg.bipolar:
        cu_mass = 0.0
        al_mass = 0.0
        bipolar_mass = (
            cfg.bipolar_density_g_cm3 * foil_area * cfg.bipolar_thickness_cm
            * (cfg.n_cathode_layers + 1)
        )
        bipolar_volume_cm3 = (
            foil_area * cfg.bipolar_thickness_cm * (cfg.n_cathode_layers + 1)
        )
        cu_volume_cm3 = 0.0
        al_volume_cm3 = 0.0
    else:
        cu_mass = (
            cfg.cu_density_g_cm3 * foil_area * cfg.cu_thickness_cm * cfg.n_anode_layers / 2
        )
        al_mass = (
            cfg.al_density_g_cm3 * foil_area * cfg.al_thickness_cm
            * (cfg.n_cathode_layers / 2 + 1)
        )
        bipolar_mass = 0.0
        cu_volume_cm3 = foil_area * cfg.cu_thickness_cm * cfg.n_anode_layers / 2
        al_volume_cm3 = (
            foil_area * cfg.al_thickness_cm * (cfg.n_cathode_layers / 2 + 1)
        )
        bipolar_volume_cm3 = 0.0
    pouch_mass = (
        cfg.pouch_density_g_cm3 * foil_area * cfg.pouch_thickness_cm
        * cfg.n_package_layers
    )

    total_mass_g = (
        cathode_mass + anode_mass + se_mass
        + cu_mass + al_mass + bipolar_mass + pouch_mass
    )

    # --- Volumes (cm³) ---
    # SE separator and pouch volumes are direct from geometry.
    pouch_volume_cm3 = foil_area * cfg.pouch_thickness_cm * cfg.n_package_layers

    # Active-material density defaults to S, Li2S, or FeS2 per cathode_active.
    from . import constants as C
    if cfg.cathode_active == "Li2S":
        active_density = C.DEFAULT_LI2S_DENSITY_G_CM3
    elif cfg.cathode_active == "FeS2":
        active_density = C.DEFAULT_FES2_DENSITY_G_CM3
    else:  # "S"
        active_density = C.DEFAULT_SULFUR_DENSITY_G_CM3
    if full_comp is None:
        # User passed a bare float that couldn't be coerced to a full
        # composition (e.g. w_sulfur > 0.85). Fall back to active-only
        # density, which slightly under-counts the cathode volume.
        composite_solid_density = active_density
    else:
        # Catholyte (SE mixed inside the composite) can be different from
        # the separator SE — use the catholyte density here.
        composite_solid_density = full_comp.composite_solid_density_g_cm3(
            cfg.effective_catholyte_density_g_cm3,
            active_density_g_cm3=active_density,
        )
    cathode_solid_volume = cathode_mass / composite_solid_density
    cathode_volume_cm3 = cathode_solid_volume / (1.0 - cfg.cathode_porosity)

    if cfg.anode_type == "anodeless":
        anode_volume_cm3 = anode_mass * 0.0
    else:
        anode_volume_cm3 = anode_mass / anode_density

    total_volume_cm3 = (
        cathode_volume_cm3 + anode_volume_cm3 + se_volume_cm3 * cfg.n_se_layers
        + cu_volume_cm3 + al_volume_cm3 + bipolar_volume_cm3 + pouch_volume_cm3
    )

    gravimetric_wh_kg = energy_wh / total_mass_g * 1000.0
    volumetric_wh_l = energy_wh / total_volume_cm3 * 1000.0

    return CellMetrics(
        gravimetric_wh_kg=gravimetric_wh_kg,
        volumetric_wh_l=volumetric_wh_l,
        energy_wh=energy_wh,
        total_mass_g=total_mass_g,
        total_volume_cm3=total_volume_cm3,
        pack_gravimetric_wh_kg=gravimetric_wh_kg * cfg.cell_to_pack_ratio,
        pack_volumetric_wh_l=volumetric_wh_l * cfg.cell_to_pack_ratio,
    )


def compute_volumetric_energy_density(
    thickness_um: float | np.ndarray,
    composition: CathodeComposition | float | np.ndarray,
    cathode_loading_mg_cm2: float | np.ndarray,
    config: CellConfig,
) -> float | np.ndarray:
    """Cell-level volumetric energy density (Wh/L). See ``compute_cell_metrics``."""
    return compute_cell_metrics(
        thickness_um, composition, cathode_loading_mg_cm2, config
    ).volumetric_wh_l
