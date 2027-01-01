# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The injector plates (bsep_sim/cad/injector.py): drawn from the structured injector output only, refused when they cannot be built, and measured on the mesh."""
import copy
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

trimesh = pytest.importorskip("trimesh")
pytest.importorskip("shapely")

from bsep_sim.cad import build, injector, params, plates, tree  # noqa: E402
from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.injector import design  # noqa: E402

CONFIGS = Path(__file__).resolve().parents[1] / "configs"
EXAMPLE = yaml.safe_load((CONFIGS / "example_3kN_40bar_injector_cad.yaml").read_text(encoding="utf-8"))


def _cfg(change=lambda i: None):
    d = copy.deepcopy(EXAMPLE)
    change(d["injector"])
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def engine():
    return analyze(_cfg(), run_regen=False)


@pytest.fixture(scope="module")
def block(engine):
    return design.size(engine)["geometry"]


def _row(rows, name):
    return next(r for r in rows if r["name"] == name)


def test_heights_follow_the_injector_output(block):
    """Heights by hand from the block: nozzle, a 45 deg cone as tall as the step in radius, then a swirl chamber two inlet holes long with the inlets at its closed end."""
    d = injector.drawing(block)
    for key, base in (("fuel", 0.0), ("ox", 1.0)):
        e, q = block["element"][key], d[key]
        step = (e["swirl_chamber_d_mm"] - e["nozzle_bore_d_mm"]) / 2
        top = base + e["nozzle_length_mm"] + step + 2 * e["inlet_hole_d_mm"]
        assert (q["n1"], q["c1"]) == pytest.approx((base + e["nozzle_length_mm"], top))
        assert q["w_in"] + q["r_in"] == pytest.approx(top) and q["floor"] == pytest.approx(top - e["inlet_hole_d_mm"])
    assert d["ox"]["R_post"] == pytest.approx(block["element"]["ox"]["nozzle_bore_d_mm"] / 2 + 0.4)
    assert d["elements"] == [[p["x_mm"], p["y_mm"]] for p in block["elements"]] and d["T"] == 12.5 and d["R"] == 55.0
    assert d["status"] == "initial design" and all(r["ok"] for r in d["room"])


def test_nothing_but_the_block_is_read(block):
    """The drawing changes with the block and needs no config: scaled lengths give a scaled drawing."""
    g = copy.deepcopy(block)
    g["element"]["ox"]["nozzle_length_mm"] += 2.0
    a, b = injector.drawing(block), injector.drawing(g)
    assert b["ox"]["n1"] - a["ox"]["n1"] == pytest.approx(2.0) and b["top"] - a["top"] == pytest.approx(2.0) and b["fuel"] == a["fuel"]


def test_missing_sizes_are_named_and_only_the_plates_are_refused():
    P = params.build_params(CONFIGS / "demo_3kN_40bar.yaml")
    assert P["injector"] is None and P["parts"]["head_ring"]["area"] > 0
    for word in ("recess", "LOx post wall", "plate outer diameter", "plate thickness", "injector.layout"):
        assert word in P["injector_note"]
    with pytest.raises(params.CadInputError, match="not given"):
        tree.build_node(CONFIGS / "demo_3kN_40bar.yaml", "injector_face")


def test_a_sized_lox_nozzle_that_ends_inside_the_face_plate_is_refused():
    """The sized LOx nozzle is 9.28 mm. With 1 mm of recess it must be 11.5 mm to pass a 12.5 mm plate."""
    P = params.build_params(_cfg(lambda i: i.pop("external")))
    assert P["injector"] is None and "at least 11.50 mm long (it is 9.28 mm)" in P["injector_note"]


def test_measured_post_wall_and_swirl_chamber_reach_the_drawing(engine):
    """Values of a finished injector are drawn as given, and a swirl chamber wider than the element body is refused."""
    def ext(d, wall, inlet=3.2e-3):
        def f(i):
            i["external"].update(post_wall=wall)
            i["external"]["ox"].update(chamber_diameter=d, inlet_length=inlet)
        return injector.drawing(design.size(engine, inj=_cfg(f).injector)["geometry"])
    q = ext(6.8e-3, 0.35e-3)["ox"]
    assert q["R_vc"] == pytest.approx(3.4) and q["R_post"] - q["R_n"] == pytest.approx(0.35)
    with pytest.raises(ValueError, match="wall of the LOx swirl chamber is -0.03 mm and needs 1.00 mm: longer LOx inlets"):
        ext(9.1e-3, 0.35e-3)
    # inlets 1.773 mm long end 3.658 mm from the element axis, level with a chamber of 7.316 mm
    with pytest.raises(ValueError, match="wall of the LOx swirl chamber is 0.00 mm and needs 1.00 mm"):
        ext(7.316e-3, 0.4e-3, 1.7732e-3)


