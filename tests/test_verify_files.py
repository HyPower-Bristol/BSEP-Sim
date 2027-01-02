# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent checks of files, CAD exports, scripting and data tools: exported files read back with csv, json, yaml, zipfile, hashlib and numpy and compared
with analytic geometry, exact unit definitions, another CAD kernel (gmsh, OpenCASCADE) and a published worked example."""
import csv
import hashlib
import io as sio
import json
import math
import socket
import subprocess
import threading
import time
import urllib.request
import zipfile
from importlib import metadata
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim import cli
from bsep_sim.data import ael, daq
from bsep_sim.engine import io, size_limits
from bsep_sim.geometry import contour as ct
from bsep_sim.geometry import export
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
DEMO = design_path("demo_3kN_40bar")
D = math.radians


def demo():
    return yaml.safe_load(DEMO.read_text(encoding="utf-8"))


def table(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return {k: np.array([r[k] for r in rows], str if k == "segment" else float) for k in rows[0]}


def polylines(text):
    """[(layer, (n, 2))] of an R12 DXF: group code and value on alternate lines, VERTEX records with codes 8, 10 and 20."""
    lines = text.splitlines()
    out, at = [], None
    for code, v in zip(map(int, lines[::2]), lines[1::2]):
        if code == 0:
            at = v
            if v == "POLYLINE":
                out.append([None, []])
        elif at == "VERTEX" and code == 8:
            out[-1][0] = v
        elif at == "VERTEX" and code in (10, 20):
            out[-1][1].append(float(v))
    return [(n, np.reshape(p, (-1, 2))) for n, p in out]


def distance(p, line):
    """Shortest distance from each point of p to the polyline."""
    a, d = line[:-1], np.diff(line, axis=0)
    a, d = a[(d ** 2).sum(1) > 0], d[(d ** 2).sum(1) > 0]
    u = np.clip(((p[:, None] - a) * d).sum(-1) / (d ** 2).sum(1), 0, 1)
    return np.linalg.norm(p[:, None] - a - u[..., None] * d, axis=-1).min(1)


def stl(path):
    """(n, 3, 3) triangles of a binary STL, by the format's own layout: 80 bytes, a count, 50 bytes per triangle."""
    b = Path(path).read_bytes()
    rec = np.frombuffer(b, np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), offset=84)
    assert len(rec) == int.from_bytes(b[80:84], "little")
    return rec["v"].astype(float)


def volume(t):
    return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6)


@pytest.fixture(scope="module")
def exported(tmp_path_factory):
    out = tmp_path_factory.mktemp("export")
    assert cli.main(["export", str(DEMO), "-o", str(out)]) == 0
    return out


