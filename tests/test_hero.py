# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest
import yaml
from fastapi.testclient import TestClient

from bsep_sim.cad import film, hero, params, solid
from bsep_sim.engine.config import Isogrid
from bsep_sim.server import render_tasks
from bsep_sim.server.app import create_app
CONFIG, E4 = "configs/demo_3kN_40bar.yaml", "configs/e4_like.yaml"


def config():
    with open(CONFIG, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def test_the_build_up_has_a_label_for_every_step():
    pytest.importorskip("bpy")
    from bsep_sim.cad import build_scene
    assert set(build_scene.STEPS) - set(build_scene.LABELS) == {"plate"} and set(build_scene.LABELS) < set(build_scene.STEPS)      # the plate fills its picture
    assert sum(build_scene.STEPS.values()) == 50      # s, at 24 a second
    assert render_tasks.KINDS["build"]["frames"] == 50 * 24
    assert [build_scene.ease(x) for x in (-1, 0, 0.5, 1, 2)] == [0, 0, 0.5, 1, 1]


def test_the_body_is_closed_and_follows_the_design():
    P = params.params_json(CONFIG)
    V, F = hero.surface(P, h=2.5)
    edges = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    assert np.all(np.unique(edges, axis=0, return_counts=True)[1] == 2)
    assert V[:, 2].min() < -0.95 * P["wall"]["L"] and V[:, 2].max() > 0


def test_the_live_view_gets_the_same_body_along_its_axis():
    P = params.params_json(CONFIG)
    G, meshes = hero.view_mesh(P, {"liner": "GRCop42_wrought_extruded"}, h=3.0)
    assert G["colour"] == hero.METALS["copper"][0]
    assert [m["name"] for m in meshes] == ["body", "faced", "blades0", "blades1", "washer", "steel"]
    for m in meshes:
        assert len(m["index"]) and m["index"].max() < len(m["positions"]) == len(m["normals"]) == len(m["tint"])
        assert np.allclose(np.linalg.norm(m["normals"], axis=1), 1.0, atol=1e-3)
    x = meshes[0]["positions"][:, 0]
    assert -10 < x.min() < 0 and P["wall"]["L"] - 10 < x.max() < P["wall"]["L"] + 10


def test_metal_follows_the_liner():
    assert [hero.family(m) for m in ("CuCrZr", "GRCop42_HIP", "GRX810", "AlSi10Mg", "Ti64", "IN718_x")] == ["copper", "copper", "nickel", "aluminium", "titanium", "nickel"]


def wait(job):
    job.thread.join(60)
    assert not job.thread.is_alive()


def test_a_render_reports_progress_and_can_be_cancelled(monkeypatch, tmp_path):
    monkeypatch.setattr(render_tasks, "OUT", tmp_path)
    monkeypatch.setattr(render_tasks, "find_blender", lambda: "blender")
    monkeypatch.setattr(render_tasks, "_job", [])
    seen, hold = [], [False]

    def call(job, args, watch=None):
        while hold[0] and job.state == "running":
            time.sleep(0.01)
        if "--" in args and job.state == "running":
            watch("Fra:1 Mem:1M | Sample 48/96\n")
            seen.append((job.step, job.frac))
            out = args[args.index("--") + 2]
            with open(out, "wb") as fh:
                fh.write(b"png")

    monkeypatch.setattr(render_tasks.Job, "call", call)
    render_tasks.start(config(), "still")
    wait(render_tasks._job[0])
    job = render_tasks.status()["job"]
    assert job["state"] == "done" and (tmp_path / job["name"]).read_bytes() == b"png"
    assert seen == [("Rendering, sample 48 of 96", pytest.approx(0.55))]

    video = render_tasks.Job(render_tasks.check(config()), "build", "blender")
    video.watch("00:14.5  render  | Video append frame 600\n")
    assert (video.step, video.frac) == ("Rendering frame 600 of 1200", pytest.approx(0.55))

    hold[0] = True
    render_tasks.start(config(), "turntable")
    with pytest.raises(ValueError, match="already running"):
        render_tasks.start(config(), "still")
    assert render_tasks.cancel()["job"]["state"] == "cancelled"
    wait(render_tasks._job[0])
    assert render_tasks.status()["job"]["url"] is None and len(list(tmp_path.iterdir())) == 1


def test_the_routes_say_what_is_missing(monkeypatch):
    monkeypatch.setattr(render_tasks, "find_blender", lambda: None)
    monkeypatch.setattr(render_tasks, "_job", [])
    with TestClient(create_app(workers=1, warm=False)) as c:
        assert "blender.org" in c.get("/api/render").json()["how"]
        r = c.post("/api/render", json={"config": config(), "kind": "still"})
        assert r.status_code == 400 and "Blender" in r.json()["error"]
        assert c.post("/api/render/body", json={"config": {}}).status_code == 400
        assert c.get("/files/render/..%5Cx.png").status_code == 404


@pytest.mark.slow
@pytest.mark.skipif(render_tasks.find_blender() is None, reason="Blender is not installed")
def test_blender_writes_the_build_up(monkeypatch, tmp_path):
    pytest.importorskip("build123d")
    monkeypatch.setattr(render_tasks, "OUT", tmp_path)
    monkeypatch.setattr(render_tasks, "_job", [])
    for k, v in dict(samples=1, size=(96, 54), frames=12).items():
        monkeypatch.setitem(render_tasks.KINDS["build"], k, v)
    render_tasks.start(config(), "build")
    render_tasks._job[0].thread.join(900)
    job = render_tasks.status()["job"]
    assert job["state"] == "done", job["error"]
    assert b"ftyp" in (tmp_path / job["name"]).read_bytes()[:16]


@pytest.mark.slow
@pytest.mark.skipif(render_tasks.find_blender() is None, reason="Blender is not installed")
def test_blender_writes_a_picture(monkeypatch, tmp_path):
    monkeypatch.setattr(render_tasks, "OUT", tmp_path)
    monkeypatch.setattr(render_tasks, "_job", [])
    monkeypatch.setitem(render_tasks.KINDS["still"], "samples", 2)
    monkeypatch.setitem(render_tasks.KINDS["still"], "size", (90, 130))
    render_tasks.start(config(), "still")
    render_tasks._job[0].thread.join(600)
    job = render_tasks.status()["job"]
    assert job["state"] == "done", job["error"]
    assert (tmp_path / job["name"]).read_bytes()[:4] == b"\x89PNG"


@pytest.mark.parametrize("L, Rc", [(260.0, 35.0), (185.0, 48.0)])
def test_the_inlet_stands_clear_of_the_flange(L, Rc):
    z = np.array([0.0, 0.35 * L, 0.6 * L, L])
    P = dict(wall=dict(z=z, ro=np.array([Rc, Rc, 0.45 * Rc, Rc]), L=L), flange=dict(t=8.0, R=Rc + 24.0))
    G = hero.layout(P)
    assert G["head"]["u"] - 1.34 * G["boss"]["r"] > G["tf"]                    # the boss starts under the flange
    assert G["eyes"] == []      # no mount, no lugs


def test_the_scene_renders(tmp_path, monkeypatch):
    """Runs only where Blender's Python module is installed."""
    pytest.importorskip("bpy")
    corner = np.array([[0, 0, 0], [60, 0, 0], [0, 60, 0], [0, 0, -200]], float)
    F = np.array([[0, 1, 2], [0, 3, 1], [0, 2, 3], [1, 3, 2]])
    away = lambda V: (V - V.mean(axis=0)) / np.linalg.norm(V - V.mean(axis=0), axis=1)[:, None]
    made = {name: dict(kind=kind, V=V, N=away(V), F=F, turn=turn) for name, kind, V, turn in (
        ("body", "printed", corner, None), ("mark0-cut", "cut", 0.2 * corner + 2, None), ("fit-outlet-nut", "steel", 0.3 * corner - [40, 0, 0], np.ones((4, 3))))}
    solid.write_npz(tmp_path / "engine.npz", made, colour=np.array(hero.METALS["copper"][0]))
    monkeypatch.setattr(sys, "argv", ["blender", "--", str(tmp_path), str(tmp_path / "out.png"), "1", "full", "90", "130"])
    import bsep_sim.cad.hero_scene  # noqa: F401  renders on import
    assert (tmp_path / "out.png").stat().st_size > 1000


def test_the_body_is_closed_and_follows_the_design():
    P = params.params_json("configs/demo_3kN_40bar.yaml")
    V, F = hero.surface(P, h=2.5)
    edges = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    assert np.all(np.unique(edges, axis=0, return_counts=True)[1] == 2)
    assert V[:, 2].min() < -0.95 * P["wall"]["L"] and V[:, 2].max() > 0


def closed(F, V):
    """Every edge of the triangles belongs to exactly two, corners matched by position (seams and ends repeat points)."""
    _, at = np.unique(np.round(V, 5), axis=0, return_inverse=True)
    F = at.ravel()[F]
    edges = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    edges = edges[edges[:, 0] != edges[:, 1]]
    return np.all(np.unique(edges, axis=0, return_counts=True)[1] % 2 == 0)


def test_working_only_near_the_surface_gives_the_same_body(monkeypatch):
    P = params.params_json(CONFIG)

    def volume(V, F):
        return np.sum(np.einsum("ij,ij->i", V[F][:, 0], np.cross(V[F][:, 1], V[F][:, 2]))) / 6

    V, F = hero.surface(P, 3.0, view=True)
    assert closed(F, V)
    full = hero.distance      # the same field worked out at every point
    monkeypatch.setattr(hero, "distance", lambda G, x, y, z, view=False: full(G, x, y, z, view=True))
    W, E = hero.surface(P, 3.0)
    assert len(E) == len(F) and volume(V, F) == pytest.approx(volume(W, E), rel=1e-3)


def test_blades_and_fittings_are_closed_and_face_out():
    G = hero.layout(params.params_json(CONFIG))
    for V, F, tone in hero.blades(G):
        assert closed(F, V) and tone.shape == F.shape
        assert np.sum(np.einsum("ij,ij->i", V[F][:, 0], np.cross(V[F][:, 1], V[F][:, 2]))) > 0
        assert np.hypot(V[:, 0], V[:, 1]).min() > G["Rt"] - 1.0
    for bore in (0.0, 3.0):
        T, N, tone = hero._prism(6, 10.0, 0.0, 8.0, 0.0, bore)
        shell = T[~np.all(np.isclose(T[..., 1], -0.05), axis=1)]      # without the dark floor laid inside the bore
        assert closed(np.arange(3 * len(shell)).reshape(-1, 3), shell.reshape(-1, 3)) and N.shape == T.shape and tone.shape == T.shape[:2]
        assert np.allclose(np.linalg.norm(N, axis=2), 1.0)


def test_the_live_view_draws_isogrid_ribs_as_their_own_mesh():
    P = params.params_json(CONFIG)
    spec = Isogrid().model_dump(mode="json")
    G, meshes = hero.view_mesh(P, {"isogrid": spec}, h=3.0)
    m = next(m for m in meshes if m["name"] == "isogrid")
    assert m["index"].max() < len(m["positions"]) == len(m["normals"]) == len(m["tint"])
    rho = np.hypot(m["positions"][:, 1], m["positions"][:, 2])
    R = np.interp(m["positions"][:, 0], G["u"], G["ro"])
    assert (rho - R).max() > (spec["skin"] + spec["rib_h"]) * 1e3 - 0.3


def test_a_draft_body_is_coarser(monkeypatch):
    monkeypatch.setattr(render_tasks, "_cache", {})
    monkeypatch.setitem(sys.modules, "build123d", None)      # as where the kernel is not installed
    draft, fine = (render_tasks.body(config(), d) for d in (True, False))
    assert len(draft["meshes"][0]["index"]) < 0.5 * len(fine["meshes"][0]["index"])
    assert draft["notes"] == [] and fine["notes"] == [solid.INSTALL]


def test_the_same_shape_is_drawn_once_and_kept(monkeypatch, tmp_path):
    monkeypatch.setattr(render_tasks, "_cache", {})
    monkeypatch.setattr(render_tasks, "OUT", tmp_path)
    built = []
    mesh = dict(name="body-wall", finish="body", positions=np.zeros((3, 3)), normals=np.zeros((3, 3)), tint=np.zeros(3), index=np.arange(3))
    monkeypatch.setattr(hero, "view_mesh", lambda *a: built.append(1) or (dict(colour=(1, 1, 1), mottle=(1, 1, 1)), [mesh]))
    c = config()
    first = render_tasks.body(c)
    other = json.loads(json.dumps(c)) | dict(name="another", look="full")
    other["structures"]["meop_g"] = 60e5
    assert render_tasks.body(other) is first and render_tasks.body(other, have=[first["shape"]]) == dict(shape=first["shape"], same=True)
    monkeypatch.setattr(render_tasks, "_cache", {})      # the app is started again
    assert render_tasks.body(c) == first and len(built) == 1
    next((tmp_path / "engines").iterdir()).write_bytes(b"broken")
    monkeypatch.setattr(render_tasks, "_cache", {})
    assert render_tasks.body(c) == first and len(built) == 2
    other["cooling"][0]["n_channels"] += 2
    assert render_tasks.body(other, peek=True)["shape"] != first["shape"]


def test_a_film_goes_on_only_with_the_same_settings(tmp_path):
    asked = dict(design="a", size=[320, 180], samples=2, frames=60)
    film.settle(tmp_path, asked)
    film.settle(tmp_path, asked)
    with pytest.raises(SystemExit, match="samples"):
        film.settle(tmp_path, asked | dict(samples=3))


def test_the_picture_falls_back_to_the_blended_body(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "build123d", None)
    P = params.params_json(CONFIG)
    assert hero.picture(P, config(), tmp_path) == [solid.INSTALL]
    D = np.load(tmp_path / "engine.npz")
    assert {"body", "faced", "steel"} <= set(D["names"]) and D["body_V"][:, 2].min() < -0.95 * P["wall"]["L"]


def test_two_windows_do_not_stop_each_other(monkeypatch, tmp_path):
    monkeypatch.setattr(render_tasks, "_cache", {})
    monkeypatch.setattr(render_tasks, "_wanted", {})
    monkeypatch.setattr(render_tasks, "OUT", tmp_path)
    monkeypatch.setattr(render_tasks, "shape", lambda P, c: c["name"])
    monkeypatch.setattr(hero, "look_params", lambda cfg: ({}, []))
    mesh = dict(name="body-wall", finish="body", positions=np.zeros((3, 3)), normals=np.zeros((3, 3)), tint=np.zeros(3), index=np.arange(3))
    asked = []

    def view_mesh(P, plain, h, stop):
        for page, name in asked:      # what the windows ask for while this one is drawn
            render_tasks._wanted[page] = name
        return None if stop() else (dict(colour=(1, 1, 1), mottle=(1, 1, 1)), [mesh])
    monkeypatch.setattr(hero, "view_mesh", view_mesh)
    named = lambda n: config() | dict(name=n)
    asked[:] = [("two", "b")]
    assert render_tasks.body(named("a"), page="one")["shape"] == "a"
    asked[:] = [("one", "d")]
    with pytest.raises(ValueError, match="newer design"):      # the same window went on
        render_tasks.body(named("c"), page="one")
    asked[:] = [("one", "e")]
    render_tasks._wanted["two"] = "d"
    assert render_tasks.body(named("d"), page="one")["shape"] == "d"      # the other window still waits for it
    for k in range(60):
        render_tasks.body(named("a"), page=str(k))
    assert len(render_tasks._wanted) == 50


def test_a_design_the_cad_parts_refuse_is_still_drawn(monkeypatch, tmp_path):
    monkeypatch.setattr(render_tasks, "_cache", {})
    e4 = yaml.safe_load(Path(E4).read_text(encoding="utf-8"))
    assert "structures" not in e4      # no outer wall, and channels that need larger rings than the CAD parts take
    got = render_tasks.body(e4, draft=True)
    assert got["meshes"] and got["notes"][0] == render_tasks.ASSUMED_NOTE and "80 % of the flow area" in got["notes"][1]
    walled = e4 | dict(structures=dict(closeout_thickness=1e-3))
    monkeypatch.setattr(hero, "look_params", lambda cfg: (dict(wall=1), []))
    assert render_tasks.body(walled, peek=True)["shape"] + "w" == render_tasks.body(e4, peek=True)["shape"]
    monkeypatch.undo()
    with pytest.raises(params.CadInputError, match="closeout thickness"):
        params.build_params(E4)
