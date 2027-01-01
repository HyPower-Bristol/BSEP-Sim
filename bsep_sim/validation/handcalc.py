# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand calculations that go with every simulation: "every sim should have a hand calc that goes with it and lines up".

A hand calc here is what a student could do on paper with a calculator: one to a few lines of textbook formula, inputs
listed with units and where each came from, and one number. It must be INDEPENDENT of the code being checked: this
module re-implements the formula and never calls the solver's own function for the quantity. Shared inputs (chamber
temperature, molecular weight, gamma, c*, geometry, the coolant bulk state at a station, material properties) are
taken from the simulation result and listed on every row.

Honesty rules, built into `_mk`:
  * `band` (the range the ratio hand/sim should fall in) is written next to the formula, BEFORE any comparison, with
    the reason in `expected`. It is never widened to pass.
  * Inside the band the status is "lines up". Outside it, the status is "explained difference" only when a concrete
    cause is written down in `why` (and, where possible, a second hand number that removes the gap is reported next
    to it); otherwise "does not line up", with the candidate causes in `guess`.
  * Nothing is tuned; no constant is chosen to make a row pass.

API (the UI is written against it): HandCheck, engine_checks(res), transient_checks(res, run), flight_checks(cfg,
flown=None), flow_field_checks(field, res), to_rows(checks). Regenerate the docs page with
`python -m bsep_sim.validation.handcalc docs` (see docs/verification/hand-calcs.md).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

G0 = 9.80665
RU = 8314.462618          # J/(kmol K)
STATUSES = ("lines up", "explained difference", "does not line up")


@dataclass(frozen=True)
class HandCheck:
    sim: str                      # group, e.g. "Cooling"
    quantity: str                 # plain English
    formula: str                  # readable text
    inputs: dict                  # name -> "value unit"
    hand: float
    sim_value: float
    unit: str
    expected: str                 # how close a hand calc of this type should get and why, decided before comparing
    status: str                   # "lines up" | "explained difference" | "does not line up"
    note: str

    @property
    def ratio(self) -> float:
        return self.hand / self.sim_value if self.sim_value else float("nan")


def _v(x, unit="", digits=5):
    s = f"{x:.{digits}g}"
    return f"{s} {unit}".strip()


def _mk(sim, quantity, formula, inputs, hand, sim_value, unit, expected, band, why="", guess=""):
    """Build a HandCheck. `band` = (lo, hi) bounds on hand/sim, fixed before the comparison; see module docstring."""
    hand, sim_value = float(hand), float(sim_value)
    lo, hi = band
    r = hand / sim_value if sim_value else float("nan")
    expected = f"{expected} Band for hand/sim: {lo:g} to {hi:g}."
    if lo <= r <= hi:
        return HandCheck(sim, quantity, formula, inputs, hand, sim_value, unit, expected, "lines up",
                         f"ratio {r:.3f}, inside the band.")
    if why:
        return HandCheck(sim, quantity, formula, inputs, hand, sim_value, unit, expected, "explained difference",
                         f"ratio {r:.3f}, outside the band: {why}")
    return HandCheck(sim, quantity, formula, inputs, hand, sim_value, unit, expected, "does not line up",
                     f"ratio {r:.3f}, outside the band and no cause established." + (f" Candidates: {guess}" if guess else ""))


# --------------------------------------------------------------------------------------------------------------
# textbook formulas (independent re-implementations)
# --------------------------------------------------------------------------------------------------------------

def _gamma_vdk(g):
    return math.sqrt(g) * (2.0 / (g + 1.0)) ** ((g + 1.0) / (2.0 * (g - 1.0)))


def cstar_formula(g, R, T):
    """c* = sqrt(R T) / Gamma(gamma), Sutton eq 3-32."""
    return math.sqrt(R * T) / _gamma_vdk(g)


def _area_mach(M, g):
    return (1.0 / M) * ((2.0 / (g + 1.0)) * (1.0 + 0.5 * (g - 1.0) * M * M)) ** ((g + 1.0) / (2.0 * (g - 1.0)))


def mach_from_eps(eps, g, supersonic):
    """Bisection on A/A* = f(M)."""
    lo, hi = (1.0, 60.0) if supersonic else (1e-4, 1.0)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        above = _area_mach(mid, g) > eps
        if supersonic:
            lo, hi = (lo, mid) if above else (mid, hi)
        else:
            lo, hi = (mid, hi) if above else (lo, mid)
    return 0.5 * (lo + hi)


def p_over_p0(M, g):
    return (1.0 + 0.5 * (g - 1.0) * M * M) ** (-g / (g - 1.0))


def cf_formula(g, eps, pe_pc, pa_pc):
    """Sutton eq 3-30: Cf = sqrt(2 g^2/(g-1) (2/(g+1))^((g+1)/(g-1)) [1 - (pe/pc)^((g-1)/g)]) + (pe - pa)/pc eps."""
    mom = math.sqrt(2.0 * g * g / (g - 1.0) * (2.0 / (g + 1.0)) ** ((g + 1.0) / (g - 1.0))
                    * (1.0 - pe_pc ** ((g - 1.0) / g)))
    return mom + (pe_pc - pa_pc) * eps


def friction_factor(re, rel_rough):
    """Darcy f: Haaland explicit Colebrook for e/D <= 0.05, von Karman fully rough limit above (Moody chart)."""
    if rel_rough > 0.05:
        return (1.14 - 2.0 * math.log10(rel_rough)) ** -2
    return (-1.8 * math.log10((rel_rough / 3.7) ** 1.11 + 6.9 / re)) ** -2


def nu_dittus_boelter(re, pr):
    return 0.023 * re ** 0.8 * pr ** 0.4


def bartz_h(D, Rc, mu0, cp0, pr0, G, eps_loc, M, g, tw_t0, C=0.026, w=0.6):
    """Bartz 1957 Eq 7 as printed, with sigma from Eq 5."""
    f = 1.0 + 0.5 * (g - 1.0) * M * M
    sig = 1.0 / ((0.5 * tw_t0 * f + 0.5) ** (0.8 - w / 5.0) * f ** (w / 5.0))
    return C / D ** 0.2 * mu0 ** 0.2 * cp0 / pr0 ** 0.6 * G ** 0.8 * (D / Rc) ** 0.1 * eps_loc ** -0.9 * sig


def fin_eff(h, k, land, height):
    mL = math.sqrt(2.0 * h / (k * land)) * height
    return math.tanh(mL) / mL


# --------------------------------------------------------------------------------------------------------------
# shared-input helpers (property lookups and the simulation's own station data)
# --------------------------------------------------------------------------------------------------------------

def _st(res):
    from bsep_sim.engine.analysis import stations
    return stations(res)


def _interp_st(st, key, x):
    o = np.argsort(st["x"])
    return float(np.interp(x, st["x"][o], st[key][o]))


def _stat(config_station3, con, x):
    """A Station3 value at x: linear in local wall radius chamber -> throat (x<0) and throat -> exit (x>0)."""
    s = config_station3
    if s.points:
        return float(np.interp(x / con.r_t, *zip(*s.points)))
    r = float(con.radius(x))
    r_c, r_e = float(con.r[0]), float(con.r[-1])
    if x <= 0:
        return s.throat + (s.chamber - s.throat) * (r - con.r_t) / (r_c - con.r_t)
    return s.throat + (s.exit - s.throat) * (r - con.r_t) / (r_e - con.r_t)


def _helix(k, con, x):
    if k.helix_points:
        return math.radians(float(np.interp(x / con.r_t, *zip(*k.helix_points))))
    return math.radians(k.helix_deg)


def section(k, con, x):
    """Channel section by hand (documented in heat/regen.py: widths normal to the channel, pitch circumferential).
    Returns dict(w_n, h, t, land_n, area, dh, floor, sides, pf, pitch, r)."""
    r = float(con.radius(x))
    w, h, t = _stat(k.width, con, x), _stat(k.height, con, x), _stat(k.wall, con, x)
    a = _helix(k, con, x)
    nwall = k.n_channels * _branches(k, con, x)
    pitch = 2.0 * math.pi * (r + t) / nwall
    c = math.cos(a)
    w_n, land_n = w * c, (pitch - w) * c
    f = k.corner_fillet
    if k.roof_overhang_deg:                        # facets by hand: smallest gable on each side that clears the overhang limit
        b = math.atan((float(con.radius(min(x + 1e-5, con.x_exit))) - float(con.radius(max(x - 1e-5, con.x_injector)))) / (min(x + 1e-5, con.x_exit) - max(x - 1e-5, con.x_injector)))
        a_roof = a
        if k.roof_helix_at == "closeout":           # constant pitch: tan(helix) scales with radius, closeout face against the liner's coolant face
            qq = math.hypot(1.0, math.tan(b))
            a_roof = math.atan(math.tan(a) * (r + (t + h) / qq) / (r + t / qq))
        un, ur = math.sin(a_roof) * math.cos(b), math.sin(b) * (-1.0 if k.build == "nozzle_up" else 1.0)
        ov_deg = k.roof_overhang_deg
        if k.roof_overhang_points:                  # limit varying along the axis: linear between the given stations, held beyond the ends
            px = [p[0] for p in k.roof_overhang_points]
            ov_deg = float(np.interp(x / con.r_t, px, [p[1] for p in k.roof_overhang_points]))
        lim, g1, g2 = math.cos(math.radians(ov_deg)), 0.0, 0.0
        if un > lim:
            half, lean = math.acos(lim / math.hypot(un, ur)), math.atan(ur / un)
            g1, g2 = half - lean, half + lean
    else:
        g1 = g2 = math.radians(k.roof_gable_deg)
    if k.roof_shape == "parallelogram":            # both side walls lean by the smaller facet angle; the section stays w x h
        g = min(g1, g2)
        g1, g2 = (g, 0.0) if g1 <= g2 else (0.0, g)
        cut = 2.0 * f * (1.0 - math.pi / 4.0)
        area = w_n * h - (4.0 - math.pi) * f * f
        floor, sides = w_n - cut, 2.0 * h / math.cos(g) - 2.0 * cut
        return dict(w_n=w_n, h=h, t=t, land_n=land_n, area=area, dh=4.0 * area / (2.0 * floor + sides), floor=floor, sides=sides, pf=1.0 / c,
                    pitch=pitch, r=r, g1=g1, g2=g2, ya=h if g1 > 0 or g == 0 else 0.0, fil=f, shape="parallelogram",
                    un_ur=(un, ur) if k.roof_overhang_deg else None)
    t1, t2 = math.tan(g1), math.tan(g2)
    out = h * t1 * t2 / (t1 + t2) if t1 + t2 > 0 else 0.0          # apex stand-out
    ya = out / t1 if t1 > 0 else 0.5 * h
    area = w_n * h - (4.0 - math.pi) * f * f
    floor = w_n - 0.5 * out - 2.0 * f * (1.0 - math.pi / 4.0)
    sides = h + ya / math.cos(g1) + (h - ya) / math.cos(g2) - 2.0 * f * (1.0 - math.pi / 4.0) * 2.0
    return dict(w_n=w_n, h=h, t=t, land_n=land_n, area=area, dh=4.0 * area / (2.0 * floor + sides), floor=floor,
                sides=sides, pf=1.0 / c, pitch=pitch, r=r, g1=g1, g2=g2, ya=ya, fil=f, un_ur=(un, ur) if k.roof_overhang_deg else None)


def _branches(k, con, x):
    """Flow branches per channel at x: 2 outside k.split_outside (given / r_t), else 1."""
    if not k.split_outside:
        return 1
    return 1 if k.split_outside[0] * con.r_t <= x <= k.split_outside[1] * con.r_t else 2


def _bend(res, k, x):
    """Curvature of the channel path normal to the wall [1/m] by hand, positive with its centre on the gas side: the helix on a
    cylinder of the channel's mean radius, sin^2(b)/r_mid, less cos^2(b)/R of the contour arc that x lies on, R from the config."""
    con, c = res.contour, res.config.chamber
    arcs = {"chamber arc": -1.0 / (c.r_cu_over_rt * con.r_t) if c.r_cu_over_rt else 0.0, "throat arc R1": 1.0 / (c.r1_over_rt * con.r_t) if c.r1_over_rt else 0.0,
            "throat arc R2": 1.0 / (c.r2_over_rt * con.r_t) if c.r2_over_rt else 0.0}
    near = [s for s in con.segments if s[1] <= x <= s[2]]              # two at a joint: their mean
    km = []
    for name, x0, x1 in near:
        if name in arcs:
            km.append(arcs[name])
        elif name.startswith(("cyl", "cone")):
            km.append(0.0)
        else:                                       # bell: turning of the wall over its arc length, +-1 mm
            a, b = max(x - 2e-3, x0), min(x + 2e-3, x1)
            p = [(v, float(con.radius(v))) for v in (a, 0.5 * (a + b), b)]
            f = [math.atan2(p[i + 1][1] - p[i][1], p[i + 1][0] - p[i][0]) for i in (0, 1)]
            km.append((f[1] - f[0]) / (0.5 * math.dist(p[0], p[2])))
    e = 1e-5
    lo, hi = max(x - e, con.x_injector), min(x + e, con.x_exit)
    cphi = math.cos(math.atan((float(con.radius(hi)) - float(con.radius(lo))) / (hi - lo)))
    b = _helix(k, con, x)
    r_mid = float(con.radius(x)) + (_stat(k.wall, con, x) + 0.5 * _stat(k.height, con, x)) * cphi
    return math.sin(b) ** 2 * cphi / r_mid - math.cos(b) ** 2 * sum(km) / len(km)


def _bend_factors(res, k, x, re, dh):
    """(factor on h at the liner face, factor on friction) of a curved channel, X = Re (r/R)^2 to the power 0.05 (Taylor, after Ito)."""
    if k.curvature == "none":
        return 1.0, 1.0
    kn = _bend(res, k, x)
    f = max(re * (0.5 * dh * kn) ** 2, 1.0) ** 0.05
    return (1.0 / f if kn > 0 else f), f


def _rel_rough(k, dh):
    if k.ra is not None:
        return max(0.0, 18.0 * k.ra - 0.05 * dh) / dh          # Stimpson 2016 Eq 9: ks/Dh = 18 Ra/Dh - 0.05
    return k.roughness / dh


def _face_friction(k, con, x, sec, re):
    """Darcy f with Ra by print orientation (cooling.roughness_orientation), by hand: face normals as 3-D vectors in the
    (x, radial, circumferential) frame, dotted with the build direction x; faces weighted by their length in the channel section;
    Ra from the published table; ks by Stimpson 2016 Eq 9; Haaland friction."""
    from bsep_sim.heat import roughness_orientation as rori
    ro = k.roughness_orientation
    xs, ras, _ = rori.curve_points(ro.curve, ro.points)
    a = _helix(k, con, x)
    e = 1e-5
    xa, xb = max(x - e, con.x_injector), min(x + e, con.x_exit)
    sl = (float(con.radius(xb)) - float(con.radius(xa))) / (xb - xa)
    sgn = 1.0 if k.build == "nozzle_up" else -1.0                      # build direction in +x for nozzle up
    em, et = np.array([1.0, sl, 0.0]), np.array([0.0, 0.0, 1.0])       # meridian tangent (x, r, theta) and circumferential
    em = em / np.linalg.norm(em)
    nrm = np.array([-sl, 1.0, 0.0]) / math.hypot(1.0, sl)              # outward wall normal
    tch = math.cos(a) * em + math.sin(a) * et                           # channel axis
    cc = np.cross(nrm, tch)                                              # across the channel, sign chosen so the roof is on +cc
    cc = cc if np.dot(cc, np.array([sgn, 0, 0])) > 0 else -cc
    ub = np.array([sgn, 0.0, 0.0])
    g1, g2 = sec["g1"], sec["g2"]
    mo = {"floor": nrm, "closeout": -nrm, "plain": cc,
          "roof1": -math.cos(g1) * cc + math.sin(g1) * nrm, "roof2": -math.cos(g2) * cc - math.sin(g2) * nrm}
    h, ya, fil = sec["h"], sec["ya"], sec["fil"]
    cut = 2.0 * fil * (1.0 - math.pi / 4.0)
    l1, l2 = ya / math.cos(g1), (h - ya) / math.cos(g2)
    ln = {"floor": sec["floor"], "closeout": sec["floor"], "plain": h - cut, "roof1": l1 - 0.5 * cut, "roof2": l2 - 0.5 * cut}
    if sec.get("shape") == "parallelogram":         # leaning plain wall = the roof facet turned about; one facet carries the whole height
        up = g1 > 0 or g2 <= 0
        mo["plain"] = -mo["roof1"] if up else -mo["roof2"]
        ln["plain"] = h / math.cos(g1 if up else g2) - cut
        ln["roof1"], ln["roof2"] = (h / math.cos(g1) - cut, 0.0) if up else (0.0, h / math.cos(g2) - cut)
    tot = sum(ln.values())
    faces = [(float(np.interp(math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(m, ub)))))), xs, ras)), ln[n] / tot) for n, m in mo.items()]
    eq9 = lambda ra: max(0.0, 18.0 * ra - 0.05 * sec["dh"]) / sec["dh"]
    if ro.mix == "ra":
        return friction_factor(re, eq9(sum(r * w for r, w in faces)))
    if ro.mix == "ks":
        return friction_factor(re, sum(eq9(r) * w for r, w in faces))
    return sum(friction_factor(re, eq9(r)) * w for r, w in faces)


def _read_ratio(path):
    """(x/r_t, h/Bartz) read from a CFD ratio table CSV by hand: '#' lines are comments, the first row is the header."""
    from bsep_sim.textio import input_file
    p = input_file(path, working_dir=False)
    rows = [ln.split(",") for ln in p.read_text(encoding="utf-8-sig").splitlines() if ln.strip() and not ln.startswith("#")][1:]
    a = np.array([[float(v) for v in r[:2]] for r in rows])
    return a[:, 0], a[:, 1]


