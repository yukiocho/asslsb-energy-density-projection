# asslsb-energy-density-projection

[![CI](https://github.com/yukiocho/asslsb-energy-density-projection/actions/workflows/ci.yml/badge.svg)](https://github.com/yukiocho/asslsb-energy-density-projection/actions/workflows/ci.yml)

Energy density projection tool for all-solid-state lithium–sulfur (ASSLSB) batteries.

Computes cell-level gravimetric energy density (Wh/kg) as a function of catholyte thickness, sulfur weight ratio, and total cathode loading, and visualizes feasible design windows as a heatmap with iso-energy contours.

## Live demo

**App:** https://solid-lithium-sulfur-energydensity.streamlit.app

> Access is restricted during the paper embargo — request a viewer
> invite from the authors if you need access.

A scientist can drag the three primary sliders (electrolyte thickness,
sulfur weight ratio, cathode loading), pick an active material / anode /
electrolyte from dropdowns, and see Wh/kg, Wh/L, pack metrics, and the
heatmap update live. Configurations save and reload as YAML for
reproducibility.

## Run locally

```bash
git clone https://github.com/yukiocho/asslsb-energy-density-projection.git
cd asslsb-energy-density-projection
pip install -e ".[app]"   # base + streamlit
streamlit run app/streamlit_app.py
```

The app opens at `http://localhost:8501`.

## Deploy to Streamlit Community Cloud

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with your
   GitHub account.
2. Click **New app** and point it at this repo:
   - Repository: `yukiocho/asslsb-energy-density-projection`
   - Branch: `main`
   - Main file path: `app/streamlit_app.py`
3. Streamlit Cloud reads `requirements.txt` (which references the
   package + the `[app]` extra) and `.streamlit/config.toml` for runtime
   settings — no extra config required.
4. To restrict access during paper review, in the deployed app's
   **Settings → Sharing**, set viewer access to *private* and share the
   link only with co-authors.

## Status

Phase 5 complete: model, tests, heatmap, additional outputs (mass /
volume breakdowns, sensitivity, comparison, Pareto), config I/O, and
the Streamlit app are all live. See `docs/roadmap.md` for the full
8-phase build plan.
