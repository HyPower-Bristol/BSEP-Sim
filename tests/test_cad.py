# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Printable CAD from the config (bsep_sim/cad): parameters, checks on shapes with known answers, the model tree, the server tasks."""
import copy
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import trimesh
import yaml

from bsep_sim.cad import build, cache, checks, flow, params, preview, surfaces, tree, walls
from bsep_sim.engine.config import EngineConfig

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def CFG(tmp_path_factory, tca_split):
    """A layout whose channels split in two before both ends (the tca_split fixture), written to a file."""
    f = tmp_path_factory.mktemp("cad") / "tca_split.yaml"
    f.write_text(yaml.safe_dump(tca_split()), encoding="utf-8")
    return str(f)


@pytest.fixture(scope="module")
def P(CFG):
    return params.build_params(CFG)


def test_wall_tables_follow_the_sim(P):
    w = P["wall"]
    assert w["n9"] == 9 and w["helix_deg"] == 65.0
    assert abs(w["w"][0] - 3.5 * math.cos(math.radians(65.0))) < 1e-4      # normal width: 3.5 mm round the engine x cos 65 deg
    assert abs(w["clo"] - 1.0) < 1e-9 and abs(w["fillet"] - 0.2) < 1e-9
    z, r, t = np.array(w["z"]), np.array(w["r"]), np.array(w["t"])
    assert z[0] == 0 and abs(z[-1] - w["L"]) < 1e-4
    assert np.all(np.diff(z) > 0) and np.all(t == pytest.approx(0.805))
    # outer envelope clears the hot wall by liner + height + closeout along the normal at the barrel end
    assert w["ro"][0] == pytest.approx(r[0] + 0.805 + 3.0 + 1.0, abs=1e-3)
    assert P["frame"]["lefthand"] is True


def test_split_nose_position_by_hand(P):
    s = P["wall"]["split"]
    assert s["sn"] == pytest.approx((2 * s["b0"] + 2 * s["rn"] - s["W"]) / s["P"] * s["L"], rel=1e-12)
    # the split station is 23.8 mm upstream of the throat
    assert P["wall"]["x_throat_c"] - s["x_c"] == pytest.approx(2.9 * P["wall"]["r_t"], abs=1e-6)


def test_ring_areas_and_self_supporting_flanks(P):
    for name, n_ch in (("head_ring", 18), ("exit_ring", 18)):      # the tca_split layout splits before both ends
        g = P["parts"][name]
        need = 1.12 * n_ch * P["wall"]["w"][0] * 3.0
        assert g["area"] >= need - 1e-6
        cav = np.array(g["cavity"])
        assert cav[:, 0].max() - cav[:, 0].min() < 25
    e = P["parts"]["exit_ring"]["port"]
    assert abs(e["beta_deg"]) >= 45 and P["parts"]["head_ring"]["port"]["r"] > 0


def test_inlet_boss_end_is_domed_and_cut_flat_no_lower_than_the_exit_plane(P):
    g = P["parts"]["exit_ring"]
    ball = next(s for s in g["solids"] if s["kind"] == "ball")
    top = g["soft_axis"][6]      # the exit plane, where the blend has to have died out
    assert g["port"]["beta_deg"] < 0 and g["solids"][0]["chamfer"] > 0
    assert top <= ball["clip_p"][2] + 1e-3 and ball["clip_n"] == [0.0, 0.0, -1.0]


def _cone(half_deg_from_horizontal, tip_down, z0=0.0):
    m = trimesh.creation.cone(radius=10, height=10 * math.tan(math.radians(half_deg_from_horizontal)), sections=96)
    if tip_down:
        m.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
    m.apply_translation([0, 0, z0 - m.bounds[0][2]])
    return m.triangles.astype(np.float32)


def test_overhang_on_known_shapes():
    # tip up: no down-facing wall (the flat base lies on the plate); tip down: the wall is the overhang, at the cone's angle from horizontal
    assert checks.overhang(_cone(60, False), 45.0)["below_limit_mm2"] == 0.0
    steep = checks.overhang(_cone(60, True), 45.0)
    assert steep["below_limit_mm2"] == 0.0 and steep["min_angle_deg"] == pytest.approx(60.0, abs=1.0)
    shallow = checks.overhang(_cone(30, True), 45.0)
    assert shallow["below_limit_less_noise_mm2"] > 0 and shallow["min_angle_deg"] == pytest.approx(30.0, abs=1.0)
    # hand check: the down-facing area is the cone's lateral area pi r l
    assert shallow["down_area_mm2"] == pytest.approx(math.pi * 10 * math.hypot(10, 10 * math.tan(math.radians(30))), rel=0.01)


def test_tree_registry_and_server_tasks():
    t = tree.tree()
    names = [n["name"] for n in t["nodes"]]
    assert {"coupon_ring", "plate", "chamber", "nozzle", "head_ring", "exit_ring", "flange", "assembly"} <= set(names)
    from bsep_sim.server import tier3
    for k in ("cad_tree", "cad_part", "cad_engine"):
        assert k in tier3.TASKS and k in tier3.DESCRIPTIONS


def test_topology_ignores_zero_volume_specks(tmp_path):
    cube = trimesh.creation.box(extents=(10, 10, 10))
    cube.apply_translation([0, 0, 5])
    f = tmp_path / "cube.stl"
    cube.export(f)
    rep = dict(part="cube", stl=str(f), volume_mm3=1000.0, bbox_min=[-5, -5, 0], bbox_max=[5, 5, 10], seconds=0,
               topology=dict(watertight=True, open_edges=0, nonmanifold_edges=0, components=2, inner_shells=0, specks=1, component_volumes_mm3=[1000.0, -0.0]))
    rows = {r["name"]: r for r in checks.check(rep, dict(height=280, overhang_deg=45, min_wall=0.8))["rows"]}
    assert rows["one body"]["ok"] and rows["closed internal voids (trapped powder)"]["ok"]
    rep["topology"].update(component_volumes_mm3=[1000.0, 25.0], specks=0)
    rows = {r["name"]: r for r in checks.check(rep, dict(height=280, overhang_deg=45, min_wall=0.8))["rows"]}
    assert not rows["one body"]["ok"]


def test_ring_shell_has_no_flat_underside_outside_the_jacket(P):
    """Every downward-facing edge of a ring shell that sticks out past the jacket's outer wall is steeper than 44 deg (hand check: the skirt is a 45 deg line)."""
    w = P["wall"]
    z, ro = np.array(w["z"]), np.array(w["ro"])
    for name in ("head_ring", "exit_ring"):
        from shapely.geometry import Polygon
        from shapely.geometry.polygon import orient
        sh = np.array(orient(Polygon(P["parts"][name]["shell"]), 1.0).exterior.coords)[:-1]
        n = len(sh)
        checked = 0
        for i in range(n):
            a, b = sh[i], sh[(i + 1) % n]
            d = b - a
            ln = math.hypot(*d)
            if ln < 0.25:
                continue
            # polygon vertices run counter-clockwise: the outward normal is (dz, -dr)/len
            nz = -d[0] / ln
            if nz >= -1e-6:
                continue
            mid = 0.5 * (a + b)
            if mid[1] <= 0.0 or mid[0] < float(np.interp(mid[1], z, ro)):      # on the flange or inside the jacket wall
                continue
            incl = math.degrees(math.acos(min(1.0, -nz)))
            checked += 1
            assert incl >= 44.0, (name, mid, incl)
        assert checked > 0


# ---- engines without a channel split -------------------------------------------------------------------------------------------------------------------------
DEMO = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))


def _demo(**cooling):
    """The demo engine (24 unsplit channels at 30 deg whose width varies along the engine) as an EngineConfig, with changes to its cooling block."""
    d = copy.deepcopy(DEMO)
    d["cooling"][0].update(cooling)
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def NS():
    return params.build_params(_demo())


def test_no_split_engine_has_plain_channels(NS):
    w = NS["wall"]
    assert w["split"] is None and w["split_exit"] is None and w["n9"] == 24 and w["branches"] == [1, 1]
    # normal width from the config at both ends and the throat: width x cos 30 deg
    x = np.array(w["z"]) - w["x_throat_c"]
    c = math.cos(math.radians(30.0))
    assert w["w"][0] == pytest.approx(2.0 * c, abs=1e-3) and w["w"][-1] == pytest.approx(2.4 * c, abs=1e-3)
    assert float(np.interp(0.0, x, w["w"])) == pytest.approx(1.4 * c, abs=1e-3)
    # each ring carries 1.12 times the channels at its own end
    for name, width, height in (("head_ring", 2.0, 2.0), ("exit_ring", 2.4, 2.0)):
        assert NS["parts"][name]["area_req"] == pytest.approx(1.12 * 24 * width * c * height, rel=2e-3)
        assert NS["parts"][name]["area"] >= NS["parts"][name]["area_req"]


