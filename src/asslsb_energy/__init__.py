"""asslsb_energy: energy-density projection for all-solid-state Li-S batteries."""
from .composition import CathodeComposition
from .config import CellConfig
from .electrolyte import ELECTROLYTE_LIBRARY, Electrolyte, get_electrolyte
from .model import (
    CellMetrics,
    compute_cell_metrics,
    compute_energy_density,
    compute_volumetric_energy_density,
)

__all__ = [
    "CathodeComposition",
    "CellConfig",
    "CellMetrics",
    "Electrolyte",
    "ELECTROLYTE_LIBRARY",
    "compute_cell_metrics",
    "compute_energy_density",
    "compute_volumetric_energy_density",
    "get_electrolyte",
]
__version__ = "0.1.0"
