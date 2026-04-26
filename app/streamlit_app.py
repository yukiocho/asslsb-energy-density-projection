"""Minimal Streamlit shell over compute_energy_density.

Run locally:
    streamlit run app/streamlit_app.py

Three sliders (catholyte thickness, sulfur weight ratio, cathode loading)
drive a single-cell Wh/kg readout and a heatmap with a star marker at the
operating point. Heatmap math is cached on (thickness, config) so the
slider for the operating-point sulfur/loading is interactive.
"""
from __future__ import annotations

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.cm as cm
from matplotlib.colors import to_hex
import streamlit as st

from asslsb_energy import CellConfig, compute_energy_density
from asslsb_energy.plot import plot_heatmap


GRID_RES = 250  # 250x250 = ~10x faster than the legacy 500x500 and visually identical

# 100, 200, ..., 1000 Wh/kg with a sequential blue gradient. Skipping the
# very pale end of `Blues` keeps every line visible against the red fill.
APP_CONTOUR_LEVELS = tuple(range(100, 1001, 100))
APP_CONTOUR_COLORS = [to_hex(cm.Blues(v)) for v in np.linspace(0.30, 1.0, len(APP_CONTOUR_LEVELS))]


@st.cache_data(show_spinner=False)
def _compute_grid(thickness_um: float, config: CellConfig):
    p_vals = np.linspace(0.15, 0.80, GRID_RES) * 100  # sulfur ratio, %
    x_vals = np.linspace(0.0, 40.0, GRID_RES)         # loading, mg/cm^2
    X, P = np.meshgrid(x_vals, p_vals)
    Z = compute_energy_density(
        thickness_um=thickness_um,
        composition=P / 100.0,
        cathode_loading_mg_cm2=X,
        config=config,
    )
    return X, P, Z


def main() -> None:
    st.set_page_config(
        page_title="ASSLSB energy-density projection",
        page_icon=None,
        layout="wide",
    )
    st.title("ASSLSB cell-level energy-density projection")
    st.caption(
        "Bookkeeping model for an all-solid-state Li–S pouch stack. "
        "Slide the three primary design knobs and see Wh/kg update live."
    )

    with st.sidebar:
        st.header("Operating point")
        thickness_um = st.slider(
            "Electrolyte thickness (μm)",
            min_value=10.0, max_value=200.0, value=50.0, step=1.0,
        )
        sulfur_pct = st.slider(
            "Sulfur weight ratio (%)",
            min_value=15.0, max_value=80.0, value=45.0, step=0.5,
        )
        loading = st.slider(
            "Total cathode loading (mg/cm²)",
            min_value=1.0, max_value=40.0, value=20.0, step=0.5,
        )

        with st.expander("Cell configuration", expanded=False):
            voltage = st.number_input(
                "Nominal voltage (V)", min_value=0.5, max_value=4.5,
                value=1.7, step=0.1,
            )
            n_layers = st.number_input(
                "Layer count", min_value=1, max_value=200,
                value=40, step=1,
            )
            utilization = st.slider(
                "Sulfur utilization", min_value=0.1, max_value=1.0,
                value=0.9, step=0.05,
            )
            se_density = st.number_input(
                "Solid electrolyte density (g/cm³)",
                min_value=1.0, max_value=6.0, value=1.64, step=0.01,
            )

    config = CellConfig(
        voltage_v=float(voltage),
        n_cathode_layers=int(n_layers),
        sulfur_utilization=float(utilization),
        electrolyte_density_g_cm3=float(se_density),
    )

    op_wh_per_kg = float(compute_energy_density(
        thickness_um=thickness_um,
        composition=sulfur_pct / 100.0,
        cathode_loading_mg_cm2=loading,
        config=config,
    ))

    col_metric, col_plot = st.columns([1, 3])

    with col_metric:
        st.metric("Projected cell-level energy density", f"{op_wh_per_kg:.0f} Wh/kg")
        st.write(f"**Electrolyte:** {thickness_um:.0f} μm")
        st.write(f"**Sulfur ratio:** {sulfur_pct:.1f} %")
        st.write(f"**Cathode loading:** {loading:.1f} mg/cm²")
        st.write(f"**Stack:** {config.n_cathode_layers}-layer, "
                 f"{config.pouch_length_cm:.0f}×{config.pouch_width_cm:.0f} cm pouch")

    with col_plot:
        X, P, Z = _compute_grid(thickness_um, config)
        fig, ax = plt.subplots(figsize=(7.5, 6.0))
        plot_heatmap(
            Z, X, P, config, ax=ax,
            levels=APP_CONTOUR_LEVELS,
            level_colors=APP_CONTOUR_COLORS,
            label_positions=None,  # auto-place labels for the 10-line gradient
            annotation=f"Sulfur utilization = {config.sulfur_utilization * 100:.0f}%",
            label_fontsize=15,
            tick_fontsize=13,
            clabel_fontsize=11,
            annotation_fontsize=14,
        )
        ax.plot(loading, sulfur_pct, marker="*", color="#22c55e",
                markersize=20, markeredgecolor="white", markeredgewidth=1.4,
                linestyle="None")
        st.pyplot(fig, clear_figure=True)


if __name__ == "__main__":
    main()
