"""asslsb_energy: energy-density projection for all-solid-state Li-S batteries."""
from .composition import CathodeComposition
from .config import CellConfig
from .electrolyte import ELECTROLYTE_LIBRARY, Electrolyte, get_electrolyte
from .io import (
    cellconfig_from_yaml,
    cellconfig_to_yaml,
    dump_grid_to_csv,
    load_cellconfig,
    save_cellconfig,
    save_figure,
)
from .model import (
    CellMetrics,
    MassBreakdown,
    VolumeBreakdown,
    compute_cell_metrics,
    compute_energy_density,
    compute_mass_breakdown,
    compute_volume_breakdown,
    compute_volumetric_energy_density,
)
from . import tools  # Phase 6 — LLM-friendly tool wrappers

__all__ = [
    "CathodeComposition",
    "CellConfig",
    "CellMetrics",
    "ELECTROLYTE_LIBRARY",
    "Electrolyte",
    "MassBreakdown",
    "VolumeBreakdown",
    "cellconfig_from_yaml",
    "cellconfig_to_yaml",
    "compute_cell_metrics",
    "compute_energy_density",
    "compute_mass_breakdown",
    "compute_volume_breakdown",
    "compute_volumetric_energy_density",
    "dump_grid_to_csv",
    "get_electrolyte",
    "load_cellconfig",
    "save_cellconfig",
    "save_figure",
    "tools",
]
__version__ = "0.1.0"
