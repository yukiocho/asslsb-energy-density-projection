"""Streamlit shell over the ASSLSB energy-density model.

Run locally:
    streamlit run app/streamlit_app.py

Three operating-point sliders (electrolyte thickness, sulfur weight ratio,
cathode loading) drive the Wh/kg, Wh/L, and pack-level metrics, plus a
heatmap with a star at the operating point. The sidebar's "Detail
setting" section exposes every CellConfig knob, organized into Cathode /
Electrolyte / Anode / Cell-level groups. Heatmap math is cached on
(thickness, config) so primary sliders stay interactive.

Cathode-composite coupling rule (only affects the operating-point readout;
the heatmap fill ignores carbon/binder/catholyte because Wh/kg depends
only on total cathode mass and w_sulfur):
- Sulfur is fixed by the main slider.
- Defaults: w_carbon = w_sulfur / 2, w_cathode_binder = 0.005, w_catholyte = remainder.
- Editing carbon → catholyte rebalances.
- Editing cathode binder → catholyte rebalances.
- Editing catholyte → carbon rebalances.

Separator-side binder (electrolyte_binder_mass_ratio on CellConfig) is a
separate mass-fraction inside the SE film. It shifts Wh/kg (changes SE
density and therefore separator mass) but not Wh/L (SE volume is geometric).
"""
from __future__ import annotations

import dataclasses
import io
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.cm as cm
from matplotlib.colors import to_hex
from matplotlib.ticker import MultipleLocator
import streamlit as st

from asslsb_energy import (
    CathodeComposition,
    CellConfig,
    ELECTROLYTE_LIBRARY,
    compute_cell_metrics,
    compute_energy_density,
    compute_mass_breakdown,
    compute_volume_breakdown,
)
from asslsb_energy.plot import (
    DEFAULT_SENSITIVITY_PARAMS,
    DEFAULT_SENSITIVITY_RANGES,
    plot_comparison,
    plot_heatmap,
    plot_mass_breakdown,
    plot_pareto,
    plot_sensitivity,
    plot_volume_breakdown,
)


GRID_RES = 250  # 250x250 = ~10x faster than the legacy 500x500 and visually identical

# 100, 200, ..., 1000 Wh/kg with a sequential blue gradient. Skipping the
# very pale end of `Blues` keeps every line visible against the red fill.
APP_CONTOUR_LEVELS = tuple(range(100, 1001, 100))
APP_CONTOUR_COLORS = [to_hex(cm.Blues(v)) for v in np.linspace(0.30, 1.0, len(APP_CONTOUR_LEVELS))]

DEFAULT_BINDER_FRACTION = 0.005

# Resolve the bundled cell-schematic image relative to this file so the
# path works regardless of where `streamlit run` was invoked from.
_APP_DIR = Path(__file__).resolve().parent
CELL_SCHEMATIC_PATH = _APP_DIR / "assets" / "cell_schematic.png"

# Per-active-material default average voltage (V vs Li). Applied as a
# *default* when the user picks an active material; the Cell-level voltage
# input still accepts an override afterward.
DEFAULT_VOLTAGE_PER_ACTIVE = {
    "S": 1.7,
    "Li2S": 1.7,
    "FeS2": 1.5,  # two-plateau pyrite, ~1.7 V then ~1.3 V → ~1.5 V average
}

# Operating-point variables that can be "fixed" to become the heatmap's
# constant. Exactly one is fixed at a time; the other two become axes.
FIX_OPTIONS = ("thickness", "sulfur", "loading")


def _on_cathode_active_change() -> None:
    """When the user picks a new active material, snap voltage to its default."""
    active = st.session_state.cathode_active
    st.session_state.voltage_v = DEFAULT_VOLTAGE_PER_ACTIVE.get(active, 1.7)
    # Anodeless requires Li2S (it's a no-Li-source design); revert if user
    # had it selected before switching to a non-pre-lithiated active.
    if active != "Li2S" and st.session_state.get("anode_type") == "anodeless":
        st.session_state.anode_type = "li_metal"


def _ensure_fix_state() -> None:
    """Initialize the fix-variable session state. Default: fix thickness."""
    st.session_state.setdefault("fix_var", "thickness")
    for v in FIX_OPTIONS:
        st.session_state.setdefault(
            f"fix_chk_{v}", v == st.session_state.fix_var
        )


def _on_fix_click(which: str) -> None:
    """Mutual-exclusion guard for the three Fix checkboxes."""
    chk = f"fix_chk_{which}"
    if st.session_state[chk]:
        st.session_state.fix_var = which
        for v in FIX_OPTIONS:
            if v != which:
                st.session_state[f"fix_chk_{v}"] = False
    else:
        # Re-check: exactly one variable must always be fixed.
        if st.session_state.fix_var == which:
            st.session_state[chk] = True


def _set_linked(key: str, value: float) -> None:
    """Write to the canonical key AND the paired slider/input keys so a
    rebalance callback's update is visible on the next render."""
    st.session_state[key] = value
    sk = f"_slider__{key}"
    ik = f"_input__{key}"
    if sk in st.session_state:
        st.session_state[sk] = value
    if ik in st.session_state:
        st.session_state[ik] = value


