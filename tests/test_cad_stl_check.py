# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Print check of any STL file (bsep_sim/cad/stl_check.py, docs/models/stl-check.md), on solids whose sizes are known by hand."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")
from bsep_sim.cad import stl_check as K  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def save(tmp_path, *parts, name="part.stl"):
    f = tmp_path / name
    (parts[0] if len(parts) == 1 else trimesh.util.concatenate(parts)).export(f)
    return f


def rows(r):
    return {c["name"].split(",")[0]: c for c in r["checks"]}


def shell(r, sub=3):
    s = trimesh.creation.icosphere(sub, r)
    s.invert()
    return s


def necked(half, r, d, n=64):
    """A block of revolution with a round cavity of radius r and a bore of diameter d out of its top, all from one outline, so no other library has to cut it."""
    a = np.linspace(-math.pi / 2, math.pi / 2 - math.asin(d / 2 / r), 40)
    line = [(0, -half), (half, -half), (half, half), (d / 2, half)] + [(r * math.cos(t), r * math.sin(t)) for t in a[::-1]]
    line[-1] = (0, -r)
    m = trimesh.creation.revolve(np.array(line), sections=n)
    if m.volume < 0:
        m.invert()
    assert m.is_watertight
    return m


def test_a_tube_by_hand(tmp_path):
    """Round tube of 64 flats, radius 10 to 10.6 mm: between flats the wall is 0.6 cos(pi/64) = 0.5993 mm, and the bore is 2 x 10 cos(pi/64) = 19.976 mm across."""
    m = trimesh.creation.annulus(10, 10.6, 30, sections=64)
    r = K.check(save(tmp_path, m))
    q = rows(r)
    assert q["thinnest wall"]["value"] == pytest.approx(0.6 * math.cos(math.pi / 64), abs=1e-3) and q["thinnest wall"]["state"] == "fail"
    assert q["narrowest gap"]["value"] == pytest.approx(20 * math.cos(math.pi / 64), abs=1e-3) and q["narrowest gap"]["state"] == "pass"
    assert r["thin"]["wall"]["under_mm2"] == pytest.approx(2 * math.pi * 20.6 * 30, rel=0.03)                                                     # both faces of the wall
    assert r["volume_mm3"] == pytest.approx(64 / 2 * math.sin(2 * math.pi / 64) * (10.6 ** 2 - 10 ** 2) * 30, rel=1e-5) and q["space that powder cannot leave"]["state"] == "pass"
    assert not r["ok"] and K.check(save(tmp_path, m), lim=dict(min_wall=0.5))["ok"]


def test_overhang_of_a_lying_tube_by_hand(tmp_path):
    """The crown of the bore: a strip of 2 x 42 degrees of arc hangs flatter than 42 degrees. The belly of the outside is the same strip less what lies on the plate, which
    counts up to 0.12 mm high: acos(1 - 0.12/14) = 7.5 degrees each way. 30 x (10 x 1.466 + 14 x 1.204) = 946 mm2."""
    m = trimesh.creation.annulus(10, 14, 30, sections=360)
    r = K.check(save(tmp_path, m), build="+x", lim=dict(overhang_deg=45))      # 45 from horizontal, typed
    want = 30 * (10 * math.radians(84) + 14 * (math.radians(84) - 2 * math.acos(1 - 0.12 / 14)))
    assert want == pytest.approx(946, abs=1)
    assert rows(r)["overhang area over the limit"]["value"] == pytest.approx(want, rel=0.02) and rows(r)["overhang area over the limit"]["state"] == "fail"
    b = {x["build"]: x for x in r["builds"]}
    assert b["+z"]["overhang_mm2"] == 0 and b["+z"]["height"] == 30 and b["+x"]["height"] == pytest.approx(28, abs=0.01) and b["-y"]["overhang_mm2"] == pytest.approx(want, rel=0.02)


def test_same_verdict_as_the_parts_the_software_builds(tmp_path):
    from bsep_sim.cad import checks, params
    m = trimesh.creation.cone(12, 9, sections=90)
    m.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))                                                                 # on its tip: 36.9 degrees all round
    f = save(tmp_path, m)
    r, L = K.check(f, lim=dict(overhang_deg=45)), dict(K.limits(), overhang_deg=45)      # the parts are drawn to 45
    rep = dict(part="x", stl=str(f), topology=dict(watertight=True, components=1, inner_shells=0), voxel_mm=0.1, volume_mm3=1.0, bbox_min=[0] * 3, bbox_max=[1] * 3)
    c = next(x for x in checks.check(rep, L)["rows"] if x["name"].startswith("overhang"))
    assert (c["value"], c["state"]) == (rows(r)["overhang area over the limit"]["value"], "fail")
    assert K.limits() == dict({k: params.DEFAULTS[v] for k, v in dict(height="height_limit", min_wall="min_wall", min_channel="min_channel").items()}, overhang_deg=checks.USUAL_ROOF)


