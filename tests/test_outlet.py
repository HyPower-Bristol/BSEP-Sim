# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The fuel outlet in the CAD parts (bsep_sim.cad.outlet): the outside port and the built-in manifold, with the holes it needs in the injector face plate."""
import math
from pathlib import Path

import numpy as np
import pytest
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from bsep_sim.cad import body, checks, collector, flow, injector, outlet, params, plates

ROOT = Path(__file__).resolve().parents[1]
SEALS = [dict(name="chamber", mean_diameter=0.067, width=0.0025, depth=0.002), dict(name="outer", mean_diameter=0.0856, width=0.0015, depth=0.0015)]


def build(name="demo_3kN_40bar", seals=None, over=None, **coll):
    cfg, _ = params.load_config(ROOT / "configs" / f"{name}.yaml")
    d = cfg.model_dump(exclude_none=True)
    if coll:
        d["collector"] = coll
    if seals:
        d["injector"]["layout"]["seals"] = seals
    return params.build_params(type(cfg).model_validate(d), **(over or {}))


def test_section_by_hand():
    # side 4 mm: outer side 4 (1 - tan50/2) and area 4 x 4, as the square section
    s, t = 4.0, math.tan(math.radians(50.0))
    h = s * (1.0 - 0.5 * t)
    assert s * h + 0.5 * s * s * t == pytest.approx(s * s)
    (_, v0), (u1, _), (_, v2), (_, v3) = collector.section(s)
    assert (v0, u1) == (0.0, s) and v2 == pytest.approx(h) and (v3 - v2) / (s + 0.2) == pytest.approx(t)


def test_outside_port_stands_beside_the_chamber_on_a_lobe_of_the_flange():
    P = build()
    head, q = P["parts"]["head_ring"], P["parts"]["head_ring"]["port"]
    assert "manifold" not in P and P["flange"]["voids"] == []
    assert q["centre_r"] - q["r"] >= P["wall"]["ro"][0] and q["axis"] == [0.0, 0.0, 1.0]
    assert q["centre_r"] - P["defaults"]["inlet_tap_d"] / 2 >= P["wall"]["ro"][0] + P["defaults"]["ring_wall"] - 1e-3
    assert q["plug_r"] > P["defaults"]["inlet_tap_d"] / 2      # the sealing check closes the tapped hole with it: a narrower plug let the coolant past at the drill point
    assert head["solids"][0]["a"][2] < P["frame"]["zc0"]      # into the flange, or the voxels keep a seam that reads as an overhang
    assert [r["state"] for r in outlet.rows(P, "flange")] == ["pass", "pass", "for information"]
    lobe, boss = P["flange"]["solids"][0], head["solids"][0]
    assert P["flange"]["R"] == pytest.approx(P["flange"]["pcd"] + 1.5 * P["flange"]["bolt_d"], abs=1e-3) and lobe["r"] == boss["r"] + P["defaults"]["joint_blend"] and lobe["a"][:2] == boss["a"][:2]      # the rim keeps its size
    assert P["flange"]["bbox"][3] >= q["centre_r"] + lobe["r"] - 1e-3 and 0.0 < q["dp_bar"] < 5.0


@pytest.mark.parametrize("size", ["1/4", "1/2", "3/4"])
def test_a_spanner_can_turn_the_fitting_on_the_boss(size):
    cfg, _ = params.load_config(ROOT / "configs" / "demo_3kN_40bar.yaml")
    d = cfg.model_dump(exclude_none=True) | dict(fittings=dict(outlet=dict(size=size)))
    P = params.build_params(type(cfg).model_validate(d))
    q, f = P["parts"]["head_ring"]["port"], P["flange"]
    assert q["sweep_r"] == pytest.approx(outlet.spanner_radius(type(cfg).model_validate(d).fittings.outlet), abs=1e-3)
    assert q["centre_r"] - q["sweep_r"] >= q["wall_r"] + outlet.SPANNER_GAP - 1e-3 and f["bbox"][3] >= q["centre_r"] + P["parts"]["head_ring"]["solids"][0]["r"]
    assert [r["state"] for r in outlet.rows(P, "head_ring")] == ["pass", "pass", "for information"]
    q["centre_r"] -= outlet.SPANNER_GAP + 0.5      # the hex's turning circle meets the wall
    assert [r["state"] for r in outlet.rows(P, "head_ring")][1] == "fail"


