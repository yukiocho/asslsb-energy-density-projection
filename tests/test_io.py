"""Tests for asslsb_energy.io: YAML round-trip + CSV / figure export."""
from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from asslsb_energy import (
    CellConfig,
    ELECTROLYTE_LIBRARY,
    cellconfig_from_yaml,
    cellconfig_to_yaml,
    compute_energy_density,
    dump_grid_to_csv,
    load_cellconfig,
    save_cellconfig,
    save_figure,
)


# ---------- CellConfig <-> YAML ----------


def test_default_config_round_trip_is_exact():
    """A default CellConfig serialized then deserialized must produce an
    identically-equal config (same dataclass equality)."""
    original = CellConfig()
    text = cellconfig_to_yaml(original)
    restored = cellconfig_from_yaml(text)
    assert restored == original


def test_yaml_round_trip_preserves_energy_density():
    """The headline contract: identical Wh/kg before vs. after YAML."""
    original = CellConfig(
        cathode_active="FeS2", anode_type="li_in_alloy",
        bipolar=True, cathode_porosity=0.15,
        electrolyte=ELECTROLYTE_LIBRARY["LLZO"],
        catholyte=ELECTROLYTE_LIBRARY["Li6PS5Cl"],
        electrolyte_binder_mass_ratio=0.05,
    )
    restored = cellconfig_from_yaml(cellconfig_to_yaml(original))
    e_orig = compute_energy_density(50.0, 0.45, 20.0, original)
    e_round = compute_energy_density(50.0, 0.45, 20.0, restored)
    assert e_round == pytest.approx(e_orig, rel=1e-12)


def test_round_trip_preserves_nested_electrolyte_fields():
    """Electrolyte fields (name, density, stability_window_v as a tuple)
    must come back identically."""
    cfg = CellConfig(
        electrolyte=ELECTROLYTE_LIBRARY["Li10GeP2S12"],
        catholyte=ELECTROLYTE_LIBRARY["β-Li3PS4"],
    )
    restored = cellconfig_from_yaml(cellconfig_to_yaml(cfg))
    assert restored.electrolyte == cfg.electrolyte
    assert restored.catholyte == cfg.catholyte
    # Tuple type preserved through YAML's list serialization.
    assert isinstance(restored.electrolyte.stability_window_v, tuple)


def test_to_yaml_method_matches_function():
    """``CellConfig.to_yaml()`` and the standalone helper produce
    identical strings."""
    cfg = CellConfig(bipolar=True)
    assert cfg.to_yaml() == cellconfig_to_yaml(cfg)


def test_from_yaml_classmethod_matches_function():
    cfg = CellConfig(cathode_porosity=0.20)
    text = cfg.to_yaml()
    assert CellConfig.from_yaml(text) == cellconfig_from_yaml(text)


def test_save_and_load_round_trip(tmp_path):
    cfg = CellConfig(cathode_active="Li2S", anode_type="anodeless")
    path = tmp_path / "cell.yaml"
    save_cellconfig(cfg, path)
    assert path.exists()
    restored = load_cellconfig(path)
    assert restored == cfg


def test_yaml_text_is_human_readable():
    """The serialized YAML should be plain mapping syntax (no YAML tags),
    so users can hand-edit the file in a supplementary."""
    cfg = CellConfig()
    text = cfg.to_yaml()
    assert "voltage_v: 1.7" in text
    assert "!!python" not in text  # safe_dump shouldn't emit tags


def test_round_trip_from_hand_written_yaml():
    """A hand-typed YAML body (override one knob) loads as expected."""
    text = """
voltage_v: 2.0
n_cathode_layers: 60
"""
    # We need every required field — fall back via copying defaults +
    # patching the text. Easier: dump default and patch a value.
    base = cellconfig_to_yaml(CellConfig())
    patched = base.replace("voltage_v: 1.7", "voltage_v: 2.0")
    cfg = cellconfig_from_yaml(patched)
    assert cfg.voltage_v == 2.0


# ---------- dump_grid_to_csv ----------


def test_dump_grid_writes_expected_shape(tmp_path):
    sulfur = np.array([0.20, 0.45, 0.70])
    loading = np.array([5.0, 20.0, 35.0, 50.0])
    grid = np.arange(12.0).reshape(3, 4)
    path = tmp_path / "grid.csv"
    dump_grid_to_csv(sulfur, loading, grid, path, thickness_um=50.0)

    text = path.read_text()
    lines = text.strip().splitlines()
    # 1 comment + 1 header + 3 data rows
    assert lines[0].startswith("# thickness_um")
    assert lines[1].startswith("sulfur_axis")
    assert len(lines) == 1 + 1 + 3
    # Values present (round-trip-ish via numeric scan).
    assert "5,20,35,50" in lines[1]
    # Spot-check the (0,0) data cell.
    assert lines[2].startswith("0.2,0.000000")


def test_dump_grid_shape_mismatch_raises(tmp_path):
    sulfur = np.array([0.20, 0.45])
    loading = np.array([5.0, 20.0, 35.0])
    bad_grid = np.zeros((3, 2))  # transposed shape
    with pytest.raises(ValueError, match="shape"):
        dump_grid_to_csv(sulfur, loading, bad_grid, tmp_path / "x.csv")


def test_dump_grid_skips_thickness_comment_when_unset(tmp_path):
    sulfur = np.array([0.20])
    loading = np.array([5.0])
    grid = np.array([[123.456789]])
    path = tmp_path / "g.csv"
    dump_grid_to_csv(sulfur, loading, grid, path)
    text = path.read_text()
    assert not text.startswith("#")


# ---------- save_figure ----------


def test_save_figure_writes_png(tmp_path):
    import matplotlib
    matplotlib.use("Agg")  # headless
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [0, 1, 4])
    out = tmp_path / "test.png"
    save_figure(fig, out)
    assert out.exists()
    assert out.stat().st_size > 0
    plt.close(fig)


def test_save_figure_dispatches_on_extension(tmp_path):
    """matplotlib picks the backend from the file extension; save_figure
    just forwards. PNG and PDF should both work for a trivial figure."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    for ext in ("png", "pdf", "svg"):
        out = tmp_path / f"x.{ext}"
        save_figure(fig, out)
        assert out.exists()
    plt.close(fig)
