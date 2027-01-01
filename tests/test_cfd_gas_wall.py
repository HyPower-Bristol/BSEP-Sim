# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""bsep_sim.cfd.gas_wall: isentropic edge from the Euler wall pressure, Euler edge against the 1-D edge in the uniform chamber and a long cone, energy and
monotone limits, wall-temperature inputs, flags, progress and cancel, the two-way wiring (docs/models/fast-gas-wall.md; validation in tools/validate_gas_wall.py)."""
import math
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.cfd import euler2d, gas_wall as gw
from bsep_sim.geometry import contour as C
from bsep_sim.heat import bartz

GAS = dict(p0=1.0e6, T0=1000.0, gamma=1.345, R=300.0, mu0=4.0e-5, pr=0.72, p_amb=1.0e3)
TW = 500.0


@pytest.fixture(scope="module")
def con():
    rt = 0.02
    return C.build(r_t=rt, r_c=2.5 * rt, l_cyl=0.2, theta_conv=math.radians(20), r_cu=rt, r1=4 * rt, r2=4 * rt, eps=4.0, divergent="cone",
                   alpha=math.radians(8), n=400)


@pytest.fixture(scope="module")
def flow(con):
    return euler2d.solve(con, p0=GAS["p0"], T0=GAS["T0"], gamma=GAS["gamma"], R=GAS["R"], p_amb=GAS["p_amb"], quality="fast")


@pytest.fixture(scope="module")
def res(con, flow):
    return gw.solve_gas_wall(con, TW, gas=GAS, flow=flow, n_steps=300)


def test_result_contract_and_consistency(res, flow):
    a = res.arrays()
    for k in ("x", "r", "mach_edge", "p_edge", "T_edge", "rho_u_edge", "tw", "T_aw", "h", "q", "st", "cf", "re_theta", "theta", "phi", "H", "delta_star",
              "mach_euler", "T_euler", "q_1d", "h_1d", "mach_1d", "rho_u_1d", "T_aw_1d"):
        assert k in a and a[k].shape == a["x"].shape and np.isfinite(a[k]).all(), k
    for k in ("q_peak", "x_q_peak", "q_peak_1d", "Q_wall", "Q_wall_1d", "seconds", "seconds_euler", "seconds_march", "euler_converged"):
        assert k in res.summary
    assert np.allclose(res.q, res.h * (res.T_aw - res.tw), rtol=1e-12)
    assert np.allclose(a["q_1d"], a["h_1d"] * (a["T_aw_1d"] - res.tw), rtol=1e-12)
    assert res.flow is flow and res.summary["passes"] == 1


def test_edge_is_isentropic_at_p0_T0(res):
    g, R, p0, T0 = GAS["gamma"], GAS["R"], GAS["p0"], GAS["T0"]
    f = 1 + 0.5 * (g - 1) * res.mach_edge ** 2
    assert np.allclose(res.T_edge * f, T0, rtol=1e-12)
    assert np.allclose(res.p_edge, p0 * f ** (-g / (g - 1)), rtol=1e-12)
    assert np.allclose(res.rho_u_edge, res.p_edge / (R * res.T_edge) * res.mach_edge * np.sqrt(g * R * res.T_edge), rtol=1e-12)


def test_euler_edge_recovers_a_given_pressure_distribution():
    g, p0 = GAS["gamma"], GAS["p0"]
    xw = np.linspace(-0.1, 0.1, 100)
    M = 1.2 + 1.8 * (xw + 0.1) / 0.2
    p = p0 * (1 + 0.5 * (g - 1) * M ** 2) ** (-g / (g - 1))
    x = np.linspace(-0.12, 0.11, 501)
    e = gw.euler_edge(dict(x=xw, p=p), x, GAS)
    Mi = 1.2 + 1.8 * (x + 0.1) / 0.2
    inside = (x >= xw[0]) & (x <= xw[-1])
    assert np.abs(e["mach"][inside] / Mi[inside] - 1).max() < 4e-3
    assert np.isfinite(e["mach"]).all() and e["mach"].min() > 0


def test_euler_edge_reduces_to_1d_in_uniform_chamber_and_long_cone(con, res):
    x, rt = res.x, con.r_t
    x0 = euler2d._x_start(con)
    ch = x < x0
    assert ch.sum() > 20
    m1 = res.one_d["mach"]
    assert np.abs(res.mach_edge[ch] / m1[ch] - 1).max() < 5e-3
    assert np.abs(res.q[ch] / res.one_d["q"][ch] - 1).max() < 0.01
    cone = x > 3 * rt + 0.0111
    assert np.abs(res.mach_edge[cone] / m1[cone] - 1).max() < 0.025
    assert np.abs(res.q[cone] / res.one_d["q"][cone] - 1).max() < 0.07


def test_energy_and_integral_checks(res):
    s = res.summary
    rx = np.gradient(res.r, res.x)
    Q = float(np.trapezoid(2 * math.pi * res.r * np.sqrt(1 + rx ** 2) * res.q, res.x))
    assert s["Q_wall"] == pytest.approx(Q, rel=1e-12)
    assert 0 < s["Q_wall_to_throat"] < s["Q_wall"]
    assert 0 < s["Q_over_enthalpy"] < 0.25            # the wall removes a small part of the enthalpy flow m cp (T0 - Tw)
    assert abs(s["Q_wall"] / s["Q_wall_1d"] - 1) < 0.15
    g = GAS["gamma"]
    gstar = GAS["p0"] * math.sqrt(g / (GAS["R"] * GAS["T0"])) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))
    assert gstar * math.pi * 0.02 ** 2 == pytest.approx(s["mdot_ideal"], rel=1e-12)
    assert abs(s["mdot_euler"] / s["mdot_ideal"] - 1) < 0.01


def test_monotone_limits_in_wall_temperature(con, flow):
    cold = gw.solve_gas_wall(con, 400.0, gas=GAS, flow=flow, n_steps=300)
    hot = gw.solve_gas_wall(con, 800.0, gas=GAS, flow=flow, n_steps=300)
    near = gw.solve_gas_wall(con, 999.0, gas=GAS, flow=flow, n_steps=300)
    i = cold.x > cold.x[0] + 0.01
    assert (cold.q[i] > hot.q[i]).all()
    assert near.summary["q_peak"] < 0.05 * hot.summary["q_peak"]
    assert (cold.h > 0).all() and np.isfinite(near.q).all()


def test_wall_temperature_forms_agree(con, flow, res):
    f = lambda x: TW
    for tw in (f, (np.array([-1.0, 1.0]), np.array([TW, TW]))):
        r = gw.solve_gas_wall(con, tw, gas=GAS, flow=flow, n_steps=300)
        assert np.allclose(r.q, res.q, rtol=1e-12)


def test_flags_and_input_checks(con, flow):
    r = gw.solve_gas_wall(con, None, gas=GAS, flow=flow, n_steps=300)
    assert r.summary["wall_source"] == "assumed" and np.allclose(r.tw, 0.25 * GAS["T0"])
    assert any(f.startswith("WALL_ASSUMED") for f in r.flags)
    assert any(f.startswith("START_ASSUMED") for f in r.flags)
    assert any(f.startswith("UNVALIDATED") for f in r.flags)
    assert any(f.startswith("FAST_MESH") for f in r.flags)
    with pytest.raises(ValueError):
        gw.solve_gas_wall(con, TW)
    with pytest.raises(ValueError):
        gw.solve_gas_wall(con, TW, gas={k: v for k, v in GAS.items() if k != "mu0"}, flow=flow)
    with pytest.raises(ValueError):
        gw.solve_gas_wall(con, TW, gas=GAS, flow=flow, re_theta0=0.0)
    with pytest.raises(ValueError):
        gw.solve_gas_wall(con, "engine", gas=GAS, flow=flow)


def test_progress_is_monotone_and_ends_at_one(con, flow):
    seen = []
    gw.solve_gas_wall(con, TW, gas=GAS, flow=flow, n_steps=300, progress=lambda f, m: seen.append((f, m)))
    fr = [f for f, _ in seen]
    assert fr == sorted(fr) and fr[0] == 0.0 and fr[-1] == 1.0 and len(fr) >= 3


def test_cancel_stops_before_and_inside_the_euler_solve(con):
    with pytest.raises(gw.GasWallCancelled):
        gw.solve_gas_wall(con, TW, gas=GAS, cancel=lambda: True)
    calls = []

    def cancel():
        calls.append(1)
        return len(calls) > 3

    with pytest.raises(gw.GasWallCancelled):
        gw.solve_gas_wall(con, TW, gas=GAS, cancel=cancel)
    assert len(calls) == 4                                  # stopped inside the first Euler iterations, not after the solve


def test_two_way_displaces_the_wall_and_solves_again(con, flow, monkeypatch):
    seen = []

    def fake(contour, **kw):
        seen.append(contour)
        return flow

    monkeypatch.setattr(gw.euler2d, "solve", fake)
    r = gw.solve_gas_wall(con, TW, gas=GAS, two_way=True, iterations=2, n_steps=300)
    assert len(seen) == 3 and r.summary["passes"] == 3
    assert any(f.startswith("TWO_WAY") for f in r.flags)
    xs = np.linspace(con.x_injector, con.x_exit, 50)
    d = np.asarray(con.radius(xs)) - np.asarray(seen[1].radius(xs))
    assert np.abs(d).max() > 1e-6                                     # the wall moved
    assert np.abs(d).max() < 0.05 * con.r_t                            # by a boundary-layer fraction of the radius
    x0 = euler2d._x_start(con)
    ch = xs < x0
    assert np.ptp(d[ch]) < 1e-12                                       # the constant-area chamber stays cylindrical
    assert seen[1].r_t == pytest.approx(float(seen[1].r.min()))


def test_gas_from_engine_matches_the_demo_gas():
    import yaml
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    root = Path(__file__).resolve().parents[1]
    res = analyze(EngineConfig.model_validate(yaml.safe_load(open(root / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", encoding="utf-8"))), run_regen=False)
    g = gw.gas_from_engine(res)
    assert g["gamma"] == pytest.approx(1.2363485, rel=1e-6) and g["T0"] == pytest.approx(2205.703, rel=1e-6) and g["R"] == pytest.approx(440.9396, rel=1e-6)
    assert g["cp"] == pytest.approx(g["gamma"] * g["R"] / (g["gamma"] - 1), rel=1e-9)
    assert bartz.mach_from_area_ratio(2.0, g["gamma"], supersonic=True) > 1.0