# ---------- C01, C02: contour and channel files ----------
def test_C01_cone_contour_files_lie_on_the_circles_and_lines_of_the_inputs(tmp_path):
    """Plane geometry from the inputs: cylinder, tangent arcs, both cones, throat and exit radius. The end points are the ones of a cylinder, two arcs and two cones."""
    rt, rc, lc, a, b, rcu, r1, r2, eps = 10.0, 25.0, 50.0, D(30), D(15), 10.0, 15.0, 4.0, 5.0
    con = ct.build(r_t=rt / 1e3, r_c=rc / 1e3, l_cyl=lc / 1e3, theta_conv=a, r_cu=rcu / 1e3, r1=r1 / 1e3, r2=r2 / 1e3, eps=eps, divergent="cone", alpha=b)
    export.write_dxf(tmp_path / "c.dxf", con, mirror=True)
    export.write_csv(tmp_path / "c.csv", export.contour_rows(con))
    y1, y2, yn = rt + r1 * (1 - math.cos(a)), rc - rcu * (1 - math.cos(a)), rt + r2 * (1 - math.cos(b))
    x1 = -r1 * math.sin(a)
    x2 = x1 - (y2 - y1) / math.tan(a)
    x0 = x2 - rcu * math.sin(a) - lc
    xn = r2 * math.sin(b)
    xe = xn + (rt * math.sqrt(eps) - yn) / math.tan(b)
    exact = lambda x: np.select([x <= x0 + lc, x <= x2, x <= x1, x <= 0, x <= xn],                                                                                    # noqa: E731
                                [rc, rc - rcu + np.sqrt(np.clip(rcu ** 2 - (x - x0 - lc) ** 2, 0, None)), y2 - (x - x2) * math.tan(a),
                                 rt + r1 - np.sqrt(np.clip(r1 ** 2 - x ** 2, 0, None)), rt + r2 - np.sqrt(np.clip(r2 ** 2 - x ** 2, 0, None))], yn + (x - xn) * math.tan(b))
    t = table(tmp_path / "c.csv")
    pl = polylines((tmp_path / "c.dxf").read_text(encoding="utf-8"))
    assert [n for n, _ in pl] == ["CONTOUR", "CONTOUR", "AXIS"]
    np.testing.assert_allclose(pl[1][1], pl[0][1] * [1, -1])
    np.testing.assert_allclose(pl[2][1], [[x0, 0], [xe, 0]], atol=1e-5)
    for x, r in ((t["x_mm"], t["r_mm"]), pl[0][1].T):
        assert (x[0], x[-1]) == pytest.approx((x0, xe), abs=1e-5) and np.all(np.diff(x) > 0)
        np.testing.assert_allclose(r, exact(x), atol=1e-5)
    np.testing.assert_allclose(t["area_ratio"], (t["r_mm"] / rt) ** 2)
    assert t["segment"][-1] == "cone (divergent)" and t["r_mm"][-1] == pytest.approx(rt * math.sqrt(eps))
    cone = t["segment"] == "cone (divergent)"                                                  # frustum side area by the slant height
    x, r = t["x_mm"][cone], t["r_mm"][cone]
    area = float(np.sum(math.pi * (r[1:] + r[:-1]) * np.hypot(np.diff(x), np.diff(r))))
    assert area == pytest.approx(math.pi * (r[-1] ** 2 - r[0] ** 2) / math.sin(b), rel=1e-9)


def test_C02_channel_table_against_the_config(exported):
    """Widths, heights, liner, count and helix as written in the config at its three places, pitch = circumference of the floor circle over the count, area = width square to the channel
    times height (the demo sets no corner fillet)."""
    k = demo()["cooling"][0]
    t = table(exported / "channels_c0.csv")
    for i, key in ((0, "chamber"), (int(np.abs(t["x_mm"]).argmin()), "throat"), (-1, "exit")):
        tol = 0.03 if key == "throat" else 1e-9                                    # no station lies exactly on the throat
        assert t["width_circ_mm"][i] == pytest.approx(k["width"][key] * 1e3, abs=tol)
        assert (t["height_mm"][i], t["liner_t_mm"][i]) == pytest.approx((k["height"][key] * 1e3, k["wall"][key] * 1e3), abs=tol)
    assert set(t["n_channels"]) == {24} and t["helix_deg"] == pytest.approx(30.0)
    np.testing.assert_allclose(t["pitch_mm"], 2 * math.pi * t["r_channel_floor_mm"] / 24)
    np.testing.assert_allclose(t["land_circ_mm"], t["pitch_mm"] - t["width_circ_mm"])
    np.testing.assert_allclose(t["area_mm2"], t["width_circ_mm"] * math.cos(D(30)) * t["height_mm"])


def test_C01_stl_of_the_export_against_its_contour_table(exported):
    """Gas volume = sum of the conical frusta of the contour table. The liner's outer face stands the wall thickness from the hot wall, square to it."""
    t = table(exported / "contour.csv")
    x, r = t["x_mm"], t["r_mm"]
    frusta = float(np.sum(math.pi / 3 * np.diff(x) * (r[1:] ** 2 + r[1:] * r[:-1] + r[:-1] ** 2)))
    n = 240                                                                        # facets round the engine: a polygon, not a circle
    assert volume(stl(exported / "gas.stl")) == pytest.approx(frusta * n / (2 * math.pi) * math.sin(2 * math.pi / n), rel=2e-4)
    v = stl(exported / "liner.stl").reshape(-1, 3)
    p = np.unique(np.round(np.column_stack([v[:, 2] + x[0], np.hypot(v[:, 0], v[:, 1])]), 4), axis=0)
    d = distance(p[::7], np.column_stack([x, r]))
    assert np.percentile(d[d > 0.1], [1, 99]) == pytest.approx(0.8, abs=0.01)


