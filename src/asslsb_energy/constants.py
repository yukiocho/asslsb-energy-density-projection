"""Default physical constants for an ASSLSB cell.

Imported by `config.py` to populate `CellConfig` defaults. Keeping the
literals here (rather than inlining them as dataclass defaults) makes it
easier to define alternative presets later (Phase 2+).

All values reproduce the constants at the top of `legacy/original_heatmap.py`.
"""

# --- Cell electrochemistry ---
DEFAULT_VOLTAGE_V: float = 1.7
DEFAULT_SULFUR_SPECIFIC_CAPACITY_MAH_G: float = 1675.0  # theoretical
# Q(Li2S) = 2 F / M(Li2S) = 2 * 96485 / 45.94 g/mol = 4200 C/g ≈ 1166.7 mAh/g
DEFAULT_LI2S_SPECIFIC_CAPACITY_MAH_G: float = 1166.7
DEFAULT_SULFUR_UTILIZATION: float = 0.9                  # legacy baked this into the constant
DEFAULT_LITHIUM_SPECIFIC_CAPACITY_MAH_G: float = 3860.0
DEFAULT_CATHODE_ACTIVE: str = "S"  # one of "S" / "Li2S"

# --- Pouch / cell geometry (cm) ---
DEFAULT_POUCH_LENGTH_CM: float = 10.0
DEFAULT_POUCH_WIDTH_CM: float = 5.0
DEFAULT_ELECTROLYTE_LENGTH_CM: float = 10.2  # SE separator footprint, slightly larger than pouch
DEFAULT_ELECTROLYTE_WIDTH_CM: float = 5.2

# --- Stack counts ---
DEFAULT_N_CATHODE_LAYERS: int = 40   # legacy NC; NA and NSSE follow this
DEFAULT_N_PACKAGE_LAYERS: int = 2    # top + bottom of the pouch

# --- Anode design ---
DEFAULT_ANODE_NP_RATIO: float = 1.5
DEFAULT_ANODE_TYPE: str = "li_metal"  # one of li_metal / anodeless / li_in_alloy
# Atomic-mass ratio M(In)/M(Li) = 114.82 / 6.94 ≈ 16.54.
# For a 1:1 atomic LiIn alloy, the indium contributes this much extra mass
# per gram of lithium-equivalent capacity-matched anode material.
DEFAULT_INDIUM_TO_LITHIUM_MASS_RATIO: float = 114.82 / 6.94

# --- Solid electrolyte (default = sulfide, Li6PS5Cl-class) ---
DEFAULT_ELECTROLYTE_DENSITY_G_CM3: float = 1.64

# --- Current collectors ---
DEFAULT_CU_DENSITY_G_CM3: float = 8.96
DEFAULT_AL_DENSITY_G_CM3: float = 2.70
DEFAULT_CU_THICKNESS_CM: float = 6e-4
DEFAULT_AL_THICKNESS_CM: float = 1e-3

# --- Bipolar plate (only used when CellConfig.bipolar=True) ---
# Defaults model an aluminum-clad foil typical of Li-S bipolar prototypes.
# Real Li-S bipolar plates often use Al-Cu clad or stainless to avoid Li
# corrosion on the anode side; override these defaults to match the
# specific stack design.
DEFAULT_BIPOLAR_DENSITY_G_CM3: float = 2.70
DEFAULT_BIPOLAR_THICKNESS_CM: float = 1e-3
DEFAULT_BIPOLAR: bool = False

# --- Pouch material ---
DEFAULT_POUCH_DENSITY_G_CM3: float = 1.576
DEFAULT_POUCH_THICKNESS_CM: float = 88e-4

# --- Cathode component densities (used for composite density / porosity) ---
DEFAULT_SULFUR_DENSITY_G_CM3: float = 2.07
DEFAULT_CARBON_DENSITY_G_CM3: float = 2.00       # acetylene black / Super-P
DEFAULT_BINDER_DENSITY_G_CM3: float = 1.78       # PVDF; PTFE/SBR are similar
DEFAULT_LI2S_DENSITY_G_CM3: float = 1.66         # used when cathode_active="Li2S"

# --- Cathode geometry ---
DEFAULT_CATHODE_POROSITY: float = 0.10           # 10% void fraction

# --- Anode-material densities (for volumetric energy density) ---
DEFAULT_LI_DENSITY_G_CM3: float = 0.534
# 1:1 atomic LiIn alloy: V = 6.94/0.534 + 114.82/7.31 = 28.7 cm³ for 121.76 g
# -> ρ ≈ 4.24 g/cm³.
DEFAULT_LI_IN_ALLOY_DENSITY_G_CM3: float = 4.24

# --- Pack ---
# Fraction of pack mass/volume that is active cell vs inactive
# (busbars, BMS, cooling, structure). 0.75 is a commonly cited default
# for compact EV-grade packs; well-engineered cell-to-pack designs
# (CTP, blade) can push above 0.80.
DEFAULT_CELL_TO_PACK_RATIO: float = 0.75
