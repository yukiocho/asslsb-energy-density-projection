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
├── LICENSE                              # PolyForm Noncommercial 1.0.0, © 2026 Yukio Cho
├── README.md                            # public-facing description
├── pyproject.toml                       # package metadata + deps (hatchling backend)
├── requirements.txt                     # Streamlit Cloud install hint
├── .gitignore
├── .github/
│   └── workflows/
│       └── ci.yml                       # pytest on push/PR, Py 3.10/3.11/3.12
├── .streamlit/
│   └── config.toml                      # Streamlit Cloud theme / server settings
├── .devcontainer/
│   └── devcontainer.json                # VS Code dev-container config
├── docs/
│   ├── roadmap.md                       # 8-phase build plan
│   └── mcp.md                           # Setup guide for Claude Desktop / Cursor /
│                                        #   Zed against the MCP server (Phase 6)
├── legacy/
│   └── original_heatmap.py              # single-file regression reference — DO NOT MODIFY
├── src/
│   └── asslsb_energy/
│       ├── __init__.py                  # exports CellConfig, CathodeComposition, CellMetrics,
│       │                                #   Electrolyte, ELECTROLYTE_LIBRARY, MassBreakdown,
│       │                                #   VolumeBreakdown, compute_*, load/save_cellconfig,
│       │                                #   tools (Phase 6 LLM-wrappers module)
│       ├── constants.py                 # default physical constants
│       ├── config.py                    # CellConfig (frozen) — all Phase 2 knobs
│       ├── composition.py               # CathodeComposition + composite_solid_density helper
│       ├── electrolyte.py               # Electrolyte + 4-material library (Phase 2.2)
│       ├── model.py                     # compute_energy_density / compute_cell_metrics / compute_volumetric_*
│       ├── plot.py                      # plot_heatmap + Phase 4 plots (mass/volume breakdowns,
│       │                                #   sensitivity tornado, comparison, Pareto)
│       ├── io.py                        # CellConfig <-> YAML round-trip + CSV grid dump (Phase 4)
│       ├── tools.py                     # strict-typed LLM-callable wrappers (Phase 6)
│       └── mcp_server.py                # MCP stdio server registering tools.py (Phase 6)
├── examples/
│   ├── default_heatmap.py               # legacy figure
│   ├── composition_demo.py              # explicit-composition single-point comparison
│   ├── electrolyte_comparison.py        # Phase 2.2 demo
│   ├── anodeless_demo.py                # Phase 2.3 demo
│   └── bipolar_demo.py                  # Phase 2.5 demo
├── app/
│   ├── streamlit_app.py                 # Phase 5 — surfaces every Phase 2 knob;
│   │                                    #   cell schematic anchored at bottom of page
│   └── assets/
│       └── cell_schematic.png           # Cropped from companion-paper Fig S1.
│                                        # ASSLSB pouch cutaway labelled "n layers"
│                                        # so the image generalises to any stack
│                                        # count (app default: 40). Paper-tied;
│                                        # refresh whenever Fig S1 is revised.
├── tests/                               # 175 tests across 16 modules covering composition/
│   │                                    #   model/electrolyte/anode/active/bipolar/porosity/
│   │                                    #   volumetric/pack/breakdown/separator-binder/io/tools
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

## Release checklist (Phase 8 — publication day)

Operational checklist for the publication-day public release. Run through these in order. Anything that needs a value filled in once the paper is out is tagged `<PUBLICATION-TODO>` in the source — grep for it from repo root to find every placeholder.

```bash
grep -rn "PUBLICATION-TODO" --exclude-dir=.git --exclude-dir=.venv .
```

### Prerequisites (Phase 7 — done before submission)

- [ ] Tech-transfer meeting with **Stanford OTL** or **SLAC TTO** completed; green-light dates recorded below.
- [ ] `docs/physics.md` written — every equation cites its literature source.
- [ ] `README.md` polished: scientific motivation, Python API quickstart, "How to cite" placeholder, screenshots.
- [ ] `CITATION.cff` exists at repo root (DOI fields blank — get filled at publication).
- [ ] `.github/workflows/release.yml` exists (dormant; fires only on `v*` tag push).
- [ ] Every `<PUBLICATION-TODO>` placeholder verified — re-run the grep above.

### Pre-meeting questions for tech-transfer

Bring the latest provisional patent text, the repo URL, and these questions:

- Is the provisional patent already filed? If so, when?
- Any reason to delay the **PyPI release** (e.g. wait until non-provisional)?
- Does flipping the **GitHub repo to public** create disclosure risk?
- Is **MCP-registry submission** OK (registries are PyPI-equivalent indexes for LLM tools)?
- Can the **Streamlit app** go to "Public and searchable" on paper publication date?
- Any export-control considerations? (Civilian energy storage, but worth confirming.)
- Stanford OTL: file the invention-disclosure form before or after publication?

Record their answers under "Tech-transfer green-light dates" below.

### Tech-transfer green-light dates

Fill in after the meeting:

- PyPI release: `<PUBLICATION-TODO: date>`
- GitHub-public flip: `<PUBLICATION-TODO: date>`
- MCP-registry submission: `<PUBLICATION-TODO: date>`
- Streamlit "Public and searchable": `<PUBLICATION-TODO: date>`
- Stanford OTL invention disclosure status: `<PUBLICATION-TODO: filed YYYY-MM-DD / pending / not required>`

### Button-press order at publication

1. **Flip the GitHub repo to Public.** Settings → General → Danger Zone → Change visibility.
2. **Enable Zenodo integration.** Settings → Integrations → Zenodo → toggle on for this repo.
3. **Bump `version` in `pyproject.toml`** to `1.0.0`. Commit directly on `main` (this and Phase 0 are the only exceptions to the one-PR-per-feature rule).
4. **Tag and release.** `git tag -a v1.0.0 -m "Paper release" && git push --tags`, then create a GitHub Release from the tag — mints the Zenodo DOI.
5. **First-time PyPI setup** (only on first ever release):
   - Register `asslsb-energy` on https://pypi.org (free).
   - Add `PYPI_API_TOKEN` to repo Settings → Secrets and variables → Actions.
6. **Verify auto-upload.** The `v1.0.0` push fires `.github/workflows/release.yml`, which builds and uploads to PyPI. Watch the Actions tab.
7. **Smoke-test pip install.** In a clean venv: `pip install asslsb-energy && python -c "import asslsb_energy; print(asslsb_energy.__version__)"` — must print `1.0.0`.
8. **MCP registries.** Submit to:
   - Anthropic's MCP registry: https://github.com/modelcontextprotocol/servers
   - smithery.ai
   - mcp.so
9. **Fill in every `<PUBLICATION-TODO>` placeholder.** Run the grep above; at minimum:
   - `CITATION.cff` — Zenodo DOI, paper DOI/citation block.
   - `README.md` — replace embargo "Live demo" wording with the public URL; fill in "How to cite"; add Zenodo DOI badge.
   - `app/streamlit_app.py` — drop any in-app embargo banner.
10. **Streamlit Cloud.** On share.streamlit.io, flip the app from "Only specific people" to "Public and searchable".
11. **Announce.** X / Bluesky / LinkedIn with live demo URL, one heatmap screenshot, paper DOI. Tag major battery-research accounts. Post to `r/batteries`, `r/MaterialScience`, `r/SolidState`.

### Post-release sanity check

- [ ] `pip install asslsb-energy` works in a clean venv.
- [ ] Streamlit URL loads without an auth gate.
- [ ] Claude Desktop connects to the MCP server via `pip install asslsb-energy[mcp]` + the 3-line config from `docs/mcp.md`.
- [ ] Zenodo DOI resolves to the v1.0.0 release page.
- [ ] No `<PUBLICATION-TODO>` markers remain — re-run the grep.

### Deferred Phase-7 work (optional, may slip past submission)

- `examples/reproduce_paper_figures.py` — regenerates every paper figure from the model. Deferred until the final paper figure list is locked.
- Click/typer CLI (`asslsb-energy compute …` / `asslsb-energy reproduce <figure>`). Nice-to-have for paper-supplement reproducibility; ~½ day if added.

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
- [x] Phase 3 — Tests and CI (2026-05-01)
- [x] Phase 4 — Additional outputs (2026-05-01)
- [x] Phase 5 — Streamlit app (2026-05-01; cell-schematic figure added 2026-05-05)
- [x] Phase 6 — MCP server (2026-05-05)  *(replaces the original "AI chat in app" plan)*
- [ ] Phase 7 — Pre-submission polish *(next)*
- [ ] Phase 8 — Public release *(awaits paper acceptance)*