def test_trapped_powder(tmp_path):
    q = lambda *m, **k: rows(K.check(save(tmp_path, *m), **k))["space that powder cannot leave"]                                                    # noqa: E731
    shut = q(trimesh.creation.box((20, 20, 20)), shell(6.0))
    assert shut["state"] == "fail" and shut["value"] == pytest.approx(4 / 3 * math.pi * 6 ** 3, rel=0.03)
    neck = q(necked(10, 6, 0.4))
    assert neck["state"] == "fail" and neck["value"] == pytest.approx(4 / 3 * math.pi * 6 ** 3, rel=0.08) and "0 mm3 has no way out" in neck["note"]
    assert q(necked(10, 6, 1.0))["state"] == "not checked"                                                                                            # at the limit the grid cannot tell
    assert q(necked(10, 6, 1.8))["state"] == "pass"
    coarse = q(trimesh.creation.box((20, 20, 20)), cells=20_000)
    assert coarse["state"] == "not checked" and "too large" in coarse["note"]


def test_a_tilted_plate_and_a_slot(tmp_path):
    a = trimesh.creation.box((20, 20, 0.7))
    a.apply_transform(trimesh.transformations.rotation_matrix(0.6, [1, 1, 0]))
    assert rows(K.check(save(tmp_path, a)))["thinnest wall"]["value"] == pytest.approx(0.7, abs=1e-3)
    b, c = trimesh.creation.box((10, 10, 10)), trimesh.creation.box((10, 10, 10))
    c.apply_translation((10.4, 0, 0))
    r = K.check(save(tmp_path, b, c))
    assert rows(r)["narrowest gap"]["value"] == pytest.approx(0.4, abs=1e-3) and rows(r)["narrowest gap"]["state"] == "fail" and rows(r)["one body"]["state"] == "fail"
    assert any("whether the bodies overlap" in f for f in r["flags"])


def test_a_broken_mesh_passes_nothing_that_needs_a_closed_one(tmp_path):
    m = trimesh.creation.box((20, 20, 20))
    m.update_faces(np.arange(12) != 3)
    q = rows(K.check(save(tmp_path, m)))
    assert q["closed mesh"]["state"] == "fail" and {q[k]["state"] for k in ("one body", "thinnest wall", "narrowest gap", "space that powder cannot leave")} == {"not checked"}
    m = trimesh.creation.box((20, 20, 20))
    m.invert()
    q = rows(K.check(save(tmp_path, m)))
    assert q["faces point outwards"]["state"] == "fail" and q["thinnest wall"]["state"] == "not checked"


def test_wide_spacing_is_not_a_pass(tmp_path, monkeypatch):
    monkeypatch.setattr(K, "POINTS", 300)
    q = rows(K.check(save(tmp_path, trimesh.creation.box((60, 60, 60)))))
    assert q["thinnest wall"]["state"] == "not checked" and "apart on this part" in q["thinnest wall"]["note"]


def test_units_and_files(tmp_path):
    m = trimesh.creation.box((0.02, 0.02, 0.02))
    f = save(tmp_path, m)
    assert any("check the unit" in x for x in K.check(f)["flags"])
    assert K.check(f, unit="m")["size"] == pytest.approx([20, 20, 20])
    t = tmp_path / "text.stl"
    t.write_text(trimesh.exchange.stl.export_stl_ascii(trimesh.creation.box((5, 6, 7))), encoding="utf-8")
    assert K.check(t)["size"] == pytest.approx([5, 6, 7])
    (tmp_path / "bad.stl").write_bytes(b"not a mesh")
    for name, msg in (("bad.stl", "no STL file, or only the start"), ("part.step", "no STL")):
        with pytest.raises(ValueError, match=msg):
            K.check(tmp_path / name)
    with pytest.raises(ValueError, match="above 0"):
        K.check(f, lim=dict(min_wall=-1))