def test_ring_cavity_roof_has_no_flat_strip(NS, P):
    """Every edge of a ring cavity that faces up is a ceiling in the metal: none is flatter than 44 deg, the apex included."""
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    for par in (NS, P):
        for name in ("head_ring", "exit_ring"):
            c = np.array(orient(Polygon(par["parts"][name]["cavity"]), 1.0).exterior.coords)
            d = np.diff(c, axis=0)
            ln = np.hypot(*d.T)
            nz = -d[:, 0] / np.maximum(ln, 1e-12)      # counter-clockwise: the outward normal is (dz, -dr) / length
            roof = (nz > 1e-6) & (ln > 0.02)
            flat = roof & (np.degrees(np.arccos(np.clip(nz, -1, 1))) < 44.0)
            assert roof.any() and ln[flat].sum() < 0.05, (name, c[:-1][flat], ln[flat])


def test_straight_channels_have_no_helix():
    w = params.build_params(_demo(helix_deg=0.0))["wall"]
    assert max(abs(v) for v in w["Phi"]) == 0.0 and max(abs(v) for v in w["tb"]) == 0.0
    assert w["w"][0] == pytest.approx(2.0, abs=1e-3)


@pytest.mark.parametrize("change, words", [
    (lambda d: d.pop("cooling"), "add a `cooling` block"),
    (lambda d: d["structures"].pop("closeout_thickness"), "set `structures.closeout_thickness`"),
    (lambda d: d["cooling"][0].update(x_from="throat"), "from throat to exit"),
])
def test_config_that_cannot_be_drawn_says_why(change, words):
    d = copy.deepcopy(DEMO)
    change(d)
    cfg = EngineConfig.model_validate(d)
    assert any(words in w for w in params.unsupported(cfg))
    with pytest.raises(params.CadInputError, match="cannot be drawn"):
        params.build_params(cfg)


def test_missing_injector_refuses_the_plates_only():
    d = copy.deepcopy(DEMO)
    d.pop("injector")
    cfg = EngineConfig.model_validate(d)
    P = params.build_params(cfg)
    assert P["injector"] is None and P["parts"]["head_ring"]["area"] > 0
    with pytest.raises(params.CadInputError, match="no injector block"):
        tree.build_node(cfg, "injector_face")


# ---- the PicoGK build itself (needs .NET 9 and the PicoGK package) --------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def picogk(tmp_path_factory):
    d = build.doctor()
    if not d["ok"] or d["note"]:
        pytest.skip("the PicoGK toolchain is not installed: " + "; ".join([m["what"] for m in d["missing"]] + [d["note"]]))
    mp = pytest.MonkeyPatch()
    mp.setattr(tree, "OUT", tmp_path_factory.mktemp("cad_out"))
    yield
    mp.undo()


def _section(stl, z):
    """Outer area and the areas of the holes of a mesh cut at height z, mm2."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import polygonize
    V = checks.read_stl(stl).astype(float)
    h = V[:, :, 2] - z - 1e-4
    V, h = V[(h.min(1) < 0) & (h.max(1) >= 0)], h[(h.min(1) < 0) & (h.max(1) >= 0)]
    ends = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        cut = (h[:, i] < 0) != (h[:, j] < 0)
        t = np.where(cut, h[:, i] / np.where(cut, h[:, i] - h[:, j], 1.0), np.nan)
        ends.append(V[:, i, :2] + (V[:, j, :2] - V[:, i, :2]) * t[:, None])
    ends = np.round(np.stack(ends, 1), 4)
    seg = [e[~np.isnan(e[:, 0])] for e in ends]
    loops = sorted((Polygon(p.exterior).area for p in polygonize([LineString(s) for s in seg if len(s) == 2 and not np.array_equal(s[0], s[1])])), reverse=True)
    return loops


@pytest.mark.slow
@pytest.mark.parametrize("change, n_holes, cos_b", [
    ({}, 24, math.cos(math.radians(30.0))),
    (dict(helix_deg=0.0), 24, 1.0),
])
def test_built_ring_has_the_channels_of_the_config(picogk, change, n_holes, cos_b):
    """Hand check on the built mesh: a horizontal cut through the barrel has the config's channel count, and each hole has the area height x width round the engine."""
    r = tree.build_node(_demo(**change), "coupon_ring", voxel=0.2)
    assert r["ok"], [c for c in r["checks"] if not c["ok"]]
    loops = _section(r["stl"], 10.0)
    outer, bore, ch = loops[0], loops[1], loops[2:]
    assert len(ch) == n_holes
    # width round the engine = normal width / cos(angle at that radius), and the constant-pitch screw is steeper outside: 2.0 mm at the liner face, more at mid height
    rl = r_liner = math.sqrt(bore / math.pi) + 0.805
    rm = rl + 1.0
    tb = math.tan(math.acos(cos_b)) * rm / r_liner
    want = 2.0 * (2.0 * cos_b) * math.sqrt(1.0 + tb * tb)
    assert np.mean(ch) == pytest.approx(want, rel=0.03)
    assert np.ptp(ch) < 0.05 * want
    assert math.sqrt(outer / math.pi) == pytest.approx(rl + 2.0 + 1.5, abs=0.03)


@pytest.mark.slow
def test_built_chamber_is_sealed_and_backed_by_ribs_and_coolant(picogk):
    """The whole demo chamber on a coarse grid: no leak, no powder left behind, 24 channels, and no bare hot wall. The liner ring style shows the bare wall it is known for."""
    r = tree.build_node(_demo(), "assembly", voxel=0.4)
    rows = {c["name"]: c for c in r["checks"]}
    for k in ("watertight", "one body", "closed internal voids (trapped powder)", "coolant sealed from gas and outside", "powder can leave (mm3 left behind)", "channels open at every height",
              "hot wall with no ribs mm", "hot wall with no coolant mm"):
        assert rows[k]["ok"], rows[k]
    for k in ("min liner mm (mesh)", "min rib mm (mesh)", "min closeout mm (mesh)", "narrowest channel mm (mesh)"):      # 0.4 mm voxels cannot show a 0.8 mm limit
        assert rows[k]["state"] != "pass", rows[k]
    assert not r["ok"]
    assert min(v for _, v in r["sizes"]["liner"]["by_band"]) > 0.79         # 0.70 where the flange bore used to run on above the injector face

    # the same chamber with the channels choked over one voxel layer at x_c 219.6 mm and the liner 0.2 mm thinner over one at 242.4 mm, judged as the good one is
    P = params.build_params(_demo())
    B = json.loads(json.dumps(P))
    z, w, t = (np.array(P["wall"][k]) for k in ("z", "w", "t"))
    B["wall"]["w"] = np.where(np.abs(z - 219.6) < 0.2, 0.55, w).tolist()
    B["wall"]["t"] = np.where(np.abs(z - 242.4) < 0.2, t - 0.2, t).tolist()
    d = tree.OUT / "bad"
    d.mkdir()
    (d / "params.json").write_text(json.dumps(B), encoding="utf-8")
    stl = build.run_part(d / "params.json", "assembly", d, voxel=0.4)["stl"]
    bad = {c["name"]: c for c in tree.size_rows(P, tree.BY_NAME["assembly"], stl, 0.4)[0]}
    for k, at, most in (("narrowest channel mm (mesh)", 219.6, 0.75), ("min liner mm (mesh)", 242.4, 0.68)):
        assert bad[k]["state"] == "fail" and bad[k]["value"] < most, bad[k]
        assert float(re.search(r"x_c (\d+\.\d) mm", bad[k]["note"])[1]) == pytest.approx(at, abs=0.8)
    r = tree.build_node(_demo(), "assembly", voxel=0.4, over=dict(ring_style="liner"))
    # the two cavities are 19.2 and 21.2 mm tall by design, and the outlet bore passes behind the first 3.5 mm
    assert r["cover"]["no_rib_mm"] == pytest.approx(39.5, abs=2.0)


