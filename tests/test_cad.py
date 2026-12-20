# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Printable CAD from the config (bsep_sim/cad): parameters, checks on shapes with known answers, the model tree, the server tasks, and one real PicoGK
build (skipped where the .NET toolchain is not installed) compared with the test-print coupon."""
import math
from pathlib import Path

import numpy as np
import pytest
import trimesh

from bsep_sim.cad import checks, params, tree

ROOT = Path(__file__).resolve().parents[1]
CFG = "configs/e5_60bar_2kN_design.yaml"


@pytest.fixture(scope="module")
def P():
    return params.build_params(CFG)


def test_wall_tables_follow_the_sim(P):
    w = P["wall"]
    assert w["n9"] == 9 and w["helix_deg"] == 65.0
    assert abs(w["w"][0] - 1.5) < 1e-6                      # normal width: 3.549 mm round the engine x cos 65 deg
    assert abs(w["clo"] - 1.0) < 1e-9 and abs(w["fillet"] - 0.2) < 1e-9
    z, r, t = np.array(w["z"]), np.array(w["r"]), np.array(w["t"])
    assert z[0] == 0 and abs(z[-1] - w["L"]) < 1e-4
    assert np.all(np.diff(z) > 0) and np.all(t == pytest.approx(0.805))
    # outer envelope clears the hot wall by liner + height + closeout along the normal at the barrel end
    assert w["ro"][0] == pytest.approx(r[0] + 0.805 + 3.0 + 1.0, abs=1e-3)
    assert P["frame"]["lefthand"] is True


def test_split_shape_matches_the_coupon_tool(P):
    import sys
    sys.path[:0] = [str(ROOT / "tools")]
    from e5_channel_split import Shape
    s = P["wall"]["split"]
    sh = Shape(s["W"], s["P"])
    assert sh.sn == pytest.approx(s["sn"], rel=1e-12)
    # the split station is 23.8 mm upstream of the throat
    assert P["wall"]["x_throat_c"] - s["x_c"] == pytest.approx(2.9 * P["wall"]["r_t"], abs=1e-6)


def test_ring_areas_and_self_supporting_flanks(P):
    for name, n_ch in (("head_ring", 18), ("exit_ring", 9)):
        g = P["parts"][name]
        need = 1.12 * n_ch * 1.5 * 3.0
        assert g["area"] >= need - 1e-6
        cav = np.array(g["cavity"])
        assert cav[:, 0].max() - cav[:, 0].min() < 25
    e = P["parts"]["exit_ring"]["port"]
    assert abs(e["beta_deg"]) >= 45 and P["parts"]["head_ring"]["port"]["r"] > 0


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


needs_dotnet = pytest.mark.skipif(not (Path.home() / ".dotnet/dotnet").exists(), reason="no .NET SDK")


@needs_dotnet
@pytest.mark.skipif(not (ROOT / "cad/print_coupons/e5_chamber_section_full_1to1.stl").exists(), reason="printed-coupon STL is a generated file, not in the repository")
def test_coupon_ring_builds_and_matches_the_printed_coupon(tmp_path):
    res = tree.build_node(CFG, "coupon_ring", voxel=0.15, force=True)
    assert res["topology"]["watertight"] and res["topology"]["components"] == 1
    ref = trimesh.load(ROOT / "cad/print_coupons/e5_chamber_section_full_1to1.stl")
    assert res["volume_mm3"] == pytest.approx(ref.volume, rel=0.01)
    assert res["bbox"][1][2] == pytest.approx(20.0, abs=0.05)


def test_topology_ignores_zero_volume_specks(tmp_path):
    cube = trimesh.creation.box(extents=(10, 10, 10))
    cube.apply_translation([0, 0, 5])
    f = tmp_path / "cube.stl"
    cube.export(f)
    rep = dict(part="cube", stl=str(f), volume_mm3=1000.0, bbox_min=[-5, -5, 0], bbox_max=[5, 5, 10], seconds=0,
               topology=dict(watertight=True, open_edges=0, nonmanifold_edges=0, components=2, inner_shells=1, component_volumes_mm3=[1000.0, -0.0]))
    rows = {r["name"]: r for r in checks.check(rep, dict(height=280, overhang_deg=45, min_wall=0.8))["rows"]}
    assert rows["one body"]["ok"] and rows["closed internal voids (trapped powder)"]["ok"]
    rep["topology"]["component_volumes_mm3"] = [1000.0, 25.0]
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
