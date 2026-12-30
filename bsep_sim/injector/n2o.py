# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Orifice mass flux of liquid nitrous oxide (docs/models/injector-n2o.md): SPI, HEM and the Dyer NHNE model.

Single-phase incompressible (SPI):  G = sqrt(2 rho1 (p1 - p2)).
Homogeneous equilibrium (HEM):      G = rho2 sqrt(2 (h1 - h2)), isentropic s2 = s1, two-phase equilibrium state at p2
                                     (Waxman et al. 2013, Eqs 3-4); the critical flux is the maximum over p2 >= p_back.
Dyer et al. 2007 as corrected by Solomon (Waxman 2013 Eqs 8-9, "NHNE"):
    kappa = sqrt((p1 - p2) / (pv - p2)),   G = kappa/(1 + kappa) G_SPI + 1/(1 + kappa) G_HEM,  pv = p_sat(T1).
Mass flow = Cd A G with the discharge coefficient an INPUT (no model of Cd is held; Dyer used 0.66, Waxman measured
0.6-0.8 by inlet geometry and hole diameter). Single-phase flow (p2 >= pv) is SPI in all three models.
Upstream state: liquid at (T1, p1). Below p_sat(T1) no liquid exists at T1: `flux` and `size` refuse, or with boil=True take the liquid
left after boiling down to p1 (props/n2o.py). The vapour that comes with it is not in the flow, so such a result is NOT CHECKED.
No orifice length/diameter effect is modelled (the source states critical flow is reached for large L/D and is not
expected in thin plates).
"""
from __future__ import annotations

import math
from functools import lru_cache

from bsep_sim.props.lazy import CP
from scipy.optimize import brentq, minimize_scalar

from bsep_sim.props import n2o

MODELS = ("nhne", "spi", "hem")


def g_spi(T1, p1, p2):
    up = n2o.liquid(T1, p1)
    return math.sqrt(2.0 * up.rho * (p1 - p2))


def _g_hem_at(up, p2, st):
    st.update(CP.PSmass_INPUTS, p2, up.s)
    return st.rhomass() * math.sqrt(max(0.0, 2.0 * (up.h - st.hmass())))


def g_hem(T1, p1, p2, critical=True):
    """HEM mass flux, kg/(m2 s). critical=True: maximum over p2' in [p2, p1) (choked), else the flux at p2."""
    up = n2o.liquid(T1, p1)
    st = CP.AbstractState("HEOS", n2o.FLUID)
    if not critical:
        return _g_hem_at(up, p2, st)
    hi = p1 * (1.0 - 1e-6)
    r = minimize_scalar(lambda x: -_g_hem_at(up, x, st), bounds=(p2, hi), method="bounded",
                        options={"xatol": 1.0})
    best = max(-r.fun, _g_hem_at(up, p2, st))
    xs = [p2 + (hi - p2) * i / 40 for i in range(41)]
    return max(best, max(_g_hem_at(up, x, st) for x in xs))


def kappa(T1, p1, p2):
    pv = n2o.liquid(T1, p1).psat                         # of the liquid that reaches the hole
    if p2 >= pv:
        return math.inf
    return math.sqrt((p1 - p2) / (pv - p2))


def g_nhne(T1, p1, p2, critical=True):
    k = kappa(T1, p1, p2)
    gs = g_spi(T1, p1, p2)
    if math.isinf(k):
        return gs
    gh = g_hem(T1, p1, p2, critical)
    return k / (1.0 + k) * gs + gh / (1.0 + k)


def boiled_note(up):
    """What to say of a result that rests on boiled-down liquid, or None."""
    if not up.boiled:
        return None
    return (f"NOT CHECKED: N2O at {up.T_feed:.1f} K has a vapour pressure of {n2o.psat(up.T_feed) / 1e5:.1f} bar, above the {up.p / 1e5:.1f} bar ahead of the holes, so it has boiled before it gets "
            f"there. The liquid left is at {up.T:.1f} K, and {100 * up.vapour:.0f} % of the mass and {100 * up.vapour_volume:.0f} % of the volume is vapour. The flow given is that of the liquid alone: "
            "a mixture needs larger holes")


def flux(model, T1, p1, p2, critical=True, boil=False):
    """Mass flux at Cd = 1, kg/(m2 s). An inlet below the vapour pressure is refused. boil=True takes the liquid left after boiling down
    to p1, and the caller has to say so (`boiled_note`)."""
    if model not in MODELS:
        raise ValueError(f"model must be one of {MODELS}")
    if not p1 > p2 > 0:
        raise ValueError("N2O orifice needs p1 > p2 > 0")
    if not boil and n2o.liquid(T1, p1).boiled:
        raise ValueError(f"N2O at {T1:.1f} K has a vapour pressure of {n2o.psat(T1) / 1e5:.1f} bar: there is no liquid at the {p1 / 1e5:.1f} bar ahead of the hole")
    return {"spi": lambda: g_spi(T1, p1, p2), "hem": lambda: g_hem(T1, p1, p2, critical),
            "nhne": lambda: g_nhne(T1, p1, p2, critical)}[model]()


P_TOP = 400e5                      # Pa, inside the 500 bar of the equation of state


@lru_cache(maxsize=4096)
def drop(g, T1, p2, model="nhne"):
    """Pressure drop [Pa] over the holes that passes the mass flux g (Cd = 1) into p2: `flux` turned round. The flux rises with the inlet pressure.
    An inlet below the vapour pressure passes the liquid left after boiling down, as in `size` with boil=True."""
    if not (g > 0 and p2 > 0):
        raise ValueError("N2O pressure drop needs a mass flux and a downstream pressure above 0")
    miss = lambda p1: (flux(model, T1, p1, p2, boil=True) if p1 > p2 * (1 + 1e-5) else 0.0) - g             # noqa: E731
    lo, hi = p2, min(1.2 * p2, P_TOP)
    while miss(hi) < 0:
        if hi >= P_TOP:
            raise ValueError(f"no inlet pressure up to {P_TOP / 1e5:.0f} bar passes {g:.0f} kg/(m2 s) of N2O through these holes")
        lo, hi = hi, min(1.5 * hi, P_TOP)
    return float(brentq(miss, lo, hi, xtol=1.0, rtol=1e-10)) - p2


def all_models(T1, p1, p2):
    """Mass flux (kg/m2 s, Cd = 1) of every model and the state diagnostics, for display next to the chosen one."""
    pv = n2o.psat(T1)
    up = n2o.liquid(T1, p1)
    out = dict(spi=g_spi(T1, p1, p2), hem=g_hem(T1, p1, p2), hem_at_p2=g_hem(T1, p1, p2, critical=False),
               nhne=g_nhne(T1, p1, p2), nhne_hem_at_p2=g_nhne(T1, p1, p2, critical=False),
               kappa=kappa(T1, p1, p2), p_sat=pv, rho1=up.rho, p2_over_psat=p2 / up.psat, inlet_saturated=up.saturated, boiled=up.boiled, T_liquid=up.T,
               vapour_mass=up.vapour, vapour_volume=up.vapour_volume, note=boiled_note(up))
    return out


def size(mdot, T1, p1, p2, cd, n_holes, model="nhne", boil=False):
    """Hole diameter for a total flow mdot through n_holes equal round holes. boil: as in `flux`, the note is in the result."""
    g = flux(model, T1, p1, p2, boil=boil)
    area = mdot / (cd * g)
    return dict(G=g, area_total=area, d_hole=math.sqrt(4.0 * area / (n_holes * math.pi)), note=boiled_note(n2o.liquid(T1, p1)))