@pytest.mark.slow
def test_channels_that_split_toward_the_exit_are_counted_on_a_built_nozzle(picogk, tca_split):
    """9 channels that divide in two 2.7 throat radii past the throat. The built nozzle has 9 holes in a cut before the split and 18 in one after it, and the count passes."""
    P = params.build_params(EngineConfig.model_validate(tca_split()))
    sp, zc0 = P["wall"]["split_exit"], P["frame"]["zc0"]
    assert P["wall"]["n9"] == 9 and P["wall"]["branches"][1] == 2 and sp["x_c"] > P["wall"]["x_throat_c"]
    d = tree.OUT / "exit_split"
    d.mkdir()
    (d / "params.json").write_text(json.dumps(P), encoding="utf-8")
    stl = build.run_part(d / "params.json", "jacket_nozzle", d, voxel=0.2)["stl"]
    assert [len(_section(stl, zc0 + sp["x_c"] + dx)) - 2 for dx in (-5.0, 12.0)] == [9, 18]
    rows, sizes = tree.size_rows(P, tree.BY_NAME["nozzle"], stl, 0.2)
    r = next(c for c in rows if c["name"] == "channels open at every height")
    assert r["state"] == "pass", r


# ---- the mesh folder ------------------------------------------------------------------------------------------------------------------------------------------
def _fake_build(root, name, kb, used, pid=None):
    d = root / name
    cache.start(d)
    (d / "part.stl").write_bytes(b"0" * (kb * 1000))
    m = json.loads((d / cache.MARK).read_text(encoding="utf-8"))
    (d / cache.MARK).write_text(json.dumps(dict(m, used=used, pid=pid)), encoding="utf-8")
    return d


def test_cache_removes_the_oldest_builds_and_nothing_else(tmp_path, monkeypatch):
    root, outside = tmp_path / "out", tmp_path / "outside"
    outside.mkdir()
    _fake_build(outside, "elsewhere", 900, 1)
    monkeypatch.setenv("BSEP_CAD_CACHE_GB", "0.001")      # 1 MB
    a = _fake_build(root, "a_oldest", 400, 10)
    b = _fake_build(root, "b_running", 400, 20, pid=os.getpid())
    c = _fake_build(root, "c", 400, 30)
    d = _fake_build(root, "d_new", 400, 40)
    (root / "mine").mkdir()
    (root / "mine" / "keep.stl").write_bytes(b"0" * 5_000_000)      # not made by this feature: no marker
    try:
        (root / "link").symlink_to(outside / "elsewhere", target_is_directory=True)
    except OSError:
        pass
    assert cache.prune(root, keep=d) == ["a_oldest", "c"]
    assert not a.exists() and not c.exists() and b.exists() and d.exists()
    assert (root / "mine" / "keep.stl").exists() and (outside / "elsewhere" / "part.stl").exists()
    i = cache.info(root)
    assert i["builds"] == 2 and i["other_bytes"] == 5_000_000 and i["limit_bytes"] == 1_000_000
    # over the limit with only the current build left: it stays
    monkeypatch.setenv("BSEP_CAD_CACHE_GB", "0.0001")
    cache.used(b)
    assert cache.prune(root, keep=d) == ["b_running"] and d.exists()


def test_a_running_process_is_told_from_an_ended_one():
    """The size limit must never remove a build that another process is still writing."""
    p = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    try:
        assert cache._alive(os.getpid()) and cache._alive(p.pid)
    finally:
        p.communicate(b"\n")
    assert not cache._alive(p.pid)
    assert not cache._alive(None) and not cache._alive(0)


@pytest.mark.parametrize("v", ["0", "-1", "ten", "nan"])
def test_cache_limit_must_be_a_positive_number(monkeypatch, v):
    monkeypatch.setenv("BSEP_CAD_CACHE_GB", v)
    with pytest.raises(ValueError, match="BSEP_CAD_CACHE_GB"):
        cache.limit_bytes()


def test_failed_build_is_released(tmp_path, monkeypatch):
    monkeypatch.setattr(tree, "OUT", tmp_path)
    monkeypatch.setattr(tree._build, "run_part", lambda *a, **k: (_ for _ in ()).throw(build.ToolchainError("stopped")))
    with pytest.raises(build.ToolchainError):
        tree.build_node(_demo(), "plate")
    (e,) = cache.entries(tmp_path)
    assert e["pid"] is None and tree.held(_demo()) == {}


def test_doctor_without_dotnet_says_what_to_install(monkeypatch):
    def none():
        raise build.ToolchainError("no .NET SDK found")
    monkeypatch.setattr(build, "dotnet", none)
    d = build.doctor()
    assert not d["ok"] and any("install" in m["fix"].lower() and ".NET 9" in m["what"] for m in d["missing"])


def test_viewport_mesh_round_trip(tmp_path):
    m = trimesh.creation.icosphere(subdivisions=4, radius=10.0)
    m.export(tmp_path / "ball.stl")
    r = preview.write(tmp_path / "ball.stl", tmp_path / "ball.mesh")
    v, f, n = preview.read(tmp_path / "ball.mesh")
    assert (len(v), len(f)) == (r["vertices"], r["triangles"]) == (len(m.vertices), len(m.faces))
    assert np.allclose(np.linalg.norm(v, axis=1), 10.0, atol=1e-3)
    assert np.einsum("ij,ij->i", v, n).min() > 9.99      # normals point outward
    # clustered to 1 mm cells the ball keeps its volume within 2 %
    preview.write(tmp_path / "ball.stl", tmp_path / "small.mesh", cell=1.0)
    v, f, _ = preview.read(tmp_path / "small.mesh")
    assert len(f) < len(m.faces) and abs(np.einsum("ij,ij->i", v[f[:, 0]], np.cross(v[f[:, 1]], v[f[:, 2]])).sum() / 6) == pytest.approx(4 / 3 * math.pi * 1000, rel=0.02)


def test_subdivided_box_stays_sharp(tmp_path):
    m = trimesh.creation.box(extents=(10.0, 10.0, 10.0)).subdivide().subdivide()
    m.export(tmp_path / "box.stl")
    r = preview.write(tmp_path / "box.stl", tmp_path / "box.mesh", cell=0.5)
    v, f, n = preview.read(tmp_path / "box.mesh")
    assert r["vertices"] > len(m.vertices)
    assert np.allclose(np.abs(n), np.round(np.abs(n)), atol=1e-2)
    assert np.allclose(v.min(axis=0), -5.0, atol=1e-3) and np.allclose(v.max(axis=0), 5.0, atol=1e-3)
def test_noisy_surface_smoothed(tmp_path):
    m = trimesh.creation.icosphere(subdivisions=3, radius=10.0)
    m.vertices += np.random.RandomState(42).normal(scale=0.3, size=m.vertices.shape)
    m.export(tmp_path / "noisy.stl")
    preview.write(tmp_path / "noisy.stl", tmp_path / "noisy.mesh", cell=0.5)
    v, f, _ = preview.read(tmp_path / "noisy.mesh")
    orig_dev = np.std(np.linalg.norm(m.vertices, axis=1) - 10.0)
    smooth_dev = np.std(np.linalg.norm(v, axis=1) - 10.0)
    assert smooth_dev < orig_dev * 0.6
def test_thin_plate_does_not_collapse(tmp_path):
    m = trimesh.creation.box(extents=(20.0, 20.0, 1.0)).subdivide()
    m.export(tmp_path / "plate.stl")
    r = preview.write(tmp_path / "plate.stl", tmp_path / "plate.mesh", cell=0.5)
    v, f, n = preview.read(tmp_path / "plate.mesh")
    thickness = v[:, 2].max() - v[:, 2].min()
    assert abs(thickness - 1.0) < 0.1


def test_clustering_leaves_no_hole(tmp_path):
    trimesh.creation.torus(major_radius=10.0, minor_radius=0.6, major_sections=200, minor_sections=40).export(tmp_path / "torus.stl")
    v, f, _ = preview.cluster(tmp_path / "torus.stl", 1.0)          # cells wider than the tube, so it folds onto itself
    f = np.unique(v.round(5), axis=0, return_inverse=True)[1].ravel()[f]
    a, b = f.ravel(), f[:, [1, 2, 0]].ravel()
    assert np.array_equal(np.sort(a * len(v) + b), np.sort(b * len(v) + a))          # every edge is walked as often one way as the other


def test_file_route_serves_build_files_only(tmp_path, monkeypatch):
    from bsep_sim.server import cad_tasks, inputs
    monkeypatch.setattr(tree, "OUT", tmp_path / "out")
    d = _fake_build(tmp_path / "out", "one", 1, 1)
    (d / "build.log").write_text("log", encoding="utf-8")
    (tmp_path / "out" / "plain").mkdir()
    (tmp_path / "out" / "plain" / "x.stl").write_text("x", encoding="utf-8")
    (tmp_path / "secret.stl").write_text("x", encoding="utf-8")
    assert cad_tasks.cad_file("one", "part.stl") == d / "part.stl"
    for folder, name in (("one", "build.log"), ("one", cache.MARK), ("plain", "x.stl"), ("..", "secret.stl"), (".", "secret.stl"), ("one", "../../secret.stl"), ("one", "gone.stl"), ("", "x.stl")):
        with pytest.raises(inputs.InputError):
            cad_tasks.cad_file(folder, name)


