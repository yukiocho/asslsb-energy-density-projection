"""Reproduce the legacy heatmap from the refactored package.

Running this script should produce a plot indistinguishable from
``legacy/original_heatmap.py`` (other than the matplotlib font fallback,
which depends on whether Arial is installed locally).
"""
from __future__ import annotations

import numpy as np
import matplotlib.pyplot as plt

from asslsb_energy import CellConfig, compute_energy_density
from asslsb_energy.plot import find_isocontour_points, plot_heatmap


def main() -> None:
    config = CellConfig()  # defaults match the legacy script

    # Grid identical to the legacy script
    p_vals = np.linspace(0.15, 0.8, 500) * 100  # sulfur ratio, %
    x_vals = np.linspace(0, 40, 500)             # cathode loading, mg/cm^2
    X, P = np.meshgrid(x_vals, p_vals)

    Z = compute_energy_density(
        thickness_um=50.0,
        sulfur_ratio=P / 100.0,
        cathode_loading_mg_cm2=X,
        config=config,
    )

    fig = plot_heatmap(Z, X, P, config)
    ax = fig.axes[0]

    # Star markers at 500 Wh/kg crossings (sulfur = 60, 45, 33%)
    points = find_isocontour_points(Z, X, P, level=500, y_targets=[60, 45, 33])
    if points:
        xs, ys = zip(*points)
        ax.plot(xs, ys, marker="*", color="white", linestyle="None", markersize=6)
        for x, y in points:
            print(f"Sulfur ratio = {y:.0f}%, Total cathode loading = {x:.2f} mg/cm²")
    else:
        print("Could not find contour segment covering all requested sulfur ratios.")

    fig.savefig("energy_density_plot.png", dpi=600)
    plt.show()


if __name__ == "__main__":
    main()
