"""Pure-function energy-density model. No matplotlib, no module-level state."""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Any

import numpy as np

from . import constants as C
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


# Component labels used by both breakdowns and downstream plots. Order
# is the canonical "stack order" the legacy figure used.
COMPONENT_LABELS: tuple[str, ...] = (
    "cathode",
    "anode",
    "se_separator",
    "cu",
    "al",
    "bipolar",
    "pouch",
)


@dataclass(frozen=True)
class MassBreakdown:
    """Per-component cell mass (g). Sum equals ``CellMetrics.total_mass_g``.

    Components that don't apply to a config sit at 0.0 (e.g. ``cu``/``al``
    are zero in a bipolar stack; ``bipolar`` is zero in a non-bipolar one;
    ``anode`` is zero for ``anode_type="anodeless"``).
    """

    cathode: float
    anode: float
    se_separator: float
    cu: float
    al: float
    bipolar: float
    pouch: float

    @property
    def total(self) -> float:
        return (
            self.cathode + self.anode + self.se_separator
            + self.cu + self.al + self.bipolar + self.pouch
        )

    def as_dict(self, *, drop_zero: bool = False) -> dict[str, float]:
        d = {f.name: getattr(self, f.name) for f in dataclasses.fields(self)}
        if drop_zero:
            d = {k: v for k, v in d.items() if v > 0.0}
        return d


@dataclass(frozen=True)
class VolumeBreakdown:
    """Per-component cell volume (cm³). Sum equals
    ``CellMetrics.total_volume_cm3``. The cathode entry includes porosity
    (i.e. is the *occupied* composite volume, not the solid-only volume)."""

    cathode: float
    anode: float
    se_separator: float
    cu: float
    al: float
    bipolar: float
    pouch: float

    @property
    def total(self) -> float:
        return (
            self.cathode + self.anode + self.se_separator
            + self.cu + self.al + self.bipolar + self.pouch
        )

    def as_dict(self, *, drop_zero: bool = False) -> dict[str, float]:
        d = {f.name: getattr(self, f.name) for f in dataclasses.fields(self)}
        if drop_zero:
            d = {k: v for k, v in d.items() if v > 0.0}
        return d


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


def _active_density_g_cm3(cfg: CellConfig) -> float:
    """Per-active-material density used in the cathode-composite volume."""
    if cfg.cathode_active == "Li2S":
        return C.DEFAULT_LI2S_DENSITY_G_CM3
    if cfg.cathode_active == "FeS2":
        return C.DEFAULT_FES2_DENSITY_G_CM3
    return C.DEFAULT_SULFUR_DENSITY_G_CM3


def _component_masses_g(
    thickness_um: float | np.ndarray,
    w_sulfur: float | np.ndarray,
    cathode_loading_mg_cm2: float | np.ndarray,
    cfg: CellConfig,
) -> dict[str, Any]:
    """Single source of truth for the cell mass bookkeeping.

    Each value is the same scalar/array the legacy formulas produced;
    callers that need a total just sum the dict's values. Broadcasts
    naturally when any of the three runtime inputs is an ``np.ndarray``.
    """
    pouch_area = cfg.pouch_area_cm2
    foil_area = cfg.foil_area_cm2
    sulfur_cap = cfg.effective_active_specific_capacity_mah_g

    cathode = (
        cathode_loading_mg_cm2 * pouch_area / 1000.0 * cfg.n_cathode_layers
    )

    li_mass_per_stack = (
        (cathode_loading_mg_cm2 * pouch_area / 1000.0)
        * w_sulfur
        * sulfur_cap
        / cfg.lithium_specific_capacity_mah_g
        * cfg.anode_np_ratio
        * cfg.n_anode_layers
    )
    if cfg.anode_type == "li_metal":
        anode = li_mass_per_stack
    elif cfg.anode_type == "anodeless":
        anode = li_mass_per_stack * 0.0
    elif cfg.anode_type == "li_in_alloy":
        anode = li_mass_per_stack * (1.0 + cfg.indium_to_lithium_mass_ratio)
    else:
        raise ValueError(f"unknown anode_type {cfg.anode_type!r}")

    se_volume_cm3 = (
        cfg.electrolyte_length_cm
        * cfg.electrolyte_width_cm
        * (thickness_um / 10000.0)
    )
    se_separator = (
        cfg.effective_se_separator_density_g_cm3 * se_volume_cm3 * cfg.n_se_layers
    )

    if cfg.bipolar:
        cu = 0.0
        al = 0.0
        bipolar = (
            cfg.bipolar_density_g_cm3 * foil_area * cfg.bipolar_thickness_cm
            * (cfg.n_cathode_layers + 1)
        )
    else:
        cu = (
            cfg.cu_density_g_cm3 * foil_area * cfg.cu_thickness_cm
            * cfg.n_anode_layers / 2
        )
        al = (
            cfg.al_density_g_cm3 * foil_area * cfg.al_thickness_cm
            * (cfg.n_cathode_layers / 2 + 1)
        )
        bipolar = 0.0
    pouch = (
        cfg.pouch_density_g_cm3 * foil_area * cfg.pouch_thickness_cm
        * cfg.n_package_layers
    )

    return {
        "cathode": cathode,
        "anode": anode,
        "se_separator": se_separator,
        "cu": cu,
        "al": al,
        "bipolar": bipolar,
        "pouch": pouch,
    }


