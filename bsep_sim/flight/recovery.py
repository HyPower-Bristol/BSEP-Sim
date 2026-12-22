# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Descent under parachutes or other drag devices: a point mass with gravity, wind and quadratic drag.

  m dv/dt = -m g(z) - (rho/2) |v - w| (v - w) sum(Cd A)

sum(Cd A) is the body plus every device that is open. A device opens fully at its deployment time, so its first load is
F = X q Cd A with q just before opening and X an opening factor given by the user (1 = none). Inflation time, line stretch, swinging
and the loss of mass are not modelled. UNVALIDATED against flight data.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.integrate import solve_ivp

from . import atmosphere as atm

EVENTS = ("apogee", "altitude", "separation")


@dataclass
class Device:
    name: str
    cd: float
    area: float
    event: str = "apogee"            # apogee, altitude (falling through `altitude` above the pad) or separation (start of this descent)
    altitude: float = 0.0
    delay: float = 0.0
    opening_factor: float = 1.0

    @property
    def cda(self) -> float:
        return self.cd * self.area


@dataclass
class Descent:
    t: np.ndarray
    pos: np.ndarray
    vel: np.ndarray
    devices: list                    # rows: name, t, altitude, speed, load, rate (vertical speed at the end of its phase)
    landing: dict
    flags: list = field(default_factory=list)


def terminal_speed(mass, cda, rho, g=atm.G0) -> float:
    return math.sqrt(2.0 * mass * g / (rho * cda))


def descend(t0, pos, vel, mass, devices, wind=atm.CALM, site_altitude=0.0, cda_body=0.0, t_max=7200.0, rtol=1e-8) -> Descent:
    """From (t0, pos, vel) to the ground. Before apogee only the body drag and `separation` devices act."""
    if mass <= 0:
        raise ValueError("descent needs a positive mass")
    if cda_body <= 0 and not devices:
        raise ValueError("descent needs a body drag area or at least one device")
    pos, vel = np.asarray(pos, float), np.asarray(vel, float)
    y, t = np.concatenate([pos, vel]), float(t0)
    ts, ys, rows, flags = [np.array([t])], [y[:, None]], [], []
    todo = [dict(d=d, due=(t + d.delay if d.event == "separation" else None)) for d in devices]
    cda = cda_body
    passed_apogee = vel[2] <= 0.0
    if passed_apogee:
        for q in todo:
            if q["d"].event == "apogee":
                q["due"] = t + q["d"].delay

    def rhs(_, s, c):
        z = site_altitude + s[2]
        u = s[3:] - wind(z)
        a = -0.5 * atm.density(max(z, 0.0)) * np.linalg.norm(u) * u * c / mass
        a[2] -= atm.gravity(max(z, 0.0))
        return np.concatenate([s[3:], a])

    while True:
        if passed_apogee:                                     # an altitude device already below its height opens at once
            for q in todo:
                if q["d"].event == "altitude" and q["due"] is None and y[2] <= q["d"].altitude:
                    q["due"] = t + q["d"].delay
        now = [q for q in todo if q["due"] is not None and q["due"] <= t + 1e-9]
        if now:
            z = site_altitude + y[2]
            v_air = float(np.linalg.norm(y[3:] - wind(z)))
            if rows:
                rows[-1]["rate"] = -float(y[5])
            for q in now:
                d = q["d"]
                cda += d.cda
                rows.append(dict(name=d.name, t=t, altitude=float(y[2]), speed=v_air, rate=None,
                                 load=d.opening_factor * 0.5 * atm.density(max(z, 0.0)) * v_air ** 2 * d.cda))
                todo.remove(q)
        nxt = min([q["due"] for q in todo if q["due"] is not None], default=t0 + t_max)
        evs = [(lambda _, s: s[2], "ground")]
        if not passed_apogee:
            evs.append((lambda _, s: s[5], "apogee"))
        else:
            evs += [((lambda h: lambda _, s: s[2] - h)(q["d"].altitude), q) for q in todo if q["d"].event == "altitude" and q["due"] is None]
        fs = []
        for f, _ in evs:
            f.terminal, f.direction = True, -1
            fs.append(lambda tt, s, c, f=f: f(tt, s))
            fs[-1].terminal, fs[-1].direction = True, -1
        s = solve_ivp(rhs, (t, nxt), y, args=(cda,), events=fs, rtol=rtol, atol=1e-8, dense_output=True, max_step=5.0)
        if s.status < 0:
            raise RuntimeError(s.message)
        t1 = float(s.t[-1])
        g = np.unique(np.append(np.arange(t, t1, 0.25), t1))
        ts.append(g[1:])
        ys.append(s.sol(g)[:, 1:])
        t, y = t1, s.y[:, -1].copy()
        hit = [e for (f, e), te in zip(evs, s.t_events) if len(te)] if s.status == 1 else []
        if "ground" in hit:
            break
        if "apogee" in hit:
            passed_apogee = True
            y[5] = min(y[5], 0.0)
            for q in todo:
                if q["d"].event == "apogee":
                    q["due"] = t + q["d"].delay
        for q in hit:
            if isinstance(q, dict):
                q["due"] = t + q["d"].delay
        if not hit and t >= t0 + t_max - 1e-9:
            raise RuntimeError(f"no landing within {t_max:g} s")
    if rows:
        rows[-1]["rate"] = -float(y[5])
    for q in todo:
        flags.append(f"{q['d'].name} did not open before landing")
    T, Y = np.concatenate(ts), np.concatenate(ys, axis=1)
    p, v = Y[:3].T, Y[3:].T
    return Descent(T, p, v, rows, dict(t=t, speed=float(np.linalg.norm(y[3:])), rate=-float(y[5]), east=float(y[0]), north=float(y[1]),
                                       distance=float(math.hypot(y[0], y[1]))), flags)
