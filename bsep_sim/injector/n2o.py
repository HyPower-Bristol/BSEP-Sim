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
Upstream state: liquid at (T1, p1); at p1 <= p_sat(T1) (self-pressurised feed) the saturated liquid at T1.
No orifice length/diameter effect is modelled (the source states critical flow is reached for large L/D and is not
expected in thin plates).
"""
from __future__ import annotations

import math

from bsep_sim.props.lazy import CP
from scipy.optimize import minimize_scalar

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
    pv = n2o.psat(T1)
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


def flux(model, T1, p1, p2, critical=True):
    if model not in MODELS:
        raise ValueError(f"model must be one of {MODELS}")
    if not p1 > p2 > 0:
        raise ValueError("N2O orifice needs p1 > p2 > 0")
    return {"spi": lambda: g_spi(T1, p1, p2), "hem": lambda: g_hem(T1, p1, p2, critical),
            "nhne": lambda: g_nhne(T1, p1, p2, critical)}[model]()


def all_models(T1, p1, p2):
    """Mass flux (kg/m2 s, Cd = 1) of every model and the state diagnostics, for display next to the chosen one."""
    pv = n2o.psat(T1)
    up = n2o.liquid(T1, p1)
    out = dict(spi=g_spi(T1, p1, p2), hem=g_hem(T1, p1, p2), hem_at_p2=g_hem(T1, p1, p2, critical=False),
               nhne=g_nhne(T1, p1, p2), nhne_hem_at_p2=g_nhne(T1, p1, p2, critical=False),
               kappa=kappa(T1, p1, p2), p_sat=pv, rho1=up.rho, p2_over_psat=p2 / pv, inlet_saturated=up.saturated)
    return out


def size(mdot, T1, p1, p2, cd, n_holes, model="nhne"):
    """Hole diameter for a total flow mdot through n_holes equal round holes."""
    g = flux(model, T1, p1, p2)
    area = mdot / (cd * g)
    return dict(G=g, area_total=area, d_hole=math.sqrt(4.0 * area / (n_holes * math.pi)))
