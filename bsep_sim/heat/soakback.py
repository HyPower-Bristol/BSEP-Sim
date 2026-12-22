# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Heat soak-back into the coolant that is left in the jacket after cut-off, and how much of it can boil away. SI units.

Two questions of one station (one channel, per metre of contour), both from the energy balance:
  highest_coolant_T   the temperature the stagnant coolant cannot pass: the liner, the rib half that follows it and a closeout hotter than the
                      coolant give their heat to the coolant, a colder closeout takes none. The transient (heat/transient.py) stays below it.
  boil_off            after the coolant has reached saturation at the held outlet pressure: the mass that the heat above T_sat can evaporate, m = E / h_fg.
                      Highest: all the heat of the metal above T_sat. Lowest: that heat less what warms a colder closeout to T_sat.
                      The time it takes at the least: the peak pool boiling heat flux on the whole channel perimeter,
                      q_max = (pi/24) rho_g^(1/2) h_fg [sigma g (rho_f - rho_g)]^(1/4), Zuber 1958 as printed in Lienhard and Dhir, NASA CR-2270 (1973), Eq 1 (page 4).
                      It is a result for a horizontal flat plate in a wide pool and is UNVALIDATED for a narrow channel.
Left out: the liquid that the vapour pushes out, the pressure that the vapour builds up, condensation, film boiling, the superheat that nucleate boiling needs
(no constant for 2-propanol on IN718 is held), heat from the chamber wall outside the station and heat lost to the surroundings.
Saturation properties: props/ipa.py. Surface tension: heat/film.py (a recalled value, UNVALIDATED; the flux goes with its fourth root)."""
from __future__ import annotations

import functools
import math

import numpy as np

G0 = 9.80665
ZUBER = math.pi / 24.0
_T = np.arange(200.0, 1801.0, 2.0)


def wall_heat_table(cp_wall):
    """(T, integral of cp dT) [J/kg] of a wall material on a 2 K grid."""
    c = np.array([cp_wall(float(t)) for t in _T])
    return _T, np.concatenate([[0.0], np.cumsum(0.5 * (c[1:] + c[:-1]) * np.diff(_T))])


def highest_coolant_T(T_metal, m_metal, table, T_b, props_T, rho_cp, V_c):
    """Upper bound of the coolant temperature of one stagnant station, K. T_metal, m_metal: metal nodes [K, kg/m] of one channel. table: wall_heat_table.
    props_T, rho_cp: coolant rho cp [J/(m3 K)] on its temperature grid. V_c: coolant volume [m3/m]."""
    Tt, u = table
    hot = np.asarray(T_metal) > T_b
    if not hot.any():
        return float(T_b)
    T, m = np.asarray(T_metal)[hot], np.asarray(m_metal)[hot]
    uT = np.interp(T, Tt, u)
    grid = np.linspace(T_b, float(T.max()), 60)
    given = np.array([float(np.sum(m * np.maximum(uT - np.interp(g, Tt, u), 0.0))) for g in grid])
    c = np.interp(grid, props_T, rho_cp)
    taken = V_c * np.concatenate([[0.0], np.cumsum(0.5 * (c[1:] + c[:-1]) * np.diff(grid))])
    d = given - taken                                       # falls from positive to negative
    i = int(np.argmax(d <= 0.0))
    return float(grid[i - 1] + (grid[i] - grid[i - 1]) * d[i - 1] / (d[i - 1] - d[i]))


@functools.lru_cache(maxsize=256)
def saturated_ipa(T):
    """(h_fg J/kg, rho_f, rho_g kg/m3, sigma N/m) of 2-propanol at saturation temperature T [K]."""
    from bsep_sim.heat.film import IPAFilmCoolant
    from bsep_sim.props import ipa
    _, rl, rv = ipa.saturation(T)
    return ipa.state_Trho(T, rv).h - ipa.state_Trho(T, rl).h, rl * ipa.M, rv * ipa.M, IPAFilmCoolant.sigma(IPAFilmCoolant, T)


def zuber_peak_flux(h_fg, rho_f, rho_g, sigma, g=G0):
    """Peak pool boiling heat flux on a horizontal flat plate [W/m2]: Zuber 1958, Lienhard and Dhir, NASA CR-2270, Eq 1."""
    return ZUBER * math.sqrt(rho_g) * h_fg * (sigma * g * (rho_f - rho_g)) ** 0.25


def boil_off(T_metal, m_metal, T_close, m_close, table, T_b, T_sat, V_c, perimeter, sat=None):
    """What can boil away of the coolant of one station, per metre of contour and channel. Returns dict(liquid, least, most [kg/m], dry (bool), t_min [s] to
    evaporate `most`, q_max [W/m2], h_fg)."""
    Tt, u = table
    h_fg, rho_f, rho_g, sigma = sat or saturated_ipa(round(float(T_sat), 2))
    us = float(np.interp(T_sat, Tt, u))
    hot = float(np.sum(np.asarray(m_metal) * np.maximum(np.interp(T_metal, Tt, u) - us, 0.0)))
    close = float(m_close * (np.interp(T_close, Tt, u) - us))
    hot, sink = hot + max(close, 0.0), max(-close, 0.0)
    liquid = rho_f * V_c
    most, least = min(hot / h_fg, liquid), min(max(hot - sink, 0.0) / h_fg, liquid)
    q = zuber_peak_flux(h_fg, rho_f, rho_g, sigma)
    return dict(liquid=liquid, least=least, most=most, dry=most >= liquid * (1 - 1e-9), t_min=most * h_fg / (q * perimeter), q_max=q, h_fg=h_fg)
