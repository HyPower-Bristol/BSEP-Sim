# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import numpy as np
import pytest

from bsep_sim.heat import regen
from bsep_sim.heat import transient as tr
from designs_before import design_path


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
    st = regen.march(con, ch, m, cool, p_in, T_in, gas, regen.h_dittus_boelter, k, n_stations=401).arrays()
    c = tr.TransientCircuit(con, ch, lambda T, p: {**vars(cool.state_Tp(T, p)), "boil": False}, regen.h_dittus_boelter,
                            k, lambda T: 450.0, 8200.0, t_closeout=1e-3, n_stations=25, n_liner=8, re_turb=2300.0)
    inp = tr.Inputs(mdot=lambda t: m, p_out=lambda t: float(st["p"][-1]), T_in=lambda t: T_in,
                    gas_q=lambda x, T, t: gas.q(x, T)[0])
    r = c.run(inp, (0, 20.0), c.initial(T_in), np.array([20.0]), rtol=1e-7, atol=1e-5)
    at = lambda key: np.interp(r.x, st["x"][::-1], st[key][::-1])          # noqa: E731  the fine march at the stations
    assert np.max(np.abs(r.T_wg[-1] - at("T_wg"))) < 0.5                         # 3.0 on the same coarse stations before
    assert np.max(np.abs(r.T_b[-1] - at("T_b"))) < 0.02 * (st["T_b"][-1] - T_in) and np.max(np.abs(r.p[-1] - at("p"))) < 0.01 * (st["p"][0] - st["p"][-1])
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


# --- stations ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("n,even", [(5, True), (9, True), (17, True), (9, False)])
def test_coolant_temperature_at_the_stations_is_exact_for_an_even_flux(n, even, monkeypatch):
    """T_b = T_in + Q' x / (m c_p). The coolant of a station used to be half a cell too warm, 1/(2 n) of the whole rise."""
    if not even:
        monkeypatch.setattr(tr, "stations", lambda con, ch, x0, x1, n: x0 + (x1 - x0) * np.linspace(0, 1, n) ** 1.7)
    ch = regen.Channels(n=2000, width=lambda x: 3e-3, height=lambda x: 2e-3, wall=lambda x: 1e-3)
    c = tr.TransientCircuit(FlatContour(), ch, const_props, lambda ctx: 2e4, lambda T: 20.0, lambda T: 500.0, 8000.0, t_closeout=1e-3, n_stations=n, n_liner=4)
    r = c.run(tr.Inputs(mdot=lambda t: 60.0, p_out=lambda t: 1e6, T_in=lambda t: 300.0, gas_q=lambda x, T, t: 1.2e7), (0, 10.0), c.initial(300.0), np.array([10.0]), rtol=1e-7, atol=1e-6)
    rise = 1.2e7 * 2 * math.pi * 2.0 * (0.05 - r.x) / (60.0 * 4000.0)                       # counterflow: in at x = 0.05
    assert rise.max() > 30.0 and r.T_b[-1] - 300.0 == pytest.approx(rise, abs=0.002 * rise.max())


class Nozzle:
    """Barrel, throat of 12 mm radius at 0, exit."""
    x_injector, x_exit, r_t = -0.12, 0.05, 0.012

    def radius(self, x):
        x = np.asarray(x, float)
        r = np.where(x < 0, np.minimum(0.030, 0.012 + 0.6 * -x), 0.012 + 0.3 * x)
        return r if r.ndim else float(r)


