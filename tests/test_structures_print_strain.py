# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Print distortion by the inherent-strain method (bsep_sim/structures/print_strain.py, docs/models/structures-print-strain.md)."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim import cli
from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.structures import print_strain as P

ROOT = Path(__file__).resolve().parents[1]
E, NU, EPS = 170e9, 0.3, -3e-3


def tube(R, t, L, n, through=1):
    return P.Wall(np.linspace(0, L, n + 1), [(lambda z: R - t / 2, lambda z: R + t / 2, P.stiffness(E, NU), through)])


def test_free_ring_shrinks_without_stress():
    """One layer: nothing holds it after the cut."""
    w = tube(0.03, 1e-3, 1e-3, 1)
    _, s1, u, s = w.build((EPS, 0.0, EPS))
    assert np.abs(s).max() < 1e-3 * np.abs(s1).max() and w.bore(u)[1] == pytest.approx(np.full(3, EPS * 0.0295), rel=1e-6)


def test_cylinder_against_shell_theory():
    R, t, L = 31e-3, 1e-3, 60e-3
    a, b = tube(R, t, L, 60), tube(R, t, L, 120)
    ua, ub = a.build((0.0, 0.0, EPS)), b.build((0.0, 0.0, EPS))
    z = a.zn[0::2]
    u = 2 * b.bore(ub[2])[1][0::4] - a.bore(ua[2])[1][0::2]
    mid = (z > 0.02) & (z < L - 1e-3)
    assert np.abs(u - P.cylinder(z, R, t, L, EPS, NU))[mid].max() < 0.02 * abs(R * EPS)
    assert P.cylinder(L, R, t, L, EPS, NU) == 0.0 and P.cylinder(0.0, R, t, 1.0, EPS, NU) == pytest.approx(R * EPS)
    # layers of zero height: twice the fine run less the coarse one
    s = 2 * b.faces(ub[1])[:, 60, 1] - a.faces(ua[1])[:, 30, 1]
    want = math.sqrt(3 / (1 - NU * NU)) * E * EPS
    assert s[0] == pytest.approx(want, rel=0.05) and s[1] == pytest.approx(-want, rel=0.05)


def test_forces_balance_after_the_cut():
    w = tube(0.03, 2e-3, 0.02, 20, 2)
    u1, s1, u, s = w.build((EPS, 0.001, EPS))
    every = np.arange(len(w.lay))
    f1, f = w._force(every, s1), w._force(every, s)
    assert np.abs(f1[: 2 * w.nc]).max() > 1e3 and np.abs(f).max() < 1e-6 * np.abs(f1).max()
    assert np.abs(u1[: 2 * w.nc]).max() == 0.0 and np.abs(u[: 2 * w.nc]).max() > 0.0


def test_mesh_refined_at_one_place_against_thin_layers_everywhere():
    R, L = 31e-3, 10e-3
    c = lambda v: (lambda z: v)          # noqa: E731
    rings = [(c(R), c(R + 0.8e-3), P.stiffness(E, NU), 1), (c(R + 0.8e-3), c(R + 2.8e-3), P.stiffness(E, NU, 0.66, hoop=False), 1), (c(R + 2.8e-3), c(R + 4.3e-3), P.stiffness(E, NU), 1)]
    out = []
    for z in (np.linspace(0, L, 126), P.heights(L / 2, L, 80e-6, 0.8e-3)):
        w = P.Wall(z, rings)
        s = w.build((EPS, 0.0, EPS))[3]
        k = int(np.argmin(np.abs(w.z - L / 2)))
        out.append(np.array([w.faces(s, q)[:, k:k + 8, 1].mean(1) for q in (0, 2)]))
    assert np.abs(out[0] - out[1]).max() < 0.06 * np.abs(out[0]).max()
    z = P.heights(0.004, 0.01, 40e-6, 1e-3)
    assert z[0] == 0.0 and z[-1] == 0.01 and np.diff(z).min() > 0 and np.diff(z)[np.searchsorted(z, 0.004)] == pytest.approx(40e-6, rel=0.05)


def test_estimate_takes_a_held_layer_to_yield():
    E_, nu, Sy = P.metal("IN718_wrought_Haynes")
    e = P.estimate(E_, nu, Sy)
    assert Sy == 638e6 and E_ * abs(e) / (1 - nu) == pytest.approx(Sy) and -0.0030 < e < -0.0018


def design(**ps):
    d = io.load("configs/demo_3kN_40bar.yaml").model_dump(mode="json")
    d["cooling"][0]["n_stations"] = 40
    d.update(losses=None, transient=None)
    if ps:
        d["structures"]["print_strain"] = ps
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(design())


