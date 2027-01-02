# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Thrust-optimised bell, transonic start of the characteristic net, Rao's angle chart and the boundary-layer allowance
(docs/models/nozzle-moc.md). Published checks: Rao 1958 Tables 1 to 3 and SP-125 Fig 4-14."""
import copy
import csv
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.geometry import bell_angles as ba, contour as ct, moc, rao
from bsep_sim.nozzle import discharge as dc

ROOT = Path(__file__).resolve().parents[1]
D = math.degrees


def _rao_table(tag):
    rows = [r for r in csv.reader(x for x in (ROOT / "data/extracted/nozzle/rao1958_tables1-2_optimum_nozzles.csv").read_text(encoding="utf-8").splitlines() if x[0] != "#")]
    return np.array([[float(v) for v in r[1:]] for r in rows if r[0] == tag])


# --- transonic start line ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("g,R", [(1.2, 4.0), (1.23, 1.5), (1.4, 2.0), (1.4, 0.8)])
def test_start_line_carries_the_discharge_series_flow(g, R):
    """Mass flow integrated along the start line against the separately derived discharge-coefficient series."""
    m = rao._flux(rao.start_line(g, R, 128), g, -1)[0][-1] / rao.sonic_mass(g)
    assert 1 - m == pytest.approx(1 - dc.cd_inviscid_toroidal(R, g), rel=0.08)
    assert abs(m - dc.cd_inviscid_toroidal(R, g)) < 1e-3


def test_transonic_field_satisfies_the_equations_of_motion():
    """Irrotationality and the gas-dynamic equation by finite differences near the throat. The residual falls as the throat gets smoother,
    at least as the third order of the series says."""
    g, h = 1.25, 1e-4

    def residual(R):
        out = 0.0
        for x, r in ((0.0, 0.3), (0.0, 0.8), (0.05, 0.6)):
            f = lambda a, b: np.array(rao.transonic_velocity(a, b, g, R))
            u, v = f(x, r)
            ux, vx = (f(x + h, r) - f(x - h, r)) / (2 * h)
            ur, vr = (f(x, r + h) - f(x, r - h)) / (2 * h)
            a2 = (g + 1) / 2 - (g - 1) / 2 * (u * u + v * v)
            out = max(out, abs(vx - ur), abs((a2 - u * u) * ux - 2 * u * v * ur + (a2 - v * v) * vr + a2 * v / r))
        return out
    assert residual(10.0) < 2e-4
    assert residual(20.0) < residual(10.0) / 8


def test_sharp_throat_is_refused():
    with pytest.raises(ValueError, match="diverges"):
        rao.start_line(1.2, 0.4)


# --- optimum bell against Rao 1958 ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tag,eps,L,ME", [("1_nozzle_A", 19.36, 8.19, 3.5), ("2_nozzle_B", 4.973, 2.94, 2.6)])
def test_rao_1958_nozzles(tag, eps, L, ME):
    """Gamma 1.23, throat arcs 1.5 and 0.45. Rao fixed the exit Mach number and vacuum. Here only area ratio and length are given, and
    the wall, the exit Mach number and the vacuum optimum have to come out."""
    b = rao.bell(1.23, 1.5, 0.45, eps, L)
    assert b["mach_e"] == pytest.approx(ME, abs=0.006)
    assert abs(b["pa_opt"]) < 3e-4                                           # of the chamber pressure: the optimum is for vacuum
    sin2 = 2 / (1.23 * ME ** 2) / math.tan(math.asin(1 / ME))                 # his Eq 16
    assert D(b["theta_e"]) == pytest.approx(D(0.5 * math.asin(sin2)), abs=0.2)
    t = _rao_table(tag)
    if tag == "1_nozzle_A":
        t = t[np.abs(t[:, 0] - 5.43) > 1e-6]                                 # printed 3.32 between 3.16 and 3.95: a misprint for 3.62
    r, W = np.interp(t[:, 0], b["x"], b["r"]), b["wall"]
    assert np.max(np.abs(r - t[:, 1])) < 0.02
    far = t[:, 0] > 0.6                                                      # beside the arc he read a coarser net
    assert np.max(np.abs(rao._mach(np.interp(t[far, 0], W[:, 0], W[:, 3]), 1.23) - t[far, 2])) < 0.012
    assert np.max(np.abs(np.degrees(np.interp(t[far, 0], b["x"], b["theta"])) - t[far, 3])) < 0.4


def test_mass_and_thrust_close():
    """Mass flow and thrust through the control surface against the start line and the wall pressure."""
    for k in ((1.23, 1.5, 0.45, 19.36, 8.19), rao.key(1.2, 1.5, 0.382, 8.0, 0.8)):
        b = rao.bell(*k)
        assert abs(b["mass_err"]) < 1.5e-3 and abs(b["force_err"]) < 1.5e-3 and abs(b["slip"]) < 1e-3


def test_optimum_beats_the_other_bells_of_the_same_size():
    for lf in (0.6, 0.8, 1.0):
        best = rao.bell(*rao.key(1.2115, 1.5, 0.382, 7.5, lf))["lambda_div"]
        cut = moc.tic(1.2115, 0.382, 7.5, lf, 1.5)[6]
        assert 0 < best - cut < 0.002


def test_out_of_reach_says_so():
    with pytest.raises(ValueError, match="lengthen the bell"):
        rao.bell(*rao.key(1.4, 1.5, 0.382, 30.0, 0.5))


def test_euler_record():
    """Stored runs of the 2-D Euler solver on the same contours (tools/validate_optimum_bell.py): its thrust agrees with the characteristic
    net and ranks the optimum bell first."""
    rows = list(csv.DictReader(x for x in (ROOT / "data/validation/optimum_bell_euler.csv").read_text(encoding="utf-8").splitlines() if x[0] != "#"))
    for r in rows:
        if r["lambda_net"]:
            assert float(r["lambda_euler"]) == pytest.approx(float(r["lambda_net"]), abs=1e-3)
    demo = {r["contour"]: float(r["lambda_euler"]) for r in rows if r["case"] == "demo"}
    assert max(demo, key=demo.get) == "optimum"


# --- ideal bell with the transonic start --------------------------------------------------------------------------------------------

def test_transonic_start_improves_the_nets_own_checks():
    """An uncut ideal nozzle has a divergence efficiency of exactly 1 and carries its throat flow."""
    err = {}
    for R1 in (None, 1.5, 4.0):
        x, r, _, _, e, wall = moc.ideal(1.2115, 0.382, 3.0, R1=R1)
        err[R1] = abs(moc.lambda_wall(1.2115, wall, x[-1], r[-1] ** 2, R1) - 1), abs(e)
    assert max(err[1.5][0], err[4.0][0]) < 1.5e-4 < err[None][0]
    assert max(err[1.5][1], err[4.0][1]) < 3e-4 < err[None][1]


def test_upstream_arc_now_shapes_the_contour():
    a, b = (moc.tic(1.2115, 0.382, 7.5, 0.9, R) for R in (0.8, 4.0))
    assert D(b[4]) - D(a[4]) > 0.5


# --- angle chart ----------------------------------------------------------------------------------------------------------------------

def test_chart_nodes_and_ends():
    assert ba.rao_chart(20.0, 0.8) == pytest.approx((28.8, 9.1)) and ba.rao_chart(10.0, 0.6) == pytest.approx((31.7, 17.1))
    a, b, m = ba.rao_chart(10.0, 0.8), ba.rao_chart(12.5, 0.8), ba.rao_chart(math.sqrt(125.0), 0.8)
    assert m == pytest.approx([(p + q) / 2 for p, q in zip(a, b)], abs=1e-9)
    for bad in ((4.0, 0.8), (10.0, 0.5), (60.0, 0.8)):
        with pytest.raises(ValueError, match="chart"):
            ba.rao_chart(*bad)


@pytest.mark.parametrize("eps", [8.0, 15.0, 30.0])
@pytest.mark.parametrize("lf", [0.8, 1.0])
def test_chart_against_the_optimum_solved_here(eps, lf):
    """Rao's chart and the contours solved here share no numbers. The start angles agree within 1.1 degrees and the exit angles within 1.3."""
    c, o = ba.rao_chart(eps, lf), ba.optimum(eps, lf, 1.25)
    assert abs(o[0] - c[0]) < 1.1 and abs(o[1] - c[1]) < 1.3