def test_station_rule():
    con = Nozzle()
    plain = regen.Channels(n=30, width=lambda x: 1.5e-3, height=lambda x: 1.5e-3, wall=lambda x: 0.8e-3)
    x = tr.stations(con, plain, con.x_injector, con.x_exit, 40)
    d = np.diff(x)
    assert len(x) == 40 and x[0] == con.x_injector and x[-1] == con.x_exit and np.all(d > 0) and np.abs(x).min() < 1e-9
    barrel, up, down = d[x[1:] < -0.04].min(), d[np.argmin(np.abs(x)) - 1], d[x[:-1] >= -1e-9].max()
    assert up < 0.55 * barrel                                                             # r_t d ln A/dx = 2 x 0.6 next to the throat: 1/2.2
    assert down < barrel and up < 0.3 * con.r_t
    step = regen.Channels(n=30, width=lambda x: 1.5e-3 if x < -0.08 else 1.0e-3, height=lambda x: 1.5e-3, wall=lambda x: 0.8e-3)
    y = tr.stations(con, step, con.x_injector, con.x_exit, 40)
    k = int(np.searchsorted(y, -0.08))
    assert np.diff(y)[k - 1] < 0.99 * np.diff(y)[2]                                       # closer at the change of the channels
    z = tr.stations(FlatContour(), plain, 0.0, 0.05, 11)
    assert z == pytest.approx(np.linspace(0, 0.05, 11))


@pytest.fixture(scope="module")
def demo():
    from pathlib import Path

    from bsep_sim.engine import analysis, io
    c = io.load(design_path("demo_3kN_40bar")).model_copy(update=dict(losses=None))
    return analysis.analyze(c)


@pytest.mark.slow
def test_time_to_the_limit_after_a_coolant_fault_with_the_default_stations(demo):
    """10 % less coolant from 2.0 s on. With 40 even stations the wall stayed below 1255 K for ever. It gets there after about half a second (0.52 s with 40, 80 and 160 stations, read between the time steps)."""
    from bsep_sim.engine import analysis
    from bsep_sim.engine.config import Transient
    prof = dict(t=[-0.25, 0.0, 0.25, 2.0, 2.1, 4.0, 4.2], pc=[0, 0, 1, 1, 1, 1, 0], fuel=[0, 0, 1, 1, 0.9, 0.9, 0], ox=[0, 0, 1, 1, 1, 1, 0])
    tc = Transient(profile="table", table=prof, burn=4.0, t_after=0.5, closeout_thickness=1.5e-3)
    assert tc.n_stations == 40
    run = analysis.transient(demo, tc)
    t, T = run.result.t, run.result.T_wg.max(axis=1)
    hot = (t > 2.0) & (T >= 1255.0)
    assert hot.any() and 0.40 < t[hot][0] - 2.0 < 0.65
    assert not any("TRANSIENT GRID" in f for f in run.flags)


@pytest.mark.slow
def test_start_and_cut_off_with_the_default_stations(demo):
    """Values that 160 stations give: peak hot wall 1173.6 K, coolant side after cut-off 1065.4 K. 40 even stations gave 1170.8 and 1047.1 K."""
    from bsep_sim.engine import analysis
    run = analysis.transient(demo, demo.config.transient)
    assert demo.config.transient.n_stations == 40
    assert run.summary["Twg_peak_K"] == pytest.approx(1173.6, abs=1.5) and run.summary["post_cutoff_Twc_max_K"] == pytest.approx(1065.4, abs=1.5)
    coarse = analysis.transient(demo, demo.config.transient.model_copy(update=dict(n_stations=12, burn=0.6, t_after=0.1)))
    assert any(f.startswith("TRANSIENT GRID") for f in coarse.flags)


def test_the_default_grid_of_the_example_engines_is_not_flagged():
    """The 1 kN example was flagged at 0.64 throat radii, where its hottest wall is within 0.5 K of 160 stations."""
    from pathlib import Path

    from bsep_sim.engine import analysis, io
    from bsep_sim.engine.config import Transient
    root = Path(__file__).resolve().parents[1] / "configs"
    c = io.load(root / "example_1kN_50bar.yaml").model_copy(update=dict(losses=None, structures=None, injector=None, transient=None))
    res = analysis.analyze(c)
    for n, coarse in ((40, False), (20, True)):
        run = analysis.transient(res, Transient(burn=0.3, t_after=0.1, n_stations=n, closeout_thickness=1.5e-3))
        assert any(f.startswith("TRANSIENT GRID") for f in run.flags) is coarse