def test_given_inlets_that_leave_a_thin_chamber_wall_are_refused():
    """The sizing makes the inlets long enough for 1 mm of wall. A finished injector keeps the length it is given. By hand for inlets of two radii:
    hypot(2.320 + 0.879, 1.773) - 3.200 = 0.46 mm for LOx and hypot(3.741 + 0.779, 2.128) - 4.520 = 0.48 mm for the fuel."""
    assert params.build_params(_cfg(lambda i: i["external"].update(ox=dict(nozzle_length=12.0e-3), fuel={})))["injector_note"] is None
    note = params.build_params(_cfg(lambda i: i["external"].update(ox=dict(nozzle_length=12.0e-3, inlet_length=1.773e-3), fuel=dict(inlet_length=2.128e-3))))["injector_note"]
    assert "wall of the LOx swirl chamber is 0.46 mm" in note and "wall of the fuel swirl chamber is 0.48 mm" in note


def test_plates_of_a_size_that_cannot_be_right_are_refused(block):
    """A plate given in mm where metres are expected would send thousands of millions of voxels to the generator."""
    for change in (dict(plate_outer_d_mm=10000.0), dict(plate_outer_d_mm=300.1), dict(plate_outer_d_mm=float("nan"))):
        g = copy.deepcopy(block)
        g["face"].update(change)
        with pytest.raises(ValueError, match="at most 300 mm by 100 mm is drawn"):
            injector.drawing(g)
    g = copy.deepcopy(block)
    g["element"]["ox"]["nozzle_length_mm"] = 120.0
    with pytest.raises(ValueError, match="mm tall together"):
        injector.drawing(g)


def test_orifice_injector_is_refused_with_what_it_lacks():
    P = params.build_params(CONFIGS / "demo_3kN_40bar.yaml")
    assert P["injector"] is None
    g = dict(schema="bsep-injector-1", type="orifice", incomplete=["element positions", "hole length"])
    with pytest.raises(ValueError, match="bi-swirl coaxial type .coax_swirl. only, and this injector is of type orifice"):
        injector.drawing(g)
    with pytest.raises(ValueError, match="bsep-injector-2"):
        injector.drawing(dict(g, schema="bsep-injector-2"))


def test_every_other_injector_type_is_refused_by_name(engine):
    """The plates are drawn for one type. The other ten are refused with their name, and the rest of the engine is still drawn."""
    from typing import get_args

    from bsep_sim.injector.types import ElementType
    from test_injector_types import CASES as OTHERS, _config
    assert set(get_args(ElementType)) == {"coax_swirl", *OTHERS}
    for kind in OTHERS:
        with pytest.raises(ValueError, match=f"bi-swirl coaxial type .coax_swirl. only, and this injector is of type {kind}\\b"):
            injector.drawing(design.size(engine, inj=_config(kind).injector)["geometry"])
    d = copy.deepcopy(EXAMPLE)
    d["injector"] = _config("showerhead").injector.model_dump(exclude_none=True)
    P = params.build_params(EngineConfig.model_validate(d))
    assert P["injector"] is None and "of type showerhead" in P["injector_note"] and P["parts"]["head_ring"]["area"] > 0