def test_overhang_in_small_blocks_is_the_same(tmp_path, monkeypatch):
    """A plain tube with a ring-shaped void inside its wall. Reading the mesh in small blocks changes nothing."""
    def tube(r0, r1, z0, z1):
        m = trimesh.creation.annulus(r_min=r0, r_max=r1, height=z1 - z0, sections=720)
        m.apply_translation([0, 0, 0.5 * (z0 + z1)])
        return m.subdivide().subdivide()
    outer, void = tube(20.0, 24.7, 0.0, 30.0), tube(21.2, 23.2, 5.0, 25.0)
    void.invert()
    f = tmp_path / "tube.stl"
    trimesh.util.concatenate([outer, void]).export(f)
    V = checks.read_stl(f)
    whole = checks.overhang(V)
    monkeypatch.setattr(checks.blocks, "__defaults__", (1000,))
    small = checks.overhang(f)
    for k in ("down_area_mm2", "below_limit_mm2", "significant_mm2", "min_angle_deg"):
        assert small[k] == pytest.approx(whole[k])
    assert small["patches"][0]["area_mm2"] == pytest.approx(math.pi * (23.2 ** 2 - 21.2 ** 2), rel=1e-3)      # the flat ceiling of the void


def _extrude(poly, height):
    """Closed prism on a shapely polygon, holes included, from z = 0 to `height`. trimesh needs another library for the end faces, so they are triangulated here."""
    import shapely
    tri = [np.array(shapely.geometry.polygon.orient(t).exterior.coords)[:3] for t in shapely.constrained_delaunay_triangles(poly).geoms]
    lift = lambda q, z: np.column_stack([q, np.full(len(q), z)])
    faces = [lift(t[::-1], 0.0) for t in tri] + [lift(t, height) for t in tri]
    ring = shapely.geometry.polygon.orient(poly)
    for loop in (ring.exterior, *ring.interiors):
        c = np.array(loop.coords)
        for u, v in zip(c[:-1], c[1:]):
            lo, hi = lift(np.array([u, v]), 0.0), lift(np.array([u, v]), height)
            faces += [np.array([lo[0], lo[1], hi[1]]), np.array([lo[0], hi[1], hi[0]])]
    m = trimesh.Trimesh(**trimesh.triangles.to_kwargs(np.array(faces)))
    assert m.is_watertight and m.volume == pytest.approx(poly.area * height)
    return m


