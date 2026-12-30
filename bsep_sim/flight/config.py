# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Vehicle schema for the API, CLI and UI: builds aero.Vehicle, vehicle.MassModel and trajectory.Rocket, and flies them.

Stations x are measured aft from the nose tip of the complete vehicle (aero convention). All values are explicit inputs. The engine
block is either constant thrust and flow for burn_time, or a `history` (flight.engine_history). Thrust is taken as measured at
test_ambient_pa (default sea level), so flight thrust gains (p_test - p_amb) A_e with altitude (vehicle.Engine docstring).

The top-level blocks are the top stage. `boosters` lists the stages below it from the top down, so the last one fires first. Each
stage drops at its burnout plus separation_delay, and the stage above lights ignition_delay after that. No separation impulse.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator


MAX_BURN = 3600.0             # s, the longest burn a flight or a thrust history takes


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class SectionIn(_M):
    length: float = Field(gt=0)
    radius: float = Field(gt=0, description="radius at the aft end, m. The fore radius is that of the part ahead")


class Body(_M):
    nose_shape: Literal["cone", "tangent_ogive", "ellipsoid", "haack", "power", "parabolic"] = "tangent_ogive"
    nose_parameter: float | None = Field(None, ge=0, le=1, description="haack: 0 = Von Karman, 1/3 = LV-Haack. power: exponent. parabolic: 0 to 1")
    nose_length: float = Field(gt=0)
    radius: float = Field(gt=0)
    body_length: float = Field(ge=0, description="cylinder length aft of the nose, m")
    roughness: float = Field(0.0, ge=0)
    sections: list[SectionIn] = Field(default_factory=list, description="further body parts aft of the cylinder")


class Fins(_M):
    n: int = Field(ge=3)
    root_chord: float = Field(gt=0)
    tip_chord: float = Field(ge=0)
    semispan: float = Field(gt=0)
    sweep_x: float = Field(ge=0, description="root LE to tip LE axial distance, m")
    thickness: float = Field(gt=0)
    root_te_from_tail: float = Field(0.0, ge=0, description="distance of the root trailing edge forward of the stage's aft end, m")
    shear_modulus_psi: float | None = Field(None, gt=0, description="fin material G for the flutter screen")
    profile: Literal["rectangular", "rounded", "airfoil"] = "rectangular"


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
    mass: float | None = Field(None, gt=0, description="propellant loaded, kg. None = what the burn uses")


class GrainIn(_M):
    """Solid motor propellant: a cylinder whose centre and shape do not change as it burns."""
    mass: float = Field(gt=0)
    x_cg: float
    length: float = Field(gt=0)
    radius: float = Field(gt=0)


class HistoryIn(_M):
    t: list[float] = Field(min_length=2)
    thrust: list[float]
    mdot_ox: list[float]
    mdot_fuel: list[float] = Field(description="for a solid motor: zeros, with all flow in mdot_ox")
    test_ambient_pa: float = 0.0
    source: str = ""

    @model_validator(mode="after")
    def _check(self):
        if not len(self.t) == len(self.thrust) == len(self.mdot_ox) == len(self.mdot_fuel):
            raise ValueError("history columns must have equal length")
        if any(b <= a for a, b in zip(self.t, self.t[1:])) or self.t[0] < 0:
            raise ValueError("history time must start at or after 0 and increase")
        if self.t[-1] > MAX_BURN:
            raise ValueError(f"history longer than {MAX_BURN:g} s")
        return self


class EngineIn(_M):
    """With a `history` the thrust, flow, O/F and burn time fields are filled with its averages at sea level and are not used."""
    thrust_sl: float | None = Field(None, gt=0)
    mdot: float | None = Field(None, gt=0)
    of: float | None = Field(None, gt=0)
    burn_time: float | None = Field(None, gt=0, le=MAX_BURN)
    exit_area: float = Field(ge=0)
    nozzle_station: float = Field(description="station of the nozzle exit plane, m (normally the tail)")
    test_ambient_pa: float = 101325.0
    history: HistoryIn | None = None

    @model_validator(mode="after")
    def _fill(self):
        h = self.history
        if h is None:
            miss = [k for k in ("thrust_sl", "mdot", "burn_time") if getattr(self, k) is None]
            if miss:
                raise ValueError("give " + ", ".join(miss) + " or a history")
            return self
        t = np.asarray(h.t)
        T = float(t[-1] - t[0])
        mo, mf = float(np.trapezoid(h.mdot_ox, t)), float(np.trapezoid(h.mdot_fuel, t))
        f = np.maximum(np.asarray(h.thrust) + (h.test_ambient_pa - 101325.0) * self.exit_area, 0.0)
        self.thrust_sl = max(float(np.trapezoid(f, t)) / T, 1e-9)
        self.mdot, self.burn_time, self.of = max((mo + mf) / T, 1e-12), float(t[-1]), mo / mf if mf > 0 and mo > 0 else None
        self.test_ambient_pa = 101325.0
        return self