def test_seal_groove_room(block):
    """A groove needs the smallest web (1 mm) to the chamber bore, the plate edge and the fuel manifold above it."""
    def rows(**s):
        g = copy.deepcopy(block)
        g["seals"] = [dict(dict(name="s", mean_d_mm=80.0, width_mm=3.0, depth_mm=2.0), **s)]
        return injector.plan(g)
    r_bore = block["face"]["chamber_bore_d_mm"] / 2
    d, ok = rows()
    assert _row(ok, "seal s: land inside the groove")["value"] == pytest.approx(38.5 - r_bore, abs=1e-3)
    assert all(r["ok"] for r in ok)
    # mean diameter 107 mm: outer edge at 55.0 mm, the plate edge
    assert not _row(rows(mean_d_mm=107.0)[1], "seal s: land outside the groove")["ok"]
    # mean diameter 64 mm: inner edge at 30.5 mm, inside the 30.9 mm bore
    assert not _row(rows(mean_d_mm=64.0)[1], "seal s: land inside the groove")["ok"]
    # under the manifold only the depth counts: the floor is d["fuel"]["floor"] above the face
    r = _row(rows(mean_d_mm=40.0, depth_mm=d["fuel"]["floor"] - 0.5)[1], "seal s: metal between the groove and the fuel manifold")
    assert not r["ok"] and r["value"] == pytest.approx(0.5, abs=1e-3)


def test_igniter_passage_clashes(block):
    """The igniter passage against the element bodies, the seal groove and the pressure port."""
    def rows(x, d=8.0):
        g = copy.deepcopy(block)
        g["ports"][0].update(x_mm=x, y_mm=0.0, d_mm=d)
        return injector.plan(g)[1]
    assert all(r["ok"] for r in rows(0.0))
    q = injector.plan(block)[0]
    x1 = block["elements"][0]["x_mm"]
    body = max(q["fuel"]["R_b"], q["ox"]["R_b"])
    r = _row(rows(x1 - body - 5.0), "igniter passage: flow width to the elements")       # the 4 mm bore and its 1 mm wall just touch the body
    assert r["value"] == pytest.approx(0.0, abs=1e-3) and not r["ok"]
    r = _row(rows(35.0), "igniter passage to seal chamber")                                # bore edge at 39 mm, groove from 38.5 mm
    assert r["value"] == pytest.approx(-0.5, abs=1e-3) and not r["ok"]
    r = _row(rows(20.0), "igniter passage to pressure port")                               # port at (20.785, 12), radii 4 and 1.5
    assert r["value"] == pytest.approx(math.hypot(0.785, 12.0) - 5.5, abs=1e-3)

    def ring(i):
        i["layout"].update(rings=[dict(n=6, radius=16.6e-3)], igniter=dict(radius=9.0e-3, diameter=8.0e-3))
    note = params.build_params(_cfg(ring))["injector_note"]
    assert "cannot be built" in note and "igniter" in note


def test_bore_and_metal_round_it_on_known_shapes():
    m = trimesh.creation.annulus(r_min=2.0, r_max=5.0, height=10.0, sections=360)
    V = np.array(m.triangles, np.float32)
    S = plates.Solid(V)
    a, b = (0, 0, -4.0), (0, 0, 4.0)
    shell = lambda R: [(a, b, 0.5, (), (R + 0.285, 0.0, 0.0))]
    assert S.hole(V, a, b, 2.0, shell(2.0)) == pytest.approx(4.0, abs=1e-3)
    assert S.hole(V, a, b, 2.2, shell(2.2)) == pytest.approx(4.0, abs=1e-3)       # narrower than drawn
    assert S.hole(V, a, b, 1.8, shell(1.8)) == pytest.approx(4.0, abs=1e-3)       # wider than drawn
    assert S.hole(V, a, b, 1.0, shell(1.0)) == pytest.approx(2 * 1.535)           # wider than the shell reaches
    assert S.hole(V, (3.5, 0, -4.0), (3.5, 0, 4.0), 1.0, []) == 0.0                 # solid
    assert S.post(V, a, b, 2.0, 5.0, 0.5) == pytest.approx(10.0, abs=1e-3)
    assert S.post(V, a, b, 5.5, 6.0, 0.5) == 0.0
    assert plates.enclosed(V, 0.0, 0.0, 2.5, [-3.0, 0.0, 3.0]) == 1.0
    assert plates.enclosed(V, 0.0, 0.0, 5.5, [0.0]) == 0.0
    assert 0.2 < plates.enclosed(V, 4.0, 0.0, 1.5, [0.0]) < 0.9                     # a circle that crosses the outer face


