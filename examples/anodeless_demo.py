"""Compare cell-level Wh/kg across the three anode architectures.

Anode-less is the lightest (no pre-deposited Li); Li-In alloy is the
heaviest (>16× extra mass per gram of Li-equivalent capacity).
"""
from __future__ import annotations

from asslsb_energy import CellConfig, compute_energy_density


def main() -> None:
    thickness_um = 50.0
    sulfur_ratio = 0.45
    loading_mg_cm2 = 20.0

    print(f"Operating point: {thickness_um:.0f} μm SE, "
          f"{sulfur_ratio*100:.0f}% S, {loading_mg_cm2:.0f} mg/cm²\n")
    print(f"{'anode_type':16s}  {'Wh/kg':>6s}")
    print("-" * 28)
    for anode_type in ("anodeless", "li_metal", "li_in_alloy"):
        cfg = CellConfig(anode_type=anode_type)
        e = compute_energy_density(thickness_um, sulfur_ratio, loading_mg_cm2, cfg)
        print(f"{anode_type:16s}  {e:6.1f}")


if __name__ == "__main__":
    main()