class DragIn(_M):
    """Axial drag coefficient against Mach, on the largest body cross-section. Replaces the drag build-up."""
    mach: list[float] = Field(min_length=2)
    cd_power_off: list[float]
    cd_power_on: list[float] | None = None

    @model_validator(mode="after")
    def _check(self):
        if len(self.mach) != len(self.cd_power_off) or (self.cd_power_on is not None and len(self.cd_power_on) != len(self.mach)):
            raise ValueError("drag columns must have equal length")
        if any(b <= a for a, b in zip(self.mach, self.mach[1:])):
            raise ValueError("drag Mach numbers must increase")
        return self


class DeviceIn(_M):
    name: str = "parachute"
    diameter: float = Field(gt=0, description="reference diameter of cd, m")
    cd: float = Field(gt=0)
    event: Literal["apogee", "altitude", "separation"] = "apogee"
    altitude: float = Field(0.0, ge=0, description="altitude event: height above the pad, m")
    delay: float = Field(0.0, ge=0)
    opening_factor: float = Field(1.0, ge=1)


class ChecksIn(_M):
    """Limits set by the user or by a launch site's rules. None = not checked."""
    min_rail_exit_speed: float | None = Field(None, gt=0)
    min_static_margin: float | None = None
    max_static_margin: float | None = None
    max_acceleration: float | None = Field(None, gt=0, description="m/s2")
    min_first_descent_rate: float | None = Field(None, gt=0, description="under the first device, m/s")
    max_first_descent_rate: float | None = Field(None, gt=0)
    max_landing_speed: float | None = Field(None, gt=0)
    max_landing_distance: float | None = Field(None, gt=0)


class LaunchIn(_M):
    elevation_deg: float = Field(85.0, gt=0, le=90)
    azimuth_deg: float = 0.0
    rail_length: float = Field(ge=0)
    site_altitude: float = Field(0.0, ge=0)
    wind_east: float = 0.0
    wind_north: float = 0.0


class _Propelled(_M):
    ox_tank: TankIn | None = None
    fuel_tank: TankIn | None = None
    grain: GrainIn | None = None
    engine: EngineIn

    @model_validator(mode="after")
    def _propellant(self):
        if self.grain is not None:
            if self.ox_tank or self.fuel_tank:
                raise ValueError("give either a grain or the two tanks")
        elif self.ox_tank is None or self.fuel_tank is None:
            raise ValueError("give ox_tank and fuel_tank, or a grain")
        elif self.engine.of is None:
            raise ValueError("a liquid stage needs engine.of, or a history with both flows")
        return self


class StageIn(_Propelled):
    """A stage below the top one."""
    name: str = "booster"
    sections: list[SectionIn] = Field(min_length=1)
    fins: list[Fins] = Field(default_factory=list)
    dry: list[LumpIn] = Field(min_length=1)
    separation_delay: float = Field(0.0, ge=0, description="burnout to separation, s")
    ignition_delay: float = Field(0.0, ge=0, description="separation to ignition of the stage above, s")
    drag: DragIn | None = Field(None, description="drag of the stack while this is its lowest stage")
    recovery: list[DeviceIn] = Field(default_factory=list)


class FlightConfig(_Propelled):
    name: str
    body: Body
    fins: Fins | None = Field(None, description="fins of the top stage")
    more_fins: list[Fins] = Field(default_factory=list)
    dry: list[LumpIn] = Field(min_length=1)
    launch: LaunchIn
    drag: DragIn | None = None
    boosters: list[StageIn] = Field(default_factory=list)
    recovery: list[DeviceIn] = Field(default_factory=list)
    checks: ChecksIn = Field(default_factory=ChecksIn)
    mode: Literal["6dof", "3dof"] = "6dof"
    allow_transonic: bool = False

    @property
    def tail(self) -> float:
        """Aft end of the top stage, m from the nose tip."""
        return self.body.nose_length + self.body.body_length + sum(s.length for s in self.body.sections)


