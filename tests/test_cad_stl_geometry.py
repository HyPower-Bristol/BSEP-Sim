# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Contour and channels read back from an STL file (bsep_sim/cad/stl_geometry.py, docs/models/stl-geometry.md)."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("trimesh")
from bsep_sim.cad import stl_geometry as G, surfaces  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"


def sector(r0, r1, half, z, twist, m=12):
    """One channel: a sector r0 to r1 of half angle `half` (rad), from z[0] to z[-1], turning by `twist` (rad/mm)."""
    a = np.linspace(-half, half, m)
    ring = [(r0, t) for t in a] + [(r1, t) for t in a[::-1]]
    return surfaces.tube(np.array([[(r * math.cos(t + twist * v), r * math.sin(t + twist * v), v) for r, t in ring] for v in z]))


def bore(z):
    """Bore of 12 mm that narrows to 8 mm at z = 60 through a cosine over 25 mm each way."""
    return 12 - 4 * np.where(np.abs(z - 60) < 25, 0.5 + 0.5 * np.cos(np.pi * (z - 60) / 25), 0.0)


def jacket(n=8, half=math.radians(10), twist=0.02, ribs=False):
    """Around that bore: metal of 1 mm, channels 2 mm high of 20 degrees, and metal up to 5 mm. Every radius is the bore plus a constant, so on the straight part all is known by hand.
    ribs: open at the top instead, by channels that go through the outside."""
    z = np.linspace(0, 100, 401)
    r = bore(z)
    out = surfaces.revolve(np.concatenate([r, (r + (3 if ribs else 5))[::-1]]), np.concatenate([z, z[::-1]]), 720)
    zc = z[8:-8]
    tris = [out]
    for i in range(n):
        c = sector(1.0, 3.0, half, zc, twist)
        a = 2 * math.pi * i / n
        rad = np.hypot(c[:, :, 0], c[:, :, 1])
        new = (rad + bore(c[:, :, 2])) / rad                                          # each vertex moved out by the bore radius at its height
        c = np.stack([c[:, :, 0] * new, c[:, :, 1] * new, c[:, :, 2]], -1)
        R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]])
        tris.append((c @ R.T)[:, ::-1])
    return np.concatenate(tris)


def write(tmp_path, t, name="a.stl"):
    surfaces._write(tmp_path / name, t)
    return tmp_path / name


def test_a_jacket_by_hand(tmp_path):
    """Straight part: bore 12, floor 13, roof 15 mm, 8 channels of 20 degrees. Round the engine at mid height 14 x 20 deg = 4.887 mm. The twist of 0.02 rad/mm is a helix of
    atan(0.02 x 13) = 14.57 deg at the floor and atan(0.02 x 14) = 15.64 deg at mid height, so the width at the floor is 4.887 cos(15.64)/cos(14.57) = 4.862 mm."""
    d = G.read(write(tmp_path, jacket()))
    assert (d["axis"], d["counts"]) == ("z", [8]) and d["throat"]["r_mm"] == pytest.approx(8, abs=0.003) and d["throat"]["at"] == pytest.approx(60, abs=0.02)
    s = [r for r in d["rows"] if -50 < r["x_mm"] < -32]
    assert len(s) > 10
    for k, v, tol in (("r_hot_wall_mm", 12, 2e-3), ("liner_t_mm", 1, 5e-3), ("height_mm", 2, 5e-3), ("width_circ_mm", 4.862, 0.02), ("helix_deg", 14.57, 0.05), ("pitch_mm", 2 * math.pi * 13 / 8, 5e-3)):
        assert [r[k] for r in s] == pytest.approx([v] * len(s), abs=tol), k
    assert all(r["land_circ_mm"] == pytest.approx(r["pitch_mm"] - r["width_circ_mm"]) for r in s)
    c = G.sizes(d)
    assert c["n_channels"] == 8 and c["wall"]["chamber"] == pytest.approx(1e-3) and c["helix_deg"] > 9


def test_open_ribs(tmp_path):
    """The ribs of a liner without its closeout: the same jacket cut at the roof of the channels. The liner on its own is a tube, with a rib between each two channels."""
    z = np.linspace(0, 100, 401)
    a = np.radians(np.arange(720) * 0.5)
    tooth = np.where((np.degrees(a) % 45) < 20, 1.0, 3.0)                             # 8 channels of 20 degrees
    r = bore(z)
    inner = np.stack([r[:, None] * np.cos(a), r[:, None] * np.sin(a), np.repeat(z[:, None], 720, 1)], -1)
    outer = np.stack([(r[:, None] + tooth) * np.cos(a), (r[:, None] + tooth) * np.sin(a), np.repeat(z[:, None], 720, 1)], -1)
    G4 = np.concatenate([inner, outer[::-1]])
    A, D = G4, np.roll(G4, -1, axis=0)
    B, E = np.roll(A, -1, axis=1), np.roll(D, -1, axis=1)
    t = np.concatenate([np.stack([A, B, E], 2).reshape(-1, 3, 3), np.stack([A, E, D], 2).reshape(-1, 3, 3)])
    d = G.read(write(tmp_path, surfaces._outward(t)))
    s = [q for q in d["rows"] if -50 < q["x_mm"] < -32]
    assert d["counts"] == [8] and any("open at the top" in f for f in d["flags"])
    assert [q["height_mm"] for q in s] == pytest.approx([2.0] * len(s), abs=0.01) and [q["liner_t_mm"] for q in s] == pytest.approx([1.0] * len(s), abs=0.01)
    assert [q["helix_deg"] for q in s] == pytest.approx([0.0] * len(s), abs=0.1)
    assert [q["width_circ_mm"] for q in s] == pytest.approx([14 * math.radians(20)] * len(s), rel=0.03)                 # the sides lean by one facet of half a degree


