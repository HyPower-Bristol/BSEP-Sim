# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Single-stage liquid vehicle schema for the API/CLI/UI: builds aero.Vehicle, vehicle.MassModel, trajectory.Rocket.

Stations x are measured aft from the nose tip (aero convention). All values are explicit inputs; the engine block can be
filled from an engine analysis (thrust_sl, mdot, O/F, exit area) and burns at constant thrust and flow for burn_time.
Thrust is taken as measured at test_ambient_pa (default sea level), so flight thrust gains (p_test - p_amb) A_e with
altitude (vehicle.Engine docstring).
"""
from __future__ import annotations

import math
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Body(_M):
    nose_shape: Literal["cone", "tangent_ogive", "ellipsoid"] = "tangent_ogive"
    nose_length: float = Field(gt=0)
    radius: float = Field(gt=0)
    body_length: float = Field(gt=0, description="cylinder length aft of the nose, m")
    roughness: float = Field(0.0, ge=0)


class Fins(_M):
    n: int = Field(ge=3)
    root_chord: float = Field(gt=0)
    tip_chord: float = Field(ge=0)
    semispan: float = Field(gt=0)
    sweep_x: float = Field(ge=0, description="root LE to tip LE axial distance, m")
    thickness: float = Field(gt=0)
    root_te_from_tail: float = Field(0.0, ge=0, description="distance of the root trailing edge forward of the tail, m")
    shear_modulus_psi: float | None = Field(None, gt=0, description="fin material G for the flutter screen")


class LumpIn(_M):
    name: str = ""
    mass: float = Field(gt=0)
    x_cg: float
    i_axial: float = Field(0.0, ge=0)
    i_transverse: float = Field(0.0, ge=0)


class TankIn(_M):
    x_outlet: float
    length: float = Field(gt=0)
    radius: float = Field(gt=0)
    density: float = Field(gt=0)


class EngineIn(_M):
    thrust_sl: float = Field(gt=0)
    mdot: float = Field(gt=0)
    of: float = Field(gt=0)
    burn_time: float = Field(gt=0)
    exit_area: float = Field(ge=0)
    nozzle_station: float = Field(description="station of the nozzle exit plane, m (normally the tail)")
    test_ambient_pa: float = 101325.0


class LaunchIn(_M):
    elevation_deg: float = Field(85.0, gt=0, le=90)
    azimuth_deg: float = 0.0
    rail_length: float = Field(ge=0)
    site_altitude: float = Field(0.0, ge=0)
    wind_east: float = 0.0
    wind_north: float = 0.0


class FlightConfig(_M):
    name: str
    body: Body
    fins: Fins
    dry: list[LumpIn]
    ox_tank: TankIn
    fuel_tank: TankIn
    engine: EngineIn
    launch: LaunchIn
    mode: Literal["6dof", "3dof"] = "6dof"
    allow_transonic: bool = False


def build(cfg: FlightConfig):
    from bsep_sim.flight import aero as ae
    from bsep_sim.flight import atmosphere as atm
    from bsep_sim.flight import trajectory as tj
    from bsep_sim.flight import vehicle as vh
    b, f, e = cfg.body, cfg.fins, cfg.engine
    nose = ae.make_nose(0.0, b.nose_length, b.radius, b.nose_shape)
    tail = b.nose_length + b.body_length
    fin = ae.FinSet(n=f.n, root_chord=f.root_chord, tip_chord=f.tip_chord, semispan=f.semispan, sweep_x=f.sweep_x,
                    x_root_le=tail - f.root_te_from_tail - f.root_chord, thickness=f.thickness)
    veh = ae.Vehicle([nose, ae.Cylinder(b.nose_length, b.body_length, b.radius)], [fin], roughness_m=b.roughness,
                     base_exit_area=e.exit_area)
    t = np.array([0.0, e.burn_time])
    md = np.full(2, e.mdot)
    eng = vh.Engine(t, np.full(2, e.thrust_sl), md, e.exit_area, e.nozzle_station, test_ambient_pa=e.test_ambient_pa)
    mo, mf = e.mdot * e.of / (1 + e.of), e.mdot / (1 + e.of)
    tanks = [vh.Tank("ox", cfg.ox_tank.x_outlet, cfg.ox_tank.length, cfg.ox_tank.radius, cfg.ox_tank.density,
                     mo * e.burn_time, t, np.full(2, mo)),
             vh.Tank("fuel", cfg.fuel_tank.x_outlet, cfg.fuel_tank.length, cfg.fuel_tank.radius, cfg.fuel_tank.density,
                     mf * e.burn_time, t, np.full(2, mf))]
    lumps = [vh.Lump(l.mass, l.x_cg, l.i_axial, l.i_transverse, l.name) for l in cfg.dry]
    mm = vh.MassModel(lumps, tanks, eng, x_ref=0.0)
    rocket = tj.Rocket(veh, mm, allow_transonic=cfg.allow_transonic)
    la = cfg.launch
    launch = tj.Launch(math.radians(la.elevation_deg), math.radians(la.azimuth_deg), la.rail_length, la.site_altitude)
    wind = atm.Wind.constant(la.wind_east, la.wind_north)
    return rocket, launch, wind


def fly(cfg: FlightConfig):
    """Trajectory to apogee plus a summary and flags. Raises the models' own validity errors (e.g. transonic)."""
    from bsep_sim.flight import flutter as fl
    from bsep_sim.flight import trajectory as tj
    rocket, launch, wind = build(cfg)
    tr = tj.simulate(rocket, launch, wind, mode=cfg.mode, stop="apogee")
    dg = tj.diagnostics(tr, wind)
    mach, q = np.asarray(dg["mach"]), np.asarray(dg["q"])
    out = dict(apogee_m=tr.apogee, t_apogee=float(tr.t[-1]), max_mach=float(mach.max()), max_q_pa=float(q.max()),
               liftoff_mass=float(rocket.mass.properties(0.0)[0]),
               static_margin_0=tj.static_margin(rocket, 0.0, max(0.05, float(mach[1]) if len(mach) > 1 else 0.1)))
    if tr.rail:
        out["rail_exit_speed"] = float(np.asarray(tr.rail["v"])[-1])
    flags = ["liquid-vehicle flight UNVALIDATED (no held apogee data); slosh, powered base drag, roll aero not modelled"]
    f = cfg.fins
    if f.shear_modulus_psi:
        ar = f.semispan ** 2 / (0.5 * (f.root_chord + f.tip_chord) * f.semispan)
        s = fl.fin_flutter_screen(ar, f.thickness / f.root_chord, f.tip_chord / f.root_chord, f.shear_modulus_psi)
        flags.append(f"fin flutter screen (Martin 1958, sea level): {s.status}")
    return tr, dg, out, flags
