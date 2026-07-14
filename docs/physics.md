# Physics reference for `asslsb-energy`

An equation-by-equation description of the bookkeeping model behind every number this tool produces. Companion paper holds the literature provenance for the constants and modelling choices — this document focuses on **what the code does**, in enough detail that a reader can reproduce any value in the heatmap by hand.

Every default value below traces back to a named constant in [`src/asslsb_energy/constants.py`](../src/asslsb_energy/constants.py); the file is the single source of truth and overrides any number quoted here.

---

## 1. Scope

Bookkeeping model — no electrochemistry beyond a fixed sulfur utilization. Three runtime inputs:

- `thickness_um` — solid-electrolyte (SE) separator thickness, μm.
- `composition` — sulfur weight fraction `w_S` in the composite cathode, or an explicit four-component [`CathodeComposition`](../src/asslsb_energy/composition.py).
- `cathode_loading_mg_cm2` — total composite-cathode areal loading, mg/cm² (per side).

Everything else lives on [`CellConfig`](../src/asslsb_energy/config.py). All formulas operate on a single cell stack; pack-level scaling is a multiplicative factor at the end.

Active material is dispatchable: `cathode_active ∈ {"S", "Li2S", "FeS2"}` swaps the theoretical capacity and the cathode-material density consistently. Anode is dispatchable: `anode_type ∈ {"li_metal", "anodeless", "li_in_alloy"}`. Current-collector accounting is dispatched on `bipolar ∈ {True, False}`.

---

## 2. Notation and defaults

All default values pulled directly from `constants.py`; the right column is the name in that file.

### Electrochemistry

| Symbol | Quantity | Default | Source constant |
|---|---|---|---|
| V | nominal cell voltage | 1.7 V | `DEFAULT_VOLTAGE_V` |
| Q_S | theoretical specific capacity (S) | 1675 mAh/g | `DEFAULT_SULFUR_SPECIFIC_CAPACITY_MAH_G` |
| Q_Li2S | theoretical specific capacity (Li₂S) | 1166.7 mAh/g | `DEFAULT_LI2S_SPECIFIC_CAPACITY_MAH_G` |
| Q_FeS2 | theoretical specific capacity (FeS₂) | 894 mAh/g | `DEFAULT_FES2_SPECIFIC_CAPACITY_MAH_G` |
| Q_Li | Li specific capacity | 3860 mAh/g | `DEFAULT_LITHIUM_SPECIFIC_CAPACITY_MAH_G` |
| η | active-material utilization | 0.9 | `DEFAULT_SULFUR_UTILIZATION` |

### Geometry and stack counts

| Symbol | Quantity | Default | Source constant |
|---|---|---|---|
| A_pouch | active footprint (pouch length × width) | 50 cm² (10 × 5) | `DEFAULT_POUCH_LENGTH_CM`, `DEFAULT_POUCH_WIDTH_CM` |
| A_foil | SE / foil / pouch footprint | 53.04 cm² (10.2 × 5.2) | `DEFAULT_ELECTROLYTE_LENGTH_CM`, `DEFAULT_ELECTROLYTE_WIDTH_CM` |
| N_C | cathode layer count | 40 | `DEFAULT_N_CATHODE_LAYERS` |
| N_A | anode layer count | = N_C | derived |
| N_SE | SE separator layer count | = N_C | derived |
| N_pkg | pouch layers (top + bottom) | 2 | `DEFAULT_N_PACKAGE_LAYERS` |

### Anode

| Symbol | Quantity | Default | Source constant |
|---|---|---|---|
| φ_NP | N:P ratio (anode capacity / cathode capacity) | 1.5 | `DEFAULT_ANODE_NP_RATIO` |
| r_InLi | M(In) / M(Li) atomic-mass ratio | 16.54 | `DEFAULT_INDIUM_TO_LITHIUM_MASS_RATIO` |
| ρ_Li | Li metal density | 0.534 g/cm³ | `DEFAULT_LI_DENSITY_G_CM3` |
| ρ_LiIn | 1:1 atomic LiIn alloy density | 4.24 g/cm³ | `DEFAULT_LI_IN_ALLOY_DENSITY_G_CM3` |

### Solid electrolyte (separator + catholyte)

