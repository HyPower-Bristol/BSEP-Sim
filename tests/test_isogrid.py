"""The rib pattern on the outer shell: its stiffness against the Isogrid Design Handbook closed forms (NASA CR-124075), its buckling against the classical
cylinder, and the drawn solid."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.cad import body, isogrid as solid, params
from bsep_sim.engine.config import EngineConfig, Isogrid
from bsep_sim.structures import isogrid as mech

ROOT = Path(__file__).parents[1]
E, NU = 70e9, 1 / 3
SPEC = Isogrid().model_dump()
SHELL = dict(R=0.5, L=1.0, t0=0.001, E=E, Sy=400e6, rho=2700.0, thrust=1e5)


@pytest.fixture(scope="module")
def engine():
    return params.build_params(EngineConfig.model_validate(yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))))


@pytest.mark.parametrize("t, b, d, h", [(0.001, 0.001, 0.008, 0.03), (0.002, 0.0015, 0.004, 0.015), (0.0015, 0.003, 0.012, 0.06)])
def test_isogrid_stiffness_is_the_handbook_closed_form(t, b, d, h):
    """CR-124075: alpha = b d / (t h), delta = d / t, beta^2 = 3 alpha (1 + delta)^2 + (1 + alpha)(1 + alpha delta^2),
    membrane stiffness E t (1 + alpha) / (1 - nu^2), bending E t^3 beta^2 / (12 (1 - nu^2) (1 + alpha))."""
    width = 2 * h / math.sqrt(3)
    spec = dict(SPEC, rib_w=b, rib_h=d)
    A, B, D = mech.stiffness(spec, t, E, width)
    alpha, delta = b * d / (t * h), d / t
    beta2 = 3 * alpha * (1 + delta) ** 2 + (1 + alpha) * (1 + alpha * delta ** 2)
    K = E * t * (1 + alpha) / (1 - NU ** 2)
    Db = E * t ** 3 * beta2 / (12 * (1 - NU ** 2) * (1 + alpha))
    Dn = mech.neutral_bending(A, B, D)
    for i, j, f in ((0, 0, 1.0), (1, 1, 1.0), (0, 1, NU), (2, 2, (1 - NU) / 2)):
        assert A[i, j] == pytest.approx(K * f, rel=1e-9)
        assert Dn[i, j] == pytest.approx(Db * f, rel=1e-9)


def test_plain_cylinder_buckles_at_the_classical_load():
    """Without ribs: N = E t^2 / (R sqrt(3 (1 - nu^2))), Timoshenko & Gere."""
    t, R = 0.002, 0.2
    A, B, D = mech.stiffness(dict(SPEC, rib_h=0.0), t, E, 0.02)
    assert mech.buckling(A, B, D, R, 0.4) == pytest.approx(E * t ** 2 / (R * math.sqrt(3 * (1 - NU ** 2))), rel=0.02)


def test_isogrid_cylinder_is_near_the_handbook_load():
    """The handbook's general instability load is 0.612 E t^2 beta / R before knockdown, ribs' offset aside. Outside ribs may carry somewhat more."""
    A, B, D = mech.stiffness(dict(SPEC, rib_w=0.001, rib_h=0.006), 0.001, E, 2 * math.pi * 0.5 / 120)
    h = 2 * math.pi * 0.5 / 120 * math.sqrt(3) / 2
    alpha, delta = 0.001 * 0.006 / (0.001 * h), 6.0
    beta = math.sqrt(3 * alpha * (1 + delta) ** 2 + (1 + alpha) * (1 + alpha * delta ** 2))
    closed = 0.612 * E * 0.001 ** 2 * beta / 0.5
    assert 0.97 < mech.buckling(A, B, D, 0.5, 1.0) / closed < 1.35


def test_margins_fail_and_pass_with_the_load():
    ok = mech.analyse(dict(SPEC, axial_load=1e3), SHELL)
    bad = mech.analyse(dict(SPEC, axial_load=1e7), SHELL)
    assert min(ok["margins"].values()) > 0 > min(bad["margins"].values())
    assert mech.analyse(dict(SPEC, pressure=5e6), SHELL)["skin_stress"] > ok["skin_stress"]


@pytest.mark.parametrize("pattern", ["iso", "ortho", "diamond"])
def test_least_mass_passes_and_is_no_heavier_than_a_passing_hand_design(pattern):
    spec = dict(SPEC, pattern=pattern, rib_h=0.006, cells=40)
    best, r = mech.optimise(spec, SHELL, 0.001)
    hand = mech.analyse(spec, SHELL)
    assert min(r["margins"].values()) >= 0 and r["stiffness"] >= spec["stiffness"] and best["rib_w"] >= 0.001
    if min(hand["margins"].values()) >= 0 and hand["stiffness"] >= spec["stiffness"]:
        assert r["mass"] <= hand["mass"]


def test_nothing_on_the_grid_gives_none():
    assert mech.optimise(dict(SPEC, axial_load=1e7, moment=1e6), SHELL, 0.001) is None


@pytest.mark.parametrize("extra", [dict(pattern="iso", node_d=0.004), dict(pattern="ortho", twist=20.0), dict(pattern="diamond", skin=0.001, throat_gap=0.05),
                                   dict(pattern="hex", self_support=False, fillet=0.0)])
def test_every_pattern_draws_a_closed_solid_outside_the_wall(engine, extra):
    spec = Isogrid(**extra).model_dump()
    (V, F, N), volume, _ = solid.shell(engine, spec, h=1.5)
    edges = np.sort(np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2), 1)
    assert (np.unique(edges, axis=0, return_counts=True)[1] == 2).all()
    assert np.einsum("ij,ij->i", V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() > 0      # faces outwards
    u = V[:, 2] - engine["frame"]["zc0"]
    wall = np.interp(u, engine["wall"]["z"], engine["wall"]["ro"])
    assert (np.hypot(V[:, 0], V[:, 1]) - wall).min() >= -solid.SINK - 1e-6 and volume > 0 and np.isfinite(N).all()


def test_ribs_fade_at_the_mount_lugs_and_halves_split(engine):
    from bsep_sim.cad import mounts
    from bsep_sim.engine.config import Mount
    mount, spec = Mount().model_dump(), Isogrid().model_dump()
    g = mounts.layout(engine, mount)
    u, th = np.linspace(*solid.extent(engine, spec), 120), np.radians(mounts._angles(mount, "lugs"))
    full = solid.heights(engine, spec, None, u, th)
    clear = solid.heights(engine, spec, mount, u, th)
    i = int(np.argmin(abs(u - g["uc"])))
    assert (clear[i] == 0).all() and full[i - 8:i + 9].max() > 0
    # and down the web to its foot, for the pins of a trunnion too: ribs used to poke through the thin end of the web
    for kind, webs in (("lugs", 2), ("trunnion", 3)):
        m = dict(mount, type=kind)
        spots = mounts.footprints(engine, m)
        assert len(spots) == webs
        for ang, eye, foot, _ in spots:
            assert foot < eye - 5
            H = solid.heights(engine, spec, m, u, np.radians([ang, ang + 180.0]))[:, 0]
            assert (H[(u >= foot) & (u <= eye)] == 0).all()
    split = engine["wall"]["x_throat_c"] + engine["frame"]["zc0"]
    low = solid.shell(engine, spec, h=2.0, split=split)[0][0]
    assert low[:, 2].max() <= split + 1e-6


def test_ribs_and_skin_leave_engraved_marks_bare(engine):
    from bsep_sim.engine.config import Engraving
    marked = dict(engine, engraving=Engraving(marks=[dict(text="UP", copies=2), dict(text="RIM", place="flange"), dict(text="OFF", on=False, angle=0)]).model_dump())
    spec = Isogrid(skin=0.001).model_dump()
    u = np.linspace(*solid.extent(engine, spec), 200)
    th = np.radians([90.0, 270.0, 0.0])
    keep = solid.plain(marked, spec, u, th)
    assert (keep[:, :2].min(axis=0) == 0).all() and (keep[:, 2] == 1).all() and keep[0].min() > 0.99
    assert (solid.plain(engine, spec, u, th) == 1).all()
    assert solid.shell(marked, spec, h=2.0)[1] < solid.shell(engine, spec, h=2.0)[1]


def test_view_leaves_marks_open_and_margins_say_so():
    pytest.importorskip("fastapi")
    import base64

    from fastapi.testclient import TestClient

    from bsep_sim.server.app import create_app
    client = TestClient(create_app())
    cfg = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))

    def got(**over):
        d = client.post("/api/body", json=dict(config=dict(cfg, isogrid={}, **over))).json()
        tri = np.frombuffer(base64.b64decode(d["meshes"][-1]["positions"]), "<f4").reshape(-1, 3, 3).mean(axis=1)
        return tri, [c[:2] for c in d["iso"]["checks"]]

    row = ["Ribs left off round engraved marks", "NOT CHECKED"]
    bare, checks = got()
    marked, marked_checks = got(engraving=dict(marks=[dict(text="UP")]))
    assert len(marked) < len(bare) and row not in checks and row in marked_checks
    assert row not in got(engraving=dict(marks=[dict(text="RIM", place="flange")]))[1]


def test_cad_parts_get_the_ribs(engine, tmp_path):
    P = dict(engine, isogrid=Isogrid().model_dump())
    add, cut = body.cad_files(P, "assembly", tmp_path, 1.5)
    assert add.stat().st_size > 100_000 and cut is None


def test_look_and_functional_over_the_api():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from bsep_sim.server.app import create_app
    client = TestClient(create_app())
    cfg = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    for mode, checked in (("look", False), ("functional", True)):
        d = client.post("/api/body", json=dict(config=dict(cfg, isogrid=dict(mode=mode)))).json()
        assert [m["name"] for m in d["meshes"] if not m["name"].endswith("-boss") and not m["name"].startswith("cut-")] == ["isogrid"] and bool(d["iso"]["checks"]) == checked
    got = client.post("/api/isogrid/optimise", json=dict(config=dict(cfg, isogrid={}))).json()
    assert got["found"][-1] == "PASS"
    assert client.post("/api/isogrid/optimise", json=dict(config=dict(cfg, isogrid=dict(mode="look")))).status_code == 400


def test_card_edits():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = ROOT / "bsep_sim/web/cae/js/isogrid.js"
    script = f"""const m = require({json.dumps(str(js))});
    let s = m.isoEdit(null, 'mode', 'functional');
    s = m.isoEdit(s, 'rib_w', '2'); s = m.isoEdit(s, 'start', '10'); s = m.isoEdit(s, 'axial_load', '5'); s = m.isoEdit(s, 'cells', '999'); s = m.isoEdit(s, 'pattern', 'x');
    console.log(JSON.stringify([s, m.isoEdit(s, 'mode', ''), m.isoEdit(s, 'axial_load', ''), m.DEFAULTS, m.isoHtml(s)]));"""
    s, off, blank, defaults, html = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, encoding="utf-8").stdout)
    assert (s["rib_w"], s["start"], s["axial_load"], s["cells"], s["pattern"]) == (0.002, 0.1, 5000, 80, "iso")
    assert off is None and blank["axial_load"] is None and 'data-iso="rib_h"' in html
    assert defaults == SPEC and Isogrid.model_validate(s)


def test_full_render_body_takes_the_ribs(engine):
    from bsep_sim.cad import hero
    cfg = dict(liner="IN718", isogrid=Isogrid().model_dump())
    G, bare = hero.layout(engine, cfg), hero.layout(engine, dict(liner="IN718"))
    u = np.linspace(80, 120, 200)
    R = np.interp(u, G["u"], G["ro"])
    th = np.linspace(0.3, 2.8, 200)
    x, y = (R + 1.5) * np.cos(th), (R + 1.5) * np.sin(th)
    with_ribs, plain = hero.distance(G, x, y, -u), hero.distance(bare, x, y, -u)
    assert (with_ribs < 0).sum() > (plain < 0).sum() and (with_ribs <= plain + 1e-9).all()


def test_handbook_worked_cylinder():
    """CR-124075 section 4.2.3, example 1: R 48 in, E 11e6 psi, 300 000 lb compression with 8e6 lb in bending, so 2099 lb/in. Its design (t 0.0388 in,
    d 0.524 in, b 0.0415 in, h 2.00 in) reaches that load in general instability (knockdown 0.65), skin buckling and rib crippling together."""
    inch, psi = 0.0254, 6894.757
    R, E_, t, d, b, h = 48 * inch, 11e6 * psi, 0.0388 * inch, 0.524 * inch, 0.0415 * inch, 2.00 * inch
    load = 2099 * psi * inch
    spec = dict(SPEC, rib_w=b, rib_h=d)
    A, B, D = mech.stiffness(spec, t, E_, 2 * h / math.sqrt(3))
    Dn = mech.neutral_bending(A, B, D)
    assert 0.65 * 2 * math.sqrt(Dn[0, 0] * A[0, 0] * (1 - NU ** 2)) / R == pytest.approx(load, rel=0.025)      # its b, d, h are rounded
    share = E_ * t / (1 - NU ** 2) / A[0, 0]
    assert mech.pocket(spec, t, E_, 2 * h / math.sqrt(3)) / share == pytest.approx(load, rel=0.02)
    assert mech.ISO_CRIPPLING * E_ * t * (A[0, 0] * (1 - NU ** 2) / (E_ * t)) * (b / d) ** 2 == pytest.approx(load, rel=0.02)


def test_full_render_ribs_leave_marks_bare_on_their_own_side(engine):
    from bsep_sim.cad import engraving, hero
    from bsep_sim.engine.config import Engraving
    cfg = dict(liner="IN718", isogrid=dict(SPEC))
    marked = dict(engine, engraving=dict(marks=[dict(text="UP", angle=90.0)]))
    marked["engraving"] = Engraving.model_validate(marked["engraving"]).model_dump()
    G, plain = hero.layout(marked, cfg), hero.layout(engine, cfg)
    V = engraving.build(marked, marked["engraving"], h=0.5)[0]["V"]
    u = np.full(40, float(V[:, 2].mean() - marked["frame"]["zc0"]))
    for side, bare in ((-90.0, True), (90.0, False)):      # CAD angle 90 is the body frame's -90
        th = np.radians(side + np.linspace(-4.0, 4.0, 40))
        r = np.interp(u, G["u"], G["ro"]) + 1.0
        lost = hero.distance(G, r * np.cos(th), r * np.sin(th), -u) - hero.distance(plain, r * np.cos(th), r * np.sin(th), -u)
        assert (lost.max() > 0.1) == bare


def test_the_live_view_ribs_leave_marks_bare_on_their_own_side(engine):
    from bsep_sim.cad import engraving, hero, isogrid
    from bsep_sim.engine.config import Engraving
    marked = dict(engine, engraving=Engraving.model_validate(dict(marks=[dict(text="UP", angle=60.0)])).model_dump())
    G = hero.layout(marked, dict(liner="IN718", isogrid=dict(SPEC)))
    V, _, N, _ = isogrid.view(G, 0.6)
    at = float(engraving.build(marked, marked["engraving"], h=0.5)[0]["V"][:, 2].mean() - marked["frame"]["zc0"])
    rho, th = np.hypot(V[:, 0], V[:, 1]), np.degrees(np.arctan2(V[:, 1], V[:, 0]))
    ring = np.abs(-V[:, 2] - at) < 1.0
    height = rho - np.interp(-V[:, 2], G["u"], G["ro"])
    assert height[ring & (np.abs(th + 60.0) < 4)].max() < 0.05 < height[ring & (np.abs(th - 60.0) < 4)].max()      # CAD angle 60 is the body frame's -60
    raised = height > 0.05
    assert np.mean(np.sum(N[raised, :2] * V[raised, :2], axis=1) > 0) > 0.6


@pytest.mark.parametrize("pattern", ["hex", "iso"])
def test_each_run_of_ribs_ends_on_a_hoop_and_stops_before_pinholes(engine, pattern):
    spec = Isogrid(pattern=pattern, throat_gap=0.02, self_support=False).model_dump()
    u = np.linspace(*solid.extent(engine, spec), 1500)
    H = solid.heights(engine, spec, None, u, np.linspace(0, 2 * np.pi, 360, endpoint=False))
    on = H.max(axis=1) > 0.9 * spec["rib_h"] * 1e3
    ends = np.flatnonzero(np.diff(np.r_[False, on, False].astype(int)))
    assert len(ends) >= 2
    for i in np.r_[ends[::2], ends[1::2] - 1]:      # a full ring within a rib width of each end of each run
        near = np.abs(u - u[i]) <= spec["rib_w"] * 1e3
        assert H[near].min(axis=1).max() > 0.9 * spec["rib_h"] * 1e3
    r = np.interp(u, engine["wall"]["z"], engine["wall"]["ro"])
    pocket = 2 * np.pi * r / spec["cells"] * (1 if pattern == "hex" else 1 / math.sqrt(3)) - (spec["rib_w"] + spec["fillet"]) * 1e3
    assert not on[pocket < solid.POCKET - 0.5].any()


@pytest.mark.parametrize("pattern", ("iso", "ortho", "diamond", "hex"))
def test_every_pattern_prints_without_support_beside_lugs_and_marks(engine, pattern):
    """GitHub #430 and #350: hexagons hung over 7,777 mm2 of the demo engine, and ribs that die out beside a lug kept a patch of 11 mm2."""
    from bsep_sim.cad.checks import overhang
    from bsep_sim.engine.config import Mount
    mount = Mount(type="lugs").model_dump()
    P = dict(engine, engraving=dict(marks=[dict(on=True, text="BSEP", place="chamber", mode="raised", size=0.012, station=0.5, angle=118.0, tilt=-90.0, depth=0.0006, copies=1)], min_stroke=0.0005,
                                    max_depth=0.001))
    (V, F, _), _, _ = solid.shell(P, dict(SPEC, pattern=pattern), mount, 0.5)
    T = V[F]
    wall = np.interp(T[..., 2] - P["frame"]["zc0"], P["wall"]["z"], P["wall"]["ro"])
    seen = (np.hypot(T[..., 0], T[..., 1]) > wall + 0.02).all(axis=1)      # the rest lies in the wall
    assert seen.sum() > 10000
    oh = overhang(T[seen].astype("float32"), 45.0, bed_tol=-1e9)
    assert oh["significant_mm2"] == 0, oh["patches"][:3]
    if pattern == "hex":
        (V, F, _), _, _ = solid.shell(P, dict(SPEC, pattern=pattern, self_support=False), mount, 0.5)
        assert overhang(V[F].astype("float32"), 45.0, bed_tol=-1e9)["significant_mm2"] > 1000      # the check sees them when the underside is off


