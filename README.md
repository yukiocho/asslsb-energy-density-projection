# asslsb-energy-density-projection

[![CI](https://github.com/yukiocho/asslsb-energy-density-projection/actions/workflows/ci.yml/badge.svg)](https://github.com/yukiocho/asslsb-energy-density-projection/actions/workflows/ci.yml)
[![License: PolyForm-NC](https://img.shields.io/badge/License-PolyForm--NC%201.0-blue.svg)](LICENSE)

Energy-density projection tool for **all-solid-state lithium–sulfur (ASSLSB)** batteries. Computes cell-level gravimetric (Wh/kg) and volumetric (Wh/L) energy density as a function of the three primary design knobs — catholyte thickness, sulfur weight ratio, cathode loading — and visualises feasible design windows as a heatmap with iso-energy contours.

Ships as a **Python library**, a **Streamlit web app**, and an **MCP server** so any MCP-aware LLM client (Claude Desktop, Cursor, Zed, ChatGPT-with-MCP) can query the model in natural language.

The companion peer-reviewed paper is currently in review. Once published, the release will be DOI-stamped via Zenodo and pushed to PyPI as `v1.0.0`.

## Live demo

**App:** https://solid-lithium-sulfur-energydensity.streamlit.app

Drag the three primary sliders (electrolyte thickness, sulfur weight ratio, cathode loading), pick an active material / anode type / solid electrolyte from dropdowns, and see Wh/kg, Wh/L, pack-level metrics, mass and volume breakdowns, and the heatmap update live. Configurations save and reload as YAML for reproducibility.

## Quickstart — Python API

```bash
git clone https://github.com/yukiocho/asslsb-energy-density-projection.git
cd asslsb-energy-density-projection
pip install -e .
```

```python
from asslsb_energy import CellConfig, compute_energy_density

edg = compute_energy_density(
    thickness_um=50.0,               # SE separator thickness
    composition=0.333,                # sulfur weight fraction
    cathode_loading_mg_cm2=20.0,     # total composite loading
    config=CellConfig(),              # all defaults
)
print(f"{edg:.0f} Wh/kg")             # 453 Wh/kg
```

For gravimetric + volumetric + pack values in one call, use `compute_cell_metrics`. For the explicit four-component cathode composition (carbon / binder / catholyte breakdown), use `CathodeComposition`. Every physics knob has a demo in [`examples/`](examples/).

## Run the app locally

```bash
pip install -e ".[app]"        # base + streamlit
streamlit run app/streamlit_app.py
```

The app opens at `http://localhost:8501`.

## AI-assistant integration (MCP)

Any MCP-aware LLM client can query the model in natural language:

```bash
pip install -e ".[mcp]"        # local; PyPI: `pip install asslsb-energy[mcp]` on v1.0.0
```

Then add a three-line entry to your client's MCP config — full setup for Claude Desktop, Cursor, Zed, Cline, and Continue in [`docs/mcp.md`](docs/mcp.md). The server runs as a **local stdio subprocess**: no hosted endpoint, no account, no telemetry. Prompts and results never leave your machine.

Tools exposed:

- **`compute_energy_density`** — Wh/kg + Wh/L + mass and volume breakdowns for a given operating point.
- **`find_configurations_for_target`** — inverse design: given a target Wh/kg and constraints, returns feasible configurations.
- **`describe_cellconfig`** — resolved `CellConfig` as JSON, so the LLM can see every default it might override.
- **`list_electrolyte_library`** — 11-entry solid-electrolyte library (sulfides, oxide, polymer, halides) so the LLM can pick a material by name.

## Documentation

- [`docs/physics.md`](docs/physics.md) — every equation behind the model, with a worked example at the Streamlit default operating point (50 μm / 33 % S / 20 mg cm⁻² → 453 Wh/kg gravimetric, 392 Wh/L volumetric).
- [`docs/mcp.md`](docs/mcp.md) — MCP-server setup guide for every major client.
- [`docs/roadmap.md`](docs/roadmap.md) — build roadmap (currently in Phase 7 pre-submission polish).

## Deploy to Streamlit Community Cloud

If you want to host your own instance of the app:

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with a GitHub account.
2. Click **New app** and point it at your fork:
   - Repository: `<your-org>/asslsb-energy-density-projection`
   - Branch: `main`
   - Main file path: `app/streamlit_app.py`
3. Streamlit Cloud reads `requirements.txt` and `.streamlit/config.toml`; Python 3.12 is pinned in the Advanced settings so the `matplotlib<3.10` bound resolves.

## How to cite

<!-- PUBLICATION-TODO: at paper acceptance, replace the placeholder below with the paper citation and Zenodo DOI. See CITATION.cff. -->

If you use this tool in academic work, please cite both the software and the companion paper.

- **Software** — see [`CITATION.cff`](CITATION.cff) or the *Cite this repository* link on the GitHub sidebar (GitHub renders CFF files as a copy-pastable BibTeX / APA citation).
- **Paper** — *citation to be added at paper publication.*

## License

[PolyForm Noncommercial 1.0.0](LICENSE). Free for research, education, and any noncommercial purpose (including use by charitable, educational, government, and public-research organisations). Commercial use requires a separate license — contact the author.
