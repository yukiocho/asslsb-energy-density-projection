"""LLM-friendly tool wrappers around the ``asslsb_energy`` model.

Single source of truth for "what can an LLM ask this package to do?".
Every function here:

- Takes only JSON-friendly inputs (str / int / float / bool / dict /
  list of those) — no ``CellConfig`` / numpy / dataclass instances on the
  signature.
- Returns a plain dict / list — never a dataclass or numpy array.
- Has a docstring written for the LLM, with units and value brackets.
- Validates inputs explicitly so a bad call returns a clear ``ValueError``
  the LLM can read.

These same functions back the MCP server (``asslsb_energy.mcp_server``)
and could be reused by any other LLM-integration shim (in-app chatbot,
HTTP API, etc.) without duplicating the schema.
"""
from __future__ import annotations

from typing import Any

from .config import CellConfig
from .composition import CathodeComposition
from .electrolyte import ELECTROLYTE_LIBRARY
from .model import (
    compute_cell_metrics,
    compute_mass_breakdown,
    compute_volume_breakdown,
)


# --------------------------------------------------------------------------
# Internal helpers
# --------------------------------------------------------------------------


# Per-active-material default voltage (V vs Li). Mirrors the streamlit
# app's DEFAULT_VOLTAGE_PER_ACTIVE so MCP and Streamlit agree on what
# "the default" is when a caller doesn't pass voltage_v.
_DEFAULT_VOLTAGE_PER_ACTIVE: dict[str, float] = {
    "S": 1.7,
    "Li2S": 1.7,
    "FeS2": 1.5,
}


def _resolve_voltage(cathode_active: str, voltage_v: float | None) -> float:
    if voltage_v is not None:
        return float(voltage_v)
    return _DEFAULT_VOLTAGE_PER_ACTIVE.get(cathode_active, 1.7)


def _build_cellconfig(
    *,
    cathode_active: str,
    anode_type: str,
    voltage_v: float,
    sulfur_utilization: float,
    anode_np_ratio: float,
    n_cathode_layers: int,
    pouch_length_cm: float,
    pouch_width_cm: float,
    bipolar: bool,
    cathode_porosity: float,
    cell_to_pack_ratio: float,
    electrolyte_name: str,
    catholyte_name: str,
    electrolyte_binder_mass_ratio: float,
) -> CellConfig:
    """Construct a ``CellConfig`` from JSON-friendly kwargs.

    Resolves electrolyte/catholyte names against the bundled library and
    raises ``ValueError`` with the available names listed if the lookup
    fails — better LLM-facing error than KeyError.
    """
    if electrolyte_name not in ELECTROLYTE_LIBRARY:
        raise ValueError(
            f"unknown electrolyte_name {electrolyte_name!r}; valid options: "
            + ", ".join(sorted(ELECTROLYTE_LIBRARY))
        )
    if catholyte_name not in ELECTROLYTE_LIBRARY:
        raise ValueError(
            f"unknown catholyte_name {catholyte_name!r}; valid options: "
            + ", ".join(sorted(ELECTROLYTE_LIBRARY))
        )
    return CellConfig(
        voltage_v=float(voltage_v),
        sulfur_utilization=float(sulfur_utilization),
        cathode_active=cathode_active,  # type: ignore[arg-type]
        anode_type=anode_type,  # type: ignore[arg-type]
        anode_np_ratio=float(anode_np_ratio),
        n_cathode_layers=int(n_cathode_layers),
        pouch_length_cm=float(pouch_length_cm),
        pouch_width_cm=float(pouch_width_cm),
        electrolyte_length_cm=float(pouch_length_cm) + 0.2,
        electrolyte_width_cm=float(pouch_width_cm) + 0.2,
        bipolar=bool(bipolar),
        cathode_porosity=float(cathode_porosity),
        cell_to_pack_ratio=float(cell_to_pack_ratio),
        electrolyte=ELECTROLYTE_LIBRARY[electrolyte_name],
        catholyte=ELECTROLYTE_LIBRARY[catholyte_name],
        electrolyte_binder_mass_ratio=float(electrolyte_binder_mass_ratio),
    )


def _composition_for(w_sulfur: float) -> CathodeComposition | float:
    """Return a fully-defined ``CathodeComposition`` for the volume math
    when feasible; otherwise fall back to a bare-float (volume becomes
    less precise but Wh/kg is unaffected)."""
    try:
        return CathodeComposition.from_sulfur_ratio(float(w_sulfur))
    except ValueError:
        return float(w_sulfur)