class _Gas:
    """Hot-gas inputs of the Bartz hand calc, taken from CEA directly (not from the regen module)."""

    def __init__(self, res):
        from bsep_sim.thermochem import cea
        o, c = res.config.operating, res.config.chamber
        tr = cea.chamber_transport(o.pc, o.of, c.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
        self.g = float(res.perf.gamma_chamber)
        self.T0 = float(res.perf.tc) * o.eta_cstar ** 2
        self.cp, self.mu, self.pr = tr.cp, tr.mu, tr.pr
        self.D = 2.0 * res.contour.r_t
        self.Rc = c.r1_over_rt * res.contour.r_t
        self.G = o.pc / (o.eta_cstar * float(res.perf.cstar))
        self.C = {"bartz_1957": 0.026, "bartz_1965": 0.0225}[res.config.gas_side_constant]
        if res.config.gas_side is not None:
            self.C *= res.config.gas_side.scale
        self.rt = res.contour.r_t
        self.con = res.contour
        self.pc = o.pc
        gs = res.config.gas_side
        self.ratio = _read_ratio(gs.ratio_table) if gs is not None and gs.ratio_table else None
        dep = res.config.deposit
        self.R_dep = dep.thickness / dep.conductivity if dep is not None else 0.0
        self.rad = None
        self.rg, self.mdot = getattr(res, "rough_gas", None), float(res.mdot)
        if gs is not None and gs.radiation:
            from bsep_sim.heat import radiation as _rad
            self.rad = _rad.chamber_mole_fractions(o.pc, o.of, o.ipa_dfh_source, o.fuel_T, o.prop)

    def h(self, x, Twg):
        r = float(self.con.radius(x))
        eps = max((r / self.rt) ** 2, 1.0)
        M = mach_from_eps(eps, self.g, x > 0) if eps > 1.0 + 1e-12 else 1.0
        h = bartz_h(self.D, self.Rc, self.mu, self.cp, self.pr, self.G, eps, M, self.g, Twg / self.T0, self.C)
        if self.ratio is not None:
            h *= float(np.interp(x / self.rt, *self.ratio))
        if self.rg is not None:
            h *= hand_rough_factor(self.mdot, 2.0 * float(self.con.radius(x)), self.rg.mu0, self.rg.pr0, self.rg.ks_at(x),
                                   self.rg.smooth_below)
        return h

    def q_rad(self, x):
        """Kirchberger 2008 as printed by Koehler 2020: q = [5.74 (p_H2O r)^0.3 + 4 (p_CO2 r)^0.3] (T/100)^3.5, p in bar, r in m,
        at the local static p and T of the isentropic flow at the chamber gamma."""
        if self.rad is None:
            return 0.0
        r = float(self.con.radius(x))
        eps = max((r / self.rt) ** 2, 1.0)
        M = mach_from_eps(eps, self.g, x > 0) if eps > 1.0 + 1e-12 else 1.0
        f = 1.0 + 0.5 * (self.g - 1.0) * M * M
        p_bar, T = self.pc * f ** (-self.g / (self.g - 1.0)) / 1e5, self.T0 / f
        return (5.74 * (self.rad[0] * p_bar * r) ** 0.3 + 4.0 * (self.rad[1] * p_bar * r) ** 0.3) * (T / 100.0) ** 3.5

    def q_conv(self, x, Twg):
        """Convective flux into the metal: Bartz at the surface the gas touches. With a deposit of resistance R the surface
        temperature Ts solves h(Ts)(T0 - Ts) = (Ts - Twg)/R, found here by bisection."""
        if self.R_dep == 0.0:
            return self.h(x, Twg) * (self.T0 - Twg)
        lo, hi = Twg, self.T0
        for _ in range(200):
            ts = 0.5 * (lo + hi)
            if self.h(x, ts) * (self.T0 - ts) > (ts - Twg) / self.R_dep:
                lo = ts
            else:
                hi = ts
        return (0.5 * (lo + hi) - Twg) / self.R_dep

    def q(self, x, Twg):
        return self.q_conv(x, Twg) + self.q_rad(x)


def hand_rough_factor(mdot, d, mu0, pr0, ks, smooth_below):
    """Norris-form rough-wall factor with Haaland friction factors (the sim uses Colebrook): Re_D = 4 mdot/(pi D mu0)."""
    if ks <= 0:
        return 1.0
    re_d = 4.0 * mdot / (math.pi * d * mu0)
    f_s, f_r = friction_factor(re_d, 0.0), friction_factor(re_d, ks / d)
    ksp = ks * math.sqrt(f_r / 8.0) * re_d / d
    if smooth_below != "none" and ksp < {"nikuradse_5": 5.0, "boldman_20": 20.0}[smooth_below]:
        return 1.0
    return min(f_r / f_s, 4.0) ** (0.68 * pr0 ** 0.215)


def _gas_hand_ok(res):
    """True when the hot-gas heat flux is Bartz x scale, optionally with a CFD ratio table, a uniform deposit, gas radiation
    and the rough-wall factor (Haaland in place of Colebrook): the gas sides the hand calc reproduces. Film and coating are not."""
    cfg = res.config
    return cfg.film is None and cfg.coating is None and (cfg.gas_side is None or cfg.gas_side.model == "bartz")


def _why_no_gas_hand(res):
    """Why the hand calculation does not cover the hot gas side of a cooled engine, or '' when it does."""
    cfg = res.config
    if cfg.film is not None:
        return "a gas film is not in the hand calculation"
    if cfg.coating is not None:
        return "a coating is not in the hand calculation"
    if cfg.gas_side is not None and cfg.gas_side.model != "bartz":
        return f"the {cfg.gas_side.model} gas side is not in the hand calculation"
    return ""


def _why_no_circuit(res):
    """Why the first cooling circuit is not covered, or '' when it is or when the engine has none."""
    c = getattr(res, "circuits", None)
    if not c or _circuit(res) is not None:
        return ""
    k = c[0]["cfg"]
    return f"the hand calculation covers one leg, not {k.n_legs}" if k.n_legs != 1 else f"the {k.correlation} correlation is not in the hand calculation"


def _gas_is_plain(res):
    """True when the hot-gas heat flux is plain Bartz x scale, the only gas side the hand calc reproduces."""
    cfg = res.config
    gs = cfg.gas_side
    return (cfg.film is None and cfg.deposit is None and cfg.coating is None
            and (gs is None or (gs.ratio_table is None and not gs.radiation and gs.roughness is None and gs.model == "bartz")))


def _circuit(res):
    c = getattr(res, "circuits", None)
    if not c:
        return None
    k = c[0]["cfg"]
    if k.n_legs != 1 or k.correlation != "dittus_boelter":
        return None
    return c[0]


def _station_balance(res, gas, k, cool, st, i):
    """Wall temperatures at station i from three series resistances (gas film, plane wall, coolant with fin).
    The coolant bulk state (T_b, p) is the simulation's; everything else is hand arithmetic."""
    con = res.contour
    x, Tb, p = float(st["x"][i]), float(st["T_b"][i]), float(st["p"][i])
    sec = section(k, con, x)
    mch = res.circuits[0]["mdot"] / (k.n_channels * _branches(k, con, x))
    b = cool.state_Tp(Tb, p)
    G = mch / sec["area"]
    re, pr = G * sec["dh"] / b.mu, b.cp * b.mu / b.k
    hc = nu_dittus_boelter(re, pr) * b.k / sec["dh"]
    psi = _bend_factors(res, k, x, re, sec["dh"])[0]
    pg = 2.0 * math.pi * sec["r"] / (k.n_channels * _branches(k, res.contour, x))

    def wall(Twg):
        """Coolant-side flux at a hot-wall temperature: wall k at the mean wall temperature, fin efficiency at that k."""
        km = res.liner.conductivity(Twg)
        for _ in range(60):
            eta = fin_eff(hc, km, sec["land_n"], sec["h"])
            a_ratio = hc * (psi * sec["floor"] + eta * sec["sides"]) * sec["pf"] / pg
            qc = (Twg - Tb) / (sec["t"] / km + 1.0 / a_ratio)
            km_new = res.liner.conductivity(Twg - 0.5 * qc * sec["t"] / km)
            if abs(km_new - km) < 1e-9 * km:
                km = km_new
                break
            km = km_new
        return qc, km, eta
    lo, hi = Tb + 1e-6, gas.T0 - 1e-6
    for _ in range(200):
        Twg = 0.5 * (lo + hi)
        if gas.q(x, Twg) > wall(Twg)[0]:
            lo = Twg
        else:
            hi = Twg
    Twg = 0.5 * (lo + hi)
    q, km, eta = wall(Twg)
    hg = gas.h(x, Twg)
    Twc = Twg - q * sec["t"] / km
    return dict(x=x, Tb=Tb, p=p, Twg=Twg, Twc=Twc, q=q, hc=hc, hg=hg, re=re, pr=pr, eta=eta, k=km, sec=sec, b=b, psi=psi)


def _segments(res, k, st, subdiv=1):
    """Darcy pressure drop in four segments (divergent, convergent+throat, half the cylinder twice), summed.
    The friction gradient f G^2/(2 rho Dh) goes with about 1/area^2 and peaks at the throat, which is a segment end, so each
    segment takes Simpson's rule over its two ends and its middle. subdiv splits every segment into equal parts."""
    con = res.contour
    x0, x1 = res.circuits[0]["x_range"]
    cyl_end = con.segments[0][2]
    mid = 0.5 * (x0 + cyl_end) if x0 < cyl_end else cyl_end
    cuts = {x0, x1, 0.0, cyl_end, mid}
    if k.split_outside:
        cuts |= {k.split_outside[0] * con.r_t, k.split_outside[1] * con.r_t}
    edges = sorted(cuts, reverse=(k.direction == "counter"))
    edges = [e for e in edges if min(x0, x1) - 1e-12 <= e <= max(x0, x1) + 1e-12]
    edges = [float(v) for a, b in zip(edges[:-1], edges[1:]) for v in np.linspace(a, b, subdiv + 1)[:-1]] + [edges[-1]]
    cool = res.circuits[0]["cool"]
    rows, dp_f, dp_a, last = [], 0.0, 0.0, None
    for xa, xb in zip(edges[:-1], edges[1:]):
        ra, rb = float(con.radius(xa)), float(con.radius(xb))
        ds = math.hypot(xb - xa, rb - ra)
        pf = 0.5 * (1.0 / math.cos(_helix(k, con, xa)) + 1.0 / math.cos(_helix(k, con, xb)))
        L = ds * pf
        xm = 0.5 * (xa + xb)
        sa, sb, sm = section(k, con, xa), section(k, con, xb), section(k, con, xm)
        A_, B_, M_ = (cool.state_Tp(_interp_st(st, "T_b", x), _interp_st(st, "p", x)) for x in (xa, xb, xm))
        mch = res.circuits[0]["mdot"] / (k.n_channels * _branches(k, con, xm))
        grad = []
        for x, s, b in ((xa, sa, A_), (xb, sb, B_), (xm, sm, M_)):
            G = mch / s["area"]
            re = G * s["dh"] / b.mu
            f = _face_friction(k, con, x, s, re) if k.roughness_orientation else friction_factor(re, _rel_rough(k, s["dh"]))
            f *= _bend_factors(res, k, x, re, s["dh"])[1]
            grad.append(f / s["dh"] * G * G / (2.0 * b.rho))
        d_f = L * (grad[0] + 4.0 * grad[2] + grad[1]) / 6.0
        Ga, Gb = mch / sa["area"], mch / sb["area"]
        d_a = 0.5 * (Ga + Gb) * (Gb / B_.rho - Ga / A_.rho)
        dp_f += d_f
        dp_a += d_a
        nb = _branches(k, con, xm)
        if last and last[0] != nb:            # split or merge at xa: sudden change of flow area, loss on the upstream velocity head
            _, G1, re1, f1, rho1 = last
            r = Ga / G1                       # upstream area over downstream area
            if r > 1.0:
                K = (0.6 + 0.48 * f1) * r * (r - 1.0) if re1 > 2500.0 else (1.2 + 160.0 / re1) * (r * r - 1.0)
            else:
                K = (1.0 + 0.8 * f1) * (1.0 - r) ** 2 if re1 > 4000.0 else 2.0 * (1.0 - r * r)
            dp_a += K * G1 * G1 / (2.0 * rho1)
        re_b = Gb * sb["dh"] / B_.mu
        last = (nb, Gb, re_b, friction_factor(re_b, _rel_rough(k, sb["dh"])), B_.rho)
        rows.append(dict(xa=xa, xb=xb, L=L, dh=sm["dh"], re=re, f=f, dpf=d_f, dpa=d_a))
    return dp_f + dp_a, dp_f, dp_a, rows


def _heat_zones(res, gas, st, subdiv=1):
    """Total jacket heat = sum of q A over zones (cylinder, convergent cone, throat arcs, divergent), midpoint rule.
    q at each zone mid-station uses the hand Bartz h with the simulation's wall temperature there."""
    con = res.contour
    seg = con.segments
    x0, x1 = res.circuits[0]["x_range"]
    xlo, xhi = min(x0, x1), max(x0, x1)
    cyl_end = seg[0][2]
    if not any(s[0].startswith("cone") for s in seg):
        raise ValueError("the wall comes from a file, so it has no cylinder, cone and arcs to take as zones")
    cone_end = next(s[2] for s in seg if s[0].startswith("cone"))
    throat_end = next(s[2] for s in seg if s[0] == "throat arc R2")
    edges = [xlo, cyl_end, cone_end, throat_end, xhi]
    pts = []
    for a, b in zip(edges[:-1], edges[1:]):
        pts += list(np.linspace(a, b, subdiv + 1)[:-1])
    pts.append(edges[-1])
    Q, rows = 0.0, []
    for xa, xb in zip(pts[:-1], pts[1:]):
        xm = 0.5 * (xa + xb)
        ra, rb = float(con.radius(xa)), float(con.radius(xb))
        area = math.pi * (ra + rb) * math.hypot(xb - xa, rb - ra)
        Twg = _interp_st(st, "T_wg", xm)
        q = gas.q(xm, Twg)
        Q += q * area
        rows.append((xa, xb, q, area))
    return Q, rows


def _station_idx(st, x):
    return int(np.argmin(abs(st["x"] - x)))


# --------------------------------------------------------------------------------------------------------------
# engine
# --------------------------------------------------------------------------------------------------------------

def _section(fn, *a):
    """One section of hand calcs. A model that cannot run for this engine (a water blend has no density for orifice sizing, an
    injector that cannot pass the flow) has no hand calc: that section is left out instead of raising for the whole list."""
    try:
        return fn(*a)
    except (ValueError, RuntimeError, KeyError, ZeroDivisionError) as e:
        if a:
            skipped = getattr(a[0], "handcalc_skipped", [])
            a[0].handcalc_skipped = skipped + [f"{fn.__name__.lstrip('_')}: {type(e).__name__}: {e}"]
        return []


def engine_checks(res) -> list[HandCheck]:
    """Hand calcs for an EngineResult (bsep_sim.engine.analysis.analyze)."""
    cfg = res.config
    out: list[HandCheck] = []
    why = _why_no_circuit(res) or (_why_no_gas_hand(res) if getattr(res, "circuits", None) else "")
    groups = ["Hot gas side", "Cooling"] + (["Structures"] if cfg.structures is not None else []) + (["Feed"] if cfg.feed is not None else [])
    res.handcalc_skipped = [f"{g}: {why}" for g in groups] if why else []
    out += _section(_performance, res)
    out += _section(_geometry, res)
    out += _section(_nozzle, res)
    out += _section(_moc, res)
    out += _section(_stability, res)
    circ = _circuit(res)
    if circ is not None and _gas_hand_ok(res):
        st = _st(res)
        gas = _Gas(res)
        out += _section(_hot_gas, res, gas, st)
        out += _section(_cooling, res, gas, st, circ)
        out += _section(_structures, res, gas, st, circ)
        out += _section(_feed, res, gas, st, circ)
        if cfg.injector is not None and cfg.feed is not None:
            out += _section(_injector, res)
        if cfg.orifice_injector is not None and cfg.feed is not None:
            out += _section(_orifice, res)
    elif cfg.injector is not None and cfg.feed is not None:
        out += _section(_injector, res)
    elif cfg.orifice_injector is not None and cfg.feed is not None:
        out += _section(_orifice, res)
    if cfg.operating.oxidizer == "N2O" and cfg.feed is not None and cfg.orifice_injector is None:
        out += _section(_n2o_feed, res)
    out += _section(_thermal_options, res)
    out += _section(_curved_and_supercritical, res)
    out += _section(_boiling_station, res)
    out += _section(_uncooled, res)
    out += _section(_fault_and_coating, res)
    out += _section(_survival, res)
    out += _section(_joints, res)
    out += _section(_flaw, res)
    out += _section(_print_strain, res)
    out += _section(_injector_face, res)
    out += _section(_head_end, res)
    return out


def _performance(res):
    o, ch, perf = res.config.operating, res.config.chamber, res.perf
    g = float(perf.gamma_chamber)
    R = RU / float(perf.mw_chamber)
    Tc = float(perf.tc)
    eta = o.eta_cstar
    At = math.pi * res.contour.r_t ** 2
    M_e = mach_from_eps(ch.eps, g, True)
    pe_pc = p_over_p0(M_e, g)
    pa_pc = o.p_amb / o.pc
    cf_formula(g, ch.eps, pe_pc, 0.0)
    cf_sl = cf_formula(g, ch.eps, pe_pc, pa_pc)
    cs = cstar_formula(g, R, Tc)
    fac = []
    if o.finite_area:                       # heating the moving gas: momentum p + rho u^2 is constant along the cylinder, then isentropic
        from bsep_sim.engine.analysis import chamber_contraction
        Mc = mach_from_eps(chamber_contraction(res.config), g, False)
        r_p = (1.0 + g * Mc * Mc) * p_over_p0(Mc, g)
        cs, cf_sl, pe_pc = cs * r_p, cf_formula(g, ch.eps, pe_pc, pa_pc * r_p) / r_p, pe_pc / r_p
        fac = [_mk("Performance", "Mach number at the end of the chamber cylinder", "A/A* of the contraction ratio, subsonic root", {"contraction ratio": _v(chamber_contraction(res.config)), "gamma": _v(g)},
                   Mc, float(perf.chamber_mach), "-", "Within 2 %: chamber gamma held constant.", (0.98, 1.02)),
               _mk("Performance", "Stagnation-pressure loss of the finite-area combustor", "p_inj/p_0 - 1 = (1 + g M^2) (1 + (g-1)/2 M^2)^(-g/(g-1)) - 1", {"M": _v(Mc), "gamma": _v(g)},
                   r_p - 1.0, float(perf.pinj_over_pinf) - 1.0, "-", "Within 4 %: goes with the square of the Mach number above.", (0.96, 1.04))]
    if o.freeze_eps is not None and o.freeze_eps < ch.eps:
        fac += _frozen_part(res)
    from bsep_sim.engine.analysis import exit_pressure
    pe_sim = exit_pressure(res)
    from bsep_sim.thermochem import cea
    cobj, _, _ = cea._obj(o.ipa_dfh_source, o.fuel_T, cea.fuel_pressure(o.prop["fuel"], o.fuel_T, o.pc), o.ox_T, o.prop["ox_p"], o.prop["fuel"], o.prop["ox"])
    M_sim = float(cobj.get_MachNumber(Pc=o.pc * cea.PSIA_PER_PA, MR=o.of, eps=ch.eps, frozen=1 if o.frozen else 0))
    if o.freeze_eps is not None:
        from bsep_sim.thermochem import expansion
        M_sim = expansion.products(res.config)["stations"][2]["mach"]
    lo_, hi_ = 1.02, 1.6                    # constant gamma that reproduces CEA's pe/pc at this area ratio (bisection)
    for _ in range(100):
        gm = 0.5 * (lo_ + hi_)
        if p_over_p0(mach_from_eps(ch.eps, gm, True), gm) > pe_sim / o.pc:
            lo_ = gm
        else:
            hi_ = gm
    g_eff = 0.5 * (lo_ + hi_)
    shared = {"gamma (CEA chamber)": _v(g), "molecular weight (CEA chamber)": _v(float(perf.mw_chamber), "g/mol"),
              "R = 8314.46 / MW": _v(R, "J/(kg K)"), "Tc (CEA, ideal)": _v(Tc, "K"), "Pc": _v(o.pc / 1e5, "bar"),
              "area ratio": _v(ch.eps)}
    S = "Performance"
    chk = [
        _mk(S, "Characteristic velocity c* (ideal)", "c* = sqrt(R Tc) / Gamma(gamma), Gamma = sqrt(g) (2/(g+1))^((g+1)/(2(g-1)))",
            {k: v for k, v in shared.items() if k in ("gamma (CEA chamber)", "R = 8314.46 / MW", "Tc (CEA, ideal)")},
            cs, float(perf.cstar), "m/s",
            "Within 3 %: a perfect gas with the chamber gamma ignores the change of composition and gamma between the "
            "chamber and the throat that CEA's equilibrium throat state includes.", (0.97, 1.03),
            why="constant chamber gamma against CEA's shifting-equilibrium throat state"),
        _mk(S, "Propellant mass flow", "mdot = Pc At / (eta_c* c*)  with c* from the line above",
            {"Pc": shared["Pc"], "throat radius (sizing result)": _v(res.contour.r_t * 1e3, "mm"),
             "eta_c* (input)": _v(eta), "c* (hand, above)": _v(cs, "m/s")},
            o.pc * At / (eta * cs), res.mdot, "kg/s",
            "Within 3 %: the sim sizes the throat from thrust, so this checks the throat size and c* together. "
            "The error is the c* error above.", (0.97, 1.03),
            why="inherited from the c* difference"),
        _mk(S, "Sea-level thrust coefficient (isentropic)",
            "Cf = sqrt(2g^2/(g-1) (2/(g+1))^((g+1)/(g-1)) [1-(pe/pc)^((g-1)/g)]) + (pe-pa)/pc eps,  pe/pc from M_e",
            {"gamma": shared["gamma (CEA chamber)"], "area ratio": shared["area ratio"],
             "M_e from A/A*": _v(M_e), "pe/pc": _v(pe_pc), "pa/pc": _v(pa_pc)},
            cf_sl, res.cf_amb, "-",
            "Within 3 %: constant-gamma isentropic Cf against CEA's shifting expansion (a few percent is the textbook "
            "scatter between frozen/constant-gamma and equilibrium).", (0.97, 1.03),
            why="constant chamber gamma against shifting-equilibrium expansion"),
        _mk(S, "Thrust", "F = Cf Pc At  (hand Cf, eta_c* enters only through mdot)",
            {"Cf (hand)": _v(cf_sl), "Pc": shared["Pc"], "At": _v(At * 1e6, "mm2")},
            cf_sl * o.pc * At, res.thrust, "N",
            "Within 3 %: same Cf error as above.", (0.97, 1.03), why="inherited from the Cf difference"),
        _mk(S, "Sea-level specific impulse", "Isp = eta_c* c* Cf / g0",
            {"eta_c*": _v(eta), "c* (hand)": _v(cs, "m/s"), "Cf (hand)": _v(cf_sl)},
            eta * cs * cf_sl / G0, res.isp_sl, "s",
            "Within 4 %: c* and Cf errors, which partly cancel.", (0.96, 1.04), why="inherited from c* and Cf"),
        _mk(S, "Nozzle exit pressure", "pe = Pc (1 + (g-1)/2 M_e^2)^(-g/(g-1)),  M_e from the area ratio",
            {"gamma": shared["gamma (CEA chamber)"], "area ratio": shared["area ratio"], "M_e": _v(M_e),
             "Pc": shared["Pc"]},
            pe_pc * o.pc, pe_sim, "Pa",
            "Within 6 %: expansion at the chamber gamma against CEA's p_c/p_e. The exponent of the pressure ratio "
            "is sensitive to gamma (6 % in pe for 0.02 in gamma at this area ratio).", (0.94, 1.06),
            why=f"constant chamber gamma {g:.4f}. The constant gamma that reproduces CEA's pe is {g_eff:.4f} (the expansion cools and recombines, raising the effective gamma)"),
        _mk(S, "Nozzle exit Mach number", "A/A* = (1/M) [2/(g+1) (1 + (g-1)/2 M^2)]^((g+1)/(2(g-1))), solved for M",
            {"gamma": shared["gamma (CEA chamber)"], "area ratio": shared["area ratio"]},
            M_e, M_sim, "-",
            "Within 2 %: same gamma sensitivity, weaker than pressure.", (0.98, 1.02),
            why=f"constant chamber gamma. At the effective gamma {g_eff:.4f} the hand Mach is {mach_from_eps(ch.eps, g_eff, True):.3f}"),
    ]
    return chk + fac


def _frozen_part(res):
    """Vacuum Isp with a freeze point: constant-gamma flow of the frozen gas from the freeze area ratio to the exit."""
    from bsep_sim.thermochem import cea, expansion
    o, ch, perf = res.config.operating, res.config.chamber, res.perf
    pn = o.pc / perf.pinj_over_pinf
    f = expansion.frozen_from(pn, o.of, o.freeze_eps, ch.eps, o.ipa_dfh_source, o.fuel_T, o.prop)
    c = cea._obj(o.ipa_dfh_source, o.fuel_T, cea.fuel_pressure(o.prop["fuel"], o.fuel_T, o.pc), o.ox_T, o.prop["ox_p"], *(o.prop[k] for k in ("fuel", "ox")))[0]
    kw = dict(Pc=pn * cea.PSIA_PER_PA, MR=o.of, eps=max(o.freeze_eps, 1.01))
    cp = float((c.get_Throat_Transport if o.freeze_eps == 1.0 else c.get_Exit_Transport)(**kw, frozen=1)[0]) * 4186.8      # CEA frozen cp at the freeze point
    mw = float((c.get_Throat_MolWt_gamma if o.freeze_eps == 1.0 else c.get_exit_MolWt_gamma)(**kw)[0])
    R = RU / mw
    g = cp / (cp - R)
    G = pn / (float(perf.cstar) / perf.pinj_over_pinf)                  # throat mass flux
    p_f = pn / float(c.get_Throat_PcOvPe(Pc=kw["Pc"], MR=o.of) if o.freeze_eps == 1.0 else c.get_PcOvPe(**kw))
    u_f = G / o.freeze_eps * R * f.T_f / p_f
    M_f = max(u_f / math.sqrt(g * R * f.T_f), 1.0 + 1e-9)
    M_e = mach_from_eps(ch.eps / o.freeze_eps * _area_mach(M_f, g), g, True)
    T0 = f.T_f * (1 + 0.5 * (g - 1) * M_f ** 2)
    T_e = T0 / (1 + 0.5 * (g - 1) * M_e ** 2)
    u_e = M_e * math.sqrt(g * R * T_e)
    p_e = p_f * (T_e / f.T_f) ** (g / (g - 1))
    return [_mk("Performance", f"Vacuum specific impulse with the composition held from area ratio {o.freeze_eps:g}", "u_e and p_e of a constant-gamma gas from the freeze point,  Isp = u_e/g0 + p_e eps c*/(pc g0)",
                {"T at the freeze point": _v(f.T_f, "K"), "frozen gamma there (CEA)": _v(g), "M_f": _v(M_f), "M_e": _v(M_e), "T_e": _v(T_e, "K")},
                u_e / G0 + p_e * ch.eps / G / G0, float(perf.isp_vac), "s", "Within 1.5 %: the heat capacity of the frozen gas is held at its value at the freeze point.", (0.985, 1.015))]


def _geometry(res):
    ch, con = res.config.chamber, res.contour
    rt = con.r_t
    At = math.pi * rt ** 2
    rc = rt * math.sqrt(ch.contraction)
    re_ = rt * math.sqrt(ch.eps)
    th = math.radians(ch.theta_conv_deg)
    L_conv = (rc - rt) / math.tan(th)
    V_conv = math.pi * L_conv / 3.0 * (rc * rc + rc * rt + rt * rt)
    L_cyl = (ch.l_star * At - V_conv) / (math.pi * rc * rc)
    S = "Geometry"
    return [
        _mk(S, "Chamber radius from the stated contraction ratio", "r_c = r_t sqrt(contraction ratio)",
            {"throat radius": _v(rt * 1e3, "mm"), "contraction ratio": _v(ch.contraction)},
            rc * 1e3, float(con.r[0]) * 1e3, "mm", "Exact to 0.5 %: pure geometry.", (0.995, 1.005)),
        _mk(S, "Exit radius", "r_e = r_t sqrt(eps)",
            {"throat radius": _v(rt * 1e3, "mm"), "area ratio": _v(ch.eps)},
            re_ * 1e3, float(con.r[-1]) * 1e3, "mm", "Exact to 0.5 %: pure geometry.", (0.995, 1.005)),
        _mk(S, "Injector face to throat length from L*",
            "V_c = L* At,  V_c = pi r_c^2 L_cyl + frustum(r_c -> r_t, 30 deg half angle),  length = L_cyl + L_conv",
            {"L*": _v(ch.l_star, "m"), "At": _v(At * 1e6, "mm2"), "r_c": _v(rc * 1e3, "mm"),
             "convergent half angle": _v(ch.theta_conv_deg, "deg")},
            L_cyl + L_conv, -con.x_injector, "m",
            "Within 10 %: a straight cone for the convergent section ignores the throat and chamber-junction arcs "
            "(radii 4.0 r_t and 1.0 r_t), which change the volume by a few percent.", (0.9, 1.1),
            why="arcs at the throat and chamber junction replaced by a straight cone"),
        _mk(S, "Chamber gas volume", "V_c = L* At",
            {"L*": _v(ch.l_star, "m"), "At": _v(At * 1e6, "mm2")},
            ch.l_star * At * 1e6, con.chamber_volume() * 1e6, "cm3",
            "Within 1 %: the sim builds the cylinder length from L*, so this checks that the built contour returns the "
            "L* it was asked for.", (0.99, 1.01)),
        _mk(S, "Printed height", "height = sum of the contour segment lengths + 10 mm depowdering base + 8 mm injector flange + 0.3 mm stock",
            {"segments": _v(len(con.segments)), "base + flange + stock": _v(18.3, "mm")},
            sum(b_ - a_ for _, a_, b_ in con.segments) * 1e3 + 18.3, (con.x_exit - con.x_injector) * 1e3 + 18.3, "mm",
            "Exact to 0.5 %: the segments tile the contour from the injector face to the exit, so this checks the sum "
            "against the end points. The 18.3 mm allowance is the 10 mm depowdering base, 8 mm injector flange and 0.3 mm stock.", (0.995, 1.005)),
    ]


def _moc(res):
    """Hand calcs for a method-of-characteristics bell (chamber.divergent: tic). Bands written before the comparison."""
    ch, sm = res.config.chamber, res.summary
    if ch.divergent != "tic" or "moc_mach_design" not in sm:
        return []
    from bsep_sim.engine.analysis import moc_gamma
    from bsep_sim.geometry import moc
    S = "Nozzle (MOC bell)"
    g, M_D, th_T = round(moc_gamma(res.config), 5), float(sm["moc_mach_design"]), float(sm["moc_theta_arc_deg"])
    R1 = ch.r1_over_rt if ch.moc_start == "transonic" else None
    x, r, _, _, _, _ = moc.ideal(g, ch.r2_over_rt, round(M_D, 6), R1=R1)
    eps_ideal = r[-1] ** 2
    # throat flow over the 1-D value: the leading term of the discharge series by hand, or uniform flow at Mach 1.01
    cd = 1 - (g + 1) / (96 * (1 + R1) ** 2) if R1 else 1 / moc.area_ratio(moc.M0, g)
    target = eps_ideal / cd
    M_hand = brentq(lambda M: moc.area_ratio(M, g) - target, 1.01, 30.0)
    out = [_mk(S, "Design Mach number of the ideal contour",
               "A/A*(M) = (r_E/r_t)^2 / Cd: uniform flow at M_D across the ideal exit carries the throat mass flow, Cd = 1 - (g+1)/(96 (1+R)^2)",
               {"gamma": _v(g), "ideal exit radius / r_t": _v(r[-1]), "Cd at the start of the net": _v(cd)},
               M_hand, M_D, "-",
               "Within 0.3 %: the net's mass check is within 0.4 % in area, about 0.1 % in Mach at M 3.", (0.997, 1.003))]
    con = res.contour
    xe = con.x[-6:]
    th_e = math.atan((con.r[-1] - con.r[-6]) / (xe[-1] - xe[0]))
    lam = float(sm.get("moc_lambda_div", sm.get("lambda_div")))
    out.append(_mk(S, "Divergence efficiency of the cut contour",
                   "lambda = (1 + cos theta_e)/2, the cone formula at the exit lip angle theta_e (from the contour's last points)",
                   {"exit wall angle": _v(math.degrees(th_e), "deg")},
                   0.5 * (1.0 + math.cos(th_e)), lam, "-",
                   "Within 0.5 %: the cone formula has the direction loss at the lip angle only. The MOC also has the uneven exit Mach "
                   "of a cut contour, and its own grid error is about 0.1 %.", (0.995, 1.005)))
    a = math.sqrt((g + 1) / (g - 1))
    nu = math.degrees(a * math.atan(math.sqrt((M_D ** 2 - 1) / a ** 2)) - math.atan(math.sqrt(M_D ** 2 - 1)))
    out.append(_mk(S, "Wall angle at the end of the throat arc (upper bound)",
                   "theta_max <= nu(M_D)/2, the planar minimum-length nozzle. An axisymmetric nozzle turns less, and a throat arc less again",
                   {"Prandtl-Meyer angle at M_D": _v(nu, "deg")},
                   nu / 2.0, th_T, "deg",
                   "This is a bound. Hand/sim must be at least 1 (the sim inside the planar bound) and under 2.5.", (1.0, 2.5)))
    return out


def _nozzle(res):
    o, ch, perf = res.config.operating, res.config.chamber, res.perf
    g = float(perf.gamma_chamber)
    M_e = mach_from_eps(ch.eps, g, True)
    pe = p_over_p0(M_e, g) * o.pc
    S = "Nozzle"
    out = []
    if "psep_over_pa" in res.summary:
        psep_sim = res.summary["psep_over_pa"] * o.p_amb
        out.append(_mk(S, "Flow-separation pressure", "Summerfield: p_sep = 0.4 p_a",
                       {"ambient pressure": _v(o.p_amb / 1e3, "kPa")}, 0.4 * o.p_amb, psep_sim, "Pa",
                       "Within 25 %: the criteria differ by this much between sources (Summerfield is a single "
                       "number from cones, the sim uses Schmucker (1.88 M - 1)^-0.64, held-out scatter 23-26 %).",
                       (0.75, 1.25), why="a different empirical criterion (constant 0.4 against Schmucker's Mach-dependent value)"))
        out.append(_mk(S, "Exit pressure over separation pressure (attached if above 1)",
                       "pe / (0.4 p_a), pe from the area ratio (hand)",
                       {"pe (hand)": _v(pe / 1e3, "kPa"), "ambient pressure": _v(o.p_amb / 1e3, "kPa")},
                       pe / (0.4 * o.p_amb), res.summary["pe_over_psep"], "-",
                       "Same sign of the verdict and within 25 %: both say attached when above 1.", (0.75, 1.25),
                       why="Summerfield 0.4 against Schmucker's criterion, and the pe difference above"))
    if "cd_inviscid" not in res.summary:            # throat too sharp for the series
        return out
    R = ch.r1_over_rt
    cd1 = 1.0 - (g + 1.0) / (96.0 * (1.0 + R) ** 2)
    out.append(_mk(S, "Throat discharge coefficient", "Cd = 1 - (g+1) / (96 (1+R)^2),  R = throat curvature radius / r_t (Kliegel-Levine toroidal series, leading term)",
                   {"gamma": _v(g), "R = r1/r_t": _v(R)}, cd1, res.summary["cd_inviscid"], "-",
                   "Within 0.3 % for R of 1.5 or more: the leading term of the toroidal series against the sim's three-term "
                   "series. The neglected terms are 0.2 % at R = 1.5, 0.4 % at R = 1 and 0.6 % at R = 0.7.", (0.997, 1.003),
                   why=("R below 1.5: the second and third terms of the toroidal series are above 0.3 % and the hand calc keeps only the first" if R < 1.5 else "")))
    return out


def _stability(res):
    from bsep_sim.stability import acoustics, chug
    from bsep_sim.thermochem import cea
    o, ch, perf, con = res.config.operating, res.config.chamber, res.perf, res.contour
    g, MW, Tc = float(perf.gamma_chamber), float(perf.mw_chamber), float(perf.tc)
    c = math.sqrt(g * RU / MW * Tc)
    D = 2.0 * float(con.r[0])
    L = -con.x_injector
    c_sim = acoustics.sound_speed_gamma(g, MW / 1e3, Tc)
    inp = {"gamma": _v(g), "MW": _v(MW, "g/mol"), "Tc (ideal)": _v(Tc, "K"), "chamber diameter": _v(D * 1e3, "mm"),
           "injector-to-throat length": _v(L * 1e3, "mm"), "c = sqrt(g R Tc)": _v(c, "m/s")}
    S = "Stability"
    out = [
        _mk(S, "First tangential mode (1T)", "f = 1.8412 c / (pi D)", inp, 1.8412 * c / (math.pi * D),
            acoustics.f_transverse(c_sim, D, "1T"), "Hz",
            "Within 0.5 %: rigid-wall cylinder. The 1.8412 root of J1' is tabulated.", (0.995, 1.005)),
        _mk(S, "First longitudinal mode (1L)", "f = c / (2 L)", inp, c / (2.0 * L), acoustics.f_longitudinal(c_sim, L),
            "Hz", "Within 0.5 %: closed-closed tube of the stated length.", (0.995, 1.005)),
    ]
    f = res.config.feed
    if f is not None:
        nu = chug.dlncstar_dlnR(o.of, lambda of: cea.performance(o.pc, of, ch.eps, o.ipa_dfh_source, frozen=o.frozen,
                                                                 fuel_T=o.fuel_T, **o.prop).cstar)
        gn = chug.gains(f.dp_inj_over_pc_ox, f.dp_inj_over_pc_fuel, o.of, nu=nu)
        x_o, x_f = f.dp_inj_over_pc_ox, f.dp_inj_over_pc_fuel
        hand = 0.5 / x_o * (o.of / (1 + o.of)) + 0.5 / x_f * (1.0 / (1 + o.of))
        out.append(_mk(S, "Chug gain sum |A_o| + |B_f| (unconditional stability needs < 1)",
                       "with injector flow exponents 1/2 and the c* slope terms cancelling: A_o + B_f = (1/2)[R/(R+1)/x_o + 1/(R+1)/x_f] (Wenzel-Szuch)",
                       {"dP_inj/Pc, ox": _v(x_o), "dP_inj/Pc, fuel": _v(x_f), "O/F": _v(o.of)},
                       hand, abs(gn.A_o) + abs(gn.B_f), "-",
                       "Within 5 %: the c* slope terms cancel exactly only in the sum of signed gains. Equal when both "
                       "gains are positive.", (0.95, 1.05),
                       why="a gain changes sign (c* slope term larger than its share), so |A|+|B| exceeds A+B"))
    return out


def _hot_gas(res, gas, st):
    S = "Hot gas side"
    i_t = _station_idx(st, 0.0)
    i_b = _station_idx(st, 0.5 * (res.contour.x_injector + res.contour.segments[0][2]))
    out = []
    for tag, i in (("throat", i_t), ("barrel", i_b)):
        x, Twg, q_sim = float(st["x"][i]), float(st["T_wg"][i]), float(st["q"][i])
        r = float(res.contour.radius(x))
        eps = (r / res.contour.r_t) ** 2
        M = mach_from_eps(eps, gas.g, x > 0) if eps > 1 + 1e-12 else 1.0
        extra = {}
        if gas.ratio is not None:
            extra["CFD ratio h/Bartz at x/r_t (table)"] = _v(float(np.interp(x / gas.rt, *gas.ratio)))
        if gas.R_dep:
            extra["deposit t/k"] = _v(gas.R_dep * 1e4, "1e-4 m2 K/W")
        if gas.rad is not None:
            extra["radiation q (Kirchberger)"] = _v(gas.q_rad(x) / 1e6, "MW/m2")
        out.append(_mk(S, f"Gas-side heat flux at the {tag} station (x = {x * 1e3:.1f} mm)",
                       "h = [0.026/D^0.2 (mu^0.2 cp/Pr^0.6)0 (pc g/c*)^0.8 (D/rc)^0.1] (A*/A)^0.9 sigma x ratio,  q = h (T0 - Ts)"
                       + (", Ts from h (T0 - Ts) = (Ts - Twg) t/k" if gas.R_dep else "") + (" + q_rad" if gas.rad is not None else ""),
                       {"D (throat diameter)": _v(gas.D * 1e3, "mm"), f"r_c (throat curvature, {gas.Rc / gas.rt:g} r_t)": _v(gas.Rc * 1e3, "mm"),
                        "mu0, cp0, Pr0 (CEA frozen chamber)": f"{gas.mu:.4g} Pa s, {gas.cp:.5g} J/(kg K), {gas.pr:.4f}",
                        "pc g / c* = Pc/(eta c*)": _v(gas.G, "kg/(m2 s)"), "local A/A*": _v(eps), "local Mach": _v(M),
                        "T0 = Tc eta_c*^2": _v(gas.T0, "K"), "wall T (sim station)": _v(Twg, "K"),
                        "C (Bartz constant x gas-side scale)": _v(gas.C), **extra},
                       gas.q(x, Twg) / 1e6, q_sim / 1e6, "MW/m2",
                       "Within 3 %: the same equation implemented separately. Differences can only come from an "
                       "implementation or input mismatch.", (0.97, 1.03)))
    return out


def _cooling(res, gas, st, circ):
    from bsep_sim.heat import regen as _regen   # noqa: F401  (only to make the IPA/O2 property classes importable)
    k, cool = circ["cfg"], circ["cool"]
    S = "Cooling"
    out = []
    Q_sim = float(circ["Q"])
    Q4, rows4 = _heat_zones(res, gas, st, 1)
    Q40, _ = _heat_zones(res, gas, st, 10)
    out.append(_mk(S, "Total heat into the coolant (4 zones)",
                   "Q = sum over cylinder, cone, throat arcs, divergent of q(mid zone) x wetted area (frustum 2 pi r_mean slant)",
                   {f"zone {j + 1} q, area": f"{q / 1e6:.3g} MW/m2, {a * 1e4:.3g} cm2" for j, (_, _, q, a) in enumerate(rows4)},
                   Q4 / 1e3, Q_sim / 1e3, "kW",
                   "Within 25 %: four midpoint zones on a profile that peaks at the throat well above the barrel level "
                   "cannot do better.", (0.75, 1.25),
                   why=f"4 zones are too coarse for a peaked profile: the same hand formula on 40 zones gives {Q40 / 1e3:.1f} kW "
                       f"(ratio {Q40 / Q_sim:.3f})"))
    dT_sim = circ["T_out"] - k.T_in
    Tm = 0.5 * (circ["T_out"] + k.T_in)
    pm = float(np.mean(st["p"]))
    cp_m = cool.state_Tp(Tm, pm).cp
    h_in, h_out = cool.state_Tp(k.T_in, pm).h, cool.state_Tp(circ["T_out"], pm).h
    out.append(_mk(S, "Coolant temperature rise", "dT = Q / (mdot cp),  cp at the mean of inlet and outlet temperature",
                   {"Q (sim total)": _v(Q_sim / 1e3, "kW"), "mdot": _v(circ["mdot"], "kg/s"),
                    "cp at mean T and p": _v(cp_m, "J/(kg K)"), "inlet T": _v(k.T_in, "K")},
                   Q_sim / (circ["mdot"] * cp_m), dT_sim, "K",
                   "Within 15 %: cp of IPA changes strongly up to the near-critical outlet, so one cp at the mean "
                   "temperature is only a rough average.", (0.85, 1.15),
                   why=f"cp varies strongly with temperature. The enthalpy-based value dh/dT = {(h_out - h_in) / dT_sim:.0f} J/(kg K) "
                       f"gives dT = {Q_sim / (circ['mdot'] * (h_out - h_in) / dT_sim):.1f} K"))
    # stations: throat and hottest
    i_t = _station_idx(st, 0.0)
    i_h = int(np.argmax(st["T_wg"]))
    seen = []
    for tag, i in (("throat", i_t), ("hottest", i_h)):
        if i in seen:
            continue
        seen.append(i)
        b = _station_balance(res, gas, k, cool, st, i)
        sec, bs = b["sec"], b["b"]
        lab = f"{tag} station (x = {b['x'] * 1e3:.1f} mm)"
        if tag == "throat" or i != i_t:
            out.append(_mk(S, f"Dittus-Boelter coolant h at the {lab}", "Nu = 0.023 Re^0.8 Pr^0.4,  h = Nu k / Dh,  Re = (mdot/n)/(A) Dh/mu",
                           {"Dh": _v(sec["dh"] * 1e3, "mm"), "channel section": f"{sec['w_n'] * 1e3:.3g} x {sec['h'] * 1e3:.3g} mm, helix {k.helix_deg:g} deg",
                            "bulk T, p (sim station)": f"{b['Tb']:.1f} K, {b['p'] / 1e5:.1f} bar",
                            "rho, mu, k, cp (IPA at that T, p)": f"{bs.rho:.0f}, {bs.mu:.3g}, {bs.k:.4f}, {bs.cp:.0f}",
                            "Re, Pr": f"{b['re']:.0f}, {b['pr']:.2f}"},
                           b["hc"], float(st["h_c"][i]), "W/(m2 K)",
                           "Within 5 %: same correlation. Differences come from the hydraulic diameter and area "
                           "(fillets and gable) and the property state.", (0.95, 1.05),
                           why="channel hydraulic diameter differs (teardrop gable and fillet perimeter vs hand formula)"))
        for qty, key, unit, band, bs_txt in (("hot-wall temperature", "Twg", "K", (0.96, 1.04), "wall temperatures"),
                                             ("coolant-side wall temperature", "Twc", "K", (0.93, 1.07), "wall temperatures"),
                                             ("hot-wall heat flux", "q", "MW/m2", (0.92, 1.08), "heat flux")):
            simv = {"Twg": st["T_wg"][i], "Twc": st["T_wc"][i], "q": st["q"][i] / 1e6}[key]
            hv = b[key] / (1e6 if key == "q" else 1.0)
            out.append(_mk(S, f"{qty.capitalize()} from three series resistances, {lab}",
                           "q = (T0 - Tb) / (1/hg + t/k + 1/(hc (w + 2 eta h)/p_g)),  Bartz hg(Twg), plane wall, fin eta = tanh(mL)/mL"
                           + (". Gas side with deposit and radiation as above, solved for Twg by bisection" if (gas.R_dep or gas.rad is not None) else ""),
                           {"T0": _v(gas.T0, "K"), "bulk T": _v(b["Tb"], "K"), "hg (Bartz at Twg)": _v(b["hg"], "W/(m2 K)"),
                            "t, k (liner at mean T)": f"{sec['t'] * 1e3:.2f} mm, {b['k']:.1f} W/(m K)",
                            "hc (Dittus-Boelter, above)": _v(b["hc"], "W/(m2 K)"), "fin eta": _v(b["eta"], digits=3)},
                           hv, float(simv), unit,
                           f"Within {int((band[1] - 1) * 100)} %: same equations in plane-wall form. The sim uses the cylindrical "
                           "wall (about 5 % smaller wall drop), the same fin model and the same Dittus-Boelter h.", band,
                           why="plane wall in place of the cylindrical wall, and the teardrop channel perimeter"))
    # liner conductivity actually used against the sim's own flag
    i = i_h
    Tmean = 0.5 * (float(st["T_wg"][i]) + float(st["T_wc"][i]))
    k_used = res.liner.conductivity(Tmean)
    hi = res.liner.T_range[1]
    if Tmean > hi:
        out.append(_mk(S, "Liner conductivity at the hottest wall mean temperature (the sim flags 'end value held')",
                       "k(T_edge): the value at the top of the data span, which is what the flag text says is used",
                       {"mean wall T": _v(Tmean, "K"), "top of the conductivity data": _v(hi, "K"),
                        "source": "Sweet et al. 1987, k = 11.45 + 1.156e-2 Tc + 7.72e-6 Tc^2, data to 720 C"},
                       res.liner.conductivity(hi), k_used, "W/(m K)",
                       "Within 2 %: the engine flag says the end value is held outside the data (analysis.py screen()).",
                       (0.98, 1.02),
                       why="", guess="the code evaluates the fitted quadratic beyond its data (materials/liner.py Liner.conductivity "
                                     "passes allow_extrapolation=True for IN718) while the flag says the end value is held"))
    dp_h, dp_f, dp_a, srows = _segments(res, k, st)
    dp_fine = _segments(res, k, st, subdiv=8)[0]
    dp_sim = circ["p_in"] - circ["p_out"]
    out.append(_mk(S, f"Jacket pressure drop ({len(srows)} segments)",
                   "dp = sum [ L (g_a + 4 g_mid + g_b)/6 + G (u_out - u_in) ],  g = f G^2/(2 rho Dh),  L = arc length / cos(helix), f from Haaland "
                   "(rough: von Karman limit)",
                   {"segments (x_a -> x_b mm: path L mm, mid-segment Dh mm, Re, f)": ", then ".join(
                       f"{r['xa'] * 1e3:.0f}->{r['xb'] * 1e3:.0f}: {r['L'] * 1e3:.0f}, {r['dh'] * 1e3:.2f}, {r['re']:.0f}, {r['f']:.4f}" for r in srows),
                    "helix angle": _v(math.degrees(_helix(k, res.contour, 0.0)), "deg"),
                    "roughness": ("Ra by print orientation (face angles by vectors) -> ks = 18 Ra - 0.05 Dh" if k.roughness_orientation else
                                  f"Ra {k.ra * 1e6:.1f} um -> ks = 18 Ra - 0.05 Dh" if k.ra is not None else f"{k.roughness * 1e6:.1f} um"),
                    "friction / acceleration parts": f"{dp_f / 1e5:.3f} / {dp_a / 1e5:.3f} bar"},
                   dp_h / 1e5, dp_sim / 1e5, "bar",
                   f"Within 15 %: Simpson's rule on {len(srows)} segments, explicit friction law against "
                   "Colebrook, straight chords for the arc length.", (0.85, 1.15),
                   why="coarse segments and an explicit friction law on a channel whose density and area change strongly. The same "
                       f"formula with each segment split in 8 gives {dp_fine / 1e5:.3f} bar (ratio {dp_fine / dp_sim:.3f})"))
    return out


def _structures(res, gas, st, circ):
    from bsep_sim.structures import chamber_wall as cw
    k = circ["cfg"]
    s = res.config.structures
    S = "Structures"
    if s is None:
        return []
    i = int(np.argmax(st["T_wg"]))
    x, Twg, Twc, p_c = float(st["x"][i]), float(st["T_wg"][i]), float(st["T_wc"][i]), float(st["p"][i])
    sec = section(k, res.contour, x)
    g = gas.g
    eps = max((sec["r"] / res.contour.r_t) ** 2, 1.0)
    M = mach_from_eps(eps, g, x > 0) if eps > 1 + 1e-12 else 1.0
    p_g = res.config.operating.pc * p_over_p0(M, g)
    dp = p_c - p_g
    try:
        ws = cw.wall_stress(p_coolant=p_c, p_gas=p_g, T_wg=Twg, T_wc=Twc, t=sec["t"], ell=sec["w_n"], w=sec["land_n"],
                            r=sec["r"], T_closeout=float(st["T_b"][i]), T_start=s.T_start,
                            modulus_condition=s.modulus_condition, expansion_condition=s.expansion_condition,
                            tensile_condition=s.tensile_condition, allow_extrapolation=True,
                            t_closeout=s.closeout_thickness, h=sec["h"])
    except ValueError:
        return []
    E, nu, al = ws.E, ws.nu, ws.alpha
    k_wall = res.liner.conductivity(0.5 * (Twg + Twc))
    q = float(st["q"][i])
    dT_hand = q * sec["t"] / k_wall
    lab = f"hottest station (x = {x * 1e3:.1f} mm)"
    out = [
        _mk(S, f"Thermal-gradient stress, {lab}", "sigma = E alpha dT / (2 (1 - nu)),  dT = q t / k",
            {"E, nu, alpha (sim's table values at the mean wall T)": f"{E / 1e9:.1f} GPa, {nu:.3f}, {al * 1e6:.2f} 1/MK",
             "q": _v(q / 1e6, "MW/m2"), "t": _v(sec["t"] * 1e3, "mm"), "k at mean wall T": _v(k_wall, "W/(m K)"),
             "dT = q t/k": _v(dT_hand, "K")},
            E * al * dT_hand / (2.0 * (1.0 - nu)) / 1e6, ws.sigma_thermal / 1e6, "MPa",
            "Within 10 %: the sim uses dT = Twg - Twc from the cylindrical wall march. The hand dT uses a plane wall.",
            (0.9, 1.1), why="plane-wall dT against the cylindrical wall"),
        _mk(S, f"Channel-span pressure bending (clamped strip), {lab}", "sigma = 6 M / t^2,  M = dp l^2 / 12 at the rib root  ->  dp l^2 / (2 t^2)",
            {"dp = coolant p - isentropic gas static p": _v(dp / 1e5, "bar"), "span l (channel width, normal)": _v(sec["w_n"] * 1e3, "mm"),
             "t": _v(sec["t"] * 1e3, "mm")},
            abs(dp) * sec["w_n"] ** 2 / (2.0 * sec["t"] ** 2) / 1e6, ws.sigma_bend_root / 1e6, "MPa",
            "Within 3 %: same clamped-beam result. Only the gas static pressure differs.", (0.97, 1.03)),
        _mk(S, f"Hoop stress (thin tube form), {lab}", "sigma = dp r / t",
            {"dp": _v(dp / 1e5, "bar"), "r (hot-wall radius)": _v(sec["r"] * 1e3, "mm"), "t": _v(sec["t"] * 1e3, "mm")},
            abs(dp) * sec["r"] / sec["t"] / 1e6, abs(ws.sigma_hoop_tube) / 1e6, "MPa",
            "Within 3 %: thin-cylinder formula.", (0.97, 1.03)),
    ]
    if s.closeout_thickness is not None:
        from bsep_sim.structures import allowables as al_
        ae = True
        t0 = s.T_start
        ts = lambda T: al_.thermal_strain(T, ae, s.expansion_condition) - al_.thermal_strain(t0, ae, s.expansion_condition)  # noqa: E731
        Tm, To = 0.5 * (Twg + Twc), float(st["T_b"][i])
        A_l, A_r, A_c = sec["t"] * (sec["w_n"] + sec["land_n"]), sec["land_n"] * sec["h"], s.closeout_thickness * (sec["w_n"] + sec["land_n"])
        e_l, e_r, e_c = ts(Tm), ts(0.5 * (Twc + To)), ts(To)
        e0 = (A_l * e_l + A_r * e_r + A_c * e_c) / (A_l + A_r + A_c)
        out.append(_mk(S, f"Closeout-restraint membrane stress in the liner, {lab}",
                       "liner, ribs and closeout share one mean strain: e0 = sum A e / sum A,  sigma = E/(1-nu) (e0 - e_liner)",
                       {"areas liner / rib / closeout": f"{A_l * 1e6:.2f} / {A_r * 1e6:.2f} / {A_c * 1e6:.2f} mm2",
                        "mean thermal strain liner / rib / closeout (expansion table, from T_start)": f"{e_l:.4g} / {e_r:.4g} / {e_c:.4g}"},
                       E / (1.0 - nu) * (e0 - e_l) / 1e6, ws.sigma_mismatch / 1e6, "MPa",
                       "Within 5 %: same compatibility argument. This is the term that was left out of the plain gradient formula.",
                       (0.95, 1.05)))
    return out


def slab_surface(Bi, Fo, terms=60):
    """(T_surface - T0)/(T_gas - T0) of a plane wall heated by convection on one face and insulated on the other: series of zeta tan(zeta) = Bi."""
    th = 0.0
    for n in range(terms):
        lo, hi = n * math.pi + 1e-12, (n + 0.5) * math.pi - 1e-12
        for _ in range(80):
            z = 0.5 * (lo + hi)
            lo, hi = (z, hi) if z * math.tan(z) < Bi else (lo, z)
        th += 4.0 * math.sin(z) / (2.0 * z + math.sin(2.0 * z)) * math.cos(z) * math.exp(-z * z * Fo)
    return 1.0 - th


def _uncooled(res):
    """Chamber without a jacket (bsep_sim/heat/uncooled.py): plane-wall series, radiation balance by iteration, char depth in SI units."""
    o = getattr(res, "uncooled", None)
    if o is None:
        return []
    u, S = res.config.uncooled, "Chamber without a jacket"
    if o["concept"] == "ablative":
        # SP-125 equation 4-36 with its sample constants converted to SI beforehand: k 0.7327 W/(m K), rho 1688.5 kg/m3, cp 1591 J/(kg K), Lp 1.5956 MJ/kg, Td 811.1 K
        g = 0.3 * 0.41 * 1591.0
        hand = 1.05 * math.sqrt(2.0 * 0.7327 * u.burn / (g * 1688.5) * math.log(1.0 + g * (o["T_aw"] - 811.1) / 1.5956e6)) * (res.config.operating.pc / 6.894757e5) ** 0.4
        return [_mk(S, "Char depth of the ablative wall", "a = 1.05 [2 k t/(Rr Rv cp rho) ln(1 + Rr Rv cp (Taw - Td)/Lp)]^0.5 (Pc/6.895 bar)^0.4 in SI units",
                    {"T_aw": _v(o["T_aw"], "K"), "t": _v(u.burn, "s"), "Pc": _v(res.config.operating.pc / 1e5, "bar")}, hand * 1e3, o["char"] * 1e3, "mm",
                    "Within 0.5 %: the same equation in other units.", (0.995, 1.005))]
    if not _gas_hand_ok(res):
        return []
    gas = _Gas(res)
    i = int(np.argmin(np.abs(o["x"])))
    x, r, t, w = float(o["x"][i]), float(o["r"][i]), float(o["thickness"][i]), o["wall"]
    if o["concept"] == "radiation":
        T, sb = 1500.0, 5.670374e-8
        for _ in range(400):                        # T_outer from the flux, T_bore from the wall drop, damped
            q = gas.q(x, T)
            To = (q * r / (r + t) / (u.emissivity * sb) + 293.15 ** 4) ** 0.25
            T += 0.2 * (To + q * t / float(w.k(np.array(0.5 * (T + To)))) - T)
        return [_mk(S, "Bore temperature of the radiation-cooled wall at the throat", "q(T) r/(r + t) = eps sigma (T_o^4 - T_amb^4), T = T_o + q t/k", {"eps": _v(u.emissivity), "q": _v(q / 1e6, "MW/m2"), "T_o": _v(To, "K")},
                    T, float(o["T_hot"][i]), "K", "Within 2 %: plane wall in place of the cylinder.", (0.98, 1.02))]
    Ts, T0 = 900.0, u.T_start
    for _ in range(60):
        Tm = 0.5 * (Ts + T0)
        k, cp = float(w.k(np.array(Tm))), float(w.cp(np.array(Tm)))
        Tq = T0 + 0.8 * (Ts - T0)                     # the surface spends most of the fire near its end temperature
        h = gas.q(x, Tq) / (gas.T0 - Tq)
        Ts += 0.5 * (T0 + (gas.T0 - T0) * slab_surface(h * t / k, k * u.burn / (w.rho * cp * t * t)) - Ts)
    if u.emissivity:
        return []
    # the cylinder holds more metal per bore area than the plane wall: capacity factor 1 + t/(2 r) once the heat has crossed the wall
    note = f"wall {t * 1e3:.1f} mm on a {r * 1e3:.1f} mm bore: a cylinder spreads the heat into {1 + t / (2 * r):.2f} times the metal of a plane wall, so the plane-wall value is high"
    Fo = k * u.burn / (w.rho * cp * t * t)
    c = 1.0 + min(math.sqrt(math.pi * Fo) * 0.5, 1.0) * t / (2.0 * r)          # share of the wall that has taken up heat
    hand = T0 + (gas.T0 - T0) * slab_surface(h * t / k / math.sqrt(c), Fo)
    return [_mk(S, "Bore temperature of the heat-sink wall at the throat at the end of the burn", "plane wall, convection on one face: series of zeta tan(zeta) = Bi, properties at the mean of start and end temperature, metal of the cylinder by a factor 1 + t/(2r) on (k rho cp)",
                {"h": _v(h, "W/(m2 K)"), "k, cp at the mean T": f"{k:.1f}, {cp:.0f}", "Bi": _v(h * t / k), "Fo": _v(Fo)}, hand, float(o["T_hot"][i]), "K",
                "Within 8 %: constant properties and coefficient, and the cylinder by one factor.", (0.92, 1.08), why=note)]


def _fault_and_coating(res):
    """One channel with less flow, and the coated wall solved from the gas to the coolant, each without the run's own heat flux."""
    from types import SimpleNamespace
    circ = _circuit(res)
    cfg = res.config
    if circ is None or cfg.film is not None or (cfg.gas_side is not None and cfg.gas_side.model != "bartz"):
        return []
    S, out, k, cool, st = "Survival options", [], circ["cfg"], circ["cool"], _st(res)

    def balance(m_ratio, i, Tb):
        like = SimpleNamespace(config=cfg, contour=res.contour, liner=res.liner, circuits=[{**circ, "mdot": circ["mdot"] * m_ratio}])
        g = _Gas(res)
        if cfg.coating is not None:
            g.R_dep += cfg.coating.resistance
        return g, _station_balance(like, g, k, cool, dict(x=[float(st["x"][i])], T_b=[Tb], p=[float(st["p"][i])]), 0)
    if cfg.coating is not None:
        i = int(np.argmax(st["T_wg"]))
        g, b = balance(1.0, i, float(st["T_b"][i]))
        R = cfg.coating.resistance
        out.append(_mk(S, f"Metal hot face under the coating, hottest station (x = {b['x'] * 1e3:.1f} mm)", "series from gas to coolant: Bartz at the surface the gas touches, deposit, coating t/k, wall, fin and Dittus-Boelter, solved by bisection",
                       {"coating t/k": _v(R * 1e6, "mm2 K/W"), "T0": _v(g.T0, "K"), "q (hand)": _v(b["q"] / 1e6, "MW/m2")}, b["Twg"], float(st["T_wg"][i]), "K",
                       "Within 4 %: plane layers in place of cylinders, and no use of the run's heat flux.", (0.96, 1.04)))
        ts_sim = float(np.max(st["T_wg"] + st["q"] * R))
        j = int(np.argmax(st["T_wg"] + st["q"] * R))
        _, b = balance(1.0, j, float(st["T_b"][j]))
        out.append(_mk(S, "Coating surface temperature from the same series", "T_s = T_wg + q t/k, both from the hand balance", {"T_wg (hand)": _v(b["Twg"], "K"), "q (hand)": _v(b["q"] / 1e6, "MW/m2")},
                       b["Twg"] + b["q"] * R, ts_sim, "K", "Within 4 %: as above.", (0.96, 1.04)))
    rows = [r for r in getattr(res, "fault_rows", None) or [] if r["case"].startswith("flow loss") and r["faulty"]["T_wg_max"] == r["faulty"]["T_wg_max"]]
    if rows and cfg.channel_fault.circuit == 0:
        r, n = rows[-1], k.n_channels
        f = 1.0 - r["m_faulty_over_nom"] / r["m_others_over_nom"]
        m = n * (1.0 - f) / (n - f)
        out.append(_mk(S, f"Flow of the starved channel over the mean ({r['case'].split(' (')[0]})", "m_f/m = n (1 - f)/(n - f) from (1 - f) of the others and a fixed total", {"n": str(n), "f": _v(f)}, m, r["m_faulty_over_nom"], "-",
                       "Within 0.5 %: mass balance.", (0.995, 1.005)))
        i = int(np.argmin(np.abs(st["x"] - r["faulty"]["x_at_max"])))
        Tb = float(st["T_b"][i])
        g0, b0 = balance(1.0, i, Tb)
        q_ratio = 1.0
        for _ in range(8):                          # bulk temperature there: heat upstream over the smaller flow, heat scaled by the local flux
            g, b = balance(m, i, k.T_in + (Tb - k.T_in) * q_ratio / m)
            q_ratio = b["q"] / b0["q"]
        out.append(_mk(S, f"Hottest wall of the starved channel ({r['case'].split(' (')[0]}, x = {b['x'] * 1e3:.1f} mm)", "three series resistances with h_c ~ m^0.8 and T_b - T_in ~ q/m",
                       {"m_f/m": _v(m), "T_b": _v(b["Tb"], "K"), "q/q healthy": _v(q_ratio)}, b["Twg"], r["faulty"]["T_wg_max"], "K", "Within 4 %: one station, with the heat upstream scaled as the local flux.", (0.96, 1.04)))
        dT = (circ["T_out"] - k.T_in) * q_ratio / m
        out.append(_mk(S, f"Coolant temperature rise of the starved channel ({r['case'].split(' (')[0]})", "dT = dT healthy x (q/q healthy)/(m_f/m)", {"dT healthy": _v(circ["T_out"] - k.T_in, "K")}, dT, r["faulty"]["T_out"] - k.T_in, "K",
                       "Within 12 %: constant heat capacity between the two outlet temperatures.", (0.88, 1.12), why="the heat capacity of the coolant rises towards its critical point"))
    return out


def _thermal_options(res):
    """Hand calcs for the optional survival models (roughness, axial conduction screen, IPA decomposition, TBC). Each band is
    written before the comparison. Only rows whose option is on appear."""
    S = "Survival options"
    out = []
    rg = getattr(res, "rough_gas", None)
    if rg is not None:
        con = res.contour
        x = 0.0
        r = float(con.radius(x))
        d = 2.0 * r
        re_d = 4.0 * res.mdot / (math.pi * d * rg.mu0)
        f_s, f_r = friction_factor(re_d, 0.0), friction_factor(re_d, rg.ks_at(x) / d)
        n = 0.68 * rg.pr0 ** 0.215
        hand = min(f_r / f_s, 4.0) ** n
        ksp = rg.ks_at(x) * math.sqrt(f_r / 8.0) * re_d / d
        if rg.smooth_below != "none" and ksp < {"nikuradse_5": 5.0, "boldman_20": 20.0}[rg.smooth_below]:
            hand = 1.0
        out.append(_mk(S, "Rough-wall factor on the gas-side coefficient at the throat",
                       "F = (f_rough/f_smooth)^n, n = 0.68 Pr^0.215, f ratio <= 4. f by Haaland at Re_D = 4 mdot/(pi D mu0), ks/D. "
                       "Factor 1 below the smooth criterion",
                       {"mdot": _v(res.mdot, "kg/s"), "D = 2 r_t": _v(d * 1e3, "mm"), "mu0, Pr0": f"{rg.mu0:.4g} Pa s, {rg.pr0:.3f}",
                        "ks": _v(rg.ks_at(x) * 1e6, "um"), "Re_D": _v(re_d), "f_smooth, f_rough (Haaland)": f"{f_s:.4f}, {f_r:.4f}",
                        "ks+ (free stream)": _v(ksp)},
                       hand, rg.factor(x)[0], "-",
                       "Within 2 %: Haaland against Colebrook differs by under 1.5 % in f, which the exponent 0.63 shrinks. "
                       "The same equation set, so it checks the implementation only.", (0.98, 1.02)))
    ax = getattr(res, "axial", None)
    if ax is not None:
        o = np.argsort(res.regen.arrays()["x"])
        a = res.regen.arrays()
        x_, T_ = a["x"][o], a["T_wg"][o]
        w = np.abs(x_) <= 0.01
        j = int(np.argmax(np.where(w, T_, -np.inf)))
        j = min(max(j, 1), len(x_) - 2)
        s_ = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x_), np.diff(res.contour.radius(x_))))])
        h1, h2 = s_[j] - s_[j - 1], s_[j + 1] - s_[j]
        T2 = 2.0 * ((T_[j + 1] - T_[j]) / h2 - (T_[j] - T_[j - 1]) / h1) / (h1 + h2)
        st = _st(res)
        i = _station_idx(st, float(x_[j]))
        k_w = res.liner.conductivity(float(T_[j]))
        t_w = float(res.channels.wall(float(x_[j])))
        h_hand = float(st["q"][i]) / (res.gas.t_drive(float(x_[j])) - float(T_[j]))       # h_g ~ q/(T0 - Twg)
        U = float(st["q"][i]) / (float(T_[j]) - float(st["T_b"][i]))
        lam2 = k_w * t_w / (h_hand + U)
        hand = -lam2 * abs(T2) if T2 < 0 else 0.0
        sim = float(np.interp(x_[j], ax["x"], ax["d"]))
        out.append(_mk(S, f"Axial-conduction temperature change at the local throat peak (x = {x_[j] * 1e3:.1f} mm)",
                       "d = -lam^2 |T''|, lam^2 = k t / (h_g + U), h_g = q/(T0 - Twg), U = q/(Twg - Tb); T'' by 3-point difference on the march stations",
                       {"k, t (liner)": f"{k_w:.1f} W/(m K), {t_w * 1e3:.2f} mm", "T'' (3-point)": _v(T2, "K/m2"),
                        "h_g, U": f"{h_hand:.0f}, {U:.0f} W/(m2 K)", "lam": _v(math.sqrt(lam2) * 1e3, "mm")},
                       hand, sim, "K",
                       "Hand over sim between 1 and 2: the local formula (d'' neglected) over-states the reduction against the boundary-value "
                       "solution, and h_g = q/(T0 - Twg) omits the Bartz wall-temperature slope, so lam^2 is larger.", (1.0, 2.0),
                       why=("with a TBC layer the gas sees the surface of the coating, so the Bartz slope term the hand value omits "
                            "nearly vanishes, so h_g = q/(T0 - Twg) is no longer an under-estimate and only the boundary-value reduction remains"
                            if getattr(res.config, "coating", None) is not None else "")))
    dc = getattr(res, "decomposition", None)
    if dc is not None:
        c = res.circuits[0]
        a = c["legs"][0].arrays()
        o = np.argsort(a["x"])
        x_, u_, Tw = a["x"][o], a["velocity"][o], a["T_wc"][o]
        idx = np.linspace(0, len(x_) - 1, 9).astype(int)
        tot = 0.0
        for p, q in zip(idx[:-1], idx[1:]):
            Tm = 0.5 * (Tw[p] + Tw[q])
            th = 2.303 * 1.9872 * Tm
            k_ = 10 ** (14.0 - 57700.0 / th)
            L = sum(math.hypot(x_[m + 1] - x_[m], float(res.contour.radius(x_[m + 1]) - res.contour.radius(x_[m]))) * c["channels"].path_factor(float(x_[m]))
                    for m in range(p, q))
            tot += k_ * L / float(np.mean(u_[p:q + 1]))
        out.append(_mk(S, "IPA decomposition, whole stream at the coolant-side wall temperature (Trenwith H2 + acetone law)",
                       "X = 1 - exp(-sum k(T_mean) L/u) over 8 equal station blocks, k = 10^(14.0 - 57700/(2.303 R T)), R = 1.9872 cal/(mol K)",
                       {"T_wc max": _v(float(Tw.max()), "K"), "blocks": "8"}, 1.0 - math.exp(-tot), dc["wall_film"]["trenwith_H2_acetone"], "-",
                       "Hand/sim between 0.2 and 1.05: k(T) is exponential, so k at a block-mean T is below the mean of k (Jensen), and eight blocks "
                       "smooth a sharp wall-temperature peak. The hand value cannot exceed the integral by more than rounding.", (0.2, 1.05)))
    cg = getattr(res.config, "coating", None)
    if cg is not None and "tbc_T_surface_max" in res.summary:
        st = _st(res)
        cp = res.coating_profile                                      # hottest metal of the 2-D section, and the heat flux the gas gives at that temperature
        q_hot = (cp["T_surface"] - cp["T_metal"]) / cg.resistance
        hand = float(np.max(cp["T_metal"] + np.array([res.gas.q(float(x), float(T))[0] for x, T in zip(cp["x"], cp["T_metal"])]) * cg.resistance))
        out.append(_mk(S, "TBC surface temperature (coating gas-side face), hottest station",
                       "T_s = T_wg + q t / k, maximum over stations",
                       {"t, k": f"{cg.thickness * 1e6:.0f} um, {cg.conductivity:g} W/(m K)", "q at hottest station": _v(float(st["q"].max()) / 1e6, "MW/m2")},
                       hand, res.summary["tbc_T_surface_max"], "K",
                       "Within 0.5 %: the same series resistance, solved by the surface-temperature iteration in the code.", (0.995, 1.005)))
        if cg.bond_thickness > 0:
            hb = float(np.max(cp["T_metal"] + q_hot * cg.bond_thickness / cg.bond_conductivity))
            out.append(_mk(S, "TBC bond-line temperature", "T_bond = T_wg + q t_bond / k_bond, maximum over stations",
                           {"t_bond, k_bond": f"{cg.bond_thickness * 1e6:.0f} um, {cg.bond_conductivity:g} W/(m K)"},
                           hb, res.summary["tbc_T_bond_max"], "K", "Within 0.1 %: one line of arithmetic.", (0.999, 1.001)))
    return out


