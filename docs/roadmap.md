# Li-S Solid-State Energy Density Tool — Build Roadmap

A step-by-step checklist for taking your single-file Python script to a published, paper-tied, AI-augmented web tool. Designed to be worked through in Claude Code in a private GitHub repo, with a public release timed to paper publication.

Total estimated effort: **3–6 weeks of part-time work**, depending on how much of the AI / inverse-design layer you build.

### Current status (2026-05)

| Phase | Status | Notes |
|---|---|---|
| 0 — Bootstrap | ✅ Done | |
| 1 — Package refactor | ✅ Done | |
| 2 — Expand physics | ✅ Done | All 8 sub-phases (electrolyte library, anode types, active-material toggle, bipolar, porosity, volumetric, pack, composite cathode + catholyte/separator binder split) shipped |
| 3 — Tests & CI | ✅ Done | 151+ tests, CI green on Py 3.10 / 3.11 / 3.12 |
| 4 — Additional outputs | ✅ Done | Mass/volume breakdowns, sensitivity, comparison, Pareto, YAML I/O all in `asslsb_energy.plot` and `asslsb_energy.io` |
| 5 — Streamlit app | ✅ Done | Live at `https://solid-lithium-sulfur-energydensity.streamlit.app`, "Only specific people" mode during paper embargo |
| 6 — MCP server | ✅ Done | Replaces the original "AI chat in app" plan; `tools.py` + `mcp_server.py` shipped, `pip install asslsb-energy[mcp]` extra, docs/mcp.md with Claude Desktop / Cursor / Zed setup |
| 7 — Pre-submission polish | ⏳ Next | Docs, citation, examples, **and tech-transfer consultation** |
| 8 — Publication-day release | ⏸️ Waiting on paper | |

**~3–6 days of work remaining** before the paper can ship with the public release coordinated.

---

## Phase 0 — Bootstrap (½ day)

**Goal:** A private GitHub repo with your current script committed, opened in Claude Code, ready to grow.

- [ ] Create a free GitHub account if you don't have one (use your academic email so you can later apply for GitHub Pro for free via GitHub Education).
- [ ] Create a new **private** repo. Suggested name: `lisb-energy` or `solid-state-lis-energy`. Do NOT initialize with a README from the GitHub UI — you'll add one locally.
- [ ] Install Claude Code following the official docs.
- [ ] Locally: `mkdir lisb-energy && cd lisb-energy && git init`.
- [ ] Drop your current single-file script in as `legacy/original_heatmap.py` so the original is preserved as a reference.
- [ ] Add a `.gitignore` (Python template — covers `__pycache__/`, `.venv/`, `*.png` build outputs, `.DS_Store`, etc.).
- [ ] Add a `LICENSE` file. Recommended: **MIT** (most permissive, encourages reuse) or **Apache-2.0** (adds patent grant). Put your name and the year.
- [ ] Add a placeholder `README.md` with just the project name and a one-line description. You'll grow this throughout.
- [ ] Add a `CLAUDE.md` at the repo root — this is what Claude Code reads on every session to understand your project. Include: what the tool does, the physics it models, key file locations as you build them, your coding preferences (e.g., "use type hints", "tests required for new model functions").
- [ ] First commit: `git add -A && git commit -m "Initial commit: legacy script and project scaffolding"`.
- [ ] Push: `git remote add origin <your-repo-url> && git push -u origin main`.

**Definition of done:** Repo exists privately on GitHub, contains the original script, and Claude Code opens cleanly with a useful `CLAUDE.md`.

---

## Phase 1 — Refactor into a proper package (2–4 days)

**Goal:** Same physics, but split into clean modules so everything downstream is easy.

- [ ] Create the package structure:
  ```
  src/lisb_energy/
    __init__.py
    constants.py      # default physical constants
    config.py         # CellConfig dataclass
    model.py          # compute_energy_density() — pure function
    plot.py           # heatmap and contour rendering
    cli.py            # command-line entry point (defer if rushed)
  tests/
  examples/
  ```