def _nose(b: Body):
    from bsep_sim.flight import aero as ae
    if b.nose_shape in ("cone", "tangent_ogive"):
        return ae.make_nose(0.0, b.nose_length, b.radius, b.nose_shape)
    # Niskanen (2013) App. A profiles. The pressure drag of these shapes needs curves that are not held, so the ogive value is used.
    x = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, 201)))
    k = b.nose_parameter
    if b.nose_shape == "ellipsoid":
        r = np.sqrt(1.0 - (1.0 - x) ** 2)
    elif b.nose_shape == "power":
        r = x ** (0.5 if k is None else k)
    elif b.nose_shape == "parabolic":
        k = 1.0 if k is None else k
        r = (2.0 * x - k * x * x) / (2.0 - k)
    else:
        th = np.arccos(1.0 - 2.0 * x)
        r = np.sqrt(np.maximum(th - np.sin(2 * th) / 2 + (k or 0.0) * np.sin(th) ** 3, 0.0) / math.pi)
    return ae.make_nose(0.0, b.nose_length, b.radius, "table", table=(x, b.radius * r), drag_equivalent="tangent_ogive")


def _top_fins(cfg):
    return ([cfg.fins] if cfg.fins else []) + list(cfg.more_fins)


def _airframe(cfg: FlightConfig, n_boosters: int, exit_area: float):
    from bsep_sim.flight import aero as ae
    b = cfg.body
    comps, x, r = [_nose(b)], b.nose_length, b.radius
    if b.body_length > 0:
        comps.append(ae.Cylinder(x, b.body_length, r))
        x += b.body_length
    fins = []

    def add(sections, fin_list):
        nonlocal x, r
        for s in sections:
            comps.append(ae.Cylinder(x, s.length, r) if abs(s.radius - r) < 1e-9 else ae.Transition(x, s.length, r, s.radius))
            x += s.length
            r = s.radius
        for f in fin_list:
            fins.append(ae.FinSet(n=f.n, root_chord=f.root_chord, tip_chord=f.tip_chord, semispan=f.semispan, sweep_x=f.sweep_x,
                                  x_root_le=x - f.root_te_from_tail - f.root_chord, thickness=f.thickness, profile=f.profile))
    add(b.sections, _top_fins(cfg))
    for s in cfg.boosters[:n_boosters]:
        add(s.sections, s.fins)
    return ae.Vehicle(comps, fins, roughness_m=b.roughness, base_exit_area=exit_area)


def _aft_radius(cfg, k):
    """Body radius at the aft end of the stack with the first k boosters."""
    s = [x for q in [cfg.body, *cfg.boosters[:k]] for x in q.sections]
    return s[-1].radius if s else cfg.body.radius


def _engine(e: EngineIn, t0=0.0):
    """(vehicle.Engine, oxidiser flow, fuel flow) on a clock that starts at t0."""
    from bsep_sim.flight import vehicle as vh
    if e.history is not None:
        h = e.history
        t, f, mo, mf, amb = np.asarray(h.t), np.asarray(h.thrust), np.asarray(h.mdot_ox), np.asarray(h.mdot_fuel), h.test_ambient_pa
    else:
        t, one, of = np.array([0.0, e.burn_time]), np.ones(2), e.of
        f, amb = e.thrust_sl * one, e.test_ambient_pa
        mo, mf = (e.mdot * one, 0.0 * one) if of is None else (e.mdot * of / (1 + of) * one, e.mdot / (1 + of) * one)
    return vh.Engine(t + t0, f, mo + mf, e.exit_area, e.nozzle_station, test_ambient_pa=amb), mo, mf


