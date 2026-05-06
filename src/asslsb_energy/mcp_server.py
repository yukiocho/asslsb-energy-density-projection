"""MCP (Model Context Protocol) server that exposes the asslsb_energy
model as tools an LLM can call.

Runs as a local stdio subprocess, launched by the user's LLM client
(Claude Desktop, Cursor, ChatGPT-with-MCP, Zed, Cline, Continue, etc.).
The user's queries and results never leave their machine — there's no
hosted endpoint, no telemetry, no analytics.

Tool surface (defined in ``asslsb_energy.tools``):

- ``compute_energy_density`` — Wh/kg + Wh/L + breakdowns at one operating point
- ``find_configurations_for_target`` — inverse design via 3-D grid sweep
- ``describe_cellconfig`` — resolved CellConfig as JSON
- ``list_electrolyte_library`` — 11-material SE library

Run via the console script ``asslsb-energy-mcp`` (declared in
``pyproject.toml``'s ``[project.scripts]``), which invokes :func:`run`.

To wire into Claude Desktop, add to
``~/Library/Application Support/Claude/claude_desktop_config.json``:

.. code:: json

    {
      "mcpServers": {
        "asslsb-energy": {
          "command": "asslsb-energy-mcp"
        }
      }
    }

See ``docs/mcp.md`` for setup instructions for other clients.
"""
from __future__ import annotations

# The `mcp` SDK is installed via the [mcp] optional extra. Importing at
# module top level means anyone who does `from asslsb_energy import
# mcp_server` without the extra installed gets a clear ImportError; the
# rest of the package keeps working.
try:
    from mcp.server.fastmcp import FastMCP
except ImportError as exc:  # pragma: no cover - import-time gating
    raise ImportError(
        "The MCP server requires the 'mcp' SDK. Install with:\n"
        "    pip install asslsb-energy[mcp]"
    ) from exc

from . import tools


# FastMCP auto-generates JSON-schema tool definitions from the Python
# type hints + docstrings of the registered functions. Each call below
# re-uses the function from `tools` verbatim — no duplicated schema.
mcp = FastMCP("asslsb-energy")


@mcp.tool()
def compute_energy_density(
    thickness_um: float,
    sulfur_weight_ratio: float,
    cathode_loading_mg_cm2: float,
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
) -> dict:
    """Compute cell-level Wh/kg + Wh/L + per-component mass and volume
    breakdowns for an all-solid-state Li-S pouch cell at one operating
    point. See ``asslsb_energy.tools.compute_energy_density`` for the full
    parameter docstring including units, value brackets, and constraints."""
    return tools.compute_energy_density(
        thickness_um=thickness_um,
        sulfur_weight_ratio=sulfur_weight_ratio,
        cathode_loading_mg_cm2=cathode_loading_mg_cm2,
        cathode_active=cathode_active,
        anode_type=anode_type,
        sulfur_utilization=sulfur_utilization,
        anode_np_ratio=anode_np_ratio,
        n_cathode_layers=n_cathode_layers,
        pouch_length_cm=pouch_length_cm,
        pouch_width_cm=pouch_width_cm,
        bipolar=bipolar,
        voltage_v=voltage_v,
        cathode_porosity=cathode_porosity,
        cell_to_pack_ratio=cell_to_pack_ratio,
        electrolyte_name=electrolyte_name,
        catholyte_name=catholyte_name,
        electrolyte_binder_mass_ratio=electrolyte_binder_mass_ratio,
    )


@mcp.tool()
def find_configurations_for_target(
    target_wh_kg: float,
    tolerance_pct: float = 5.0,
    max_results: int = 10,
    thickness_um_min: float = 10.0,
    thickness_um_max: float = 200.0,
    sulfur_weight_ratio_min: float = 0.30,
    sulfur_weight_ratio_max: float = 0.80,
    cathode_loading_mg_cm2_min: float = 5.0,
    cathode_loading_mg_cm2_max: float = 50.0,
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
) -> list[dict]:
    """Inverse design: sweep a 3-D grid of operating points and return
    those whose Wh/kg lands within ``tolerance_pct`` of ``target_wh_kg``.
    Returns an empty list if no in-tolerance points exist (the LLM
    should then explain infeasibility instead of inventing numbers).

    Range arguments use ``_min`` / ``_max`` suffixes here (instead of
    Python tuples) for cleaner JSON-schema generation in the MCP client.
    See ``asslsb_energy.tools.find_configurations_for_target`` for the full
    parameter docstring."""
    return tools.find_configurations_for_target(
        target_wh_kg=target_wh_kg,
        tolerance_pct=tolerance_pct,
        max_results=max_results,
        thickness_um_range=(thickness_um_min, thickness_um_max),
        sulfur_weight_ratio_range=(
            sulfur_weight_ratio_min, sulfur_weight_ratio_max,
        ),
        cathode_loading_mg_cm2_range=(
            cathode_loading_mg_cm2_min, cathode_loading_mg_cm2_max,
        ),
        grid_points_per_axis=grid_points_per_axis,
        cathode_active=cathode_active,
        anode_type=anode_type,
        sulfur_utilization=sulfur_utilization,
        anode_np_ratio=anode_np_ratio,
        n_cathode_layers=n_cathode_layers,
        pouch_length_cm=pouch_length_cm,
        pouch_width_cm=pouch_width_cm,
        bipolar=bipolar,
        voltage_v=voltage_v,
        cathode_porosity=cathode_porosity,
        cell_to_pack_ratio=cell_to_pack_ratio,
        electrolyte_name=electrolyte_name,
        catholyte_name=catholyte_name,
        electrolyte_binder_mass_ratio=electrolyte_binder_mass_ratio,
    )


@mcp.tool()
def describe_cellconfig(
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
) -> dict:
    """Return the resolved ``CellConfig`` as JSON so the LLM can inspect
    what the tool's defaults are. Use this to answer questions like
    "what assumptions does this projection make?". Pass no arguments
    to get the package-default config."""
    return tools.describe_cellconfig(
        cathode_active=cathode_active,
        anode_type=anode_type,
        sulfur_utilization=sulfur_utilization,
        anode_np_ratio=anode_np_ratio,
        n_cathode_layers=n_cathode_layers,
        pouch_length_cm=pouch_length_cm,
        pouch_width_cm=pouch_width_cm,
        bipolar=bipolar,
        voltage_v=voltage_v,
        cathode_porosity=cathode_porosity,
        cell_to_pack_ratio=cell_to_pack_ratio,
        electrolyte_name=electrolyte_name,
        catholyte_name=catholyte_name,
        electrolyte_binder_mass_ratio=electrolyte_binder_mass_ratio,
    )


@mcp.tool()
def list_electrolyte_library() -> list[dict]:
    """Return the 11-material bundled solid-electrolyte library so the
    LLM can pick a valid name for ``electrolyte_name`` / ``catholyte_name``
    or compare densities and stability windows."""
    return tools.list_electrolyte_library()


def run() -> None:
    """Entry point used by the ``asslsb-energy-mcp`` console script.
    Starts the MCP server on stdio."""
    mcp.run()


if __name__ == "__main__":
    run()
