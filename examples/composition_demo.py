"""Compare cell-level Wh/kg for a few realistic cathode compositions.

Demonstrates the explicit ``CathodeComposition`` API. For sweep-style
heatmaps where ``w_sulfur`` varies across a grid, see
``examples/default_heatmap.py`` (which uses the bare-float backward-compat
form).
"""
from __future__ import annotations

from asslsb_energy import CathodeComposition, CellConfig, compute_energy_density


def main() -> None:
    cfg = CellConfig()

    # Operating point: 50 um catholyte, 20 mg/cm^2 cathode loading
    thickness_um = 50.0
    loading_mg_cm2 = 20.0

    cases: list[tuple[str, CathodeComposition]] = [
        ("conservative (60% S)",
            CathodeComposition(
                w_sulfur=0.60, w_carbon=0.15, w_binder=0.05, w_catholyte=0.20)),
        ("aggressive (75% S, less catholyte)",
            CathodeComposition(
                w_sulfur=0.75, w_carbon=0.10, w_binder=0.05, w_catholyte=0.10)),
        ("low binder (70% S)",
            CathodeComposition(
                w_sulfur=0.70, w_carbon=0.12, w_binder=0.03, w_catholyte=0.15)),
        ("legacy-style 60% S via from_sulfur_ratio",
            CathodeComposition.from_sulfur_ratio(0.60)),
    ]

    print(f"Cell: {cfg.n_cathode_layers}-layer stack, "
          f"{cfg.pouch_length_cm} x {cfg.pouch_width_cm} cm pouch, "
          f"{thickness_um:.0f} um catholyte, "
          f"{loading_mg_cm2:.0f} mg/cm^2 loading\n")

    print(f"{'composition':45s}  Wh/kg")
    print("-" * 60)
    for label, comp in cases:
        wh_per_kg = compute_energy_density(thickness_um, comp, loading_mg_cm2, cfg)
        print(f"{label:45s}  {wh_per_kg:6.1f}")


if __name__ == "__main__":
    main()