def _boiling_station(res):
    """Hand calc of the boiling heat flux at one station of a circuit with correlation liu_winterton (bsep_sim/heat/flow_boiling.py)."""
    from bsep_sim.heat.flow_boiling import t_sat
    out = []
    for c in getattr(res, "circuits", None) or []:
        k, st, cool = c["cfg"], c["legs"][0].arrays(), c["cool"]
        if k.correlation != "liu_winterton" or not (st["boil"] > 1.0).any():
            continue
        i = int(np.argmax(st["boil"]))
        x, Tb, Tw, p = (float(st[q][i]) for q in ("x", "T_b", "T_wc", "p"))
        Ts, b, sec = t_sat(k.coolant, p), cool.state_Tp(Tb, p), section(k, res.contour, x)
        pc, M = dict(IPA=(47.64e5, 60.10), ETHANOL=(62.7e5, 46.07), WATER=(220.6e5, 18.02))[k.coolant]
        G = c["mdot"] / (k.n_channels * _branches(k, res.contour, x)) / sec["area"]
        re, pr = G * sec["dh"] / b.mu, b.cp * b.mu / b.k
        psi = _bend_factors(res, k, x, re, sec["dh"])[0] if k.curvature != "none" else 1.0
        hl = psi * nu_dittus_boelter(re, pr) * b.k / sec["dh"]
        S = 1.0 / (1.0 + 0.055 * re ** 0.16)
        q = hl * (Tw - Tb)
        for _ in range(200):                              # the pool boiling coefficient holds the flux itself
            hp = 55.0 * (p / pc) ** 0.12 * q ** (2.0 / 3.0) * (-math.log10(p / pc)) ** -0.55 / math.sqrt(M)
            q = 0.5 * q + 0.5 * math.sqrt((hl * (Tw - Tb)) ** 2 + (S * hp * (Tw - Ts)) ** 2)
        if k.coolant == "WATER":
            chf, how = math.inf, "not used"
        else:
            chf, how = (0.1003 + 0.05264 * math.sqrt(G / b.rho / 0.3048 * (Ts - Tb) * 1.8)) * (1.17 - 8.56e-4 * p / 6894.757) * 1.63534e6, "Meyer"
        out.append(_mk("Cooling", f"Heat flux at the channel floor with boiling, station x = {x * 1e3:.1f} mm",
                       "q^2 = (hl (Tw - Tb))^2 + (S hp (Tw - Ts))^2, hp = 55 pr^0.12 q^(2/3) (-log pr)^-0.55 M^-0.5, S = 1/(1 + 0.055 Re^0.16), no more than the critical heat flux",
                       {"Tw": _v(Tw, "K"), "Tb": _v(Tb, "K"), "Ts": _v(Ts, "K"), "Re": _v(re), "hl": _v(hl, "W/(m2 K)"), "S": _v(S), "hp": _v(hp, "W/(m2 K)"), "q before the limit": _v(q / 1e6, "MW/m2"),
                        f"critical flux ({how})": _v(chf / 1e6, "MW/m2")},
                       min(q, chf) / 1e6, float(st["h_c"][i] * st["psi_floor"][i] * (Tw - Tb)) / 1e6, "MW/m2",
                       "Within 2 %: the same equations with rounded constants, solved by repeated substitution.", (0.98, 1.02),
                       "the critical flux of water is left out of the hand calculation" if k.coolant == "WATER" else ""))
    return out