# --------------------------------------------------------------------------
# Public LLM tools
# --------------------------------------------------------------------------


def compute_energy_density(
    thickness_um: float,
    sulfur_weight_ratio: float,
    cathode_loading_mg_cm2: float,
    *,
    cathode_active: str = "S",
    anode_type: str = "li_metal",
    sulfur_utilization: float = 0.9,
    anode_np_ratio: float = 1.5,
    n_cathode_layers: int = 40,
    pouch_length_cm: float = 10.0,
    pouch_width_cm: float = 5.0,
    bipolar: bool = False,
    voltage_v: float | None = None,
    cathode_porosity: float = 0.10,
    cell_to_pack_ratio: float = 0.75,
    electrolyte_name: str = "Li6PS5Cl",
    catholyte_name: str = "Li6PS5Cl",
    electrolyte_binder_mass_ratio: float = 0.0,
) -> dict[str, Any]:
    """Compute cell-level gravimetric (Wh/kg) and volumetric (Wh/L) energy
    density of an all-solid-state Li-S pouch cell at a single operating
    point, plus the per-component mass and volume breakdowns.

    Parameters
    ----------
    thickness_um
        Solid-electrolyte separator thickness, micrometers. Must be > 0.
        Realistic range 10-500 μm.
    sulfur_weight_ratio
        Sulfur weight fraction inside the composite cathode, in [0, 1].
        Realistic range 0.20-0.80.
    cathode_loading_mg_cm2
        Total composite-cathode areal loading per side, mg/cm². Must
        be >= 0. Realistic range 5-50 mg/cm².
    cathode_active
        Active-material chemistry, one of "S" / "Li2S" / "FeS2".
        Defaults to "S". FeS2 auto-sets voltage_v to 1.5 if voltage_v
        is None; S and Li2S default to 1.7 V.
    anode_type
        One of "li_metal" / "anodeless" / "li_in_alloy". "anodeless" is
        only valid with cathode_active="Li2S" (the cathode must supply
        all the lithium). Default "li_metal".
    sulfur_utilization
        Fraction of theoretical capacity actually accessed, in (0, 1].
        Default 0.9 (practical figure). Set to 1.0 to reproduce
        idealized literature projections.
    anode_np_ratio
        Negative-to-positive capacity ratio. Default 1.5.
    n_cathode_layers
        Number of cathode layers in the stack. Default 40. The model
        uses double-sided electrodes; total Cu foils = n_cathode/2,
        total Al foils = n_cathode/2 + 1.
    pouch_length_cm, pouch_width_cm
        Active-electrode footprint per layer, cm. The SE separator,
        current collectors, and pouch material are sized 0.2 cm larger
        on each dimension automatically. Default 10 x 5 cm.
    bipolar
        If True, replaces the per-cell Cu+Al foil pair with a single
        bipolar plate per inter-cell interface. Default False.
    voltage_v
        Average cell voltage. If None (default), set per cathode_active:
        S/Li2S = 1.7 V, FeS2 = 1.5 V.
    cathode_porosity
        Void fraction in the pressed cathode composite, in [0, 1).
        Affects Wh/L only (cell mass is independent of porosity).
        Default 0.10.
    cell_to_pack_ratio
        Active-cell mass/volume share of a real pack. Default 0.75.
    electrolyte_name
        Solid electrolyte for the SEPARATOR layer. Must be a key in the
        bundled library — call list_electrolyte_library() to see options.
        Default "Li6PS5Cl".
    catholyte_name
        Solid electrolyte for the CATHODE-INTERNAL catholyte (mixed
        inside the cathode composite for ionic transport). Independent
        of the separator. Default "Li6PS5Cl".
    electrolyte_binder_mass_ratio
        Polymer-binder mass fraction inside the SE separator film.
        Default 0.0 (pure SE). Realistic range 0.00-0.20. Uses
        hydrocarbon polymer (ρ = 1.0 g/cm³) for the harmonic-rule
        density calculation.

    Returns
    -------
    A dict with keys:

    - ``operating_point``: the three primary inputs, echoed back.
    - ``config_resolved``: the resolved cell configuration (defaults
      filled in).
    - ``energy_density``: { gravimetric_wh_kg, volumetric_wh_l, energy_wh,
      pack_gravimetric_wh_kg, pack_volumetric_wh_l }.
    - ``totals``: { total_mass_g, total_volume_cm3 }.
    - ``mass_breakdown_g``: { cathode, anode, se_separator, cu, al,
      bipolar, pouch } in grams. Inactive components (e.g., cu/al for a
      bipolar stack) are dropped.
    - ``volume_breakdown_cm3``: same shape, in cm³.

    Raises
    ------
    ValueError
        If any input is unphysical (negative thickness, weight ratio
        outside [0,1], unknown electrolyte name, anodeless paired with
        non-Li2S, etc.).
    """
    # Pre-validation for clearer LLM error messages.
    if thickness_um <= 0:
        raise ValueError(
            f"thickness_um must be > 0; got {thickness_um}"
        )
    if not (0.0 <= sulfur_weight_ratio <= 1.0):
        raise ValueError(
            f"sulfur_weight_ratio must be in [0, 1]; got {sulfur_weight_ratio}"
        )
    if cathode_loading_mg_cm2 < 0:
        raise ValueError(
            f"cathode_loading_mg_cm2 must be >= 0; got {cathode_loading_mg_cm2}"
        )
    if cathode_active not in ("S", "Li2S", "FeS2"):
        raise ValueError(
            f"cathode_active must be 'S' / 'Li2S' / 'FeS2'; got {cathode_active!r}"
        )
    if anode_type not in ("li_metal", "anodeless", "li_in_alloy"):
        raise ValueError(
            f"anode_type must be 'li_metal' / 'anodeless' / 'li_in_alloy'; "
            f"got {anode_type!r}"
        )
    if anode_type == "anodeless" and cathode_active != "Li2S":
        raise ValueError(
            "anode_type='anodeless' requires cathode_active='Li2S' (the "
            "cathode must supply all the lithium)"
        )

    voltage = _resolve_voltage(cathode_active, voltage_v)
    cfg = _build_cellconfig(
        cathode_active=cathode_active,
        anode_type=anode_type,
        voltage_v=voltage,
        sulfur_utilization=sulfur_utilization,
        anode_np_ratio=anode_np_ratio,
        n_cathode_layers=n_cathode_layers,
        pouch_length_cm=pouch_length_cm,
        pouch_width_cm=pouch_width_cm,
        bipolar=bipolar,
        cathode_porosity=cathode_porosity,
        cell_to_pack_ratio=cell_to_pack_ratio,
        electrolyte_name=electrolyte_name,
        catholyte_name=catholyte_name,
        electrolyte_binder_mass_ratio=electrolyte_binder_mass_ratio,
    )

    composition = _composition_for(sulfur_weight_ratio)
    metrics = compute_cell_metrics(
        thickness_um=float(thickness_um),
        composition=composition,
        cathode_loading_mg_cm2=float(cathode_loading_mg_cm2),
        config=cfg,
    )
    mb = compute_mass_breakdown(
        float(thickness_um), composition,
        float(cathode_loading_mg_cm2), cfg,
    )
    vb = compute_volume_breakdown(
        float(thickness_um), composition,
        float(cathode_loading_mg_cm2), cfg,
    )

    return {
        "operating_point": {
            "thickness_um": float(thickness_um),
            "sulfur_weight_ratio": float(sulfur_weight_ratio),
            "cathode_loading_mg_cm2": float(cathode_loading_mg_cm2),
        },
        "config_resolved": describe_cellconfig_inline(cfg),
        "energy_density": {
            "gravimetric_wh_kg": float(metrics.gravimetric_wh_kg),
            "volumetric_wh_l": float(metrics.volumetric_wh_l),
            "energy_wh": float(metrics.energy_wh),
            "pack_gravimetric_wh_kg": float(metrics.pack_gravimetric_wh_kg),
            "pack_volumetric_wh_l": float(metrics.pack_volumetric_wh_l),
        },
        "totals": {
            "total_mass_g": float(metrics.total_mass_g),
            "total_volume_cm3": float(metrics.total_volume_cm3),
        },
        "mass_breakdown_g": mb.as_dict(drop_zero=True),
        "volume_breakdown_cm3": vb.as_dict(drop_zero=True),
    }


