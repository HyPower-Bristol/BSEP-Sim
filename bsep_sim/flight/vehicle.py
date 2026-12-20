# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Variable-mass vehicle: dry lumps, propellant in cylindrical tanks or fixed-geometry grains, and an engine
history (thrust and mass flow arrays supplied by the engine model or test data).

Everything here is geometry plus bookkeeping; no empirical model. Conventions: stations x are measured aft from the
nose tip (m); the body axis b3 points forward (toward the nose), so the body-frame coordinate of station x relative
to the reference point O at station x_ref is z = x_ref - x.

Assumptions (stated, not hidden):
  * Liquid in a tank is a rigid cylinder settled against the outlet (aft) end: valid under sustained axial
    acceleration, not on the pad at rest or in coast. No slosh dynamics (NASA SP-106 pendulum/spring models are not
    coupled; for a pressure-fed 3 km vehicle slosh is expected to matter at rail exit and burnout only, UNVALIDATED).
  * Pressurant gas mass and feed-line propellant are not modelled (the user lumps them into dry mass).
  * Mass removed from tanks equals engine mass flow (checked); momentum carried by propellant moving inside feed
    lines is neglected (see docs/models/flight.md, equations of motion).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class Lump:
    """Constant mass with its own centre of mass and principal inertia about that centre (axial, transverse)."""
    mass: float
    x_cg: float
    i_axial: float = 0.0
    i_transverse: float = 0.0
    name: str = ""

    def __post_init__(self):
        if self.mass < 0:
            raise ValueError("negative mass")


@dataclass
class Engine:
    """Thrust and mass-flow histories. `time` s from ignition; `thrust` N; `mdot` kg/s (positive, propellant leaving
    through the nozzle). `exit_area` (m^2) and `nozzle_station` (station of the exit plane) place the jet. Thrust
    is zero before the first and after the last time sample (the user's arrays define the burn).

    If `test_ambient_pa` is given, the thrust table is taken to be measured at that ambient pressure and flight
    thrust adds (p_test - p_ambient) * exit_area; otherwise the table is used as is (a stated assumption that the
    pressure term is negligible or already altitude-corrected).
    Thrust misalignment (optional): `misalign_angle` rad about axis at azimuth `misalign_azimuth` rad in the body
    frame, `lateral_offset` (x, y) m of the thrust line at the exit plane.
    """
    time: np.ndarray
    thrust: np.ndarray
    mdot: np.ndarray
    exit_area: float = 0.0
    nozzle_station: float = 0.0
    test_ambient_pa: Optional[float] = None
    misalign_angle: float = 0.0
    misalign_azimuth: float = 0.0
    lateral_offset: tuple = (0.0, 0.0)

    def __post_init__(self):
        self.time = np.asarray(self.time, float)
        self.thrust = np.asarray(self.thrust, float)
        self.mdot = np.asarray(self.mdot, float)
        if not (self.time.shape == self.thrust.shape == self.mdot.shape) or self.time.ndim != 1:
            raise ValueError("time, thrust, mdot must be 1-D arrays of equal length")
        if np.any(np.diff(self.time) <= 0):
            raise ValueError("time must be strictly increasing")
        if np.any(self.thrust < 0) or np.any(self.mdot < 0):
            raise ValueError("thrust and mdot must be non-negative")
        if self.time[0] < 0:
            raise ValueError("engine time must start at or after 0")

    @property
    def burn_end(self) -> float:
        return float(self.time[-1])

    @property
    def total_impulse(self) -> float:
        return float(np.trapezoid(self.thrust, self.time))

    @property
    def propellant_mass(self) -> float:
        return float(np.trapezoid(self.mdot, self.time))

    def active(self, t: float) -> bool:
        return self.time[0] <= t <= self.time[-1]

    def thrust_at(self, t: float, p_ambient: float = 0.0) -> float:
        if not self.active(t):
            return 0.0
        f = float(np.interp(t, self.time, self.thrust))
        if self.test_ambient_pa is not None:
            f += (self.test_ambient_pa - p_ambient) * self.exit_area
        return max(f, 0.0)

    def mdot_at(self, t: float) -> float:
        if not self.active(t):
            return 0.0
        return float(np.interp(t, self.time, self.mdot))

    def thrust_direction(self) -> np.ndarray:
        d = self.misalign_angle
        a = self.misalign_azimuth
        return np.array([math.sin(d) * math.cos(a), math.sin(d) * math.sin(a), math.cos(d)])


