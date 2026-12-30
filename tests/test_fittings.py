import numpy as np
import pytest
import trimesh

from bsep_sim.cad.fittings import SIZES, THREADS, files, maker, mesh, plain


def test_plain_geometry():
    lengths = []
    for size in SIZES:
        pos, norm = plain(size, "NPT")
        assert np.all(np.isfinite(pos))
        assert np.all(np.isfinite(norm))
        assert np.allclose(np.linalg.norm(norm, axis=1), 1.0, atol=1e-4)
        mask_body = (norm[:, 0] == 0) & (np.abs(norm[:, 1]) > 0.1)
        dot = pos[mask_body, 1] * norm[mask_body, 1] + pos[mask_body, 2] * norm[mask_body, 2]
        assert np.all(dot > 0)
        lengths.append(pos[:, 0].max() - pos[:, 0].min())

    assert lengths == sorted(lengths)


def test_unknown_size_raises():
    with pytest.raises(ValueError):
        plain("invalid", "NPT")
    with pytest.raises(ValueError):
        plain("1/4", "INVALID")


def test_maker_and_files(tmp_path, monkeypatch):
    monkeypatch.setenv("BSEP_FITTINGS_DIR", str(tmp_path))
    assert files() == []

    c_fat = trimesh.creation.cylinder(radius=8, height=20)
    c_fat.apply_translation([0, 0, 10])
    c_thin = trimesh.creation.cylinder(radius=5, height=20)
    c_thin.apply_translation([0, 0, 30])
    m = trimesh.util.concatenate([c_fat, c_thin])
    m.export(tmp_path / "connector.stl")

    assert files() == ["connector.stl"]

    pos, _ = maker("connector.stl", "1/4", "NPT")
    u_min = pos[:, 0].min()
    mask_low = pos[:, 0] < u_min + 3.0
    r_low = np.hypot(pos[mask_low, 1], pos[mask_low, 2]).max()
    assert r_low < 10.0


def test_maker_path_traversal(tmp_path, monkeypatch):
    monkeypatch.setenv("BSEP_FITTINGS_DIR", str(tmp_path))
    with pytest.raises(ValueError):
        maker("../x", "1/4", "NPT")


def test_flip_swaps_ends():
    m_norm = mesh("1/4", "NPT", flip=False)
    m_flip = mesh("1/4", "NPT", flip=True)
    assert m_norm["positions"] != m_flip["positions"]
    assert np.isclose(m_norm["u_min_mm"], m_flip["u_min_mm"])
    assert np.isclose(m_norm["u_max_mm"], m_flip["u_max_mm"])


def test_fittings_change_no_result():
    from pathlib import Path

    from bsep_sim.cad.params import load_config
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig

    cfg = load_config(Path(__file__).parents[1] / "configs" / "demo_3kN_40bar.yaml")[0]
    assert cfg.fittings is None      # off by default
    on = EngineConfig.model_validate(cfg.model_dump(exclude_unset=True) | dict(fittings=dict(inlet=dict(size="1/2"))))
    assert analyze(on, run_regen=False).perf == analyze(cfg, run_regen=False).perf