def test_C02_dxf_liner_layer_stands_the_liner_thickness_from_the_wall(exported):
    """The wall thickness is measured square to the wall (cad/params.py, and the liner STL above)."""
    pl = polylines((exported / "contour.dxf").read_text(encoding="utf-8"))
    hot, cold = (next(p for n, p in pl if n == name) for name in ("CONTOUR", "LINER_COLD"))
    assert distance(cold[3:-3], hot) == pytest.approx(0.8, abs=0.02)


# ---------- C03, K10: parameter file of the CAD generator ----------
def test_C03_K10_parameter_file_against_the_config_and_plane_geometry(tmp_path):
    """`bsep cad --params` read with json: channel tables from the config by hand, the helix by dPhi/dz = tan(beta) / r on the cylinder, and the outer surface one
    liner, channel and closeout thickness from the hot wall."""
    assert cli.main(["cad", str(DEMO), "--params", str(tmp_path / "p.json")]) == 0
    p = json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))
    w = p["wall"]
    z, r, t, h, rl, phi, ro = (np.array(w[k]) for k in ("z", "r", "t", "h", "rl", "Phi", "ro"))
    assert (p["units"], w["n9"], w["clo"], w["helix_deg"]) == ("mm", 24, 1.5, 30.0)
    assert r.min() == pytest.approx(w["r_t"], abs=1e-4) and r[0] / w["r_t"] == pytest.approx(math.sqrt(6.0), rel=1e-4)      # contraction ratio 6
    assert r[-1] / w["r_t"] == pytest.approx(math.sqrt(6.0), rel=1e-4)                                                        # expansion ratio 6
    assert (t[0], h[0], w["w"][0]) == pytest.approx((0.805, 2.0, 2.0 * math.cos(D(30))), abs=1e-4)                             # 0.005 mm print margin on the liner
    assert np.array(w["tb"]) == pytest.approx(math.tan(D(30)), abs=1e-5)
    cyl = z < 20
    assert rl[cyl] == pytest.approx(r[0] + 0.805, abs=1e-3)
    assert np.polyfit(z[cyl], phi[cyl], 1)[0] == pytest.approx(math.tan(D(30)) / (r[0] + 0.805), rel=1e-4)
    d = distance(np.column_stack([z, ro])[20:-20:10], np.column_stack([z, r]))
    want = (t + h)[20:-20:10] + 1.5
    assert d[z[20:-20:10] < 20] == pytest.approx(want[z[20:-20:10] < 20], abs=1e-3)
    assert np.all(d >= want.min() - 1e-3)


