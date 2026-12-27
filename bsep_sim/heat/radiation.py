# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Gas radiation (H2O and CO2) to the chamber wall, added to the convective heat flux. OFF by default.

Source (secondary; the primary was not retrievable): the correlation of Kirchberger et al., "Prediction and analysis of
heat transfer in small rocket chambers", AIAA 2008-1260 (paywalled; the 2014 TUM dissertation is behind a bot check, not
bypassed), as printed in S. T. Koehler, MSc thesis, TU Delft 2020, Eq 2.6 and 2.7, PDF p39 (printed p15), held at
data/external/european-teams/tudelft__koehler-am-active-cooling/, and printed identically in Kramer (TU Delft 2026, Eq
2.23-2.24) and the ISAE 4 kN EUCASS paper (Eq 6-7):

    q_H2O = 5.74 (p_H2O r)^0.3 (T_g / 100)^3.5          q_CO2 = 4 (p_CO2 r)^0.3 (T_g / 100)^3.5       [W/m2]

p in bar (Koehler writes p/1e5 with p in Pa), r the local chamber radius in m, T_g in K. The unit of r is not printed.
It is taken as metres because that gives 3-8 % of the wall heat flux for the source's own engines, the share Koehler
quotes from Kirchberger [7]; centimetres would give about four times more. Source-stated basis: 20-37 mm diameter
chambers, kerosene/GOX, 30 and 60 bar; the water relation is "valid up to p L of 600 bar cm", no range found for CO2;
no accuracy is given. The relation has no wall-temperature term (a gross emission, not net of the wall's own emission;
no T^4 form), so it is not reduced when the wall is hot: it is applied as printed.

Not in the source and set here by stated choice: local static p and T from the 1-D isentropic flow at the chamber
gamma, composition frozen at the CEA chamber mole fractions, r = local wall radius. Outside the cylinder (convergent,
throat, divergent) the source says nothing: extrapolation. No soot or luminous-particle radiation. UNVALIDATED for combustion-gas hardware.
"""
from __future__ import annotations

P_BAR = 1.0e5
C_H2O, C_CO2, EXP_PL, EXP_T = 5.74, 4.0, 0.3, 3.5


def q_kirchberger(p_h2o, p_co2, r, T):
    """Radiative heat flux [W/m2] from partial pressures [Pa], radius [m], gas temperature [K] (module docstring)."""
    if min(p_h2o, p_co2) < 0 or not r > 0 or not T > 0:
        raise ValueError("need p >= 0, r > 0, T > 0")
    f = (T / 100.0) ** EXP_T
    return (C_H2O * (p_h2o / P_BAR * r) ** EXP_PL + C_CO2 * (p_co2 / P_BAR * r) ** EXP_PL) * f


def chamber_mole_fractions(pc, of, dfh_source, fuel_T, prop):
    """(x_H2O, x_CO2) of the CEA equilibrium chamber composition (end of the cylinder, shifting)."""
    from bsep_sim.thermochem import cea
    p = {"fuel": "IPA", "ox": "LOX", "ox_T": None, "ox_p": None, **(prop or {})}
    c, _, _ = cea._obj(dfh_source, fuel_T, cea.fuel_pressure(p["fuel"], fuel_T, pc), p["ox_T"], p["ox_p"], p["fuel"], p["ox"])
    sp = c.get_SpeciesMoleFractions(Pc=pc * cea.PSIA_PER_PA, MR=of, eps=4.0, frozen=0)[1]
    return float(sp.get("H2O", [0.0, 0.0])[1]), float(sp.get("*CO2", sp.get("CO2", [0.0, 0.0]))[1])


class RadiatedGas:
    """Wraps a gas-side object (q(x, T_wg) -> (q, flag), t_drive(x)) and adds the gas radiation of q_kirchberger at the
    local wall radius, static pressure and static temperature. Picklable (plain attributes)."""

    def __init__(self, gas, contour, t0, gamma, pc, x_h2o, x_co2):
        self.gas, self.contour, self.t0, self.gamma, self.pc = gas, contour, t0, gamma, pc
        self.x_h2o, self.x_co2 = x_h2o, x_co2
        self._st = {}

    def __getattr__(self, k):
        if k == "gas" or k.startswith("__") or "gas" not in self.__dict__:   # unpickling: __dict__ is still empty
            raise AttributeError(k)
        return getattr(self.__dict__["gas"], k)

    def state(self, x):
        """(static p [Pa], static T [K]) at x."""
        if x not in self._st:
            from bsep_sim.heat import bartz
            eps = max(float(self.contour.area_ratio(x)), 1.0)
            m = bartz.mach_from_area_ratio(eps, self.gamma, supersonic=x > 0) if eps > 1.0 else 1.0
            f = 1.0 + 0.5 * (self.gamma - 1.0) * m * m
            self._st[x] = (self.pc * f ** (-self.gamma / (self.gamma - 1.0)), self.t0 / f)
        return self._st[x]

    def q_rad(self, x):
        p, T = self.state(x)
        return q_kirchberger(self.x_h2o * p, self.x_co2 * p, float(self.contour.radius(x)), T)

    def t_drive(self, x):
        return self.gas.t_drive(x)

    def q(self, x, t_wg):
        qc, flag = self.gas.q(x, t_wg)
        return qc + self.q_rad(x), flag
