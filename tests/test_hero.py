# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import sys
import time

import numpy as np
import pytest
import yaml
from fastapi.testclient import TestClient

from bsep_sim.cad import hero, params
from bsep_sim.server import render_tasks
from bsep_sim.server.app import create_app
CONFIG = "configs/demo_3kN_40bar.yaml"


def config():
    with open(CONFIG, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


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
    assert [m["name"] for m in meshes] == ["body", "faced", "washer", "steel"]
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
        if watch and job.state == "running":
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
def test_the_inlet_and_lugs_stand_clear_of_the_flange(L, Rc):
    z = np.array([0.0, 0.35 * L, 0.6 * L, L])
    P = dict(wall=dict(z=z, ro=np.array([Rc, Rc, 0.45 * Rc, Rc]), L=L), flange=dict(t=8.0, R=Rc + 24.0))
    G = hero.layout(P)
    assert G["head"]["u"] - 1.34 * G["boss"]["r"] > G["tf"]                    # the boss starts under the flange
    assert G["lug"]["u"] >= G["head"]["u"] + G["head"]["a"]


def test_the_scene_renders(tmp_path, monkeypatch):
    """Runs only where Blender's Python module is installed."""
    pytest.importorskip("bpy")
    z = np.array([0.0, 90.0, 150.0, 260.0])
    G = hero.layout(dict(wall=dict(z=z, ro=np.array([35.0, 35.0, 16.0, 35.0]), L=260.0), flange=dict(t=8.0, R=59.0)))
    (tmp_path / "layout.json").write_text(json.dumps({k: v for k, v in G.items() if k not in ("u", "ro", "flange", "config", "params")} | dict(fittings=hero.fittings(G), flange_r=66.0)), encoding="utf-8")
    hero.write_stl(tmp_path / "body.stl", np.array([[0, 0, 0], [40, 0, -260], [-40, 0, -260]]), np.array([[0, 1, 2]]))
    hero.write_stl(tmp_path / "engraving_cut.stl", np.array([[-5, -60, -40], [5, -60, -40], [0, -20, -30], [0, -40, -50]]), np.array([[0, 1, 2], [0, 3, 1], [0, 2, 3], [1, 3, 2]]))
    monkeypatch.setattr(sys, "argv", ["blender", "--", str(tmp_path), str(tmp_path / "out.png"), "1"])
    import bsep_sim.cad.hero_scene  # noqa: F401  renders on import
    assert (tmp_path / "out.png").stat().st_size > 1000


def test_the_body_is_closed_and_follows_the_design():
    P = params.params_json("configs/demo_3kN_40bar.yaml")
    V, F = hero.surface(P, h=2.5)
    edges = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    assert np.all(np.unique(edges, axis=0, return_counts=True)[1] == 2)
    assert V[:, 2].min() < -0.95 * P["wall"]["L"] and V[:, 2].max() > 0