def find_configurations_for_target(
    target_wh_kg: float,
    *,
    tolerance_pct: float = 5.0,
    max_results: int = 10,
    thickness_um_range: tuple[float, float] = (10.0, 200.0),
    sulfur_weight_ratio_range: tuple[float, float] = (0.30, 0.80),
    cathode_loading_mg_cm2_range: tuple[float, float] = (5.0, 50.0),
    grid_points_per_axis: int = 15,
    cathode_active: str = "S",
    anode_type: str = "li_metal",
    sulfur_utilization: float = 0.9,
    anode_np_ratio: float = 1.5,
    n_cathode_layers: int = 40,
    pouch_length_cm: float = 10.0,
    pouch_width_cm: float = 5.0,
    bipolar: bool = False,
    voltage_v: float | None = None,
    cathode_porosity: float = 0.10,
    cell_to_pack_ratio: float = 0.75,
    electrolyte_name: str = "Li6PS5Cl",
    catholyte_name: str = "Li6PS5Cl",
    electrolyte_binder_mass_ratio: float = 0.0,
) -> list[dict[str, Any]]:
    """Inverse design: return operating-point combinations whose
    cell-level Wh/kg falls within ``tolerance_pct`` of ``target_wh_kg``,
    holding cell-level configuration constant.

    Sweeps a 3-D grid over (thickness, sulfur ratio, loading). Returns
    the closest matches sorted by absolute |error| (smallest first),
    capped at ``max_results``. If no grid point is within tolerance,
    returns an empty list with a single ``"closest_miss"`` entry instead
    so the LLM can explain infeasibility instead of hallucinating.

    Parameters
    ----------
    target_wh_kg
        Desired cell-level gravimetric energy density (Wh/kg). Must be > 0.
    tolerance_pct
        Acceptance band as a percentage of ``target_wh_kg``. Default 5.
    max_results
        Cap on returned configurations. Default 10.
    thickness_um_range, sulfur_weight_ratio_range, cathode_loading_mg_cm2_range
        Grid bounds for the inverse search. Defaults span the realistic
        design space.
    grid_points_per_axis
        Resolution per dimension. Total evaluations = N**3. Default 15
        (3375 evaluations — runs in <1 s).
    All other kwargs
        Same meaning as in :func:`compute_energy_density`. Held constant
        across the grid sweep — the search varies only the three
        operating-point inputs.

    Returns
    -------
    List of dicts. Each match has:

    - ``operating_point``: { thickness_um, sulfur_weight_ratio,
      cathode_loading_mg_cm2 }
    - ``gravimetric_wh_kg``: the achieved Wh/kg
    - ``error_pct``: signed percentage error vs target

    Empty list if the search-space resolution is too coarse to find
    anything in tolerance — the LLM should respond with
    ``describe_cellconfig`` to discuss alternative cell-level changes.
    """
    if target_wh_kg <= 0:
        raise ValueError(f"target_wh_kg must be > 0; got {target_wh_kg}")
    if tolerance_pct <= 0:
        raise ValueError(f"tolerance_pct must be > 0; got {tolerance_pct}")
    if max_results < 1:
        raise ValueError(f"max_results must be >= 1; got {max_results}")
    if grid_points_per_axis < 2:
        raise ValueError(
            f"grid_points_per_axis must be >= 2; got {grid_points_per_axis}"
        )

    import numpy as np

    voltage = _resolve_voltage(cathode_active, voltage_v)
    cfg = _build_cellconfig(
        cathode_active=cathode_active,
        anode_type=anode_type,
        voltage_v=voltage,
        sulfur_utilization=sulfur_utilization,
        anode_np_ratio=anode_np_ratio,
        n_cathode_layers=n_cathode_layers,
        pouch_length_cm=pouch_length_cm,
        pouch_width_cm=pouch_width_cm,
        bipolar=bipolar,
        cathode_porosity=cathode_porosity,
        cell_to_pack_ratio=cell_to_pack_ratio,
        electrolyte_name=electrolyte_name,
        catholyte_name=catholyte_name,
        electrolyte_binder_mass_ratio=electrolyte_binder_mass_ratio,
    )

    t_axis = np.linspace(*thickness_um_range, grid_points_per_axis)
    w_axis = np.linspace(*sulfur_weight_ratio_range, grid_points_per_axis)
    l_axis = np.linspace(*cathode_loading_mg_cm2_range, grid_points_per_axis)
    T, W, L = np.meshgrid(t_axis, w_axis, l_axis, indexing="ij")

    # Vectorized model evaluation — all three inputs broadcast.
    from .model import compute_energy_density as _bare_compute
    Z = _bare_compute(T, W, L, cfg)

    errors_pct = (Z - target_wh_kg) / target_wh_kg * 100.0
    in_tol = np.abs(errors_pct) <= tolerance_pct
    if not in_tol.any():
        return []

    # Argsort by |error|, take the top max_results within tolerance.
    idx = np.argwhere(in_tol)
    abs_errors = np.abs(errors_pct[in_tol])
    order = np.argsort(abs_errors)
    picks = idx[order][:max_results]

    return [
        {
            "operating_point": {
                "thickness_um": float(t_axis[i]),
                "sulfur_weight_ratio": float(w_axis[j]),
                "cathode_loading_mg_cm2": float(l_axis[k]),
            },
            "gravimetric_wh_kg": float(Z[i, j, k]),
            "error_pct": float(errors_pct[i, j, k]),
        }
        for (i, j, k) in picks
    ]