| Symbol | Quantity | Default | Source constant |
|---|---|---|---|
| ρ_SE | SE separator density (default = sulfide) | 1.64 g/cm³ | `DEFAULT_ELECTROLYTE_DENSITY_G_CM3` |
| ρ_cath_SE | catholyte density (inside the cathode composite) | 1.64 g/cm³ | `DEFAULT_ELECTROLYTE_DENSITY_G_CM3` |
| w_SE_b | binder mass fraction inside the SE separator | 0.0 | `DEFAULT_ELECTROLYTE_BINDER_MASS_RATIO` |
| ρ_SE_b | SE separator binder density (hydrocarbon polymer) | 1.0 g/cm³ | `DEFAULT_SEPARATOR_BINDER_DENSITY_G_CM3` |

The default `electrolyte` is `None`; switching to an `Electrolyte` from `ELECTROLYTE_LIBRARY` (Li₆PS₅Cl, LLZO, PEO-LiTFSI, Li₃YCl₆) overrides ρ_SE.

### Cathode-composite materials

| Symbol | Quantity | Default | Source constant |
|---|---|---|---|
| ρ_S | sulfur density | 2.07 g/cm³ | `DEFAULT_SULFUR_DENSITY_G_CM3` |
| ρ_Li2S | Li₂S density | 1.66 g/cm³ | `DEFAULT_LI2S_DENSITY_G_CM3` |
| ρ_FeS2 | FeS₂ (pyrite) density | 5.00 g/cm³ | `DEFAULT_FES2_DENSITY_G_CM3` |
| ρ_C | conductive carbon (apparent) density | 0.12 g/cm³ | `DEFAULT_CARBON_DENSITY_G_CM3` |
| ρ_bind | cathode-binder density (PTFE) | 2.2 g/cm³ | `DEFAULT_BINDER_DENSITY_G_CM3` |
| φ_cath | cathode porosity (void fraction) | 0.10 | `DEFAULT_CATHODE_POROSITY` |

### Current collectors and pouch

| Symbol | Quantity | Default | Source constant |
|---|---|---|---|
| ρ_Cu | Cu density | 8.96 g/cm³ | `DEFAULT_CU_DENSITY_G_CM3` |
| ρ_Al | Al density | 2.70 g/cm³ | `DEFAULT_AL_DENSITY_G_CM3` |
| t_Cu | Cu foil thickness | 6 μm | `DEFAULT_CU_THICKNESS_CM` |
| t_Al | Al foil thickness | 10 μm | `DEFAULT_AL_THICKNESS_CM` |
| ρ_bp | bipolar-plate density | 2.70 g/cm³ | `DEFAULT_BIPOLAR_DENSITY_G_CM3` |
| t_bp | bipolar-plate thickness | 10 μm | `DEFAULT_BIPOLAR_THICKNESS_CM` |
| ρ_pouch | aluminized-pouch density | 1.576 g/cm³ | `DEFAULT_POUCH_DENSITY_G_CM3` |
| t_pouch | pouch thickness | 88 μm | `DEFAULT_POUCH_THICKNESS_CM` |

### Pack

| Symbol | Quantity | Default | Source constant |
|---|---|---|---|
| f_pack | cell-to-pack ratio | 0.75 | `DEFAULT_CELL_TO_PACK_RATIO` |

---

## 3. Cell energy

```
E = V · Q_act,eff · w_S · L · A_pouch · N_C    [Wh]
```

with the active-material specific capacity dispatched on `cathode_active`:

```
Q_act,eff = η · Q_act       where Q_act ∈ {Q_S, Q_Li2S, Q_FeS2}
```

Units: V × (mAh/g ÷ 1000 → Ah/g) × (mg/cm² ÷ 1000 → g/cm²) × (—) × cm² × (—) = Wh. The two ÷1000 conversions are folded into the implementation in [`model.py`](../src/asslsb_energy/model.py) `_energy_wh`.

Sulfur weight fraction `w_S` multiplies because `L` is *total composite* loading; only the sulfur fraction supplies the redox capacity.

---

## 4. Cell mass

Total mass is the sum of seven components. Each scales linearly with its layer count.

### 4.1 Composite cathode

```
m_cath = L · A_pouch · 10⁻³ · N_C    [g]
```

The composite's carbon/binder/catholyte breakdown does *not* enter the mass — `L` is the total areal loading of the composite, so everything inside it is already accounted for. The breakdown re-appears in the volumetric path (section 6.1).