def _component_volumes_cm3(
    thickness_um: float,
    full_comp: CathodeComposition | None,
    masses: dict[str, float],
    cfg: CellConfig,
) -> dict[str, float]:
    """Per-component cell volume (cm³). Scalar-only — volumes are only
    well-defined for a fixed operating point, not a sweep, because the
    cathode-composite density depends on the full mass-fraction breakdown.
    """
    foil_area = cfg.foil_area_cm2
    active_density = _active_density_g_cm3(cfg)

    if full_comp is None:
        # Bare-float caller without the full composition: fall back to the
        # active-only density. This slightly under-counts cathode volume.
        composite_solid_density = active_density
    else:
        composite_solid_density = full_comp.composite_solid_density_g_cm3(
            cfg.effective_catholyte_density_g_cm3,
            active_density_g_cm3=active_density,
        )
    cathode_solid = masses["cathode"] / composite_solid_density
    cathode = cathode_solid / (1.0 - cfg.cathode_porosity)

    if cfg.anode_type == "li_metal":
        anode_density = cfg.li_metal_density_g_cm3
    elif cfg.anode_type == "li_in_alloy":
        anode_density = cfg.li_in_alloy_density_g_cm3
    else:  # anodeless: mass is 0, density unused
        anode_density = cfg.li_metal_density_g_cm3
    if cfg.anode_type == "anodeless":
        anode = masses["anode"] * 0.0
    else:
        anode = masses["anode"] / anode_density

    se_separator = (
        cfg.electrolyte_length_cm
        * cfg.electrolyte_width_cm
        * (thickness_um / 10000.0)
        * cfg.n_se_layers
    )

    if cfg.bipolar:
        cu = 0.0
        al = 0.0
        bipolar = (
            foil_area * cfg.bipolar_thickness_cm
            * (cfg.n_cathode_layers + 1)
        )
    else:
        cu = foil_area * cfg.cu_thickness_cm * cfg.n_anode_layers / 2
        al = foil_area * cfg.al_thickness_cm * (cfg.n_cathode_layers / 2 + 1)
        bipolar = 0.0
    pouch = foil_area * cfg.pouch_thickness_cm * cfg.n_package_layers

    return {
        "cathode": cathode,
        "anode": anode,
        "se_separator": se_separator,
        "cu": cu,
        "al": al,
        "bipolar": bipolar,
        "pouch": pouch,
    }


