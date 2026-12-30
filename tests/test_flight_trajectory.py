# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Equations of motion: analytic and conservation verification of the variable-mass 6-DOF/3-DOF integrator."""
import math

import numpy as np
import pytest

from bsep_sim.flight import aero, trajectory as tj, vehicle as vh
from bsep_sim.flight import atmosphere as atm

D, R = 0.1, 0.05
G0 = atm.G0


def make_aero():
    return aero.Vehicle([aero.make_nose(0.0, 0.4, R, "tangent_ogive"), aero.Cylinder(0.4, 1.6, R)],
                        [aero.FinSet(4, 0.2, 0.08, 0.1, 0.1, 1.8, 0.004, "rounded")])


def make_rocket(F=1500.0, mdot=0.6, tb=5.0, vary=False, mis=0.0, off=(0.0, 0.0), two_tanks=False, xref=1.0,
                dry=15.0, allow_transonic=True):
    tt = np.linspace(0.0, tb, 11)
    Ft = F * (1 + 0.3 * np.sin(tt)) if vary else F + 0 * tt
    md = mdot * (1 + 0.2 * np.cos(tt)) if vary else mdot + 0 * tt
    eng = vh.Engine(tt, Ft, md, 0.003, 2.0, misalign_angle=mis, misalign_azimuth=0.7, lateral_offset=off)
    if two_tanks:
        tanks = [vh.Tank("ox", 1.9, 1.0, 0.045, 1000.0, 3.2, tt, 0.7 * md), vh.Tank("fu", 1.2, 0.5, 0.045, 800.0, 1.5, tt, 0.3 * md)]
    else:
        tanks = [vh.Tank("ox", 1.9, 1.0, 0.045, 1000.0, 3.2, tt, md)]
    mm = vh.MassModel([vh.Lump(dry, 1.0, 0.02, 3.0)], tanks, eng, x_ref=xref)
    return tj.Rocket(make_aero(), mm, allow_transonic=allow_transonic)


def test_vacuum_ballistic_closed_form():
    # no thrust, no aero, constant g: x = x0 + v0 t - g t^2/2 with the launch-axis initial speed
    eng = vh.Engine(np.array([0.0, 1.0]), np.zeros(2), np.zeros(2), 0.0, 2.0)
    mm = vh.MassModel([vh.Lump(10.0, 1.0, 0.02, 3.0)], [], eng, x_ref=1.0)
    rk = tj.Rocket(make_aero(), mm)
    el, az, v0 = math.radians(50.0), math.radians(30.0), 80.0
    tr = tj.simulate(rk, tj.Launch(el, az, 0.0, initial_speed=v0), aero_forces=False, gravity="constant",
                     stop="time", t_max=6.0, dt_out=0.5, rtol=1e-12, atol=1e-12)
    axis = np.array([math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el)])
    for t, p in zip(tr.t, tr.pos):
        expect = v0 * axis * t - 0.5 * G0 * t * t * np.array([0, 0, 1.0])
        assert p == pytest.approx(expect, abs=1e-7)
    vi = tr.vel_inertial()
    assert vi[-1] == pytest.approx(v0 * axis - G0 * 6.0 * np.array([0, 0, 1.0]), abs=1e-7)


def test_vertical_vacuum_tsiolkovsky_with_gravity():
    F, mdot, tb = 1500.0, 0.6, 5.0
    rk = make_rocket(F, mdot, tb)
    m0, ve = rk.mass.mass0, F / mdot
    tau = m0 / mdot
    tr = tj.simulate(rk, tj.Launch(math.pi / 2, 0.0, 0.0), aero_forces=False, gravity="constant", stop="time",
                     t_max=tb, dt_out=0.5, rtol=1e-12, atol=1e-12)
    for t, p, v in zip(tr.t, tr.pos, tr.vel_b):
        x = t / tau
        assert v[2] == pytest.approx(-ve * math.log(1 - x) - G0 * t, abs=1e-8)
        assert p[2] == pytest.approx(ve * tau * ((1 - x) * math.log(1 - x) + x) - 0.5 * G0 * t * t, abs=1e-8)


def _rail_closed_form(rk, L):
    ve = 1500.0 / 0.6
    tau = rk.mass.mass0 / 0.6
    s = lambda t: (lambda x: ve * tau * ((1 - x) * math.log(1 - x) + x) - 0.5 * G0 * t * t)(t / tau)
    from scipy.optimize import brentq
    te = brentq(lambda t: s(t) - L, 1e-6, 2.0, xtol=1e-14)
    return te, -ve * math.log(1 - te / tau) - G0 * te