def cumulative_mass(tt: np.ndarray, mdot: np.ndarray, t) -> np.ndarray:
    """Exact integral of the piecewise-linear mdot(t) from tt[0] to t; zero before, constant after the table."""
    tt = np.asarray(tt, float)
    mdot = np.asarray(mdot, float)
    cum = np.concatenate([[0.0], np.cumsum(0.5 * (mdot[1:] + mdot[:-1]) * np.diff(tt))])
    t = np.asarray(t, float)
    k = np.clip(np.searchsorted(tt, t, side="right") - 1, 0, len(tt) - 2)
    dt = np.clip(t - tt[k], 0.0, None)
    slope = (mdot[k + 1] - mdot[k]) / (tt[k + 1] - tt[k])
    val = cum[k] + mdot[k] * dt + 0.5 * slope * dt * dt
    val = np.where(t <= tt[0], 0.0, val)
    return np.where(t >= tt[-1], cum[-1], val)


@dataclass
class Tank:
    """Cylindrical propellant tank. `x_outlet` = station of the aft inner end (drain), the liquid column grows
    forward from it. `mdot_time`/`mdot` give this tank's outflow history (kg/s, same clock as the engine)."""
    name: str
    x_outlet: float
    length: float
    radius: float
    density: float
    mass0: float
    mdot_time: np.ndarray
    mdot: np.ndarray

    def __post_init__(self):
        self.mdot_time = np.asarray(self.mdot_time, float)
        self.mdot = np.asarray(self.mdot, float)
        cap = self.density * math.pi * self.radius ** 2 * self.length
        if self.mass0 > cap * (1 + 1e-9):
            raise ValueError(f"tank {self.name}: mass0 {self.mass0} exceeds capacity {cap}")

    def consumed(self, t: np.ndarray) -> np.ndarray:
        """Cumulative outflow mass at times t (piecewise-linear mdot, zero outside the table)."""
        return cumulative_mass(self.mdot_time, self.mdot, t)

    def lump(self, consumed: float) -> Lump:
        m = self.mass0 - consumed
        if m < -1e-9 * max(self.mass0, 1.0):
            raise ValueError(f"tank {self.name}: more propellant consumed than loaded")
        m = max(m, 0.0)
        area = math.pi * self.radius ** 2
        h = m / (self.density * area)
        x_cg = self.x_outlet - 0.5 * h
        return Lump(m, x_cg, 0.5 * m * self.radius ** 2,
                    m * (3.0 * self.radius ** 2 + h ** 2) / 12.0, self.name)


@dataclass
class Grain:
    """Fixed-geometry propellant (solid-like or any item whose centre and shape do not change as it depletes):
    mass0 at x_cg with full-load inertias, scaled linearly with remaining mass."""
    name: str
    mass0: float
    x_cg: float
    i_axial0: float
    i_transverse0: float
    mdot_time: np.ndarray
    mdot: np.ndarray

    def __post_init__(self):
        self.mdot_time = np.asarray(self.mdot_time, float)
        self.mdot = np.asarray(self.mdot, float)

    consumed = Tank.consumed

    def lump(self, consumed: float) -> Lump:
        m = max(self.mass0 - consumed, 0.0)
        f = m / self.mass0
        return Lump(m, self.x_cg, self.i_axial0 * f, self.i_transverse0 * f, self.name)