@pytest.fixture(scope="module")
def demo():
    from bsep_sim.cad.params import load_config
    return load_config(DEMO.resolve())[0]


@pytest.fixture(scope="module")
def demo_stl(demo, tmp_path_factory):
    """The demo engine as a file: its own hot wall, a plain outside, and the channels of `bsep export` as holes in between."""
    from bsep_sim.engine.analysis import analyze
    con = analyze(demo, run_regen=False).contour
    xs = np.linspace(con.x_injector - 2e-3, con.x_exit + 2e-3, 600)
    r = np.array([float(con.radius(min(max(x, con.x_injector), con.x_exit))) for x in xs]) * 1e3
    z = (xs - con.x_injector) * 1e3
    ro = r + 4.6 * np.sqrt(1 + np.gradient(r, z) ** 2)
    f = tmp_path_factory.mktemp("stl") / "demo_jacket.stl"
    surfaces._write(f, np.concatenate([surfaces.revolve(np.concatenate([r, ro[::-1]]), np.concatenate([z, z[::-1]])), surfaces.bodies(demo)["channels"][0][:, ::-1]]))
    return f


def test_the_demo_engine_comes_back(demo, demo_stl):
    d = G.read(demo_stl)
    a = {r["key"]: r for r in G.compare(d, demo)}
    limit = dict(r_hot_wall_mm=0.03, liner_t_mm=0.02, height_mm=0.02, width_circ_mm=0.02, helix_deg=1.0, n_channels=0)
    assert set(a) == set(limit) and all(abs(a[k]["worst"]) <= v and a[k]["stations"] > 240 for k, v in limit.items()), a
    c = G.sizes(d)
    assert (c["n_channels"], c["helix_deg"]) == (24, 30.0) and c["width"] == pytest.approx(dict(chamber=2e-3, throat=1.4e-3, exit=2.4e-3), abs=3e-5) and c["height"] == pytest.approx(dict(chamber=2e-3, throat=1.4e-3, exit=2e-3), abs=3e-5)


def test_lying_and_mirrored(demo, demo_stl, tmp_path):
    """The same part along y with its injector up."""
    from bsep_sim.cad.checks import read_stl
    V = read_stl(demo_stl)[:, :, [1, 2, 0]] * [1, -1, 1] + [40.0, 3.0, -7.0]
    d = G.read(write(tmp_path, V.astype(np.float32)))
    assert (d["axis"], d["injector"]) == ("y", "high") and all(abs(r["worst"]) < (1.0 if r["key"] == "helix_deg" else 0.03) for r in G.compare(d, demo))
    assert G.read(tmp_path / "a.stl", injector="low")["rows"][0]["x_mm"] == pytest.approx(-d["rows"][-1]["x_mm"], abs=1e-6)


def test_what_is_no_chamber(tmp_path):
    import trimesh
    f = tmp_path / "b.stl"
    trimesh.creation.box((20, 20, 40)).export(f)
    with pytest.raises(ValueError, match="round bore"):
        G.read(f)
    trimesh.creation.annulus(10, 12, 40, sections=90).export(f)
    with pytest.raises(ValueError, match="no throat"):
        G.read(f)
    with pytest.raises(ValueError, match="axis"):
        G.read(f, axis="w")


def test_command_and_tasks(demo, demo_stl, tmp_path, capsys, monkeypatch):
    from bsep_sim import cli
    from bsep_sim.server import inputs, tier3, wiring
    assert cli.main(["readstl", str(demo_stl), "--compare", str(DEMO), "--step", "3", "-o", str(tmp_path / "out")]) == 0
    assert "24 channels" in capsys.readouterr().out and {p.name for p in (tmp_path / "out").iterdir()} == {"contour.csv", "channels.csv", "result.json"}
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    (tmp_path / "data").mkdir()

    class Ctx:
        def progress(self, *a):
            pass
    n = wiring.save_upload_kind("stl", "demo.stl", demo_stl.read_bytes())["name"]
    d = json.loads(json.dumps(tier3.TASKS["stl_geometry"](demo, dict(name=n, step=2), Ctx()), allow_nan=False))
    assert d["cooling"]["n_channels"] == 24 and d["contour_csv"].count("\n") > 100 and len(d["against"]) == 6 and not any(k.startswith("_") for k in d["rows"][5])
    c = tier3.TASKS["stl_contour"](demo, dict(name=n), Ctx())
    assert c["r_t"] == pytest.approx(12.608e-3, abs=5e-6) and c["eps"] == pytest.approx(6.0, rel=2e-3)                 # the demo: area ratio 6
    with pytest.raises(inputs.InputError):
        tier3.TASKS["stl_geometry"](demo, dict(name="../x.stl"), Ctx())
    js = (ROOT / "bsep_sim/web/cae/js/st_stlgeo.js").read_text(encoding="utf-8")
    assert "'stl_contour'" in js and "C.stlGeoCard.html()" in (ROOT / "bsep_sim/web/cae/js/st_make.js").read_text(encoding="utf-8")
