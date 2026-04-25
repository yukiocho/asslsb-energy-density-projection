# CLAUDE.md

Project memory for Claude Code. Read this first every session.

## What this project is

A small scientific Python tool that projects the cell-level gravimetric energy density (Wh/kg) of an all-solid-state lithium–sulfur (ASSLSB) battery as a function of three primary design knobs:

- catholyte (solid electrolyte separator) thickness, μm
- sulfur weight ratio in the composite cathode (0–1)
- total cathode loading, mg/cm²

Output is a heatmap with iso-energy contours (300 / 400 / 500 Wh/kg). The tool will grow into a Streamlit web app and a paper-tied public release.

## Current physics (legacy script)

`legacy/original_heatmap.py` is the source of truth for current physics. Bookkeeping model — no electrochemistry beyond a fixed sulfur utilization (90%):

- Energy = V_nom × Q_S,theory × utilization × loading × pouch_area × N_cathode
- Mass = composite cathode + Li-metal anode (N:P = 1.5) + solid electrolyte separator + Cu current collectors + Al current collectors + pouch

Default cell: 40-layer stack, 10×5 cm pouch, 1.7 V, sulfide-electrolyte density (1.64 g/cm³), 50 μm catholyte.

## Repository layout

```
.
├── CLAUDE.md                     # this file
├── LICENSE                       # MIT, © 2026 Yukio Cho
├── README.md                     # public-facing description
├── .gitignore
├── docs/
│   └── roadmap.md                # 8-phase build plan
└── legacy/
    └── original_heatmap.py       # single-file regression reference — DO NOT MODIFY
```

Phase 1 will add `src/asslsb_energy/` (package), `tests/`, `examples/`, and `pyproject.toml`.

## Hard rules

- **Never modify `legacy/original_heatmap.py`.** It's the regression reference. The cleaned-up version in this repo restored paste artifacts (markdown links and newline-broken hex codes) but otherwise preserved the original notebook code verbatim. Future model refactors must reproduce this script's output.
- **One feature per branch and PR**, even solo. Phase 0 is the only commit allowed directly on `main`.
- **Tests required** for any new function in `model.py` (added in Phase 1+). Pin numerical output to within 0.1% of a known reference.
- **Pure functions** in `model.py` — no globals, no matplotlib imports. Plotting code lives only in `plot.py`.
- **Type hints** on all public functions. Python 3.10+.

## Roadmap and phase tracking

Full plan: `docs/roadmap.md`. Yukio prefers to walk one phase at a time and stop — do not skip ahead unless asked.

- [x] Phase 0 — Bootstrap (2026-04-24)
- [ ] Phase 1 — Refactor into a package
- [ ] Phase 2 — Expand the physics
- [ ] Phase 3 — Tests and CI
- [ ] Phase 4 — Additional outputs
- [ ] Phase 5 — Streamlit app
- [ ] Phase 6 — AI chat layer (optional)
- [ ] Phase 7 — Pre-submission polish
- [ ] Phase 8 — Public release

## Outstanding manual steps from Phase 0

- Create the **private** GitHub repo (UI step). Suggested name: `asslsb-energy-density-projection`. Do not initialize with a README from the GitHub UI.
- Add the remote and push:
  ```
  git remote add origin <your-repo-url>
  git push -u origin main
  ```