@pytest.mark.parametrize("coll", [dict(), dict(passages=1), dict(passages=6, angle=5.0), dict(bore=0.006, side=0.008, side_end=0.004, passages=4)])
def test_manifold_meshes_print_and_line_up(coll):
    m3 = pytest.importorskip("manifold3d")
    P = build(route="manifold", **coll)
    m, zc0 = P["manifold"], P["frame"]["zc0"]
    add, cut = outlet.meshes(P, "assembly")
    assert [len(add), len(cut)] == [1, 1] and outlet.meshes(P, "flange")[0] == [] and outlet.meshes(P, "exit_ring") == ([], [])
    mk = lambda V, F: m3.Manifold(m3.Mesh64(vert_properties=np.asarray(V, float), tri_verts=np.asarray(F, np.uint64)))
    fluid = mk(*cut[0])
    assert fluid.status() == m3.Error.NoError and len(fluid.decompose()) == 1
    # every passage comes out of the flange face, where it is drawn
    holes = fluid.slice(0.0).to_polygons()
    assert len(holes) == m["passages"]
    mid = [np.asarray(h).mean(0) for h in holes]
    for a in m["angles_deg"]:
        want = m["r_pass"] * np.array([math.cos(math.radians(a)), math.sin(math.radians(a))])
        assert min(np.linalg.norm(c - want) for c in mid) < 0.05
    # flange, chamber wall and shell less the fluid: one body with no unsupported roof round the ring
    f, ro = P["flange"], P["wall"]["ro"][0]
    body = (m3.Manifold.cylinder(zc0, f["R"], f["R"], 360) + m3.Manifold.cylinder(30.0, ro, ro, 360) + mk(*add[0])) - fluid
    mesh = body.to_mesh64()
    T = np.asarray(mesh.vert_properties)[:, :3][np.asarray(mesh.tri_verts, np.int64)]
    assert len(body.decompose()) == 1 and checks.overhang(T, 45.0, z_from=zc0 + 0.1)["significant_mm2"] == 0.0
    assert all(r["ok"] for r in outlet.rows(P, "flange"))
    assert outlet.top(P) >= collector.section(m["side"], m["wall"])[3][1]


def test_topology_shape_is_refused_as_not_printable():
    pytest.importorskip("manifold3d")
    with pytest.raises(params.CadInputError, match="not printed"):
        build(route="manifold", version="topology")


def test_face_plate_refuses_a_groove_across_the_feed_holes():
    P = build("example_3kN_40bar_injector_cad", route="manifold")
    assert P["injector"] is None and "seal chamber" in P["injector_note"]


def test_face_plate_takes_the_fuel():
    m3 = pytest.importorskip("manifold3d")
    P = build("example_3kN_40bar_injector_cad", seals=SEALS, route="manifold")
    d, m = P["injector"], P["manifold"]
    f = d["feed"]
    assert len(f["holes"]) == m["passages"] and all(s["ok"] for s in f["seals"])
    for (x, y), a in zip(f["holes"], m["angles_deg"]):      # turned over about x: the same x, the opposite y
        assert (x, y) == pytest.approx((m["r_pass"] * math.cos(math.radians(a)), -m["r_pass"] * math.sin(math.radians(a))))
    assert f["width"] * (d["T"] - d["fuel"]["floor"]) >= math.pi * f["r"] ** 2 - 1e-9
    cut = None
    for V, F in injector.feed_meshes(d):
        one = m3.Manifold(m3.Mesh64(vert_properties=V, tri_verts=np.asarray(F, np.uint64)))
        assert one.status() == m3.Error.NoError and one.volume() > 0
        cut = one if cut is None else cut + one
    # the meshes cut from the plate are what the plate's own check draws
    for z in (0.5, d["T"] - 0.5):
        for x, y in f["holes"]:
            D = plates.Drawn(d, np.array([x, 0.7 * x]), np.array([y, 0.7 * y]))
            hit = D.feed(z) < 0
            assert hit[0] and hit[1] == (z > d["fuel"]["floor"])
    assert len(cut.slice(0.5).to_polygons()) == m["passages"]


def test_face_plate_without_outer_seal_fails_that_check():
    P = build("example_3kN_40bar_injector_cad", seals=SEALS[:1], route="manifold")
    assert [s["ok"] for s in P["injector"]["feed"]["seals"]] == [True, False]


def test_generator_knows_every_top_level_parameter():
    # Known.cs stops a build on a key it does not list, and the features drawn in Python are written at the top level
    known = (ROOT / "bsep_sim/cad/picogk/Known.cs").read_text(encoding="utf-8")
    root = known.split('Keys(root, "", "')[1].split('"')[0].split()
    assert set(build(route="manifold")) <= set(root)
    assert {"body", "isogrid", "mount", "engraving", "manifold"} <= set(root)