def test_the_movement_follows_the_strain_and_the_print_direction(res):
    a, b = P.solve(res, EPS, layers=60), P.solve(res, 2 * EPS, layers=60)
    assert b["radial_cut"] == pytest.approx(2 * a["radial_cut"], rel=1e-9)
    assert a["x"][0] == pytest.approx(res.contour.x_injector) and np.abs(a["radial_plate"][0]) < 1e-12 and np.abs(a["radial_cut"][-1]) < 0.35 * np.abs(a["radial_cut"]).max()
    d = design()
    d.cooling[0].build = "nozzle_down"
    c = P.solve(analysis.analyze(d), EPS, layers=60)
    assert c["x"][0] == pytest.approx(res.contour.x_exit)


def test_verdicts(res, monkeypatch):
    monkeypatch.setattr(P, "stress_at", lambda *a, **k: {f: np.array([0.0, 1e8, 1e8, 0.0]) for f in P.FACES})          # the stress has its own test
    o = P.assess(res, layers=60)
    assert o["status"] == "NOT CHECKED" and "estimate" in o["why"] and "tolerance" in o["why"] and o["move_throat"] < 0 and o["area_change"] == pytest.approx(2 * o["move_throat"] / o["r_throat"], rel=0.01)
    assert P.assess(res, EPS, tolerance=1e-3, layers=60)["status"] == "PASS" and P.assess(res, EPS, tolerance=2e-5, layers=60)["status"] == "FAIL"
    s = P.assess(res, EPS, tolerance=1e-3, layers=60)
    near = P.assess(res, EPS, tolerance=abs(s["move_max"]) + 0.5 * s["numerical_error"], layers=60)
    assert near["status"] == "NOT CHECKED" and "numerical error" in near["why"]
    assert P.assess(res, tolerance=1e-3, layers=60)["status"] == "NOT CHECKED" and P.assess(res, tolerance=2e-5, layers=60)["status"] == "NOT CHECKED"          # an estimate decides nothing
    monkeypatch.setattr(P, "stress_at", lambda *a, **k: {f: np.array([0.0, 9e8, 0.0, 0.0]) for f in P.FACES})
    o = P.assess(res, EPS, tolerance=1e-3, layers=60)
    assert o["status"] == "NOT CHECKED" and "yields" in o["why"]


def test_what_the_method_does_not_cover_is_no_pass(res, monkeypatch):
    """The review cases: a strain of 0, a second cooling circuit, and a liner whose strength is that of treated metal."""
    from types import SimpleNamespace
    monkeypatch.setattr(P, "stress_at", lambda *a, **k: {f: np.array([0.0, 1e7, 1e7, 0.0]) for f in P.FACES})
    zero = P.assess(res, 0.0, tolerance=1e-3, layers=60)
    assert zero["status"] == "NOT CHECKED" and "strain of 0" in zero["why"]
    two = SimpleNamespace(**{**vars(res), "circuits": res.circuits * 2})
    o = P.assess(two, EPS, tolerance=1e-3, layers=60)
    assert o["status"] == "NOT CHECKED" and "2 cooling circuits" in o["why"] and P.assess(two, EPS, tolerance=2e-5, layers=60)["status"] == "FAIL"
    cu = SimpleNamespace(**{**vars(res), "config": res.config.model_copy(update=dict(liner="GRCop84_wrought"))})
    o = P.assess(cu, EPS, tolerance=1e-3, layers=60)
    assert o["status"] == "NOT CHECKED" and "treated metal" in o["why"] and o["as_built"] is False
    assert P.assess(res, EPS, tolerance=1e-3, layers=60)["status"] == "PASS"


def test_hand_calculation(res):
    from bsep_sim.validation import handcalc
    rows = [r for r in handcalc.engine_checks(analysis.analyze(design(strain=-0.003))) if r.sim == "Print distortion"]
    assert len(rows) == 1 and rows[0].status == "lines up", rows[0].ratio
    assert not [r for r in handcalc.engine_checks(res) if r.sim == "Print distortion"]


def test_starting_strain_carries_the_stress_into_the_section():
    """The section of cyclic.py with the strain of a self-balanced stress and no load shows that stress again."""
    from bsep_sim.structures import cyclic as cy
    st = {f: np.array([0.0, a, h, 0.0]) for f, a, h in (("hot", 200e6, 100e6), ("wet", -200e6, -100e6), ("inside", 0.0, 0.0), ("outside", 0.0, 0.0))}
    t, h, clo = 0.8e-3, 2.0e-3, 1.5e-3
    m = cy.Material("kin")
    s = cy.build_cell(2.0e-3, 4.0e-3, t, h, clo, m, cy.liner_thermal_props("IN718_wrought_Haynes"), mesh=(4, 4, 4, 4, 2))
    E0, nu0 = float(m.E(np.array(293.15))), float(m.nu(np.array(293.15)))
    a, b = P.start_strain(st, E0, nu0, t, h, clo)(s.Nmat @ s.X[1])
    s.ep[:, 0], s.ep[:, 1], s.ep[:, 2] = a, -(a + b), b
    assert s.advance(np.full(s.N, 293.15), 0.0, 0.0)
    k = s.nearest_vertex(0.5 * 3.0e-3, 0.0)
    assert s.vertex_value(s.sig[:, 2])[k] == pytest.approx(200e6, rel=0.15)
    c = P.start_strain(st, E0, nu0, t, h, clo, cap=50e6)(np.array([0.0]))
    assert abs(c[1][0]) < 0.35 * abs(P.start_strain(st, E0, nu0, t, h, clo)(np.array([0.0]))[1][0])