- [ ] Write a `pyproject.toml` declaring dependencies: `numpy`, `matplotlib`, `scipy`. Use `setuptools` or `hatchling` as the build backend.
- [ ] Set up a virtual environment: `python -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"`.
- [ ] Define `CellConfig` as a dataclass in `config.py` containing every constant currently at the top of your script (voltage, capacities, layer counts, geometry, densities, foil thicknesses).
- [ ] Refactor `compute_Z` into `compute_energy_density(thickness_um, sulfur_ratio, cathode_loading, config: CellConfig) -> float` in `model.py`. Pure function, no globals.
- [ ] Move all matplotlib code into `plot.py` as `plot_heatmap(Z, X, P, config, ax=None) -> Figure`.
- [ ] Move the contour-extraction logic into a helper `find_isocontour_points(Z, X, P, level, y_targets) -> list[tuple]`. This is genuinely reusable.
- [ ] Smoke test: write `examples/default_heatmap.py` that reproduces the original figure pixel-close. Diff visually against the legacy PNG to confirm no regression.
- [ ] Commit: "Refactor into package with separable model, plotting, and config."

**Definition of done:** `python examples/default_heatmap.py` produces the same plot as the original script. Importing `from lisb_energy import compute_energy_density, CellConfig` works.

---

## Phase 2 — Expand the physics for Li-S solid-state (3–7 days)

**Goal:** Cover the design space scientists actually want to explore.

- [ ] **Composite cathode breakdown.** Replace the single "sulfur weight ratio" with explicit weight fractions: `w_sulfur`, `w_carbon`, `w_binder`, `w_catholyte`. Validate they sum to 1.0. Keep a backward-compatible helper that accepts the old single-value form.
- [ ] **Solid electrolyte material library.** Add an `Electrolyte` dataclass with name, density, ionic conductivity (informational), and stability window. Pre-populate at least: Li₆PS₅Cl (sulfide), LLZO (oxide), PEO-LiTFSI (polymer), Li₃YCl₆ (halide). Make this the source of truth for `electrolyte_density` in `CellConfig`.
- [ ] **Anode architecture toggle.** Add `anode_type: Literal["li_metal", "anodeless", "li_in_alloy"]` to `CellConfig`. Adjust the anode-mass calculation accordingly (anode-less = effectively zero anode mass beyond the Cu foil; Li-In adds ~6.94×n_In).
- [ ] **Active material toggle.** Add `cathode_active: Literal["S", "Li2S"]` since Li₂S pairs naturally with anode-less. Adjust theoretical capacity (Li₂S = 1166 mAh/g) and density.
- [ ] **Bipolar stacking option.** Add `bipolar: bool` to `CellConfig`. When true, current collector accounting changes substantially (one shared bipolar plate per layer pair, no separate Cu/Al per cell). This is one of the biggest Wh/kg levers in SS Li-S.
- [ ] **Cathode porosity.** Add `cathode_porosity: float` (default ~0.1) and use it in the volume calculation for volumetric energy density.
- [ ] **Volumetric energy density (Wh/L).** Compute alongside Wh/kg. Free with the data you already have once you account for cathode/SE/anode/foil/pouch volumes.
- [ ] **Pack-level estimate.** Add a simple `cell_to_pack_ratio: float` (default 0.75) and expose `pack_energy_density_wh_kg`.
- [ ] Update `examples/` with one example per major option (composite-cathode example, anode-less example, bipolar example).
- [ ] Commit each feature as its own PR (even solo) so history reads cleanly.

**Definition of done:** A scientist can express any reasonable solid-state Li-S cell design in `CellConfig` and get gravimetric + volumetric + pack energy densities back.

---

## Phase 3 — Tests and CI (2–3 days)

**Goal:** You can refactor with confidence; future contributors can't silently break the physics.

- [ ] Add `pytest` and `pytest-cov` to dev dependencies in `pyproject.toml`.
- [ ] Write **regression tests** that pin the energy density for known configurations to within 0.1%. At minimum: the original baseline, an anode-less variant, a bipolar variant, an edge case at the contour boundary.
- [ ] Write **input validation tests**: negative thickness raises, sulfur fraction >1 raises, weight fractions that don't sum to 1.0 raise.
- [ ] Write a **unit conservation test**: pick a config, manually compute the mass breakdown by hand, assert each component matches.
- [ ] Add a **GitHub Actions workflow** at `.github/workflows/ci.yml` that runs pytest on push and PR for Python 3.10, 3.11, 3.12.
- [ ] Add a **status badge** to README once CI is green.
- [ ] Commit: "Add test suite and CI."

