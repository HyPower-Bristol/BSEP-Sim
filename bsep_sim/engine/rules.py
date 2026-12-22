# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sizing checks of a design against published rules of thumb (docs/models/rules-of-thumb.md).

A row says where the design lies against a range that a design handbook gives. It is no pass or fail and changes no result. Quantities for
which no published range is held are listed with their value and without a range.
"""
from __future__ import annotations

import math

IN = 0.0254
SP125 = "Huzel and Huang, NASA SP-125"
# SP-125 Table 4-1 (printed page 87), recommended L*, inches
L_STAR = {("LOX", "RP1"): (40.0, 50.0, "LOx/RP-1")}
L_STAR_NEAR = (40.0, 50.0)          # no alcohol, methane or N2O row in the table: the LOx/RP-1 row stands in, and the row says so
L_STAR_USED = (15.0, 120.0)         # range used in various designs, same page
STAY_TIME = (2e-3, 40e-3)           # s, same sentence


def _row(name, value, unit, lo, hi, source, note=""):
    v = float(value)
    status = "no range held" if lo is None and hi is None else "below" if lo is not None and v < lo * (1 - 1e-9) else "above" if hi is not None and v > hi * (1 + 1e-9) else "inside"
    return dict(check=name, value=v, unit=unit, low=lo, high=hi, status=status, source=source, note=note)


def check(res):
    """Rows for an analysed engine. Rows that need a block the config lacks (feed, cooling) are left out."""
    cfg = res.config
    o, c, f = cfg.operating, cfg.chamber, cfg.feed
    con, out = res.contour, []
    if f is not None:
        for side, v in (("fuel", f.dp_inj_over_pc_fuel), ("oxidiser", f.dp_inj_over_pc_ox)):
            out.append(_row(f"Injector pressure drop over chamber pressure, {side}", v, "-", 0.15, 0.20, f"{SP125}, printed page 128",
                            "NASA SP-8089 gives 5 to 20 % by element type. A larger drop costs feed pressure and helps against chug"))
    At = math.pi * con.r_t ** 2
    l_star = float(con.l_star()) if c.contour_xr is not None else c.l_star          # an imported contour brings its own chamber volume
    Vc = l_star * At
    known = L_STAR.get((o.oxidizer, o.fuel))
    lo, hi = known[:2] if known else L_STAR_NEAR
    out.append(_row("Characteristic length L*", l_star, "m", lo * IN, hi * IN, f"{SP125}, Table 4-1, LOx/RP-1", "" if known else f"the table has no row for {o.oxidizer}/{o.fuel}: the LOx/RP-1 row is shown"))
    out.append(_row("Characteristic length L*, range used in practice", l_star, "m", L_STAR_USED[0] * IN, L_STAR_USED[1] * IN, f"{SP125}, printed page 87"))
    rho = o.pc * res.perf.mw_chamber / (8314.462618 * res.perf.tc * o.eta_cstar ** 2)
    out.append(_row("Propellant stay time", Vc * rho / res.mdot * 1e3, "ms", STAY_TIME[0] * 1e3, STAY_TIME[1] * 1e3, f"{SP125}, equation 4-3 and printed page 87", "gas density at the chamber end state over the whole volume"))
    cr = float(con.r[0] / con.r_t) ** 2
    out.append(_row("Contraction ratio", cr, "-", 2.0, 5.0, f"{SP125}, printed page 88, pressure-fed low-thrust engines", "1.3 to 2.5 for pump-fed high-pressure engines"))
    if c.contour_xr is None:
        out.append(_row("Convergent half angle", c.theta_conv_deg, "deg", 20.0, 45.0, f"{SP125}, printed page 89"))
        cone = c.divergent == "cone"
        out.append(_row("Upstream throat radius over throat radius", c.r1_over_rt, "-", 0.5 if cone else 1.5, 1.5, f"{SP125}, printed page {'89' if cone else '91'}, {'conical' if cone else 'bell'} nozzle"))
        if not cone:
            out.append(_row("Downstream throat radius over throat radius", c.r2_over_rt, "-", 0.382, 0.382, f"{SP125}, printed page 91, bell nozzle", "one value, used with the parabola approximation"))
            if c.l_frac is not None:
                out.append(_row("Bell length over a 15 deg cone", c.l_frac, "-", None, 0.80, f"{SP125}, printed page 91", "beyond about 0.8 the extra length adds little performance"))
        elif c.alpha_deg is not None:
            out.append(_row("Cone half angle", c.alpha_deg, "deg", 12.0, 18.0, f"{SP125}, printed page 90"))
    from bsep_sim.heat import bartz
    out.append(_row("Mach number in the chamber cylinder", bartz.mach_from_area_ratio(max(cr, 1.0 + 1e-9), res.perf.gamma_chamber, supersonic=False), "-", None, None, "", "isentropic, from the contraction ratio"))
    for i, k in enumerate(getattr(res, "circuits", None) or []):
        tag = f"circuit {i + 1}, {k['cfg'].coolant}"
        re, u, p = [], [], []
        for leg in k["legs"]:
            a = leg.arrays()
            for j, x in enumerate(a["x"]):
                w, h, t, *_, area, dh = k["channels"].section(float(x), float(con.radius(float(x))))
                s = k["cool"].state_Tp(float(a["T_b"][j]), float(a["p"][j]))
                re.append(s.rho * float(a["velocity"][j]) * dh / s.mu)
            u += list(a["velocity"])
            p += list(a["p"])
        out.append(_row(f"Lowest coolant Reynolds number ({tag})", min(re), "-", 1.0e4, None, "usual lower limit of Dittus-Boelter (Incropera and DeWitt, textbook, not held)", "below it the coolant coefficient is overestimated"))
        pc = {"IPA": 47.64e5}.get(k["cfg"].coolant) or _critical(k["cfg"].coolant)
        if pc:
            r = min(p) / pc
            out.append(_row(f"Lowest coolant pressure over critical pressure ({tag})", r, "-", 0.3 if r < 1 else None, 0.7 if r < 1 else None, f"{SP125}, printed page 106" if r < 1 else "",
                            "0.3 to 0.7 when nucleate boiling is wanted" if r < 1 else "above critical pressure there is no boiling"))
        out.append(_row(f"Highest coolant velocity ({tag})", max(u), "m/s", None, None, "", "no published limit held for these channels"))
    return out


def _critical(name):
    from bsep_sim.props.fluids import COOLPROP
    fluid = {"LOX": "Oxygen", **COOLPROP}.get(name)
    if fluid is None:
        return None
    import CoolProp.CoolProp as CP
    return float(CP.PropsSI("Pcrit", fluid))