def _hand_volume(d, face):
    """Plate volume from the drawing: the disc, less manifold, grooves, ports, and the bores of each element."""
    from shapely.geometry import Point
    from shapely.ops import unary_union
    q = d["fuel" if face else "ox"]
    circ = lambda x, y, r: Point(x, y).buffer(r, 256)
    keep = unary_union([circ(x, y, q["R_b"]) for x, y in d["elements"]] + [circ(p["x"], p["y"], p["r_col"]) for p in d["ports"]])
    lo, hi = (0.0, d["T"]) if face else (d["T"], d["top"])
    v = math.pi * d["R"] ** 2 * (hi - lo) - circ(0, 0, d["R_manifold"]).difference(keep).area * (hi - q["floor"])
    v -= sum(math.pi * p["r"] ** 2 for p in d["ports"]) * (hi - lo)
    rn, rv, c = q["R_n"], q["R_vc"], q["c0"] - q["n1"]
    one = math.pi * (rn ** 2 * (q["n1"] - q["tip"]) + c / 3 * (rn ** 2 + rn * rv + rv ** 2) + rv ** 2 * (q["c1"] - q["c0"]))
    u = np.linspace(-q["r_in"], q["r_in"], 4001)
    side = lambda R: np.sqrt(np.maximum(R ** 2 - (q["R_in"] + u) ** 2, 0.0))
    one += q["n_in"] * np.trapezoid(2 * np.sqrt(np.maximum(q["r_in"] ** 2 - u ** 2, 0.0)) * (side(q["R_b"]) - side(rv)), u)
    if face:
        v -= sum(math.pi * (g["r1"] ** 2 - g["r0"] ** 2) * g["depth"] for g in d["grooves"])
        one += math.pi * (d["ox"]["R_post"] + d["post_fit"]) ** 2 * (d["T"] - q["c1"])
    else:
        one -= math.pi * q["R_post"] ** 2 * (d["T"] - q["tip"])
    return v - len(d["elements"]) * one


# ---- the checks of the built plates, on exact meshes made without PicoGK ----------------------------------------------------------------------------------------
def _cyl(x, y, z0, z1, r0, r1=None, n=180):
    import manifold3d
    return manifold3d.Manifold.cylinder(z1 - z0, r0, r0 if r1 is None else r1, n).translate((x, y, z0))


def _plate(d, kind, cut=(), add=()):
    """An exact mesh of one plate from cylinders and cones. `add` is joined to the good plate and `cut` is then taken away from it."""
    from functools import reduce
    U = lambda s: reduce(lambda a, b: a + b, s)
    face = kind == "injector_face"
    q, T, top = d["fuel" if face else "ox"], d["T"], d["top"]
    z0, z1 = (0.0, T) if face else (T, top)
    keep = U([_cyl(x, y, 0, 40, q["R_b"]) for x, y in d["elements"]] + [_cyl(p["x"], p["y"], 0, 40, p["r_col"]) for p in d["ports"]])
    void = [_cyl(0, 0, q["floor"], z1 + 1, d["R_manifold"]) - keep] + [_cyl(p["x"], p["y"], z0 - 1, z1 + 1, p["r"]) for p in d["ports"]]
    for x, y in d["elements"]:
        void += [_cyl(x, y, q["tip"] - 1, q["n1"] + 1e-3, q["R_n"]), _cyl(x, y, q["n1"], q["c0"], q["R_n"], q["R_vc"]), _cyl(x, y, q["c0"] - 1e-3, q["c1"], q["R_vc"])]
        void += [_inlet(d, kind, (x, y), k) for k in range(q["n_in"])]
        if face:
            void.append(_cyl(x, y, q["c1"] - 0.01, T + 1, d["ox"]["R_post"] + d["post_fit"]))
    solid = _cyl(0, 0, z0, z1, d["R"], n=360)
    if face:
        void += [_cyl(0, 0, -1, g["depth"], g["r1"], n=360) - _cyl(0, 0, -2, g["depth"] + 1, g["r0"], n=360) for g in d["grooves"]]
    else:
        solid += U([_cyl(x, y, q["tip"], T + 0.3, q["R_post"]) for x, y in d["elements"]])
    m = solid - U(void)
    m = m + U(add) if add else m
    return (m - U(cut) if cut else m)


