# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Regen channel CHT case for OpenFOAM (bsep_sim/cfd/coolant_case.py): mesh, data and reading, without OpenFOAM."""
import json
import math
import re

import numpy as np
import pytest

from bsep_sim.cfd import coolant_case as cc
from bsep_sim.cfd import openfoam as of
from bsep_sim.cfd.plume_case import _spread
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.textio import EXAMPLES
from bsep_sim.validation import outside


@pytest.fixture(scope="module")
def engine():
    return analyze(io.load(EXAMPLES.parent / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_copy(update=dict(transient=None, losses=None)))


@pytest.fixture(scope="module")
def case(engine):
    return cc.build(engine, 8, tables=True)


def test_section_and_cell_count(engine, case):
    """Flow area of the rectangle is the channel's: 2.4 mm circumferential x cos 30 x 2.0 mm at the exit, where the coolant enters."""
    m = case.meta
    assert m["w"][0] * m["h"][0] == pytest.approx(2.4e-3 * math.cos(math.radians(30)) * 2.0e-3, rel=1e-6)
    assert m["mdot"] == pytest.approx(engine.circuits[0]["mdot"] / 24)
    # length along the channel: meridian arc over cos 30
    x = np.linspace(*engine.circuits[0]["x_range"], 4000)
    arc = np.hypot(np.diff(x), np.diff([engine.contour.radius(v) for v in x])).sum()
    assert m["length"] == pytest.approx(arc / math.cos(math.radians(30)), rel=1e-4)
    cells = 0
    for region in ("fluid", "solid"):
        for n in re.findall(r"hex \([^)]*\) \((\d+ \d+ \d+)\)", case.files[f"system/{region}/blockMeshDict"]):
            cells += math.prod(map(int, n.split()))
    assert cells == case.cells


def test_hot_face_area_is_the_true_wall(engine, case):
    """Unrolled and sheared, the faces still add up to 2 pi r ds_meridian / 24 channels."""
    x = np.linspace(*engine.circuits[0]["x_range"], 4000)
    r = np.array([engine.contour.radius(v) for v in x])
    true = (2 * math.pi * 0.5 * (r[1:] + r[:-1]) * np.hypot(np.diff(x), np.diff(r))).sum() / 24
    s, y, area = cc._hot_grid(case.meta)
    assert area.sum() == pytest.approx(true, rel=2e-3)
    linear = cc.build(engine, 8, tables=False)        # one value of the linear condition for every face the reader makes up
    assert len(s) == int(re.search(r"refValue nonuniform List<scalar> (\d+)", linear.files["0/solid/T"])[1])
    assert (np.abs(y) < np.interp(s, case.meta["s"], case.meta["half_pitch"])).all()


def test_properties_both_forms(engine, case):
    f = case.files["constant/fluid/thermophysicalProperties"]
    assert "hTabulated" in f and "icoTabulated" in f
    # v1912: IPA crosses its pseudo-critical temperature, no polynomial follows it, so the properties are constants and it is said
    old = cc.build(engine, 8, tables=False)
    assert "rhoConst" in old.files["constant/fluid/thermophysicalProperties"] and old.meta["properties"]["constant_at"] == pytest.approx(348.8, abs=1)
    assert old.meta["properties"]["fit_error"]["mu"] > cc.FIT_LIMIT
    # the inlet speed goes with the density the case itself has, so the mass flow is the channel's in both forms
    for c in (case, old):
        U = float(re.search(r"internalField uniform \(([0-9.]+)", c.files["0/fluid/U"])[1])
        rho = float(re.search(r"rho (\d[0-9.]*);", c.files["constant/fluid/thermophysicalProperties"])[1]) if c is old else 789.4
        assert rho * U * c.meta["w"][0] * c.meta["h"][0] == pytest.approx(c.meta["mdot"], rel=2e-3)


def test_variable_cp_is_written_as_enthalpy(engine, case):
    """The solver's temperature is theta = T_in + (h - h_in) / cp0: the coolant has a constant cp there, its kappa / cp and the metal's
    kappa d theta are those of kelvin, so heat is conserved across the interface and nothing else changes."""
    m = case.meta
    T, th, cp = (np.array(m["theta"][k]) for k in ("T", "theta", "cp"))
    assert (np.diff(th) > 0).all() and np.interp(m["T_in"], T, th) == pytest.approx(m["T_in"])
    assert np.diff(th) == pytest.approx(0.5 * (cp[1:] + cp[:-1]) * np.diff(T) / m["cp0"], rel=1e-6)
    f = case.files["constant/fluid/thermophysicalProperties"]
    rows = lambda text, name: np.array(re.findall(r"\(([^() ]+) ([^() ]+)\)", re.search(name + r" (\(\(.*?\)\));", text)[1]), float).T      # noqa: E731
    assert rows(f, "Cp")[1] == pytest.approx([m["cp0"]] * 2)
    x, k = rows(f, "kappa")
    tab, _ = cc._table(__import__("bsep_sim.heat.regen", fromlist=["x"]).IPACoolant(), m["properties"]["pressure"], m["properties"]["T_from"], 1200.0)
    assert np.interp(np.interp(tab[:, 0], T, th), x, k / cc.SCALE) / m["cp0"] == pytest.approx(tab[:, 3] / tab[:, 2], rel=1e-6)
    x, k = rows(case.files["constant/solid/thermophysicalProperties"], "kappa")
    at = 900.0      # far from the cp peak, where the running mean changes nothing to speak of
    assert np.interp(np.interp(at, T, th), x, k / cc.SCALE) * np.interp(at, T, cp) / m["cp0"] == pytest.approx(np.polyval(m["k_wall"][::-1], at), rel=0.002)
    # the hot face expression reads the very table the metal has, so the flux it asks for is the flux that passes
    assert rows(case.files["0/solid/T"].replace("kap {", "kap_of {"), r"kap_of \{ type table; values")[1] == pytest.approx(k)
    # and the running mean keeps the integral of k dT: flat input is unchanged, a narrow dip is spread with its area kept
    z = np.arange(0.0, 1000.0, 1.0)
    y = np.where(np.abs(z - 500) < 5, 1.0, 10.0)
    a, b = cc._running_mean(z, y, cc.MEAN_WIDTH)
    assert b.min() > 8 and np.trapezoid(b, a) == pytest.approx(np.trapezoid(y[: int(a[-1]) + 1], z[: int(a[-1]) + 1]), rel=2e-3)


def test_uniform_metal_conductivity_is_unchanged_by_the_mean():
    x = np.array([0.0, 400.0, 900.0])
    assert cc._running_mean(x, np.full(3, 7.0), cc.MEAN_WIDTH)[1] == pytest.approx(7.0)


def test_hot_face_condition(engine, case):
    """With tables the face takes h_g (T_drive - T_wall) at the solved wall, as an expression of theta. v1912 keeps the linear mixed one."""
    hot = case.files["0/solid/T"]
    assert "exprMixed" in hot and "gradientExpr" in hot and "fn:Tk(T)" in hot
    s = cc._hot_grid(case.meta)[0]
    th = np.interp(900.0, case.meta["theta"]["T"], case.meta["theta"]["theta"])
    q, T_w = cc.wall_flux(case.meta, s, np.full(s.size, th))
    assert T_w == pytest.approx(900, abs=0.01)
    assert q == pytest.approx(np.interp(s, case.meta["s"], case.meta["h_g"]) * (np.interp(s, case.meta["s"], case.meta["T_drive"]) - T_w))
    assert "type mixed" in cc.build(engine, 8, tables=False).files["0/solid/T"]


def test_no_function_objects_and_predict(case):
    assert "functions" not in case.files["system/controlDict"]
    p = cc.predict(case)
    assert p["T_hot_max"] > p["T_out"] > case.meta["T_in"] and p["dp"] > 0 and p["heat"] > 0
    json.dumps(case.meta)


def test_refusals(engine):
    with pytest.raises(of.OpenFOAMError, match="cells across"):
        cc.build(engine, 2, tables=True)
    with pytest.raises(of.OpenFOAMError, match="no such cooling circuit"):
        cc.build(engine, 8, circuit=3, tables=True)
    q = engine.circuits[0]
    ch = q["channels"]
    old, ch.branch = ch.branch, lambda x: 2 if x > 0 else 1
    try:
        with pytest.raises(of.OpenFOAMError, match="split"):
            cc.build(engine, 8, tables=True)
    finally:
        ch.branch = old
    q["legs"].append(q["legs"][0])
    try:
        with pytest.raises(of.OpenFOAMError, match="legs"):
            cc.build(engine, 8, tables=True)
    finally:
        q["legs"].pop()


def test_field_parser():
    def get(t):
        return cc._values("x " + t, 1)
    assert get("uniform 3.5;") == 3.5
    assert get("uniform (1 0 0);").tolist() == [1, 0, 0]
    assert get("nonuniform List<scalar> 3(1 2 3);").tolist() == [1, 2, 3]
    assert get("nonuniform List<scalar> 3{7};").tolist() == [7, 7, 7]
    assert get("nonuniform List<vector>\n2\n(\n(1 2 3)\n(4 5 6)\n)\n;").tolist() == [[1, 2, 3], [4, 5, 6]]
    with pytest.raises((ValueError, AttributeError)):
        get("nonuniform List<scalar> 9\n(\n1\n2\n")          # half written


def fake_run(case, folder, Tf=900.0, state="finished", writes=5):
    """A run folder with fields of one uniform hot-face temperature and coolant that leaves with exactly the heat the face gives."""
    m = case.meta
    of.write_case(case, folder)
    job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    job.update(state=state, time=case.end)
    of._save(folder, job)
    s, _, area = cc._hot_grid(m)
    th = lambda T: float(np.interp(T, m["theta"]["T"], m["theta"]["theta"]))      # noqa: E731
    Q = float((cc.wall_flux(m, s, np.full(s.size, th(Tf)))[0] * area).sum())
    th_out = th(m["T_in"]) + Q / m["mdot"] / m["cp0"]
    T_out = float(cc.kelvin(m, th_out))
    flux = m["mdot"] * cc.SCALE ** 2
    for i in range(writes):
        d = folder / str(100 * (i + 1))
        for region, name, patches in (("solid", "T", {"hotWall": th(Tf)}), ("fluid", "T", {"inlet": th(m["T_in"]), "outlet": th_out}),
                                      ("fluid", "p", {"inlet": 3e5, "outlet": 1e5}), ("fluid", "phi", {"inlet": -flux, "outlet": flux})):
            (d / region).mkdir(parents=True, exist_ok=True)
            body = ""
            for patch, v in patches.items():
                value = f"nonuniform List<scalar> {s.size}{{{v}}}" if patch == "hotWall" else f"uniform {v!r}"
                body += f"\n    {patch}\n    {{\n        type calculated;\n        value {value};\n    }}"
            (d / region / name).write_text(f"internalField uniform 0;\nboundaryField\n{{{body}\n}}\n", encoding="utf-8")
    return Q, T_out


def test_read_monitor_and_outside_result(engine, case, tmp_path):
    Q, T_out = fake_run(case, tmp_path / "a")
    r = cc.read(tmp_path / "a")
    assert r["settled"] and r["not_checked"] is None
    assert r["T_hot_max"] == pytest.approx(900) and r["dp"] == pytest.approx(2e5) and r["T_out"] == pytest.approx(T_out)
    assert r["heat"] == pytest.approx(24 * Q) and abs(r["balance"]["hot_against_coolant_rise"]) < 1e-3 and abs(r["balance"]["mass_flow"]) < 1e-9
    assert len(cc.monitor(tmp_path / "a")["iteration"]) == 5
    doc, tables = cc.outside_result(tmp_path / "a")
    out = outside.compare(outside.parse(doc, tables), engine.config, engine)
    assert out["status"] == outside.OPEN and all(c["status"] == outside.OPEN for c in out["checks"])
    assert any(row["quantity"] == "T_hot" and row["difference"] is not None for row in out["rows"])


def test_read_says_why_not(case, tmp_path):
    with pytest.raises(of.OpenFOAMError, match="no results"):
        of.write_case(case, tmp_path / "e")
        cc.read(tmp_path / "e")
    fake_run(case, tmp_path / "s", state="stopped")
    assert "stopped" in cc.read(tmp_path / "s")["not_checked"]
    fake_run(case, tmp_path / "few", writes=2)
    assert cc.read(tmp_path / "few")["not_checked"] == "the run did not settle"


def test_section_pictures(case, tmp_path):
    fake_run(case, tmp_path / "p")
    nx, _, nw, _, nh, _ = case.meta["counts"]
    n = (len(case.meta["s"]) - 1) * nx * nw * nh
    d = tmp_path / "p" / "500" / "fluid"
    (d / "p").write_text(f"internalField nonuniform List<scalar> {n}{{2e5}};\nboundaryField\n{{\n}}\n", encoding="utf-8")
    (d / "U").write_text(f"internalField nonuniform List<vector> {n}{{(5 0 0)}};\nboundaryField\n{{\n}}\n", encoding="utf-8")
    ps, rho = cc.planes(tmp_path / "p")
    f = cc.fields.load(tmp_path / "p", next(p for p in ps if p.name == "throat"), rho)
    assert len(f["x"]) == nw * nh and len(f["triangles"]) and f["speed"] == pytest.approx(5) and f["p"] == pytest.approx(2)
    s = case.meta["cut_s"]["throat"]
    w, h, t = (np.interp(s, case.meta["s"], case.meta[k]) * 1e3 for k in ("w", "h", "t"))
    assert np.ptp(f["x"]) == pytest.approx(w) and (f["y"].min(), f["y"].max()) == pytest.approx((t, t + h))      # up to the four walls


def test_section_temperatures(case, tmp_path):
    """Temperatures that rise in a straight line across the wall come back at the corners of the section, each region with its own side of the channel edge."""
    fake_run(case, tmp_path / "t", writes=2)
    m = case.meta
    nx, nr, nw, nl, nh, nc = m["counts"]
    liner, h, close = (float(np.interp(m["cut_s"]["throat"], m["s"], m[k])) * 1e3 for k in ("t", "h", "c"))
    edge = np.r_[_spread(nh // 2, cc.GRADE) / 2, 0.5 + _spread(nh // 2, 1 / cc.GRADE)[1:] / 2]
    z = [np.linspace(0, liner, nl + 1), liner + edge * h, liner + h + np.linspace(0, close, nc + 1)]
    mid = [0.5 * (v[1:] + v[:-1]) for v in z]
    solid, fluid = [], []
    for k in range(3):                                        # blocks as blockMesh numbers them: rows along the channel, then across, then up
        for j, ny in enumerate((nr, nw, nr)):
            water = k == 1 and j == 1
            (fluid if water else solid).extend(np.repeat(300 + 20 * mid[k] if water else 900 - 100 * mid[k], ny * nx))
    seg = len(m["s"]) - 1
    for region, v in (("solid", solid), ("fluid", fluid)):
        th = np.interp(v, m["theta"]["T"], m["theta"]["theta"])
        rows = "\n".join(f"{a:.9g}" for a in np.tile(th, seg))
        (tmp_path / "t/200" / region / "T").write_text(f"internalField nonuniform List<scalar> {len(th) * seg}\n(\n{rows}\n)\n;\nboundaryField\n{{\n}}\n", encoding="utf-8")
    f = cc.fields.load(tmp_path / "t", next(p for p in cc.planes(tmp_path / "t")[0] if p.name == "T_throat"), 1.0)
    assert f["iteration"] == 200 and len(f["triangles"]) == 2 * (2 * nr + nw) * (nl + nh + nc) and f["y"].max() == pytest.approx(liner + h + close)
    metal = abs(f["temperature"] - (900 - 100 * f["y"])) < 0.5
    assert metal.any() and f["temperature"][~metal] == pytest.approx(300 + 20 * f["y"][~metal], abs=0.5)
    assert (~metal).sum() == (nw + 1) * (nh + 1) and metal.sum() == (2 * nr + nw + 1) * (nl + nh + nc + 1) - (nw - 1) * (nh - 1)
    # a run from before these pictures has the flow sections alone
    job = json.loads((tmp_path / "t/job.json").read_text(encoding="utf-8"))
    del job["meta"]["half_outside"]
    of._save(tmp_path / "t", job)
    assert [p.name for p in cc.planes(tmp_path / "t")[0]] == list(cc.PLANES)


@pytest.mark.skipif(of.find_install() is None, reason="needs OpenFOAM")
def test_runs_in_openfoam(engine, tmp_path):
    """Ten iterations: the mesh builds, the solver keeps the fluid temperatures physical and writes what read() needs."""
    case = cc.build(engine, 4, iterations=20)
    of.write_case(case, tmp_path / "c")
    assert of.run(tmp_path / "c")["state"] == "finished"
    r = cc.read(tmp_path / "c")
    assert 400 < r["T_hot_peak"] < 2000 and r["heat"] == pytest.approx(case.meta["march"]["heat"], rel=0.2)
    assert abs(r["balance"]["mass_flow"]) < 1e-3
