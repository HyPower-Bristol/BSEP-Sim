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

from bsep_sim.cad import build, injector, params, tree  # noqa: E402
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
    assert d["elements"] == [[p["x_mm"], p["y_mm"]] for p in block["elements"]] and d["T"] == 12.0 and d["R"] == 55.0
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
    """The sized LOx nozzle is 9.36 mm. With 1 mm of recess it must be 11 mm to pass a 12 mm plate."""
    P = params.build_params(_cfg(lambda i: i.pop("external")))
    assert P["injector"] is None and "at least 11.00 mm long (it is 9.36 mm)" in P["injector_note"]


def test_measured_post_wall_and_swirl_chamber_reach_the_drawing(engine):
    """Values of a finished injector are drawn as given, and a swirl chamber wider than the element body is refused."""
    def ext(d, wall):
        def f(i):
            i["external"].update(post_wall=wall)
            i["external"]["ox"]["chamber_diameter"] = d
        return injector.drawing(design.size(engine, inj=_cfg(f).injector)["geometry"])
    q = ext(6.8e-3, 0.35e-3)["ox"]
    assert q["R_vc"] == pytest.approx(3.4) and q["R_post"] - q["R_n"] == pytest.approx(0.35)
    with pytest.raises(ValueError, match="LOx swirl chamber inside its element body"):
        ext(9.0e-3, 0.35e-3)


def test_orifice_injector_is_refused_with_what_it_lacks():
    P = params.build_params(CONFIGS / "demo_3kN_40bar.yaml")
    assert P["injector"] is None
    g = dict(schema="bsep-injector-1", type="orifice", incomplete=["element positions", "hole length"])
    with pytest.raises(ValueError, match="type orifice.*element positions, hole length"):
        injector.drawing(g)
    with pytest.raises(ValueError, match="bsep-injector-2"):
        injector.drawing(dict(g, schema="bsep-injector-2"))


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


def test_bore_and_metal_round_it_on_known_shapes(tmp_path):
    m = trimesh.creation.annulus(r_min=2.0, r_max=5.0, height=10.0, sections=360)
    V = m.triangles.view(np.ndarray)
    assert injector.bore(V, (0, 0, -6.0), (0, 0, 6.0)) == pytest.approx(2.0, abs=1e-6)
    assert injector.enclosed(V, 0.0, 0.0, 2.5, [-3.0, 0.0, 3.0]) == 1.0
    assert injector.enclosed(V, 0.0, 0.0, 5.5, [0.0]) == 0.0
    assert 0.2 < injector.enclosed(V, 4.0, 0.0, 1.5, [0.0]) < 0.9       # a circle that crosses the outer face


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


@pytest.mark.slow
@pytest.mark.parametrize("name", ["injector_face", "injector_posts"])
def test_built_plate_matches_the_block_and_the_hand_volume(name, tmp_path, monkeypatch):
    d = build.doctor()
    if not d["ok"] or d["note"]:
        pytest.skip("the PicoGK toolchain is not installed")
    monkeypatch.setattr(tree, "OUT", tmp_path)
    r = tree.build_node(_cfg(), name, voxel=0.2)
    assert r["ok"], [c for c in r["checks"] if not c["ok"]]
    assert r["status"] == "initial design"
    assert _row(r["checks"], "igniter passage: metal all round %")["value"] == 100.0
    want = _hand_volume(params.build_params(_cfg())["injector"], name == "injector_face")
    assert r["volume_mm3"] == pytest.approx(want, rel=3e-3)