def _inlet(d, kind, xy, k, r=None):
    q = d["fuel" if kind == "injector_face" else "ox"]
    a = math.atan2(xy[1], xy[0]) + 2 * math.pi * k / q["n_in"]
    leg = math.sqrt(q["R_b"] ** 2 - (q["R_in"] - q["r_in"]) ** 2) + 0.5
    m = _cyl(0, 0, 0, leg, r or q["r_in"], n=96).rotate((90, 0, 0))                   # now along -y
    return m.translate((q["R_in"], 0, q["w_in"])).rotate((0, 0, math.degrees(a))).translate((*xy, 0))


def _good(P):
    return {k: _plate(P["injector"], k) for k in ("injector_face", "injector_posts")}


@pytest.fixture(scope="module")
def plates_ok():
    pytest.importorskip("manifold3d")
    P = params.build_params(_cfg())
    return P, _good(P)


def _checked(P, meshes, name, out, monkeypatch, voxel=0.1, torn=None):
    """build_node with only the generator replaced: it hands over the given meshes. The plate `torn` loses one triangle."""
    def run_part(pj, part, d, voxel=0.2, **k):
        m = meshes[part].to_mesh()
        t = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts)[part == torn:], process=False)
        t.export(Path(d) / f"{part}.stl")
        return dict(part=part, stl=str(Path(d) / f"{part}.stl"), volume_mm3=float(t.volume), voxel_mm=voxel, seconds=0.0, bbox_min=t.bounds[0].tolist(), bbox_max=t.bounds[1].tolist(),
                    topology=dict(watertight=bool(t.is_watertight), open_edges=0, nonmanifold_edges=0, components=1, inner_shells=0))
    monkeypatch.setattr(tree, "OUT", out)
    monkeypatch.setattr(tree._build, "run_part", run_part)
    monkeypatch.setattr(tree._params, "build_params", lambda cfg, **k: P)
    r = tree.build_node("example", name, voxel=voxel)
    return r, {c["name"]: c for c in r["checks"]}


@pytest.mark.parametrize("name", ["injector_face", "injector_posts"])
def test_a_plate_as_drawn_passes_every_check(plates_ok, name, tmp_path, monkeypatch):
    P, good = plates_ok
    d = P["injector"]
    r, c = _checked(P, good, name, tmp_path, monkeypatch)
    assert r["ok"], [k for k in r["checks"] if not k["ok"]]
    assert r["volume_mm3"] == pytest.approx(_hand_volume(d, name == "injector_face"), rel=1e-3)
    want = {"openings in the hot face": 9, "openings in the back of the face plate": 9} if name == "injector_face" else {"LOx posts": 6, "open LOx posts": 6, "openings in the front of the post plate": 8, "openings in the back of the post plate": 3}
    # hot face: 6 nozzles, 2 passages, 1 groove. Back of the face plate: 6 post holes, 2 passages, the manifold
    assert {k: c[k]["value"] for k in want} == want
    assert c["annulus width mm (mesh)"]["value"] == pytest.approx(d["fuel"]["R_n"] - d["ox"]["R_post"], abs=2e-3)
    assert c["LOx side and fuel side separate, plates together"]["state"] == "pass"


