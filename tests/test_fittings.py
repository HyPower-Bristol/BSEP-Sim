# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import numpy as np
import pytest
import trimesh

from bsep_sim.cad import params
from bsep_sim.cad.fittings import (BODY_AF_IN, BSPP_MAJOR, HAND_TIGHT_IN, NPT_MAJOR, SIZES, THREADS, TPI, TUBE_NUT_AF_IN, bore, files, frame, maker, mesh, placed, plain,
                                   port, ports, rows, solid)
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]


def edges_shared_by_two(F):
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    return set(np.unique(e, axis=0, return_counts=True)[1]) == {2}


@pytest.mark.parametrize("thread", THREADS)
def test_plain_geometry(thread):
    lengths = []
    for size in SIZES:
        V, F = solid(size, thread)
        assert edges_shared_by_two(F)
        t = V[F]
        volume = np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6
        r, q = np.hypot(V[:, 1], V[:, 2]), port(size, thread)
        assert volume > 0 and r.min() == pytest.approx(bore(size) / 2)
        assert r[V[:, 0] < 0].max() < q["tap_d"] / 2 and -V[:, 0].min() < q["depth"]      # it goes into the tapped hole and stops short of its floor
        assert r.max() == pytest.approx(25.4 * max(BODY_AF_IN[size], TUBE_NUT_AF_IN[size]) / 3 ** 0.5, rel=1e-3)      # the corner of a hexagon by hand
        pos, norm = plain(size, thread)
        assert np.allclose(np.linalg.norm(norm, axis=1), 1.0, atol=1e-4)
        lengths.append(np.ptp(pos[:, 0]))
    assert lengths == sorted(lengths)


def test_tapping_drills_fit_the_threads():
    # NPT, ASME B1.20.1: pitch diameter E0 = D - (0.05 D + 1.1) p at the small end, E1 = E0 + L1 / 16 at the gauge plane, thread 0.8 p deep
    for i, size in enumerate(SIZES):
        D, p = NPT_MAJOR[size] / 25.4, 1 / TPI["NPT"][i]
        E0 = D - (0.05 * D + 1.1) * p
        small, gauge = E0 - 0.8 * p, E0 + HAND_TIGHT_IN[i] / 16 - 0.8 * p
        assert small < port(size, "NPT")["tap_d"] / 25.4 < gauge
        assert port(size, "NPT")["depth"] > 25.4 * (HAND_TIGHT_IN[i] + 4 * p)      # hand tight, three turns of the spanner and one to run out
        # BSPP, ISO 228-1: minor diameter = major - 1.280654 p, with up to 0.541 mm of tolerance
        minor = BSPP_MAJOR[size] - 1.280654 * 25.4 / TPI["BSPP"][i]
        assert minor < port(size, "BSPP")["tap_d"] < minor + 0.45


def test_a_half_inch_parallel_port_is_the_one_the_parts_had():
    q, d = port("1/2", "BSPP"), params.DEFAULTS
    assert (q["tap_d"], q["depth"], q["boss_R"]) == (d["inlet_tap_d"], d["inlet_tap_depth"], d["inlet_boss_R"])


def with_fittings(name="demo_3kN_40bar", **fits):
    cfg, _ = params.load_config(design_path(name))
    more = fits.pop("more", {})
    return type(cfg).model_validate(cfg.model_dump(exclude_none=True) | more | dict(fittings=fits))


@pytest.mark.parametrize("name,inlet,outlet", [("demo_3kN_40bar", ("1/4", "NPT"), ("3/4", "BSPP")), ("demo_3kN_40bar", ("3/4", "NPT"), ("1/4", "BSPP")),
                                               ("example_1kN_50bar", ("1/2", "BSPP"), ("3/8", "NPT"))])