### 4.2 Anode

A capacity-matched Li-equivalent mass is computed first:

```
m_Li,eq = (L · A_pouch · 10⁻³) · w_S · Q_act,eff / Q_Li · φ_NP · N_A    [g]
```

Anode-type dispatch:

| `anode_type` | Anode mass |
|---|---|
| `li_metal` | `m_Li,eq` |
| `anodeless` | 0 |
| `li_in_alloy` (1:1 atomic LiIn) | `m_Li,eq · (1 + r_InLi)` |

`li_in_alloy` adds `r_InLi ≈ 16.54 g` of indium per gram of Li-equivalent (M(In)/M(Li) atomic-mass ratio for the 1:1 alloy), reflecting that the alloy carries far more mass than the Li alone.

### 4.3 SE separator

The SE separator film is modeled as a composite of solid electrolyte + a (usually zero) binder fraction. Geometric volume × composite density × layer count:

```
m_SE,sep = ρ_SE,film · A_foil · (t · 10⁻⁴) · N_SE    [g]
```

where the composite-film density follows a mass-fraction harmonic rule:

- if `w_SE_b == 0`:  `ρ_SE,film = ρ_SE`
- if `w_SE_b > 0`:   `1/ρ_SE,film = (1 − w_SE_b)/ρ_SE + w_SE_b/ρ_SE_b`

The factor `10⁻⁴` converts μm → cm. Defaults give pure SE (w_SE_b = 0), preserving the legacy bookkeeping.

### 4.4 Current collectors

Non-bipolar (`bipolar = False`, default):

```
m_Cu = ρ_Cu · A_foil · t_Cu · (N_A / 2)             [g]
m_Al = ρ_Al · A_foil · t_Al · (N_C / 2 + 1)         [g]
m_bp = 0
```

Cu foils are shared between adjacent anodes (hence ÷2). Al foils include two end caps (+1).

Bipolar (`bipolar = True`):

```
m_Cu = 0
m_Al = 0
m_bp = ρ_bp · A_foil · t_bp · (N_C + 1)            [g]
```

One shared bipolar plate per inter-cell interface plus two end caps.

### 4.5 Pouch

```
m_pouch = ρ_pouch · A_foil · t_pouch · N_pkg        [g]
```

`N_pkg = 2` for an envelope-style aluminized pouch (top + bottom).

### 4.6 Total

```
m_total = m_cath + m_anode + m_SE,sep + m_Cu + m_Al + m_bp + m_pouch    [g]
```

---

## 5. Gravimetric energy density

```
ED_grav = E / m_total · 10³    [Wh/kg]
```

---

## 6. Cell volume

Each component's volume is either `mass / density` (cathode, anode) or computed from geometry directly (SE separator, foils, pouch). The cathode is the only component with porosity.

### 6.1 Composite cathode

Solid-only composite density (mass-fraction harmonic rule):

```
1 / ρ_comp = w_S / ρ_act + w_C / ρ_C + w_bind / ρ_bind + w_cath_SE / ρ_cath_SE
```

where `ρ_act ∈ {ρ_S, ρ_Li2S, ρ_FeS2}` is dispatched on `cathode_active`.

Occupied composite volume accounts for porosity:

```
V_cath = (m_cath / ρ_comp) / (1 − φ_cath)    [cm³]
```

When a bare-float composition is passed (no explicit `CathodeComposition` breakdown), `ρ_comp` falls back to `ρ_act` alone, which under-counts cathode volume; the gravimetric path is unaffected.

### 6.2 Anode

```
V_anode =
  m_anode / ρ_Li       if anode_type == "li_metal"
  m_anode / ρ_LiIn     if anode_type == "li_in_alloy"
  0                    if anode_type == "anodeless"
```

### 6.3 SE separator (geometric)

```
V_SE,sep = A_foil · (t · 10⁻⁴) · N_SE    [cm³]
```

### 6.4 Current collectors (geometric)

Non-bipolar:

```
V_Cu = A_foil · t_Cu · (N_A / 2)
V_Al = A_foil · t_Al · (N_C / 2 + 1)
V_bp = 0
```

Bipolar:

```
V_Cu = 0
V_Al = 0
V_bp = A_foil · t_bp · (N_C + 1)
```

### 6.5 Pouch (geometric)