**Definition of done:** `pytest` passes locally; CI is green on GitHub; you'd notice a regression within seconds of introducing one.

---

## Phase 4 — Additional outputs (2–4 days)

**Goal:** Beyond the heatmap — the visualizations people will actually request.

- [ ] **Mass and volume breakdown plot** (`plot_mass_breakdown`, `plot_volume_breakdown`). Stacked bar or pie showing grams/cm³ of cathode AM, catholyte, separator SE, anode, Cu, Al, pouch.
- [ ] **Sensitivity / tornado plot** (`plot_sensitivity`). Vary each parameter ±20% from baseline, plot ranked impact on Wh/kg.
- [ ] **Comparison mode** (`plot_comparison`). Take a list of `(label, CellConfig)` and overlay heatmaps or tabulate side-by-side metrics.
- [ ] **Pareto sweep** (`plot_pareto`). E.g. energy density vs. catholyte fraction, with feasibility region shaded.
- [ ] **Export helpers** in `lisb_energy.io`: dump grid to CSV, save figure as PDF/PNG/SVG, render a one-page summary PDF (parameters + headline numbers + heatmap) — defer the PDF if rushed.
- [ ] **Config save/load**: `CellConfig.to_yaml()` / `CellConfig.from_yaml()`. Critical for reproducibility and for sharing setups in supplementary info.
- [ ] Commit: "Add sensitivity, comparison, breakdown plots and config I/O."

**Definition of done:** From any `CellConfig` you can produce: heatmap, mass breakdown, volume breakdown, sensitivity tornado. You can save a config to YAML and reload it identically.

---

## Phase 5 — Streamlit web app (3–5 days)

**Goal:** A scientist visits a URL, drags sliders, sees answers update live. Hosted privately during paper review.

- [ ] Add `streamlit` to an optional dependency group: `pip install -e ".[app]"`.
- [ ] Create `app/streamlit_app.py` with a layout roughly:
  - **Sidebar:** all the design knobs (thickness, sulfur ratio, loading, composite cathode breakdown, electrolyte material dropdown, anode type radio, bipolar checkbox, N:P ratio, etc.). Group with `st.expander` so it doesn't overwhelm.
  - **Main area, top:** the heatmap, regenerated on parameter change.
  - **Main area, middle:** key numbers — Wh/kg cell, Wh/L cell, Wh/kg pack, mass breakdown bar.
  - **Main area, bottom:** sensitivity tornado for the current config.
  - **Top buttons:** "Save config to YAML", "Load config from YAML", "Download figure as PDF".
- [ ] Use `@st.cache_data` for the expensive grid computation, keyed on the config.
- [ ] Test locally: `streamlit run app/streamlit_app.py`.
- [ ] Create a **Streamlit Community Cloud** account, link it to your private GitHub repo, deploy. You get a URL like `https://lisb-energy.streamlit.app`.
- [ ] Set the app to "private" or share-link-only during review.
- [ ] Add the URL to your `CLAUDE.md` and to a "Live demo" section of the README (which is still private).
- [ ] Commit: "Add Streamlit app and deployment config."

**Definition of done:** A co-author opens the URL on their laptop, drags sliders, and the heatmap and breakdown panels respond within 1–2 seconds. Configs round-trip through YAML cleanly.

---

## Phase 6 — MCP server (1.5–2 days)

**Goal:** Researchers using Claude Desktop, Cursor, ChatGPT (with MCP), Zed, or any MCP-aware LLM client can ask their assistant to query this tool in natural language.

**This replaces the original "AI chat layer in the app" plan.** After Phase 5 shipped, MCP (Model Context Protocol) became the cleaner architecture:

- The model exposes itself as **tools** to whichever LLM the user is already running, instead of embedding a chat UI inside Streamlit.
- Skipped Streamlit-side complexity: no BYOK key entry, no rate limiting, no LLM cost exposure, no tool-call loop UI. The user's own LLM client handles all of that.
- Local-stdio MCP means no server to host: the user installs your package, configures their LLM client to launch it as a subprocess, and the tool runs on their machine. **Zero ongoing cost, zero retained queries** (privacy by architecture).
- ChatGPT Apps + MCP, Claude Desktop, Cursor, Zed, Cline, Continue all support MCP — single integration reaches the whole ecosystem.