# ---------- C11: an STL written by another CAD program ----------
def test_C11_a_chamber_drawn_and_meshed_by_gmsh_comes_back(tmp_path):
    """OpenCASCADE solid meshed by gmsh: cylinder, 30 deg cone, 12 mm arc throat, 15 deg cone, and 8 slots of 20 degrees 1 to 3 mm out from the bore along the radius.
    Square to a cone of angle a that is a liner of cos(a) mm and a height of 2 cos(a) mm."""
    gmsh = pytest.importorskip("gmsh")
    rt, R, a, b = 8.0, 12.0, D(30), D(15)
    xa, xb = -R * math.sin(a), R * math.sin(b)
    ra, rb = rt + R * (1 - math.cos(a)), rt + R * (1 - math.cos(b))
    pts = [(xa - (20 - ra) / math.tan(a) - 30, 20), (xa - (20 - ra) / math.tan(a), 20), (xa, ra), (0, rt), (xb, rb), (xb + 25, rb + 25 * math.tan(b))]
    z = lambda x: x - pts[0][0]                                                                                                       # noqa: E731
    gmsh.initialize(interruptible=False)
    try:
        g = gmsh.model.occ
        gmsh.option.setNumber("General.Terminal", 0)

        def ring(lo, hi, angle):
            """Solid of revolution between the bore moved out by lo and by hi along the radius."""
            def side(o):
                p = [g.addPoint(r + o, 0, z(x)) for x, r in pts]
                c = g.addPoint(rt + R + o, 0, z(0))                                                                                 # centre of the throat arc
                return p, [g.addLine(p[0], p[1]), g.addLine(p[1], p[2]), g.addCircleArc(p[2], c, p[3]), g.addCircleArc(p[3], c, p[4]), g.addLine(p[4], p[5])]
            (p, inner), (q, outer) = side(lo), side(hi)
            loop = g.addCurveLoop(inner + [g.addLine(p[5], q[5])] + [-c for c in outer[::-1]] + [g.addLine(q[0], p[0])])
            return [e for e in g.revolve([(2, g.addPlaneSurface([loop]))], 0, 0, 0, 0, 0, 1, angle) if e[0] == 3]

        body = ring(0, 5, 2 * math.pi)
        slots = []
        for i in range(8):
            s = ring(1, 3, D(20))
            g.rotate(s, 0, 0, 0, 0, 0, 1, 2 * math.pi * i / 8)
            slots += s
        g.cut(body, slots)
        g.synchronize()
        gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 180)
        gmsh.option.setNumber("Mesh.MeshSizeMax", 1.0)
        gmsh.option.setNumber("Mesh.Binary", 1)
        gmsh.model.mesh.generate(2)
        gmsh.write(str(tmp_path / "g.stl"))
    finally:
        gmsh.finalize()
    from bsep_sim.cad import stl_geometry as G
    d = G.read(tmp_path / "g.stl")
    assert d["counts"] == [8] and d["axis"] == "z" and d["injector"] == "low"
    assert d["throat"]["r_mm"] == pytest.approx(rt, abs=0.02) and d["throat"]["at"] == pytest.approx(z(0), abs=0.2)
    for x0, x1, slope in ((pts[0][0] + 5, pts[1][0] - 5, 0.0), (pts[1][0] + 3, xa - 3, a), (xb + 3, pts[-1][0] - 3, b)):
        s = [r for r in d["rows"] if x0 < r["x_mm"] < x1]
        assert len(s) >= 3
        got = lambda k: np.median([r[k] for r in s])                                                                                  # noqa: E731
        assert got("liner_t_mm") == pytest.approx(math.cos(slope), abs=0.02)
        assert got("height_mm") == pytest.approx(2 * math.cos(slope), abs=0.03)
    s = [r for r in d["rows"] if r["x_mm"] < pts[1][0] - 5]
    assert np.median([r["width_circ_mm"] for r in s]) == pytest.approx(D(20) * 22, abs=0.02)                                          # mean width, at radius 22
    assert np.median([r["r_hot_wall_mm"] for r in s]) == pytest.approx(20, abs=0.01)


# ---------- X01: unit conversions in Python ----------
def test_X01_unit_tables_against_their_definitions():
    """NIST SP 811: 1 in = 25.4 mm, 1 lb = 0.45359237 kg, g0 = 9.80665 m/s2, 1 US gallon = 231 in3, degF = 5/9 K from 459.67."""
    inch, lb, g0 = 0.0254, 0.45359237, 9.80665
    psi, lbf, gal = lb * g0 / inch ** 2, lb * g0, 231 * inch ** 3
    want = dict(pressure={"Pa": 1, "kPa": 1e3, "MPa": 1e6, "mbar": 100, "bar": 1e5, "psi": psi}, force=dict(N=1, kN=1e3, lbf=lbf, kgf=g0),
                flow={"kg/s": 1, "g/s": 1e-3, "kg/min": 1 / 60, "kg/h": 1 / 3600, "lb/s": lb, "L/s": 1e-3, "L/min": 1e-3 / 60, "m3/h": 1 / 3600, "gal/min": gal / 60})
    for kind, units in want.items():
        for u, f in units.items():
            for key in ([f"{u}(a)", f"{u}(g)"] if kind == "pressure" else [u]):
                assert daq.UNITS[kind][key] == pytest.approx(f, rel=1e-12), key
    k = lambda v, u: float(daq._to_si(np.array(v), daq.Column(column="c", unit=u), "temperature", None, "c"))                           # noqa: E731
    assert (k(32, "degF"), k(-40, "degF"), k(-40, "degC"), k(0, "K")) == pytest.approx((273.15, 233.15, 233.15, 0))
    assert float(ael.to_si(1.0, "bar(g)", 101325.0)) == 201325.0 and float(ael.to_si(1.0, "bar(a)")) == 1e5 and float(ael.to_si(180.0, "deg")) == pytest.approx(math.pi)
    assert float(ael.to_si(1.0, "mbar(d)")) == 100.0 and float(ael.to_si(-273.15, "degC")) == 0.0
    assert size_limits.UNITS == {"m": 1.0, "mm": 1e-3, "cm": 1e-2, "in": inch}
    with pytest.raises(ValueError):
        ael.to_si(1.0, "psi")


