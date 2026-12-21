# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""U.S. Standard Atmosphere 1976, geometric altitude 0 to 86 km, plus user-specified wind.

Primary source: U.S. Standard Atmosphere, 1976 (NOAA/NASA/USAF; NASA-TM-X-74335), NTRS 19770009539,
data/external/naca-nasa-historic/NTRS__19770009539/. Constants and equations were checked against page images:
Table 2 (p.2), Table 3 (p.3), Table 4 (p.3, layer base geopotential heights and gradients), eq (18)/(23)/(33a)/(33b),
the viscosity constants (p.4), and Table I rows (printed pp. 53-66).

Scope (source-stated): the equations here are the Standard's below 86 km geometric altitude. Pressure, density
and speed of sound need only the molecular-scale temperature T_M, so they are given to 86 km. Kinetic temperature
T = T_M * M/M0 differs from T_M above 80 km (the Standard's Table 8 gives M/M0, which is not held here); kinetic
temperature and viscosity are therefore refused above 80 km. Any altitude outside [0, 86 km] raises: the
Standard's tables also cover -5 to 0 km, but this module does not.
It is a mean mid-latitude, dry-air, steady-state atmosphere: it carries no weather, humidity or day-to-day
variation. Real-day deviations are a user input (`temperature_offset`, `Wind`), never a default.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

# Category I/II constants, US76 Table 2 (p.2).
R_STAR = 8.31432e3      # J/(kmol K)        Table 2A
G0 = 9.80665            # m/s^2             Table 2B (g0 = g0')
P0 = 101325.0           # Pa                Table 2B
R0_EARTH = 6356766.0    # m                 Table 2B (effective Earth radius r0)
T0 = 288.15             # K                 Table 2B
S_SUTHERLAND = 110.4    # K   Table 2B and p.4 print '110 K' in this scan; the Standard's own Table III viscosities
#                         (e.g. Z = 3000 m: T 268.659 K -> mu = 1.6938e-5 Pa s; 110 K would give 1.6955e-5) require 110.4 K,
#                         which is the Standard's value. The scan prints it to three figures.
BETA_VISC = 1.458e-6    # kg/(s m K^0.5)    Table 2B
GAMMA = 1.40            #                   Table 2B

# Table 3 (p.3): molecular weight (kg/kmol) and fractional volume of sea-level dry air.
_TABLE3 = {
    "N2": (28.0134, 0.78084), "O2": (31.9988, 0.209476), "Ar": (39.948, 0.00934),
    "CO2": (44.00995, 0.000314), "Ne": (20.183, 0.00001818), "He": (4.0026, 0.00000524),
    "Kr": (83.80, 0.00000114), "Xe": (131.30, 0.000000087), "CH4": (16.04303, 0.000002),
    "H2": (2.01594, 0.0000005),
}
# eq (11): M0 = sum(F_i M_i)/sum(F_i)
M0 = sum(m * f for m, f in _TABLE3.values()) / sum(f for _, f in _TABLE3.values())

# Table 4 (p.3): geopotential base heights H_b (m') and molecular-scale-temperature gradients L_M,b (K/m').
_HB = np.array([0.0, 11000.0, 20000.0, 32000.0, 47000.0, 51000.0, 71000.0])
_LB = np.array([-6.5e-3, 0.0, 1.0e-3, 2.8e-3, 0.0, -2.8e-3, -2.0e-3])
H_TOP = 84852.0         # Table 4: H_7 = 84.8520 km'  (86 km geometric)
Z_TOP = 86000.0
Z_KINETIC_MAX = 80000.0  # M/M0 = 1 below 80 km (Sec. 1.2.4; Table 8)


# Reference pressures P_b follow from eq (33a)/(33b) applied at H = H_{b+1}.
_G_OVER_R = G0 * M0 / R_STAR      # K/m' ; exponent base of (33a): g0' M0 / (R* L_b)
_TB = [T0]
_PB = [P0]
for _i in range(len(_HB) - 1):
    _dh = _HB[_i + 1] - _HB[_i]
    _t0, _p0, _l = _TB[_i], _PB[_i], _LB[_i]
    if _l != 0.0:
        _p1 = _p0 * (_t0 / (_t0 + _l * _dh)) ** (_G_OVER_R / _l)          # (33a)
    else:
        _p1 = _p0 * math.exp(-_G_OVER_R * _dh / _t0)                       # (33b)
    _TB.append(_t0 + _l * _dh)
    _PB.append(_p1)
# last layer's top temperature isn't needed beyond H_TOP, tables only hold 7 bases (b = 0..6)
_TB = _TB[:7]
_PB = _PB[:7]


class AtmosphereRangeError(ValueError):
    """Altitude outside the range of the US Standard Atmosphere 1976 as implemented here."""


def geopotential_from_geometric(z_m: float) -> float:
    """eq (18): H = r0 Z / (r0 + Z), in geopotential metres (m')."""
    return R0_EARTH * z_m / (R0_EARTH + z_m)


def gravity(z_m: float) -> float:
    """eq (10): g = g0 (r0/(r0+Z))^2, m/s^2, at geometric altitude Z."""
    return G0 * (R0_EARTH / (R0_EARTH + z_m)) ** 2


def _check(z_m: float, top: float = Z_TOP):
    if not (0.0 <= z_m <= top):
        raise AtmosphereRangeError(
            f"geometric altitude {z_m:.1f} m outside the supported US76 range [0, {top:.0f}] m")


def _layer(h: float) -> int:
    return int(np.searchsorted(_HB, h, side="right") - 1)


def molecular_scale_temperature(z_m: float) -> float:
    """T_M(H) from eq (23) with Table 4, K. Valid 0 <= Z <= 86 km."""
    _check(z_m)
    h = geopotential_from_geometric(z_m)
    b = min(_layer(h), 6)
    return _TB[b] + _LB[b] * (h - _HB[b])


def pressure(z_m: float) -> float:
    """Static pressure, Pa, eq (33a)/(33b). Valid 0 <= Z <= 86 km."""
    _check(z_m)
    h = geopotential_from_geometric(z_m)
    b = min(_layer(h), 6)
    tm = _TB[b] + _LB[b] * (h - _HB[b])
    if _LB[b] != 0.0:
        return _PB[b] * (_TB[b] / tm) ** (_G_OVER_R / _LB[b])
    return _PB[b] * math.exp(-_G_OVER_R * (h - _HB[b]) / _TB[b])


def density(z_m: float) -> float:
    """rho = P M / (R* T) = P M0 / (R* T_M) below 86 km (M/T = M0/T_M), kg/m^3."""
    return pressure(z_m) * M0 / (R_STAR * molecular_scale_temperature(z_m))


def speed_of_sound(z_m: float) -> float:
    """c = sqrt(gamma R* T/M) = sqrt(gamma R* T_M/M0), m/s. Valid to 86 km (eq 50 with M/T = M0/T_M)."""
    return math.sqrt(GAMMA * R_STAR * molecular_scale_temperature(z_m) / M0)


def kinetic_temperature(z_m: float) -> float:
    """Kinetic temperature T = T_M below 80 km (M = M0). Refused above 80 km (needs Table 8, not held)."""
    _check(z_m, Z_KINETIC_MAX)
    return molecular_scale_temperature(z_m)


def dynamic_viscosity(z_m: float) -> float:
    """eq (51): mu = beta T^1.5/(T + S), Pa s. Valid to 80 km (kinetic T needed)."""
    t = kinetic_temperature(z_m)
    return BETA_VISC * t ** 1.5 / (t + S_SUTHERLAND)


def kinematic_viscosity(z_m: float) -> float:
    return dynamic_viscosity(z_m) / density(z_m)


@dataclass
class State:
    z: float
    T_M: float
    p: float
    rho: float
    a: float
    mu: float
    g: float


def state(z_m: float) -> State:
    return State(z_m, molecular_scale_temperature(z_m), pressure(z_m), density(z_m), speed_of_sound(z_m),
                 dynamic_viscosity(z_m), gravity(z_m))


# ---------------------------------------------------------------------------------------------
# Wind: user inputs only. No default profile exists.
# ---------------------------------------------------------------------------------------------

@dataclass
class Wind:
    """Wind velocity (east, north, up) in m/s as a function of geometric altitude above the launch site.

    `altitudes_m` and `velocities_enu` (n x 3) define a piecewise-linear profile; the value is held constant
    outside the table (the user's table defines its own validity; use `strict=True` to raise outside).
    """
    altitudes_m: np.ndarray
    velocities_enu: np.ndarray
    strict: bool = False

    def __post_init__(self):
        self.altitudes_m = np.asarray(self.altitudes_m, float)
        self.velocities_enu = np.asarray(self.velocities_enu, float).reshape(-1, 3)
        if self.altitudes_m.ndim != 1 or len(self.altitudes_m) != len(self.velocities_enu):
            raise ValueError("altitudes_m and velocities_enu must have matching lengths")
        if np.any(np.diff(self.altitudes_m) <= 0):
            raise ValueError("wind altitudes must be strictly increasing")

    @classmethod
    def constant(cls, east: float = 0.0, north: float = 0.0, up: float = 0.0) -> "Wind":
        return cls(np.array([0.0, 1.0]), np.array([[east, north, up], [east, north, up]]))

    def __call__(self, z_m: float) -> np.ndarray:
        a = self.altitudes_m
        if self.strict and not (a[0] <= z_m <= a[-1]):
            raise ValueError(f"altitude {z_m} m outside the wind table [{a[0]}, {a[-1]}]")
        return np.array([np.interp(z_m, a, self.velocities_enu[:, k]) for k in range(3)])


CALM = Wind.constant(0.0, 0.0, 0.0)