def test_command_and_task(tmp_path, capsys, monkeypatch):
    from bsep_sim import cli
    from bsep_sim.server import inputs, tier3, wiring
    f, out = save(tmp_path, trimesh.creation.annulus(10, 12, 20, sections=64)), tmp_path / "r.json"
    assert cli.main(["printcheck", str(f), "--json", str(out)]) == 0 and json.loads(out.read_text(encoding="utf-8"))["ok"] is True
    assert cli.main(["printcheck", str(f), "--build=-x"]) == 3 and "FAIL" in capsys.readouterr().out
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    (tmp_path / "data").mkdir()

    class Ctx:
        def progress(self, *a):
            pass
    up = wiring.save_upload_kind("stl", "my part.STL", f.read_bytes())
    assert tier3.TASKS["stl_files"](None, {}, Ctx())["files"] == [up["name"]]
    r = json.loads(json.dumps(tier3.TASKS["stl_check"](None, dict(name=up["name"], limits=dict(min_wall=3.0)), Ctx()), allow_nan=False))
    assert not r["ok"] and rows(r)["thinnest wall"]["limit"] == 3.0
    for p in (dict(name="../part.stl"), dict(name=up["name"], limits=dict(other=1)), dict(name=up["name"], build="up")):
        with pytest.raises(inputs.InputError):
            tier3.TASKS["stl_check"](None, p, Ctx())
    js = (ROOT / "bsep_sim/web/cae/js/st_stl.js").read_text(encoding="utf-8")
    assert "'not checked': ['need'" in js and "C.stlCard.html()" in (ROOT / "bsep_sim/web/cae/js/st_make.js").read_text(encoding="utf-8")


def test_the_normal_install_is_enough(tmp_path):
    """The two STL tools need nothing of the cad extra: they run with shapely and manifold3d out of reach."""
    import subprocess
    import sys
    import tomllib
    deps = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    assert {"trimesh", "rtree"} <= {d.split(">")[0] for d in deps}
    f = save(tmp_path, trimesh.creation.annulus(10, 12, 20, sections=64))
    code = ("import sys\nfor m in ('shapely', 'manifold3d', 'gmsh'): sys.modules[m] = None\nfrom bsep_sim.cad import stl_check, stl_geometry, stl_cli\n"
            "assert stl_check.check(sys.argv[1])['ok']\ntry: stl_geometry.read(sys.argv[1], axis='z')\nexcept ValueError as e: assert 'no throat' in str(e)\n")
    r = subprocess.run([sys.executable, "-c", code, str(f)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr


def test_a_file_cut_short_is_incomplete(tmp_path):
    f = save(tmp_path, trimesh.creation.icosphere(3, 10.0))
    b, n = f.read_bytes(), 20 * 4 ** 3
    f.write_bytes(b[:len(b) // 2])
    from bsep_sim.cad import stl_geometry as G
    for read in (K.check, G.read):
        with pytest.raises(ValueError, match=rf"part.stl is incomplete: it says it holds {n:,} triangles, and \d+ are there"):
            read(f)
    f.write_bytes(b[:60])
    with pytest.raises(ValueError, match="only the start of one"):
        K.check(f)
    text = trimesh.exchange.stl.export_stl_ascii(trimesh.creation.box((5, 6, 7)))
    f.write_text(text[:len(text) // 2], encoding="utf-8")
    with pytest.raises(ValueError, match="endsolid"):
        K.check(f)
    f.write_bytes(b"solid made by a program that starts a binary file this way".ljust(80, b"\0") + b[80:])          # some do
    assert len(K.load(f).faces) == n


def test_the_limit_of_the_design_is_the_default_of_the_check(tmp_path, monkeypatch):
    """Without a design limit the usual one holds, 55 degrees from vertical. A cone on its tip at 53.1 passes it, and fails a design limit of 45."""
    from bsep_sim.server import stl_tasks
    m = trimesh.creation.cone(12, 9, sections=90)
    m.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
    f = save(tmp_path, m)
    monkeypatch.setattr(stl_tasks, "_file", lambda p: f)

    class Ctx:
        def progress(self, *a):
            pass

    class Cfg:
        limits_profile, limits = None, None
    row = lambda cfg, p={}: rows(stl_tasks.stl_check(cfg, dict(p, name=f.name), Ctx()))["overhang area over the limit"]
    assert row(Cfg())["state"] == "pass" and "55 deg from vertical" in row(Cfg())["note"]
    Cfg.limits = {"roof_min": {"min": 45.0}}
    assert row(Cfg())["state"] == "fail" and "45 deg from vertical" in row(Cfg())["note"]
    assert row(Cfg(), {"limits": {"overhang_deg": 35.0}})["state"] == "pass"      # a typed limit comes first