def _bad(d):
    """name: (plate, cut, add, rows that must fail). Each was passed by the checks before, or is a variant of one that was."""
    el, fu, ox, T = d["elements"], d["fuel"], d["ox"], d["T"]
    F, L = "injector_face", "injector_posts"
    ring = lambda x, y, z0, z1, r0, r1: _cyl(x, y, z0, z1, r1) - _cyl(x, y, z0 - 1, z1 + 1, r0)
    a = math.radians(30.0)
    free = (13.0 * math.cos(a), 13.0 * math.sin(a))            # between two elements, inside both manifolds, clear of every wall
    BOTH = "LOx side and fuel side separate, plates together"
    g, wide = d["grooves"][0], fu["R_n"] - ox["R_post"] + 0.04                        # the bridge runs 0.02 mm into both walls
    bridge = _cyl(0, 0, 0, 0.25, 1.0, n=4).rotate((0, 0, 45)).scale((wide / math.sqrt(2), 0.15 / math.sqrt(2), 1.0)).translate((el[0][0] + (fu["R_n"] + ox["R_post"]) / 2, el[0][1], ox["tip"]))
    return {
        "5 of 6 LOx nozzles solid": (L, [], [_cyl(x, y, ox["tip"], ox["n1"], ox["R_n"] + 0.05) for x, y in el[:5]], ["LOx nozzle bore mm (mesh)", "open LOx posts"]),
        "one fuel nozzle solid": (F, [], [_cyl(*el[3], 0.0, fu["n1"], fu["R_n"] + 0.05)], ["fuel nozzle bore mm (mesh)", "openings in the hot face"]),
        "thin plug in one LOx nozzle": (L, [], [_cyl(*el[2], 7.03, 7.05, ox["R_n"] + 0.05)], ["LOx nozzle bore mm (mesh)"]),
        "5 of 6 fuel nozzles 2 mm oversize": (F, [_cyl(x, y, -1, fu["n1"], fu["R_n"] + 1.0) for x, y in el[1:]], [], ["fuel nozzle bore mm (mesh)", "annulus width mm (mesh)"]),
        "one LOx nozzle 0.2 mm oversize": (L, [_cyl(*el[4], 0, ox["n1"], ox["R_n"] + 0.1)], [], ["LOx nozzle bore mm (mesh)"]),
        "one LOx inlet 0.2 mm oversize": (L, [_inlet(d, L, el[1], 1, ox["r_in"] + 0.1)], [], ["LOx inlet hole mm (mesh)"]),
        "one fuel inlet solid": (F, [], [_inlet(d, F, el[5], 2, fu["r_in"] + 0.02) ^ ring(*el[5], 0, T, fu["R_vc"], fu["R_b"])], ["fuel inlet hole mm (mesh)"]),
        "no posts": (L, [ring(x, y, 0, T, 0.0001, 4.0) + _cyl(x, y, 0, T, 1.0) for x, y in el], [], ["LOx post outer diameter mm (mesh)", "LOx posts", "annulus width mm (mesh)"]),
        "a seventh through-bore": (L, [_cyl(*free, 0, 40, ox["R_n"])], [], ["openings in the front of the post plate", "LOx side closed in this plate", BOTH]),
        "no seal groove": (F, [], [ring(0, 0, 0, g["depth"], g["r0"] - 0.05, g["r1"] + 0.05) for g in d["grooves"]], ["openings in the hot face", "shape different from the drawing mm3"]),
        "seal groove 0.6 mm too shallow": (F, [], [ring(0, 0, g["depth"] - 0.6, g["depth"], g["r0"] - 0.05, g["r1"] + 0.05) for g in d["grooves"]], ["shape different from the drawing mm3"]),
        "posts 0.2 mm thinner": (L, [ring(x, y, 0, T, ox["R_post"] - 0.1, 4.0) for x, y in el], [], ["LOx post outer diameter mm (mesh)", "annulus width mm (mesh)"]),
        "posts fill the annulus": (L, [], [ring(x, y, ox["tip"], fu["n1"], ox["R_post"] - 0.1, fu["R_n"]) for x, y in el], ["LOx post outer diameter mm (mesh)", "annulus width mm (mesh)"]),
        "1 mm hole between the two manifolds": (L, [_cyl(*free, 0, 40, 0.5)], [], ["openings in the front of the post plate", "LOx side closed in this plate", BOTH, "shape different from the drawing mm3"]),
        "1 mm hole from the LOx manifold to the igniter passage": (L, [_cyl(0, 0, 0, 8, 0.5).rotate((0, 90, 0)).translate((0, 0, ox["floor"] + 1.0))], [], ["LOx side closed in this plate", BOTH, "igniter passage bore mm (mesh)"]),
        "1 mm hole from the fuel manifold to the hot face": (F, [_cyl(*free, -1, T + 1, 0.5)], [], ["openings in the hot face", "shape different from the drawing mm3"]),
        "0.1 mm skin over one fuel nozzle exit": (F, [], [_cyl(*el[3], 0.0, 0.1, fu["R_n"] + 0.05)], ["fuel nozzle bore mm (mesh)", "surface farthest from the drawing mm"]),
        "0.1 mm skin over one LOx nozzle tip": (L, [], [_cyl(*el[2], ox["tip"], ox["tip"] + 0.1, ox["R_n"] + 0.05)], ["LOx nozzle bore mm (mesh)", "surface farthest from the drawing mm"]),
        "all posts 0.25 mm short": (L, [ring(x, y, 0, ox["tip"] + 0.25, 0.0001, 4.0) for x, y in el], [], ["LOx post tip height mm (mesh)", "surface farthest from the drawing mm"]),
        "seal groove 0.3 mm too deep": (F, [ring(0, 0, -1, g["depth"] + 0.3, g["r0"], g["r1"])], [], ["seal chamber: groove depth mm (mesh)", "surface farthest from the drawing mm"]),
        "seal groove 0.25 mm too shallow": (F, [], [ring(0, 0, g["depth"] - 0.25, g["depth"] + 0.1, g["r0"] - 0.05, g["r1"] + 0.05)], ["seal chamber: groove depth mm (mesh)", "surface farthest from the drawing mm"]),
        "an extra groove 0.5 mm wide and 0.25 mm deep": (F, [ring(0, 0, -1, 0.25, 47.0, 47.5)], [], ["surface farthest from the drawing mm"]),
        "a bridge of 0.15 by 0.25 mm from a post to the nozzle wall": (L, [], [bridge], ["LOx post outer diameter mm (mesh)", "surface farthest from the drawing mm"]),
        "1 mm hole through one post wall": (L, [_cyl(0, 0, 0, 4, 0.5).rotate((0, 90, 0)).translate((*el[0], 9.0))], [], ["LOx nozzle bore mm (mesh)", "LOx side closed in this plate", BOTH]),
    }


