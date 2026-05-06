"""Tests for the LLM-facing tool wrappers in ``asslsb_energy.tools``.

Each tool is JSON-friendly (str / int / float / bool / dict / list) on
both sides — these tests exercise the contract directly, which is also
what the MCP server forwards verbatim.
"""
from __future__ import annotations

import pytest

from asslsb_energy import tools


# --------------------------------------------------------------------------
# compute_energy_density
# --------------------------------------------------------------------------


def test_default_call_matches_legacy_baseline():
    """Default operating point + default cell config should reproduce
    the legacy regression target (~590 Wh/kg) within 0.1%."""
    out = tools.compute_energy_density(
        thickness_um=50.0,
        sulfur_weight_ratio=0.45,
        cathode_loading_mg_cm2=20.0,
    )
    assert out["energy_density"]["gravimetric_wh_kg"] == pytest.approx(
        590.47, abs=1.0
    )
    # Pack metrics scale by 0.75 by default.
    cell_grav = out["energy_density"]["gravimetric_wh_kg"]
    pack_grav = out["energy_density"]["pack_gravimetric_wh_kg"]
    assert pack_grav == pytest.approx(cell_grav * 0.75, rel=1e-9)


def test_returns_full_breakdown_keys():
    """Every section the MCP/LLM might inspect must be present."""
    out = tools.compute_energy_density(50.0, 0.45, 20.0)
    assert set(out.keys()) >= {
        "operating_point", "config_resolved",
        "energy_density", "totals",
        "mass_breakdown_g", "volume_breakdown_cm3",
    }
    # Mass breakdown should sum to total_mass.
    mb_sum = sum(out["mass_breakdown_g"].values())
    assert mb_sum == pytest.approx(out["totals"]["total_mass_g"], rel=1e-9)
    # Volume breakdown should sum to total_volume.
    vb_sum = sum(out["volume_breakdown_cm3"].values())
    assert vb_sum == pytest.approx(
        out["totals"]["total_volume_cm3"], rel=1e-9
    )


def test_inactive_components_dropped_from_breakdowns():
    """Bipolar should drop cu/al; non-bipolar should drop bipolar."""
    plain = tools.compute_energy_density(50.0, 0.45, 20.0)
    assert "bipolar" not in plain["mass_breakdown_g"]
    assert "cu" in plain["mass_breakdown_g"]
    assert "al" in plain["mass_breakdown_g"]

    bp = tools.compute_energy_density(50.0, 0.45, 20.0, bipolar=True)
    assert "bipolar" in bp["mass_breakdown_g"]
    assert "cu" not in bp["mass_breakdown_g"]
    assert "al" not in bp["mass_breakdown_g"]


def test_fes2_auto_voltage_default():
    """If voltage_v is not supplied and active is FeS2, voltage should
    default to 1.5 V (per the per-active table)."""
    out = tools.compute_energy_density(
        50.0, 0.45, 20.0, cathode_active="FeS2"
    )
    assert out["config_resolved"]["voltage_v"] == pytest.approx(1.5)


def test_explicit_voltage_overrides_active_default():
    out = tools.compute_energy_density(
        50.0, 0.45, 20.0, cathode_active="FeS2", voltage_v=1.8,
    )
    assert out["config_resolved"]["voltage_v"] == pytest.approx(1.8)


def test_anodeless_requires_li2s():
    """anodeless + S should be rejected (Li source has to come from
    somewhere). anodeless + Li2S is valid."""
    with pytest.raises(ValueError, match="anodeless"):
        tools.compute_energy_density(
            50.0, 0.45, 20.0,
            cathode_active="S", anode_type="anodeless",
        )
    out = tools.compute_energy_density(
        50.0, 0.45, 20.0,
        cathode_active="Li2S", anode_type="anodeless",
    )
    assert out["energy_density"]["gravimetric_wh_kg"] > 0


@pytest.mark.parametrize(
    "kwargs, match",
    [
        ({"thickness_um": -50.0}, "thickness_um"),
        ({"thickness_um": 0.0}, "thickness_um"),
        ({"sulfur_weight_ratio": -0.1}, "sulfur_weight_ratio"),
        ({"sulfur_weight_ratio": 1.5}, "sulfur_weight_ratio"),
        ({"cathode_loading_mg_cm2": -1.0}, "cathode_loading"),
        ({"cathode_active": "Na2S"}, "cathode_active"),
        ({"anode_type": "li-foil"}, "anode_type"),
    ],
)
def test_unphysical_inputs_raise(kwargs, match):
    """Adversarial inputs should yield a clear ValueError that the LLM
    can read and explain back to the user."""
    base = dict(thickness_um=50.0, sulfur_weight_ratio=0.45,
                cathode_loading_mg_cm2=20.0)
    base.update(kwargs)
    with pytest.raises(ValueError, match=match):
        tools.compute_energy_density(**base)


def test_unknown_electrolyte_lists_valid_options():
    """Unknown material name should produce an error message that
    enumerates the valid options — useful for the LLM."""
    with pytest.raises(ValueError, match="valid options"):
        tools.compute_energy_density(
            50.0, 0.45, 20.0, electrolyte_name="MagicMaterial",
        )