def _ribbed_tube(tmp_path, bare):
    """A tube of bore 20 and outer radius 26 with 12 straight channels (r 21 to 24, 15 deg wide) from z = 0 to 30, their ends capped 2 mm below the top. With `bare` the
    channels are joined into one ring over z = 5 to 10, and stop at z = 20."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    circ = lambda r: Point(0, 0).buffer(r, 180)

    def sector(a):
        t = np.radians(np.linspace(a - 7.5, a + 7.5, 31))
        return Polygon([(21 * math.cos(v), 21 * math.sin(v)) for v in t] + [(24 * math.cos(v), 24 * math.sin(v)) for v in t[::-1]])
    ch = unary_union([sector(30 * i) for i in range(12)])
    tube, full = circ(26).difference(circ(20)), circ(24).difference(circ(21))
    layers = [(0, 5, ch), (5, 10, full), (10, 20, ch), (20, 30, None)] if bare else [(0, 28, ch), (28, 30, None)]
    parts = []
    for a, b, void in layers:
        sec = tube if void is None else tube.difference(void)
        for g in getattr(sec, "geoms", [sec]):
            m = _extrude(g, b - a)
            m.apply_translation([0, 0, a])
            parts.append(m)
    f = tmp_path / f"ribs{int(bare)}.stl"
    trimesh.util.concatenate(parts).export(f)
    return f


def test_bare_hot_wall_is_flagged_where_ribs_or_coolant_are_missing(tmp_path):
    """Hand-made tubes: 12 channels of 15 deg at a 30 deg pitch pass, a 5 mm ring cavity without ribs and a 7.5 mm stretch without coolant are both measured."""
    z = np.linspace(0, 30, 61)
    one = np.ones(61)
    P = dict(frame=dict(zc0=0.0), wall=dict(n9=12, L=30.0, z=z, rl=21.0 * one, h=3.0 * one))
    q = checks.cover_check(_ribbed_tube(tmp_path, False), P)
    assert q["no_rib_mm"] == 0.0 and q["no_coolant_mm"] == 0.0 and q["solid_end_mm"] == pytest.approx(2.0, abs=0.5)
    # the void is 15 deg wide between straight sides that meet the 21 and 24 mm radii at the same angles
    assert q["widest_void_deg"] == pytest.approx(15.0, abs=0.1) and q["widest_metal_deg"] == pytest.approx(15.0, abs=0.1)
    # the largest ball in a sector 21 to 24 mm deep and 15 deg wide touches both arcs: 3.0 mm (the sides are 5.5 mm apart or more)
    W = walls.Wall(dict(P, wall=dict(P["wall"], r=20.0 * one, t=one, clo=2.0)))
    s = walls.sweep(checks.read_stl(_ribbed_tube(tmp_path, False)), W, 3.0, 25.0, 0.4)
    assert {n for c in s["count"] for n in c[1:]} == {12} and s["width"] == pytest.approx(3.0, abs=0.05)
    q = checks.cover_check(_ribbed_tube(tmp_path, True), P)
    assert q["no_rib_mm"] == pytest.approx(5.0, abs=0.5) and q["no_rib_at"][0] == pytest.approx((5.0, 10.0), abs=0.5)
    assert q["no_coolant_mm"] == pytest.approx(7.5, abs=0.5) and q["no_coolant_at"][0][0] == pytest.approx(20.0, abs=0.5)


LAYER = 0.4      # mm between the vertex rows of _cooled, one voxel layer of a 0.4 mm build


def _cooled(path, floor=None, roof=None, width=None, skin=None, closeout=1.2):
    """A cooled wall in the form a voxel build has: bore 20 mm, liner 1.0, 16 straight channels 1.6 mm wide and 2.0 mm deep, closeout 1.2, 40 mm tall, with a row of vertices
    every 0.4 mm. Each argument is (layer, change in mm) for one row of channel 5: the floor or roof moved outward, the width changed, or the outer surface moved outward there.
    `closeout` sets the closeout of the whole wall."""
    n, R = int(40 / LAYER) + 1, 23.0 + closeout
    zs = np.arange(n) * LAYER
    tris = []

    def grid(Q, flip):      # Q (rows, points round, 3), closed round
        a, b = Q[:-1], Q[1:]
        a1, b1 = np.roll(a, -1, axis=1), np.roll(b, -1, axis=1)
        T = np.concatenate([np.stack(q, axis=2).reshape(-1, 3, 3) for q in ((a, a1, b1), (a, b1, b))])
        tris.append(T[:, ::-1] if flip else T)

    def cap(ring, centre, up):
        nxt = np.roll(ring, -1, axis=0)
        T = np.stack([np.broadcast_to(centre, ring.shape), ring, nxt], axis=1)
        tris.append(T if up else T[:, ::-1])
    th = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    circ = lambda R, z: np.column_stack([R * np.cos(th), R * np.sin(th), np.full(len(th), z)])
    out = np.stack([np.stack([circ(R, z)]) for z in zs])[:, 0]
    if skin:
        k = np.abs(np.angle(np.exp(1j * (th - 2 * np.pi * 5 / 16)))) < 0.03
        out[skin[0], k, :2] *= (R + skin[1]) / R
    bore = np.stack([circ(20.0, z) for z in zs])
    grid(out, False)
    grid(bore, True)
    for row, up in ((0, False), (-1, True)):               # the two flat ends
        a, b = bore[row], out[row]
        a1, b1 = np.roll(a, -1, axis=0), np.roll(b, -1, axis=0)
        T = np.concatenate([np.stack([a, b, b1], axis=1), np.stack([a, b1, a1], axis=1)])
        tris.append(T if up else T[:, ::-1])
    for c in range(16):
        w, lo, hi = np.full(n, 1.6), np.full(n, 21.0), np.full(n, 23.0)
        if c == 5:
            for q, v in ((width, w), (floor, lo), (roof, hi)):
                if q:
                    v[q[0]] += q[1]
        u = np.linspace(-0.5, 0.5, 7)
        v = np.linspace(0, 1, 7)
        across = np.concatenate([u, np.full(5, 0.5), u[::-1], np.full(5, -0.5)])
        depth = np.concatenate([np.zeros(7), v[1:-1], np.ones(7), v[::-1][1:-1]])
        rows = np.arange(5, n - 5)                         # closed 2 mm from both ends
        x = lo[rows, None] + depth * (hi - lo)[rows, None]
        y = across * w[rows, None]
        a = 2 * np.pi * c / 16
        Q = np.stack([x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a), np.repeat(zs[rows, None], x.shape[1], axis=1)], axis=2)
        grid(Q, False)
        cap(Q[0], Q[0].mean(axis=0), False)
        cap(Q[-1], Q[-1].mean(axis=0), True)
    m = trimesh.Trimesh(**trimesh.triangles.to_kwargs(np.concatenate(tris)))
    assert m.is_watertight and m.volume == pytest.approx(math.pi * (R ** 2 - 20.0 ** 2) * 40 - 16 * 1.6 * 2.0 * 36, rel=2e-3)
    m.export(path)
    return path


def _cooled_rows(stl, voxel):
    """The size rows of that wall by name. The injector face is put at z = 3 mm and the exit plane at 37 mm, where the channels are open."""
    z = np.linspace(0, 34, 69)
    one = np.ones(69)
    wall = dict(z=z, L=34.0, x_throat_c=34.0, n9=16, clo=1.2, r=20 * one, t=one, h=2 * one, rl=21 * one, tb=0 * one, ends=dict(head_z=0.0, tan=1.19, exit_floor=33.0, exit_apex=32.0, past=0.0),
                split=None, split_exit=None, branches=[1, 1])
    P = dict(frame=dict(zc0=3.0), wall=wall, limits=dict(min_wall=0.8, min_channel=1.0))
    rows, _ = tree.size_rows(P, tree.Node("t", "engine", "t", "assembly", 0.25, ""), stl, voxel)
    return {r["name"].split(" (")[0].removesuffix(" mm"): r for r in rows}


@pytest.mark.parametrize("bad, row, value", [
    ({}, None, None),
    (dict(width=(47, -0.9)), "narrowest channel", 0.7),
    (dict(floor=(63, -0.4)), "min liner", 0.6),
    (dict(roof=(52, 0.6)), "min closeout", 0.6),
    (dict(skin=(33, -0.6)), "min closeout", 0.6),
])
def test_a_defect_one_voxel_layer_long_is_found(tmp_path, bad, row, value):
    """One row of vertices of one channel is out of place. Its row fails with the size put there, at the height it was put, and the other rows still pass."""
    rows = _cooled_rows(_cooled(tmp_path / "w.stl", **bad), 0.25)
    assert set(rows) == {"min liner", "min closeout", "min rib", "channels open at every height", "narrowest channel"}
    assert [k for k, r in rows.items() if r["state"] != "pass"] == ([row] if row else []), rows
    if row:
        (layer, _), = bad.values()
        assert rows[row]["state"] == "fail" and rows[row]["value"] == pytest.approx(value, abs=0.06)
        assert float(re.search(r"x_c (\d+\.\d) mm", rows[row]["note"])[1]) == pytest.approx(layer * LAYER - 3.0, abs=0.25)
    else:      # by hand: liner 1.0, closeout 1.19 at the corners of the flat roof, channel 1.6, rib 2 x 21.2 sin(pi / 16) - 1.6 at a tenth of the depth
        assert rows["min liner"]["value"] == pytest.approx(1.0, abs=2e-3) and rows["min closeout"]["value"] == pytest.approx(24.2 - math.hypot(23.0, 0.8), abs=5e-3)
        assert rows["narrowest channel"]["value"] == pytest.approx(1.6, abs=0.01) and rows["min rib"]["value"] == pytest.approx(2 * math.pi * 21.2 / 16 - 1.6, abs=0.02)


def test_a_thin_rib_and_a_blocked_channel_one_layer_long_are_found(tmp_path):
    """A channel so much wider on one row that 0.5 mm is left to each neighbour, and one closed to a slit there."""
    rib = 2 * math.pi * 21.2 / 16 - 1.6
    rows = _cooled_rows(_cooled(tmp_path / "a.stl", width=(40, 2 * (rib - 0.5))), 0.25)
    assert rows["min rib"]["state"] == "fail" and rows["min rib"]["value"] < 0.6 and rows["min liner"]["ok"]
    rows = _cooled_rows(_cooled(tmp_path / "b.stl", width=(40, -1.59)), 0.25)
    assert rows["narrowest channel"]["state"] == "fail" and rows["narrowest channel"]["value"] < 0.3


def test_a_closeout_thin_everywhere_fails(tmp_path):
    """A closeout of 0.25 mm in place of 1.2 mm over the whole wall is measured and fails. By hand 0.24 mm, at the corners of the flat channel roof."""
    r = _cooled_rows(_cooled(tmp_path / "w.stl", closeout=0.25), 0.25)["min closeout"]
    assert r["state"] == "fail" and r["value"] == pytest.approx(23.25 - math.hypot(23.0, 0.8), abs=5e-3)


def _split_wall(path, side, closed=None):
    """A wall of bore 20, liner 1.0, 2.0 mm deep channels and closeout 1.2, 34 mm tall, in layers of 0.25 mm. Eight straight channels 3.6 mm wide divide in two at 17 mm, toward
    the exit (side 1) or the injector (-1): a divider starts 0.4 mm on and widens from 0.5 to 2.4 mm over 10 mm. `closed` = (from, to), mm past the station, over which one
    branch of every pair is solid."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    circ = lambda r: Point(0, 0).buffer(r, 60)
    tube = circ(24.2).difference(circ(20))

    def slot(a, y0, y1):
        c, s = math.cos(a), math.sin(a)
        return Polygon([(x * c - y * s, x * s + y * c) for x, y in ((21, y0), (23, y0), (23, y1), (21, y1))])
    layers = []
    for i in range(136):
        s = side * ((i + 0.5) * 0.25 - 17.0)                   # past the station
        half = 0.5 * float(np.interp(s, [0.4, 10.4], [0.5, 2.4])) if s > 0.4 else 0.0
        wide = 1.8 + float(np.interp(s, [0.0, 10.0], [0.0, 1.2]))
        shut = closed is not None and closed[0] < s < closed[1]
        if layers and layers[-1][1:] == (half, wide, shut):
            layers[-1][0].append(i)
        else:
            layers.append(([i], half, wide, shut))
    tris = []
    for rows, half, wide, shut in layers:
        void = [slot(2 * math.pi * c / 8, *y) for c in range(8) for y in (((-wide, -half), (half, wide)) if half else ((-wide, wide),))[:1 if shut else 2]]
        sec = tube.difference(unary_union(void))
        for g in getattr(sec, "geoms", [sec]):
            m = _extrude(g, 0.25 * len(rows))
            m.apply_translation([0, 0, 0.25 * rows[0]])
            tris.append(m)
    trimesh.util.concatenate(tris).export(path)
    return path


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("closed", [None, (2.0, 9.0), (0.0, 17.0), (6.0, 6.5)])
def test_blocked_branches_of_split_channels_are_counted(tmp_path, side, closed):
    """The count expects 8 channels before the dividers and 16 after them. With one branch of every pair closed it fails, also where the closed stretch lies inside the 10 mm
    over which the dividers grow."""
    z = np.linspace(0, 34, 69)
    one = np.ones(69)
    wall = dict(z=z, m=z, L=34.0, x_throat_c=34.0, n9=8, clo=1.2, r=20 * one, t=one, h=2 * one, rl=21 * one, tb=0 * one, ends=None, split=None, split_exit=None,
                branches=[2 if side < 0 else 1, 2 if side > 0 else 1])
    wall["split" if side < 0 else "split_exit"] = dict(W=3.6, P=2.4, L=10.0, b0=1.2, rn=0.25, sn=0.4, x_c=17.0, m0=17.0)
    P = dict(frame=dict(zc0=0.0), wall=wall, limits=dict(min_wall=0.8, min_channel=1.0))
    rows = {r["name"]: r for r in tree.size_rows(P, tree.BY_NAME["chamber"], _split_wall(tmp_path / "s.stl", side, closed), 0.25)[0]}
    r = rows["channels open at every height"]
    assert r["state"] == ("fail" if closed else "pass"), r
    if closed:
        assert "8 channels" in r["note"] and "where 16 are drawn" in r["note"]