@pytest.mark.parametrize("mode", ["6dof", "3dof"])
def test_rail_exit_closed_form(mode):
    rk = make_rocket()
    L = 4.0
    te, ve_exit = _rail_closed_form(rk, L)
    tr = tj.simulate(rk, tj.Launch(math.pi / 2, 0.0, L), mode=mode, aero_forces=False, gravity="constant",
                     stop="time", t_max=1.0, rtol=1e-12, atol=1e-12)
    assert tr.events["rail_exit"]["t"] == pytest.approx(te, rel=1e-9)
    assert tr.events["rail_exit"]["v"] == pytest.approx(ve_exit, rel=1e-9)


def test_pad_hold_when_thrust_below_weight():
    rk = make_rocket(F=100.0)
    with pytest.raises(aero.ValidityError):
        tj.simulate(rk, tj.Launch(math.pi / 2, 0.0, 2.0), t_max=2.0)


def _momenta(tr, rk, r_e, that):
    mm, eng = rk.mass, rk.mass.engine
    ts = tr.t
    P, H, fp, fh = [], [], [], []
    prop = [mm.properties(t) for t in ts]
    inner = np.array([q[0] * np.array([0, 0, q[3]]) - q[1] * (r_e - np.array([0, 0, q[2]])) for q in prop])     # of the propellant moving inside
    rate = np.gradient(inner, ts, axis=0, edge_order=2)                 # the model leaves this force out, so it is added to the balance here
    for t, p, vb, q, w, pin, dpin in zip(ts, tr.pos, tr.vel_b, tr.quat, tr.omega, inner, rate):
        Rm = tj.quat_to_R(q)
        m, dm, zc, dzc, Ia, It, _, _ = mm.properties(t)
        rc = np.array([0, 0, zc])
        I = np.diag([It, It, Ia])
        P.append(Rm @ (m * (vb + np.cross(w, rc)) + pin))
        H.append(np.cross(p, P[-1]) + Rm @ (m * np.cross(rc, vb) + I @ w))
        mo = -dm
        ve = eng.thrust_at(t) / mo if mo > 0 else 0.0
        vex = Rm @ (vb + np.cross(w, r_e) - ve * that)
        fp.append(mo * vex - Rm @ dpin)
        fh.append(mo * np.cross(p + Rm @ r_e, vex) - np.cross(p, Rm @ dpin))
    cum = lambda f: np.concatenate([[np.zeros(3)], np.cumsum(0.5 * (np.array(f)[1:] + np.array(f)[:-1]) * np.diff(ts)[:, None], axis=0)])
    return np.array(P) + cum(fp), np.array(H) + cum(fh), np.abs(cum(fp)).max(), np.abs(cum(fh)).max()


@pytest.mark.parametrize("kw", [
    dict(),
    dict(vary=True, two_tanks=True, xref=0.7),
    dict(mis=0.02, off=(0.002, -0.001), vary=True, two_tanks=True, xref=0.7)])
def test_total_momentum_conserved_vehicle_plus_exhaust(kw):
    # vacuum, no gravity: linear and angular momentum of (vehicle + expelled propellant) is constant, including a
    # rotating, thrust-misaligned, variable-flow case (jet damping, Coriolis and thrust-offset terms all active)
    rk = make_rocket(**kw)
    eng = rk.mass.engine
    r_e = np.array([eng.lateral_offset[0], eng.lateral_offset[1], rk.mass.x_ref - eng.nozzle_station])
    tr = tj.simulate(rk, tj.Launch(math.radians(60), 0.3, 0.0, initial_speed=5.0), aero_forces=False, gravity="none",
                     stop="time", t_max=5.0, dt_out=0.005, rtol=1e-11, atol=1e-11, initial_omega=np.array([0.3, -0.2, 0.5]))
    P, H, sp, sh = _momenta(tr, rk, r_e, eng.thrust_direction())
    assert np.abs(P - P[0]).max() / sp < 5e-5
    assert np.abs(H - H[0]).max() / sh < 5e-5


def test_turn_does_not_depend_on_the_speed_of_the_observer():
    """The same powered flight in the same wind, seen from a frame moving sideways at 50 m/s: same attitude, positions 50 t apart."""
    rk, R = make_rocket(), tj.launch_attitude(math.radians(89.0), 0.4)
    la, seen = tj.Launch(math.radians(89.0)), []
    for u in (0.0, 50.0):
        start = tj.Trajectory(np.array([1.0]), np.array([[0.0, 0.0, 100.0]]), np.array([R.T @ np.array([u, 0.0, 60.0])]), np.array([tj.R_to_quat(R)]),
                              np.array([[0.1, -0.05, 0.2]]), "6dof", {}, la, rk)
        seen.append(tj.simulate(rk, la, atm.Wind.constant(10.0 + u, 0.0), stop="time", t_max=3.0, resume=start, rtol=1e-10, atol=1e-10))
    a, b = seen
    assert np.abs(a.quat - b.quat).max() < 1e-7 and np.abs(a.omega - b.omega).max() < 1e-6
    assert b.pos[-1] - a.pos[-1] == pytest.approx([100.0, 0.0, 0.0], abs=1e-5)