def _propellant(s: _Propelled, t0=0.0):
    """Tanks or grain of one stage, on the engine's clock."""
    from bsep_sim.flight import vehicle as vh
    eng, mo, mf = _engine(s.engine, t0)
    t = eng.time
    if s.grain is not None:
        g, md = s.grain, eng.mdot
        used = float(np.trapezoid(md, t))
        if used > g.mass * (1 + 1e-3):
            raise ValueError(f"the grain holds {g.mass:.4g} kg and the burn uses {used:.4g} kg")
        return eng, [vh.Grain("grain", max(g.mass, used), g.x_cg, 0.5 * g.mass * g.radius ** 2,
                              g.mass * (3 * g.radius ** 2 + g.length ** 2) / 12, t, md)]
    out = []
    for name, k, m in (("ox", s.ox_tank, mo), ("fuel", s.fuel_tank, mf)):
        used = float(np.trapezoid(m, t))
        if k.mass is not None and used > k.mass * (1 + 1e-6):
            raise ValueError(f"{name} tank holds {k.mass:.4g} kg and the burn uses {used:.4g} kg")
        out.append(vh.Tank(name, k.x_outlet, k.length, k.radius, k.density, max(k.mass or used, used), t, m))
    return eng, out


@dataclass
class Phase:
    rocket: object
    t_ignition: float
    t_burnout: float
    t_separation: float | None      # None for the top stage
    name: str


def phases(cfg: FlightConfig) -> list[Phase]:
    """One entry per stack, first the complete vehicle, last the top stage alone."""
    from bsep_sim.flight import trajectory as tj
    from bsep_sim.flight import vehicle as vh
    lumps = lambda dry: [vh.Lump(l.mass, l.x_cg, l.i_axial, l.i_transverse, l.name) for l in dry]
    stack = [cfg, *cfg.boosters]
    out, t_ign = [], 0.0
    for k in range(len(stack) - 1, -1, -1):
        s = stack[k]
        eng, prop = _propellant(s, t_ign)
        dry = [l for q in stack[:k + 1] for l in lumps(q.dry)]
        dry += [p.lump(0.0) for q in stack[:k] for p in _propellant(q)[1]]        # stages still to fire carry a full load
        drag, r_aft = s.drag, _aft_radius(cfg, k)
        if s.engine.exit_area > math.pi * r_aft ** 2 * (1 + 1e-9):
            raise ValueError(f"{s.name}: the nozzle exit ({2e3 * math.sqrt(s.engine.exit_area / math.pi):.0f} mm across) is wider than the aft end of the body ({2e3 * r_aft:.0f} mm)")
        tab = None if drag is None else (drag.mach, drag.cd_power_off, drag.cd_power_on or drag.cd_power_off)
        rk = tj.Rocket(_airframe(cfg, k, s.engine.exit_area), vh.MassModel(dry, prop, eng, x_ref=0.0), allow_transonic=cfg.allow_transonic, ca_table=tab)
        t_bo = eng.burn_end
        t_sep = t_bo + s.separation_delay if k else None
        out.append(Phase(rk, t_ign, t_bo, t_sep, s.name))
        if k:
            t_ign = t_sep + s.ignition_delay
    return out


def _launch(cfg):
    from bsep_sim.flight import atmosphere as atm
    from bsep_sim.flight import trajectory as tj
    la = cfg.launch
    return (tj.Launch(math.radians(la.elevation_deg), math.radians(la.azimuth_deg), la.rail_length, la.site_altitude),
            atm.Wind.constant(la.wind_east, la.wind_north))


def build(cfg: FlightConfig):
    """(rocket at lift-off, launch, wind)."""
    return (phases(cfg)[0].rocket, *_launch(cfg))


def size_tanks(cfg: FlightConfig, ullage: float = 0.05, residual: float = 0.0) -> FlightConfig:
    """Copy of the config with the two tanks loaded and sized for the burn: mass = flow integral x (1 + residual), volume = mass /
    density / (1 - ullage), length = volume / (pi r^2) for a flat-ended cylinder. Radii and outlet stations stay as given."""
    if cfg.grain is not None:
        raise ValueError("a grain stage has no tanks to size")
    if not 0 <= ullage < 1 or residual < 0:
        raise ValueError("ullage must be from 0 up to 1 and residual at or above 0")
    e, mo, mf = _engine(cfg.engine)
    upd = {}
    for k, m in (("ox_tank", mo), ("fuel_tank", mf)):
        tk = getattr(cfg, k)
        mass = float(np.trapezoid(m, e.time)) * (1 + residual)
        upd[k] = tk.model_copy(update=dict(mass=mass, length=mass / tk.density / (1 - ullage) / (math.pi * tk.radius ** 2)))
    return cfg.model_copy(update=upd)