def test_a_coarse_mesh_is_not_checked_and_never_passes(tmp_path):
    f = _cooled(tmp_path / "w.stl")
    for voxel, wall, channel in ((0.25, "pass", "pass"), (0.3, "not checked", "pass"), (0.4, "not checked", "not checked"), (1.0, "not checked", "not checked")):
        rows = _cooled_rows(f, voxel) if voxel < 0.5 else {k: checks.size_row(k, 1.1, 0.8 if k != "narrowest channel" else 1.0, voxel) for k in ("min liner", "min rib", "min closeout", "narrowest channel")}
        assert {rows[k]["state"] for k in ("min liner", "min rib", "min closeout")} == {wall} and rows["narrowest channel"]["state"] == channel
        assert all(r["ok"] == (r["state"] == "pass") for r in rows.values())
    # a 0.31 mm rib fails at any voxel size, and there is no allowance under the limit
    assert checks.size_row("rib", 0.31, 0.8, 1.0)["state"] == "fail" and checks.size_row("rib", 0.75, 0.8, 0.2)["state"] == "fail"


def test_a_wall_at_its_limit_is_told_from_a_thin_one():
    """The demo's 0.80 mm liner reads 0.7994 on a 0.25 mm mesh: flat triangles with edges up to a voxel's diagonal take up to 0.25^2 / (4 x 12.6) = 0.0012 mm off the throat. That is no fail and no pass either."""
    chord = 0.25 ** 2 / (4 * 12.605)
    near, thin, over = (checks.size_row("min liner", v, 0.8, 0.25, chord=chord) for v in (0.79935, 0.7987, 0.8001))
    assert near["state"] == "not checked" and not near["ok"] and near["limit"] == 0.8 and near["note"].startswith("At the limit within the accuracy of the built part, 0.0012 mm")
    assert thin["state"] == "fail" and over["state"] == "pass"


def test_a_size_that_cannot_be_measured_is_shown_as_not_checked(tmp_path):
    """A solid tube has no channel faces to measure: every row is still there, and none of them passes."""
    f = tmp_path / "solid.stl"
    trimesh.creation.annulus(r_min=20.0, r_max=24.2, height=40.0, sections=360).apply_translation([0, 0, 20]).export(f)
    rows = _cooled_rows(f, 0.2)
    assert {k: r["state"] for k, r in rows.items()} == {"min liner": "not checked", "min closeout": "not checked", "min rib": "not checked", "channels open at every height": "fail",
                                                         "narrowest channel": "not checked"}
    assert not any(r["ok"] for r in rows.values())


def test_verdict_of_a_part_with_rows_not_checked():
    from bsep_sim.cad import cli
    rows = [checks.row("a", 1, 1, True), checks.row("b", None, 1, None)]
    assert cli.verdict(dict(checks=rows)) == "1 NOT CHECKED" and not all(r["ok"] for r in rows)
    assert cli.verdict(dict(checks=rows + [checks.row("c", 0, 1, False)])) == "1 CHECK FAILS, 1 NOT CHECKED"
    info = checks.row("overhang", 8156.94, None, True)         # no limit: nothing to pass, and not one of the checks that pass
    assert info["state"] == "for information" and info["ok"]
    assert cli.verdict(dict(checks=rows[:1] + [info])) == "every check passes (1)" and cli.verdict(dict(checks=[info])) == "nothing to check"


def test_a_deleted_mesh_is_built_again(tmp_path, monkeypatch):
    """A stand-in for the generator writes a report and a mesh. The report is used again only while its mesh is there."""
    gen = tmp_path / "gen.py"
    gen.write_text("import json, pathlib, sys\na = dict(zip(sys.argv[1::2], sys.argv[2::2]))\nd = pathlib.Path(a['--out'])\n(d / 'plate.stl').write_bytes(b'mesh')\n"
                   "n = d / 'runs'\nn.write_text(n.read_text() + 'x' if n.exists() else 'x')\n(d / 'plate.json').write_text(json.dumps(dict(stl=str(d / 'plate.stl'))))\n", encoding="utf-8")
    monkeypatch.setattr(build, "build", lambda: gen)
    monkeypatch.setattr(build, "dotnet", lambda: sys.executable)
    d = tmp_path / "out"
    runs = lambda: len((d / "runs").read_text(encoding="utf-8"))
    for _ in range(2):
        rep = build.run_part(tmp_path / "p.json", "plate", d, reuse=True)
    assert runs() == 1
    Path(rep["stl"]).unlink()
    assert Path(build.run_part(tmp_path / "p.json", "plate", d, reuse=True)["stl"]).is_file() and runs() == 2


def test_empty_mesh_and_small_overhangs_fail(tmp_path):
    lim = dict(height=300, overhang_deg=45, min_wall=0.8)
    f = tmp_path / "empty.stl"
    f.write_bytes(bytes(84))
    q = checks.check(dict(part="x", stl=str(f), topology={}), lim)
    assert not q["ok"] and [r["state"] for r in q["rows"] if r["name"] == "build height mm"] == ["fail"]
    from shapely.geometry import Polygon
    m = _extrude(Polygon([(-1, 0), (1, 0), (1, 8), (1.7, 8), (1.7, 10), (-1, 10)]), 1.2)       # a ledge of 0.7 x 1.2 mm = 0.84 mm2
    m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
    f = tmp_path / "ledge.stl"
    m.export(f)
    row = lambda v: next(r for r in checks.check(dict(part="x", stl=str(f), topology={}, volume_mm3=1, bbox_min=0, bbox_max=0, voxel_mm=v), lim)["rows"] if r["name"].startswith("overhang"))
    assert row(0.2)["value"] == pytest.approx(0.84) and row(0.2)["state"] == "fail"
    trimesh.creation.box((5, 5, 5)).export(f)
    assert row(0.2)["state"] == "pass" and row(0.4)["state"] == "not checked"


@pytest.mark.parametrize("name", ["../../x", "/etc/x", "..", "a/../../b", "C:\\x", ""])
def test_a_config_name_cannot_move_the_build_folder(tmp_path, monkeypatch, name):
    monkeypatch.setattr(tree, "OUT", tmp_path / "out")
    d = tree._key(dict(name=name), tree.BY_NAME["plate"], 0.2, None)[2]
    assert d.parent == tmp_path / "out" and d.resolve().parent == (tmp_path / "out").resolve() and ".." not in d.name


def test_a_result_from_older_checks_is_not_shown(tmp_path):
    (tmp_path / "a.stl").write_bytes(b"x")
    f = tmp_path / "result.json"
    f.write_text(json.dumps(dict(stl=str(tmp_path / "a.stl"), ok=True)), encoding="utf-8")
    assert tree._held(tmp_path) is None
    f.write_text(json.dumps(dict(stl=str(tmp_path / "a.stl"), ok=True, checker=tree.checker_hash())), encoding="utf-8")
    assert tree._held(tmp_path)["ok"]


def test_raster_volume_and_a_leak_that_a_watertight_check_misses(tmp_path):
    """A box with a closed inner void: the grid volume matches the hand value, and the void is separate from the outside until a hole is cut through the wall."""
    from scipy import ndimage
    outer, inner = trimesh.creation.box((20, 16, 12)), trimesh.creation.box((10, 8, 6))
    shell = trimesh.util.concatenate([outer, inner.copy()])
    shell.faces[len(outer.faces):] = shell.faces[len(outer.faces):, ::-1]
    metal, org = flow.raster(shell.triangles.view(np.ndarray), 0.25)
    assert metal.sum() * 0.25 ** 3 == pytest.approx(20 * 16 * 12 - 10 * 8 * 6, rel=0.02)
    lab, n = ndimage.label(~metal)
    mid = tuple(((np.zeros(3) - org) / 0.25).astype(int)[::-1])
    assert n == 2 and lab[mid] != lab[0, 0, 0]
    free = ~metal
    j, i = mid[1], mid[0]
    free[i:i + 4, j:j + 4, :] = True                       # a 1 mm square hole right through
    lab, n = ndimage.label(free)
    assert n == 1
    at = flow._way_out(free, [mid], org, 0.25)
    assert 5.0 <= abs(at[0]) <= 10.5 and abs(at[1]) < 1.5 and abs(at[2]) < 1.5       # in one of the two 5 mm long holes