**Architecture:**

```
asslsb_energy/
├── tools.py            # NEW — strict-typed wrappers around model.py;
│                          single source of truth for "what an LLM can ask"
└── mcp_server.py       # NEW — exposes tools.py as an MCP stdio server
```

`tools.py` is also reusable: if you ever want an in-app chat panel later, it consumes the same `tools.py` rather than duplicating tool definitions.

### Tasks

- [ ] Add `mcp` (Anthropic's official Python SDK for MCP) to a new optional dependency group: `pip install -e ".[mcp]"`.
- [ ] Create `asslsb_energy/tools.py` with strict-typed, JSON-friendly wrappers:
  - `compute_energy_density(thickness_um, sulfur_weight_ratio, cathode_loading_mg_cm2, **config_overrides) -> dict` — returns Wh/kg, Wh/L, energy_wh, mass_breakdown, volume_breakdown, all JSON-serializable.
  - `find_configurations_for_target(target_wh_kg, constraints: dict | None = None) -> list[dict]` — inverse design via grid search or scipy.optimize. Returns ranked list of feasible configurations.
  - `describe_cellconfig(config_overrides: dict | None = None) -> dict` — returns the resolved `CellConfig` as JSON. Useful for "what assumptions does this tool make?".
  - `list_electrolyte_library() -> list[dict]` — exposes the 11-entry SE library so the LLM can pick a material by name.
- [ ] Create `asslsb_energy/mcp_server.py` that registers each `tools.py` function as an MCP tool with a clear, unit-bearing description. The LLM picks tools based on these descriptions, so they matter.
- [ ] Add an entry-point script in `pyproject.toml`:
  ```toml
  [project.scripts]
  asslsb-energy-mcp = "asslsb_energy.mcp_server:run"
  ```
  so users launch the server via `asslsb-energy-mcp` from terminal or a config-file `command` field.
- [ ] Test with adversarial prompts via MCP Inspector or a real Claude Desktop session:
  - "What's the energy density at thickness = −50 μm?" — should validate and return `ValueError`-style structured error.
  - "Make it 10000 Wh/kg" — `find_configurations_for_target` should return an empty list and explain infeasibility.
  - "What about Na-S?" — out of scope; `describe_cellconfig` should surface the assumption that the model is Li-S only.
- [ ] Add a small banner near the title of the Streamlit app pointing power users at MCP:
  > 💡 *Want natural-language queries? This tool also ships as an MCP server — connect it to Claude Desktop / Cursor / ChatGPT (with MCP) and ask in plain English. See [docs/mcp.md](mcp.md).*
- [ ] Write `docs/mcp.md` with copy-paste setup instructions for:
  - Claude Desktop (edit `~/Library/Application Support/Claude/claude_desktop_config.json`)
  - Cursor / Zed / Cline / Continue
  - ChatGPT Apps with MCP (when generally available)
- [ ] Add a "Privacy" subsection to `README.md` and `docs/mcp.md` making the local-stdio data flow explicit: "Your queries never leave your machine; the package contains zero telemetry."
- [ ] Commit: "Add MCP server for AI-assistant integration."

### Definition of done

A user with Claude Desktop installed, after running `pip install asslsb-energy[mcp]` and adding a 3-line MCP-server entry to their Claude Desktop config, can ask Claude *"show me a 500 Wh/kg configuration at 60% sulfur"* and get back exact numbers from the tool — **no hallucinated math**, every number unit-cited. Adversarial inputs are gracefully refused.

**Note on IP:** the MCP server itself is just Python code in the repo — building it during embargo doesn't disclose anything (the repo is private). Distribution via PyPI + MCP-registry submission happens at Phase 8 publication day, after tech-transfer green-lights it.

---

## Phase 7 — Pre-submission polish (2–3 days)

**Goal:** Repo and app are presentable to reviewers, *and* tech transfer has explicitly cleared the planned Phase-8 public-release events.

### Already done (post-Phase-5)

- ✅ Streamlit app deployed and private during embargo
- ✅ Live demo URL in README
- ✅ Basic install + deploy instructions in README
- ✅ CI badge

### Still missing

- [ ] Flesh out `README.md`: scientific motivation, **Python API quickstart code snippet**, "How to cite" placeholder, screenshots of the heatmap and the Streamlit UI.
- [ ] Write `docs/physics.md` documenting every equation in the model with its source. Reviewers *will* ask. Cover:
  - Energy: `E = V × Q × loading × w_active × area × N_layers` with units and the active-material capacity dispatch (S vs Li2S vs FeS2).
  - Mass: per-component equations for cathode composite, anode (li_metal / anodeless / li_in_alloy), SE separator (with binder harmonic rule), Cu/Al foils or bipolar plate, pouch.
  - Volume: cathode composite-density harmonic rule, porosity term, anode density dispatch.
  - Pack scaling: `× cell_to_pack_ratio`.
  - Default constants and their literature sources.
- [ ] Add `CITATION.cff` at the repo root. Leave the DOI fields blank — filled in at publication.
- [ ] Add `examples/reproduce_paper_figures.py` that regenerates every figure in your paper from the model. Keep this in sync as figures evolve.
- [ ] *(Optional but recommended for paper-supplement reproducibility)* Add a small CLI:
  - `asslsb-energy compute --thickness 50 --sulfur 0.45 --loading 20` — one-shot Wh/kg + Wh/L
  - `asslsb-energy reproduce <figure-name>` — regenerates a paper figure
  - ~½ day with `typer` or `click`. Makes paper-supplement reproducibility a one-line shell command.
- [ ] Update `CLAUDE.md` with a **"Release checklist"** section listing the Phase-8 button-press order so future-you doesn't forget anything on publication day.
- [ ] Prep the PyPI release workflow: `.github/workflows/release.yml` triggered on `v*` tag push that runs `python -m build` + `twine upload`. Workflow file added now; doesn't fire until you tag a release. *(Requires `PYPI_API_TOKEN` secret to be added later — note this in the release checklist.)*

### IP / tech-transfer gate (blocks Phase 8)

- [ ] **Book a 30-min meeting with Stanford OTL or SLAC TTO** before any public-release event.
- [ ] Bring:
  - Latest provisional patent text (read it first)
  - The repo URL (private) for them to glance at if they want
  - Specific question list — see `CLAUDE.md` "Release checklist" section for the template
  - Goal: get explicit green-light dates for **PyPI release**, **GitHub-public flip**, **MCP registry submission**, and **Streamlit "Public and searchable"** mode
- [ ] Encode whatever they say into the release checklist (e.g., "delay PyPI by N weeks", "don't ship MCP until non-provisional filed", "fine to release everything at paper publication").

### Submission

- [ ] Tag the submission state: `git tag submission-YYYY-MM && git push --tags`.
- [ ] Decide on review-time access mechanism. Default: current setup (Streamlit "Only specific people" with allowlist) is acceptable for journals that don't require fully-anonymous review. If they do, fall back to:
  - Anonymous mirror: [anonymous.4open.science](https://anonymous.4open.science/)
  - Or a Streamlit-side passcode gate (~15 lines of code, see Phase 5.5 notes)
- [ ] Submit the paper.

### Definition of done

A reviewer landing on the repo (or its anonymous mirror) understands what the tool is, can install it, can run an example, can play with the live app, and can read every equation in `docs/physics.md` back to its source. The tech-transfer office has explicitly cleared (or scheduled) each Phase-8 public-release event.

---

## Phase 8 — Public release at paper publication (½ day, scripted)

**Goal:** Coordinate flipping public + DOI + PyPI + MCP registries + announcement on publication day.

**Prerequisite:** Phase 7's tech-transfer consultation has explicitly green-lit each public-release event below. If they imposed any timeline (e.g. "wait 30 days after non-provisional filing"), defer the gated steps until that date.

### Repo + DOI

- [ ] **GitHub Settings → General → Danger Zone → Change visibility to Public.**
- [ ] Enable **Zenodo integration** (Settings → Integrations → Zenodo). Toggle on for this repo.
- [ ] Tag `v1.0.0`:
  ```bash
  git tag -a v1.0.0 -m "Paper release"
  git push --tags
  ```
  Then create a **GitHub Release** from the tag — this triggers Zenodo to mint a DOI.

### PyPI

- [ ] **First-time setup:**
  - Register the project name `asslsb-energy` on https://pypi.org (free).
  - Add `PYPI_API_TOKEN` to GitHub repo Settings → Secrets and variables → Actions.
- [ ] Pushing the `v1.0.0` tag fires `.github/workflows/release.yml` (prepped during Phase 7), which builds and uploads to PyPI automatically.
- [ ] Verify: from a clean environment, `pip install asslsb-energy` should work and `python -c "import asslsb_energy; print(asslsb_energy.__version__)"` should print `0.1.0` *(or whatever was set)*. Bump version in `pyproject.toml` to `1.0.0` if you haven't already.

### MCP

- [ ] **Submit MCP server to public registries** (so Claude Desktop / Cursor / ChatGPT users can discover it):
  - Anthropic's MCP registry: https://github.com/modelcontextprotocol/servers
  - smithery.ai
  - mcp.so

### Citations + README

- [ ] Update `CITATION.cff` with the Zenodo DOI and the paper DOI. Commit and re-tag if needed.
- [ ] Update `README.md`:
  - Replace the "Live demo" embargo note with the public URL
  - Fill in the "How to cite" placeholder with the published-paper citation
  - Add the Zenodo DOI badge

### Streamlit

- [ ] Switch the Streamlit app from "Only specific people" to **"Public and searchable"**.
- [ ] Update the in-app banner to read: *"Companion code for [paper title] — see github.com/yukiocho/asslsb-energy-density-projection or pip install asslsb-energy."*

### Announce

- [ ] Post on X / Bluesky / LinkedIn with:
  - Live demo URL
  - One screenshot of the heatmap
  - Paper DOI
  - Tag major battery-research accounts
- [ ] Submit to relevant subreddits: `r/batteries`, `r/MaterialScience`, `r/SolidState`.

### Definition of done

Anyone in the world can `pip install asslsb-energy`, anyone can visit the Streamlit URL, anyone with Claude Desktop / Cursor / ChatGPT-MCP can connect to the MCP server, and the paper cites a Zenodo DOI that points permanently at the v1.0.0 code state.

---

## Working with Claude Code on this project — practical tips

- **Lean on `CLAUDE.md`.** Update it whenever the project structure changes. It's your project's memory.
- **One feature per branch and PR**, even solo. Forces clean commits and gives you a undo button per feature.
- **Use `/init` early** to let Claude Code generate a starter `CLAUDE.md` from your codebase.
- **Add a slash command** for the release dance once you reach Phase 8 — `/release` that runs tests, bumps version, tags, and pushes.
- **Use hooks** to auto-run pytest on every change in `src/`. Catches regressions in the moment instead of at the next CI run.
- **Don't let Claude Code touch the legacy script.** Keep `legacy/original_heatmap.py` frozen as a regression reference.
- **Ask Claude Code to write the tests first** when adding a model feature. Cheap insurance against subtle physics bugs.

---

## Effort summary

| Phase | Description | Effort | Status |
|---|---|---|---|
| 0 | Bootstrap | ½ day | ✅ Done |
| 1 | Package refactor | 2–4 days | ✅ Done |
| 2 | Expand physics | 3–7 days | ✅ Done |
| 3 | Tests & CI | 2–3 days | ✅ Done |
| 4 | Extra outputs | 2–4 days | ✅ Done |
| 5 | Streamlit web app | 3–5 days | ✅ Done |
| 6 | **MCP server** *(replaces in-app AI chat)* | 1.5–2 days | ✅ Done |
| 7 | Polish + IP consultation | 2–3 days | ⏳ Next |
| 8 | Publication-day release | ½ day, scripted | ⏸️ Awaits paper |
| **Remaining** | | **~3–6 days part-time** | |

Phase 7 is now the only must-have before paper submission — everything else (model physics, tests, web app, MCP server) is shipped. The remaining work is split between docs/citation polish that reviewers will look for and the tech-transfer consultation that gates every public-release event in Phase 8.