def layout_flags(cfg: FlightConfig) -> list[str]:
    """Tanks or grain of any stage that overlap each other, stick out of their stage or are wider than the body around them."""
    b, out, nose = cfg.body, [], _nose(cfg.body).radius
    # (front, aft, radius at each) of the body parts of each stage. The nose counts as a cylinder here, its taper is checked below
    parts, x, r = [[(0.0, b.nose_length + b.body_length, b.radius, b.radius)]], b.nose_length + b.body_length, b.radius
    for k, s in enumerate([b, *cfg.boosters]):
        if k:
            parts.append([])
        for q in s.sections:
            parts[k].append((x, x + q.length, r, q.radius))
            x, r = x + q.length, q.radius
    for k, s in enumerate([cfg, *cfg.boosters]):
        pre, front, aft = f"{s.name}: " if k else "", parts[k][0][0], parts[k][-1][1]
        if s.grain is not None:
            g = s.grain
            held = [("grain", g.x_cg - g.length / 2, g.x_cg + g.length / 2, g.radius)]
        else:
            held = [(f"{n} tank", t.x_outlet - t.length, t.x_outlet, t.radius) for n, t in (("oxidiser", s.ox_tank), ("fuel", s.fuel_tank))]
            over = min(held[0][2], held[1][2]) - max(held[0][1], held[1][1])
            if over > 1e-6:
                out.append(f"{pre}the two tanks overlap by {1e3 * over:.0f} mm")
        for n, a, z, rad in held:
            if a < front - 1e-9 or z > aft + 1e-9:
                out.append(f"{pre}the {n} reaches outside the {'stage' if k else 'body'}")
            room = [min(np.interp(np.clip([a, z], p, q), [p, q], [r0, r1])) for p, q, r0, r1 in parts[k] if min(z, q) - max(a, p) > 1e-9]
            if not k and a < b.nose_length:     # every nose profile is narrowest at one end of any stretch of it
                room += list(nose(np.clip([a, z], 0.0, b.nose_length)))
            if rad > min(room, default=b.radius if not k else parts[k][-1][3]) + 1e-9:
                out.append(f"{pre}the {n} is wider than the {'nose around it' if not k and a < b.nose_length and rad <= b.radius + 1e-9 else 'body'}")
    return out


def _devices(rows):
    from bsep_sim.flight.recovery import Device
    return [Device(d.name, d.cd, math.pi * d.diameter ** 2 / 4, d.event, d.altitude, d.delay, d.opening_factor) for d in rows]


def _body_cda(rocket):
    """Drag area of the body falling nose first at low speed: the build-up at Mach 0.3 and sea level."""
    from bsep_sim.flight import aero as ae
    from bsep_sim.flight import atmosphere as atm
    v = rocket.aero
    if rocket.ca_table is not None:
        return float(np.interp(0.3, rocket.ca_table[0], rocket.ca_table[1])) * v.reference_area
    re = atm.density(0.0) * 0.3 * atm.speed_of_sound(0.0) * v.length / atm.dynamic_viscosity(0.0)
    return ae.drag_coefficient(v, 0.3, re, False, rocket.cf_model).total * v.reference_area


def _check(rows, name, value, lo, hi, unit, why="not worked out in this flight"):
    """One row for a limit that is set. Without a finite value the row reads not_checked and says why, it is never dropped."""
    if lo is None and hi is None:
        return
    ok = value is not None and math.isfinite(value)
    rows.append(dict(name=name, value=float(value) if ok else None, min=lo, max=hi, unit=unit, note="" if ok else why,
                     status="not_checked" if not ok else "pass" if (lo is None or value >= lo) and (hi is None or value <= hi) else "fail"))


COAST_GUARD_Q = 300.0        # Pa, about 22 m/s at sea level: the turn-over at apogee is let through below this


@dataclass
class Flown:
    trajectory: object          # to apogee
    diagnostics: dict
    summary: dict
    flags: list
    events: list                # name, t, altitude, speed
    checks: list
    descent: object | None      # of the top stage, with the drag of its body alone when it has no recovery device
    dropped: list               # descent of each dropped stage: dict(name, landing, devices, flags). landing None: not worked out


