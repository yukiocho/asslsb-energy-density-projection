"""I/O helpers: YAML config round-trip + heatmap-grid / figure export.

Every helper here is optional — the model and plot modules don't import
this. ``CellConfig.to_yaml`` / ``from_yaml`` are the headline pair: they
let you save a configuration verbatim (including any nested
``Electrolyte`` overrides) and reload it later for reproducibility.
"""
from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import numpy as np

# yaml is a Phase-4 runtime dependency — declared in pyproject.toml.
import yaml

from .config import CellConfig
from .electrolyte import Electrolyte


# ---------- CellConfig <-> YAML round-trip ----------


def cellconfig_to_yaml(config: CellConfig) -> str:
    """Serialize a ``CellConfig`` to a YAML string.

    Nested ``Electrolyte`` instances (``electrolyte``, ``catholyte``) are
    embedded by value so the YAML is self-contained — round-tripping does
    not require the same ELECTROLYTE_LIBRARY contents to be present.
    """
    return yaml.safe_dump(
        _serialize(config), sort_keys=False, default_flow_style=False
    )


def cellconfig_from_yaml(text: str) -> CellConfig:
    """Inverse of :func:`cellconfig_to_yaml` — round-trip is exact."""
    raw = yaml.safe_load(text)
    if not isinstance(raw, dict):
        raise ValueError("YAML root must be a mapping for a CellConfig")
    return _deserialize_cellconfig(raw)


def save_cellconfig(config: CellConfig, path: str | Path) -> None:
    """Write a ``CellConfig`` to a YAML file at ``path``."""
    Path(path).write_text(cellconfig_to_yaml(config))


def load_cellconfig(path: str | Path) -> CellConfig:
    """Read a ``CellConfig`` from a YAML file at ``path``."""
    return cellconfig_from_yaml(Path(path).read_text())


def _serialize(obj: Any) -> Any:
    """Recursively convert dataclasses + tuples into YAML-safe primitives."""
    if dataclasses.is_dataclass(obj):
        return {f.name: _serialize(getattr(obj, f.name))
                for f in dataclasses.fields(obj)}
    if isinstance(obj, tuple):
        return list(obj)
    if isinstance(obj, list):
        return [_serialize(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    return obj


def _deserialize_cellconfig(d: dict[str, Any]) -> CellConfig:
    """Reconstruct a ``CellConfig`` from a parsed YAML mapping.

    Coerces nested ``Electrolyte`` mappings back to ``Electrolyte``
    instances (with the ``stability_window_v`` list re-tupled).
    """
    payload = dict(d)  # shallow copy: don't mutate caller's input
    for key in ("electrolyte", "catholyte"):
        v = payload.get(key)
        if v is None:
            continue
        if isinstance(v, Electrolyte):
            continue
        if not isinstance(v, dict):
            raise ValueError(
                f"{key!r} must be a mapping or Electrolyte, got {type(v).__name__}"
            )
        e = dict(v)
        sw = e.get("stability_window_v")
        if isinstance(sw, list):
            e["stability_window_v"] = tuple(sw)
        payload[key] = Electrolyte(**e)
    return CellConfig(**payload)


# ---------- Heatmap grid -> CSV ----------


def dump_grid_to_csv(
    sulfur_axis: np.ndarray,
    loading_axis: np.ndarray,
    energy_grid_wh_kg: np.ndarray,
    path: str | Path,
    *,
    thickness_um: float | None = None,
    fmt: str = "%.6f",
) -> None:
    """Write a heatmap grid as CSV.

    Layout: row 0 contains the loading-axis values; column 0 contains the
    sulfur-axis values. Cell (i+1, j+1) is ``energy_grid_wh_kg[i, j]``.
    Optional ``thickness_um`` is written as a comment line at the top.

    Parameters
    ----------
    sulfur_axis
        1D array of sulfur weight ratios (% or fraction — caller's choice;
        no conversion here).
    loading_axis
        1D array of cathode loadings (mg/cm²).
    energy_grid_wh_kg
        2D Wh/kg grid with shape ``(len(sulfur_axis), len(loading_axis))``.
    path
        Output file path.
    thickness_um
        Optional separator thickness for the header comment.
    fmt
        Per-value format string applied to each Wh/kg entry.
    """
    s = np.asarray(sulfur_axis).ravel()
    x = np.asarray(loading_axis).ravel()
    z = np.asarray(energy_grid_wh_kg)
    if z.shape != (s.size, x.size):
        raise ValueError(
            f"energy_grid shape {z.shape} doesn't match "
            f"({s.size}, {x.size}) from the axes"
        )
    out = Path(path)
    lines: list[str] = []
    if thickness_um is not None:
        lines.append(f"# thickness_um = {thickness_um}")
    lines.append(
        "sulfur_axis\\loading_mg_cm2,"
        + ",".join(f"{xv:g}" for xv in x)
    )
    for sv, row in zip(s, z):
        lines.append(f"{sv:g}," + ",".join(fmt % v for v in row))
    out.write_text("\n".join(lines) + "\n")


# ---------- Figure export ----------


def save_figure(
    fig: "Any",
    path: str | Path,
    **savefig_kwargs: Any,
) -> None:
    """Save a matplotlib ``Figure`` with sensible defaults.

    Extension dispatches to PNG / PDF / SVG / etc. via matplotlib's own
    backend selection; this helper just enforces our preferred defaults
    (``dpi=200``, ``bbox_inches='tight'``) which the caller can override
    by passing the same kwargs explicitly.
    """
    defaults: dict[str, Any] = {"dpi": 200, "bbox_inches": "tight"}
    defaults.update(savefig_kwargs)
    fig.savefig(str(path), **defaults)