# ---------- X03, X05, V07 ----------
def test_X03_saved_design_and_presets_read_with_yaml(tmp_path, monkeypatch):
    """Every value given to save is in the file and comes back from open. The preset list is the engine files of configs/."""
    from bsep_sim.server import store
    monkeypatch.setattr(store, "DESIGNS", tmp_path)
    d = demo()
    d["name"], d["operating"]["pc"], d["limits"]["liner_min"]["source"] = "x", 4123456.789, "µm, 25 °C: «test»"
    store.save_design("x", d)
    saved = yaml.safe_load((tmp_path / "x.yaml").read_text(encoding="utf-8"))

    def held(a, b, at=""):
        if isinstance(a, dict):
            for k, v in a.items():
                if v is not None:
                    held(v, b[k], f"{at}.{k}")
        elif isinstance(a, list):
            assert len(a) == len(b), at
            for i, (u, v) in enumerate(zip(a, b)):
                held(u, v, f"{at}.{i}")
        else:
            assert b == (float(a) if isinstance(b, float) else a), at
    held(d, saved)
    held(d, store.opened("design", "x")["config"])
    engines = {p.stem for p in (ROOT / "configs").glob("*.yaml") if "operating" in yaml.safe_load(p.read_text(encoding="utf-8"))}
    assert engines and {e["name"] for e in store.list_presets()} == engines


def test_X05_the_zip_holds_the_sources_and_its_own_checksums(tmp_path):
    """zipfile and hashlib: every file is listed once with its size and SHA-256, and binary and text inputs are unchanged."""
    blob = bytes(range(256)) * 40
    (tmp_path / "fire.h5").write_bytes(blob)
    (tmp_path / "n.md").write_text("µ note\n", encoding="utf-8")
    z = tmp_path / "p.bsep.zip"
    assert cli.main(["project", "pack", str(DEMO), "--measured", str(tmp_path / "fire.h5"), "--notes", str(tmp_path / "n.md"), "-o", str(z)]) == 0
    with zipfile.ZipFile(z) as f:
        assert f.testzip() is None
        info = json.loads(f.read("project.json"))
        files = {e["name"]: e for e in info["files"]}
        assert sorted(f.namelist()) == sorted([*files, "project.json"])
        for n, e in files.items():
            b = f.read(n)
            assert (len(b), hashlib.sha256(b).hexdigest()) == (e["bytes"], e["sha256"]), n
        assert f.read("measured/fire.h5") == blob and f.read("notes.md").decode("utf-8") == "µ note\n"
        assert yaml.safe_load(f.read("design.yaml")) == demo()