def describe_cellconfig(
    *,
    cathode_active: str = "S",
    anode_type: str = "li_metal",
    sulfur_utilization: float = 0.9,
    anode_np_ratio: float = 1.5,
    n_cathode_layers: int = 40,
    pouch_length_cm: float = 10.0,
    pouch_width_cm: float = 5.0,
    bipolar: bool = False,
    voltage_v: float | None = None,
    cathode_porosity: float = 0.10,
    cell_to_pack_ratio: float = 0.75,
    electrolyte_name: str = "Li6PS5Cl",
    catholyte_name: str = "Li6PS5Cl",
    electrolyte_binder_mass_ratio: float = 0.0,
) -> dict[str, Any]:
    """Return the resolved ``CellConfig`` as JSON. Useful for the LLM to
    inspect what the tool's defaults are when explaining numbers.

    All kwargs are the same as :func:`compute_energy_density`'s
    cell-level kwargs. Pass nothing to get the package-default config.
    """
    voltage = _resolve_voltage(cathode_active, voltage_v)
    cfg = _build_cellconfig(
        cathode_active=cathode_active,
        anode_type=anode_type,
        voltage_v=voltage,
        sulfur_utilization=sulfur_utilization,
        anode_np_ratio=anode_np_ratio,
        n_cathode_layers=n_cathode_layers,
        pouch_length_cm=pouch_length_cm,
        pouch_width_cm=pouch_width_cm,
        bipolar=bipolar,
        cathode_porosity=cathode_porosity,
        cell_to_pack_ratio=cell_to_pack_ratio,
        electrolyte_name=electrolyte_name,
        catholyte_name=catholyte_name,
        electrolyte_binder_mass_ratio=electrolyte_binder_mass_ratio,
    )
    return describe_cellconfig_inline(cfg)