def _energy_wh(
    w_sulfur: float | np.ndarray,
    cathode_loading_mg_cm2: float | np.ndarray,
    cfg: CellConfig,
) -> Any:
    sulfur_cap = cfg.effective_active_specific_capacity_mah_g
    return (
        cfg.voltage_v
        * (sulfur_cap / 1000.0)
        * (cathode_loading_mg_cm2 / 1000.0)
        * w_sulfur
        * cfg.pouch_area_cm2
        * cfg.n_cathode_layers
    )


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

    masses = _component_masses_g(thickness_um, w_sulfur, cathode_loading_mg_cm2, config)
    total_mass_g = sum(masses.values())
    energy_wh = _energy_wh(w_sulfur, cathode_loading_mg_cm2, config)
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
    cathode porosity. Active-material density defaults to S (2.07 g/cm³),
    Li2S (1.66) or FeS2 (5.0) based on ``config.cathode_active``.
    """
    _validate_inputs(thickness_um, composition, cathode_loading_mg_cm2)
    cfg = config
    w_sulfur, full_comp = _resolve_composition(composition)

    energy_wh = _energy_wh(w_sulfur, cathode_loading_mg_cm2, cfg)
    masses = _component_masses_g(thickness_um, w_sulfur, cathode_loading_mg_cm2, cfg)
    total_mass_g = sum(masses.values())

    # Volume bookkeeping needs the full composition for the cathode-
    # composite density. For array inputs it broadcasts as long as masses
    # broadcast — same shapes feed in.
    volumes = _component_volumes_cm3(thickness_um, full_comp, masses, cfg)
    total_volume_cm3 = sum(volumes.values())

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


def compute_mass_breakdown(
    thickness_um: float,
    composition: CathodeComposition | float,
    cathode_loading_mg_cm2: float,
    config: CellConfig,
) -> MassBreakdown:
    """Per-component cell mass (g) at a single operating point.

    Scalar-only — for parameter sweeps, call ``compute_cell_metrics``
    over the grid and read ``total_mass_g`` instead.
    """
    _validate_inputs(thickness_um, composition, cathode_loading_mg_cm2)
    if np.ndim(thickness_um) or np.ndim(cathode_loading_mg_cm2):
        raise ValueError(
            "compute_mass_breakdown requires scalar inputs; got arrays"
        )
    if isinstance(composition, CathodeComposition):
        w_sulfur = composition.w_sulfur
    else:
        if np.ndim(composition):
            raise ValueError(
                "compute_mass_breakdown requires a scalar composition"
            )
        w_sulfur = float(composition)
    masses = _component_masses_g(
        float(thickness_um), w_sulfur, float(cathode_loading_mg_cm2), config
    )
    return MassBreakdown(
        cathode=float(masses["cathode"]),
        anode=float(masses["anode"]),
        se_separator=float(masses["se_separator"]),
        cu=float(masses["cu"]),
        al=float(masses["al"]),
        bipolar=float(masses["bipolar"]),
        pouch=float(masses["pouch"]),
    )


def compute_volume_breakdown(
    thickness_um: float,
    composition: CathodeComposition | float,
    cathode_loading_mg_cm2: float,
    config: CellConfig,
) -> VolumeBreakdown:
    """Per-component cell volume (cm³) at a single operating point.

    The cathode entry is the *occupied* (post-porosity) volume, not the
    solid-only volume. Scalar-only.
    """
    _validate_inputs(thickness_um, composition, cathode_loading_mg_cm2)
    if np.ndim(thickness_um) or np.ndim(cathode_loading_mg_cm2):
        raise ValueError(
            "compute_volume_breakdown requires scalar inputs; got arrays"
        )
    if isinstance(composition, CathodeComposition):
        w_sulfur = composition.w_sulfur
        full_comp: CathodeComposition | None = composition
    else:
        if np.ndim(composition):
            raise ValueError(
                "compute_volume_breakdown requires a scalar composition"
            )
        w_sulfur = float(composition)
        try:
            full_comp = CathodeComposition.from_sulfur_ratio(w_sulfur)
        except ValueError:
            full_comp = None
    masses = _component_masses_g(
        float(thickness_um), w_sulfur, float(cathode_loading_mg_cm2), config
    )
    volumes = _component_volumes_cm3(
        float(thickness_um), full_comp, masses, config
    )
    return VolumeBreakdown(
        cathode=float(volumes["cathode"]),
        anode=float(volumes["anode"]),
        se_separator=float(volumes["se_separator"]),
        cu=float(volumes["cu"]),
        al=float(volumes["al"]),
        bipolar=float(volumes["bipolar"]),
        pouch=float(volumes["pouch"]),
    )