@dataclass
class MassProps:
    t: np.ndarray
    m: np.ndarray            # total mass
    z_c: np.ndarray          # CG coordinate along b3 from the reference point O
    i_axial: np.ndarray      # about O
    i_trans: np.ndarray      # about O (both transverse axes; the vehicle is axisymmetric)
    dm: np.ndarray
    dzc: np.ndarray
    di_axial: np.ndarray
    di_trans: np.ndarray

    def at(self, t: float):
        """(m, mdot_signed, z_c, dz_c/dt, I_axial, I_trans, dI_axial/dt, dI_trans/dt); constant after the table."""
        tt = self.t
        if t > tt[-1]:
            return (self.m[-1], 0.0, self.z_c[-1], 0.0, self.i_axial[-1], self.i_trans[-1], 0.0, 0.0)
        g = lambda a: float(np.interp(t, tt, a))
        return (g(self.m), g(self.dm), g(self.z_c), g(self.dzc), g(self.i_axial), g(self.i_trans),
                g(self.di_axial), g(self.di_trans))


@dataclass
class MassModel:
    dry: list
    propellant: list
    engine: Engine
    x_ref: float                      # station of the reference point O (body-frame origin)
    mdot_tolerance: float = 1e-3      # relative, sum of item outflows vs engine mdot, on the common grid
    n_table: int = 4001

    def __post_init__(self):
        if not self.dry:
            raise ValueError("need at least one dry lump")
        t = self.table_times()
        out = sum(p.consumed(t) for p in self.propellant)
        eng_t = cumulative_mass(self.engine.time, self.engine.mdot, t)
        scale = max(float(eng_t[-1]), 1e-12)
        if self.propellant and np.max(np.abs(out - eng_t)) > self.mdot_tolerance * scale:
            raise ValueError(
                "sum of item propellant outflow does not match the engine mass flow "
                f"(max cumulative difference {np.max(np.abs(out - eng_t)):.3e} kg vs {scale:.3e} kg total)")
        self._props = self._build(t)

    def table_times(self) -> np.ndarray:
        t_end = self.engine.burn_end
        for p in self.propellant:
            t_end = max(t_end, float(p.mdot_time[-1]))
        return np.linspace(0.0, t_end, self.n_table)

    def _lumps_at(self, t: np.ndarray):
        cons = [p.consumed(t) for p in self.propellant]
        for k in range(len(t)):
            lumps = list(self.dry) + [p.lump(c[k]) for p, c in zip(self.propellant, cons)]
            yield lumps

    def _build(self, t: np.ndarray) -> MassProps:
        n = len(t)
        m = np.empty(n)
        zc = np.empty(n)
        ia = np.empty(n)
        it = np.empty(n)
        for k, lumps in enumerate(self._lumps_at(t)):
            mk = sum(l.mass for l in lumps)
            z = [self.x_ref - l.x_cg for l in lumps]
            zk = sum(l.mass * zz for l, zz in zip(lumps, z)) / mk
            m[k] = mk
            zc[k] = zk
            ia[k] = sum(l.i_axial for l in lumps)
            it[k] = sum(l.i_transverse + l.mass * zz ** 2 for l, zz in zip(lumps, z))
        g = lambda a: np.gradient(a, t, edge_order=2)
        return MassProps(t, m, zc, ia, it, g(m), g(zc), g(ia), g(it))

    @property
    def props(self) -> MassProps:
        return self._props

    def properties(self, t: float):
        return self._props.at(t)

    def cg_station(self, t: float) -> float:
        return self.x_ref - self._props.at(t)[2]

    @property
    def mass0(self) -> float:
        return float(self._props.m[0])


def cylinder_shell_inertia(mass: float, r_outer: float, r_inner: float, length: float):
    """(axial, transverse-about-own-cg) of a hollow cylinder; helper for dry lumps."""
    ia = 0.5 * mass * (r_outer ** 2 + r_inner ** 2)
    it = mass * (3.0 * (r_outer ** 2 + r_inner ** 2) + length ** 2) / 12.0
    return ia, it