def _curved_and_supercritical(res):
    """Hand calcs of the coolant curvature factor and of the buoyancy and acceleration groups (bsep_sim/heat/curvature.py)."""
    out = []
    if not getattr(res, "circuits", None):              # analysed without the cooling march
        return out
    k, st = res.circuits[0]["cfg"], res.circuits[0]["legs"][0].arrays()
    if k.curvature != "none":
        cool, mdot = res.circuits[0]["cool"], res.circuits[0]["mdot"]
        cyl = res.contour.segments[0]
        xs = [("throat", 0.0)] + ([("mid barrel", 0.5 * (cyl[1] + cyl[2]))] if cyl[0] == "cylinder" else [])
        for tag, x0 in xs:
            i = _station_idx(st, x0)
            x = float(st["x"][i])
            sec, b = section(k, res.contour, x), cool.state_Tp(float(st["T_b"][i]), float(st["p"][i]))
            re = mdot / (k.n_channels * _branches(k, res.contour, x)) / sec["area"] * sec["dh"] / b.mu
            kn = _bend(res, k, x)
            out.append(_mk("Cooling", f"Curvature factor on h at the channel's liner face, {tag} station (x = {x * 1e3:.1f} mm)",
                           "X = Re (Dh/2 k_n)^2, factor X^-0.05 (centre on the gas side) or X^0.05,  k_n = sin^2(b)/r_mid - cos^2(b)/R_arc",
                           {"k_n": _v(kn, "1/m"), "Re": _v(re), "Dh": _v(sec["dh"] * 1e3, "mm"), "X": _v(re * (0.5 * sec["dh"] * kn) ** 2)},
                           _bend_factors(res, k, x, re, sec["dh"])[0], float(st["psi_floor"][i] / st["boil"][i]), "-",
                           "Within 3 %: the arc radii come from the config here and from the wall profile in the code, and the power 0.05 shrinks "
                           "a 30 % curvature difference at an arc joint to 3 %.", (0.97, 1.03)))
    rows = getattr(res, "supercritical", None)
    if rows:
        def leg_of(r):
            c = res.circuits[r["circuit"]]
            a = c["legs"][r["leg"]].arrays()
            return c, a, int(np.argmin(np.abs(a["x"] - r["x"])))
        r = max(rows, key=lambda v: v["buoyancy"])
        c, a, i = leg_of(r)
        Tb, Tw, p = float(a["T_b"][i]), float(a["T_wc"][i]), float(a["p"][i])
        sec = section(c["cfg"], res.contour, r["x"])
        rho = [c["cool"].state_Tp(Tb + (Tw - Tb) * j / 8.0, p).rho for j in range(9)]
        b = c["cool"].state_Tp(Tb, p)
        rm = (0.5 * rho[0] + sum(rho[1:8]) + 0.5 * rho[8]) / 8.0
        gr = 9.80665 * b.rho * (b.rho - rm) * sec["dh"] ** 3 / b.mu ** 2
        re = float(a["velocity"][i]) * b.rho * sec["dh"] / b.mu
        out.append(_mk("Cooling", f"Buoyancy group Gr/Re^2.7 of the coolant, largest station (x = {r['x'] * 1e3:.1f} mm)",
                       "Gr = g rho_b (rho_b - rho_m) Dh^3/mu_b^2,  rho_m by the trapezium rule on 8 equal temperature steps",
                       {"rho_b, rho_mid, rho_w": f"{rho[0]:.0f}, {rho[4]:.0f}, {rho[8]:.0f} kg/m3", "Gr": _v(gr), "Re": _v(re), "limit": "1e-5 (Jackson and Hall)"},
                       gr / re ** 2.7, res.summary["sc_buoyancy_max"], "-",
                       "Within 20 %: a mean density by the trapezium rule in place of Gauss points, on a density that falls steeply near the "
                       "pseudo-critical temperature.", (0.8, 1.2)))
        r = max(rows, key=lambda v: v["K_heating"])
        c, a, i = leg_of(r)
        T, p = float(a["T_b"][i]), float(a["p"][i])
        b, lo, hi = (c["cool"].state_Tp(v, p) for v in (T, T - 5.0, T + 5.0))
        beta = (lo.rho - hi.rho) / (10.0 * b.rho)
        n_ch = c["cfg"].n_channels // c["cfg"].n_legs * _branches(c["cfg"], res.contour, r["x"])
        sec = section(c["cfg"], res.contour, r["x"])
        dHds = float(a["Qp"][i]) / (c["mdot"] / n_ch) / sec["pf"]
        K = b.mu / (b.rho * float(a["velocity"][i])) * beta / b.cp * dHds
        out.append(_mk("Cooling", f"Coolant acceleration parameter from heating alone, largest station (x = {r['x'] * 1e3:.1f} mm)",
                       "K = nu/u (beta/cp) dH/ds,  beta = -(d rho/dT)/rho over +-5 K,  dH/ds = Q' cos(b)/mdot_channel",
                       {"nu": _v(b.mu / b.rho, "m2/s"), "u": _v(float(a["velocity"][i]), "m/s"), "beta": _v(beta, "1/K"), "dH/ds": _v(dHds / 1e3, "kJ/kg per m")},
                       K, res.summary["sc_K_heating_max"], "-",
                       "Within 15 %: expansion by heat uptake at constant pressure against the velocity gradient of the march, which also holds "
                       "the pressure effect on density.", (0.85, 1.15)))
    return out