def test_support_column_height_and_volume(tmp_path):
    """A 4 x 4 mm table top 2 mm thick on a 1 x 4 mm wall, 10 mm above the plate, overhangs by 1.5 mm each side: two flat strips of 6 mm2, columns 10 mm tall, 120 mm3."""
    from shapely.geometry import Polygon
    tee = Polygon([(-0.5, 0), (0.5, 0), (0.5, 10), (2, 10), (2, 12), (-2, 12), (-2, 10), (-0.5, 10)])
    m = _extrude(tee, 4.0)
    m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
    f = tmp_path / "tee.stl"
    m.export(f)
    s = checks.support(f, checks.overhang(f, 45.0, min_span=0.6))
    assert s["volume_mm3"] == pytest.approx(120.0, rel=0.01) and s["area_mm2"] == pytest.approx(12.0, rel=0.01)
    assert [p["on"] for p in s["patches"]] == ["plate", "plate"] and all(p["height_mm"] == pytest.approx(10.0, abs=0.01) for p in s["patches"])


# ---- rings outside the closeout -------------------------------------------------------------------------------------------------------------------------------
def test_outer_rings_leave_the_closeout_and_the_channels_whole(NS):
    """Default ring style: both cavities lie outside the closeout, the slots open inside them, and no passage crosses the channel ends in the flange."""
    w, e = NS["wall"], NS["wall"]["ends"]
    ro = lambda z: np.interp(z, w["z"], w["ro"])
    for name in ("head_ring", "exit_ring"):
        g = NS["parts"][name]
        c = np.array(g["cavity"])
        assert (c[:, 0] >= ro(c[:, 1]) - 0.01).all()
        assert g["area"] >= 1.12 * 24 * w["w"][0 if name == "head_ring" else -1] * 2.0 * 0.999
    assert e["past"] == 1.0 and e["exit_top"] == pytest.approx(w["L"] - 1.0)
    # the exit cavity's roof and the slot ceilings are one cone: otherwise a slot breaks through the ring roof
    top = max(NS["parts"]["exit_ring"]["cavity"], key=lambda v: v[1])
    assert e["exit_z"] - (top[0] - e["exit_r"]) * e["tan"] == pytest.approx(top[1], abs=0.02)
    # a slot passes 1.5 times its channel: height along the axis x normal width / cos(helix at the closeout) against 2.0 mm x the same width
    tb = math.tan(math.radians(30.0)) * w["ro"][0] / w["rl"][0]
    assert e["h_head"] == pytest.approx(1.5 * 2.0 * math.cos(math.atan(tb)), rel=1e-3)
    assert NS["flange"]["voids"] == []      # the outlet is beside the chamber (test_outlet.py): nothing is bored through the flange


def test_unknown_ring_style_is_refused():
    with pytest.raises(params.CadInputError, match="outer or liner"):
        params.build_params(_demo(), ring_style="inner")


# ---- STL from the analytic surfaces, and the command line -----------------------------------------------------------------------------------------------------
def test_surface_stl_volumes_match_the_hand_integrals(tmp_path):
    """gas = integral of pi r2 dx, liner = integral of 2 pi (r t + t2 / 2q) ds, channels = n w h ds / cos(helix at mid depth)."""
    from bsep_sim.engine.analysis import analyze, build_channels
    cfg = _demo()
    rows = {r["file"]: r for r in surfaces.export_stl(cfg, tmp_path)}
    con = analyze(cfg, run_regen=False).contour
    ch = build_channels(cfg.cooling[0], con)
    x = np.linspace(con.x_injector, con.x_exit, 8001)
    X, r = x * 1e3, np.array([float(con.radius(v)) for v in x]) * 1e3
    q = np.sqrt(1 + np.gradient(r, X) ** 2)
    t, h, w = (np.array([f(v) for v in x]) * 1e3 for f in (ch.wall, ch.height, ch.width))
    facet = 240 / (2 * math.pi) * math.sin(2 * math.pi / 240)
    assert rows["gas.stl"]["volume_mm3"] == pytest.approx(facet * np.trapezoid(math.pi * r ** 2, X), rel=1e-4)
    assert rows["liner.stl"]["volume_mm3"] == pytest.approx(facet * np.trapezoid(2 * math.pi * (r * t + t * t / (2 * q)) * q, X), rel=2e-3)
    face = r + t / q
    tb = math.tan(math.radians(30.0)) * (face + 0.5 * h / q) / face
    area = 24 * w * math.cos(math.radians(30.0)) * h * np.sqrt(1 + tb ** 2)
    assert rows["channels.stl"]["volume_mm3"] == pytest.approx(np.trapezoid(area * q, X), rel=5e-3)
    for f, n in (("gas.stl", 1), ("liner.stl", 1), ("channels.stl", 24)):
        m = trimesh.load(tmp_path / f)
        assert m.is_watertight and m.body_count == n and m.bounds[0][2] == pytest.approx(0.0, abs=0.01)


def test_uncooled_design_exports_the_gas_volume_only(tmp_path):
    d = copy.deepcopy(DEMO)
    d.pop("cooling")
    assert [r["file"] for r in surfaces.export_stl(EngineConfig.model_validate(d), tmp_path)] == ["gas.stl"]


def test_cad_command_lists_writes_parameters_and_refuses_bad_input(tmp_path, capsys):
    from bsep_sim.cli import main
    demo = str(ROOT / "configs" / "demo_3kN_40bar.yaml")
    assert main(["cad", demo]) == 0 and "exit_ring" in capsys.readouterr().out
    f = tmp_path / "p.json"
    assert main(["cad", demo, "--params", str(f), "--set", "flange_t=10", "ring_style=liner"]) == 0
    P = json.loads(f.read_text(encoding="utf-8"))
    assert P["frame"]["zc0"] == 10.0 and P["wall"]["ends"] is None
    capsys.readouterr()
    for extra, words in ((["--part", "nope"], "unknown part nope"), (["--part", "plate", "--voxel", "9"], "0.04 to 1"), (["--part", "plate", "--set", "bogus=1"], "NAME=VALUE")):
        assert main(["cad", demo] + extra) == 2 and words in capsys.readouterr().err


def test_surface_task_serves_its_files(tmp_path, monkeypatch):
    from bsep_sim.server import cad_tasks

    class Ctx:
        def progress(self, *a):
            pass
    monkeypatch.setattr(tree, "OUT", tmp_path)
    r = cad_tasks.cad_surfaces(_demo(), {}, Ctx())
    assert [f["file"] for f in r["files"]] == ["gas.stl", "liner.stl", "channels.stl"]
    folder, name = r["files"][0]["url"].split("/")[-2:]
    assert cad_tasks.cad_file(folder, name).stat().st_size == 84 + 50 * r["files"][0]["triangles"]


def test_a_built_part_offers_its_generator_parameters(tmp_path, monkeypatch):
    """The page's Parameters JSON link serves the file the generator read."""
    from bsep_sim.server import cad_tasks
    monkeypatch.setattr(tree, "OUT", tmp_path)
    d = _fake_build(tmp_path, "one", 1, 1)
    P, _ = params.write(_demo(), d / "params.json")
    u = cad_tasks._publish(dict(params_json=str(d / "params.json"), stl=str(d / "part.stl")))["urls"]["params"]
    got = json.loads(cad_tasks.cad_file(*u.split("/")[-2:]).read_text(encoding="utf-8"))
    assert got["wall"]["n9"] == 24 and got["name"] == P["name"]


# ---- the overhang view under Make -----------------------------------------------------------------------------------------------------------------------------
@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_overhang_view_shows_bad_angles_hot():
    """The colour scale of the Make view runs from 0 (a vertical wall, the coldest band) to the print limit (the hottest band), and flatter faces stay hottest.
    The overhang is from vertical, so a limit held as 35 deg from horizontal is 55."""
    src = (ROOT / "bsep_sim" / "web" / "cae" / "js" / "view.js").read_text(encoding="utf-8")
    fn = next(ln for ln in src.splitlines() if ln.strip().startswith("C.overhangRange"))
    band = next(ln for ln in src.splitlines() if ln.strip().startswith("const band = "))
    code = ("const C={},NB=()=>12,palN=n=>Array.from({length:n},(_,i)=>i),fieldCols=()=>palN(NB());" + fn + band +
            "const m={ranges:{roof:C.overhangRange({checks:[{name:'roof_min',min:35}]})}};"
            "console.log(JSON.stringify([m.ranges.roof,[0,30,45,55,70].map(a=>band('roof',a,m)),C.overhangRange(null)]))")
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    rng, bands, none = json.loads(out)
    # 12 bands over 55 deg: 30 deg is 30/55 of the way (band 6), 45 deg 45/55 (band 9)
    assert rng == [0, 55] and bands == [0, 6, 9, 11, 11] and none == [0, 55]


# ---- channels on a curved wall, and one slot for each branch ------------------------------------------------------------------------------------------------
def _built(P, name, part, voxel=0.2):
    d = tree.OUT / name
    d.mkdir()
    (d / "params.json").write_text(json.dumps(P), encoding="utf-8")
    return build.run_part(d / "params.json", part, d, voxel=voxel)["stl"]


