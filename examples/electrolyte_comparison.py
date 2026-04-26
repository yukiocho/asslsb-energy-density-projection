"""Compare cell-level Wh/kg across the four electrolyte families in the library.

Holds the cathode design fixed (45% S, 20 mg/cm², 50 μm separator) and
swaps the solid electrolyte material. Heavier electrolytes (oxide, halide)
penalize Wh/kg relative to sulfide and polymer.
"""
from __future__ import annotations

from asslsb_energy import CellConfig, ELECTROLYTE_LIBRARY, compute_energy_density


def main() -> None:
    thickness_um = 50.0
    sulfur_ratio = 0.45
    loading_mg_cm2 = 20.0

    print(f"Operating point: {thickness_um:.0f} μm SE, "
          f"{sulfur_ratio*100:.0f}% S, {loading_mg_cm2:.0f} mg/cm²\n")
    print(f"{'electrolyte':32s}  {'family':9s}  {'ρ (g/cm³)':>9s}  {'Wh/kg':>6s}")
    print("-" * 70)
    for name, electrolyte in ELECTROLYTE_LIBRARY.items():
        cfg = CellConfig(electrolyte=electrolyte)
        e = compute_energy_density(thickness_um, sulfur_ratio, loading_mg_cm2, cfg)
        print(f"{name:32s}  {electrolyte.family:9s}  "
              f"{electrolyte.density_g_cm3:9.2f}  {e:6.1f}")


if __name__ == "__main__":
    main()