def _linked_value(
    label: str,
    *,
    min_value: float,
    max_value: float,
    default: float,
    step: float,
    key: str,
    on_change=None,
    help: str | None = None,
    fmt: str | None = None,
    input_step: float | None = None,
) -> float:
    """Slider + number_input that share `key` as their canonical value.

    The slider gives a draggable track; the number_input accepts typed
    values at sub-step precision. Both clamp to [min_value, max_value].
    Any user `on_change` runs after the canonical key is up-to-date, so
    rebalance logic can read `st.session_state[key]` directly. To update
    *other* linked keys from inside `on_change`, use `_set_linked`.
    """
    sk = f"_slider__{key}"
    ik = f"_input__{key}"
    canonical = st.session_state.get(key, default)
    st.session_state.setdefault(key, canonical)
    st.session_state.setdefault(sk, canonical)
    st.session_state.setdefault(ik, canonical)

    def _from_slider() -> None:
        v = float(st.session_state[sk])
        st.session_state[key] = v
        st.session_state[ik] = v
        if on_change is not None:
            on_change()

    def _from_input() -> None:
        v = max(min_value, min(max_value, float(st.session_state[ik])))
        # Snap the slider knob to the nearest step so Streamlit doesn't
        # warn about off-step values; the canonical / input value stays
        # at the user's typed precision.
        snapped = min_value + round((v - min_value) / step) * step
        snapped = round(max(min_value, min(max_value, snapped)), 6)
        st.session_state[key] = v
        st.session_state[sk] = snapped
        st.session_state[ik] = v
        if on_change is not None:
            on_change()

    col_s, col_i = st.columns([3, 2])
    with col_s:
        st.slider(
            label, min_value=min_value, max_value=max_value, step=step,
            key=sk, on_change=_from_slider, help=help, format=fmt,
        )
    with col_i:
        st.number_input(
            label, min_value=min_value, max_value=max_value,
            step=input_step if input_step is not None else step / 10.0,
            key=ik, on_change=_from_input, format=fmt,
            label_visibility="hidden",
        )
    return float(st.session_state[key])


@st.cache_data(show_spinner=False)
def _compute_grid(thickness_um: float, config: CellConfig):
    """Fix thickness: X = loading (mg/cm²), Y = sulfur ratio (%)."""
    p_vals = np.linspace(0.15, 0.80, GRID_RES) * 100  # sulfur ratio, %
    x_vals = np.linspace(0.0, 50.0, GRID_RES)         # loading, mg/cm^2
    X, P = np.meshgrid(x_vals, p_vals)
    Z = compute_energy_density(
        thickness_um=thickness_um,
        composition=P / 100.0,
        cathode_loading_mg_cm2=X,
        config=config,
    )
    return X, P, Z


@st.cache_data(show_spinner=False)
def _compute_grid_thickness_loading(sulfur_frac: float, config: CellConfig):
    """Fix sulfur ratio: X = SSE separator thickness (μm), Y = loading (mg/cm²)."""
    t_vals = np.linspace(5.0, 500.0, GRID_RES)
    l_vals = np.linspace(0.0, 50.0, GRID_RES)
    T, L = np.meshgrid(t_vals, l_vals)
    Z = compute_energy_density(
        thickness_um=T,
        composition=sulfur_frac,
        cathode_loading_mg_cm2=L,
        config=config,
    )
    return T, L, Z


@st.cache_data(show_spinner=False)
def _compute_grid_thickness_sulfur(loading_mg_cm2: float, config: CellConfig):
    """Fix loading: X = SSE separator thickness (μm), Y = sulfur ratio (%)."""
    t_vals = np.linspace(5.0, 500.0, GRID_RES)
    p_vals = np.linspace(0.15, 0.80, GRID_RES) * 100
    T, P = np.meshgrid(t_vals, p_vals)
    Z = compute_energy_density(
        thickness_um=T,
        composition=P / 100.0,
        cathode_loading_mg_cm2=loading_mg_cm2,
        config=config,
    )
    return T, P, Z


def _defaults_from_sulfur(s: float) -> tuple[float, float, float]:
    """Return (carbon, binder, catholyte) defaults for a given sulfur fraction."""
    binder = DEFAULT_BINDER_FRACTION
    carbon = max(0.0, min(s / 2.0, 1.0 - s - binder))
    catholyte = max(0.0, 1.0 - s - carbon - binder)
    return carbon, binder, catholyte


def _ensure_composition_state() -> None:
    if "w_carbon" in st.session_state:
        return
    s = st.session_state.get("sulfur_pct", 33.3) / 100.0
    c, b, e = _defaults_from_sulfur(s)
    st.session_state.w_carbon = c
    st.session_state.w_cathode_binder = b
    st.session_state.w_catholyte = e


def _on_sulfur_change() -> None:
    s = st.session_state.sulfur_pct / 100.0
    c, b, e = _defaults_from_sulfur(s)
    _set_linked("w_carbon", c)
    _set_linked("w_cathode_binder", b)
    _set_linked("w_catholyte", e)


def _on_carbon_change() -> None:
    s = st.session_state.sulfur_pct / 100.0
    c = st.session_state.w_carbon
    b = st.session_state.w_cathode_binder
    new_e = 1.0 - s - c - b
    if new_e < 0:
        _set_linked("w_carbon", max(0.0, 1.0 - s - b))
        _set_linked("w_catholyte", 0.0)
    else:
        _set_linked("w_catholyte", new_e)