CASES = ["5 of 6 LOx nozzles solid", "one fuel nozzle solid", "thin plug in one LOx nozzle", "5 of 6 fuel nozzles 2 mm oversize", "one LOx nozzle 0.2 mm oversize", "one LOx inlet 0.2 mm oversize",
         "one fuel inlet solid", "no posts", "a seventh through-bore", "no seal groove", "seal groove 0.6 mm too shallow", "posts 0.2 mm thinner", "posts fill the annulus",
         "1 mm hole between the two manifolds", "1 mm hole from the LOx manifold to the igniter passage", "1 mm hole from the fuel manifold to the hot face",
         "0.1 mm skin over one fuel nozzle exit", "0.1 mm skin over one LOx nozzle tip", "all posts 0.25 mm short", "seal groove 0.3 mm too deep", "seal groove 0.25 mm too shallow",
         "an extra groove 0.5 mm wide and 0.25 mm deep", "a bridge of 0.15 by 0.25 mm from a post to the nozzle wall", "1 mm hole through one post wall"]


@pytest.mark.parametrize("name", ["injector_face", "injector_posts"])
@pytest.mark.parametrize("torn", ["injector_face", "injector_posts"])
def test_with_one_open_mesh_no_plate_row_is_a_result(plates_ok, name, torn, tmp_path, monkeypatch):
    """One triangle missing from either plate. Rows on the mesh of the plates read Not checked, and the rows from the drawing stay."""
    P, good = plates_ok
    r, c = _checked(P, good, name, tmp_path, monkeypatch, torn=torn)
    room = {k["name"] + " mm" for k in P["injector"]["room"]}
    whole = {"watertight", "one body", "closed internal voids (trapped powder)", "build height mm"}
    mesh = [k for k in r["checks"] if k["name"] not in room | whole and k["limit"] is not None]
    assert len(mesh) > 12 and {k["state"] for k in mesh} == {"not checked"} and all("is not closed" in k["note"] for k in mesh)
    assert all(c[k]["state"] == "pass" for k in room) and not r["ok"]
    assert (c["watertight"]["state"] == "fail") == (name == torn)


def test_an_open_mesh_is_found_from_its_triangles():
    V = np.array(trimesh.creation.annulus(r_min=2.0, r_max=5.0, height=10.0, sections=60).triangles, np.float32)
    flipped = V.copy()
    flipped[7] = flipped[7][::-1]
    moved = V.copy()
    moved[3, 0, 0] = np.nextafter(moved[3, 0, 0], np.float32(9.0))
    assert plates.closed(V) and plates.closed(V[::-1]) and plates.closed(np.concatenate([V, V + 20.0]))
    assert not any(plates.closed(T) for T in (V[1:], V[:-1], flipped, moved, np.concatenate([V, V[:1]]), V[:0]))