def test_scallops_leave_the_flange_under_the_boss():
    P = build()
    head = P["parts"]["head_ring"]
    (x, y), r = head["port"]["plug"][:2], head["solids"][0]["r"]
    spec = dict(ribs=None, scallop=0.015, fillet=0.003, temperature=None)
    V, _, _ = body.scallop_cut(P, spec, 0.6)
    in_flange = V[(V[:, 2] > 0.5) & (V[:, 2] < P["frame"]["zc0"] - 0.5)]
    assert body.scallop_depth(P, spec) > 5.0 and np.hypot(in_flange[:, 0] - x, in_flange[:, 1] - y).min() >= r


@pytest.mark.parametrize("size", ["1/4", "3/4"])
def test_the_passage_joins_the_ring_to_the_tapped_hole(size):
    m3 = pytest.importorskip("manifold3d")
    cfg, _ = params.load_config(ROOT / "configs" / "demo_3kN_40bar.yaml")
    P = params.build_params(type(cfg).model_validate(cfg.model_dump(exclude_none=True) | dict(fittings=dict(outlet=dict(size=size)))))
    head, q = P["parts"]["head_ring"], P["parts"]["head_ring"]["port"]
    section = orient(Polygon([(r, z + P["frame"]["zc0"]) for r, z in head["cavity"]]), 1.0)
    ring = m3.CrossSection([list(section.exterior.coords)[:-1]]).revolve(360)
    assert ring.volume() > 0
    passage, tap, drill = head["voids"]
    assert drill["b"][2] < tap["a"][2] + 1e-6 or drill["r"] <= tap["r"]
    water = ring
    for c in (passage, tap):
        v = np.subtract(c["b"], c["a"])
        n = np.linalg.norm(v)
        water += m3.Manifold.cylinder(n, c["r"], c["r"], 64).rotate((0.0, math.degrees(math.acos(v[2] / n)), 0.0)).translate(c["a"])
    assert len(water.decompose()) == 1
    run = np.hypot(passage["b"][0] - passage["a"][0], passage["b"][1] - passage["a"][1])
    assert math.degrees(math.atan2(passage["b"][2] - passage["a"][2], run)) >= 45.0
    assert passage["clip_n"] == [1.0, 0.0, 0.0] and passage["clip_p"][0] >= q["wall_r"] - 1e-3      # it starts behind the wall and is cut off there, so no tongue stands in the ring


@pytest.mark.parametrize("size", ["1/4", "1/2", "3/4"])
def test_the_passage_prints_and_the_leak_check_can_plug_it(size):
    """The head ring and flange as the generator adds them up: nothing round the passage overhangs, and the plug of the leak check parts the ring from the tapped hole."""
    m3 = pytest.importorskip("manifold3d")
    ndimage = pytest.importorskip("scipy.ndimage")
    cfg, _ = params.load_config(ROOT / "configs" / "demo_3kN_40bar.yaml")
    P = params.build_params(type(cfg).model_validate(cfg.model_dump(exclude_none=True) | dict(fittings=dict(outlet=dict(size=size)))))
    zc0, head, f = P["frame"]["zc0"], P["parts"]["head_ring"], P["flange"]
    q, wall = head["port"], head["port"]["wall_r"]

    def cyl(c):
        v = np.subtract(c["b"], c["a"])
        n = np.linalg.norm(v)
        m = m3.Manifold.cylinder(n, c["r"], c["r"], 96).rotate((0.0, math.degrees(math.acos(v[2] / n)), 0.0)).translate(c["a"])
        for k in ("clip", "clip2"):
            if k + "_n" in c:
                m = m.trim_by_plane(c[k + "_n"], float(np.dot(c[k + "_n"], c[k + "_p"])))
        return m

    def ring(key):
        section = orient(Polygon([(r, z + zc0) for r, z in head[key]]), 1.0)
        return m3.CrossSection([list(section.exterior.coords)[:-1]]).revolve(360)
    metal = ring("shell") + cyl(head["solids"][0]) + cyl(head["solids"][1]) + cyl(f["solids"][0]) + m3.Manifold.cylinder(zc0, f["R"], f["R"], 360) + m3.Manifold.cylinder(60.0, wall, wall, 360)
    metal = metal - ring("cavity") - cyl(head["voids"][0]) - cyl(head["voids"][1]) - m3.Manifold.cylinder(80.0, wall - 3.0, wall - 3.0, 360).translate((0.0, 0.0, -10.0))
    mesh = metal.to_mesh64()
    T = np.asarray(mesh.vert_properties)[:, :3][np.asarray(mesh.tri_verts, np.int64)]
    c = T.mean(axis=1)
    near = (c[:, 0] > wall + 1.0) & (np.abs(c[:, 1]) < 14.0)
    assert checks.overhang(T[near], 45.0, z_from=zc0 + 0.1)["significant_mm2"] == 0.0

    solid, org = flow.raster(T, 0.5)
    free = ~solid
    flow._plug(free, org, 0.5, q)
    lab, _ = ndimage.label(free)
    cell = lambda p: tuple(((np.asarray(p) - org) / 0.5).astype(int)[::-1])
    in_ring = lab[cell(flow._ring_point(head, zc0))]
    assert in_ring > 0 and lab[cell(np.add(q["plug"], (0.0, 0.0, 4.0)))] not in (0, in_ring)