def simulate_flight(cfg: FlightConfig, *, descent: bool = True, aero_forces: bool = True, gravity: str = "variable", rtol: float = 1e-9,
                    max_step: float = 0.1) -> Flown:
    """Fly every stage to apogee, then every part down to the ground. Raises the models' own validity errors."""
    from bsep_sim.flight import flutter as fl
    from bsep_sim.flight import recovery as rc
    from bsep_sim.flight import trajectory as tj
    ph = phases(cfg)
    launch, wind = _launch(cfg)
    kw = dict(mode=cfg.mode, aero_forces=aero_forces, gravity=gravity, rtol=rtol, atol=rtol, max_step=max_step, coast_guard_q=COAST_GUARD_Q)
    legs, tr, dropped = [], None, []
    for p in ph[:-1]:
        tr = tj.simulate(p.rocket, launch, wind, stop="time", t_max=p.t_separation, resume=tr, **kw)
        if tr.pos[-1, 2] <= 0 or _vz_end(tr) <= 0:
            raise tj.ValidityError(f"{p.name}: the vehicle is not climbing when this stage separates at {p.t_separation:.2f} s")
        legs.append((p, tr))
    tr = tj.simulate(ph[-1].rocket, launch, wind, stop="apogee", resume=tr, **kw)
    legs.append((ph[-1], tr))
    dgs = [tj.diagnostics(r, wind) for _, r in legs]
    for (p, r), d in zip(legs, dgs):
        d["margin"] = _margins(p, r.t, d["mach"])
    cut = [slice(None if i == len(legs) - 1 else None, None if i == len(legs) - 1 else -1) for i in range(len(legs))]
    cat = lambda f: np.concatenate([np.asarray(f(i))[cut[i]] for i in range(len(legs))])
    dg = {k: cat(lambda i: dgs[i][k]) for k in dgs[0] if all(k in d for d in dgs)}
    full = tr if len(legs) == 1 else tj.Trajectory(cat(lambda i: legs[i][1].t), cat(lambda i: legs[i][1].pos), cat(lambda i: legs[i][1].vel_b),
                                                   cat(lambda i: legs[i][1].quat), cat(lambda i: legs[i][1].omega), cfg.mode, tr.events, launch,
                                                   tr.rocket, legs[0][1].rail)
    vi = full.vel_inertial() if cfg.mode == "6dof" else full.vel_b
    speed = np.linalg.norm(vi, axis=1)
    acc = np.linalg.norm(np.gradient(vi, full.t, axis=0), axis=1) if len(full.t) > 2 else np.zeros(len(full.t))
    dg["acceleration"] = acc
    mach, q = dg["mach"], dg["q"]
    out = dict(apogee_m=full.apogee, t_apogee=float(full.t[-1]), max_mach=float(mach.max()), max_q_pa=float(q.max()),
               max_acceleration=float(acc.max()), liftoff_mass=float(ph[0].rocket.mass.properties(0.0)[0]),
               static_margin_0=float(tj.static_margin(ph[0].rocket, 0.0, max(0.05, float(mach[1]) if len(mach) > 1 else 0.1))))
    events, at = [], lambda t: (float(np.interp(t, full.t, full.pos[:, 2])), float(np.interp(t, full.t, speed)))
    if full.rail:
        out["rail_exit_speed"] = float(np.asarray(full.rail["v"])[-1])
        events.append(dict(name="rail exit", t=float(full.rail["t"][-1]), altitude=at(full.rail["t"][-1])[0], speed=out["rail_exit_speed"]))
    margins = []
    for i, (p, r) in enumerate(legs):
        multi = f" {p.name}" if len(legs) > 1 else ""
        for name, t in ((f"ignition{multi}", p.t_ignition if i else None), (f"burnout{multi}", p.t_burnout), (f"separation{multi}", p.t_separation)):
            if t is not None and full.t[0] <= t <= full.t[-1]:
                z, v = at(t)
                events.append(dict(name=name, t=float(t), altitude=z, speed=v))
        if p.t_burnout > r.t[0]:
            margins += [float(m) for m in dgs[i]["margin"][r.t <= p.t_burnout + 1e-9]]
    if margins:
        margins.append(out["static_margin_0"])          # lift-off is part of the way to burnout
        out.update(static_margin_min=float(min(margins)), static_margin_max=float(max(margins)))
    turned, flutter = np.degrees(dg["alpha"].max()), []
    events.append(dict(name="apogee", t=out["t_apogee"], altitude=out["apogee_m"], speed=float(speed[-1])))
    flags = ["liquid-vehicle flight UNVALIDATED (no held apogee data); slosh, powered base drag, roll aero not modelled"] + layout_flags(cfg)
    if cfg.body.nose_shape not in ("cone", "tangent_ogive"):
        flags.append(f"nose pressure drag of a tangent ogive used for the {cfg.body.nose_shape} nose")
    if cfg.engine.history is not None:
        flags.append(f"engine: {cfg.engine.history.source or 'user history'}")
    if cfg.drag is not None:
        flags.append("drag from the table given")
    if out.get("static_margin_min", 0.0) < 0:
        flags.append(f"static margin falls to {out['static_margin_min']:.1f} calibres. Below 0 the vehicle is not stable and can turn over")
    if cfg.mode == "3dof":
        fast = dg["airspeed"] > tj.ALPHA_GUARD_MIN_SPEED
        held = fast & ((full.t <= ph[-1].t_burnout) | (q >= COAST_GUARD_Q))
        steep, turned = (np.degrees(dg["alpha"][k].max(initial=0.0)) for k in (held, fast & ~held))
        if steep > 30.0:
            flags.append(f"3dof: the air meets the vehicle at up to {steep:.0f} degrees. Above 30 degrees the aerodynamic model no longer holds")
    if turned > 30.0:
        flags.append(f"angle of attack passes 30 degrees near apogee, below {COAST_GUARD_Q:g} Pa of dynamic pressure, where the aerodynamic model no longer holds and the air force is small")
    if len(ph) > 1:
        flags.append("stages part without an impulse, and the air load during separation is not modelled")
    for nm, f in [(f" {i + 1}" if i else "", f) for i, f in enumerate(_top_fins(cfg))] + [(f", {s.name}" + (f" {i + 1}" if i else ""), f) for s in cfg.boosters for i, f in enumerate(s.fins)]:
        if f.shear_modulus_psi:
            ar = f.semispan ** 2 / (0.5 * (f.root_chord + f.tip_chord) * f.semispan)
            try:
                st = fl.fin_flutter_screen(ar, f.thickness / f.root_chord, f.tip_chord / f.root_chord, f.shear_modulus_psi).status
            except fl.FlutterScopeError as e:
                st = f"outside the chart: {e}"
            flags.append(f"fin flutter screen{nm} (Martin 1958, sea level): {st}")
        else:
            st = "no fin shear modulus given"
        flutter.append((nm, st))
    down, why = None, {"": "the descent was not flown"}
    if descent:
        rk = ph[-1].rocket
        try:
            down = rc.descend(full.t[-1], full.pos[-1], vi[-1] * [1, 1, 0], float(rk.mass.properties(full.t[-1])[0]), _devices(cfg.recovery), wind,
                              cfg.launch.site_altitude, _body_cda(rk))
        except (RuntimeError, ValueError) as e:
            why[""] = f"descent not worked out: {e}"
            flags.append(why[""])
    if down is not None:
        out.update(landing_speed=down.landing["speed"], landing_distance_m=down.landing["distance"], t_landing=down.landing["t"])
        events += [dict(name=f"{d['name']} opens", t=d["t"], altitude=d["altitude"], speed=d["speed"]) for d in down.devices]
        events.append(dict(name="landing", t=down.landing["t"], altitude=0.0, speed=down.landing["speed"]))
        flags += down.flags + ["descent: devices open at once, and swinging is not modelled. UNVALIDATED"]
        if not down.devices:
            flags.append(f"{'no recovery device' if not cfg.recovery else 'no device opens'}: {cfg.name} falls with the drag of its body alone, nose first")
    for s, (p, r) in zip(reversed(cfg.boosters), legs[:-1]):
        if descent:
            m = sum(l.mass for l in s.dry) + sum(k.mass0 - float(k.consumed(p.t_burnout)) for k in p.rocket.mass.propellant)
            v = r.vel_inertial()[-1] if cfg.mode == "6dof" else r.vel_b[-1]
            try:
                d = rc.descend(r.t[-1], r.pos[-1], v, m, _devices(s.recovery), wind, cfg.launch.site_altitude, _body_cda(p.rocket))
                note = d.flags if d.devices else d.flags + [f"{'no recovery device' if not s.recovery else 'no device opens'}: falls with the drag of its body alone, nose first"]
                dropped.append(dict(name=s.name, landing=d.landing, devices=d.devices, flags=note))
            except (RuntimeError, ValueError) as e:
                dropped.append(dict(name=s.name, landing=None, devices=[], flags=[f"descent not worked out: {e}"]))
            flags += [f"{s.name}: {x}" for x in dropped[-1]["flags"]]
    c, rows = cfg.checks, []
    _check(rows, "Speed leaving the rail", out.get("rail_exit_speed"), c.min_rail_exit_speed, None, "m/s", "no launch rail")
    _check(rows, "Smallest static margin to burnout", out.get("static_margin_min"), c.min_static_margin, None, "cal")
    _check(rows, "Largest static margin to burnout", out.get("static_margin_max"), None, c.max_static_margin, "cal")
    _check(rows, "Largest acceleration to apogee", out["max_acceleration"], None, c.max_acceleration, "m/s2")
    parts = [("", None if down is None else down.landing, [] if down is None else down.devices)]
    if descent:
        parts += [(f", {d['name']}", d["landing"], d["devices"]) for d in dropped]
    else:
        parts += [(f", {s.name}", None, []) for s in cfg.boosters]
    for nm, land, dev in parts:                                   # every part that comes down
        reason = why.get(nm, "descent not worked out") if land is None else ""
        _check(rows, (f"Descent rate under {dev[0]['name']}" if dev else "Descent rate under the first device") + nm, dev[0]["rate"] if dev else None,
               c.min_first_descent_rate, c.max_first_descent_rate, "m/s", reason or "no recovery device opened")
        _check(rows, "Landing speed" + nm, land and land["speed"], None, c.max_landing_speed, "m/s", reason)
        _check(rows, "Landing distance" + nm, land and land["distance"], None, c.max_landing_distance, "m", reason)
    # faults of the vehicle itself, whether or not a limit is set
    rows += [dict(name="Tank layout", value=None, min=None, max=None, unit="", note=x, status="fail") for x in layout_flags(cfg)]
    rows += [dict(name="Fin flutter screen" + nm, value=None, min=None, max=None, unit="", note=x,
                  status="pass" if x.startswith("below") else "not_checked" if x.startswith(("outside", "no ")) else "fail") for nm, x in flutter]
    return Flown(full, dg, out, flags, events, rows, down, dropped)


