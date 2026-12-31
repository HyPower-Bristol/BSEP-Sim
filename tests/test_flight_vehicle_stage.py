# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Vehicle stage: engine thrust history, tank sizing, staging, recovery, limits and the engine for the highest apogee
(docs/models/flight.md). Each model has a hand calculation by another route beside it."""
import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.engine import io
from bsep_sim.flight import apogee as ap, atmosphere as atm, config as fc, engine_history as eh, recovery as rc, trajectory as tj

ROOT = Path(__file__).resolve().parents[1]
G0 = 9.80665
RAW = yaml.safe_load((ROOT / "configs/flight_example.yaml").read_text(encoding="utf-8"))


def flight(**kw):
    return fc.FlightConfig.model_validate({**copy.deepcopy(RAW), "mode": "3dof", **kw})


@pytest.fixture(scope="module")
def res():
    return eh.analysed(io.load(ROOT / "configs/demo_3kN_40bar.yaml"))


# --- engine history ---------------------------------------------------------------------------------------------------------------

def test_steady_history_is_the_design_point(res):
    h = eh.steady(res, 5.0)
    f_sl = res.mdot * G0 * res.summary["isp_sl_delivered"]
    assert h.thrust[0] - 101325.0 * h.exit_area == pytest.approx(f_sl, rel=1e-6)
    assert (h.m_ox, h.m_fuel) == (pytest.approx(5 * res.mdot_ox), pytest.approx(5 * res.mdot_fuel))


def test_transient_impulse_by_the_trapezoid_areas(res):
    """Ramp profile: Pc rises over 0.25 s from t = 0, holds to 6 s, falls over 0.1 s. The area under Pc / Pc0 is 6 - 0.125 + 0.05 s."""
    from bsep_sim.engine.config import Transient
    tc = Transient(ox_lead=0.5, pc_ramp=0.25, burn=6.0, shutdown_ramp=0.1, fuel_lag=0.0)
    h, s = eh.transient(res, tc), eh.steady(res, 1.0)
    assert h.impulse == pytest.approx(s.thrust[0] * (6 - 0.125 + 0.05), rel=2e-3)
    # oxidiser leads by 0.5 s, fuel starts with Pc and falls from 6.05 s
    assert h.m_ox == pytest.approx(res.mdot_ox * (6.5 - 0.125 + 0.05), rel=2e-3)
    assert h.m_fuel == pytest.approx(res.mdot_fuel * (6.05 - 0.125 + 0.05), rel=2e-3)
    assert h.t[0] == 0.0 and h.thrust[0] == 0.0 and h.thrust[-1] == pytest.approx(0.0, abs=1e-6)


def test_transient_history_is_the_curve_the_jacket_march_uses(res):
    """The Pc and fuel flow the transient cooling run was given, against the history, on the run's own times."""
    from bsep_sim.engine.analysis import transient
    from bsep_sim.engine.config import Transient
    tc = Transient(burn=1.0, t_after=0.5, closeout_thickness=1e-3, n_stations=10, n_liner=2)
    run, h = transient(res, tc), eh.transient(res, tc)
    t0 = -tc.ox_lead                                     # first flow, on the run's clock
    pc = np.interp(run.inputs["t"] - t0, h.t, h.pc, left=0, right=0) / res.config.operating.pc
    assert np.max(np.abs(pc - run.inputs["pc_n"])) < 0.03   # both are linear, sampled 5 ms apart on a 0.25 s ramp
    assert np.max(np.abs(np.interp(run.inputs["t"] - t0, h.t, h.mdot_fuel, left=0, right=0) - run.inputs["mdot"])) < 0.03 * res.mdot_fuel


def test_schedule_against_the_throttle_map(res):
    """Thrust and flow at 24 bar from engine.analysis.throttle_map, a full analysis at that Pc, against the scaled history."""
    from bsep_sim.engine.analysis import throttle_map
    cfg = res.config.model_copy(update=dict(cooling=None, losses=None, structures=None, feed=None, transient=None))
    row = throttle_map(cfg, [24e5], workers=1)[0]
    plain = eh.analysed(cfg)
    h = eh.schedule(plain, [0, 1, 2], [40e5, 24e5, 24e5])
    assert h.mdot_ox[-1] + h.mdot_fuel[-1] == pytest.approx(row["mdot"], rel=2e-3)
    assert h.thrust[-1] - 101325.0 * h.exit_area == pytest.approx(row["thrust_sl_N"], rel=5e-3)


def test_schedule_with_changing_mixture(res):
    h = eh.schedule(res, [0, 2], [40e5, 40e5], [1.2, 1.8])
    assert h.mdot_ox[-1] / h.mdot_fuel[-1] == pytest.approx(1.8) and h.mdot_ox[0] / h.mdot_fuel[0] == pytest.approx(1.2)
    # mdot = Pc At / c*, so the total flow follows the inverse of c*
    q = eh.QuasiSteady(res)
    assert (h.mdot_ox + h.mdot_fuel)[-1] / (h.mdot_ox + h.mdot_fuel)[0] == pytest.approx(q._cea(40e5, 1.2)[1] / q._cea(40e5, 1.8)[1], rel=1e-6)
    with pytest.raises(ValueError, match="increasing time"):
        eh.schedule(res, [0, 0], [1e5, 1e5])