def _head_end(res):
    """Wall flux near the injector: Bartz by hand at three stations times the printed ratios, through the silica layer and with the radiation, Simpson's rule
    over the length."""
    d = getattr(res, "head_end", None)
    if d is None:
        return []
    if not _gas_hand_ok(res):
        raise ValueError("the hand calculation of the head-end wall has no film, coating or integral gas side")
    g, x, T = _Gas(res), d["x"], _st(res)
    x0, L = float(x[0]), float(x[-1] - x[0])
    # printed for the triplet injector: 0.93, 1.06, 1.03, 1.03 measured over Bartz at 0.5, 2, 4 and 6 in from the injector of a 3.40 in chamber
    v, fs, h = [], [], g.h
    for xx in (x0, x0 + 0.5 * L, x0 + L):
        inch = (xx - res.contour.x_injector) / (2.0 * float(res.contour.radius(x0))) * 3.40
        f = float(np.interp(inch, (0.5, 2.0, 4.0, 6.0), (0.93, 1.06, 1.03, 1.03)))
        g.h = lambda x_, t_, f=f: f * h(x_, t_)
        fs.append(f)
        v.append(g.q(xx, _interp_st(T, "T_wg", xx)))
    return [_mk("Hot gas side", "Mean wall flux near the injector, triplet-injector data (middle value)",
                "measured/Bartz of CR-171714 x Bartz h at three stations, h(Ts)(T0 - Ts) = (Ts - Twg) k/d through a silica layer, plus gas radiation, Simpson's rule",
                {"length": _v(L * 1e3, "mm"), "flux at the start": _v(v[0] / 1e6, "MW/m2"), "ratios": ", ".join(f"{f:.2f}" for f in fs)}, (v[0] + 4 * v[1] + v[2]) / 6e6, res.summary["head_triplet_q_mid"] / 1e6, "MW/m2",
                "Within 4 %: three stations for a curve with a kink at the first measured station.", (0.96, 1.04))]


def _injector_face(res):
    """Injector face plate as a thin annular fin in closed form (Bessel functions), against the 2-D finite-volume cell."""
    f = getattr(res, "injector_face", None)
    if f is None:
        return []
    from scipy.special import i0, i1, k0, k1
    S = "Injector face"
    tag = "given" if "given" in f["cells"] else "mid"
    c, fc = f["cells"][tag], res.config.injector_face
    a, b, t, hb, hh, Tb = f["r_hole"], f["r_cell"], fc.thickness, f["h_back"], f["h_bore"], f["T_cool"]
    q = c.Q / (math.pi * (b * b - a * a))                         # mean gas flux of the run
    k = res.liner.conductivity(float(np.mean(c.T))) if fc.material is None and res.liner is not None else None
    if k is None:
        from bsep_sim.materials import liner as lm
        k = lm.get(f["material"]).conductivity(float(np.mean(c.T)))
    U = 1.0 / (1.0 / hb + t / (2.0 * k))                           # mid-plane to the coolant behind the plate
    m = math.sqrt(U / (k * t))
    # theta = q/U + C1 I0(m r) + C2 K0(m r), theta' = 0 at b, k theta' = hh theta at a
    M = np.array([[m * i1(m * b), -m * k1(m * b)], [k * m * i1(m * a) - hh * i0(m * a), -k * m * k1(m * a) - hh * k0(m * a)]])
    C = np.linalg.solve(M, [0.0, hh * q / U])
    th = lambda r: q / U + C[0] * i0(m * r) + C[1] * k0(m * r)          # noqa: E731
    hand = Tb + th(b) + q * t / (2.0 * k)
    out = [_mk(S, "Hottest point of the injector face plate (between the passages)",
               "annular fin: T = Tb + q/U + C1 I0(m r) + C2 K0(m r) + q t/(2k), m = sqrt(U/(k t)), 1/U = 1/h_back + t/(2k), insulated at the cell edge, h_bore at the passage",
               {"q (mean of the run)": _v(q / 1e6, "MW/m2"), "k at the mean plate T": _v(k, "W/(m K)"), "t": _v(t * 1e3, "mm"), "passage and cell radius": f"{a * 1e3:.2f}, {b * 1e3:.2f} mm",
                "h_back, h_bore": f"{hb:.0f}, {hh:.0f} W/(m2 K)", "Tb": _v(Tb, "K"), "m b": _v(m * b)},
               hand, float(c.T_face.max()), "K", "Within 7 %: one conductivity, one mean flux and a thin plate in place of the 2-D field.", (0.93, 1.07))]
    n = f["n"]
    dT = q * f["solid"] * n / (f["mdot"] * f["state"].cp)
    if tag == "given":
        out.append(_mk(S, "Fuel temperature rise behind the face", "dT = q x solid face area / (mdot cp)", {"solid face area": _v(f["solid"] * n * 1e4, "cm2"), "mdot": _v(f["mdot"], "kg/s")},
                       fc.heat_flux * f["solid"] * n / (f["mdot"] * f["state"].cp), res.summary["face_fuel_rise"], "K", "Within 0.5 %: the plate is steady, so all the heat reaches the fuel.", (0.995, 1.005)))
    else:
        x0 = res.contour.x_injector
        g = _Gas(res)
        Tf = float(np.sum(c.T_face * c.r) / np.sum(c.r))                 # area mean: equal steps in r, area goes with r
        qB = bartz_h(g.D, g.Rc, g.mu, g.cp, g.pr, g.G, (float(res.contour.radius(x0)) / res.contour.r_t) ** 2, mach_from_eps((float(res.contour.radius(x0)) / res.contour.r_t) ** 2, g.g, False),
                     g.g, Tf / g.T0, 0.026) * (g.T0 - Tf)
        out.append(_mk(S, "Mean heat flux on the injector face (middle of the range)", "0.51 x Bartz 1957 at the barrel area ratio and the mean face temperature",
                       {"q Bartz": _v(qB / 1e6, "MW/m2"), "mean face T (by area)": _v(Tf, "K"), "fuel rise": _v(dT, "K")}, 0.51 * qB / 1e6, q / 1e6, "MW/m2",
                       "Within 3 %: Bartz by hand at one mean temperature.", (0.97, 1.03)))
    return out


def _print_strain(res):
    """Middle of the barrel after the cut: every ring that runs round shrinks by the strain, and the ribs tie them together, so the wall moves by the strain times the mean radius of the
    metal that carries hoop load."""
    s = res.config.structures
    if s is None or s.print_strain is None or s.print_strain.strain is None or s.closeout_thickness is None or not getattr(res, "circuits", None) or res.contour.segments[0][0] != "cylinder":
        return []
    from bsep_sim.structures import print_strain as P
    e, o = s.print_strain.strain, P.solve(res, s.print_strain.strain, s.print_strain.along, 80)
    xm = 0.5 * (res.contour.segments[0][1] + res.contour.segments[0][2])
    _, h, t, _, _, _, _ = res.circuits[0]["channels"].section(xm, float(res.contour.radius(xm)))
    r1, tc = float(res.contour.radius(xm)) + 0.5 * t, s.closeout_thickness
    r3 = r1 + 0.5 * t + h + 0.5 * tc
    got = float(np.interp(xm, o["x"], o["radial_cut"]) if o["x"][0] < o["x"][-1] else np.interp(xm, o["x"][::-1], o["radial_cut"][::-1]))
    return [_mk("Print distortion", f"Movement of the bore after the cut, middle of the barrel, x = {1e3 * xm:.0f} mm", "strain x mean radius of liner and closeout, (t1 r1 + t3 r3)/(t1 + t3)",
                {"strain": _v(100 * e, "%"), "liner": _v(1e3 * t, "mm"), "closeout": _v(1e3 * tc, "mm")}, 1e3 * e * (t * r1 + tc * r3) / (t + tc), 1e3 * got, "mm",
                "Within 5 %: the ribs and the strain along the wall are left out.", (0.95, 1.05))]


def _flaw(res):
    """Fires that a flaw lasts at its worst station: four equal steps in the logarithm of the depth, each at its middle depth."""
    s = res.config.structures
    if s is None or s.flaw is None or s.flaw.depth is None or not getattr(res, "structures", None):
        return []
    from bsep_sim.structures import crack
    o = crack.assess(res)
    if "fires" not in o:
        return []
    r = min((q for q in o["rows"] if "fires" in q), key=lambda q: q["fires"])          # two legs can stand at one x
    from bsep_sim.structures import allowables as al_
    E = al_.youngs_modulus(r["T_wg"] - 20.0, s.modulus_condition, True)
    W = r["stress"] ** 2 / (2.0 * E) + 0.75 * math.sqrt(r["exponent"]) * r["stress"] * r["plastic"]
    a0, a1, m, N, q = s.flaw.depth, 0.8 * r["t"], 4, 0.0, 1.0 + 1.464 * s.flaw.aspect ** 1.65
    k = (a1 / a0) ** (1.0 / m)
    for i in range(m):
        a = a0 * k ** (i + 0.5)
        z, c = a / r["t"], s.flaw.aspect
        F = (1.13 - 0.09 * c + (-0.54 + 0.89 / (0.2 + c)) * z ** 2 + (0.5 - 1.0 / (0.65 + c) + 14.0 * (1.0 - c) ** 24) * z ** 4) * max(1.0, (1.1 + 0.35 * z * z) * math.sqrt(c))
        J = 2.0 * math.pi * F * F / q * a * W * 1e-6
        g = 3.72e-4 * (J / 2.61e-3) ** 1.541
        if r["T_wg"] > 811.15:
            g = max(g, 1.96e-2 * (J / 7.28e-3) ** 1.017)
        N += a * 1e3 * math.log(k) / g
    return [_mk("Flaw growth", f"Fires from {1e3 * a0:.3g} mm to 0.8 of the wall, x = {1e3 * r['x']:.0f} mm", "four steps in ln(a): dN = a dln(a)/(C dJ^n), dJ = 2 pi F^2/Q a [ds^2/2E + 0.75 sqrt(n) ds de_p]",
                {"stress range": _v(r["stress"] / 1e6, "MPa"), "plastic strain range": _v(100 * r["plastic"], "%"), "hardening exponent": _v(r["exponent"]), "wall": _v(1e3 * r["t"], "mm"), "hot face": _v(r["T_wg"], "K")}, N, o["fires"], "fires",
                "Within 10 %: four steps for a curve, and the exponents to three digits.", (0.9, 1.1))]


def _joints(res):
    """First checked joint by another route: end load from a pressure in bar and an area in cm2, plates by summing thin slices of the 30 degree cones, ring by thin-ring bending."""
    j = next((x for x in getattr(res, "joints", None) or [] if "phi" in x), None)
    if j is None:
        return []
    c = next(x for x in res.config.structures.joints if x.label == j["name"])
    S, d, L = "Joints", j["d"], j["grip"]
    F = 10.0 * (j["pressure"] / 1e5) * math.pi / 4.0 * (100.0 * c.seal_diameter) ** 2 / j["n"]
    ring = (c.outer_diameter - c.bore) / 2.0
    # moment turned about the ring's centre line: hoop bending of a thin ring. The end load has its arm to the bore, the rest of the bolt load to the seal
    M = (j["end_load_proof"] * (c.bolt_circle - c.bore) + (j["clamp_load"] - j["end_load_proof"]) * (c.bolt_circle - c.seal_diameter)) / (4.0 * math.pi)
    r_in, r_out = c.bore / 2.0, c.outer_diameter / 2.0
    s = 6.0 * M / (j["thickness"] ** 2 * r_in * math.log(r_out / r_in))
    n, k = 400, math.tan(math.radians(30.0))
    Ej = j["kj"] * 2.0 * math.log(5.0 * (L + 0.5 * d) / (L + 2.5 * d)) / (math.pi * d)
    soft = 2.0 * sum((0.5 * L / n) / (Ej * math.pi / 4.0 * ((1.5 * d + 2.0 * k * (i + 0.5) * 0.5 * L / n) ** 2 - d * d)) for i in range(n))
    phi = 1.0 / (1.0 + (1.0 / soft) / j["kb"])
    return [_mk(S, f"{j['name']}: pressure load on one bolt", "p [bar] x 10 N/cm2 x area of the seal circle [cm2] / bolts", {"pressure": _v(j["pressure"] / 1e5, "bar(g)"), "seal diameter": _v(c.seal_diameter * 1e3, "mm"), "bolts": _v(j["n"])},
                F, j["load_per_bolt"], "N", "The same force from other units.", (0.999, 1.001)),
            _mk(S, f"{j['name']}: share of the load on the bolt, under the head", "400 slices of two 30 degree cones as springs in series, beside the bolt", {"grip": _v(L * 1e3, "mm"), "bolt": j["bolt"]}, phi, j["phi_bolt"], "-",
                "Within 1 %: the closed form is the same integral.", (0.99, 1.01)),
            _mk(S, f"{j['name']}: hoop stress of the flange ring at the bore", "ring turned as a rigid section: sigma = 6 M/(h^2 r_i ln(r_o/r_i)), M = (end load x arm to the bore + rest of the bolt load x arm to the seal)/(2 pi)",
                {"bolt load in all": _v(j["clamp_load"] / 1e3, "kN"), "end load at proof": _v(j["end_load_proof"] / 1e3, "kN"), "arm to the bore": _v((c.bolt_circle - c.bore) * 500.0, "mm"),
                 "arm to the seal": _v((c.bolt_circle - c.seal_diameter) * 500.0, "mm"), "thickness": _v(j["thickness"] * 1e3, "mm"), "ring width": _v(ring * 1e3, "mm")}, s / 1e6, j["ring_stress"] / 1e6, "MPa",
                "Within 15 %: the rigid section leaves out the radial bending that the plate solution has.", (0.85, 1.15))]


def _survival(res):
    """Hand calcs of the survival checks (bsep_sim/structures/survival.py): each uses a different route to the number than the code."""
    sv = getattr(res, "survival", None)
    if sv is None:
        return []
    from bsep_sim.structures import allowables as al_
    from bsep_sim.thermochem import cea  # noqa: F401
    S = "Survival"
    s = res.config.structures
    ch = res.circuits[0]["channels"]
    con = res.contour
    out = []
    # 1. proof stress of the closeout hoop: Lame thick-wall inner-surface hoop stress against the code's thin-wall p r_mean / t
    x = sv["proof_burst"]["closeout_hoop"]["proof"]["x"]
    r = float(con.radius(x))
    l, h, t, _, land, _, _ = ch.section(x, r)
    ri = r + t + h
    ro = ri + s.closeout_thickness
    p = sv["proof_pressure"]
    lame = p * (ro ** 2 + ri ** 2) / (ro ** 2 - ri ** 2)
    out.append(_mk(S, f"Closeout hoop stress at proof pressure, x = {x * 1e3:.1f} mm", "Lame thick cylinder, inner surface: p (ro^2 + ri^2)/(ro^2 - ri^2)",
                   {"proof pressure": _v(p / 1e5, "bar(g)"), "ri": _v(ri * 1e3, "mm"), "ro": _v(ro * 1e3, "mm")},
                   lame / 1e6, sv["proof_burst"]["closeout_hoop"]["proof"]["stress"] / 1e6, "MPa",
                   "Within 2 %: for t/r = 1/27 the Lame inner-surface stress and the thin-wall stress at the mean radius differ by about 0.2 %.",
                   (0.99, 1.02)))
    # 2-4 use the IN718 tables (modulus, expansion). For another liner condition the code reads that liner's registry
    # properties, so these three rows would compare two materials and are left out.
    if str(res.config.liner).startswith("IN718"):
        # 2. SP-8007 multi-lobe external-pressure buckling: closed-form eq (16) against the code's minimisation of eq (14)
        sh = sv["buckling"]["startup"]["unsupported_liner"]
        xs = sh[1]
        r = float(con.radius(xs))
        t_l = ch.section(xs, r)[2]
        E, nu = al_.youngs_modulus(s.T_start, s.modulus_condition, True), al_.poisson(s.T_start, True)
        L = max(float(a) for a in _st(res)["x"]) - min(float(a) for a in _st(res)["x"])
        g = 0.75
        p16 = 0.855 * E * math.sqrt(g) / ((1.0 - nu ** 2) ** 0.75 * (r / t_l) ** 2.5 * (L / r))
        out.append(_mk(S, "Unsupported-liner buckling pressure, multi-lobe mode (cold)", "NASA SP-8007 eq (16): 0.855 E sqrt(gamma) / ((1 - nu^2)^0.75 (r/t)^2.5 (L/r)), gamma 0.75",
                       {"E, nu (cold)": f"{E / 1e9:.1f} GPa, {nu:.3f}", "r, t, L": f"{r * 1e3:.1f}, {t_l * 1e3:.2f}, {L * 1e3:.0f} mm"},
                       p16 / 1e5, sh[2]["p_multilobe"] / 1e5, "bar",
                       "Within 3 %: eq (16) is the stated straight-line form of the eq (14) minimum for gamma Z > 100.", (0.97, 1.03)))
        # 3. ring on ties: continuous-n minimum 2 gamma sqrt(k E I)/R against the integer-n minimum
        rg = sv["buckling"]["startup"]["ring_on_ties"]
        xr = rg[1]
        r = float(con.radius(xr))
        l, h, t, _, land, _, _ = ch.section(xr, r)
        Tb = s.T_start
        k_rib = al_.youngs_modulus(Tb, s.modulus_condition, True) * land / ((l + land) * h)
        ro_c = r + t + h + 0.5 * s.closeout_thickness
        k_co = al_.youngs_modulus(Tb, s.modulus_condition, True) * s.closeout_thickness / ro_c ** 2
        k = 1.0 / (1.0 / k_rib + 1.0 / k_co)
        EI = E * t ** 3 / (12.0 * (1.0 - nu ** 2))
        R = r + 0.5 * t
        out.append(_mk(S, "Liner-on-ties buckling pressure (cold)", "ring on a radial foundation, n treated as continuous: q = 2 gamma sqrt(k E I) / R",
                       {"k (rib ties in series with closeout hoop)": _v(k / 1e9, "GPa/m"), "E I": _v(EI, "N m"), "R": _v(R * 1e3, "mm")},
                       2.0 * 0.75 * math.sqrt(k * EI) / R / 1e5, rg[2]["p"] / 1e5, "bar",
                       "Within 5 %: the integer wave number cannot sit exactly at the continuous minimum, which can only raise the code's value.",
                       (0.95, 1.001)))
        # 4. free hot-face thermal strain at the throat against the Haynes printed mean CTE 25-900 C
        g_ = sv["throat_growth"]
        out.append(_mk(S, "Throat free thermal strain (hot face at T_wg)", "eps = alpha_mean (T - 25 C), alpha_mean = 17.2e-6 /K printed for 25-900 C",
                       {"T_wg at the throat": _v(g_["T_wg"], "K"), "alpha_mean 25-900 C (Haynes H-3055D p.3)": "17.2e-6 /K"},
                       17.2e-6 * (g_["T_wg"] - 298.15), g_["eps_free"], "-",
                       "Within 5 %: the code uses the table's mean CTE at T_wg (extrapolated above 1173 K) from the start temperature. The hand value is one printed constant.",
                       (0.95, 1.05),
                       why=("T_wg above the 1173 K end of the CTE table: the code extrapolates the mean CTE, the hand value holds the 25-900 C constant"
                            if g_["T_wg"] > 1173.15 else
                            "T_wg below 1173 K: the mean CTE from 25 C to T_wg is lower than the 25-900 C mean the hand value uses (CTE rises with temperature)"
                            if g_["T_wg"] < 1100.0 else "")))
    # 5. closed-in IPA: heating to reach MEOP from the thermodynamic identity (dp/dT)_rho = beta / kappa_T, against the code's isochoric solve
    t_ = sv["trapped"]
    if "heating_to_reach" in t_:
        from bsep_sim.props import ipa
        T0, p0 = t_["T_cold"], t_["p_cold"]
        d = 0.5
        lo = max(T0 - d, ipa.T_COLD)
        rho_T = (ipa.density(T0 + d, p0) - ipa.density(lo, p0)) / (T0 + d - lo)
        rho_p = (ipa.density(T0, p0 * 1.01) - ipa.density(T0, p0 * 0.99)) / (0.02 * p0)
        dpdT = -rho_T / rho_p
        p_t = res.config.operating.p_amb + sv["meop"]
        out.append(_mk(S, "Heating of closed-in IPA that reaches MEOP (rigid jacket, coldest station)", "dT = (p_MEOP - p0) / (beta / kappa_T), beta/kappa from the density derivatives at (T0, p0)",
                       {"T0, p0": f"{T0:.1f} K, {p0 / 1e5:.1f} bar abs", "beta/kappa_T": _v(dpdT / 1e5, "bar/K"), "target": _v(p_t / 1e5, "bar abs")},
                       (p_t - p0) / dpdT, t_["heating_to_reach"]["MEOP"], "K",
                       "Within 3 %: a step of 1.8 K is close to linear in p. The identity uses the same equation of state through different derivatives.", (0.97, 1.03)))
    # 6. rupture time at the printed Chen 900 C point
    from bsep_sim.structures import creep as cr
    out.append(_mk(S, "Rupture time at 900 C, 75 MPa (printed test)", "Chen, Dong, Yao 2021: wrought IN718 ruptured at 8.3 h",
                   {"T": "1173.15 K", "stress": "75 MPa"}, 8.3 * 3600.0, cr.rupture_time(1173.15, 75e6)[0], "s",
                   "Equal to 0.1 %: the anchor is that printed test.", (0.999, 1.001)))
    return out