def _margins(p, t, mach):
    """Static margin in calibres along one leg, worked out at up to 200 points to burnout and 100 after it, straight lines between. nan after
    burnout where the aerodynamic model does not hold."""
    from bsep_sim.flight import trajectory as tj
    ib = max(int(np.searchsorted(t, p.t_burnout, side="right")) - 1, 0)
    at = np.unique(np.concatenate([np.linspace(0, ib, 200), np.linspace(ib, len(t) - 1, 100)]).astype(int))
    out = np.full(len(at), np.nan)
    for i, (ti, m) in enumerate(zip(t[at], mach[at])):
        try:
            out[i] = tj.static_margin(p.rocket, float(ti), max(0.05, float(m)))
        except ValueError:
            if ti <= p.t_burnout:
                raise
    return np.interp(t, t[at], out)


def never_lifted(cfg: FlightConfig, f: Flown) -> str | None:
    """Why the vehicle stayed on the pad, or None when it moved more than its own length."""
    move = float(np.linalg.norm(f.trajectory.pos, axis=1).max())
    if move > cfg.tail:
        return None
    if move == 0:
        return "the vehicle never lifted off: the upward part of the thrust is below its weight"
    return "the vehicle never lifted off: it moved less than its own length. Give it more thrust, a longer burn, a launch rail or a steeper elevation"


def _vz_end(tr):
    return float(tr.vel_inertial()[-1][2]) if tr.mode == "6dof" else float(tr.vel_b[-1][2])


def fly(cfg: FlightConfig):
    """(trajectory, diagnostics, summary, flags) of simulate_flight."""
    f = simulate_flight(cfg)
    return f.trajectory, f.diagnostics, f.summary, f.flags