@pytest.mark.parametrize("off, ok", [(0.09, True), (0.11, False)])
def test_the_surface_may_lie_a_tenth_of_a_millimetre_off(plates_ok, off, ok, tmp_path):
    """A 0.3 mm wide pit in the hot face, a plate that much smaller in radius and one that much thinner: the distance is read to 0.005 mm."""
    d = plates_ok[0]["injector"]
    f = math.radians(30.0)
    for cut in (_cyl(13.0 * math.cos(f), 13.0 * math.sin(f), -1, off, 0.15, n=24), _cyl(0, 0, -1, 40, 60.0, n=360) - _cyl(0, 0, -2, 41, d["R"] - off, n=360), _cyl(0, 0, d["T"] - off, 40, 60.0)):
        m = _plate(d, "injector_face", [cut]).to_mesh()
        V = np.asarray(m.vert_properties)[:, :3][np.asarray(m.tri_verts)].astype(np.float32)
        v = plates.surface(V, d, "injector_face")[0]
        assert v == pytest.approx(off, abs=5e-3) and (v <= plates.OFF) == ok


@pytest.mark.parametrize("change, want", [(0.0, "pass"), (-0.1, "fail"), (0.1, "fail"), (-6.4, "fail")])
def test_a_passage_wider_than_an_element_is_measured(plates_ok, block, change, want, tmp_path):
    """A 13 mm igniter passage as drawn, 0.2 mm too narrow, 0.2 mm too wide and almost closed."""
    g = copy.deepcopy(block)
    g["ports"][0]["d_mm"] = 13.0
    d = injector.drawing(g)
    b = copy.deepcopy(d)
    b["ports"][0]["r"] += change
    m = _plate(b, "injector_face").to_mesh()
    trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False).export(tmp_path / "p.stl")
    r = _row(plates.rows(d, "injector_face", tmp_path / "p.stl", 0.1), "igniter passage bore mm (mesh)")
    assert r["state"] == want and r["value"] == pytest.approx(13.0 + 2 * change, abs=5e-3)


def test_coarse_voxels_and_a_missing_plate_read_not_checked(plates_ok, tmp_path, monkeypatch):
    """0.4 mm voxels cannot show a bore within 0.07 mm, and a bore that is wrong still fails."""
    P, good = plates_ok
    r, c = _checked(P, good, "injector_face", tmp_path, monkeypatch, voxel=0.4)
    assert not r["ok"] and {c[k]["state"] for k in ("fuel nozzle bore mm (mesh)", "fuel inlet hole mm (mesh)", "annulus width mm (mesh)", "surface farthest from the drawing mm")} == {"not checked"}
    alone = {k["name"]: k["state"] for k in plates.rows(P["injector"], "injector_face", r["stl"], 0.1)}
    assert alone["LOx side and fuel side separate, plates together"] == "not checked" and alone["fuel side closed in this plate"] == "pass"


@pytest.mark.parametrize("case", CASES)
def test_a_bad_plate_fails(plates_ok, case, tmp_path, monkeypatch):
    P, good = plates_ok
    bad = _bad(P["injector"])
    assert list(bad) == CASES
    name, cut, add, must = bad[case]
    r, c = _checked(P, dict(good, **{name: _plate(P["injector"], name, cut, add)}), name, tmp_path, monkeypatch)
    assert not r["ok"]
    assert {k: c[k]["state"] for k in must} == {k: "fail" for k in must}, [(k["name"], k["value"], k["note"]) for k in r["checks"] if not k["ok"]]


@pytest.mark.slow
@pytest.mark.parametrize("name", ["injector_face", "injector_posts"])
def test_built_plate_matches_the_block_and_the_hand_volume(name, tmp_path, monkeypatch):
    d = build.doctor()
    if not d["ok"] or d["note"]:
        pytest.skip("the PicoGK toolchain is not installed")
    monkeypatch.setattr(tree, "OUT", tmp_path)
    r = tree.build_node(_cfg(), name, voxel=0.1)          # 0.2 mm voxels cut 0.1 mm or more off a sharp edge, which is the whole tolerance of the surface check
    assert r["ok"], [c for c in r["checks"] if not c["ok"]]
    assert r["status"] == "initial design"
    assert _row(r["checks"], "igniter passage: metal all round %")["value"] == 100.0
    want = _hand_volume(params.build_params(_cfg())["injector"], name == "injector_face")
    assert r["volume_mm3"] == pytest.approx(want, rel=3e-3)