def test_V07_manifest_against_git_hashlib_and_the_files(tmp_path):
    """The record of a written run against `git`, the installed package versions, a SHA-256 of the input file and the values of the config file."""
    d = demo()
    (tmp_path / "start.csv").write_bytes(b"t,pc\r\n0,0\r\n5,1\r\n")
    d["transient"].update(profile="table", table_file=str(tmp_path / "start.csv"))
    f = tmp_path / "e.yaml"
    f.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["run", str(f), "-o", str(tmp_path / "out")]) == 3          # the demo has a failed check
    m = json.loads((tmp_path / "out/manifest.json").read_text(encoding="utf-8"))
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()       # noqa: E731
    assert m["git"] == git("rev-parse", "--short", "HEAD") and m["code"]["changed"] == bool(git("status", "--porcelain", "-uno", "--", "bsep_sim"))
    assert all(m["packages"][n] == metadata.version(n) for n in ("numpy", "scipy", "CoolProp"))
    got = m["input_files"]["transient.table_file"]
    assert got == dict(name="start.csv", sha256=hashlib.sha256(b"t,pc\n0,0\n5,1\n").hexdigest())                                                     # line ends as Unix
    tables = sorted(p for p in (ROOT / "bsep_sim/tables").rglob("*") if p.is_file() and not p.name.startswith("."))
    lines = [f"{p.relative_to(ROOT).as_posix()} {hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest()}" for p in tables]
    assert m["data"] == dict(files=len(tables), sha256=hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest())
    assert m["config"]["operating"]["pc"] == float(d["operating"]["pc"])                                                                           # YAML 1.1 reads 4.0e6 as text
    assert all(m["config"]["cooling"][0]["width"][k] == float(v) for k, v in d["cooling"][0]["width"].items())
    assert m["config"]["transient"]["table_file"] == "start.csv" and m["registry"] and "error" not in m["registry"]


# ---------- X26 ----------
def test_X26_grid_convergence_index_against_the_published_example():
    """Celik et al., J. Fluids Eng. 130 (2008) 078001, table 1, first column: 18000, 8000 and 4500 cells in 2-D, reattachment length 6.063, 5.972 and 5.863.
    Quoted values, not re-read from the paper: order 1.53, extrapolated 6.1685, fine-grid index 2.2 %."""
    from bsep_sim.server.meshcheck import gci
    o = gci([n ** -0.5 for n in (18000, 8000, 4500)], (6.063, 5.972, 5.863), 0.2)
    assert o["order"] == pytest.approx(1.53, abs=0.005) and o["extrapolated"] == pytest.approx(6.1685, abs=5e-4) and o["band"] / 6.063 == pytest.approx(0.022, abs=5e-4)
    assert o["verdict"] == "settled" and gci([n ** -0.5 for n in (18000, 8000, 4500)], (6.063, 5.972, 5.863), 0.1)["verdict"] == "not_yet"


# ---------- X22, X25: consistency only, the same code is on both sides ----------
def test_X22_X25_server_command_line_and_python_give_the_same_files(exported):
    """Consistency only: the files of a real server over HTTP, of `bsep export` and of the Python functions are the same."""
    import uvicorn

    from bsep_sim.engine.analysis import analyze, build_channels
    from bsep_sim.server.app import create_app
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(workers=1, warm=False), host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    try:
        while not server.started:
            assert th.is_alive()
            time.sleep(0.1)

        def get(fmt, what):
            body = json.dumps(dict(config=demo(), what=what)).encode()
            q = urllib.request.Request(f"http://127.0.0.1:{port}/api/export/{fmt}", body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(q, timeout=60) as r:
                return r.read().decode("utf-8")
        served = list(csv.DictReader(sio.StringIO(get("csv", "contour"))))
        channels = list(csv.DictReader(sio.StringIO(get("csv", "channels"))))
        dxf = polylines(get("dxf", "contour"))
    finally:
        server.should_exit = True
        th.join(20)
    res = analyze(io.load(DEMO), run_regen=False)
    t = table(exported / "contour.csv")
    for k in ("x_mm", "r_mm"):
        np.testing.assert_allclose([float(q[k]) for q in served], t[k], rtol=1e-12)
    np.testing.assert_allclose(t["r_mm"], res.contour.r * 1e3, rtol=1e-12)
    rows = export.channel_rows(res.contour, build_channels(res.config.cooling[0], res.contour))
    np.testing.assert_allclose([float(q["height_mm"]) for q in channels], [q["height_mm"] for q in rows], rtol=1e-12)
    np.testing.assert_allclose(dxf[0][1], np.column_stack([t["x_mm"], t["r_mm"]]), atol=1e-6)