```
V_pouch = A_foil · t_pouch · N_pkg
```

### 6.6 Total

```
V_total = V_cath + V_anode + V_SE,sep + V_Cu + V_Al + V_bp + V_pouch    [cm³]
```

---

## 7. Volumetric energy density

```
ED_vol = E / V_total · 10³    [Wh/L]
```

---

## 8. Pack-level scaling

```
ED_pack,grav = ED_grav · f_pack    [Wh/kg]
ED_pack,vol  = ED_vol  · f_pack    [Wh/L]
```

`f_pack = 0.75` (default) is a commonly cited cell-to-pack ratio for compact EV-grade packs. Aggressive cell-to-pack designs (CTP, blade) push beyond 0.80; older modular packs sit closer to 0.65.

---

## 9. Worked example — Streamlit default operating point

Inputs: `t = 50 μm`, `w_S = 1/3` (33.3 %), `L = 20 mg/cm²`. All other parameters at `CellConfig()` defaults (Li-metal anode, S cathode, sulfide SE, non-bipolar, 40-layer stack).

### Energy

`Q_act,eff = 0.9 · 1675 = 1507.5 mAh/g`

`E = 1.7 · (1507.5/1000) · (1/3) · (20/1000) · 50 · 40 = 34.17 Wh`

### Mass breakdown

| Component | Mass (g) | % of total |
|---|---:|---:|
| Cathode | 40.0000 | 53.06 % |
| Anode (Li metal) | 7.8109 | 10.36 % |
| SE separator | 17.3971 | 23.08 % |
| Cu | 5.7029 | 7.56 % |
| Al | 3.0074 | 3.99 % |
| Bipolar | 0.0000 | — |
| Pouch | 1.4712 | 1.95 % |
| **Total** | **75.3894** | 100.00 % |

### Volume breakdown

`ρ_comp = 1 / (0.3333/2.07 + 0.10/0.12 + 0.05/2.2 + 0.5167/1.64) ≈ 0.751 g/cm³`

(Carbon's low apparent density of 0.12 g/cm³ dominates the composite — see `DEFAULT_CARBON_DENSITY_G_CM3` for why this is the loose-powder mixing density and not the crystalline-carbon limit.)

| Component | Volume (cm³) | % of total |
|---|---:|---:|
| Cathode (incl. 10 % porosity) | 59.2059 | 67.96 % |
| Anode | 14.6271 | 16.79 % |
| SE separator | 10.6080 | 12.18 % |
| Cu | 0.6365 | 0.73 % |
| Al | 1.1138 | 1.28 % |
| Bipolar | 0.0000 | — |
| Pouch | 0.9335 | 1.07 % |
| **Total** | **87.1248** | 100.00 % |

### Energy density

| Metric | Value |
|---|---:|
| Cell gravimetric | 453.25 Wh/kg |
| Cell volumetric | 392.20 Wh/L |
| Pack gravimetric (× 0.75) | 339.93 Wh/kg |
| Pack volumetric (× 0.75) | 294.15 Wh/L |

Reproduce these numbers from a Python REPL:

```python
from asslsb_energy import CellConfig, CathodeComposition, compute_cell_metrics
cfg = CellConfig()
comp = CathodeComposition.from_sulfur_ratio(1/3)
m = compute_cell_metrics(50.0, comp, 20.0, cfg)
print(m.gravimetric_wh_kg, m.volumetric_wh_l)
```

---

## 10. Cross-references

- Implementation: [`src/asslsb_energy/model.py`](../src/asslsb_energy/model.py)
  - `compute_energy_density` — gravimetric only, supports arrays for grid sweeps
  - `compute_cell_metrics` — gravimetric + volumetric + pack, single source of truth
  - `compute_mass_breakdown` / `compute_volume_breakdown` — per-component values for plots
- Composition: [`src/asslsb_energy/composition.py`](../src/asslsb_energy/composition.py)
- Configuration: [`src/asslsb_energy/config.py`](../src/asslsb_energy/config.py)
- Default constants: [`src/asslsb_energy/constants.py`](../src/asslsb_energy/constants.py)
- Regression target: [`legacy/original_heatmap.py`](../legacy/original_heatmap.py) — never modified; the refactored gravimetric path reproduces it to machine precision across a 500 × 500 grid.

For the literature provenance of each constant and modelling choice, see the companion paper.
