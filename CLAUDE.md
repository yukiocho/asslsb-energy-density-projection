# CLAUDE.md

Project memory for Claude Code. Read this first every session.

## Where this lives

`~/dev/asslsb-energy-density-projection`. Originally scaffolded under
`~/My Drive/Stanford:SLAC Data backup/Homemade BatPac/` but moved out of
Google Drive to a colon-free path because Python's `venv` refuses paths
containing `:` and Drive sync conflicts with active development. GitHub
syncs the repo across devices now (remote: `yukiocho/asslsb-energy-density-projection`).

## What this project is

A small scientific Python tool that projects the cell-level gravimetric energy density (Wh/kg) of an all-solid-state lithium–sulfur (ASSLSB) battery as a function of three primary design knobs:

- catholyte (solid electrolyte separator) thickness, μm
- sulfur weight ratio in the composite cathode (0–1)
- total cathode loading, mg/cm²

Output is a heatmap with iso-energy contours (300 / 400 / 500 Wh/kg). The tool will grow into a Streamlit web app and a paper-tied public release.

## Current physics

Bookkeeping model — no electrochemistry beyond a fixed sulfur utilization (90% by default):

- Energy = V_nom × (Q_S,theory × utilization) × loading × sulfur_fraction × pouch_area × N_cathode
- Mass = composite cathode + Li-metal anode (N:P = 1.5) + solid electrolyte separator + Cu current collectors + Al current collectors + pouch

Default cell: 40-layer stack, 10×5 cm pouch, 1.7 V, sulfide-electrolyte density (1.64 g/cm³), 50 μm catholyte. The refactored model (`compute_energy_density`) reproduces `legacy/original_heatmap.py` to machine precision (0.0 absolute and relative diff across a 500×500 grid).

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
│       ├── __init__.py                  # exports CellConfig, CathodeComposition, compute_energy_density
│       ├── constants.py                 # default physical constants
│       ├── config.py                    # CellConfig dataclass (frozen)
│       ├── composition.py               # CathodeComposition dataclass (frozen, validates sum-to-1)
│       ├── model.py                     # compute_energy_density() — pure function
│       └── plot.py                      # plot_heatmap, find_isocontour_points
├── examples/
│   ├── default_heatmap.py               # reproduces the legacy figure (uses bare-float backward compat)
│   └── composition_demo.py              # explicit-composition example (single-point Wh/kg comparison)
├── app/
│   └── streamlit_app.py                 # minimal interactive web tool — `streamlit run app/streamlit_app.py`
├── tests/                               # populated in Phase 2.1+
│   ├── test_composition.py
│   └── test_model.py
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
- [ ] Phase 2 — Expand the physics  *(in progress, walked one bullet at a time)*
  - [x] 2.1 Composite cathode breakdown (CathodeComposition dataclass) — 2026-04-26
  - [ ] 2.2 Solid electrolyte material library
  - [ ] 2.3 Anode architecture toggle (li_metal / anodeless / li_in_alloy)
  - [ ] 2.4 Active material toggle (S vs Li2S)
  - [ ] 2.5 Bipolar stacking option
  - [ ] 2.6 Cathode porosity
  - [ ] 2.7 Volumetric energy density (Wh/L)
  - [ ] 2.8 Pack-level estimate
- [ ] Phase 3 — Tests and CI
- [ ] Phase 4 — Additional outputs
- [ ] Phase 5 — Streamlit app  *(5.1 minimal shell jumped early — 2026-04-26 — to give Yukio a live feedback loop while finishing Phase 2.x)*
  - [x] 5.1 Minimal shell: 3 sliders + heatmap with operating-point star — 2026-04-26
- [ ] Phase 6 — AI chat layer (optional)
- [ ] Phase 7 — Pre-submission polish
- [ ] Phase 8 — Public release