@pytest.mark.parametrize("pattern", ["iso", "ortho", "diamond", "hex"])
def test_no_scraps_of_pockets_are_left_beside_a_lug_or_a_mark(engine, pattern):
    """Where a lug or a mark cuts the pattern short, a pocket shows at least half of itself or is filled. It used to end in slits and tiny triangles."""
    from scipy import ndimage
    from bsep_sim.engine.config import Mount
    mount, spec = Mount(type="lugs").model_dump(), Isogrid(pattern=pattern).model_dump()
    u, th = np.linspace(*solid.extent(engine, spec), 300), 2 * np.pi * np.arange(700) / 700
    r = np.interp(u, engine["wall"]["z"], engine["wall"]["ro"])
    hmm, share = spec["rib_h"] * 1e3, solid.clear(engine, spec, mount, u, th)
    H = solid.heights(engine, spec, None, u, th)

    def scraps(H):
        lab, n = ndimage.label(np.roll((H < 0.5 * hmm) & (H < (share - 0.4) * hmm), 350, axis=1))      # the seam away from the lugs
        area = ndimage.sum(np.broadcast_to(1 / r[:, None], H.shape), lab, range(1, n + 1))
        cut = np.isin(np.arange(1, n + 1), lab[:, [0, -1]])      # a pocket over the seam is counted in two halves
        return int((area[~cut] < 0.5 * np.median(area)).sum())
    tidy = solid._whole(H, share, hmm, r)
    assert (tidy >= H - 1e-9).all() and np.isclose(tidy, H).mean() > 0.6
    assert scraps(tidy) == 0 < scraps(H)


def test_a_mark_the_cad_parts_leave_out_does_not_stop_the_ribs(engine):
    from bsep_sim.engine.config import Engraving
    marks = Engraving(marks=[dict(text="UP", place="lug")]).model_dump()
    assert solid.plain(dict(engine, engraving=marks), Isogrid().model_dump(), np.linspace(0, 100, 20), np.linspace(0, 6.3, 30)).min() == 1.0
