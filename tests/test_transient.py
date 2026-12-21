# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import numpy as np
import pytest

from bsep_sim.heat import regen
from bsep_sim.heat import transient as tr


class FlatContour:                      # radius 2 m: liner effectively planar
    x_injector, x_exit = 0.0, 0.05

    def radius(self, x):
        return 2.0


def const_props(T, p):
    return dict(rho=1000.0, h=4000.0 * T, cp=4000.0, mu=1e-3, k=0.6, T=T, boil=False)


def circuit(n_liner=24, coolant_h=lambda ctx: 1e9):
    ch = regen.Channels(n=2000, width=lambda x: 3e-3, height=lambda x: 2e-3, wall=lambda x: 1e-3)
    return tr.TransientCircuit(FlatContour(), ch, const_props, coolant_h, lambda T: 20.0, lambda T: 500.0, 8000.0,
                               t_closeout=1e-3, n_stations=3, n_liner=n_liner)


def test_flux_step_matches_slab_series():
    # hot face flux q from t = 0, cold face pinned (huge h_c, huge flow): exact series (Carslaw & Jaeger)
    q, k, L, a = 2e6, 20.0, 1e-3, 20.0 / (8000.0 * 500.0)
    c = circuit()
    inp = tr.Inputs(mdot=lambda t: 1e4, p_out=lambda t: 1e6, T_in=lambda t: 300.0, gas_q=lambda x, T, t: q)
    ts = np.array([0.02, 0.05, 0.1, 0.3])
    r = c.run(inp, (0, 0.3), c.initial(300.0), ts, max_step=1e-3, rtol=1e-8, atol=1e-6)
    for i, t in enumerate(ts):
        s = sum(8 / ((2 * n + 1) ** 2 * math.pi ** 2) * math.exp(-(2 * n + 1) ** 2 * math.pi ** 2 * a * t / (4 * L * L))
                for n in range(200))
        exact = 300.0 + q * L / k * (1 - s)
        assert r.T_wg[i, 1] == pytest.approx(exact, rel=5e-3)


def test_energy_closure_steady():
    # finite h_c: at steady state the coolant takes all the gas heat
    c = circuit(n_liner=6, coolant_h=lambda ctx: 2e4)
    inp = tr.Inputs(mdot=lambda t: 50.0, p_out=lambda t: 1e6, T_in=lambda t: 300.0, gas_q=lambda x, T, t: 1e6)
    r = c.run(inp, (0, 10.0), c.initial(300.0), np.array([10.0]))
    assert r.Q_coolant[-1] == pytest.approx(r.Q_gas[-1], rel=1e-4)


def test_laminar_nusselt_table():
    assert tr.nu_laminar_rect(1.0, 1.0) == pytest.approx(2.98)
    assert tr.nu_laminar_rect(1.5e-3, 3.0e-3) == pytest.approx(3.39)


class ConeContour:                      # sloped wall: exercises the contour arc length
    x_injector, x_exit = 0.0, 0.08

    def radius(self, x):
        return 0.03 - 0.15 * np.asarray(x) if np.ndim(x) else 0.03 - 0.15 * x


class ConstCoolant:
    def state_Tp(self, T, p):
        return regen.SimpleState(T=T, p=p, rho=800.0, h=2500.0 * T, cp=2500.0, mu=1e-3, k=0.15)

    def state_ph(self, p, h):
        return self.state_Tp(h / 2500.0, p)


class LinearGas:
    def q(self, x, Twg):
        return 4000.0 * (2500.0 + 5000.0 * x - Twg), None

    def t_drive(self, x):
        return 2500.0 + 5000.0 * x


def test_steady_limit_matches_march():
    con, cool, gas = ConeContour(), ConstCoolant(), LinearGas()
    ch = regen.Channels(n=40, width=lambda x: 1.5e-3, height=lambda x: 1.5e-3, wall=lambda x: 0.8e-3,
                        helix=lambda x: math.radians(40.0))
    k = lambda T: 10.0 + 0.01 * T       # noqa: E731
    m, T_in, p_in = 0.3, 300.0, 6e6
    st = regen.march(con, ch, m, cool, p_in, T_in, gas, regen.h_dittus_boelter, k, n_stations=25).arrays()
    c = tr.TransientCircuit(con, ch, lambda T, p: {**vars(cool.state_Tp(T, p)), "boil": False}, regen.h_dittus_boelter,
                            k, lambda T: 450.0, 8200.0, t_closeout=1e-3, n_stations=25, n_liner=8, re_turb=2300.0)
    inp = tr.Inputs(mdot=lambda t: m, p_out=lambda t: float(st["p"][-1]), T_in=lambda t: T_in,
                    gas_q=lambda x, T, t: gas.q(x, T)[0])
    r = c.run(inp, (0, 20.0), c.initial(T_in), np.array([20.0]), rtol=1e-7, atol=1e-5)
    assert np.allclose(r.x, st["x"])
    assert np.max(np.abs(r.T_wg[-1] - st["T_wg"])) < 3.0
    assert r.T_b[-1, -1] - T_in == pytest.approx(st["T_b"][-1] - T_in, rel=2e-3)
    assert r.Q_coolant[-1] == pytest.approx(r.Q_gas[-1], rel=1e-4)


def test_friction_continuous_across_transition():
    rr = 1e-3
    for re in (2300.0, 4000.0):
        assert tr._friction(re * (1 - 1e-9), rr) == pytest.approx(tr._friction(re * (1 + 1e-9), rr), rel=1e-6)


def test_hc_continuous_across_blend_band():
    c = circuit(n_liner=4, coolant_h=regen.h_dittus_boelter)
    c.re_turb = 1e4
    area, dh = c.g[0]["area"], c.g[0]["dh"]
    m_of = lambda re: re * 1e-3 / dh * c.n * area        # noqa: E731  (mu = 1e-3 in const_props)
    for re in (2300.0, 8000.0, 12000.0):
        lo = c._hc(0, 300.0, 350.0, 1e6, m_of(re * (1 - 1e-7)))[0]
        hi = c._hc(0, 300.0, 350.0, 1e6, m_of(re * (1 + 1e-7)))[0]
        assert lo == pytest.approx(hi, rel=1e-4)