def _arcs(seg, R, voxel=0.2):
    """Angles (rad) covered by each stretch of a circle of radius R that lies outside the metal, without the crumbs under half a voxel."""
    th, metal_first = walls._clean(*checks.crossings(seg, R), 0.5 * voxel / R)
    if not len(th):
        return th
    gap = np.diff(np.append(th, th[0] + 2 * np.pi))
    return gap[np.arange(len(gap)) % 2 == (1 if metal_first else 0)]


def _mean_width(V, P, x_c, n):
    """Mean width of n channels over their depth, square to the channel, from one level cut at x_c."""
    W = walls.Wall(P)
    z = x_c + P["frame"]["zc0"]
    rl, h, q = (float(v) for v in W.at(z, "rl", "h", "q"))
    seg = checks._slice(V, z)
    out = []
    for f in 0.1 + 0.8 * (np.arange(20) + 0.5) / 20:          # short of the floor and the ceiling, where the corners break up
        R = rl + f * h * q
        a = _arcs(seg, R)
        assert len(a) == n
        out.append(a.mean() * R * float(W.cos_channel(z, R)))
    return float(np.mean(out))


@pytest.mark.slow
@pytest.mark.parametrize("change, n", [({}, 24), (dict(helix_deg=60.0, n_channels=16), 16)], ids=["demo", "demo_60deg"])
def test_channel_width_square_to_the_channel_at_the_throat(picogk, change, n):
    """The config's width is measured square to the channel where the wall is curved along the meridian too."""
    P = params.build_params(_demo(**change))
    w = P["wall"]
    V = checks.read_stl(_built(P, f"throat_width_{n}", "jacket_nozzle"))
    x_c = w["x_throat_c"] + 0.5
    assert _mean_width(V, P, x_c, n) == pytest.approx(float(np.interp(x_c, w["z"], w["w"])), abs=0.05)


@pytest.mark.slow
def test_gas_wall_angle_rule_draws_the_throat_narrower(picogk):
    """The other angle rule leaves the wall's curvature out, so the same widths come out narrower at the throat. An unknown rule is refused."""
    with pytest.raises(params.CadInputError, match="angle_rule"):
        params.build_params(_demo(), angle_rule="face")
    P = params.build_params(_demo(helix_deg=60.0, n_channels=16), angle_rule="gas_wall")
    w = P["wall"]
    V = checks.read_stl(_built(P, "gas_wall", "jacket_nozzle"))
    x_c = w["x_throat_c"] + 0.5
    assert _mean_width(V, P, x_c, 16) < float(np.interp(x_c, w["z"], w["w"])) - 0.05


@pytest.mark.slow
def test_every_branch_has_its_own_passage_slot(picogk):
    """12 channels that divide in two toward the injector, ending on the face and opening through passage slots 0 to 3 above it: 24 openings."""
    P = params.build_params(_demo(helix_deg=60.0, n_channels=12, split_outside=[-2.9, 2.7]))
    w = P["wall"]
    assert w["branches"][0] == 2
    w["passage"] = dict(head_end=0.0, head_top=3.0, cham_head=0.45, cham_exit=0.0, exit_slot=2.5, tan=math.tan(math.radians(50.0)), into=0.6, cap=1.0, cap_out=2.0, top=2.8)
    V = checks.read_stl(_built(P, "passage_slots", "jacket_chamber"))
    z = 1.8 + P["frame"]["zc0"]
    rl, h, q = (float(v) for v in walls.Wall(P).at(z, "rl", "h", "q"))
    assert len(_arcs(checks._slice(V, z), rl + (h + w["clo"]) * q - 0.2)) == 24


def test_a_circle_that_grazes_a_channel_floor_is_followed():
    """A section segment whose ends lie outside the circle and whose middle dips inside crosses it twice. Missed, metal and void swapped, and the 2 kN example
    was given a rib of 0.0 mm (GitHub #431). By hand: the chord y = 9.9 meets the circle of radius 10 at x = +-sqrt(100 - 98.01) = +-1.41."""
    from bsep_sim.cad import checks
    ring = lambda r, n=90: np.stack([np.c_[np.cos(a), np.sin(a)] * r for a in (np.linspace(0, 2 * np.pi, n + 1)[:-1], np.linspace(0, 2 * np.pi, n + 1)[1:])], axis=1)
    box = np.array([[-3.0, 9.9], [3.0, 9.9], [3.0, 12.0], [-3.0, 12.0]])      # a channel in a wall from 8 to 14
    s = np.concatenate([ring(8.0), ring(14.0), np.stack([box, np.roll(box, -1, axis=0)], axis=1)])
    th, first = checks.crossings(s, 10.0)
    assert len(th) == 2 and np.degrees(th) == pytest.approx([90 - np.degrees(np.arcsin(0.141067)), 90 + np.degrees(np.arcsin(0.141067))], abs=0.01) and not first


def test_the_example_engines_leave_a_built_channel_over_its_limit():
    """A built channel comes out up to 0.02 mm narrower than drawn at the default voxel size (GitHub #431)."""
    from bsep_sim.engine import io
    for f in sorted((ROOT / "configs").glob("example_*kN*.yaml")):
        for c in io.load(f).cooling or []:
            for size in (c.width, c.height):
                assert min(v for v in (size.model_dump().values() if hasattr(size, "model_dump") else [size]) if v) >= 1.04e-3, f.name


def test_downloads_are_named_for_design_and_part(tmp_path, monkeypatch):
    """The stored names carry the parameter hash for the cache. The names offered to the reader do not."""
    from bsep_sim.server import cad_tasks

    def build(folder, node, *files):
        d = tmp_path / folder
        cache.start(d, config="demo 3kN", node=node)
        return [cad_tasks.download_name(d, f) for f in files]
    assert build("a_0123456789_surfaces", "surfaces", "gas.stl", "channels.stl") == ["demo_3kN_gas.stl", "demo_3kN_channels.stl"]
    assert build("b", "coupon_ring", "coupon_ring.stl", "params.json", "result.json") == ["demo_3kN_coupon-ring.stl", "demo_3kN_coupon-ring_parameters.json", "demo_3kN_coupon-ring_checks.json"]
    assert build("c", "chamber", "jacket_chamber.stl", "jacket_chamber_finish.stl") == ["demo_3kN_chamber.stl", "demo_3kN_chamber_finish.stl"]
    assert build("d", "assembly", "assembly.stl", "fittings.stl") == ["demo_3kN_assembly.stl", "demo_3kN_assembly_fittings.stl"]
    assert build("e", "fittings", "fittings.stl") == ["demo_3kN_fittings.stl"]


def test_a_part_is_judged_by_the_stricter_of_its_drawing_and_the_print_limit(tmp_path):
    """A cone on its tip hangs 53.1 degrees from vertical all round. The parts are drawn to 45, so a looser print limit (55) does not pass it, and a stricter one (30) is what fails it."""
    trimesh = pytest.importorskip("trimesh")
    m = trimesh.creation.cone(12, 9, sections=90)
    m.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
    m.export(tmp_path / "cone.stl")
    rep = dict(part="x", stl=str(tmp_path / "cone.stl"), topology=dict(watertight=True, components=1, inner_shells=0), voxel_mm=0.1, volume_mm3=1.0, bbox_min=[0] * 3, bbox_max=[1] * 3)

    def row(**limits):
        r = checks.check(rep, dict(height=280, overhang_deg=45, min_wall=0.8, **limits))["rows"]
        return next(x for x in r if x["name"].startswith("overhang area")), next(x for x in r if x["name"].startswith("down-facing"))
    a, b = row()
    assert not a["ok"] and "45 deg limit from vertical" in a["note"] and "stricter than the 55 deg print limit" in a["note"] and "largest overhang 53.1 deg" in a["note"]
    assert b["name"].startswith("down-facing area over 55 deg from vertical") and b["value"] == 0
    a, b = row(print_deg=60.0)      # 30 from vertical
    assert not a["ok"] and "30 deg limit from vertical" in a["note"] and "stricter than" not in a["note"] and b["value"] == 100


def test_the_design_print_limit_reaches_the_part_checks():
    lim = lambda roof: params.build_params(EngineConfig.model_validate(dict(copy.deepcopy(DEMO), **({"limits": {"roof_min": {"min": roof}}} if roof else {}))))["limits"]
    assert "print_deg" not in lim(None) and "print_deg" not in lim(35.0) and lim(50.0)["print_deg"] == 50.0 and lim(50.0)["overhang_deg"] == 45.0