# --------------------------------------------------------------------------
# find_configurations_for_target
# --------------------------------------------------------------------------


def test_find_configurations_for_target_returns_in_tolerance():
    """Search for 500 Wh/kg with default config should yield several
    valid points (the heatmap shows 500 is well inside the design space)."""
    matches = tools.find_configurations_for_target(
        target_wh_kg=500.0, tolerance_pct=2.0, max_results=5,
    )
    assert len(matches) > 0
    assert len(matches) <= 5
    for m in matches:
        assert abs(m["error_pct"]) <= 2.0
        assert "operating_point" in m
        assert {"thickness_um", "sulfur_weight_ratio", "cathode_loading_mg_cm2"} <= set(
            m["operating_point"].keys()
        )


def test_find_configurations_sorted_by_abs_error():
    matches = tools.find_configurations_for_target(
        target_wh_kg=400.0, tolerance_pct=10.0, max_results=10,
    )
    abs_errors = [abs(m["error_pct"]) for m in matches]
    assert abs_errors == sorted(abs_errors)


def test_find_configurations_infeasible_returns_empty():
    """A 5000 Wh/kg target is well outside the model's reach — should
    return an empty list, not a hallucinated result."""
    matches = tools.find_configurations_for_target(
        target_wh_kg=5000.0, tolerance_pct=2.0,
    )
    assert matches == []


def test_find_configurations_input_validation():
    with pytest.raises(ValueError, match="target_wh_kg"):
        tools.find_configurations_for_target(target_wh_kg=-100)
    with pytest.raises(ValueError, match="tolerance_pct"):
        tools.find_configurations_for_target(target_wh_kg=500, tolerance_pct=0)
    with pytest.raises(ValueError, match="grid_points_per_axis"):
        tools.find_configurations_for_target(
            target_wh_kg=500, grid_points_per_axis=1,
        )


# --------------------------------------------------------------------------
# describe_cellconfig
# --------------------------------------------------------------------------


def test_describe_cellconfig_default_returns_expected_keys():
    cfg = tools.describe_cellconfig()
    expected = {
        "voltage_v", "sulfur_utilization", "cathode_active", "anode_type",
        "anode_np_ratio", "n_cathode_layers",
        "pouch_length_cm", "pouch_width_cm",
        "electrolyte_length_cm", "electrolyte_width_cm",
        "bipolar", "cathode_porosity", "cell_to_pack_ratio",
        "electrolyte_name", "catholyte_name",
        "electrolyte_binder_mass_ratio",
        "active_specific_capacity_mah_g",
    }
    assert expected <= set(cfg.keys())


def test_describe_cellconfig_separator_oversize():
    """Pouch sizes are auto-extended by 0.2 cm on each dim for separator
    + foils + pouch material — describe_cellconfig should reflect that."""
    cfg = tools.describe_cellconfig(
        pouch_length_cm=12.0, pouch_width_cm=8.0,
    )
    assert cfg["electrolyte_length_cm"] == pytest.approx(12.2)
    assert cfg["electrolyte_width_cm"] == pytest.approx(8.2)


def test_describe_cellconfig_capacity_dispatches_on_active():
    """Active-material capacity should change with cathode_active."""
    s = tools.describe_cellconfig(cathode_active="S", sulfur_utilization=1.0)
    li2s = tools.describe_cellconfig(cathode_active="Li2S", sulfur_utilization=1.0)
    fes2 = tools.describe_cellconfig(cathode_active="FeS2", sulfur_utilization=1.0)
    assert s["active_specific_capacity_mah_g"] == pytest.approx(1675.0)
    assert li2s["active_specific_capacity_mah_g"] == pytest.approx(1166.7)
    assert fes2["active_specific_capacity_mah_g"] == pytest.approx(894.0)


# --------------------------------------------------------------------------
# list_electrolyte_library
# --------------------------------------------------------------------------


def test_list_electrolyte_library_returns_eleven_entries():
    lib = tools.list_electrolyte_library()
    assert len(lib) == 11
    families = {entry["family"] for entry in lib}
    assert families == {"sulfide", "halide", "oxide", "polymer"}


def test_list_electrolyte_library_entries_are_jsonable():
    """Each entry must be a flat dict of JSON-friendly types so the MCP
    transport can serialize it without custom encoders."""
    import json
    lib = tools.list_electrolyte_library()
    json.dumps(lib)  # would raise if anything non-JSON-friendly leaked in


def test_list_electrolyte_library_density_field_matches_known_values():
    lib = tools.list_electrolyte_library()
    by_name = {e["name"]: e for e in lib}
    assert by_name["Li6PS5Cl"]["density_g_cm3"] == pytest.approx(1.64)
    assert by_name["LLZO"]["density_g_cm3"] == pytest.approx(5.01)
    assert by_name["PEO-LiTFSI"]["density_g_cm3"] == pytest.approx(1.30)