# --- engine -------------------------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def demo():
    return yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))


def _run(d, **ch):
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d = copy.deepcopy(d)
    d["chamber"].update(ch)
    return analyze(EngineConfig.model_validate(d), run_regen=False)


def test_engine_with_the_optimum_bell(demo):
    r = _run(demo, divergent="toc", theta_n_deg=None, theta_e_deg=None)
    assert r.contour.r[-1] == pytest.approx(r.contour.r_t * math.sqrt(6.0), rel=1e-6)
    assert r.contour.x_exit == pytest.approx(0.85 * ct.cone_length(r.contour.r_t, 6.0, 0.8 * r.contour.r_t, math.radians(15)), rel=1e-6)
    assert r.summary["lambda_div"] == pytest.approx(0.9861, abs=2e-4) and "optimised" in r.contour.segments[-1][0]
    assert r.summary["moc_pa_optimum"] == pytest.approx(0.46e5, rel=0.05)


def test_engine_angles_from_the_chart(demo):
    r = _run(demo, theta_n_deg=None, theta_e_deg=None)
    tn, te = ba.rao_chart(6.0, 0.85)
    assert (r.summary["bell_theta_n_deg"], r.summary["bell_theta_e_deg"]) == (tn, te)
    k = len(r.contour.x) - 1
    assert D(math.atan((r.contour.r[k] - r.contour.r[k - 1]) / (r.contour.x[k] - r.contour.x[k - 1]))) == pytest.approx(te, abs=0.1)
    from bsep_sim.engine.config import EngineConfig
    for bad, why in ((dict(theta_n_deg=None), "both"), (dict(theta_n_deg=None, theta_e_deg=None, eps=4.0), "chart"), (dict(divergent="toc", r1_over_rt=0.4), "0.6")):
        d = copy.deepcopy(demo)
        d["chamber"].update(bad)
        with pytest.raises(ValueError, match=why):
            EngineConfig.model_validate(d)