def test_each_port_is_cut_for_its_own_fitting(name, inlet, outlet):
    m3 = pytest.importorskip("manifold3d")
    from bsep_sim.cad import outlet as ports_
    P = params.build_params(with_fittings(name, inlet=dict(size=inlet[0], thread=inlet[1]), outlet=dict(size=outlet[0], thread=outlet[1])))
    solid_ = lambda V, F: m3.Manifold(m3.Mesh64(vert_properties=np.asarray(V, float), tri_verts=np.asarray(F, np.uint64)))
    fits = {n: solid_(V, F) for n, V, F in placed(P)}
    assert set(fits) == {"inlet", "outlet"} and all(m.status() == m3.Error.NoError for m in fits.values())
    for ring, port_, (size, thread) in (("exit_ring", "inlet", inlet), ("head_ring", "outlet", outlet)):
        q, want = P["parts"][ring]["port"], port(size, thread)
        assert (q["tap_d"], q["depth"], q["fitting"]["port"]) == (want["tap_d"], want["depth"], port_)
        boss = solid_(*ports_.boss_mesh(P, ring))
        assert (fits[port_] ^ boss).volume() < 1.0      # screwed in: it touches the boss and cuts nothing
        # metal is left to cut the thread in: the bore printed through the tapped length is narrower than the hole for the tap
        face, d = np.asarray(q["face"]), np.asarray(q["axis"])
        bores = [v for v in P["parts"][ring]["voids"] if ring == "exit_ring" and np.dot(np.subtract(v["b"], face), d) > 0]
        assert all(v["r"] < want["tap_d"] / 2 for v in bores)
        ring_ = m3.Manifold.cylinder(want["depth"] - 1, q["major"] / 2 + 0.9, q["major"] / 2 + 0.9, 32) - m3.Manifold.cylinder(want["depth"] - 1, want["tap_d"] / 2 + 0.05, want["tap_d"] / 2 + 0.05, 32)
        R = np.column_stack([*frame(d)[1:], d])
        body = ring_.transform(np.column_stack([R, face - (want["depth"] - 0.5) * d]))
        assert (body - boss).volume() < (0.12 if ring == "head_ring" else 0.02) * body.volume()      # the passage of the outlet opens into the foot of its hole
    got = rows(P)
    assert [r["state"] for r in got] == ["pass", "pass", "for information"] * 2
    q["sweep_r"] += 3.0      # a longer spanner on the outlet meets the chamber
    assert [r["state"] for r in rows(P)][4] == "fail"


def test_speed_in_a_fitting_by_hand():
    cfg = with_fittings(inlet=dict(size="1/2"))
    from bsep_sim.cad.outlet import density
    from bsep_sim.engine.analysis import analyze
    k, res = cfg.cooling[0], analyze(cfg, run_regen=False)
    f = params.build_params(cfg)["parts"]["exit_ring"]["port"]["fitting"]
    v = (k.mdot or res.mdot_fuel * k.flow_fraction) / density(k) / (np.pi * (12.7e-3 - 3.2e-3) ** 2 / 4)
    assert f["speed"] == pytest.approx(v, abs=0.06) and f["head_bar"] == pytest.approx(0.5e-5 * density(k) * v ** 2, abs=0.01)


