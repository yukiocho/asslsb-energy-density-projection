# CLAUDE.md

Project memory for Claude Code. Read this first every session.

## Where this lives

`~/dev/asslsb-energy-density-projection`. Originally scaffolded under
`~/My Drive/Stanford:SLAC Data backup/Homemade BatPac/` but moved out of
Google Drive to a colon-free path because Python's `venv` refuses paths
containing `:` and Drive sync conflicts with active development. GitHub
syncs the repo across devices now (remote: `yukiocho/asslsb-energy-density-projection`).

## Live demo

https://solid-lithium-sulfur-energydensity.streamlit.app — Streamlit
Community Cloud deploy of `app/streamlit_app.py`, set to **Private**
during the paper embargo (only invited GitHub viewers can load it).
Built from `main`, Python 3.12 in the Cloud's Advanced settings (the
matplotlib `<3.10` pin doesn't have wheels for Python 3.13/3.14, so we
explicitly pin the runtime). Deployed via PR #8.

## What this project is

A small scientific Python tool that projects the cell-level gravimetric energy density (Wh/kg) of an all-solid-state lithium–sulfur (ASSLSB) battery as a function of three primary design knobs:

- catholyte (solid electrolyte separator) thickness, μm
- sulfur weight ratio in the composite cathode (0–1)
- total cathode loading, mg/cm²

Output is a heatmap with iso-energy contours (100…1000 Wh/kg in 100-step gradient). The tool ships as a Streamlit web app and will become a paper-tied public release.

## Current physics

Bookkeeping model — no electrochemistry beyond a fixed sulfur utilization (90% by default). After Phase 2, the model also exposes Wh/L (with cathode porosity), pack-level Wh/kg & Wh/L (cell-to-pack ratio), bipolar stacking, anodeless / Li-In-alloy variants, Li2S as cathode active, and a small library of solid electrolytes (sulfide / oxide / polymer / halide).

- Energy = V_nom × (Q_active,theory × utilization) × loading × sulfur_fraction × pouch_area × N_cathode
- Mass = composite cathode + anode (Li metal / anodeless / LiIn alloy) + solid electrolyte separator + (Cu+Al foils OR bipolar plate) + pouch
- Volume = Σ(component volumes), with cathode volume scaled by 1/(1−porosity)
- Pack metrics = cell metrics × cell_to_pack_ratio

Default cell: 40-layer stack, 10×5 cm pouch, 1.7 V, sulfide-electrolyte density (1.64 g/cm³), 50 μm catholyte → ~590 Wh/kg, ~809 Wh/L; pack-level (×0.75) ~443 Wh/kg, ~607 Wh/L. The refactored gravimetric path (`compute_energy_density`) reproduces `legacy/original_heatmap.py` to machine precision (0.0 absolute and relative diff across a 500×500 grid).

## Repository layout

```
.
├── CLAUDE.md                            # this file
├── LICENSE                              # MIT, © 2026 Yukio Cho
├── README.md                            # public-facing description
├── pyproject.toml                       # package metadata + deps (hatchling backend)
├── .gitignore
├── docs/
│   └── roadmap.md                       # 8-phase build plan
├── legacy/
│   └── original_heatmap.py              # single-file regression reference — DO NOT MODIFY
├── src/
│   └── asslsb_energy/
│       ├── __init__.py                  # exports CellConfig, CathodeComposition, CellMetrics,
│       │                                #   Electrolyte, ELECTROLYTE_LIBRARY, compute_*
│       ├── constants.py                 # default physical constants
│       ├── config.py                    # CellConfig (frozen) — all Phase 2 knobs
│       ├── composition.py               # CathodeComposition + composite_solid_density helper
│       ├── electrolyte.py               # Electrolyte + 4-material library (Phase 2.2)
│       ├── model.py                     # compute_energy_density / compute_cell_metrics / compute_volumetric_*
│       └── plot.py                      # plot_heatmap, find_isocontour_points
├── examples/
│   ├── default_heatmap.py               # legacy figure
│   ├── composition_demo.py              # explicit-composition single-point comparison
│   ├── electrolyte_comparison.py        # Phase 2.2 demo
│   ├── anodeless_demo.py                # Phase 2.3 demo
│   └── bipolar_demo.py                  # Phase 2.5 demo
├── app/
│   ├── streamlit_app.py                 # Phase 5 — surfaces every Phase 2 knob
│   └── assets/
│       └── cell_schematic.png           # Cropped from companion-paper Fig S1
│                                        # (40-layer ASSLSB pouch cutaway).
│                                        # Paper-tied; if Fig S1 is revised in
│                                        # the manuscript, refresh this file too.
├── tests/                               # 65 tests across composition/model/electrolyte/anode/active/
│   │                                    #   bipolar/porosity/volumetric/pack
│   └── ...
└── .venv/                               # local virtualenv (gitignored — recreate with `python -m venv .venv`)
```

## Local dev workflow

```bash
cd ~/dev/asslsb-energy-density-projection
source .venv/bin/activate              # one-time per shell
python examples/default_heatmap.py     # reproduce the legacy figure
```

Re-create the venv from scratch with:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Hard rules

- **Never modify `legacy/original_heatmap.py`.** It's the regression reference. The version in this repo only restored paste artifacts (markdown links and newline-broken hex codes); otherwise it's verbatim notebook code. Future model refactors must reproduce its output.
- **One feature per branch and PR**, even solo. Phase 0 is the only commit allowed directly on `main`.
- **Tests required** for any new function in `model.py`. Pin numerical output to within 0.1% of a known reference.
- **Pure functions** in `model.py` — no globals, no matplotlib imports. Plotting code lives only in `plot.py`.
- **Type hints** on all public functions. Python 3.10+.

## Known constraints

- `matplotlib<3.10` pin in `pyproject.toml` — required because the legacy script uses `ContourSet.collections`, removed in 3.10. The package itself uses the modern `allsegs` API and would run on newer matplotlib; relax the pin once the legacy regression target is replaced by automated tests (Phase 3+).

## Roadmap and phase tracking

Full plan: `docs/roadmap.md`. Yukio prefers to walk one phase at a time and stop — do not skip ahead unless asked.

- [x] Phase 0 — Bootstrap (2026-04-24)
- [x] Phase 1 — Refactor into a package (2026-04-24)
- [x] Phase 2 — Expand the physics (2026-04-26)
  - [x] 2.1 Composite cathode breakdown (CathodeComposition dataclass) — 2026-04-26
  - [x] 2.2 Solid electrolyte material library — 2026-04-26
  - [x] 2.3 Anode architecture toggle (li_metal / anodeless / li_in_alloy) — 2026-04-26
  - [x] 2.4 Active material toggle (S vs Li2S) — 2026-04-26
  - [x] 2.5 Bipolar stacking option — 2026-04-26
  - [x] 2.6 Cathode porosity — 2026-04-26
  - [x] 2.7 Volumetric energy density (Wh/L) — 2026-04-26
  - [x] 2.8 Pack-level estimate (cell-to-pack ratio) — 2026-04-26
- [ ] Phase 3 — Tests and CI
- [ ] Phase 4 — Additional outputs
- [ ] Phase 5 — Streamlit app  *(5.1 minimal app done; 5.2 surfaces all Phase 2 controls)*
- [ ] Phase 6 — AI chat layer (optional)
- [ ] Phase 7 — Pre-submission polish
- [ ] Phase 8 — Public release