def _on_cathode_binder_change() -> None:
    s = st.session_state.sulfur_pct / 100.0
    c = st.session_state.w_carbon
    b = st.session_state.w_cathode_binder
    new_e = 1.0 - s - c - b
    if new_e < 0:
        _set_linked("w_cathode_binder", max(0.0, 1.0 - s - c))
        _set_linked("w_catholyte", 0.0)
    else:
        _set_linked("w_catholyte", new_e)


def _on_catholyte_change() -> None:
    s = st.session_state.sulfur_pct / 100.0
    e = st.session_state.w_catholyte
    b = st.session_state.w_cathode_binder
    new_c = 1.0 - s - e - b
    if new_c < 0:
        _set_linked("w_catholyte", max(0.0, 1.0 - s - b))
        _set_linked("w_carbon", 0.0)
    else:
        _set_linked("w_carbon", new_c)


def _apply_loaded_config(cfg: CellConfig) -> None:
    """Push the loaded ``CellConfig``'s fields into ``st.session_state`` so
    every sidebar widget reflects the loaded values on the next rerun.

    Operating-point sliders (thickness / sulfur / loading) and composition
    fractions (carbon / catholyte / cathode-binder) are NOT in CellConfig,
    so they're left untouched by a load. Fields that the streamlit app
    doesn't expose (foil densities, etc.) are also ignored — the next
    config-build will fall back to whatever the loaded YAML or defaults
    say for those, which is correct.
    """
    # Direct-keyed widgets.
    st.session_state["voltage_v"] = float(cfg.voltage_v)
    st.session_state["cathode_active"] = cfg.cathode_active
    st.session_state["anode_type"] = cfg.anode_type
    st.session_state["n_layers"] = int(cfg.n_cathode_layers)
    st.session_state["pouch_length"] = float(cfg.pouch_length_cm)
    st.session_state["pouch_width"] = float(cfg.pouch_width_cm)
    st.session_state["bipolar"] = bool(cfg.bipolar)

    # Linked-slider pairs (canonical + slider + input keys all updated).
    _set_linked("utilization", float(cfg.sulfur_utilization))
    _set_linked("electrolyte_binder", float(cfg.electrolyte_binder_mass_ratio))
    _set_linked("cathode_porosity", float(cfg.cathode_porosity))
    _set_linked("np_ratio", float(cfg.anode_np_ratio))
    _set_linked("cell_to_pack_ratio", float(cfg.cell_to_pack_ratio))

    # Electrolyte / catholyte selectboxes use the material name as the
    # session-state value. Fall back gracefully if the loaded config's
    # Electrolyte name isn't in the current library (e.g., user
    # serialized with a custom material).
    if cfg.electrolyte is not None and cfg.electrolyte.name in ELECTROLYTE_LIBRARY:
        st.session_state["electrolyte_name"] = cfg.electrolyte.name
    if cfg.catholyte is not None and cfg.catholyte.name in ELECTROLYTE_LIBRARY:
        st.session_state["catholyte_name"] = cfg.catholyte.name


def _build_heatmap_figure(
    thickness_um: float,
    sulfur_pct: float,
    loading: float,
    config: CellConfig,
):
    """Build the heatmap figure for the current operating point + config.

    Pulled out of the col_plot block so the same figure can be used
    for both display (st.pyplot) and PDF export (savefig). The
    "fixed variable" mode is read from session_state.fix_var.
    """
    fix_var = st.session_state.fix_var
    if fix_var == "thickness":
        X1, X2, Z = _compute_grid(thickness_um, config)
        xlabel = "Total cathode loading (mg/cm²)"
        ylabel = "Sulfur weight ratio (%)"
        star_x, star_y = loading, sulfur_pct
        x_minor, y_minor = 5.0, 5.0
        fixed_label = f"Electrolyte thickness = {thickness_um:.1f} μm"
    elif fix_var == "sulfur":
        X1, X2, Z = _compute_grid_thickness_loading(sulfur_pct / 100.0, config)
        xlabel = "SSE separator thickness (μm)"
        ylabel = "Total cathode loading (mg/cm²)"
        star_x, star_y = thickness_um, loading
        x_minor, y_minor = 25.0, 5.0
        fixed_label = f"Sulfur weight ratio = {sulfur_pct:.1f} %"
    else:  # "loading"
        X1, X2, Z = _compute_grid_thickness_sulfur(loading, config)
        xlabel = "SSE separator thickness (μm)"
        ylabel = "Sulfur weight ratio (%)"
        star_x, star_y = thickness_um, sulfur_pct
        x_minor, y_minor = 25.0, 5.0
        fixed_label = f"Total cathode loading = {loading:.1f} mg/cm²"

    fig, ax = plt.subplots(figsize=(7.5, 6.0))
    plot_heatmap(
        Z, X1, X2, config, ax=ax,
        levels=APP_CONTOUR_LEVELS,
        level_colors=APP_CONTOUR_COLORS,
        label_positions=None,  # auto-place labels for the 10-line gradient
        annotation=(
            f"{fixed_label}\n"
            f"Sulfur utilization = {config.sulfur_utilization * 100:.0f}%"
        ),
        label_fontsize=15,
        tick_fontsize=13,
        clabel_fontsize=11,
        annotation_fontsize=14,
    )
    ax.set_xlabel(xlabel, fontsize=15, labelpad=4)
    ax.set_ylabel(ylabel, fontsize=15, labelpad=7)
    ax.xaxis.set_minor_locator(MultipleLocator(x_minor))
    ax.yaxis.set_minor_locator(MultipleLocator(y_minor))
    ax.plot(star_x, star_y, marker="*", color="#22c55e",
            markersize=20, markeredgecolor="white", markeredgewidth=1.4,
            linestyle="None")
    return fig


