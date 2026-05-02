"""CellConfig: full geometric and material spec of an ASSLSB cell."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from . import constants as C
from .electrolyte import Electrolyte

AnodeType = Literal["li_metal", "anodeless", "li_in_alloy"]
CathodeActive = Literal["S", "Li2S", "FeS2"]


@dataclass(frozen=True)
class CellConfig:
    """Configuration for a single all-solid-state Li-S pouch-cell stack.

    Energy density is a function of three runtime inputs (catholyte thickness,
    sulfur weight ratio, cathode loading) and this configuration (everything
    else: geometry, materials, stack counts).

    Defaults reproduce the legacy script. Override any field at construction:

        cfg = CellConfig(electrolyte_density_g_cm3=2.50)  # oxide instead of sulfide
    """

    # --- Cell electrochemistry ---
    voltage_v: float = C.DEFAULT_VOLTAGE_V
    sulfur_specific_capacity_mah_g: float = C.DEFAULT_SULFUR_SPECIFIC_CAPACITY_MAH_G
    li2s_specific_capacity_mah_g: float = C.DEFAULT_LI2S_SPECIFIC_CAPACITY_MAH_G
    fes2_specific_capacity_mah_g: float = C.DEFAULT_FES2_SPECIFIC_CAPACITY_MAH_G
    sulfur_utilization: float = C.DEFAULT_SULFUR_UTILIZATION
    lithium_specific_capacity_mah_g: float = C.DEFAULT_LITHIUM_SPECIFIC_CAPACITY_MAH_G
    cathode_active: CathodeActive = C.DEFAULT_CATHODE_ACTIVE  # type: ignore[assignment]

    # --- Pouch / cell geometry (cm) ---
    pouch_length_cm: float = C.DEFAULT_POUCH_LENGTH_CM
    pouch_width_cm: float = C.DEFAULT_POUCH_WIDTH_CM
    electrolyte_length_cm: float = C.DEFAULT_ELECTROLYTE_LENGTH_CM
    electrolyte_width_cm: float = C.DEFAULT_ELECTROLYTE_WIDTH_CM

    # --- Stack counts (legacy ties NA = NSSE = NC; we expose only NC and let
    #     the others follow via properties below) ---
    n_cathode_layers: int = C.DEFAULT_N_CATHODE_LAYERS
    n_package_layers: int = C.DEFAULT_N_PACKAGE_LAYERS

    # --- Anode design ---
    anode_np_ratio: float = C.DEFAULT_ANODE_NP_RATIO
    anode_type: AnodeType = C.DEFAULT_ANODE_TYPE  # type: ignore[assignment]
    indium_to_lithium_mass_ratio: float = C.DEFAULT_INDIUM_TO_LITHIUM_MASS_RATIO

    # --- Solid electrolyte (separator) ---
    # Pass an `Electrolyte` from the library to override the bare density
    # below; if `electrolyte` is set, its density wins. The bare-float
    # field stays for backward compatibility with pre-2.2 callers.
    electrolyte_density_g_cm3: float = C.DEFAULT_ELECTROLYTE_DENSITY_G_CM3
    electrolyte: Electrolyte | None = None
    # Binder mass fraction *inside* the SE separator film (distinct from
    # the cathode-composite binder tracked on `CathodeComposition`).
    # Default 0.0 keeps the legacy bookkeeping of a pure SE film.
    electrolyte_binder_mass_ratio: float = C.DEFAULT_ELECTROLYTE_BINDER_MASS_RATIO

    # --- Catholyte (the SE mixed *inside* the cathode composite) ---
    # Independent from the separator electrolyte above so users can pair
    # e.g. an oxide separator with a sulfide catholyte. Defaults to None,
    # in which case ``catholyte_density_g_cm3`` (legacy 1.64) is used.
    catholyte: Electrolyte | None = None
    catholyte_density_g_cm3: float = C.DEFAULT_ELECTROLYTE_DENSITY_G_CM3

    # --- Current collectors ---
    cu_density_g_cm3: float = C.DEFAULT_CU_DENSITY_G_CM3
    al_density_g_cm3: float = C.DEFAULT_AL_DENSITY_G_CM3
    cu_thickness_cm: float = C.DEFAULT_CU_THICKNESS_CM
    al_thickness_cm: float = C.DEFAULT_AL_THICKNESS_CM

    # --- Bipolar stacking ---
    # When True, the per-cell Cu+Al pair is replaced with a single
    # bipolar plate per inter-cell interface (n_cathode_layers + 1 plates
    # total, including end caps). Cu and Al accounting is skipped.
    bipolar: bool = C.DEFAULT_BIPOLAR
    bipolar_density_g_cm3: float = C.DEFAULT_BIPOLAR_DENSITY_G_CM3
    bipolar_thickness_cm: float = C.DEFAULT_BIPOLAR_THICKNESS_CM

    # --- Cathode geometry ---
    # Void fraction of the composite cathode after pressing/sintering. Does
    # not affect gravimetric Wh/kg directly (mass is unchanged), but feeds
    # into the volumetric Wh/L calculation.
    cathode_porosity: float = C.DEFAULT_CATHODE_POROSITY

    # --- Anode densities (volumetric only) ---
    li_metal_density_g_cm3: float = C.DEFAULT_LI_DENSITY_G_CM3
    li_in_alloy_density_g_cm3: float = C.DEFAULT_LI_IN_ALLOY_DENSITY_G_CM3

    # --- Pack ---
    cell_to_pack_ratio: float = C.DEFAULT_CELL_TO_PACK_RATIO

    # --- Pouch material ---
    pouch_density_g_cm3: float = C.DEFAULT_POUCH_DENSITY_G_CM3
    pouch_thickness_cm: float = C.DEFAULT_POUCH_THICKNESS_CM

    # ----- derived properties -----
    @property
    def n_anode_layers(self) -> int:
        """Anode-layer count (matches cathode count in the legacy bookkeeping)."""
        return self.n_cathode_layers

    @property
    def n_se_layers(self) -> int:
        """Solid-electrolyte separator-layer count."""
        return self.n_cathode_layers

    @property
    def pouch_area_cm2(self) -> float:
        """Footprint of the active sandwich, used for energy/cathode/anode mass."""
        return self.pouch_length_cm * self.pouch_width_cm

    @property
    def foil_area_cm2(self) -> float:
        """Footprint of SE separator, current-collector foils, and pouch."""
        return self.electrolyte_length_cm * self.electrolyte_width_cm

    @property
    def effective_sulfur_capacity_mah_g(self) -> float:
        """Theoretical sulfur capacity × utilization. Kept for backward compat;
        ``effective_active_specific_capacity_mah_g`` is the new dispatching name."""
        return self.sulfur_specific_capacity_mah_g * self.sulfur_utilization

    @property
    def effective_active_specific_capacity_mah_g(self) -> float:
        """Active-material specific capacity × utilization, picking S or Li2S
        based on ``cathode_active``. This is what the model uses."""
        if self.cathode_active == "Li2S":
            theoretical = self.li2s_specific_capacity_mah_g
        elif self.cathode_active == "S":
            theoretical = self.sulfur_specific_capacity_mah_g
        elif self.cathode_active == "FeS2":
            theoretical = self.fes2_specific_capacity_mah_g
        else:
            raise ValueError(f"unknown cathode_active {self.cathode_active!r}")
        return theoretical * self.sulfur_utilization

    @property
    def effective_electrolyte_density_g_cm3(self) -> float:
        """Density of the bare separator solid-electrolyte (no binder).

        Prefers ``electrolyte.density_g_cm3`` if an ``Electrolyte`` is set;
        otherwise falls back to the bare ``electrolyte_density_g_cm3`` field.
        """
        if self.electrolyte is not None:
            return self.electrolyte.density_g_cm3
        return self.electrolyte_density_g_cm3

    @property
    def effective_catholyte_density_g_cm3(self) -> float:
        """Density of the catholyte mixed inside the composite cathode.

        Prefers ``catholyte.density_g_cm3`` if a catholyte ``Electrolyte``
        is set; otherwise falls back to the bare ``catholyte_density_g_cm3``
        field. Independent from the separator (``electrolyte``) so a cell
        can pair, e.g., an oxide separator with a sulfide catholyte.
        """
        if self.catholyte is not None:
            return self.catholyte.density_g_cm3
        return self.catholyte_density_g_cm3

    @property
    def effective_se_separator_density_g_cm3(self) -> float:
        """Composite density of the SE separator film (SE + binder).

        Mass-fraction harmonic rule: 1/ρ = (1−w_b)/ρ_SE + w_b/ρ_binder.
        Uses ``DEFAULT_SEPARATOR_BINDER_DENSITY_G_CM3`` (1.0 g/cm³,
        hydrocarbon polymer) for ρ_binder — distinct from the cathode
        binder (PTFE, 2.2 g/cm³). With ``electrolyte_binder_mass_ratio == 0``
        this collapses to the bare SE density, preserving legacy regression.
        """
        w_b = self.electrolyte_binder_mass_ratio
        if w_b <= 0.0:
            return self.effective_electrolyte_density_g_cm3
        return 1.0 / (
            (1.0 - w_b) / self.effective_electrolyte_density_g_cm3
            + w_b / C.DEFAULT_SEPARATOR_BINDER_DENSITY_G_CM3
        )

    # ----- YAML round-trip (delegates to asslsb_energy.io to keep the
    #       PyYAML import lazy and the dependency tree shallow) -----
    def to_yaml(self) -> str:
        """Serialize this config to a YAML string.

        Round-trips exactly via :meth:`from_yaml`. Nested ``Electrolyte``
        instances (``electrolyte``, ``catholyte``) are embedded by value,
        so the YAML is self-contained.
        """
        from .io import cellconfig_to_yaml
        return cellconfig_to_yaml(self)

    @classmethod
    def from_yaml(cls, text: str) -> "CellConfig":
        """Deserialize a config from a YAML string. Inverse of
        :meth:`to_yaml`."""
        from .io import cellconfig_from_yaml
        return cellconfig_from_yaml(text)