def _path_by_hand(res, side, circ=None):
    """Losses of feed.path_<side> by hand: K times half the density times the speed squared, the speed from the flow over the bore or over the
    channel openings at the two ends of the jacket. Returns (Pa, text). Measured drops are scaled with the flow squared."""
    from bsep_sim.engine.hardware import density
    f, o = res.config.feed, res.config.operating
    path = getattr(f, f"path_{side}")
    if path is None:
        return 0.0, "none entered"
    m = float(res.mdot_fuel if side == "fuel" else res.mdot_ox)
    table = dict(exit=1.0, entrance=0.5, elbow_90=0.9, elbow_90_medium=0.75, elbow_90_long=0.6, elbow_45=0.42, tee=1.8)
    fluid, T_in = (o.fuel, o.fuel_T) if side == "fuel" else (o.oxidizer, o.ox_T or 90.17)
    cold = density(fluid, T_in, o.pc * 1.4)
    own = circ is not None and side == "fuel"
    hot = density(fluid, float(circ["T_out"]), o.pc * 1.2) if own else cold
    where = dict(inlet_fitting=cold, inlet_manifold=cold, turn_in=cold, turn_out=hot, injector_manifold=hot, pass_turn=hot)
    ends = {}
    if own:
        k = circ["cfg"]
        x = [float(v) for v in circ["x_range"]]
        x_in, x_out = (x[1], x[0]) if k.direction == "counter" else (x[0], x[1])
        for key, at in (("turn_in", x_in), ("turn_out", x_out)):
            sec = circ["channels"].section(at, float(res.contour.radius(at)))
            ends[key] = k.n_channels // k.n_legs * sec[0] * sec[1]
    total, words = 0.0, []
    for key, rho in where.items():
        v = getattr(path, key)
        if v is None or (not own and key not in ("inlet_fitting", "injector_manifold")) or key == "pass_turn":
            continue
        if v.dp is not None:
            dp = v.dp * (m / v.mdot_ref) ** 2 * (v.rho_ref or rho) / rho
        else:
            a = math.pi / 4 * v.bore ** 2 * v.paths if v.bore else ends[key]
            dp = (table[v.fitting] if v.fitting else v.K) * 0.5 * rho * (m / (rho * a)) ** 2
        total += dp
        words.append(f"{key.replace('_', ' ')} {dp / 1e5:.3f}")
    if own and path.turn_in is not None and path.turn_out is not None:
        head = 0.5 * m ** 2 * (1 / (cold * ends["turn_in"] ** 2) - 1 / (hot * ends["turn_out"] ** 2))
        total += head
        words.append(f"velocity head {head / 1e5:+.3f}")
    return total, ", ".join(words)


def _feed(res, gas, st, circ):
    f = res.config.feed
    if f is None:
        return []
    o = res.config.operating
    k = circ["cfg"]
    dp_h = _segments(res, k, st)[0]
    S = "Feed"
    need_f = o.pc * (1.0 + f.dp_inj_over_pc_fuel) + f.dp_orifice_fuel
    path_f, words_f = _path_by_hand(res, "fuel", circ)
    path_o, words_o = _path_by_hand(res, "ox")
    req_f = need_f + dp_h + f.dp_lines_fuel + path_f
    req_o = o.pc * (1.0 + f.dp_inj_over_pc_ox) + f.dp_orifice_ox + f.dp_lines_ox + path_o
    return [
        _mk(S, "Fuel feed pressure required at the engine interface",
            "p = Pc (1 + dP_inj/Pc) + orifice + jacket dp (hand, Cooling above) + fittings, manifolds and turns + line losses",
            {"Pc": _v(o.pc / 1e5, "bar"), "dP_inj/Pc": _v(f.dp_inj_over_pc_fuel), "jacket dp (hand)": _v(dp_h / 1e5, "bar"),
             "fittings, manifolds and turns": words_f + " bar" if path_f else words_f, "lines": _v(f.dp_lines_fuel / 1e5, "bar")},
            req_f / 1e5, res.summary["fuel_p_required"] / 1e5, "bar",
            "Within 2 %: a sum, with the jacket drop (8 to 13 % of the total) known to 15 %, so the sum is known to about 2 %.", (0.98, 1.02),
            why=f"the hand jacket pressure drop is {dp_h / (circ['p_in'] - circ['p_out']):.3f} of the sim's, and the jacket drop is {100 * dp_h / req_f:.0f} % of the total"),
        _mk(S, "Fuel delivery margin", "margin = delivery - required",
            {"delivery": _v(f.p_fuel_delivery / 1e5, "bar"), "required (hand)": _v(req_f / 1e5, "bar")},
            (f.p_fuel_delivery - req_f) / 1e5, res.summary["fuel_p_margin"] / 1e5, "bar",
            "Within 30 %: a difference of two numbers 10x larger. The jacket drop error maps straight into it.", (0.7, 1.3),
            why="the margin is a small difference of large pressures, so the jacket-drop error is amplified"),
        _mk(S, "Oxidiser feed pressure required", "p = Pc (1 + dP_inj/Pc) + orifice + fittings and manifold + lines",
            {"Pc": _v(o.pc / 1e5, "bar"), "dP_inj/Pc": _v(f.dp_inj_over_pc_ox), "fittings and manifold": words_o + " bar" if path_o else words_o},
            req_o / 1e5, res.summary["ox_p_required"] / 1e5, "bar", "Within 1 %: arithmetic.", (0.99, 1.01)),
    ]


def _injector(res):
    from bsep_sim.injector import design
    d = design.size(res)
    if res.config.injector.type != "coax_swirl":
        return _injector_passages(res, d)
    S = "Injector"
    fl = d["fluids"]
    e0, e1 = d["elements"]
    out = []
    # --- inviscid Abramovich swirl, LOx element ---
    Rn, Rin, rin, n = e0["R_n_mm"] * 1e-3, e0["R_in_mm"] * 1e-3, e0["r_in_mm"] * 1e-3, e0["n_inlets"]
    A = Rin * Rn / (n * rin * rin)
    lo, hi = 1e-9, 1.0
    for _ in range(200):                                 # solve A^2 phi^3 = 2 (1-phi)^2 by bisection
        phi = 0.5 * (lo + hi)
        if A * A * phi ** 3 - 2.0 * (1.0 - phi) ** 2 > 0:
            hi = phi
        else:
            lo = phi
    mu = phi * math.sqrt(phi / (2.0 - phi))
    m_hand = mu * math.pi * Rn * Rn * math.sqrt(2.0 * fl["rho_ox"] * fl["dp_ox"])
    out.append(_mk(S, "LOx swirl element discharge coefficient (inviscid)",
                   "A = R_in R_n / (n r_in^2),  solve A^2 phi^3 = 2 (1 - phi)^2,  Cd = phi sqrt(phi / (2 - phi))  (Abramovich)",
                   {"R_n, R_in, r_in, n": f"{Rn * 1e3:.3f}, {Rin * 1e3:.3f}, {rin * 1e3:.3f} mm, {n}", "A": _v(A), "phi": _v(phi)},
                   mu, e0["Cd_inviscid"], "-", "Within 0.5 %: the theory is closed-form. Only the root solve is shared.", (0.995, 1.005)))
    out.append(_mk(S, "LOx element mass flow at the design pressure drop", "mdot = Cd pi R_n^2 sqrt(2 rho dP)",
                   {"Cd (hand, above)": _v(mu), "R_n": _v(Rn * 1e3, "mm"), "rho (O2 at 90.2 K, Pc + dP)": _v(fl["rho_ox"], "kg/m3"),
                    "dP": _v(fl["dp_ox"] / 1e5, "bar")},
                   m_hand * 1e3, e0["mdot_element"] * 1e3, "g/s",
                   "Within 1 %: the element was sized to pass exactly this flow with the inviscid theory.", (0.99, 1.01)))
    # --- CdA to pressure drop with the friction-model Cd ---
    rz = {r["circuit"]: r for r in (d.get("resized") or [])}
    for name, e, rho in (("LOx", rz.get("LOx (inner)", e0), fl["rho_ox"]), ("fuel", rz.get("fuel (outer)", e1), fl["rho_fuel"])):
        tag = " (re-sized, as designed)" if e is not e0 and e is not e1 else ""
        cda = e["CdA_friction_mm2"] * 1e-6
        dp_h = (e["mdot_element"] / cda) ** 2 / (2.0 * rho)
        out.append(_mk(S, f"{name} element pressure drop from CdA{tag}", "dP = (mdot / CdA)^2 / (2 rho)",
                       {"CdA (friction model at the design dP)": _v(cda * 1e6, "mm2"), "mdot per element": _v(e["mdot_element"] * 1e3, "g/s"),
                        "rho": _v(rho, "kg/m3")},
                       dp_h / 1e5, e["dp_friction_bar"], "bar",
                       "Within 3 %: Cd of a swirler depends weakly on dP (through Re), and the CdA is evaluated at the design dP, which differs from the dP that passes the flow.",
                       (0.97, 1.03), why="CdA is read at the design dP while the sim's friction dP is where it passes the flow. Cd(Re) differs between them"))
    return out


def _injector_passages(res, d):
    """Flow through the drawn passages of the other element types: areas from the geometry block's own dimensions."""
    g, S, out = d["geometry"], f"Injector ({d['name']})", []
    for key, name in (("ox", "Oxidiser"), ("fuel", "Fuel")):
        c, p = g["circuits"][key], g["element"][key]
        if (key == "ox" and c["fluid"] == "N2O") or d["fluids"]["mu_" + key] is None or c["rho_kg_m3"] < 200.0:
            continue                                                    # two-phase and gas flow have no one-line hand form
        if p["shape"] == "round":
            area, form = p["hole_count"] * math.pi * p["hole_d_mm"] ** 2 / 4, "n pi d^2/4"
        elif p["shape"] == "annulus":
            area, form = math.pi * (p["outer_d_mm"] ** 2 - p["inner_d_mm"] ** 2) / 4, "pi (d_o^2 - d_i^2)/4"
        elif p["shape"] == "swirl":
            area, form = math.pi * p["nozzle_bore_d_mm"] ** 2 / 4, "pi d_n^2/4"
        elif p["port"] == "hole":
            area, form = p["port_count"] * math.pi * p["port_d_mm"] ** 2 / 4, "n pi d^2/4"
        else:
            w = p["port_width_mm"] or math.pi * g["element"]["pintle_d_mm"] / p["port_count"]
            area, form = p["port_count"] * w * p["port_height_mm"], "n w h"
        n = g["operating"]["n_elements"]
        out.append(_mk(S, f"{name} mass flow through the drawn passages", f"mdot = Cd N A sqrt(2 rho dP), A = {form}",
                       {"N": str(n), "A": _v(area, "mm2"), "Cd": _v(c["cd"]), "rho": _v(c["rho_kg_m3"], "kg/m3"), "dP": _v(c["dp_bar"], "bar")},
                       c["cd"] * n * area * 1e-6 * math.sqrt(2 * c["rho_kg_m3"] * c["dp_bar"] * 1e5), c["mdot_kg_s"], "kg/s",
                       "Within 1 %: closed form. The Cd of a swirl nozzle is read at the design pressure drop.", (0.99, 1.01)))
    return out


def whitmore_psat(T):
    """N2O vapour pressure, Pa: p = pc exp[(1/Tr)(b1 x + b2 x^1.5 + b3 x^2.5 + b4 x^5)], x = 1 - Tr, Tc 309.57 K,
    pc 72.51 bar, b = -6.71893, 1.35966, -1.3779, -4.051 (Whitmore & Chandler 2010 form; coefficients quoted from memory
    of that paper, which is not held in data/external: the agreement with the EOS below is the only check on them)."""
    tr = T / 309.57
    x = 1.0 - tr
    b = (-6.71893, 1.35966, -1.3779, -4.051)
    return 72.51e5 * math.exp((b[0] * x + b[1] * x ** 1.5 + b[2] * x ** 2.5 + b[3] * x ** 5) / tr)


def hem_flux_hand(T1, p1, p2):
    """Critical HEM mass flux (Cd = 1) by hand: inlet liquid at (T1, p1), or saturated at p1 where that is below psat(T1), isentropic
    expansion through the two-phase dome using saturation properties and the lever rule at each p on a 400-point grid from
    p1 down to p2 (no optimiser, no two-phase flash)."""
    import CoolProp.CoolProp as CP
    F = "NitrousOxide"
    ps = CP.PropsSI("P", "T", T1, "Q", 0, F)
    if p1 <= ps:                                    # boiled down to p1: the saturated liquid at that pressure
        h1, s1 = CP.PropsSI("H", "P", p1, "Q", 0, F), CP.PropsSI("S", "P", p1, "Q", 0, F)
    else:
        h1, s1 = CP.PropsSI("H", "T", T1, "P", p1, F), CP.PropsSI("S", "T", T1, "P", p1, F)
    best = 0.0
    for i in range(1, 400):
        p = p1 * (1.0 - 1e-6) - (p1 * (1.0 - 1e-6) - p2) * i / 399.0
        sl, sv = CP.PropsSI("S", "P", p, "Q", 0, F), CP.PropsSI("S", "P", p, "Q", 1, F)
        if s1 <= sl:
            continue
        x = (s1 - sl) / (sv - sl)
        h = CP.PropsSI("H", "P", p, "Q", 0, F) * (1 - x) + CP.PropsSI("H", "P", p, "Q", 1, F) * x
        rho = 1.0 / ((1 - x) / CP.PropsSI("D", "P", p, "Q", 0, F) + x / CP.PropsSI("D", "P", p, "Q", 1, F))
        best = max(best, rho * math.sqrt(max(0.0, 2 * (h1 - h))))
    return best


def _n2o_feed(res):
    o, f = res.config.operating, res.config.feed
    S = "Feed (N2O)"
    ps_h = whitmore_psat(o.ox_T)
    out = [_mk(S, "N2O vapour pressure at the tank temperature",
               "p = pc exp[(1/Tr)(b1 x + b2 x^1.5 + b3 x^2.5 + b4 x^5)], x = 1 - Tr, Tr = T/309.57 K, pc 72.51 bar (Whitmore & Chandler form)",
               {"T tank": _v(o.ox_T, "K")}, ps_h / 1e5, res.summary["n2o_p_sat"] / 1e5, "bar",
               "Within 0.5 %: a published correlation of the same saturation curve (fit error 0.15-0.2 %) against the Lemmon-Span EOS.",
               (0.995, 1.005))]
    req = o.pc * (1.0 + f.dp_inj_over_pc_ox) + f.dp_orifice_ox + f.dp_lines_ox + _path_by_hand(res, "ox")[0]
    out.append(_mk(S, "Self-pressurisation margin (vapour pressure minus injector-inlet requirement)",
                   "margin = p_sat - [Pc (1 + dP_inj/Pc) + orifice + lines]",
                   {"p_sat (hand, above)": _v(ps_h / 1e5, "bar"), "required": _v(req / 1e5, "bar")},
                   (ps_h - req) / 1e5, res.summary["n2o_p_sat_margin"] / 1e5, "bar",
                   "Within 5 %: a difference of two pressures, the vapour pressure known to 0.2 %.", (0.95, 1.05),
                   why="the margin is a small difference of large pressures, so the correlation error is amplified"))
    return out


def _gas_holes(S, side, name, e, T, p1, p2, cd, mdot):
    """Flow of a gas through the sized holes with one isentropic exponent, rho a^2 / p at the inlet (the sim follows the real isentrope)."""
    import CoolProp.CoolProp as CP
    rho, a = (CP.PropsSI(k, "T", T, "P", p1, name) for k in ("D", "A"))
    k = rho * a * a / p1
    r = max(p2 / p1, (2 / (k + 1)) ** (k / (k - 1)))
    g = math.sqrt(2 * k / (k - 1) * p1 * rho * (r ** (2 / k) - r ** ((k + 1) / k)))
    return _mk(S, f"{side} mass flow through the sized holes, gas", "mdot = Cd n pi d^2/4 sqrt(2 k/(k-1) p1 rho (r^(2/k) - r^((k+1)/k))), r = p2/p1 or its critical value, k = rho a^2/p at the inlet",
               {"Cd": _v(cd), "n, d": f"{e['n_holes']}, {e['d_hole_mm']:.4g} mm", "rho": _v(rho, "kg/m3"), "k": _v(k), "p1, p2": f"{p1 / 1e5:.2f}, {p2 / 1e5:.2f} bar"},
               cd * e["n_holes"] * math.pi * (e["d_hole_mm"] * 1e-3) ** 2 / 4 * g, mdot, "kg/s", "Within 2 %: one exponent for the whole expansion against real-gas properties along it.", (0.98, 1.02))


def _orifice(res):
    from bsep_sim.injector import orifice
    d = orifice.size(res)
    o, oi = res.config.operating, res.config.orifice_injector
    S = "Injector (orifice)"
    eo, ef = d["elements"]
    fl = d["fluids"]
    out = []
    if o.oxidizer == "N2O":
        T1, p1, p2 = o.ox_T, o.pc + fl["dp_ox"], o.pc
        pv = min(whitmore_psat(T1), p1)               # below it the liquid has boiled down to p1
        rho1 = fl["rho_ox"]
        g_spi = math.sqrt(2.0 * rho1 * (p1 - p2))
        g_hem = hem_flux_hand(T1, p1, p2)
        if p2 >= pv:
            g = g_spi
            form = "p2 >= pv: single phase, G = sqrt(2 rho dP)"
        else:
            k = math.sqrt((p1 - p2) / (pv - p2))
            g = k / (1 + k) * g_spi + g_hem / (1 + k)
            form = "G = k/(1+k) G_SPI + 1/(1+k) G_HEM, k = sqrt((p1-p2)/(pv-p2)), G_SPI = sqrt(2 rho dP), G_HEM by quality on the saturation dome"
        gm = {"nhne": g, "spi": g_spi, "hem": g_hem}[oi.n2o_model]
        a_tot = eo["n_holes"] * math.pi * (eo["d_hole_mm"] * 1e-3) ** 2 / 4.0
        out.append(_mk(S, f"N2O mass flow through the sized holes ({oi.n2o_model.upper()})",
                       "mdot = Cd n pi d^2/4 G. " + form,
                       {"Cd": _v(oi.cd_ox), "n, d": f"{eo['n_holes']}, {eo['d_hole_mm']:.4g} mm", "rho1 (sat. liquid, shared)": _v(rho1, "kg/m3"),
                        "p1, p2": f"{p1 / 1e5:.2f}, {p2 / 1e5:.2f} bar", "p_v (hand correlation)": _v(pv / 1e5, "bar")},
                       oi.cd_ox * a_tot * gm, res.mdot_ox, "kg/s",
                       "Within 1 %: HEM re-derived from saturation properties and the lever rule on a 400-point grid (the "
                       "sim uses an isentropic two-phase flash and a bounded optimiser); the vapour pressure enters through kappa and "
                       "differs by 0.15 %.", (0.99, 1.01),
                       why="the correlation vapour pressure shifts kappa. The effect on a weighted flux is second order"))
    elif d["boiling"]["ox"]["state"] == "gas":
        out.append(_gas_holes(S, "Oxidiser", "Oxygen", eo, fl["T_ox"], o.pc + fl["dp_ox"], o.pc, oi.cd_ox, res.mdot_ox))
    else:
        out.append(_mk(S, "Oxidiser mass flow through the sized holes", "mdot = Cd n pi d^2/4 sqrt(2 rho dP)",
                       {"Cd": _v(oi.cd_ox), "n, d": f"{eo['n_holes']}, {eo['d_hole_mm']:.4g} mm", "rho": _v(eo["rho"], "kg/m3"),
                        "dP": _v(fl["dp_ox"] / 1e5, "bar")},
                       oi.cd_ox * eo["n_holes"] * math.pi * (eo["d_hole_mm"] * 1e-3) ** 2 / 4 * math.sqrt(2 * eo["rho"] * fl["dp_ox"]),
                       res.mdot_ox, "kg/s", "Within 0.1 %: closed form, the holes were sized by its inverse.", (0.999, 1.001)))
    from bsep_sim.injector.plain_orifice import gas_name
    if d["boiling"]["fuel"]["state"] == "gas" and gas_name(o.fuel):
        out.append(_gas_holes(S, "Fuel", gas_name(o.fuel), ef, fl["T_fuel"], o.pc + fl["dp_fuel"], o.pc, oi.cd_fuel, res.mdot_fuel))
    else:
        out.append(_mk(S, "Fuel mass flow through the sized holes", "mdot = Cd n pi d^2/4 sqrt(2 rho dP)",
                       {"Cd": _v(oi.cd_fuel), "n, d": f"{ef['n_holes']}, {ef['d_hole_mm']:.4g} mm", "rho": _v(ef["rho"], "kg/m3"),
                        "dP": _v(fl["dp_fuel"] / 1e5, "bar")},
                       oi.cd_fuel * ef["n_holes"] * math.pi * (ef["d_hole_mm"] * 1e-3) ** 2 / 4 * math.sqrt(2 * ef["rho"] * fl["dp_fuel"]),
                       res.mdot_fuel, "kg/s", "Within 0.1 %: closed form, the holes were sized by its inverse.", (0.999, 1.001)))
    if o.oxidizer == "N2O":
        out += _n2o_feed(res)
    return out


# --------------------------------------------------------------------------------------------------------------
# transient
# --------------------------------------------------------------------------------------------------------------