def test_view_draws_the_boss_and_the_mount_check_stands_the_fitting_on_it():
    pytest.importorskip("manifold3d")
    from bsep_sim.cad import mounts
    P = build()
    q, zc0 = P["parts"]["head_ring"]["port"], P["frame"]["zc0"]
    V, F = outlet.boss_mesh(P)
    at = np.hypot(V[:, 0] - q["plug"][0], V[:, 1] - q["plug"][1])
    assert V[:, 2].max() == pytest.approx(q["z_face"])
    assert len(F) and (at < P["parts"]["head_ring"]["solids"][0]["r"] + 0.01).any()
    _, a, b, _ = mounts.obstacles(P, False, dict(outlet=(60.0, 14.0)))[0][-1]
    assert a == pytest.approx([q["z_face"] - zc0, q["centre_r"], 0.0]) and b - a == pytest.approx([60.0, 0.0, 0.0])


@pytest.mark.parametrize("size", ["1/4", "3/8", "1/2", "3/4"])
def test_no_narrow_slot_is_left_between_the_ring_and_a_small_boss(size):
    """A slot narrower than the joint blend was closed by it with a flat ceiling: 17 mm2 of overhang at 1/4 inch and 8 mm2 at 3/8, on GitHub's Mac."""
    cfg, _ = params.load_config(ROOT / "configs" / "demo_3kN_40bar.yaml")
    P = params.build_params(type(cfg).model_validate(dict(cfg.model_dump(exclude_none=True), fittings=dict(outlet=dict(size=size, thread="BSPP")))))
    head = P["parts"]["head_ring"]
    gap = head["port"]["centre_r"] - head["solids"][0]["r"] - max(v[0] for v in head["shell"])
    assert (len(head["solids"]) == 3) == ("soft_axis" in head) == (gap < P["defaults"]["joint_blend"]) == (size in ("1/4", "3/8"))
    if len(head["solids"]) == 3:
        (first, web), rc = head["solids"][1:], max(v[0] for v in head["shell"])
        run, rise = web["b"][0] - web["a"][0], web["b"][2] - web["a"][2]
        assert rise / run > 1.0                                    # steeper than 45 degrees
        under = web["a"][2] + (rc - web["a"][0]) * rise / run - web["r"] * math.hypot(rise, run) / run
        low = P["frame"]["zc0"] + min(v[1] for v in head["shell"] if v[0] > rc - 0.05)
        assert 0.0 <= under - low < 1.0                            # its underside carries on from the ring's slope
        assert first["b"][2] - web["b"][2] < 2 * web["r"]          # and no gap is left between the two sleeves


@pytest.mark.parametrize("name", ["demo_3kN_40bar", "showcase_4kN"])
def test_the_plug_of_the_inlet_bore_stands_clear_of_the_ring(name):
    """The 2 mm disc of the leak check fills the bore outside the ring cavity. Where it reached into the cavity, coolant passed round its edge and a sound engine was reported as leaking."""
    from shapely.geometry import Point
    P = build(name)
    g, zc0 = P["parts"]["exit_ring"], P["frame"]["zc0"]
    q, cavity = g["port"], Polygon(g["cavity"])
    d = np.array(q["axis"])
    u = np.cross(d, (1.0, 0.0, 0.0))
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    for s in (-1.0, 1.0):
        for t in np.radians(range(0, 360, 5)):
            x, y, z = np.array(q["plug"]) + s * d + q["r"] * (math.cos(t) * u + math.sin(t) * v)
            assert not cavity.contains(Point(math.hypot(x, y), z - zc0)), (x, y, z)