def test_separation_time_is_reported(res):
    """Below the pressure for full flow the history says for how long. 40 to 0 bar over 4 s passes the limit at a known time."""
    pm = eh.QuasiSteady(res).pc_full_flow() / 1e5
    h = eh.schedule(res, [0, 4], [40e5, 0.0])
    assert 10 < pm < 30
    said = float(h.flags[0].split(" bar: ")[1].split(" s")[0])
    assert said == pytest.approx(4 * (pm / 40 - 0.02), abs=0.15)


def test_thrust_table_file(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("# stand\nt_s,thrust_N,mdot_ox,mdot_fuel\n0,2000,0.6,0.4\n4,1000,0.3,0.2\n", encoding="utf-8")
    h = eh.read_thrust(p, 0.003)
    assert (h.impulse, h.m_ox, h.m_fuel) == (6000.0, pytest.approx(1.8), pytest.approx(1.2)) and h.test_ambient_pa == 101325.0
    c = eh.apply(flight(), h)
    assert c.engine.thrust_sl == pytest.approx(1500.0) and c.engine.of == pytest.approx(1.5)
    p.write_text("t_s,thrust_N\n0,1\n1,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing column"):
        eh.read_thrust(p)


def test_flight_with_a_history_equals_the_constant_block():
    """The same thrust and flow given both ways fly the same."""
    a = flight()
    e = a.engine
    n = np.ones(2)
    h = eh.History(np.array([0, e.burn_time]), e.thrust_sl * n, e.mdot * e.of / (1 + e.of) * n, e.mdot / (1 + e.of) * n, e.exit_area, "x", test_ambient_pa=101325.0)
    x, y = (fc.simulate_flight(c, rtol=1e-8).summary for c in (a, eh.apply(a, h)))
    assert x["apogee_m"] == pytest.approx(y["apogee_m"], rel=1e-9)


def test_pad_hold_until_thrust_exceeds_weight():
    """Thrust rising from zero to 2 T over 1 s lifts off when T = m g sin(el), with the mass then left."""
    c = flight()
    t, F, md = [0.0, 1.0, 6.0], np.array([0.0, 4000.0, 4000.0]), np.array([0.0, 1.5, 1.5])
    h = eh.History(np.array(t), F, 0.6 * md, 0.4 * md, 0.0, "ramp", test_ambient_pa=101325.0)
    c = eh.apply(c, h).model_copy(update=dict())
    c.engine.exit_area = 0.0
    f = fc.simulate_flight(c, rtol=1e-8)
    m0 = fc.build(c)[0].mass.mass0
    g = G0 * math.sin(math.radians(85.0))
    # 4000 t = (m0 - 0.75 t^2) g, t from the quadratic. The table's gravity at the pad is 9.80665 within 1e-6
    a, b = 0.75 * g, 4000.0
    hand = (-b + math.sqrt(b * b + 4 * a * m0 * g)) / (2 * a)
    assert f.trajectory.events["liftoff"]["t"] == pytest.approx(hand, abs=2e-3)


# --- tanks ------------------------------------------------------------------------------------------------------------------------

def test_tank_sizing_against_the_burn_sweep():
    """The volumes sized for a burn, put into the separate burn-time sweep (optimise.sweeps, its own densities), give the burn back."""
    from bsep_sim.optimise import sweeps as sw
    cfg = io.load(ROOT / "configs/demo_3kN_40bar.yaml")
    p0 = sw.point(cfg)
    row = sw.sweep_burn(cfg, v_fuel_l=[10.0]).rows[0]
    rho_f, rho_o = row["m_fuel_kg"] / 0.010, row["m_ox_kg"] / (row["v_ox"] * 1e-3)
    c = flight()
    d = c.model_dump(mode="json")
    d["engine"].update(mdot=p0["mdot_fuel"] + p0["mdot_ox"], of=p0["mdot_ox"] / p0["mdot_fuel"], burn_time=7.0)
    d["ox_tank"]["density"], d["fuel_tank"]["density"] = rho_o, rho_f
    s = fc.size_tanks(fc.FlightConfig.model_validate(d), ullage=0.08)
    vol = [math.pi * k.radius ** 2 * k.length * 1e3 for k in (s.fuel_tank, s.ox_tank)]
    back = sw.sweep_burn(cfg, v_fuel_l=[vol[0]], v_ox_l=[vol[1]], usable=0.92).rows[0]
    assert back["t_fuel_s"] == pytest.approx(7.0, rel=1e-6) and back["t_ox_s"] == pytest.approx(7.0, rel=1e-6)


def test_tank_sizing_hand_numbers():
    """1.55 kg/s at O/F 1.9 for 8 s: oxidiser 8.1241 kg, 7.1202 L at 1141 kg/m3, 7.4950 L with 5 % ullage, 486.9 mm in a 140 mm tube."""
    s = fc.size_tanks(flight(), 0.05)
    assert s.ox_tank.mass == pytest.approx(8.1241, abs=1e-3) and s.ox_tank.length == pytest.approx(0.4869, abs=1e-4)
    assert s.fuel_tank.mass == pytest.approx(1.55 * 8 - 8.1241, abs=1e-3)
    # the liquid column of the mass model fills (1 - ullage) of the tank
    col = fc.build(s)[0].mass.propellant[0].lump(0.0)
    assert 2 * (s.ox_tank.x_outlet - col.x_cg) == pytest.approx(0.95 * s.ox_tank.length, rel=1e-9)


def test_tank_in_the_nose_is_checked_against_its_taper():
    """Example nose, 0.6 m long, 76.2 mm radius. By hand 0.3 m from the tip: 57.4 mm for the tangent ogive, 38.1 mm for a cone."""
    wide = ["the oxidiser tank is wider than the nose around it"]
    tank = lambda x_outlet=0.9, shape="tangent_ogive", **kw: fc.layout_flags(
        flight(body=dict(RAW["body"], nose_shape=shape), ox_tank=dict(RAW["ox_tank"], x_outlet=x_outlet, **kw)))
    assert tank(length=0.8, radius=0.07) == wide
    assert tank(length=0.6, radius=0.057) == [] and tank(length=0.6, radius=0.058) == wide
    assert tank(length=0.6, radius=0.038, shape="cone") == [] and tank(length=0.6, radius=0.039, shape="cone") == wide
    assert tank(x_outlet=1.2, length=0.6, radius=0.0762) == []      # starts where the nose ends


def test_overfilled_and_short_tanks_are_refused():
    with pytest.raises(ValueError, match="tank holds"):
        fc.build(flight(ox_tank=dict(RAW["ox_tank"], mass=5.0)))
    with pytest.raises(ValueError, match="exceeds capacity"):
        fc.build(flight(ox_tank=dict(RAW["ox_tank"], length=0.2)))
    assert "overlap" in fc.layout_flags(flight(ox_tank=dict(RAW["ox_tank"], x_outlet=3.2)))[0]


# --- staging ----------------------------------------------------------------------------------------------------------------------

def two_stage(**kw):
    low = dict(name="lower", sections=[dict(length=2.0, radius=0.0762)], fins=[RAW["fins"]], dry=[dict(mass=12.0, x_cg=5.2, i_transverse=4.0)],
               ox_tank=dict(RAW["ox_tank"], x_outlet=4.9), fuel_tank=dict(RAW["fuel_tank"], x_outlet=5.7),
               engine=dict(RAW["engine"], nozzle_station=6.0), separation_delay=0.5, ignition_delay=1.0)
    return flight(boosters=[{**low, **kw.pop("low", {})}], **kw)


def test_two_stages_in_vacuum_by_the_rocket_equation():
    """Vertical, no air, constant gravity: v = sum(ve ln(m0 / m1)) - g t, with the stage dropped between the burns."""
    e = dict(RAW["engine"], burn_time=4.0)
    c = two_stage(launch=dict(elevation_deg=90.0, rail_length=0.0), engine=e, low=dict(engine=dict(e, nozzle_station=6.0)))
    f = fc.simulate_flight(c, aero_forces=False, gravity="constant", rtol=1e-10)
    F = e["thrust_sl"] + 101325.0 * e["exit_area"]       # no ambient pressure
    ve, mp = F / e["mdot"], e["mdot"] * e["burn_time"]
    top, low = 28.0 + 4.0 + mp, 12.0 + mp
    t2 = 4.0 + 0.5 + 1.0
    v1 = ve * math.log((top + low) / (top + low - mp)) - G0 * t2
    v2 = v1 + ve * math.log(top / (top - mp)) - G0 * 4.0
    ev = {q["name"]: q for q in f.events}
    assert ev["ignition flight_example"]["t"] == pytest.approx(t2) and ev["separation lower"]["t"] == pytest.approx(4.5)
    assert ev["ignition flight_example"]["speed"] == pytest.approx(v1, rel=1e-6)
    assert ev["burnout flight_example"]["speed"] == pytest.approx(v2, rel=1e-6)
    assert f.summary["apogee_m"] == pytest.approx(ev["burnout flight_example"]["altitude"] + v2 ** 2 / (2 * G0), rel=1e-6)
    assert f.summary["liftoff_mass"] == pytest.approx(top + low)


def test_separation_keeps_the_state_and_drops_the_mass():
    """6-DOF: attitude, rate and velocity of the nose are unchanged across the separation, and the mass falls by the empty stage."""
    c = two_stage(mode="6dof")
    ph = fc.phases(c)
    la, w = fc._launch(c)
    a = tj.simulate(ph[0].rocket, la, w, stop="time", t_max=ph[0].t_separation)
    b = tj.simulate(ph[1].rocket, la, w, stop="time", t_max=ph[0].t_separation + 0.2, resume=a)
    assert b.t[0] == a.t[-1] and np.array_equal(b.pos[0], a.pos[-1])
    for k in ("vel_b", "quat", "omega"):
        assert getattr(b, k)[0] == pytest.approx(getattr(a, k)[-1], abs=1e-12)
    t = a.t[-1]
    assert ph[0].rocket.mass.properties(t)[0] - ph[1].rocket.mass.properties(t)[0] == pytest.approx(12.0, abs=1e-6)
    with pytest.raises(ValueError, match="same mode"):
        tj.simulate(ph[1].rocket, la, w, mode="3dof", resume=a)


def test_stage_that_never_climbs_is_refused():
    with pytest.raises(ValueError, match="not climbing|past apogee"):
        fc.simulate_flight(two_stage(low=dict(separation_delay=60.0)), rtol=1e-6)


# --- recovery ---------------------------------------------------------------------------------------------------------------------

def test_descent_reaches_the_terminal_speed():
    """v = sqrt(2 m g / (rho Cd A)): 20 kg under 6 m2 at Cd 0.8, sea level: sqrt(392.27 / (1.225 x 4.8)) = 8.168 m/s."""
    d = rc.descend(0.0, [0, 0, 1500.0], [0, 0, 0], 20.0, [rc.Device("main", 0.8, 6.0)])
    assert rc.terminal_speed(20.0, 4.8, 1.225) == pytest.approx(8.168, abs=1e-3)
    assert d.landing["rate"] == pytest.approx(8.168, rel=2e-3)


def test_fall_with_drag_against_the_closed_form():
    """Uniform air near the ground: v = vt tanh(g t / vt), z = vt^2 / g ln cosh(g t / vt)."""
    m, cda, h = 50.0, 0.05, 60.0
    d = rc.descend(0.0, [0, 0, h], [0, 0, 0.0], m, [], cda_body=cda)
    vt = rc.terminal_speed(m, cda, atm.density(h / 2))
    t = d.landing["t"]
    assert d.landing["rate"] == pytest.approx(vt * math.tanh(G0 * t / vt), rel=1e-3)
    assert vt ** 2 / G0 * math.log(math.cosh(G0 * t / vt)) == pytest.approx(h, rel=1e-3)


def test_drift_is_wind_times_time():
    d = rc.descend(0.0, [0, 0, 1000.0], [5.0, 0, 0], 20.0, [rc.Device("main", 0.8, 6.0)], wind=atm.Wind.constant(5.0, -2.0))
    assert d.landing["east"] == pytest.approx(5.0 * d.landing["t"], rel=1e-6)      # released at the wind speed: no relative motion
    assert d.landing["north"] == pytest.approx(-2.0 * d.landing["t"], rel=0.015)      # about a second is lost while it picks up the wind


def test_two_devices_events_and_loads():
    dv = [rc.Device("drogue", 0.8, 0.3, "apogee", delay=1.0), rc.Device("main", 0.8, 6.0, "altitude", altitude=300.0, opening_factor=1.5)]
    d = rc.descend(0.0, [0, 0, 1200.0], [0, 0, 0.0], 20.0, dv)
    a, b = d.devices
    assert a["t"] == pytest.approx(1.0) and a["speed"] == pytest.approx(G0, rel=2e-2)
    assert b["altitude"] == pytest.approx(300.0, abs=0.01)
    assert a["rate"] == pytest.approx(rc.terminal_speed(20.0, 0.24, atm.density(300.0)), rel=5e-3)
    assert b["load"] == pytest.approx(1.5 * 0.5 * atm.density(300.0) * b["speed"] ** 2 * 4.8, rel=1e-6)
    low = rc.descend(0.0, [0, 0, 100.0], [0, 0, 0.0], 20.0, [dv[1]])          # apogee below the opening height: opens at once
    assert low.devices[0]["t"] == 0.0
    never = rc.descend(0.0, [0, 0, 5.0], [0, 0, 0.0], 20.0, [rc.Device("late", 0.8, 1.0, "apogee", delay=30.0)], cda_body=0.01)
    assert "did not open" in never.flags[0]


def test_dropped_stage_lands_and_limits_are_checked():
    c = two_stage(low=dict(recovery=[dict(name="booster chute", diameter=1.5, cd=0.8)]),
                  recovery=[dict(name="drogue", diameter=0.6, cd=0.8), dict(name="main", diameter=2.5, cd=0.8, event="altitude", altitude=300)],
                  checks=dict(min_rail_exit_speed=20.0, max_landing_speed=5.0, min_static_margin=1.0, max_first_descent_rate=60.0))
    f = fc.simulate_flight(c, rtol=1e-6)
    d = f.dropped[0]
    assert d["name"] == "lower" and d["landing"]["rate"] == pytest.approx(rc.terminal_speed(12.0, 0.8 * math.pi * 1.5 ** 2 / 4, 1.225), rel=0.02)
    st = {r["name"]: r["status"] for r in f.checks}
    assert st["Speed leaving the rail"] == "pass" and st["Landing speed"] == "fail" and len(st) == 8
    json.dumps(f.events)


# --- drag table and other shapes --------------------------------------------------------------------------------------------------

def test_drag_table_switches_with_the_engine():
    c = flight(drag=dict(mach=[0, 3], cd_power_off=[0.5, 0.5], cd_power_on=[0.3, 0.3]))
    s = tj._Sim(fc.build(c)[0], *fc._launch(c), "variable", 0.5)
    assert (s._ca(1.0, 1e7, True), s._ca(1.0, 1e7, False)) == (0.3, 0.5)


@pytest.mark.parametrize("shape,k,vol", [("power", 0.5, 0.5), ("parabolic", 1.0, 8 / 15), ("ellipsoid", None, 2 / 3), ("haack", 0.0, 0.5)])
def test_nose_shapes_hold_their_volume(shape, k, vol):
    """Volume over that of the cylinder: 1 / (2 k + 1) for a power series, 8 / 15 for a full parabola, 2 / 3 for an ellipsoid, 1 / 2 for
    the Von Karman shape."""
    b = fc.Body(nose_shape=shape, nose_parameter=k, nose_length=0.5, radius=0.05, body_length=1.0)
    n = fc._nose(b)
    assert n.volume() / (math.pi * 0.05 ** 2 * 0.5) == pytest.approx(vol, rel=2e-3)
    f = fc.simulate_flight(flight(body=dict(RAW["body"], nose_shape=shape, nose_parameter=k)), rtol=1e-6)
    assert any("ogive used" in x for x in f.flags)


def test_nozzle_wider_than_the_body_is_refused():
    with pytest.raises(ValueError, match="wider than the aft end"):
        fc.build(flight(engine=dict(RAW["engine"], exit_area=0.05)))


# --- engine for the highest apogee ------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def engine_dict():
    d = io.load(ROOT / "configs/demo_3kN_40bar.yaml").model_dump(mode="json")
    d.update(cooling=None, losses=None, structures=None, feed=None, transient=None)
    return d


def _analyse(d, **kw):
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.optimise.spec import set_path
    d = copy.deepcopy(d)
    for k, v in kw.items():
        set_path(d, k.replace("__", "."), v)
    return analyze(EngineConfig.model_validate(d), run_regen=False)


def test_apogee_without_air_is_the_rocket_equation(engine_dict):
    r = _analyse(engine_dict)
    par = dict(flight=dict(copy.deepcopy(RAW), launch=dict(elevation_deg=90.0, rail_length=0.0)))
    s = ap.evaluate(r, par, aero_forces=False, gravity="constant")
    c = ap.vehicle_for(r, par)
    mp = r.mdot * c.engine.burn_time
    isp = eh.QuasiSteady(r).thrust_vac(40e5) / (r.mdot * G0)
    assert s["apogee_m"] == pytest.approx(ap.dv_estimate(isp, s["liftoff_mass_kg"], mp, c.engine.burn_time)[1], rel=3e-6)       # the search flies with a step tolerance of 1e-7
    # the burn ends when the first tank is empty
    v = [math.pi * k["radius"] ** 2 * k["length"] * k["density"] * 0.95 for k in (RAW["ox_tank"], RAW["fuel_tank"])]
    assert c.engine.burn_time == pytest.approx(min(v[0] / r.mdot_ox, v[1] / r.mdot_fuel))


def test_tank_wall_mass_is_the_thin_cylinder(engine_dict):
    r = _analyse(engine_dict)
    a, b = (ap.vehicle_for(r, dict(flight=RAW, **k)) for k in ({}, dict(sigma_over_rho=5e4, tank_p_over_pc=1.5)))
    # t = p r / sigma, mass = 2 pi r L t rho = 2 p V rho / sigma. 60 bar and 12.315 L: 2 x 6e6 x 0.012315 / 5e4 = 2.956 kg
    assert b.dry[-2].mass == pytest.approx(2.956, abs=1e-3) and len(b.dry) == len(a.dry) + 2


def test_best_mixture_agrees_with_a_scan_of_the_hand_formula(engine_dict):
    """Drag table at zero, vertical launch: the best O/F found by the optimiser on flown apogees must sit where the rocket-equation apogee,
    scanned separately, has its maximum."""
    from bsep_sim.optimise import Study, StudySpec
    fl = dict(copy.deepcopy(RAW), launch=dict(elevation_deg=90.0, rail_length=0.0), drag=dict(mach=[0, 9], cd_power_off=[0, 0]))
    st = Study(StudySpec.model_validate(ap.study(engine_dict, fl, of=(1.2, 2.6), method=dict(popsize=5, maxiter=5, refine_evals=15))), workers=1).run()

    def hand(of):
        r = _analyse(engine_dict, operating__of=float(of))
        c = ap.vehicle_for(r, dict(flight=fl))
        m0 = sum(l.mass for l in c.dry) + r.mdot * c.engine.burn_time
        f = eh.QuasiSteady(r).thrust_vac(40e5) - 0.5 * 101325.0 * eh.QuasiSteady(r).Ae       # ambient pressure at about half the sea-level value over the burn
        return ap.dv_estimate(f / (r.mdot * G0), m0, r.mdot * c.engine.burn_time, c.engine.burn_time)[1]
    ofs = np.arange(1.2, 2.601, 0.02)
    best = float(ofs[int(np.argmax([hand(x) for x in ofs]))])
    assert st.best["operating.of"] == pytest.approx(best, abs=0.04)


# --- command line and server ------------------------------------------------------------------------------------------------------

def test_cli_flight_with_an_engine(tmp_path, capsys):
    from bsep_sim import cli
    s, o = tmp_path / "s.csv", tmp_path / "o.csv"
    s.write_text("t_s,pc_bar\n0,0\n0.3,40\n4,40\n4.2,0\n", encoding="utf-8")
    y = tmp_path / "f.yaml"
    assert cli.main(["flight", str(ROOT / "configs/flight_example.yaml"), "--engine", str(ROOT / "configs/demo_3kN_40bar.yaml"), "--schedule", str(s), "--size-tanks",
                     "--mode", "3dof", "-o", str(o), "--save", str(y)]) == 0
    out = capsys.readouterr().out
    assert "throttle schedule" in out and "oxidiser tank" in out and o.read_text(encoding="utf-8").startswith("t_s,")
    assert cli.main(["flight", str(y)]) == 0                       # the saved config flies again
    assert cli.main(["flight", str(ROOT / "configs/flight_example.yaml"), "--profile", "transient"]) != 0


def test_server_tasks():
    from bsep_sim.server import inputs, tier3
    cfg = io.load(ROOT / "configs/demo_3kN_40bar.yaml")
    fl = dict(copy.deepcopy(RAW), mode="3dof", recovery=[dict(name="main", diameter=2.0, cd=0.8)])
    d = tier3.run_task("flight", cfg, dict(flight=fl, thrust=dict(mode="transient", burn=5.0, ullage=0.05)))
    assert d["history"]["m_ox"] == pytest.approx(d["tanks"]["ox"]["mass"]) and d["descent"]["devices"][0]["name"] == "main"
    assert "delivered" in d["history"]["source"]
    with pytest.raises(inputs.InputError):
        tier3.run_task("flight", cfg, dict(flight=fl, thrust=dict(mode="schedule", rows=[[0, 1]])))
    with pytest.raises(inputs.InputError):
        tier3.run_task("flight_apogee", cfg, dict(flight=fl, of=[2, 1]))


def test_the_picture_of_the_vehicle_has_the_centres_of_the_flight_model():
    """C.liftoffPoints works them out from the masses and the static margin of a flight. The flight model gives both directly."""
    import json
    import re
    import shutil
    import subprocess
    from pathlib import Path

    import yaml

    from bsep_sim.flight import config as fc
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    root = Path(__file__).resolve().parents[1]
    c = yaml.safe_load((root / "configs/flight_example.yaml").read_text(encoding="utf-8"))
    src = (root / "bsep_sim/web/cae/js/st_vehicle.js").read_text(encoding="utf-8")
    fn = re.search(r"  C\.liftoffPoints = .*?\n  \};\n", src, re.S)[0]
    rocket = fc.phases(fc.FlightConfig.model_validate(c))[0].rocket
    e = c["engine"]
    used = dict(ox=e["mdot"] * e["of"] / (1 + e["of"]) * e["burn_time"], fuel=e["mdot"] / (1 + e["of"]) * e["burn_time"])
    margin = 5.0
    d = dict(tanks={k: dict(mass=used[k], radius=c[f"{k}_tank"]["radius"]) for k in used}, summary=dict(liftoff_mass=rocket.mass.properties(0.0)[0], static_margin_0=margin))
    cases = [[c, d], [c, {**d, "summary": {**d["summary"], "liftoff_mass": 60.0}}], [{**c, "boosters": [{}]}, d], [c, None]]
    out = subprocess.run([node, "-e", "const C={},isNum=v=>typeof v==='number'&&isFinite(v);" + fn + f"console.log(JSON.stringify({json.dumps(cases)}.map(a=>C.liftoffPoints(...a))))"],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    got, heavy, staged, none = json.loads(out)
    assert got["cg"] == pytest.approx(rocket.mass.cg_station(0.0), rel=1e-6) and got["cp"] - got["cg"] == pytest.approx(margin * rocket.aero.reference_diameter, rel=1e-6)
    assert heavy is staged is none is None          # masses that do not add up give no point


def test_the_vehicle_and_extension_pages_say_why_there_is_no_result():
    from pathlib import Path
    js = Path(__file__).resolve().parents[1] / "bsep_sim/web/cae/js"
    v, x = ((js / n).read_text(encoding="utf-8") for n in ("st_vehicle.js", "st_extension.js"))
    assert "if (A.stage !== 'vehicle' || A.mode === 'test'" in v and "The vehicle is switched off" in v and "'after a flight'" in v          # never the engine on these pages
    assert "NOT CHECKED: an extension is worked out on a chamber with a cooling jacket" in x and "status: 'warn', why: dry()" in x
    assert "e.source.replace" in x and "Held with a source: " in x


def test_margin_and_acceleration_against_time():
    """The curves of the flight page: the margin at lift-off and its smallest value to burnout are those of the summary, and the acceleration on the
    straight climb without air is T/m - g."""
    f = fc.simulate_flight(flight(launch=dict(elevation_deg=90.0, rail_length=0.0)), aero_forces=False, gravity="constant")
    t, a, m = f.trajectory.t, f.diagnostics["acceleration"], f.diagnostics["margin"]
    i = int(np.argmin(np.abs(t - 0.5 * f.trajectory.rocket.mass.engine.burn_end)))
    assert a[i] == pytest.approx((RAW["engine"]["thrust_sl"] + 101325.0 * RAW["engine"]["exit_area"]) / f.diagnostics["mass"][i] - G0, rel=2e-3)
    up = m[t <= f.trajectory.rocket.mass.engine.burn_end + 1e-9]
    assert len(a) == len(m) == len(t) and f.summary["static_margin_min"] == pytest.approx(min(up.min(), f.summary["static_margin_0"]))


def test_varied_inputs_by_hand():
    from bsep_sim.flight import dispersion as dp
    c = two_stage()
    v = dp.varied(c, dict(wind_east=2.0, dry_mass=10.0, thrust=5.0, elevation=91.0 - c.launch.elevation_deg, azimuth=3.0))
    assert v.launch.wind_east == c.launch.wind_east + 2 and v.launch.elevation_deg == pytest.approx(89.0) and v.launch.azimuth_deg == pytest.approx(c.launch.azimuth_deg + 183.0)
    for a, b in ((c, v), (c.boosters[0], v.boosters[0])):
        vac_ = lambda e: e.thrust_sl + e.test_ambient_pa * e.exit_area
        assert b.dry[0].mass == pytest.approx(1.1 * a.dry[0].mass) and vac_(b.engine) == pytest.approx(1.05 * vac_(a.engine)) and b.engine.mdot == a.engine.mdot
    assert dp.varied(c, {}) == c


def test_spread_of_the_landing_point_follows_single_flights():
    """The landing points against the wind that was drawn have the slope of two flights at 1 m/s from the north and from the south."""
    from bsep_sim.flight import dispersion as dp
    c = fc.FlightConfig.model_validate(dict(RAW, mode="3dof", recovery=[dict(name="main", diameter=4.0, cd=0.8)]))
    north = [fc.simulate_flight(c.model_copy(update=dict(launch=c.launch.model_copy(update=dict(wind_north=w)))), rtol=1e-6).descent.landing["north"] for w in (-1.0, 1.0)]
    r = dp.flight_spread(c, dict(wind_north=1.0), n=10)
    slope = np.polyfit(r.inputs["wind_north"], r.outputs["landing_north_m"], 1)[0]
    assert r.n_ok == 10 and slope == pytest.approx((north[1] - north[0]) / 2, rel=0.05)
    assert r.stats("landing_east_m")["std"] < 0.05 * r.stats("landing_north_m")["std"]
    with pytest.raises(ValueError):
        dp.flight_spread(c, dict(drag=1.0), n=10)


def test_3dof_in_wind_against_6dof_and_without_air(tmp_path, capsys):
    """Wind acts through the air alone, so without air it changes nothing. With air, 3-DOF turns into the wind as 6-DOF does."""
    from bsep_sim import cli
    go = lambda rail, wind, mode="3dof", **kw: fc.simulate_flight(flight(mode=mode, launch=dict(elevation_deg=85.0, rail_length=rail, wind_east=wind)), descent=False, rtol=1e-6, **kw)
    for rail in (0.0, 0.5):
        assert go(rail, 8.0, aero_forces=False).trajectory.pos[-1] == pytest.approx(go(rail, 0.0, aero_forces=False).trajectory.pos[-1], abs=1e-6)
    for rail in (0.5, 6.0):
        a, b = go(rail, 3.0), go(rail, 3.0, "6dof")
        assert a.summary["apogee_m"] == pytest.approx(b.summary["apogee_m"], rel=0.001)
        assert a.trajectory.pos[-1][0] == pytest.approx(b.trajectory.pos[-1][0], abs=20)       # upwind, against a drift of 0.8 to 1 km
        assert not any("air meets" in f for f in a.flags)
    # a slow climb into a head or tail wind turns on the body lift: without it the apogee is 50 % off
    slow = [fc.simulate_flight(flight(mode=m, launch=dict(elevation_deg=85.0, rail_length=3.0, wind_north=2.0), engine=dict(RAW["engine"], thrust_sl=658.0, mdot=0.255, burn_time=48.6)),
                               descent=False, rtol=1e-6).trajectory.pos[-1] for m in ("3dof", "6dof")]
    assert slow[0] == pytest.approx(slow[1], rel=0.005, abs=1.0)
    for m in ("3dof", "6dof"):
        with pytest.raises(ValueError, match="no pitch inertia"):
            fc.simulate_flight(flight(mode=m, dry=[dict(name="all", mass=32.0, x_cg=2.14)]), descent=False, rtol=1e-6)
    loose = fc.simulate_flight(flight(mode="3dof", fins=dict(RAW["fins"], semispan=0.07)), descent=False, rtol=1e-6)
    assert loose.summary["static_margin_min"] < 0 and any("not stable" in f for f in loose.flags)
    assert any("air meets the vehicle at up to" in f for f in go(0.0, 3.0).flags)
    weak = tmp_path / "weak.yaml"
    weak.write_text(yaml.safe_dump(dict(RAW, mode="3dof", launch=dict(elevation_deg=85.0, rail_length=0.0), engine=dict(RAW["engine"], thrust_sl=250.0))), encoding="utf-8")
    assert cli.main(["flight", str(weak)]) == 1
    said = capsys.readouterr()
    assert "never lifted off" in said.err + said.out and "apogee" not in said.out


def test_the_spread_task_and_a_saved_vehicle():
    import base64
    from types import SimpleNamespace as NS

    from bsep_sim.server import inputs, st_vehicle as sv
    msgs, ctx = [], NS(progress=lambda f, m="": msgs.append(m), check=lambda: None, own_progress=lambda: None)
    p = dict(flight=dict(RAW, mode="3dof"), n=10)
    r = sv.flight_spread(None, dict(p, sd=dict(thrust=3.0)), ctx)
    s = r["stats"]["apogee_m"]
    assert r["ok"] == 10 and s["p5"] < s["p50"] < s["p95"] and len(r["east"]) == 10 and r["ellipse"]["a"] >= r["ellipse"]["b"] >= 0 and msgs[-1] == "flight 10 of 10"
    for bad in (dict(), dict(sd={}), dict(sd=dict(thrust=0)), dict(sd=dict(thrust=float("nan"))), dict(sd=dict(cd=1.0)), dict(sd=dict(thrust=1.0), n=3), dict(sd=dict(thrust=1.0), n=True)):
        with pytest.raises(inputs.InputError):
            sv.flight_spread(None, dict(p, **bad), ctx)
    wide = dict(p, flight=dict(p["flight"], ox_tank=dict(RAW["ox_tank"], radius=0.09)), sd=dict(thrust=3.0))
    assert any("wider than the body" in x for x in sv.flight_spread(None, wide, ctx)["flags"])      # a fault of the vehicle shows here too
    windy = dict(p, flight=dict(p["flight"], launch=dict(elevation_deg=85.0, rail_length=0.0, wind_east=3.0)), sd=dict(thrust=1.0))
    assert sv.flight(None, windy, ctx)["summary"]["apogee_m"] > 9000
    weak = dict(windy, flight=dict(windy["flight"], engine=dict(RAW["engine"], thrust_sl=250.0)))
    for task in (sv.flight, sv.flight_spread):
        with pytest.raises(inputs.InputError, match="never lifted off: the upward part of the thrust"):
            task(None, weak, ctx)
    c = fc.FlightConfig.model_validate(RAW).model_dump(mode="json")
    send = lambda name, text: sv.import_vehicle(dict(name=name, data=base64.b64encode(text.encode()).decode(), flight=RAW))
    assert send("Mine & yours.JSON", json.dumps(dict(c, name="Mine & yours")))["config"] == dict(c, name="Mine & yours")
    assert send("tabs.json", json.dumps(c, indent="\t"))["whole"]
    assert send("a.yaml", yaml.safe_dump(RAW))["config"] == c
    for text in ("a: &x [1]\nbody: *x", "[1, 2", "just words", json.dumps(dict(c, body={}))):
        with pytest.raises(inputs.InputError):
            send("a.yaml", text)


@pytest.mark.parametrize("thrust,burn,rail", [(700, 0.5, 1.0), (400, 8.0, 0.0), (1500, 2.0, 8.0)])
def test_6dof_after_a_short_burn_flies_to_apogee(thrust, burn, rail):
    """A long step across burnout tries velocities the vehicle never has, tail first among them: the angle of attack guard is for the
    flight itself. Before, these stopped with up to 179 degrees."""
    kw = dict(launch=dict(elevation_deg=85.0, rail_length=rail), engine=dict(RAW["engine"], thrust_sl=thrust, mdot=thrust / 2580, burn_time=burn))
    a, b = (fc.simulate_flight(flight(mode=m, **kw), descent=False, rtol=1e-6).summary["apogee_m"] for m in ("6dof", "3dof"))
    assert a == pytest.approx(b, rel=0.04, abs=0.5) and a > 1.0


@pytest.mark.parametrize("rail,wind", [(0.0, 5.0), (3.0, 8.0)])
def test_6dof_still_stops_when_the_flight_passes_the_angle_of_attack_limit(rail, wind):
    with pytest.raises(ValueError, match="angle of attack"):
        fc.simulate_flight(flight(mode="6dof", launch=dict(elevation_deg=85.0, rail_length=rail, wind_east=wind),
                                  engine=dict(RAW["engine"], thrust_sl=500, mdot=500 / 2580, burn_time=4.0)), descent=False, rtol=1e-6)