def test_torque_free_coast_energy_and_angular_momentum():
    eng = vh.Engine(np.array([0.0, 1.0]), np.zeros(2), np.zeros(2), 0.0, 2.0)
    tank = vh.Tank("ox", 1.9, 1.0, 0.045, 1000.0, 3.0, np.array([0.0, 1.0]), np.zeros(2))
    mm = vh.MassModel([vh.Lump(15.0, 1.3, 0.02, 3.0)], [tank], eng, x_ref=0.8)
    rk = tj.Rocket(make_aero(), mm)
    w0 = np.array([0.6, -0.4, 0.9])
    tr = tj.simulate(rk, tj.Launch(math.radians(70), 0.0, 0.0, initial_speed=20.0), aero_forces=False, gravity="none",
                     stop="time", t_max=20.0, dt_out=0.5, rtol=1e-12, atol=1e-12, initial_omega=w0)
    m, _, zc, _, Ia, It, _, _ = mm.properties(0.0)
    rc = np.array([0, 0, zc])
    I = np.diag([It, It, Ia])
    ke = lambda V, w: 0.5 * m * V @ V + m * V @ np.cross(w, rc) + 0.5 * w @ I @ w
    H = lambda q, p, V, w: np.cross(p, tj.quat_to_R(q) @ (m * (V + np.cross(w, rc)))) + tj.quat_to_R(q) @ (m * np.cross(rc, V) + I @ w)
    k0 = ke(tr.vel_b[0], tr.omega[0])
    h0 = H(tr.quat[0], tr.pos[0], tr.vel_b[0], tr.omega[0])
    for i in range(len(tr.t)):
        assert ke(tr.vel_b[i], tr.omega[i]) == pytest.approx(k0, rel=1e-8)
        assert H(tr.quat[i], tr.pos[i], tr.vel_b[i], tr.omega[i]) == pytest.approx(h0, rel=1e-7, abs=1e-6)
    assert tr.omega[-1] != pytest.approx(w0)       # the free body does move (non-spinning-axis precession)


@pytest.mark.parametrize("kw,dt", [(dict(), 0.5), (dict(vary=True, two_tanks=True, mis=0.01, off=(0.001, 0.0)), 0.05)])
def test_rk4_convergence_against_dop853(kw, dt):
    # order >= 3 (ratio about 16 per halving). The second rocket is badly aligned and tumbles, so it needs shorter steps
    rk = make_rocket(**kw)
    opts = dict(aero_forces=False, gravity="none", stop="time", t_max=5.0, initial_omega=np.array([0.1, 0.05, 0.2]))
    L = tj.Launch(math.radians(70), 0.0, 0.0, initial_speed=5.0)
    ref = tj.simulate(rk, L, rtol=1e-12, atol=1e-12, dt_out=5.0, **opts)
    errs = []
    for step in (dt, dt / 2, dt / 4):
        t = tj.simulate(rk, L, integrator="rk4", dt=step, **opts)
        errs.append(np.linalg.norm(t.pos[-1] - ref.pos[-1]) + 1e-300)
    assert errs[0] > errs[1] > errs[2]
    assert errs[0] / errs[1] > 8 and errs[1] / errs[2] > 8
    assert errs[2] < 5e-3


def test_3dof_matches_6dof_in_vertical_flight_with_aero():
    rk = make_rocket()
    La = tj.Launch(math.pi / 2, 0.0, 3.0)
    a6 = tj.simulate(rk, La, mode="6dof", rtol=1e-10, atol=1e-10)
    a3 = tj.simulate(rk, La, mode="3dof", rtol=1e-10, atol=1e-10)
    assert a6.apogee == pytest.approx(a3.apogee, rel=2e-5)
    assert 1000.0 < a6.apogee < 20000.0


def test_weathercocking_and_alpha_guard():
    rk = make_rocket()
    tr = tj.simulate(rk, tj.Launch(math.radians(85), 0.0, 3.0), wind=atm.Wind.constant(5.0, 0.0, 0.0))
    assert tr.apogee > 1000.0
    d = tj.diagnostics(tr, wind=atm.Wind.constant(5.0, 0.0, 0.0))
    assert d["alpha"].max() < math.radians(30.0)
    with pytest.raises(aero.ValidityError):
        tj.simulate(rk, tj.Launch(math.radians(85), 0.0, 3.0), wind=atm.Wind.constant(200.0, 0.0, 0.0))


def test_static_margin_positive_for_finned_vehicle():
    rk = make_rocket()
    assert tj.static_margin(rk, 0.0, 0.3) > 1.0
