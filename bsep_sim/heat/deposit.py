# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Silica (SiO2) deposit from a silicone fuel additive (PDMS) as a thermal resistance on the gas side.

The deposit is a uniform layer of thickness delta and conductivity k on the hot wall, so the gas sees its surface
temperature T_s, not the metal hot-wall temperature T_wg:
    q = h_g(T_s) (T_drive - T_s) = (T_s - T_wg) k / delta
solved for T_s per call. h_g is evaluated at T_s (Bartz's wall-property factor uses the surface the gas touches).

Published inputs (docs/sources, Leicester/John 2026 SP2026 review, data/external/pdms):
  k = 0.62 W/(m K): porous SiO2 layer on the Bell Aerospace Agena tests (4.3 BTU in/(ft2 hr F)), density ~0.8 g/cm3,
      consistent with foamed fused silica.
  delta = 30-130 um (Loftus and Berman), about 140 um on SF-V flakes after several fires; grows with burn time at a
      diminishing rate.
Model-form limits: uniform thickness along the wall (real deposits are uneven and can spall or be scoured near the
throat), no growth with time, no effect on combustion. UNVALIDATED for wall temperature; the only LOx/IPA check is the
SF-V calorimetric 26.5 % reduction of coolant heating at 2 % PDMS (Brittain et al. 2026).
"""
from __future__ import annotations

from scipy.optimize import brentq

K_SIO2_POROUS = 0.62      # W/(m K), Agena porous deposit (Leicester/John 2026 review, refs 12-14)


class DepositGas:
    """Wraps a gas-side object (q(x, T_wg) -> (q, flag), t_drive(x)) with a series deposit resistance."""

    def __init__(self, gas, thickness, conductivity=K_SIO2_POROUS):
        if not thickness >= 0 or not conductivity > 0:
            raise ValueError("deposit thickness must be >= 0 and conductivity > 0")
        self.gas, self.thickness, self.conductivity = gas, thickness, conductivity
        self.R = thickness / conductivity

    def __getattr__(self, k):
        if k.startswith("__") or "gas" not in self.__dict__:      # unpickling: __dict__ is still empty
            raise AttributeError(k)
        return getattr(self.__dict__["gas"], k)

    def t_drive(self, x):
        return self.gas.t_drive(x)

    def surface_temperature(self, x, t_wg):
        if self.R == 0:
            return t_wg
        f = lambda ts: self.gas.q(x, ts)[0] - (ts - t_wg) / self.R
        top = self.gas.t_drive(x) - 1e-9
        if t_wg >= top or f(t_wg) <= 0:
            return t_wg
        return top if f(top) >= 0 else brentq(f, t_wg, top, xtol=1e-9, rtol=1e-12)

    def q(self, x, t_wg):
        if self.R == 0:
            return self.gas.q(x, t_wg)
        ts = self.surface_temperature(x, t_wg)
        _, flag = self.gas.q(x, ts)
        return (ts - t_wg) / self.R, flag