def _soak_rows(res, run, k):
    """Soak-back after the flow has stopped: end temperature by one energy balance, peak boiling flux from handbook properties."""
    if getattr(run, "soak", None) is None:
        return []
    from bsep_sim.materials import liner as lm
    w, S, out = run.soak["slow"], "Transient", []
    cp_f, rho_w = lm.thermal_mass(res.config.liner)
    s = w.sat
    # station that ends hottest
    j = int(np.argmax(w.T_wc[-1]))
    x = float(w.x[j])
    sec = section(k, res.contour, x)
    n, r = k.n_channels * _branches(k, res.contour, x), sec["r"]
    r1, r2 = r + sec["t"], r + sec["t"] + sec["h"]
    tc = run.circuit.t_closeout
    ring = lambda a, b: math.pi * (b * b - a * a) / n          # noqa: E731
    A_l, A_rib, A_c = ring(r, r1), ring(r1, r2) - sec["w_n"] * sec["h"] * sec["pf"], ring(r2, r2 + tc)
    Tl, Tc = 0.5 * (float(w.T_wg[0, j]) + float(w.T_wc[0, j])), float(w.T_closeout[0, j])
    Tr = 0.5 * (float(w.T_wc[0, j]) + Tc)
    m = float(w.m0[j]) / (n * run.circuit.g[j]["L"])
    # heat to warm and boil the liquid of this station: handbook heat of vaporisation (Perry's, Table 2-150) and cp (Table 2-153)
    tq = s["T"] / 508.3
    hfg = 72542e3 * (1 - tq) ** (0.79137 - 0.66092 * tq + 0.34223 * tq * tq) / 60.096
    Tb0 = float(np.interp(0.0, w.t, w.T_b[:, j])) if w.liquid[0, j] >= 1.0 else s["T"]
    Tm = min(0.5 * (Tb0 + s["T"]), 355.0)
    cpl = (471710.0 - 4172.1 * Tm + 14.745 * Tm ** 2 - 0.0144 * Tm ** 3) / 60.096
    E = m * (cpl * (s["T"] - Tb0) + float(w.liquid[0, j] - w.liquid[-1, j]) * hfg)
    Te = Tl
    for _ in range(50):
        parts = [(A, T, cp_f(0.5 * (T + Te))) for A, T in ((A_l, Tl), (A_rib, Tr), (A_c, Tc))]
        Te = (sum(A * rho_w * c * T for A, T, c in parts) - E) / sum(A * rho_w * c for A, _, c in parts)
    if float(np.ptp([w.T_wg[-1, j], w.T_wc[-1, j], w.T_closeout[-1, j]])) < 10.0:
        out.append(_mk(S, f"Metal temperature at the end of the soak-back, hottest station (x = {x * 1e3:.1f} mm)",
                       "T_end = [sum(rho A c T) of liner, rib, closeout - m (cp (T_sat - T_b) + boiled fraction x h_fg)] / sum(rho A c)",
                       {"liner, rib, closeout per channel": f"{A_l * 1e6:.2f}, {A_rib * 1e6:.2f}, {A_c * 1e6:.2f} mm2", "start T": f"{Tl:.0f}, {Tr:.0f}, {Tc:.0f} K",
                        "coolant per metre": _v(m, "kg/m"), "h_fg (Perry)": _v(hfg / 1e3, "kJ/kg")}, Te, float(w.T_wc[-1, j]), "K",
                       "Within 4 %: mean temperatures and specific heats of three lumps in place of the liner nodes.", (0.96, 1.04)))
    if w.p <= 10e5:
        sig = 1e-3 * (22.9 - 0.0789 * (s["T"] - 273.15))
        rv, rl = w.p * 60.096e-3 / (8.314462618 * s["T"]), 1179.9 / 0.2644 ** (1 + (1 - tq) ** 0.24653) * 60.096e-3
        hand = math.pi / 24 * hfg * math.sqrt(rv) * (sig * G0 * (rl - rv)) ** 0.25
        from bsep_sim.heat import soakback as sb
        out.append(_mk(S, "Peak boiling heat flux of the standing coolant", "Zuber: (pi/24) h_fg rho_v^0.5 [sigma g (rho_l - rho_v)]^0.25 with ideal-gas vapour and handbook liquid properties",
                       {"T_sat": _v(s["T"], "K"), "rho_v": _v(rv, "kg/m3"), "rho_l": _v(rl, "kg/m3"), "sigma (Jasper)": _v(sig * 1e3, "mN/m"), "h_fg (Perry)": _v(hfg / 1e3, "kJ/kg")},
                       hand / 1e3, sb.q_peak(s) / 1e3, "kW/m2", "Within 8 %: the vapour is up to 15 % denser than an ideal gas at 10 bar, and the flux goes with its square root.", (0.92, 1.08)))
    return out


def transient_checks(res, run) -> list[HandCheck]:
    """Hand calcs for a transient run (analysis.transient) against its steady engine result."""
    from bsep_sim.materials import liner as lm
    circ = _circuit(res)
    why = _why_no_circuit(res) or _why_no_gas_hand(res) or ("" if circ is not None and _gas_is_plain(res) else "the gas side is not plain Bartz with a scale")
    if circ is None or not _gas_is_plain(res):
        res.handcalc_skipped = getattr(res, "handcalc_skipped", []) + [f"Transient: {why}"]
    if circ is None:
        return []
    k, cool = circ["cfg"], circ["cool"]
    soak = [c for c in [_soak_check(res, run, k)] if c]          # after cut-off: it does not use the gas side
    if not _gas_is_plain(res):
        return soak + _soak_rows(res, run, k)
    st = _st(res)
    gas = _Gas(res)
    i = _station_idx(st, 0.0)
    b = _station_balance(res, gas, k, cool, st, i)
    sec = b["sec"]
    cp_f, rho_w = lm.thermal_mass(res.config.liner)
    Tm = 0.5 * (b["Twg"] + b["Twc"])
    cp_w = cp_f(Tm)
    pg = 2.0 * math.pi * sec["r"] / (k.n_channels * _branches(k, res.contour, b["x"]))
    hc_eff = b["hc"] * (b["psi"] * sec["floor"] + b["eta"] * sec["sides"]) * sec["pf"] / pg
    h_tot = b["hg"] + hc_eff
    tau = rho_w * cp_w * sec["t"] / h_tot
    Bi = h_tot * sec["t"] / b["k"]
    alpha_w = b["k"] / (rho_w * cp_w)
    t_diff = sec["t"] ** 2 / alpha_w
    pc = np.asarray(run.inputs["pc_n"])
    tt = np.asarray(run.inputs["t"])
    t_on = float(tt[np.argmax(pc >= 0.1)])
    t_full = float(tt[np.argmax(pc >= 0.95)])
    T_r = max(t_full - t_on, 1e-3)
    # linear ramp of the drive over T_r then first-order lag tau: value at the end of the ramp, then decay to 95 %
    y_end = 1.0 - tau * (1.0 - math.exp(-T_r / tau)) / T_r
    t95 = t_full + (tau * math.log((1.0 - y_end) / 0.05) if y_end < 0.95 else 0.0)
    S = "Transient"
    s = run.summary
    out = [_mk(S, "Time for the throat hot wall to reach 95 % of steady",
               "lumped wall: tau = rho c t / (hg + hc_eff),  linear drive ramp T_r then first-order lag: y(T_r) = 1 - (tau/T_r)(1 - e^(-T_r/tau)), then t95 = T_r + tau ln((1-y)/0.05)",
               {"rho (IN718)": _v(rho_w, "kg/m3"), "c at mean wall T": _v(cp_w, "J/(kg K)"), "t": _v(sec["t"] * 1e3, "mm"),
                "hg": _v(b["hg"], "W/(m2 K)"), "hc_eff (fin and perimeter, per hot-wall area)": _v(hc_eff, "W/(m2 K)"),
                "tau (lumped)": _v(tau * 1e3, "ms"), "Biot number": _v(Bi, digits=3),
                "diffusion time t^2/alpha": _v(t_diff * 1e3, "ms"),
                "Pc ramp: 0.1 -> 0.95 Pc_nom (from the run)": f"{t_on:.3f} -> {t_full:.3f} s"},
               t95, s["t_Twg95_s"], "s",
               "Within 50 %: a single lag for a wall with Bi of order 1 and a coolant side that also warms. The 95 % time is set mostly by the Pc ramp.",
               (0.67, 1.5), why="Bi is of order 1, so a lumped wall is only a rough guide to the diffusion-limited response" +
               (f". The wall also rises {s['Twg_overshoot_K']:.0f} K past its steady value in the start, so it gets to 95 % of it sooner" if s["Twg_overshoot_K"] >= 1 else "")),
           ]
    np.hypot(np.diff(st["x"][:1 + len(res.regen.x) - 1]), np.diff(np.asarray(res.contour.radius(st["x"][:len(res.regen.x)]))))
    a = res.regen.arrays()
    sp = np.array([1.0 / math.cos(_helix(k, res.contour, x)) for x in a["x"]])
    dsp = np.hypot(np.diff(a["x"]), np.diff(res.contour.radius(a["x"]))) * 0.5 * (sp[1:] + sp[:-1])
    u = a["velocity"]
    t_res_sim = float(np.sum(dsp / (0.5 * (u[1:] + u[:-1]))))
    Lpath = float(np.sum(dsp))
    Tbm, pm = float(np.mean(a["T_b"])), float(np.mean(a["p"]))
    rho_m = cool.state_Tp(Tbm, pm).rho
    area_m = float(np.mean([section(k, res.contour, x)["area"] for x in a["x"]]))
    m_ch = circ["mdot"] / k.n_channels
    out.append(_mk(S, "Coolant residence time in the jacket", "t = rho A L / mdot_channel,  mean rho (mean bulk T), mean A, path L = arc / cos(helix)",
                   {"path length": _v(Lpath * 1e3, "mm"), "mean section area": _v(area_m * 1e6, "mm2"),
                    "rho at mean bulk T and p": _v(rho_m, "kg/m3"), "mdot per channel": _v(m_ch * 1e3, "g/s")},
                   rho_m * area_m * Lpath / m_ch, t_res_sim, "s",
                   "Within 10 %: the sim integrates ds/u station by station. The hand value uses one mean density and area.",
                   (0.9, 1.1), why="density falls by 20-30 % along the jacket and the section area changes strongly, so a single mean is only approximate"))
    out += _soak_rows(res, run, k)
    Tcl_hand = (b["Twg"] + b["Twc"]) / 2.0 - b["Tb"]
    out.append(_mk(S, "Steady closeout-to-liner temperature mismatch at the throat",
                   "dT = mean liner T - closeout T, closeout taken at the local coolant bulk T",
                   {"mean liner T (hand series resistance)": _v((b["Twg"] + b["Twc"]) / 2, "K"), "bulk T (sim)": _v(b["Tb"], "K")},
                   Tcl_hand, s["closeout_mismatch_steady_K"], "K",
                   "Within 10 %: the closeout node sits above the bulk temperature because the rib heats it.", (0.9, 1.1),
                   why="the closeout and rib sit above the coolant bulk temperature, so the real mismatch is smaller"))
    return out + soak


def _soak_check(res, run, k):
    """Heat that leaves the liner and rib of one station after the flow has stopped, against the rise of the coolant there. By hand: metal and coolant volumes of the
    section, mean properties, no solver. Station: the hottest coolant after the stop. Window: from the stop to the coolant's peak or its first boiling."""
    from bsep_sim.materials import liner as lm
    from bsep_sim.props import ipa
    r, t = run.result, np.asarray(run.result.t)
    m = np.asarray(run.inputs["mdot"])
    on = np.nonzero(m > 0.0)[0]
    tc, st = res.config.transient, res.config.structures
    t_co = (tc.closeout_thickness if tc else None) or (st.closeout_thickness if st else None)
    if k.coolant != "IPA" or t_co is None or not len(on) or on[-1] + 3 >= len(t):
        return None
    i1 = int(on[-1]) + 2
    boil = r.boiling[i1:].any(axis=0)
    last = [i1 + int(np.argmax(r.boiling[i1:, j])) - 1 if boil[j] else i1 + int(np.argmax(r.T_b[i1:, j])) for j in range(len(r.x))]
    j = int(np.argmax([r.T_b[last[j], j] - r.T_b[i1, j] for j in range(len(r.x))]))
    i2 = last[j]
    if i2 <= i1 or r.T_b[i2, j] - r.T_b[i1, j] < 5.0:
        return None
    x = float(r.x[j])
    s = section(k, res.contour, x)
    n = k.n_channels * _branches(k, res.contour, x)
    cp, rho_w = lm.thermal_mass(res.config.liner)
    a_l = math.pi * ((s["r"] + s["t"]) ** 2 - s["r"] ** 2) / n
    r1 = s["r"] + s["t"]
    a_rib = math.pi * ((r1 + s["h"]) ** 2 - r1 ** 2) / n - s["w_n"] * s["h"] * s["pf"]
    a_co = math.pi * ((r1 + s["h"] + t_co) ** 2 - (r1 + s["h"]) ** 2) / n
    T = lambda q, i: float(getattr(r, q)[i, j])          # noqa: E731
    lin = lambda i: 0.5 * (T("T_wg", i) + T("T_wc", i))          # noqa: E731
    c = lambda a, b: cp(0.5 * (a + b)) * (a - b)          # noqa: E731
    q_l, q_r = rho_w * a_l * c(lin(i1), lin(i2)), rho_w * 0.5 * a_rib * c(T("T_wc", i1), T("T_wc", i2))
    q_c = rho_w * (a_co + 0.5 * a_rib) * c(T("T_closeout", i2), T("T_closeout", i1))
    liq = ipa.state_Tp(0.5 * (T("T_b", i1) + T("T_b", i2)), T("p", i1), phase="liquid")
    area = s["area"] * s["pf"]
    dT = (q_l + q_r - q_c) / (liq.rho * liq.cp * area)
    return _mk("Transient", "Rise of the coolant left in the jacket after the flow has stopped, one station",
               "heat given up by the liner and half the rib, less what the closeout and the other half take, over rho c A of the coolant",
               {"station x": _v(x * 1e3, "mm"), "from, to": f"{t[i1]:.2f} s, {t[i2]:.2f} s", "liner, half rib, closeout and half rib": f"{a_l * 1e6:.3g}, {0.5 * a_rib * 1e6:.3g}, {(a_co + 0.5 * a_rib) * 1e6:.3g} mm2",
                "coolant section": _v(area * 1e6, "mm2"), "liner mean T, before and after": f"{lin(i1):.0f}, {lin(i2):.0f} K", "closeout T, before and after": f"{T('T_closeout', i1):.0f}, {T('T_closeout', i2):.0f} K",
                "heat from the liner, from the rib, into the closeout": f"{q_l:.0f}, {q_r:.0f}, {q_c:.0f} J/m", "coolant rho, c at the mean T": f"{liq.rho:.0f} kg/m3, {liq.cp:.0f} J/(kg K)"},
               dT, T("T_b", i2) - T("T_b", i1), "K",
               "Within 10 %: the hand value uses one mean heat capacity for each part.", (0.9, 1.1), why="the coolant's heat capacity changes strongly over this rise, so one mean value is only approximate")


# --------------------------------------------------------------------------------------------------------------
# flight
# --------------------------------------------------------------------------------------------------------------

def flight_checks(cfg, flown=None) -> list[HandCheck]:
    """Hand calcs for a FlightConfig. `flown` = the tuple returned by bsep_sim.flight.config.fly(cfg) (flown by this
    function if omitted)."""
    from bsep_sim.flight import atmosphere as atm
    from bsep_sim.flight.config import build, fly
    if flown is None:
        flown = fly(cfg)
    tr, dg, summ, _ = flown
    e, la = cfg.engine, cfg.launch
    rocket = build(cfg)[0]
    m0 = float(rocket.mass.properties(0.0)[0])
    mp = e.mdot * e.burn_time
    isp = e.thrust_sl / (e.mdot * G0)
    el = math.radians(la.elevation_deg)
    dv_ideal = isp * G0 * math.log(m0 / (m0 - mp))
    dv_grav = dv_ideal - G0 * math.sin(el) * e.burn_time
    # apogee bound: drag-free, constant g, vertical component
    h_bo = 0.5 * (dv_grav * math.sin(el) / e.burn_time) * e.burn_time ** 2     # mean-speed estimate of burnout height
    h_ap_bound = h_bo + (dv_grav * math.sin(el)) ** 2 / (2.0 * G0)
    t = np.asarray(tr.t)
    speed = np.linalg.norm(np.asarray(tr.vel_b), axis=1)
    v_bo = float(np.interp(e.burn_time, t, speed))
    alt = np.asarray(tr.pos)[:, 2]
    S = "Flight"
    A_ref = math.pi * cfg.body.radius ** 2
    q_max = float(summ["max_q_pa"])
    m_mid = m0 - 0.5 * mp
    dv_drag = [0.5 * q_max * cd * A_ref / m_mid * e.burn_time for cd in (0.3, 0.6)]   # mean q about half of max q
    decel_g = [q_max * cd * A_ref / (m0 - mp) / G0 for cd in (0.3, 0.6)]
    a_rail = e.thrust_sl / m0 - G0 * math.sin(el)
    out = [
        _mk(S, "Burnout speed (ideal rocket equation less gravity loss)",
            "dv = Isp g0 ln(m0/mf) - g sin(elev) t_burn,  Isp = F/(mdot g0)",
            {"thrust": _v(e.thrust_sl, "N"), "mdot": _v(e.mdot, "kg/s"), "Isp (hand)": _v(isp, "s"), "lift-off mass": _v(m0, "kg"),
             "propellant": _v(mp, "kg"), "burn time": _v(e.burn_time, "s"), "elevation": _v(la.elevation_deg, "deg")},
            dv_grav, v_bo, "m/s",
            "Within 15 % above the sim: drag and the thrust-vs-altitude gain are left out, so the hand value is somewhat high.",
            (0.95, 1.15), why=f"drag over the burn is not in the hand formula: with a drag coefficient of 0.3-0.6 (an assumption for a slender body, separate from the sim's value), mean q about half of the sim's max q, the loss is {dv_drag[0]:.0f}-{dv_drag[1]:.0f} m/s, giving {dv_grav - dv_drag[1]:.0f}-{dv_grav - dv_drag[0]:.0f} m/s against the sim's {v_bo:.0f}"),
        _mk(S, "Apogee (drag-free upper bound)", "h = h_bo + v_vert^2 / (2 g),  v_vert = dv sin(elev),  h_bo = (v_vert/2) t_burn",
            {"burnout speed (hand)": _v(dv_grav, "m/s"), "elevation": _v(la.elevation_deg, "deg")},
            h_ap_bound, float(tr.apogee), "m",
            "Between 1 and 1.6 of the sim: a drag-free flight must go higher than a flight with drag. Drag removes 10-40 % for a slender vehicle.",
            (1.0, 1.6), why=f"a bound need not be tight when drag is large: at burnout the drag deceleration is {decel_g[0]:.1f}-{decel_g[1]:.1f} g for Cd 0.3-0.6 (assumed), against 1 g gravity, so the coast climbs far less than a drag-free coast. For reference the drag-free coast from the sim's own burnout state would reach {float(np.interp(e.burn_time, t, alt)) + (v_bo * math.sin(el)) ** 2 / (2 * G0):.0f} m"),
        _mk(S, "Rail exit speed", "v = sqrt(2 a L),  a = F/m0 - g sin(elev)",
            {"thrust": _v(e.thrust_sl, "N"), "lift-off mass": _v(m0, "kg"), "rail length": _v(la.rail_length, "m")},
            math.sqrt(2.0 * a_rail * la.rail_length), float(summ["rail_exit_speed"]), "m/s",
            "Within 5 %: constant acceleration over a short rail. Drag and friction are small at these speeds.", (0.95, 1.05),
            why="mass loss and drag over the rail") if "rail_exit_speed" in summ else None,
    ]
    out = [c for c in out if c is not None]
    # max q: hand estimate at burnout where the vehicle is fastest
    out.append(_mk(S, "Dynamic pressure at burnout (sanity check of the max q)", "q = rho v^2 / 2 at burnout (speed and altitude from the hand estimate, standard atmosphere density)",
                   {"speed": _v(dv_grav, "m/s"), "altitude (hand)": _v(h_bo, "m"), "rho (standard atmosphere)": _v(atm.density(la.site_altitude + h_bo), "kg/m3")},
                   0.5 * atm.density(la.site_altitude + h_bo) * dv_grav ** 2 / 1e3, float(summ["max_q_pa"]) / 1e3, "kPa",
                   "Within a factor 1.5: max q is at or just before burnout for a fast, short burn. The hand uses hand speed and altitude.",
                   (0.67, 1.5), why="max q occurs away from burnout, or the hand burnout speed and altitude are off"))
    return out


# --------------------------------------------------------------------------------------------------------------
# fast 2-D flow solver (bsep_sim/cfd/euler2d.py)
# --------------------------------------------------------------------------------------------------------------

