"""Compare standard vs bipolar stacking at a fixed cathode design point."""
from __future__ import annotations

from asslsb_energy import CellConfig, compute_energy_density


def main() -> None:
    thickness_um = 50.0
    sulfur_ratio = 0.45
    loading_mg_cm2 = 20.0

    print(f"Operating point: {thickness_um:.0f} μm SE, "
          f"{sulfur_ratio*100:.0f}% S, {loading_mg_cm2:.0f} mg/cm²\n")

    cases = [
        ("standard (Cu + Al)", CellConfig(bipolar=False)),
        ("bipolar (Al, 10 μm)", CellConfig(bipolar=True)),
        ("bipolar (stainless, 30 μm)",
         CellConfig(bipolar=True,
                    bipolar_density_g_cm3=7.85,
                    bipolar_thickness_cm=3e-3)),
        ("bipolar + anodeless + Li2S",
         CellConfig(bipolar=True, anode_type="anodeless", cathode_active="Li2S")),
    ]
    print(f"{'config':35s}  {'Wh/kg':>6s}")
    print("-" * 47)
    for label, cfg in cases:
        e = compute_energy_density(thickness_um, sulfur_ratio, loading_mg_cm2, cfg)
        print(f"{label:35s}  {e:6.1f}")


if __name__ == "__main__":
    main()
