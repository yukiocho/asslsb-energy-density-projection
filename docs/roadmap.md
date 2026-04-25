# Li-S Solid-State Energy Density Tool — Build Roadmap

A step-by-step checklist for taking your single-file Python script to a published, paper-tied, AI-augmented web tool. Designed to be worked through in Claude Code in a private GitHub repo, with a public release timed to paper publication.

Total estimated effort: **3–6 weeks of part-time work**, depending on how much of the AI / inverse-design layer you build.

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

## Phase 6 — Optional: AI chat layer in the app (3–7 days)

**Goal:** User types "how do I get to 500 Wh/kg at 60% sulfur?" — the LLM answers, optionally moves sliders.

Skip this phase if you're tight on time before submission; add it as a v1.1 feature post-paper if needed.

- [ ] Add `anthropic` (or `openai`) to the optional `[app]` dependency group.
- [ ] Add a **BYOK** (bring-your-own-key) input in the Streamlit sidebar — don't hardcode an API key. Store in `st.session_state` only.
- [ ] Define the LLM tools as Python functions with strict signatures:
  - `compute_energy_density(...) -> dict` (returns Wh/kg, Wh/L, mass breakdown)
  - `set_parameters(updates: dict) -> str` (writes to `st.session_state`, returns confirmation)
  - `find_configurations_for_target(target_wh_kg, constraints: dict) -> list[dict]` (Tier 3 inverse design — uses scipy.optimize or a grid search)
  - `describe_assumptions() -> dict` (returns current `CellConfig` as JSON)
- [ ] Write a **strict system prompt**: "You are an assistant for a Li-S solid-state battery energy density tool. Never estimate numerical values yourself — always call `compute_energy_density` or `find_configurations_for_target`. If you cannot call a tool, say so. Cite units with every number."
- [ ] Add a **chat panel** to the Streamlit app (`st.chat_input`, `st.chat_message`).
- [ ] Implement the tool-calling loop: send messages + tool definitions, handle tool_use blocks by calling the Python function, send tool_result back, render assistant text.
- [ ] Add a **rate limit** on the demo path (if you offer one) — e.g., max 20 queries/hour per session — so a viral moment doesn't drain your wallet.
- [ ] Add a one-line disclaimer in the chat: "Computations are exact; explanations are AI-generated and may contain errors."
- [ ] Test with adversarial questions: "what's the energy density at thickness=-50?", "make it 10000 Wh/kg", "what about Na-S?". The bot should refuse, redirect, or call the tool gracefully.
- [ ] Commit: "Add AI chat assistant with tool calling."

**Definition of done:** A user types "show me a 500 Wh/kg configuration at 60% sulfur" and the sliders snap to a feasible setting with the LLM explaining what it changed and why. No hallucinated numbers.

---

## Phase 7 — Pre-submission polish (2–3 days)

**Goal:** Repo and app are presentable to reviewers.

- [ ] Flesh out `README.md`: what the tool does, scientific motivation, install instructions (`pip install -e .`), quickstart code snippet, link to live Streamlit URL, "How to cite" placeholder, screenshots of the heatmap and the Streamlit UI.
- [ ] Write `docs/physics.md` documenting every equation in the model with its source. Reviewers will ask.
- [ ] Add `CITATION.cff` at the repo root. Leave the DOI fields blank for now — you'll fill them in at release.
- [ ] Add `examples/reproduce_paper_figures.py` that regenerates every figure in your paper from the model. Keep this in sync as figures evolve.
- [ ] Tag the submission state: `git tag submission-2026 && git push --tags`.
- [ ] Decide on review-time access strategy: anonymous Zenodo snapshot, [anonymous.4open.science](https://anonymous.4open.science/) mirror, or Streamlit URL with a passcode — pick based on journal requirements.
- [ ] Update `CLAUDE.md` with a "release checklist" section so future-you knows what to do at acceptance.

**Definition of done:** A reviewer landing on the repo (or its anonymous mirror) understands what the tool is, can install it, can run the example, and can play with the live app.

---

## Phase 8 — Public release at paper publication (½ day, scripted)

**Goal:** Coordinate flipping public + DOI + PyPI + announcement on publication day.

- [ ] In GitHub Settings → General → Danger Zone: change visibility to **Public**.
- [ ] Enable **Zenodo integration** (Settings → Integrations → Zenodo). Toggle on for this repo.
- [ ] Tag `v1.0.0`: `git tag -a v1.0.0 -m "Paper release" && git push --tags`. Create a GitHub Release from the tag — this triggers Zenodo to mint a DOI.
- [ ] Update `CITATION.cff` with the Zenodo DOI and the paper DOI. Commit and re-tag if needed.
- [ ] Update `README.md` with the paper citation and "How to cite" filled in.
- [ ] **Publish to PyPI** (one-time setup, then automate). Easiest path: manual `python -m build && twine upload dist/*` for the first release, then a GitHub Actions workflow on tag push for future versions.
- [ ] If your Streamlit app was private, switch it to public.
- [ ] Announce: post on Twitter/X / Bluesky / LinkedIn with the live demo URL and one screenshot of the heatmap. Tag the major battery-research accounts. Submit to relevant Reddit communities (`r/batteries`, `r/PhysicsResearch`).
- [ ] Submit your MCP server (if you built one) to MCP registries: Anthropic's registry, smithery.ai, mcp.so.

**Definition of done:** Anyone can `pip install lisb-energy`, anyone can visit the live URL, and the paper cites a Zenodo DOI that points permanently at the v1.0.0 code state.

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

| Phase | Description | Effort |
|---|---|---|
| 0 | Bootstrap | ½ day |
| 1 | Package refactor | 2–4 days |
| 2 | Expand physics | 3–7 days |
| 3 | Tests & CI | 2–3 days |
| 4 | Extra outputs | 2–4 days |
| 5 | Streamlit app | 3–5 days |
| 6 | AI chat (optional) | 3–7 days |
| 7 | Polish | 2–3 days |
| 8 | Public release | ½ day |
| **Total** | | **~3–6 weeks part-time** |

If you're tight on time before paper submission, Phases 0–5 + 7 are the must-haves. Phase 6 (AI chat) is the showstopper feature but can ship as v1.1 a month after the paper.