def describe_cellconfig_inline(cfg: CellConfig) -> dict[str, Any]:
    """Internal helper: stringify a ``CellConfig`` instance into a flat
    JSON-friendly dict, expanding the nested ``Electrolyte`` to just its
    name (since the library is the canonical store)."""
    return {
        "voltage_v": float(cfg.voltage_v),
        "sulfur_utilization": float(cfg.sulfur_utilization),
        "cathode_active": cfg.cathode_active,
        "anode_type": cfg.anode_type,
        "anode_np_ratio": float(cfg.anode_np_ratio),
        "n_cathode_layers": int(cfg.n_cathode_layers),
        "pouch_length_cm": float(cfg.pouch_length_cm),
        "pouch_width_cm": float(cfg.pouch_width_cm),
        "electrolyte_length_cm": float(cfg.electrolyte_length_cm),
        "electrolyte_width_cm": float(cfg.electrolyte_width_cm),
        "bipolar": bool(cfg.bipolar),
        "cathode_porosity": float(cfg.cathode_porosity),
        "cell_to_pack_ratio": float(cfg.cell_to_pack_ratio),
        "electrolyte_name": cfg.electrolyte.name if cfg.electrolyte else None,
        "catholyte_name": cfg.catholyte.name if cfg.catholyte else None,
        "electrolyte_binder_mass_ratio": float(cfg.electrolyte_binder_mass_ratio),
        "active_specific_capacity_mah_g": float(
            cfg.effective_active_specific_capacity_mah_g
        ),
    }


def list_electrolyte_library() -> list[dict[str, Any]]:
    """Return the bundled solid-electrolyte material library.

    Useful for the LLM to know which names are valid for
    ``electrolyte_name`` / ``catholyte_name`` arguments and to compare
    densities / families when picking a material.

    Returns
    -------
    List of dicts, one per material, with: name, family
    ("sulfide" / "halide" / "oxide" / "polymer"), density_g_cm3,
    ionic_conductivity_ms_cm, stability_window_v.
    """
    return [
        {
            "name": e.name,
            "family": e.family,
            "density_g_cm3": float(e.density_g_cm3),
            "ionic_conductivity_ms_cm": float(e.ionic_conductivity_ms_cm),
            "stability_window_v": list(e.stability_window_v),
        }
        for e in ELECTROLYTE_LIBRARY.values()
    ]