def _operating_composition() -> CathodeComposition | float:
    s = st.session_state.sulfur_pct / 100.0
    c = st.session_state.w_carbon
    b = st.session_state.w_cathode_binder
    e = st.session_state.w_catholyte
    try:
        return CathodeComposition(
            w_sulfur=s, w_carbon=c, w_binder=b, w_catholyte=e,
        )
    except ValueError:
        return s  # fall back to model's from_sulfur_ratio defaults


def main() -> None:
    st.set_page_config(
        page_title="ASSLSB energy-density projection",
        page_icon=None,
        layout="wide",
    )
    st.title("ASSLSB cell-level energy-density projection")
    st.caption(
        "Bookkeeping model for an all-solid-state Li–S pouch stack. "
        "Slide the three primary design knobs and see Wh/kg, Wh/L, and "
        "pack-level metrics update live."
    )
    st.caption(
        "💡 Want natural-language queries? This tool also ships as an "
        "**MCP server** — connect it to Claude Desktop, Cursor, Zed, or "
        "ChatGPT (with MCP) and ask in plain English. "
        "See [docs/mcp.md on GitHub](https://github.com/yukiocho/"
        "asslsb-energy-density-projection/blob/main/docs/mcp.md)."
    )

    _ensure_composition_state()
    _ensure_fix_state()

    with st.sidebar:
        st.header("Operating point")
        st.caption(
            "Tick **Fix this** on the variable you want held constant for "
            "the heatmap; the other two become its axes."
        )

        st.checkbox(
            "Fix this — electrolyte thickness",
            key="fix_chk_thickness",
            on_change=_on_fix_click, args=("thickness",),
        )
        thickness_um = _linked_value(
            "Electrolyte thickness (μm)",
            min_value=5.0, max_value=500.0, default=50.0, step=0.5,
            key="thickness_um", fmt="%.2f",
        )

        st.checkbox(
            "Fix this — sulfur weight ratio",
            key="fix_chk_sulfur",
            on_change=_on_fix_click, args=("sulfur",),
        )
        sulfur_pct = _linked_value(
            "Sulfur weight ratio (%)",
            min_value=15.0, max_value=80.0, default=33.3, step=0.1,
            key="sulfur_pct", on_change=_on_sulfur_change, fmt="%.2f",
        )

        st.checkbox(
            "Fix this — total cathode loading",
            key="fix_chk_loading",
            on_change=_on_fix_click, args=("loading",),
        )
        loading = _linked_value(
            "Total cathode loading (mg/cm²)",
            min_value=0.0, max_value=50.0, default=20.0, step=0.1,
            key="loading", fmt="%.2f",
        )

        st.header("Detail setting")

        with st.expander("Cathode", expanded=False):
            # Initialize cathode_active in session state before rendering
            # the radio so the FeS2 → 1.5 V auto-snap callback works.
            st.session_state.setdefault("cathode_active", "S")
            cathode_active = st.radio(
                "Active material type",
                options=["S", "Li2S", "FeS2"],
                key="cathode_active",
                on_change=_on_cathode_active_change,
                horizontal=True,
                help="Picking FeS2 auto-sets the average voltage to 1.5 V "
                "(two-plateau pyrite). You can still override on the "
                "Cell level tab.",
            )
            catholyte_name = st.selectbox(
                "Catholyte (SE inside the composite)",
                options=list(ELECTROLYTE_LIBRARY.keys()),
                index=0,
                key="catholyte_name",
                help="Solid electrolyte mixed inside the cathode composite "
                "for ionic transport. Independent from the separator.",
            )
            utilization = _linked_value(
                "Active material utilization",
                min_value=0.1, max_value=1.0, default=0.9, step=0.01,
                key="utilization", fmt="%.3f",
            )
            st.caption(
                "Composite mass fractions (sulfur is set above). Editing "
                "carbon or cathode binder rebalances catholyte; editing "
                "catholyte rebalances carbon."
            )
            _linked_value(
                "Conductive agent (carbon) mass ratio",
                min_value=0.0, max_value=0.60, default=0.225, step=0.001,
                key="w_carbon", on_change=_on_carbon_change, fmt="%.4f",
            )
            _linked_value(
                "Catholyte mass ratio",
                min_value=0.0, max_value=0.85, default=0.32, step=0.001,
                key="w_catholyte", on_change=_on_catholyte_change, fmt="%.4f",
            )
            _linked_value(
                "Cathode binder mass ratio (PTFE)",
                min_value=0.0, max_value=0.20, default=0.005, step=0.001,
                key="w_cathode_binder", on_change=_on_cathode_binder_change,
                fmt="%.4f",
                help="PTFE binder in the cathode composite, ρ = 2.2 g/cm³. "
                "If you're modeling PVDF/SBR instead (~1.78 g/cm³) the "
                "Wh/L numbers will be slightly off — override the binder "
                "density in the source if needed.",
            )
            cathode_porosity = _linked_value(
                "Cathode porosity",
                min_value=0.0, max_value=0.40, default=0.10, step=0.005,
                key="cathode_porosity", fmt="%.3f",
                help="Void fraction of the pressed composite. Affects Wh/L only.",
            )

        with st.expander("Electrolyte", expanded=False):
            st.session_state.setdefault("electrolyte_name", list(ELECTROLYTE_LIBRARY.keys())[0])
            electrolyte_name = st.selectbox(
                "Separator electrolyte type",
                options=list(ELECTROLYTE_LIBRARY.keys()),
                key="electrolyte_name",
                help="Solid electrolyte for the separator layer between "
                "anode and cathode. Independent from the catholyte.",
            )
            electrolyte_binder = _linked_value(
                "Separator binder mass ratio (hydrocarbon polymer)",
                min_value=0.0, max_value=0.20, default=0.0, step=0.001,
                key="electrolyte_binder", fmt="%.4f",
                help="Polymer binder mixed into the SE separator film. "
                "Calculated using a hydrocarbon polymer (e.g. polyolefin / "
                "PE / PP-class) as the example, ρ = 1.0 g/cm³ — distinct "
                "from the cathode-side PTFE binder (2.2 g/cm³). Affects "
                "Wh/kg only (SE volume is geometric).",
            )
            # Electrolyte porosity not yet in the model — placeholder for
            # a future Phase 2.x feature.

        with st.expander("Anode", expanded=False):
            # Anodeless only makes sense with a pre-lithiated cathode
            # (Li2S), since that design supplies all the Li from the
            # cathode side. With S or FeS2 the cell needs a Li source on
            # the anode, so we hide "anodeless" from the radio.
            if cathode_active == "Li2S":
                anode_options = ["li_metal", "anodeless", "li_in_alloy"]
            else:
                anode_options = ["li_metal", "li_in_alloy"]
                if st.session_state.get("anode_type") == "anodeless":
                    st.session_state.anode_type = "li_metal"
            st.session_state.setdefault("anode_type", "li_metal")
            anode_type = st.radio(
                "Anode type",
                options=anode_options,
                key="anode_type",
                help=(
                    "Anodeless designs need pre-lithiated cathodes (Li2S). "
                    "Pick Li2S as the active material to enable it."
                    if cathode_active != "Li2S"
                    else None
                ),
            )
            np_ratio = _linked_value(
                "N/P ratio",
                min_value=1.0, max_value=3.0, default=1.5, step=0.01,
                key="np_ratio", fmt="%.2f",
            )

        with st.expander("Cell level", expanded=False):
            # `voltage_v` lives in session_state so the cathode-active
            # callback can reset it to the per-active default (FeS2 → 1.5 V).
            st.session_state.setdefault("voltage_v", 1.7)
            voltage = st.number_input(
                "Average voltage (V)",
                min_value=0.5, max_value=4.5, step=0.01,
                format="%.3f",
                key="voltage_v",
                help="Auto-set when you pick an active material on the "
                "Cathode tab. You can still override here.",
            )
            st.session_state.setdefault("n_layers", 40)
            n_layers = st.number_input(
                "Layer count",
                min_value=1, max_value=200, step=1,
                key="n_layers",
            )
            st.caption(
                "**Pouch sizes** are the cathode/anode active footprint. "
                "The SE separator, current-collector foils and pouch "
                "material are automatically 0.2 cm larger on each side."
            )
            st.session_state.setdefault("pouch_length", 10.0)
            st.session_state.setdefault("pouch_width", 5.0)
            col_l, col_w = st.columns(2)
            with col_l:
                pouch_length = st.number_input(
                    "Cathode/anode length (cm)",
                    min_value=1.0, max_value=50.0, step=0.1,
                    format="%.2f", key="pouch_length",
                )
            with col_w:
                pouch_width = st.number_input(
                    "Cathode/anode width (cm)",
                    min_value=1.0, max_value=50.0, step=0.1,
                    format="%.2f", key="pouch_width",
                )
            st.caption(
                f"Separator / foils / pouch: "
                f"{float(pouch_length) + 0.2:.2f} × "
                f"{float(pouch_width) + 0.2:.2f} cm"
            )
            st.session_state.setdefault("bipolar", False)
            bipolar = st.checkbox(
                "Bipolar stacking",
                key="bipolar",
                help=(
                    "Replaces the per-cell Cu (6 µm) + Al (10 µm) foil "
                    "pair with a single bipolar foil per inter-cell "
                    "interface. Default bipolar plate: aluminum-equivalent "
                    "(ρ = 2.70 g/cm³, 10 µm) — real Li-S bipolar stacks "
                    "often use Al-Cu clad or stainless steel to avoid Li "
                    "corrosion on the anode side."
                ),
            )
            cell_to_pack_ratio = _linked_value(
                "Cell-to-pack ratio",
                min_value=0.50, max_value=1.0, default=0.75, step=0.005,
                key="cell_to_pack_ratio", fmt="%.3f",
                help="Active-cell mass/volume share of a real pack.",
            )

    config = CellConfig(
        voltage_v=float(voltage),
        n_cathode_layers=int(n_layers),
        sulfur_utilization=float(utilization),
        electrolyte=ELECTROLYTE_LIBRARY[electrolyte_name],
        electrolyte_binder_mass_ratio=float(electrolyte_binder),
        catholyte=ELECTROLYTE_LIBRARY[catholyte_name],
        cathode_active=cathode_active,
        anode_type=anode_type,
        anode_np_ratio=float(np_ratio),
        bipolar=bool(bipolar),
        cathode_porosity=float(cathode_porosity),
        cell_to_pack_ratio=float(cell_to_pack_ratio),
        pouch_length_cm=float(pouch_length),
        pouch_width_cm=float(pouch_width),
        electrolyte_length_cm=float(pouch_length) + 0.2,
        electrolyte_width_cm=float(pouch_width) + 0.2,
    )

    composition_op = _operating_composition()
    metrics = compute_cell_metrics(
        thickness_um=thickness_um,
        composition=composition_op,
        cathode_loading_mg_cm2=loading,
        config=config,
    )

    # Build the heatmap figure once, then both display it and offer it
    # for PDF download below. (Doing this before the top-button row
    # means the PDF bytes are ready when the download_button renders.)
    heatmap_fig = _build_heatmap_figure(
        thickness_um, sulfur_pct, loading, config,
    )

    # ---------- Top action row: save / load config + download PDF ----------
    btn_save, btn_load, btn_pdf = st.columns(3)
    with btn_save:
        st.download_button(
            label="💾 Save config (YAML)",
            data=config.to_yaml().encode("utf-8"),
            file_name="asslsb_cell_config.yaml",
            mime="text/yaml",
            use_container_width=True,
            help="Download the current sidebar configuration as a "
            "YAML file. Reload it later via 'Load config (YAML)' to "
            "restore every sidebar setting exactly.",
        )
    with btn_load:
        with st.popover("📥 Load config (YAML)", use_container_width=True):
            uploaded = st.file_uploader(
                "Choose a YAML file (saved earlier from this app)",
                type=["yaml", "yml"],
                key="config_uploader",
                label_visibility="visible",
            )
            if uploaded is not None:
                # Detect a *new* upload via content hash so re-running
                # the script doesn't re-apply the same file repeatedly.
                content = uploaded.getvalue()
                content_hash = hash(content)
                if st.session_state.get("_last_loaded_hash") != content_hash:
                    try:
                        new_cfg = CellConfig.from_yaml(content.decode("utf-8"))
                        _apply_loaded_config(new_cfg)
                        st.session_state["_last_loaded_hash"] = content_hash
                        st.success(f"Loaded {uploaded.name}")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not parse YAML: {exc}")
    with btn_pdf:
        _pdf_buf = io.BytesIO()
        heatmap_fig.savefig(_pdf_buf, format="pdf",
                            dpi=200, bbox_inches="tight")
        st.download_button(
            label="📄 Download heatmap (PDF)",
            data=_pdf_buf.getvalue(),
            file_name="asslsb_heatmap.pdf",
            mime="application/pdf",
            use_container_width=True,
            help="Vector PDF of the current heatmap. Open in any "
            "vector-graphics editor for paper-figure tweaks.",
        )

    col_metric, col_plot = st.columns([1, 3])

    with col_metric:
        st.metric("Cell Wh/kg", f"{float(metrics.gravimetric_wh_kg):.0f}")
        st.metric("Cell Wh/L", f"{float(metrics.volumetric_wh_l):.0f}")
        st.metric(
            f"Pack Wh/kg (×{config.cell_to_pack_ratio:.2f})",
            f"{float(metrics.pack_gravimetric_wh_kg):.0f}",
        )
        st.metric(
            f"Pack Wh/L (×{config.cell_to_pack_ratio:.2f})",
            f"{float(metrics.pack_volumetric_wh_l):.0f}",
        )
        st.write("---")
        st.write(f"**Electrolyte:** {thickness_um:.0f} μm · {electrolyte_name}")
        st.write(f"**Sulfur ratio:** {sulfur_pct:.1f} %")
        st.write(f"**Cathode loading:** {loading:.1f} mg/cm²")
        st.write(
            f"**Cathode composite:** {cathode_active} {sulfur_pct:.1f}% · "
            f"C {st.session_state.w_carbon * 100:.1f}% · "
            f"PTFE {st.session_state.w_cathode_binder * 100:.1f}% · "
            f"catholyte {st.session_state.w_catholyte * 100:.1f}%"
        )
        st.write(f"**Catholyte:** {catholyte_name}")
        st.write(
            f"**Separator:** {electrolyte_name} + "
            f"{config.electrolyte_binder_mass_ratio * 100:.1f}% "
            f"hydrocarbon polymer"
        )
        st.write(
            f"**Stack:** {config.n_cathode_layers}-layer, "
            f"{config.pouch_length_cm:.1f}×{config.pouch_width_cm:.1f} cm pouch"
            + (" · bipolar" if config.bipolar else "")
        )
        st.write(
            f"**Active:** {config.cathode_active} · **Anode:** {config.anode_type}"
        )

    with col_plot:
        # heatmap_fig was built earlier in main() so the PDF download
        # button can also reach it. Just display it here.
        st.pyplot(heatmap_fig, clear_figure=True)

    st.write("---")
    st.subheader("Additional outputs")
    st.caption(
        "All four panels reflect the current operating point and "
        "Detail-setting selections in the sidebar."
    )

    tab_mass, tab_vol, tab_sens, tab_pareto, tab_compare = st.tabs(
        ["Mass breakdown", "Volume breakdown",
         "Sensitivity", "Pareto sweep", "Comparison"]
    )

    op_tuple = (thickness_um, sulfur_pct / 100.0, loading)

    with tab_mass:
        mb = compute_mass_breakdown(*op_tuple, config)
        fig_m, ax_m = plt.subplots(figsize=(7.5, 0.6 + 0.55 * 7))
        plot_mass_breakdown(mb, ax=ax_m,
                            title=f"Cell mass breakdown — total {mb.total:.1f} g")
        st.pyplot(fig_m, clear_figure=True)
        st.caption(
            "Total cell mass = Σ components. Bars sorted by mass; the "
            "components that don't apply to this configuration "
            "(e.g. Cu/Al when bipolar is on) are dropped."
        )

    with tab_vol:
        vb = compute_volume_breakdown(*op_tuple, config)
        fig_v, ax_v = plt.subplots(figsize=(7.5, 0.6 + 0.55 * 7))
        plot_volume_breakdown(vb, ax=ax_v,
                              title=f"Cell volume breakdown — total {vb.total:.1f} cm³")
        st.pyplot(fig_v, clear_figure=True)
        st.caption(
            "Cathode entry is the *occupied* (post-porosity) volume. "
            "Volumetric Wh/L = energy ÷ this total."
        )

    with tab_sens:
        # Shared sweep controls — same n_points and include_op apply
        # to both gravimetric and volumetric sub-tabs below.
        ctrl_a, ctrl_b = st.columns([1, 1])
        with ctrl_a:
            n_points = st.slider(
                "Sweep resolution (points per parameter)",
                min_value=5, max_value=21, value=11, step=2,
                help="How many incremental values to sample between each "
                "parameter's realistic low and high bound. Marker "
                "spacing within a row exposes how non-linear the "
                "response is — uneven spacing = non-linear.",
            )
        with ctrl_b:
            include_op = st.checkbox(
                "Include operating-point variables",
                value=True,
                help="Sweep thickness / sulfur / loading along with the "
                "CellConfig fields. Untick to focus on cell-level knobs.",
            )

        params = list(DEFAULT_SENSITIVITY_PARAMS)
        if not include_op:
            params = [
                p for p in params
                if p not in ("thickness_um", "w_sulfur", "cathode_loading_mg_cm2")
            ]

        sub_grav, sub_vol = st.tabs(
            ["Gravimetric (Wh/kg)", "Volumetric (Wh/L)"]
        )

        with sub_grav:
            col_g_left, col_g_right = st.columns([3, 1])
            with col_g_right:
                st.markdown("**X-axis range (Δ Wh/kg)**")
                col_lo, col_hi = st.columns(2)
                with col_lo:
                    xlim_grav_lo = st.number_input(
                        "Min", value=-400.0, step=10.0, format="%.1f",
                        key="sens_xlim_grav_lo",
                        help="Lower bound of the visible Δ Wh/kg band.",
                    )
                with col_hi:
                    xlim_grav_hi = st.number_input(
                        "Max", value=400.0, step=10.0, format="%.1f",
                        key="sens_xlim_grav_hi",
                        help="Upper bound of the visible Δ Wh/kg band.",
                    )
                # Auto-swap if the user types min > max.
                xlim_grav = (
                    (xlim_grav_lo, xlim_grav_hi)
                    if xlim_grav_lo <= xlim_grav_hi
                    else (xlim_grav_hi, xlim_grav_lo)
                )
            with col_g_left:
                fig_g = plot_sensitivity(
                    config, op_tuple, parameters=params,
                    n_points=n_points,
                    metric="gravimetric_wh_kg",
                    xlim=xlim_grav,
                )
                st.pyplot(fig_g, clear_figure=True)
            st.caption(
                "Cathode porosity sits at Δ = 0 here — it has no effect "
                "on Wh/kg because cell mass is independent of porosity. "
                "It's kept on the plot so you can see the knob is inert "
                "rather than wonder where it went."
            )

        with sub_vol:
            col_v_left, col_v_right = st.columns([3, 1])
            with col_v_right:
                st.markdown("**X-axis range (Δ Wh/L)**")
                col_lo, col_hi = st.columns(2)
                with col_lo:
                    xlim_vol_lo = st.number_input(
                        "Min", value=-400.0, step=10.0, format="%.1f",
                        key="sens_xlim_vol_lo",
                        help="Lower bound of the visible Δ Wh/L band.",
                    )
                with col_hi:
                    xlim_vol_hi = st.number_input(
                        "Max", value=400.0, step=10.0, format="%.1f",
                        key="sens_xlim_vol_hi",
                        help="Upper bound of the visible Δ Wh/L band.",
                    )
                xlim_vol = (
                    (xlim_vol_lo, xlim_vol_hi)
                    if xlim_vol_lo <= xlim_vol_hi
                    else (xlim_vol_hi, xlim_vol_lo)
                )
            with col_v_left:
                fig_v = plot_sensitivity(
                    config, op_tuple, parameters=params,
                    n_points=n_points,
                    metric="volumetric_wh_l",
                    xlim=xlim_vol,
                )
                st.pyplot(fig_v, clear_figure=True)
            st.caption(
                "Cathode porosity is real here — it directly affects "
                "occupied composite-cathode volume, hence Wh/L."
            )

        st.caption(
            "Each row sweeps one parameter across its realistic range "
            "(see ``DEFAULT_SENSITIVITY_RANGES`` in plot.py). Marker "
            "color = parameter value (blue = low, red = high). Marker "
            "x-position = Δ metric from baseline. Within a row, "
            "uneven marker spacing means the parameter's effect is "
            "non-linear (saturates or accelerates in part of the "
            "range). **Bar lengths are not directly comparable across "
            "parameters** — each knob moves through a different "
            "absolute range."
        )

    # Pareto sweep options. Keys are CellConfig field / operating-point
    # names; values are (lo, hi, default_n_points). Ranges hand-tuned to
    # span the realistic UI range so the curve traces an interesting arc.
    PARETO_SWEEPS: dict[str, tuple[float, float, int]] = {
        "thickness_um":           (5.0,   500.0, 12),
        "cathode_loading_mg_cm2": (1.0,    50.0, 12),
        "w_sulfur":               (0.15,   0.80, 12),
        "voltage_v":              (1.2,    2.5, 10),
        "n_cathode_layers":       (1,      50,  10),
        "cathode_porosity":       (0.0,    0.30, 10),
        "anode_np_ratio":         (1.0,    3.0, 10),
    }

    # Map internal name -> display label (re-using the sensitivity-plot
    # display names so the user sees the same wording everywhere).
    PARETO_DISPLAY: dict[str, str] = {
        k: DEFAULT_SENSITIVITY_RANGES.get(k, (0, 0, k))[2] for k in PARETO_SWEEPS
    }

    with tab_pareto:
        col_left, col_right = st.columns([3, 1])
        with col_right:
            display_keys = list(PARETO_SWEEPS.keys())
            sweep_param = st.selectbox(
                "Sweep parameter",
                options=display_keys,
                index=0,
                format_func=lambda k: PARETO_DISPLAY[k],
            )
            lo_default, hi_default, n_default = PARETO_SWEEPS[sweep_param]
            n_points = st.slider(
                "Number of points",
                min_value=4, max_value=20, value=int(n_default),
            )
        lo_arr = np.linspace(lo_default, hi_default, n_points)
        with col_left:
            fig_p = plot_pareto(
                config, op_tuple, sweep_param, values=lo_arr,
                label=f"{PARETO_DISPLAY[sweep_param]}: "
                f"{lo_default:g} → {hi_default:g}",
            )
            st.pyplot(fig_p, clear_figure=True)
        st.caption(
            "**Reading the curve.** A *straight* line means the swept "
            "parameter scales gravimetric and volumetric Wh "
            "proportionally — push the knob, both improve (or both "
            "degrade) at a fixed ratio. A *bent* / curved line means "
            "the trade-off changes along the sweep — typically because "
            "different terms (active mass vs SE mass vs anode mass) "
            "saturate at different points. A *plateau* at one end means "
            "the parameter has run out of room (e.g. SE mass already "
            "negligible vs cathode at small thickness)."
        )

    with tab_compare:
        st.caption(
            "Each scenario is plotted at *its own* operating point so "
            "you can see real trade-offs (e.g. you save SE mass by "
            "going thinner, but only at the cost of less cathode). "
            "Pick the bar that lands highest on Wh/kg **and** Wh/L for "
            "the cell design that's actually winning."
        )

        t, w, l = op_tuple
        # Active-material swap (S -> Li2S) is paired with the canonical
        # "anodeless" anode design (Li2S supplies all the Li).
        cfg_li2s_anodeless = dataclasses.replace(
            config, cathode_active="Li2S", anode_type="anodeless",
        )
        # Trade-off scenarios. Each label is single-line ASCII to render
        # cleanly in any matplotlib font; values shown are deltas from
        # the current op so the *trade* is what the label captures.
        comparisons: list[tuple[str, CellConfig, tuple[float, float, float]]] = [
            ("Current S baseline",       config,              op_tuple),
            ("Li2S + anodeless",         cfg_li2s_anodeless,  op_tuple),
            ("-50% SE / -25% loading",   config, (t * 0.5, w,                    l * 0.75)),
            ("+50% SE / +50% loading",   config, (t * 1.5, w,                    l * 1.5)),
            ("+30% sulfur / -20% load",  config, (t,       min(w * 1.3, 0.80),   l * 0.8)),
            ("+20% SE / +50% loading",   config, (t * 1.2, w,                    l * 1.5)),
        ]
        fig_c = plot_comparison(comparisons)
        st.pyplot(fig_c, clear_figure=True)

    # Cell schematic anchored at the bottom of the page so the metrics
    # and plots stay above the fold; users who want to map the sidebar
    # knobs to physical layers expand it as a reference.
    st.write("---")
    with st.expander(
        "📐 Cell schematic — what do these parameters mean?",
        expanded=True,
    ):
        st.image(
            str(CELL_SCHEMATIC_PATH),
            caption=(
                "Internal structure of an ASSLSB pouch cell built from "
                "n layers of double-sided electrodes — 40 layers by "
                "default in this app (adjust 'Layer count' under "
                "'Cell level' in the sidebar). The three primary "
                "sliders map to: solid-state electrolyte separator "
                "thickness, sulfur weight fraction inside the sulfur "
                "cathode, and total cathode loading (mg/cm² per side). "
                "Cu and Al current collectors sit between adjacent "
                "Li-anode / S-cathode layers; the aluminized pouch wraps "
                "the whole stack. Source: Cho et al., Supplementary "
                "Figure 1."
            ),
            use_container_width=True,
        )


if __name__ == "__main__":
    main()
