# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Apogee of a vehicle for an engine design, and the study that moves O/F, Pc and area ratio to raise it (docs/models/flight.md,
section Engine for the highest apogee).

What is held: the airframe, its dry lumps, the two tank volumes and the launch. What follows the engine: thrust and flow (delivered
where the design has losses), the propellant load, the burn time and the exit area. Both tanks are filled for the same burn, so the one that
runs out first sets it and the other is part filled. With `sigma_over_rho` the tank walls are added as well: a thin cylinder that holds
p V at the working stress weighs 2 p V / (sigma / rho). Without it chamber pressure costs nothing in mass, and the optimum runs to the end
of its range or to a feed limit.

The flight is the 3-DOF point mass (zero angle of attack). UNVALIDATED.
"""
from __future__ import annotations

import math

METRICS = ("apogee_m", "flight_burn_s", "liftoff_mass_kg", "rail_exit_m_s")


def vehicle_for(res, params: dict):
    """FlightConfig of params["flight"] with this engine. Optional params: ullage (0.05), sigma_over_rho (m2/s2), tank_p_over_pc (1.5)."""
    from bsep_sim.flight import engine_history as eh
    from bsep_sim.flight.config import FlightConfig
    d = params["flight"]
    base = d if isinstance(d, FlightConfig) else FlightConfig.model_validate(d)
    if base.grain is not None:
        raise ValueError("the apogee study needs a liquid top stage with two tanks")
    q, ull = eh.QuasiSteady(res), float(params.get("ullage", 0.05))
    vol = lambda k: math.pi * k.radius ** 2 * k.length
    cap = [vol(k) * (1 - ull) * k.density for k in (base.ox_tank, base.fuel_tank)]
    burn = min(cap[0] / res.mdot_ox, cap[1] / res.mdot_fuel)
    f = q.thrust_vac(q.o.pc)
    h = dict(t=[0.0, burn], thrust=[f, f], mdot_ox=[res.mdot_ox] * 2, mdot_fuel=[res.mdot_fuel] * 2, test_ambient_pa=0.0, source="design point")
    out = base.model_dump(mode="json")
    out["engine"].update(history=h, exit_area=q.Ae)
    out["ox_tank"]["mass"] = out["fuel_tank"]["mass"] = None
    if params.get("sigma_over_rho"):
        p = float(params.get("tank_p_over_pc", 1.5)) * q.o.pc
        out["dry"] = out["dry"] + [dict(name=f"{n} tank wall", mass=2 * p * vol(k) / float(params["sigma_over_rho"]), x_cg=k.x_outlet - k.length / 2)
                                   for n, k in (("oxidiser", base.ox_tank), ("fuel", base.fuel_tank))]
    out["mode"] = "3dof"
    return FlightConfig.model_validate(out)


def evaluate(res, params: dict, **fly) -> dict:
    """The four METRICS for one analysed engine."""
    from bsep_sim.flight.config import simulate_flight
    cfg = vehicle_for(res, params)
    s = simulate_flight(cfg, descent=False, rtol=1e-7, max_step=1.0, **fly).summary
    return dict(apogee_m=s["apogee_m"], flight_burn_s=cfg.engine.burn_time, liftoff_mass_kg=s["liftoff_mass"], rail_exit_m_s=s.get("rail_exit_speed", 0.0))


def metric(name):
    """Function for optimise.metrics: one flight serves every metric of a design."""
    def fn(c):
        got = getattr(c.res, "_apogee", None)
        if got is None or got[0] is not c.params["flight"]:
            got = c.res._apogee = (c.params["flight"], evaluate(c.res, c.params))
        return got[1][name]
    return fn


def study(engine: dict, flight: dict, of=None, pc=None, eps=None, *, params: dict | None = None, method: dict | None = None, constraints=None,
          fast: bool = True, name="apogee") -> dict:
    """StudySpec dict: the highest apogee over any of O/F, Pc (Pa) and area ratio, each a (low, high) range. `fast` leaves out the
    cooling march and the losses that need it, so thrust is divergence-corrected. By default an engine whose nozzle would separate on
    the pad is refused."""
    par = dict(params or {}, flight=flight)
    vs = [dict(path=p, label=l, unit=u, scale=s, low=r[0] / s, high=r[1] / s) for p, l, u, s, r in
          (("operating.of", "Mixture ratio (O/F)", "", 1.0, of), ("operating.pc", "Chamber pressure", "bar", 1e5, pc), ("chamber.eps", "Area ratio", "", 1.0, eps)) if r]
    if not vs:
        raise ValueError("give a range for at least one of O/F, Pc and area ratio")
    if eps:
        engine = dict(engine, chamber={k: v for k, v in engine["chamber"].items() if k != "lambda_div"})
    if constraints is None:                 # the thrust used is that of a nozzle flowing full
        constraints = [dict(metric="pe_over_psep", op=">=", limit=1.0, label="nozzle flows full on the pad")]
    return dict(name=name, base=engine, variables=vs, objectives=[dict(metric="apogee_m", sense="max")], constraints=list(constraints),
                metric_params={m: par for m in METRICS}, record=[*METRICS[1:], "isp_ideal_s", "thrust_N", "pe_over_psep"],
                set=dict(cooling=None, losses=None, structures=None, transient=None, feed=None) if fast else {},
                method=dict(dict(name="de", popsize=6, maxiter=12, refine="coordinate", refine_evals=30), **(method or {})))


def dv_estimate(isp, m0, mp, burn, elevation=math.pi / 2, g=9.80665):
    """Rocket equation less gravity over the burn, and the drag-free apogee it gives: (speed, height). A hand check."""
    ve, tau = isp * g, m0 * burn / mp
    s = math.sin(elevation)
    v = -ve * math.log(1 - mp / m0) - g * s * burn
    x = burn / tau
    h = ve * tau * ((1 - x) * math.log(1 - x) + x) - 0.5 * g * s * burn ** 2
    return v, s * h + (v * s) ** 2 / (2 * g)