def flow_field_checks(field, res) -> list[HandCheck]:
    """Hand calcs for the 2-D Euler thrust-chamber solution. Gas: gamma, R and T0 are those the solver was given: taken
    from `field.gas` if present, else from the engine result (gamma and MW from CEA, T0 = Tc eta_c*^2)."""
    o, ch, con = res.config.operating, res.config.chamber, res.contour
    sm = field.summary
    gas = getattr(field, "gas", None) or {}
    if gas:
        g, R, T0, p0, pa = (float(gas[k]) for k in ("gamma", "R", "T0", "p0", "p_amb"))
    else:
        # the gas the solver is given by euler2d.from_engine: R = Ru/MW, gamma = cp/(cp - R) with the CEA frozen chamber
        # cp, T0 = Tc eta_c*^2, p0 = Pc (stated here, recomputed by hand arithmetic from CEA)
        from bsep_sim.thermochem import cea
        tr = cea.chamber_transport(o.pc, o.of, ch.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
        R = RU / float(res.perf.mw_chamber)
        g = tr.cp / (tr.cp - R)
        T0, p0, pa = float(res.perf.tc) * o.eta_cstar ** 2, float(o.pc), 101325.0
    At = math.pi * con.r_t ** 2
    mdot = p0 * At * math.sqrt(g / (R * T0)) * (2.0 / (g + 1.0)) ** ((g + 1.0) / (2.0 * (g - 1.0)))
    M_e = mach_from_eps(ch.eps, g, True)
    pe = p0 * p_over_p0(M_e, g)
    cf_v = cf_formula(g, ch.eps, pe / p0, 0.0)
    cf_a = cf_formula(g, ch.eps, pe / p0, pa / p0)
    S = "Flow field (2-D Euler)"
    inp = {"gamma": _v(g), "R": _v(R, "J/(kg K)"), "T0": _v(T0, "K"), "p0": _v(p0 / 1e5, "bar"), "p_amb": _v(pa / 1e3, "kPa"),
           "throat radius": _v(con.r_t * 1e3, "mm"), "area ratio": _v(ch.eps)}
    Rr = ch.r1_over_rt
    cd_h = 1.0 - (g + 1.0) / (96.0 * Rr * Rr)
    out = [
        _mk(S, "Mass flow", "mdot = p0 At sqrt(g/(R T0)) (2/(g+1))^((g+1)/(2(g-1)))", inp, mdot, sm["mdot"], "kg/s",
            "Within 1 % of the 1-D value times Cd: choked ideal flow, the solver resolves the sonic-line curvature, which is the Cd effect (below 0.5 % at R = 4).",
            (0.99, 1.01 / 0.995)),
        _mk(S, "Throat discharge coefficient", "Cd = 1 - (g+1)/(96 R^2),  R = throat curvature radius / r_t", {**inp, "R": _v(Rr)},
            cd_h, sm["cd"], "-", "Within 0.3 %: leading term of the Hall series.", (0.997, 1.003),
            why="the leading term in R is too coarse at R = 1.5. The form in 1 + R of the Nozzle section is inside the band"),
        _mk(S, "Vacuum thrust", "F = Cf_vac p0 At,  Cf from the isentropic relation (Sutton 3-30)", {**inp, "M_e": _v(M_e)},
            cf_v * p0 * At * cd_h, sm["thrust_vac"], "N",
            "Within 2 %: a 2-D nozzle loses a little to flow divergence at the exit (cos-lambda effect, about 1 % for a 10 deg exit angle) and the hand has none. The Cd factor is in.",
            (0.98, 1.03), why="exit-plane divergence loss of the contoured nozzle (about 1 % for a 10 deg exit half angle)"),
        _mk(S, "Ambient thrust", "F = (Cf_vac - pa/p0 eps) p0 At", {**inp, "M_e": _v(M_e)},
            (cf_a * p0 * At) * cd_h, sm["thrust_amb"], "N", "Within 2 %: same as vacuum. Ambient pressure term is exact.", (0.98, 1.03),
            why="exit-plane divergence loss"),
        _mk(S, "Mean exit pressure", "pe = p0 (1 + (g-1)/2 M_e^2)^(-g/(g-1))", {**inp, "M_e": _v(M_e)}, pe, sm["p_exit_mean"], "Pa",
            "Within 5 %: the 2-D solution is non-uniform across the exit plane (wall pressure differs from axis).", (0.95, 1.05),
            why="a contoured nozzle's exit flow is not uniform: the mean pressure differs from the 1-D value"),
        _mk(S, "Mean exit Mach number", "A/A* = (1/M)[2/(g+1)(1+(g-1)/2 M^2)]^((g+1)/(2(g-1)))", {**inp},
            M_e, sm["mach_exit_mean"], "-", "Within 3 %: 1-D against the 2-D plane average.", (0.97, 1.03),
            why="non-uniform exit plane (2-D flow)"),
    ]
    # plume: first shock cell by Prandtl-Pack against the axis pressure, if the solved field carries it
    plume = next((b_ for b_ in field.blocks if isinstance(b_, dict) and b_.get("name") == "plume"), None)
    if plume is not None:
        xn, rn = np.asarray(plume["x"], float), np.asarray(plume["r"], float)
        xc = 0.25 * (xn[:-1, :-1] + xn[1:, :-1] + xn[:-1, 1:] + xn[1:, 1:])
        rc = 0.25 * (rn[:-1, :-1] + rn[1:, :-1] + rn[:-1, 1:] + rn[1:, 1:])
        j0 = int(np.argmin(rc.mean(axis=0)))                 # the column of cells next to the axis
        xs, ps = xc[:, j0], np.asarray(plume["p"], float)[:, j0]
        Mj = math.sqrt(2.0 / (g - 1.0) * ((p0 / pa) ** ((g - 1.0) / g) - 1.0))
        Dj = 2.0 * con.r_t * math.sqrt(_area_mach(Mj, g))
        L_hand = 1.306 * Dj * math.sqrt(Mj * Mj - 1.0)
        idx = [i for i in range(1, len(xs) - 1) if ps[i] < ps[i - 1] and ps[i] <= ps[i + 1]]
        if len(idx) >= 2:
            L_sim = float(xs[idx[1]] - xs[idx[0]])
            out.append(_mk(S, "First shock-cell length of the plume (spacing of the first two axis-pressure minima)",
                           "Prandtl-Pack: L = 1.306 D_j sqrt(M_j^2 - 1),  M_j, D_j of the fully expanded jet",
                           {"M_j (p0/pa)": _v(Mj), "D_j": _v(Dj * 1e3, "mm")}, L_hand * 1e3, L_sim * 1e3, "mm",
                           "Within 25 %: the formula is for a nearly pressure-matched jet. This nozzle exits at about 0.85 of ambient, and the cell length on the axis depends on the strength of the first disc.",
                           (0.75, 1.25), why="a jet that is not pressure-matched at the exit, and the axis pressure minima mark the shock-reflection points. The cell ends lie elsewhere"))
    return out


class _ScaledGas:
    # q below is the plain-Bartz form: it is only used when the gas side is plain (see sensitivity_checks)
    """The hand Bartz gas side with the film coefficient multiplied by s (T0 unchanged)."""

    def __init__(self, gas, s):
        self.gas, self.s, self.T0 = gas, s, gas.T0

    def h(self, x, Twg):
        return self.s * self.gas.h(x, Twg)

    def q(self, x, Twg):
        return self.h(x, Twg) * (self.T0 - Twg)


def sensitivity_checks(sens, cfg, res=None) -> list[HandCheck]:
    """Closed-form derivatives against the what-if sensitivity table `sens` (optimise.sensitivity.SensitivityResult) of config `cfg`.
    Bands are written here before any comparison. `res` (the base EngineResult) enables the two checks that need the base wall and coolant state."""
    from bsep_sim.thermochem import cea
    S = "Sensitivity"
    o, c = cfg.operating, cfg.chamber
    row = lambda i, out: next((r for r in sens.rows if r["input"] == i and r["output"] == out), None)  # noqa: E731
    perf = lambda pc, of: cea.performance(pc, of, c.eps, o.ipa_dfh_source, frozen=o.frozen, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop)  # noqa: E731
    out = []
    if cfg.film is not None:
        return out
    r = row("of", "isp_ideal_s")
    if r is not None and r["dydx"] == r["dydx"]:
        h = 0.01
        isp = lambda of: o.eta_cstar * perf(o.pc, of).cstar * perf(o.pc, of).cf_amb / G0  # noqa: E731
        out.append(_mk(S, "d Isp / d (O/F), sea-level ideal Isp, from two CEA points", "(Isp(R(1+h)) - Isp(R(1-h))) / (2 h R),  Isp = eta c* Cf_amb / g0, h = 1 %",
                       {"Pc": _v(o.pc / 1e5, "bar"), "O/F": _v(o.of), "eps": _v(c.eps), "eta_c*": _v(o.eta_cstar), "sensitivity step": r["step"]},
                       (isp(o.of * (1 + h)) - isp(o.of * (1 - h))) / (2 * h * o.of), r["dydx"], "s per unit O/F",
                       "Within 3 %: the same CEA, a 1 % step against the table's central step. They differ by the third derivative over the step.", (0.97, 1.03)))
    r = row("pc", "isp_ideal_s")
    if r is not None and r["elasticity"] == r["elasticity"]:
        p = perf(o.pc, o.of)
        out.append(_mk(S, "d ln Isp / d ln Pc, sea-level ideal Isp, fixed area ratio", "Cf_amb = Cf_vac - eps pa / Pc, c* and Cf_vac almost Pc-independent:  d ln Isp / d ln Pc = eps pa / (Pc Cf_amb)",
                       {"eps": _v(c.eps), "pa": _v(o.p_amb / 1e5, "bar"), "Pc": _v(o.pc / 1e5, "bar"), "Cf_amb (CEA)": _v(float(p.cf_amb))},
                       c.eps * o.p_amb / (o.pc * float(p.cf_amb)), r["elasticity"], "-",
                       "Between 0.85 and 1.02 of the sim: the hand value leaves out the small rise of c* and Cf_vac with Pc (less dissociation), which are positive, so it should not exceed the sim.",
                       (0.85, 1.02)))
    r = row("delivery_pressure", "pressure_margin_bar")
    if r is not None and r["dydx"] == r["dydx"] and cfg.feed is not None:
        out.append(_mk(S, "d (fuel pressure margin) / d (fuel delivery pressure)", "margin = p_delivery - p_required, and p_required does not depend on p_delivery:  d margin / d p_delivery = 1",
                       {"p_delivery": _v(cfg.feed.p_fuel_delivery / 1e5, "bar"), "sensitivity step": r["step"]}, 1.0, r["dydx"], "bar per bar",
                       "Within 0.1 %: an identity of the feed budget (analysis._budget); any other value means the delivery pressure leaks into the march.", (0.999, 1.001)))
    if res is not None and res.regen is not None:
        circ = getattr(res, "circuits", None)
        r = row("coolant_T_in", "T_coolant_out_K")
        if r is not None and r["dydx"] == r["dydx"] and circ:
            _, cool, Tin, Tout = circ[0]["cfg"], circ[0]["cool"], circ[0]["cfg"].T_in, float(circ[0]["T_out"])
            T0 = float(res.summary["T0_gas"])
            Tbm = 0.5 * (Tin + Tout)
            pm = float(np.mean(_st(res)["p"]))
            a, b = cool.state_Tp(Tin, pm), cool.state_Tp(Tout, pm)
            alt = (a.cp - (b.h - a.h) / (T0 - Tbm)) / b.cp
            out.append(_mk(S, "d T_coolant_out / d T_coolant_in", "q = (T0 - Tb)/R at fixed R, Q = m cp dT:  d Tout / d Tin = 1 - (Tout - Tin) / (T0 - Tb_mean)",
                           {"T0": _v(T0, "K"), "Tin, Tout": f"{Tin:.1f}, {Tout:.1f} K", "mean bulk T": _v(Tbm, "K")},
                           1.0 - (Tout - Tin) / (T0 - Tbm), r["dydx"], "K/K",
                           "Between 0.8 and 1.05 of the sim: a warmer inlet cuts the heat flux a little (Tb in the driving difference), so the rise falls slightly. The hand value holds cp fixed, "
                           "which fails near the pseudo-critical peak of IPA (the outlet is within a few kelvin of its critical temperature).", (0.8, 1.05),
                           why=f"cp is not constant: a warmer inlet adds cp(Tin) dTin of enthalpy, which cp(Tout) turns into temperature at the outlet, where IPA is near its critical point. "
                               f"With the enthalpy balance dTout/dTin = [cp_in - (h_out - h_in)/(T0 - Tb_mean)] / cp_out (cp_in {a.cp:.0f}, cp_out {b.cp:.0f} J/(kg K)) the hand value is {alt:.3f}, "
                               f"ratio {alt / r['dydx']:.3f}: the sim lies between the two hand values. The rest of the gap (one mean pressure, the heat flux response through h_c) is not resolved by hand"))
        r = row("gas_scale", "T_wg_max_K")
        c1 = _circuit(res)
        if r is not None and r["dydx"] == r["dydx"] and c1 is not None and _gas_is_plain(res):
            st = _st(res)
            gas = _Gas(res)
            i = int(np.argmax(st["T_wg"]))
            d = (r["x_hi"] - r["x0"]) / r["x0"]
            Tw = lambda f: _station_balance(res, _ScaledGas(gas, f), c1["cfg"], c1["cool"], st, i)["Twg"]  # noqa: E731
            out.append(_mk(S, "d T_wg(max) / d (gas-side scale), at the hottest station", "three series resistances (gas film, wall, coolant fin) at that station with the coolant bulk state held. Film coefficient x (1 +- d)",
                           {"station x": _v(float(st["x"][i]) * 1e3, "mm"), "bulk T (sim)": _v(float(st["T_b"][i]), "K"), "d": _v(d)},
                           (Tw(1 + d) - Tw(1 - d)) / (2 * d * r["x0"]), r["dydx"], "K per unit scale",
                           "Between 0.75 and 1.02 of the sim: the hand network holds the coolant bulk temperature at the station, while the sim also heats the coolant more upstream, which raises the wall further. "
                           "So the hand value should not exceed the sim.", (0.75, 1.02),
                           why="the expectation above had the wrong sign. The bulk state is not held in the sim: a larger heat load warms the coolant by a fraction of a kelvin at this station, which lowers its "
                               "viscosity and raises the Dittus-Boelter h_c (about 2 % per 10 % of scale on the 1 kN example), and that more than offsets the extra wall rise. The plane-wall "
                               "form is not the cause: with the cylindrical wall the hand base wall temperature matches the sim exactly and the derivative moves by 0.5 %"))
    return out


# --------------------------------------------------------------------------------------------------------------
# output
# --------------------------------------------------------------------------------------------------------------

def to_rows(checks) -> list[dict]:
    """Flat dicts (strings and numbers only) for tables and CSV."""
    return [dict(sim=c.sim, quantity=c.quantity, hand=c.hand, sim_value=c.sim_value, unit=c.unit, ratio=c.ratio,
                 status=c.status, formula=c.formula, inputs="; ".join(f"{k} = {v}" for k, v in c.inputs.items()),
                 expected=c.expected, note=c.note) for c in checks]


def summarise(checks) -> dict:
    n = {s: 0 for s in STATUSES}
    for c in checks:
        n[c.status] += 1
    return n


# --------------------------------------------------------------------------------------------------------------
# docs page (generated from the code so the numbers match)
# --------------------------------------------------------------------------------------------------------------

ROOT = None


def _root():
    from pathlib import Path
    return Path(__file__).resolve().parents[2]


# Manifold CFD case (docs/verification/manifold-cfd-results.md): 9 stubs 1.5 x 3.0 x 40 mm, the last 30 mm a Darcy-Forchheimer
# zone with f = 367.8 1/m, fed from a 6.4 mm square ring through a 6.4 mm square port 30 mm long.
def _manifold_case():
    rho, mu, n, a, b = 792.0, 2.0e-3, 9, 1.5e-3, 3.0e-3
    mdot, side = 0.314, 6.4e-3
    u = mdot / n / (rho * a * b)
    dh = 2.0 * a * b / (a + b)
    up = mdot / (rho * side ** 2)
    q, qp = 0.5 * rho * u * u, 0.5 * rho * up * up
    return dict(u=u, q=q, f=friction_factor(rho * u * dh / mu, 0.0), friction=friction_factor(rho * u * dh / mu, 0.0) * 0.040 / dh * q,
                porous=0.5 * rho * 367.80 * 0.030 * u * u, up=up, qp=qp, fp=friction_factor(rho * up * side / mu, 0.0), side=side)


MANIFOLD_CFD = _manifold_case()
K_ENTRY = 0.5             # sharp-edged pipe entrance, on the pipe velocity head (textbook)


def manifold_cfd_checks(folder=None) -> list[HandCheck]:
    """Hand checks of the ring-manifold CFD pressures, coarse and fine mesh. `folder` holds coarse/ and fine/ summary.csv
    (default data/verification/manifold_cfd)."""
    import csv
    from pathlib import Path
    folder = Path(folder) if folder else _root() / "data/verification/manifold_cfd"
    S, c = "Manifold CFD", MANIFOLD_CFD
    q, qp = c["q"], c["qp"]
    inp = {"fluid": "rho 792 kg/m3, mu 2e-3 Pa s", "stub": "1.5 x 3.0 mm, 40 mm, last 30 mm Darcy-Forchheimer f = 367.8 1/m",
           "flow": "0.314 kg/s over 9 stubs", "stub speed, head": f"{c['u']:.2f} m/s, {q / 1e3:.1f} kPa", "stub friction factor": _v(c["f"])}
    out = []
    for mesh in ("coarse", "fine"):
        path = folder / mesh / "summary.csv"
        if not path.is_file():
            continue
        with path.open(encoding="utf-8") as f:
            sm = {r["quantity"]: float(r["value"]) for r in csv.DictReader(f)}
        p_exit, p_in = sm["p_stub_exit_mean_Pa"], sm["p_stub_inlet_total_mean_Pa"]
        cfd = (p_in - p_exit) / 1e5
        out.append(_mk(S, f"Stub exit total pressure (= dynamic head), {mesh} mesh", "q = (1/2) rho u^2,  u = (mdot/9)/(rho A)", inp, q, p_exit,
                       "Pa", "Within 5 %: static outlets at 0, so the exit total pressure is the dynamic head of a uniform stub flow.",
                       (0.95, 1.05), why="non-uniform stub exit velocity"))
        alpha = p_exit / q                 # <u^3>/<u>^3: the CFD's own flow-averaged exit head over the uniform one
        bare = c["porous"] + c["friction"]
        full = alpha * c["porous"] + c["friction"] + K_ENTRY * q
        out.append(_mk(S, f"Stub inlet total to exit total (porous zone + wall friction), {mesh} mesh",
                       "dp = (1/2) rho f_DF L u^2 (30 mm) + f (L/Dh)(rho u^2/2) over the full 40 mm",
                       {**inp, "porous": _v(c["porous"] / 1e5, "bar"), "friction": _v(c["friction"] / 1e5, "bar")}, bare / 1e5, cfd, "bar",
                       "Within 3 %: the porous coefficient was sized to 4.19 bar. Wall friction adds about 0.25 bar.", (0.97, 1.03),
                       why="two terms are missing. The flow separates at the sharp stub entry and mixes out downstream of the inlet plane "
                           f"(K = 0.5, {K_ENTRY * q / 1e5:.2f} bar), and the porous loss goes with u^3 averaged over the section "
                           f"(profile factor {alpha:.3f} from the exit head, {(alpha - 1) * c['porous'] / 1e5:.2f} bar). With both: "
                           f"{full / 1e5:.3f} bar, ratio {full / 1e5 / cfd:.3f}"))
        out.append(_mk(S, f"Stub loss with entry loss and velocity profile, {mesh} mesh",
                       "dp = alpha (1/2) rho f_DF L u^2 + f (L/Dh) q + 0.5 q,  alpha = exit total pressure / q",
                       {**inp, "alpha": _v(alpha), "K entry": "0.5 (sharp-edged entrance)"}, full / 1e5, cfd, "bar",
                       "Within 3 %: every loss between the two planes is counted. alpha comes from the same CFD run (exit plane).", (0.97, 1.03)))
        ring = c["qp"] * (1.0 + c["fp"] * 0.030 / c["side"]) + 0.25 * qp / 3.0
        out.append(_mk(S, f"Port total to stub inlet total, {mesh} mesh",
                       "dp = q_port (1 + f L/D) + (1/3) (q_port / 4)",
                       {"port speed, head": f"{c['up']:.2f} m/s, {qp / 1e3:.1f} kPa", "port": "6.4 mm square, 30 mm long",
                        "ring head": "half the flow each way, falling linearly to zero, lost at the turn into each stub: mean 1/3 of q_port/4"},
                       ring / 1e5, sm["dp_ring_port_to_stub_inlet_mean_Pa"] / 1e5, "bar",
                       "Within 20 %: the port jet head is taken as fully lost in the ring.", (0.8, 1.2)))
        out.append(_mk(S, f"Total pressure from the port to the outlets, {mesh} mesh", "ring loss + stub loss + exit head", inp,
                       (ring + full + alpha * q) / 1e5, sm["dp_total_port_to_outlet_Pa"] / 1e5, "bar", "Within 5 %.", (0.95, 1.05)))
    return out


CFD_TOOL = "tools/handcalc_cfd.py"
CFD_GROUPS = ("Gas-side CFD", "Coolant CFD", "Wall FE")          # worked out by CFD_TOOL, which is not in the public repository


def cfd_checks() -> tuple[list[HandCheck], list[str]]:
    """(hand checks of the CFD and FE result files, what could not be checked and why). The manifold CFD is checked by the code here. The
    other groups need a script that is not in the public repository, and join in when a copy is there."""
    import importlib.util
    out = manifold_cfd_checks()
    left = [] if out else ["Manifold CFD: its result files are in the repository (data/verification/manifold_cfd) and not in an installed copy"]
    path = _root() / CFD_TOOL
    if path.is_file():
        spec = importlib.util.spec_from_file_location("handcalc_cfd", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        out += [k for k in mod.cfd_checks() if k.sim != "Manifold CFD"]
    else:
        left += [f"{g}: the script {CFD_TOOL} is not in the public repository" for g in CFD_GROUPS]
    return out, left


def collect(engine_configs=("configs/demo_3kN_40bar.yaml",),
            flight_config="configs/flight_example.yaml", progress=print):
    """Run everything. Returns a list of (config label, HandCheck)."""
    import yaml
    from bsep_sim.cfd import euler2d
    from bsep_sim.engine import analysis, io
    from bsep_sim.engine.config import Transient
    from bsep_sim.flight.config import FlightConfig
    root = _root()
    out = []
    for i, c in enumerate(engine_configs):
        cfg = io.load(root / c)
        progress(f"analysing {c}")
        res = analysis.analyze(cfg)
        label = cfg.name
        out += [(label, k) for k in engine_checks(res)]
        if i == 0:
            progress("transient")
            bare = analysis.analyze(cfg.model_copy(update={"deposit": None, "gas_side": cfg.gas_side.model_copy(update={"radiation": False})}))              # as the hand formulas
            run = analysis.transient(bare, cfg.transient or Transient(closeout_thickness=1e-3))
            out += [(label, k) for k in transient_checks(bare, run)]
            progress("2-D flow field")
            field = euler2d.from_engine(res, plume=False)
            out += [(label, k) for k in flow_field_checks(field, res)]
    progress("flight")
    fcfg = FlightConfig.model_validate(yaml.safe_load((root / flight_config).read_text(encoding="utf-8")))
    out += [(fcfg.name, k) for k in flight_checks(fcfg)]
    progress("OpenFOAM and FE data")
    out += [("data/verification", k) for k in cfd_checks()[0]]
    return out


def _cell(x):
    return str(x).replace("|", "/").replace("\n", " ").replace("*", "\\*")


def _num(x, unit=""):
    return f"{x:.4g}" + (f" {unit}" if unit and unit != "-" else "")


PAGE_HEAD = """---
facts:
  Compares: Results of the software with one to a few lines of textbook formula
  Count: "{count}"
  Command line: "`bsep handcalc my_engine.yaml --out hand.csv`"
  Code: "`bsep_sim/validation/handcalc.py`, tests in `tests/test_handcalc.py`"
---
# Hand calculations

Each result on this page has been worked out a second time with a formula that needs only a calculator. The hand value does not call the function it checks. Inputs that both share, such as the gas temperature and the geometry, come from the software and are listed under each table.

How close the two should be was written down before they were compared. That band is never widened afterwards.

| Result | Meaning |
|---|---|
| lines up | hand value over software value is inside the band |
| explained difference | outside the band, for a reason that is given |
| does not line up | outside the band, and the reason is not known |

The engine is the demo engine and the vehicle is the example rocket. The transient section leaves out the silica layer and radiation, and has 1 mm of closeout over the channels. To check your own design, run the command in the table above on its file.
"""

PAGE_FOOT = """## Not covered

- The speed of the coolant in a ring manifold, because the demo engine has no manifold block. The manifold CFD case has its own table above
- The 3-D finite-element sector and the CFD of the nozzle, plume and injector
- The CFD of the gas side and of the coolant channel, which was withdrawn, and the wall sections of a test case that this manual does not describe. [Removed results](index.md#removed-results) says which of them did not line up
- The shock cells of the plume. The check exists and runs when a design has a plume block

## Write this page again

```bash
python -m bsep_sim.validation.handcalc docs
```

The page is generated, so change `bsep_sim/validation/handcalc.py` and not this file. The run takes about a minute.
"""


def render(items, left=()) -> str:
    """Markdown page from collect()'s output. left: the groups that could not be checked, with the reason."""
    checks = [c for _, c in items]
    n = summarise(checks)
    groups = {}
    for lab, c in items:
        groups.setdefault(c.sim, []).append((lab, c))
    L = [PAGE_HEAD.format(count=f"{len(checks)} results. {n['lines up']} line up, {n['explained difference']} differ for a stated reason, "
                                f"{n['does not line up']} not explained")]
    L += ["## Does not line up", ""]
    bad = [c for c in checks if c.status == "does not line up"]
    L += [f"- {c.sim}, {c.quantity}. By hand {_num(c.hand, c.unit)}, software {_num(c.sim_value, c.unit)}. {_why(c)}" for c in bad] or ["None."]
    L += [""]
    for g, rows in groups.items():
        multi = len({lab for lab, _ in rows}) > 1
        name = lambda lab, c: _cell(f"{c.quantity} ({lab})" if multi else c.quantity)          # noqa: E731, B023
        L += [f"## {g}", "", "| Quantity | Formula | By hand | Software | Ratio | Result |", "|---|---|---:|---:|---:|---|"]
        L += [f"| {name(lab, c)} | {_cell(c.formula)} | {_num(c.hand, c.unit)} | {_num(c.sim_value, c.unit)} | {c.ratio:.3f} | {c.status} |"
              for lab, c in rows]
        L += [""]
        diff = [(lab, c) for lab, c in rows if c.status == "explained difference"]
        if diff:
            L += ["Reasons for the differences:", ""] + [f"- {name(lab, c)}: {_why(c)}" for lab, c in diff] + [""]
        L += ["<details><summary>Inputs and expected closeness</summary>", ""]
        L += [f"- {name(lab, c)}. {_cell(c.expected)} Inputs: " + _cell(", ".join(f"{k} = {v}" for k, v in c.inputs.items())) + "." for lab, c in rows]
        L += ["", "</details>", ""]
    foot = PAGE_FOOT if not left else PAGE_FOOT.replace("## Write this page", "\n".join(f"- **Not checked.** {x}" for x in left) + "\n\n## Write this page")
    return "\n".join(L) + "\n" + foot


def _why(c):
    """The reason in a check's note, without the ratio that the table already gives."""
    return _cell(re.sub(r"^ratio [-+.\dnaninf]+, (in|out)side the band( and no cause established)?[:.]?\s*", "", c.note)) or "No reason is known."


def write(path="docs/verification/hand-calcs.md", **kw):
    from pathlib import Path
    p = Path(path)
    p = p if p.is_absolute() else _root() / p
    p.write_text(render(collect(**kw), cfd_checks()[1]), encoding="utf-8")
    return p


def _main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Regenerate docs/verification/hand-calcs.md from the code.")
    ap.add_argument("what", choices=["docs"])
    ap.add_argument("--out", default="docs/verification/hand-calcs.md")
    a = ap.parse_args(argv)
    p = write(a.out)
    print(f"written to {p}")


if __name__ == "__main__":
    _main()
