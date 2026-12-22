# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""tools/printability_check.py on shapes with known answers: cylinder bore, 35 deg wedge, sphere cap, cone bore in both
build orientations, plate gap / wall thickness, and a closed internal void."""
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import trimesh

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("printability_check", ROOT / "tools" / "printability_check.py")
pc = importlib.util.module_from_spec(spec)
sys.modules["printability_check"] = pc
spec.loader.exec_module(pc)


def run(mesh, tmp_path, *extra, build="+z", axis="+z", limit=35.0, name="m"):
    stl = tmp_path / f"{name}.stl"
    mesh.export(stl)
    out = tmp_path / name
    s = pc.main([str(stl), "--build", build, "--axis", axis, "--limit", str(limit), "--out", str(out), "--no-plot",
                 "--samples", "4000", "--cache-dir", str(tmp_path / "cache"), *extra])
    patches = []
    import csv
    with open(str(out) + "_patches.csv", encoding="utf-8") as f:
        patches = list(csv.DictReader(f))
    return s, patches


def tube_x(r_in, r_out, L, n=720):
    """Closed tube along x (bore r_in, outer r_out)."""
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    def ring(r, x):
        return np.c_[np.full(n, x), r * np.cos(th), r * np.sin(th)]
    V = np.vstack([ring(r_out, 0), ring(r_out, L), ring(r_in, 0), ring(r_in, L)])
    oo0, oo1, ii0, ii1 = 0, n, 2 * n, 3 * n
    F = []
    for i in range(n):
        j = (i + 1) % n
        F += [(oo0 + i, oo0 + j, oo1 + j), (oo0 + i, oo1 + j, oo1 + i)]          # outer
        F += [(ii0 + i, ii1 + j, ii0 + j), (ii0 + i, ii1 + i, ii1 + j)]          # bore
        F += [(oo0 + i, ii0 + j, oo0 + j), (oo0 + i, ii0 + i, ii0 + j)]          # cap x = 0
        F += [(oo1 + i, oo1 + j, ii1 + j), (oo1 + i, ii1 + j, ii1 + i)]          # cap x = L
    m = trimesh.Trimesh(V, np.array(F), process=True)
    m.fix_normals()
    assert m.is_watertight and m.volume > 0
    return m


def revolve_z(profile, n=240):
    """Closed solid of revolution about z from a closed (r, z) polygon."""
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    P = np.asarray(profile, float)
    k = len(P)
    V = np.vstack([np.c_[r * np.cos(th), r * np.sin(th), np.full(n, z)] for r, z in P])
    F = []
    for a in range(k):
        b = (a + 1) % k
        for i in range(n):
            j = (i + 1) % n
            F += [(a * n + i, b * n + i, b * n + j), (a * n + i, b * n + j, a * n + j)]
    m = trimesh.Trimesh(V, np.array(F), process=True)
    m.fix_normals()
    assert m.is_watertight
    if m.volume < 0:
        m.invert()
    return m


def test_cylinder_bore_crown(tmp_path):
    R, Ro, L, lim = 5.0, 8.0, 20.0, 35.0
    s, P = run(tube_x(R, Ro, L), tmp_path, "--plate-tol", "0.001", build="+z", axis="+x", limit=lim)
    bore = [p for p in P if float(p["r_max_mm"]) < 6.0]
    outer = [p for p in P if float(p["r_min_mm"]) > 7.0]       # the two line-contact facets on the plate split it in two
    assert len(bore) == 1 and len(outer) == 2
    area_bore = L * R * math.radians(2 * lim)
    area_out = L * Ro * math.radians(2 * lim)
    assert float(bore[0]["area_mm2"]) == pytest.approx(area_bore, rel=0.02)
    assert float(bore[0]["span_mm"]) == pytest.approx(2 * R * math.sin(math.radians(lim)), rel=0.02)
    assert float(bore[0]["min_angle_deg"]) < 1.0
    assert sum(float(p["area_mm2"]) for p in outer) == pytest.approx(area_out, rel=0.03)
    assert float(outer[0]["span_mm"]) == pytest.approx(Ro * math.sin(math.radians(lim)), rel=0.05)     # each half hangs from the plate line
    assert s["wall_thickness"]["min_mm"] == pytest.approx(Ro - R, rel=0.03)


def test_wedge_limit_is_strict(tmp_path):
    a, W, D = 35.0, 10.0, 30.0
    ta = math.tan(math.radians(a))
    pts = [(x, y, z) for (x, z) in [(0, 0), (W, W * ta), (W, W * ta + 5), (0, W * ta + 5)] for y in (0, D)]
    m = trimesh.convex.convex_hull(np.array(pts, float))
    s_hit, P = run(m, tmp_path, limit=36.0, name="a")
    assert s_hit["below_limit_area_mm2"] == pytest.approx(W / math.cos(math.radians(a)) * D, rel=1e-3)
    assert float(P[0]["min_angle_deg"]) == pytest.approx(a, abs=0.05)
    assert float(P[0]["span_mm"]) == pytest.approx(W, rel=0.02)                   # horizontal width of the hanging face
    s_no, _ = run(m, tmp_path, limit=34.0, name="b")
    assert s_no["below_limit_area_mm2"] == 0.0


def test_sphere_cap(tmp_path):
    R, lim = 10.0, 35.0
    ball = trimesh.creation.icosphere(subdivisions=5, radius=R)
    ball.apply_translation([0, 0, R + 4.0])
    foot = trimesh.creation.box(extents=[4, 4, 3.0])        # separate body: gives the ball a clear underside, plate at z = 0
    foot.apply_translation([0, 0, 1.5])
    m = trimesh.util.concatenate([ball, foot])
    s, P = run(m, tmp_path, limit=lim)
    cap = 2 * math.pi * R**2 * (1 - math.cos(math.radians(lim)))
    assert s["below_limit_area_mm2"] == pytest.approx(cap, rel=0.03)
    assert float(P[0]["span_mm"]) == pytest.approx(2 * R * math.sin(math.radians(lim)), rel=0.03)
    assert len([p for p in P if float(p["area_mm2"]) > 10]) == 1


def cone_bore(half_angle=20.0, r0=5.0, ro=20.0, h=30.0):
    ta = math.tan(math.radians(half_angle))
    return revolve_z([(r0, 0), (ro, 0), (ro, h), (r0 + h * ta, h)])


def test_cone_bore_both_orientations(tmp_path):
    """Bore widens toward +z (the injector). Nozzle down: build +axis, bore faces up (self-supporting). Nozzle up: the
    bore is a ceiling at 90 - 20 = 70 deg from horizontal."""
    th, r0, ro, h = 20.0, 5.0, 20.0, 30.0
    m = cone_bore(th, r0, ro, h)
    s_dn, P_dn = run(m, tmp_path, build="nozzle_down", axis="+z", limit=75.0, name="dn")
    assert s_dn["below_limit_area_mm2"] == pytest.approx(0.0, abs=1e-6)
    s_up, P_up = run(m, tmp_path, build="nozzle_up", axis="+z", limit=75.0, name="up")
    r1 = r0 + h * math.tan(math.radians(th))
    slant = h / math.cos(math.radians(th))
    lateral = math.pi * (r0 + r1) * slant
    assert s_up["below_limit_area_mm2"] == pytest.approx(lateral, rel=0.01)
    assert float(P_up[0]["min_angle_deg"]) == pytest.approx(70.0, abs=0.3)
    assert P_up[0]["class"] == "bore"
    s_70, _ = run(m, tmp_path, build="nozzle_up", axis="+z", limit=65.0, name="up65")
    assert s_70["below_limit_area_mm2"] == pytest.approx(0.0, abs=1e-6)


def test_plate_gap_and_wall(tmp_path):
    a = trimesh.creation.box(extents=[20, 20, 3])
    a.apply_translation([0, 0, 1.5])
    b = trimesh.creation.box(extents=[20, 20, 3])
    b.apply_translation([0, 0, 6.0])
    m = trimesh.util.concatenate([a, b])
    s, _ = run(m, tmp_path)
    assert s["narrowest_gap"]["min_mm"] == pytest.approx(1.5, abs=0.02)
    assert s["wall_thickness"]["min_mm"] == pytest.approx(3.0, abs=0.02)


def test_enclosed_void(tmp_path):
    outer = trimesh.creation.icosphere(subdivisions=3, radius=10.0)
    inner = trimesh.creation.icosphere(subdivisions=3, radius=6.0)
    inner.invert()
    m = trimesh.util.concatenate([outer, inner])
    s, _ = run(m, tmp_path)
    assert s["n_enclosed_voids"] == 1
    assert s["enclosed_voids"][0]["volume_mm3"] == pytest.approx(inner.volume * -1, rel=0.01)
    assert s["wall_thickness"]["min_mm"] == pytest.approx(4.0, abs=0.3)      # facet flats sit inside the nominal radii