def test_angles_follow_the_area_ratio(demo):
    """Left out, the angles are looked up for the area ratio in use, also when a sweep or a study changes it."""
    from bsep_sim.engine.analysis import build_contour
    from bsep_sim.engine.config import EngineConfig
    d = copy.deepcopy(demo)
    d["chamber"].update(theta_n_deg=None, theta_e_deg=None)
    c = EngineConfig.model_validate(d)
    big = c.model_copy(update=dict(chamber=c.chamber.model_copy(update=dict(eps=20.0))))
    assert ba.of_chamber(big.chamber) == ba.rao_chart(20.0, 0.85) != ba.of_chamber(c.chamber)
    assert build_contour(big, 0.01).r[-1] == pytest.approx(0.01 * math.sqrt(20))


def test_net_for_drawing(demo):
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.server import compute
    for kind in ("tic", "toc"):
        d = copy.deepcopy(demo)
        d["chamber"].update(divergent=kind)
        t = compute.tier1(EngineConfig.model_validate(d))
        n, wx, wr = t["moc_net"], np.array(t["geometry"]["contour_x_mm"]), np.array(t["geometry"]["contour_r_mm"])
        assert n["kind"] == kind and len(n["arc"]) > 5 and len(n["turning"]) > 3 and len(n["ae"]) > 1
        for ln in n["arc"] + n["turning"] + [n["ae"]]:
            p = np.array(ln)
            assert np.all(p[:, 1] <= np.interp(p[:, 0], wx, wr) + 0.02) and p[:, 0].max() <= wx[-1] + 0.02
        # T, the end of the throat arc, lies on the wall
        assert n["T"][1] == pytest.approx(np.interp(n["T"][0], wx, wr), abs=0.02)


# --- boundary-layer allowance -----------------------------------------------------------------------------------------------------------------

def _cone(n=400):
    x = np.linspace(-0.05, 0.1, n)
    return ct.Contour(x=x, r=0.01 + np.abs(x) * math.tan(math.radians(15)), r_t=0.01, x_injector=-0.05, x_exit=0.1, segments=(("c", -0.05, 0.1),))


def test_displaced_wall_is_the_normal_offset():
    """15 degree cone, displacement growing linearly to 0.2 mm: the wall moves out by delta* / cos(15 deg)."""
    from bsep_sim.nozzle.losses import BoundaryLayer, displaced_contour
    c = _cone()
    ds = np.interp(c.x, [-0.05, 0.1], [0.0, 2e-4])
    w = displaced_contour(c, BoundaryLayer(c.x, None, ds, ds, 0, 2e-4, 0, float(np.interp(0, c.x, ds))))
    assert w.r[-1] - c.r[-1] == pytest.approx(2e-4 / math.cos(math.radians(15)), rel=1e-4)
    assert w.x_exit == c.x_exit and w.r_t > c.r_t


def test_effective_area_ratio_by_hand_and_undone_by_the_allowance():
    """Area ratio of the core by hand from the printed displacements, and the core left inside the displaced wall is the designed one."""
    from bsep_sim.nozzle import losses
    c = _cone()
    kw = dict(mdot=1.0, mu0=9e-5, gamma=1.2, tw_over_t0=0.3)
    b = losses.boundary_layer(c, **kw)
    w = losses.displaced_contour(c, b)
    b2 = losses.boundary_layer(w, **kw)
    core = np.asarray(w.r) - np.interp(w.x, b2.x, b2.delta_star) / math.cos(math.radians(15))
    i = np.asarray(c.x) > 0.02
    assert np.max(np.abs(core[i] / np.asarray(c.r)[i] - 1)) < 5e-4


@pytest.mark.slow
def test_engine_reports_the_effective_area_ratio_and_exports(demo, tmp_path):
    from bsep_sim import cli
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    r = analyze(io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"))
    s, con = r.summary, r.contour
    slope = (con.r[-1] - con.radius(con.x_exit - 2e-3)) / 2e-3
    re_, rt = con.r[-1] * 1e3 - s["bl_delta_star_exit_mm"] * math.sqrt(1 + slope ** 2), con.r_t * 1e3 - s["bl_delta_star_throat_mm"]
    assert s["eps_effective"] == pytest.approx((re_ / rt) ** 2, rel=1e-6)
    assert cli.main(["export", str(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"), "--displacement", "-o", str(tmp_path)]) == 0
    rows = list(csv.DictReader(open(tmp_path / "contour.csv", encoding="utf-8")))
    assert float(rows[-1]["r_mm"]) - con.r[-1] * 1e3 == pytest.approx(s["bl_delta_star_exit_mm"] * math.sqrt(1 + slope ** 2), rel=0.02)