def _card(cfg, ans=None, steps=()):
    job = dict(script="r15_joints.js", cfg=json.loads(cfg.model_dump_json()), tasks={} if ans is None else {"st-pstrain": ans}, ids=["pstrainBody", "pstrainForm", "pstrain-msg"],
               steps=[{"card": "pstrain"}, *steps, {"stage": "structure"}])
    p = subprocess.run([shutil.which("node"), str(ROOT / "tests/cae_cards.js")], input=json.dumps(job), capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr[-500:]
    return json.loads(p.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_card_judges_nothing_without_a_strain_from_the_user():
    face = dict(axial=1e8, hoop=5e7)
    ans = dict(status="PASS", why="", given=True, strain=-0.003, move_throat=-4e-5, move_max=-1.3e-4, area_change=-0.006, yield_as_built=6.4e8, stress=dict(throat=dict(hot=face, wet=face)))
    run = [{"click": "pstrain-run"}]
    o = _card(design())
    assert "Not checked" in o["html"]["pstrainBody"] and "nothing is judged" in o["html"]["pstrainBody"] and not o["calls"] and 'id="pstrainBody"' in o["stage"]          # it does not run by itself
    for ps in (dict(), dict(tolerance=1e-4), dict(strain=-0.003)):          # even an answer that says PASS is not shown as one
        h = _card(design(**ps) if ps else design(), dict(ans, given="strain" in ps), run)["html"]["pstrainBody"]
        assert "Not checked" in h and 'class="rg pass"' not in h and "0.040" in h, ps
    full = design(strain=-0.003, tolerance=1e-4)
    assert 'class="rg pass"' in _card(full, ans, run)["html"]["pstrainBody"] and 'class="rg fail"' in _card(full, dict(ans, status="FAIL"), run)["html"]["pstrainBody"]
    assert "Not checked" in _card(full, dict(ans, status="NOT CHECKED", why="the wall yields"), run)["html"]["pstrainBody"]
    o = _card(full, ans, run + [{"cfg": json.loads(design(strain=-0.004, tolerance=1e-4).model_dump_json())}, {"card": "pstrain"}])
    assert "Out of date" in o["html"]["pstrainBody"] and 'class="rg pass"' not in o["html"]["pstrainBody"]
    assert "went wrong" in _card(full, dict(error="went wrong"), run)["html"]["pstrainBody"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_card_writes_strain_and_tolerance():
    put = lambda k, v: {"input": k, "value": v, "set": {"pstrain": k}}          # noqa: E731
    o = _card(design(), None, [put("strain", "-0.3"), put("tol", "0.1"), {"click": "pstrain-set"}])
    path, v = o["edits"][0]
    assert path == "structures.print_strain" and v["strain"] == pytest.approx(-0.003) and v["tolerance"] == pytest.approx(1e-4) and EngineConfig.model_validate(design(**v).model_dump())
    for k, bad in (("strain", "7"), ("strain", "x"), ("tol", "-1")):
        o = _card(design(), None, [put(k, bad), {"click": "pstrain-set"}])
        assert not o["edits"] and o["html"]["pstrain-msg"]
    assert 'value="-0.3"' in _card(design(strain=-0.003))["html"]["pstrainForm"]


@pytest.mark.slow
def test_command_line_task_and_first_fires(capsys):
    from bsep_sim.server import st_tasks

    class Ctx:
        def progress(self, *a):
            pass
    d = json.loads(json.dumps(st_tasks.print_strain(design(strain=-0.003, tolerance=1e-4), {}, Ctx())))
    assert d["status"] == "FAIL" and "more than the 0.100 mm" in d["why"] and set(d["stress"]) == {"throat", "hottest"} and d["stress"]["throat"]["wet"]["axial"] < 0
    assert cli.main(["printstrain", "configs/demo_3kN_40bar.yaml", "--fires", "2"]) == 0 and cli.main(["printstrain", "configs/demo_3kN_40bar.yaml", "--strict"]) == 3
    t = capsys.readouterr().out
    assert "NOT CHECKED" in t and "UNVALIDATED" in t and "with     the residual stress" in t and "did not converge" not in t