def test_only_ports_that_exist_get_a_fitting():
    both = dict(inlet=dict(size="1/2"), outlet=dict(size="1/2"))
    P = params.build_params(with_fittings(more=dict(collector=dict(route="manifold")), **both))
    assert [q["fitting"]["port"] for _, q in ports(P)] == ["inlet"]
    assert ports(params.build_params(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")) == []
    # coolant that runs with the gas enters at the injector end
    cfg = with_fittings(inlet=dict(size="3/4"))
    cfg.cooling[0].direction = "co"
    (ring, q), = ports(params.build_params(cfg))
    assert ring == "head_ring" and q["fitting"]["port"] == "inlet" and q["fitting"]["size"] == "3/4"


def test_fittings_part_needs_no_part_builder(tmp_path, monkeypatch):
    pytest.importorskip("manifold3d")
    from bsep_sim.cad import build, checks, tree
    from bsep_sim.server.cad_tasks import _publish
    monkeypatch.setattr(tree, "OUT", tmp_path)
    monkeypatch.setattr(build, "run_part", None)
    cfg = with_fittings(inlet=dict(size="1/2"), outlet=dict(size="3/8", thread="BSPP"))
    r = tree.build_node(cfg, "fittings")
    P = params.build_params(cfg)
    t = checks.read_stl(r["stl"])
    assert r["ok"] and len(t) == sum(len(F) for _, _, F in placed(P)) and r["preview"]["triangles"] > 1000
    files_ = _publish(dict(r))["urls"]
    assert all((Path(r["stl"]).parent / files_[k].split("/")[-1]).is_file() for k in ("stl", "preview", "result", "params"))
    assert np.allclose(t.reshape(-1, 3).max(0), r["bbox"][1], atol=1e-3) and tree.build_node(cfg, "fittings")["cached"]
    with pytest.raises(params.CadInputError, match="no fitting is chosen"):
        tree.build_node(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", "fittings")


def test_api_gives_the_checks_and_the_stl():
    pytest.importorskip("manifold3d")
    from fastapi.testclient import TestClient

    from bsep_sim.server.app import create_app
    cfg = with_fittings(inlet=dict(size="1/2")).model_dump(mode="json", exclude_none=True)
    with TestClient(create_app(workers=1, warm=False), base_url="http://127.0.0.1") as c:
        assert len(c.post("/api/fittings", json=dict(config=cfg)).json()["rows"]) == 3
        r = c.post("/api/fittings", json=dict(config=cfg, stl=True))
        assert r.status_code == 200 and (len(r.content) - 84) % 50 == 0
        cfg["fittings"]["inlet"]["file"] = "not-here.step"
        r = c.post("/api/fittings", json=dict(config=cfg))
        assert r.status_code == 400 and "not-here.step" in r.json()["error"]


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

    cfg = load_config(Path(__file__).parents[1] / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")[0]
    assert cfg.fittings is None      # off by default
    on = EngineConfig.model_validate(cfg.model_dump(exclude_unset=True) | dict(fittings=dict(inlet=dict(size="1/2"))))
    assert analyze(on, run_regen=False).perf == analyze(cfg, run_regen=False).perf


def test_a_port_with_no_fitting_follows_the_size_of_the_engine():
    """The bosses had one size on every engine, so they dwarfed the 1 kN one (GitHub #428). By hand: 3/8 has a bore of 7.1 mm, 39.6 mm2, so 12 m/s is 4.75e-4 m3/s."""
    from bsep_sim.cad.fittings import PLAIN, PLAIN_SPEED, plain_size
    area = {s: np.pi / 4 * (1e-3 * bore(s)) ** 2 for s in SIZES}
    for small, large in (("1/4", "3/8"), ("3/8", "1/2")):
        assert plain_size(0.999 * PLAIN_SPEED * area[small]) == small and plain_size(1.001 * PLAIN_SPEED * area[small]) == large
    assert plain_size(1.0) == PLAIN == "1/2"
    size = {}
    for name in ("demo_3kN_40bar", "example_1kN_50bar"):
        P = params.build_params(params.load_config(ROOT / "configs" / f"{name}.yaml")[0])
        size[name] = [P["parts"][r]["port"] for r in ("exit_ring", "head_ring")]
        for r, q in zip(("exit_ring", "head_ring"), size[name]):
            assert q["boss_R"] >= q["major"] / 2 + 1.0 or r == "head_ring" and P["parts"][r]["solids"][0]["r"] >= q["major"] / 2 + 1.0
    assert [q["size"] for q in size["demo_3kN_40bar"]] == ["1/2", "1/2"] and [q["size"] for q in size["example_1kN_50bar"]] == ["3/8", "3/8"]


@pytest.mark.parametrize("extra", [dict(isogrid=dict(pattern="iso")), dict(mount=dict(type="lugs"))])
def test_the_spanner_clears_ribs_and_mounts(extra):
    """GitHub #428: the check left them out. The ports move out to clear a rib pattern, and one that is too near fails."""
    c, _ = params.load_config(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    P = params.build_params(type(c).model_validate(c.model_dump(exclude_none=True) | dict(fittings=dict(inlet=dict(size="1/2"), outlet=dict(size="1/2"))) | extra))
    room = lambda: {r["name"]: r for r in rows(P) if "spanner" in r["name"]}
    assert all(r["state"] == "pass" for r in room().values()) and len(room()) == 2
    if "isogrid" in extra:
        P["isogrid"]["rib_h"] += 0.004      # taller ribs than the ports were placed for
        assert room()["outlet spanner room to the engine mm"]["state"] == "fail"


def test_a_final_print_is_forecast_and_refused_where_it_does_not_fit(monkeypatch):
    """GitHub #429. By hand: the inlet ring took 446 MB at 0.1 mm, four times its 111 MB at 0.2 mm."""
    from bsep_sim.cad import tree
    P = params.build_params(params.load_config(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")[0])
    ring = tree.BY_NAME["exit_ring"]
    fine, coarse = (tree.forecast(P, ring, h) for h in (0.1, 0.2))
    assert fine["stl_bytes"] == pytest.approx(446e6, rel=0.1) and coarse["stl_bytes"] == pytest.approx(111e6, rel=0.1)
    assert 4 < fine["seconds"] / coarse["seconds"] < 8 and tree.forecast(P, tree.BY_NAME["coupon_ring"], 0.1) is None
    slow = tree.forecast(P, ring, 0.1, dict(triangles=2.4e6, voxel_mm=0.2, seconds=3 * coarse["seconds"]))
    assert slow["measured"] and slow["seconds"] == pytest.approx(3 * fine["seconds"], rel=0.15) and slow["stl_bytes"] == pytest.approx(480e6, rel=0.01)
    monkeypatch.setattr(tree, "machine_bytes", lambda: 4e9)
    monkeypatch.setattr(tree._build, "run_part", lambda *a, **k: pytest.fail("built"))
    with pytest.raises(params.CadInputError, match="GB of memory and this machine has 4 GB"):
        tree.build_node(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", "assembly", voxel=0.1)


@pytest.mark.parametrize("part, voxel, seconds, triangles, gb", [
    ("chamber", 0.2, 296, 8370076, 1.58), ("chamber", 0.14, 531, 17132348, 3.04), ("nozzle", 0.2, 87, 2397696, 0.57), ("nozzle", 0.1, 290, 9655504, 2.22),
    ("head_ring", 0.2, 184, 2114576, 1.10), ("head_ring", 0.14, 413, 4317448, 2.65), ("head_ring", 0.1, 934, 8464840, 3.38),
    ("exit_ring", 0.2, 262, 2219668, 0.57), ("exit_ring", 0.1, 1785, 8908788, 2.76), ("flange", 0.15, 23, 2114088, 0.64), ("flange", 0.1, 28, 4745288, 1.54),
    ("assembly", 0.25, 319, 10102052, 3.31)])
def test_the_forecast_is_within_a_factor_of_two_of_builds_on_a_mac(part, voxel, seconds, triangles, gb):
    """Builds of the demo engine on GitHub's Mac, 31 Dec 2026 (tools/cad_sizes.py). The assembly had lugs, marks and isogrid on it."""
    from bsep_sim.cad import params, tree
    f = tree.forecast(params.build_params("tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"), tree.BY_NAME[part], voxel)
    for shown, built in ((f["seconds"], seconds), (f["stl_bytes"], 84 + 50 * triangles), (f["memory_bytes"], gb * 1e9)):
        assert 0.5 < shown / built < 2.0, (part, voxel, shown, built)
