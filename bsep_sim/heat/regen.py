# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Steady 1-D regenerative-cooling march: hot-gas wall, liner conduction, rectangular channels with ribs (fins).

Per station along the contour arc length s, with coolant bulk state known, the hot-wall temperature T_wg is found
so that three heat fluxes per unit hot-wall area agree:
  gas side      q = h_g(T_wg) (T_drive - T_wg)                         (callable gas_q)
in W per metre per channel:
  gas side      Q' = q p_g,  p_g = 2 pi r / n (hot-wall perimeter share)
  liner         Q' = 2 pi k_w(T_mean) (T_wg - T_wc) / (n ln((r + t)/r))   (radial conduction, k at the mean T)
  coolant side  Q' = h_c (T_wc - T_b) (w + 2 eta h)                        (callable coolant_h)
with w the channel width, h the channel height, pitch 2 pi (r + t)/n at the liner's coolant face, land b = pitch - w,
and eta = tanh(mL)/(mL), m = sqrt(2 h_c / (k_w b)), L = h, b = land width (straight rectangular fin with
an adiabatic tip at the closeout: the closed-form solution of the 1-D fin equation). The coolant then advances by
  dH = Q' ds / mdot_ch,    dp = -(f/D_h) (G^2 / 2 rho) ds - G du   (u = G/rho; momentum in a channel of varying
  area: mdot du = -A dp - wall shear, so the acceleration term is G du, not d(G^2/rho), which holds only at constant area)
with Darcy f from the Colebrook equation (GFSSP v6 Eq 23, NTRS 20160005401) at the channel roughness.

Helical channels (Channels.helix = angle alpha to the generatrix, width/land given circumferentially): the flow
section is normal to the channel, w_n = w cos(alpha), b_n = b cos(alpha); per metre of meridional wall the
coolant-side area is (w_n + 2 eta h)/cos(alpha) and the friction path is ds/cos(alpha). Straight channels: alpha = 0.

Branched channels (Channels.branch): each channel splits into m equal branches over part of the span; pitch and flow per
branch are divided by m there. Where the number changes, the total flow area steps and the march takes a loss for it (split_loss).

Model-form limits (not uncertainties): 1-D conduction through the liner (no circumferential or axial conduction),
1-D fin, fully developed friction, no curvature or rib-shadow effects on h_c. Verification: tests/test_heat_regen.py.
"""

from __future__ import annotations

import importlib
import math
import types
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from scipy.optimize import brentq
from scipy.special import wrightomega


def colebrook(re, rel_rough):
    """Darcy friction factor, Colebrook equation 1/sqrt(f) = -2 log10(e/(3.7 D) + 2.51/(Re sqrt f)).
    Solved in closed form with y = e/(3.7 D) + 2.51 x/Re, x = 1/sqrt(f) and c = 2 (2.51/Re)/ln 10: the equation becomes
    y/c + ln(y/c) = e/(3.7 D)/c - ln c, so y/c is the Wright omega function of the right-hand side. One root, any Re > 0."""
    if not re > 0 or rel_rough < 0:
        raise ValueError("need Re > 0 and roughness >= 0")
    c = 2.0 * 2.51 / re / math.log(10.0)
    x = -2.0 * math.log10(c * float(wrightomega(rel_rough / 3.7 / c - math.log(c))))
    return 1.0 / (x * x)


def fin_efficiency(h_c, k_w, land, height):
    if land <= 0 or height <= 0:
        return 1.0
    mL = math.sqrt(2.0 * h_c / (k_w * land)) * height
    return math.tanh(mL) / mL if mL > 1e-12 else 1.0


def roof_angles(helix, slope, overhang, nozzle_up=True):
    """Gable angles (g1 from the liner to the apex, g2 from the apex to the closeout, rad) that hold both roof facets of a
    vertically printed helical channel at least `overhang` rad from horizontal where the wall slope dr/dx is `slope`.
    In the section normal to the channel the build direction has components U_n = sin(helix) cos(b) across the channel and
    U_r = -/+ sin(b) outward (nozzle up / down), b = atan(slope). Facet normals (cos g1, -sin g1) and (cos g2, sin g2) must
    give U.N <= cos(overhang). A plain side wall (0, 0) is returned where it already meets the limit."""
    b = math.atan(slope)
    un, ur = math.sin(helix) * math.cos(b), (-1.0 if nozzle_up else 1.0) * math.sin(b)
    lim = math.cos(overhang)
    if un <= lim:
        return 0.0, 0.0
    phi, d = math.acos(lim / math.hypot(un, ur)), math.atan2(ur, un)
    return phi - d, phi + d


@dataclass
class Channels:
    n: int
    width: Callable[[float], float]       # m, function of x
    height: Callable[[float], float]      # m
    wall: Callable[[float], float]        # m, liner (hot-wall) thickness
    roughness: float = 0.0                # m, absolute (equivalent sand-grain) roughness
    helix: Callable[[float], float] | None = None   # rad, channel angle to the generatrix; widths circumferential
    n_circ: int | None = None             # channels sharing the circumference (default n); n/2 per leg when two
    #                                       interleaved legs (up-and-back) carry the same flow in opposite directions
    gable_deg: float = 0.0                # deg, printed roof (one side wall) turned into a gable about its mid height;
    #                                       area-preserving: width stays the mean width, the liner floor narrows
    fillet: float = 0.0                   # m, radius of the four corners
    ra: float | None = None               # m, measured arithmetic roughness: ks/Dh = 18 Ra/Dh - 0.05 (Stimpson et al.
    #                                       2016 Eq 9, LPBF IN718 and CoCr channels, Ra/Dh 0.009-0.03); replaces roughness
    ra_kind: str | None = None            # 'line', 'areal_filtered' or 'areal' roughness, None = not known: for the flag of a smooth channel only
    branch: Callable[[float], int] | None = None   # x -> number of equal branches each channel is split into there
    roof: Callable[[float], tuple] | None = None   # x -> (g1, g2) rad, roof facets that follow the wall slope; replaces gable_deg
    ra_faces: Callable[[float], list] | None = None  # x -> [(Ra_i m, perimeter weight_i, ...)]: Ra of each face by print orientation
    #                                       (heat.roughness_orientation); None = one Ra / roughness for the whole channel
    curvature: Callable[[float], float] | None = None   # x -> path curvature normal to the wall, 1/m (heat.curvature); None = straight-channel
    #                                       h and friction
    ra_mix: str = "ra"                    # how the faces combine: 'ra' area-weighted Ra then Eq 9, 'ks' mean of per-face ks, 'f' mean of per-face f
    roof_shape: str = "gable"             # 'gable' (roof wall bent about an apex, floor narrowed) or 'parallelogram' (both side walls lean the
    #                                       same way by the smaller roof angle, floor keeps the full width, section area w x h)

    def branches(self, x):
        return self.branch(x) if self.branch else 1

    def rel_roughness(self, dh):
        return self.roughness / dh if self.ra is None else max(0.0, 18.0 * self.ra / dh - 0.05)

    def friction(self, re, dh, x=None):
        """Darcy f at the channel roughness. With face roughness (ra_faces) and x: 'ra' = Colebrook at Eq 9 of the perimeter-weighted
        Ra (Eq 9 was fitted to area-weighted Ra, Stimpson et al. 2016 Tables 1-2); 'ks' = Colebrook at the perimeter-weighted
        per-face ks (each face clipped at ks >= 0); 'f' = perimeter-weighted per-face Colebrook f. One angle reproduces rel_roughness."""
        if self.curvature is not None and x is not None:
            from bsep_sim.heat import curvature as cv
            return self._friction_straight(re, dh, x) * cv.friction_factor_ratio(re, dh, self.curvature(x))
        return self._friction_straight(re, dh, x)

    def _friction_straight(self, re, dh, x):
        if self.ra_faces is None or x is None:
            return colebrook(re, self.rel_roughness(dh))
        fc = self.ra_faces(x)
        eq9 = lambda ra: max(0.0, 18.0 * ra / dh - 0.05)
        if self.ra_mix == "ra":
            return colebrook(re, eq9(sum(r * w for r, w, *_ in fc)))
        if self.ra_mix == "ks":
            return colebrook(re, sum(eq9(r) * w for r, w, *_ in fc))
        if self.ra_mix == "f":
            return sum(colebrook(re, eq9(r)) * w for r, w, *_ in fc)
        raise ValueError("ra_mix must be 'ra', 'ks' or 'f'")

    def floor_factor(self, re, dh, x):
        """Factor on h at the liner face of a curved channel (heat.curvature); 1 with the option off. Side walls take h itself."""
        if self.curvature is None:
            return 1.0
        from bsep_sim.heat import curvature as cv
        return cv.face_factor(re, dh, self.curvature(x))

    def roof_facets(self, x):
        """(g1, g2, f): roof facet angles and the apex height as a fraction of the channel height. Parallelogram: one facet over the
        whole height, (g, 0, 1) leaning toward the liner or (0, g, 0) toward the closeout, whichever needs the smaller angle."""
        g1, g2, f = self._gable_facets(x)
        if self.roof_shape == "parallelogram":
            return (g1, 0.0, 1.0) if g1 <= g2 else (0.0, g2, 0.0)
        return g1, g2, f

    def _gable_facets(self, x):
        if self.roof is None:
            return math.radians(self.gable_deg), math.radians(self.gable_deg), 0.5
        g1, g2 = self.roof(x)
        t1, t2 = math.tan(g1), math.tan(g2)
        return g1, g2, t2 / (t1 + t2) if t1 + t2 > 0 else 0.5

    def apex(self, x, h):
        """How far the roof apex stands beyond the channel's floor corner, m."""
        g1, g2, f = self.roof_facets(x)
        if self.roof_shape == "parallelogram":
            return h * math.tan(max(g1, g2))          # the lean of the side walls over the full height
        return f * h * math.tan(g1)

    def heat_widths(self, w, h, x=0.0):
        """(liner floor width, summed length of the two side walls), normal to the channel, fillet arcs included."""
        g1, g2, f = self.roof_facets(x)
        cut = 2.0 * self.fillet * (1.0 - math.pi / 4.0)
        if self.roof_shape == "parallelogram":
            if w - 2.0 * self.fillet <= 0:
                raise ValueError("fillets leave no channel floor at the liner")
            return w - cut, 2.0 * h / math.cos(max(g1, g2)) - 2.0 * cut
        floor = w - 0.5 * self.apex(x, h)
        if floor - 2.0 * self.fillet <= 0:
            raise ValueError("roof gable and fillets leave no channel floor at the liner")
        return floor - cut, h * (1.0 + f / math.cos(g1) + (1.0 - f) / math.cos(g2)) - 2.0 * cut

    @property
    def n_wall(self):
        return self.n_circ or self.n

    def path_factor(self, x):
        return 1.0 / math.cos(self.helix(x)) if self.helix else 1.0

    def section(self, x, r_wall):
        """(w_n, h, t, pitch, b_n, area, D_h): widths normal to the channel; pitch circumferential."""
        w, h, t = self.width(x), self.height(x), self.wall(x)
        pitch = 2.0 * math.pi * (r_wall + t) / (self.n_wall * self.branches(x))
        land = pitch - w
        if land <= 0:
            raise ValueError(f"channel width {w} m exceeds the pitch {pitch} m at x = {x} m")
        c = 1.0 / self.path_factor(x)
        w, land = w * c, land * c
        area = w * h - (4.0 - math.pi) * self.fillet ** 2
        floor, sides = self.heat_widths(w, h, x)
        return w, h, t, pitch, land, area, 4.0 * area / (2.0 * floor + sides)


@dataclass
class StationResult:
    x: list = field(default_factory=list)
    s: list = field(default_factory=list)
    q: list = field(default_factory=list)          # W/m2 at the hot wall
    T_wg: list = field(default_factory=list)
    T_wc: list = field(default_factory=list)
    T_b: list = field(default_factory=list)
    p: list = field(default_factory=list)
    h_c: list = field(default_factory=list)
    eta: list = field(default_factory=list)
    velocity: list = field(default_factory=list)
    psi_floor: list = field(default_factory=list)   # factor on h_c at the liner face of the channel (curvature, boiling)
    boil: list = field(default_factory=list)        # share of psi_floor that comes from boiling, 1 without
    Re: list = field(default_factory=list)          # coolant, bulk properties, hydraulic diameter
    flags: list = field(default_factory=list)

    def arrays(self):
        return {k: np.asarray(v) for k, v in self.__dict__.items() if k != "flags"}


def _wall_cold_side(Twg, Qp, r, t, n, k_wall):
    geo = n * math.log((r + t) / r) / (2.0 * math.pi)
    Twc = Twg - Qp * geo / k_wall(Twg)
    for _ in range(6):
        Twc = Twg - Qp * geo / k_wall(0.5 * (Twg + Twc))
    return Twc


def solve_station(x, r, p, H, s_from_inlet, channels, mdot, coolant, gas, coolant_h, k_wall):
    """Wall heat balance at one station for a known coolant state. Returns a dict."""
    w, h, t, pitch, land, area, dh = channels.section(x, r)
    m = channels.branches(x)
    n_wall = channels.n_wall * m
    pg = 2.0 * math.pi * r / n_wall
    b = coolant.state_ph(p, H)
    floor, sides = channels.heat_widths(w, h, x)
    G = mdot / m / area
    re = G * dh / b.mu
    pr = b.cp * b.mu / b.k
    psi = channels.floor_factor(re, dh, x)
    gain = getattr(coolant_h, "floor_gain", None)              # boiling at the floor of the channel (heat.flow_boiling)

    def balance(Twg):
        qg, fl = gas.q(x, Twg)
        Qp = qg * pg
        Twc = _wall_cold_side(Twg, Qp, r, t, n_wall, k_wall)
        if Twc <= b.T:
            return dict(res=Qp, q=qg, Qp=Qp, Twc=Twc, hc=None, eta=None, flag=fl, psi=psi, boil=1.0)
        wst = coolant.state_Tp(Twc, p)
        ctx = dict(bulk=b, wall=wst, Re=re, Pr=pr, Dh=dh, l_from_inlet=max(s_from_inlet, 1e-9), x=x, p=p)
        hc = coolant_h(ctx)
        eta = fin_efficiency(hc, k_wall(Twc), land, h)
        g = 1.0 if gain is None else gain(ctx, psi)
        f = psi if gain is None else psi * g
        Qc = hc * (Twc - b.T) * (f * floor + eta * sides) * channels.path_factor(x)
        return dict(res=Qp - Qc, q=qg, Qp=Qp, Twc=Twc, hc=hc, eta=eta, flag=fl, psi=f, boil=g)

    Twg = brentq(lambda T: balance(T)["res"], b.T, gas.t_drive(x) - 1e-9, xtol=1e-9, rtol=1e-13)
    out = balance(Twg)
    if out["hc"] is None:
        # wall not hotter than the coolant: no heat is taken up, but the coolant-side coefficient is still defined
        # (bulk state at the wall); leaving it None put NaN into h_c and eta of the station arrays
        ctx = dict(bulk=b, wall=b, Re=re, Pr=pr, Dh=dh, l_from_inlet=max(s_from_inlet, 1e-9), x=x, p=p)
        out["hc"] = coolant_h(ctx)
        out["eta"] = fin_efficiency(out["hc"], k_wall(out["Twc"]), land, h)
        out["flag"] = out["flag"] or ("gas-side driving temperature at or below the coolant bulk temperature: "
                                      "the model takes no heat flux here (hot wall at or below the coolant)")
    out.update(Qch=m * out["Qp"], Twg=Twg, Tb=b.T, rho=b.rho, mu=b.mu, G=G, Dh=dh, area=area, pitch=pitch, Re=re, x=x)
    return out


def split_loss(area_ratio, re, f):
    """Loss coefficient on the upstream velocity head for a step in flow area, area_ratio = upstream area / downstream area,
    re and Darcy f upstream. Above 1 (contraction) Eqs 38-39, below 1 (expansion) Eqs 40-41 of the GFSSP v6 manual
    (NTRS 20160005401, sections 3.1.7.7 and 3.1.7.8, after Hooper 1988). Eq 39 is printed with its bracket squared, which is
    unbounded for a large contraction: Hooper's form, without the square, is taken. Both agree at a ratio of 2.
    An abrupt step is the upper end of a tapered rib. UNVALIDATED for channels."""
    r = area_ratio
    if r > 1.0:
        return (0.6 + 0.48 * f) * r * (r - 1.0) if re > 2500.0 else (1.2 + 160.0 / re) * (r * r - 1.0)
    return (1.0 + 0.8 * f) * (1.0 - r) ** 2 if re > 4000.0 else 2.0 * (1.0 - r * r)


def march(contour, channels, mdot_total, coolant, p_in, T_in, gas, coolant_h, k_wall,
          direction="counter", n_stations=200, x_range=None):
    """Integrate the coolant from its inlet (Heun predictor-corrector on enthalpy).

    coolant: object with state_ph(p, h) and state_Tp(T, p) returning objects with T, p, rho, h, cp, mu, k.
    gas: object with q(x, T_wg) -> (q [W/m2], flag or None) and t_drive(x) -> driving temperature [K].
    coolant_h(ctx) -> h_c [W/m2 K]; ctx holds bulk and wall states, Re, Pr, Dh, l_from_inlet, x, p.
    k_wall(T) -> W/(m K). direction 'counter': coolant enters at the exit end and flows toward the injector.
    """
    x0, x1 = x_range if x_range else (contour.x_injector, contour.x_exit)
    xs = np.linspace(x0, x1, n_stations)
    if direction == "counter":
        xs = xs[::-1]
    elif direction != "co":
        raise ValueError("direction must be 'counter' or 'co'")
    rs = contour.radius(xs)
    mdot = mdot_total / channels.n
    st = coolant.state_Tp(T_in, p_in)
    H, p, s_acc = st.h, p_in, 0.0
    res = StationResult()
    args = (channels, mdot, coolant, gas, coolant_h, k_wall)
    splits = []                                     # (x, Pa lost) at each split and merge

    def station(x, r, p_, H_, s_):
        try:
            return solve_station(x, r, p_, H_, s_, *args)
        except ValueError as e:
            if "two-phase" in str(e):
                raise RuntimeError(f"coolant reached a two-phase state at x = {x:.4f} m, p = {p_/1e5:.2f} bar: "
                                   "the coolant was heated to its saturation temperature at this pressure (or the pressure fell to its saturation pressure); "
                                   "boiling is not modelled, so the design is infeasible as specified: raise the jacket pressure "
                                   "above the critical pressure or lower the heat load")
            raise

    def step(prev, xa, ra, xb, rb, p_a, H_a, s_a, depth=0):
        """Heun step a -> b, corrector iterated to 1e-8; on non-convergence split the step (to 2^8 parts)."""
        ds_ = math.hypot(xb - xa, rb - ra)
        dsp = ds_ * 0.5 * (channels.path_factor(xa) + channels.path_factor(xb))   # friction path length
        f = channels.friction(prev["Re"], prev["Dh"], prev["x"])
        G = prev["G"]
        jump = channels.branches(xa) != channels.branches(xb)

        def lost(cur):
            """Pressure lost at a split or a merge inside this step, Pa. G is per branch, so the ratio of G is the ratio of total areas."""
            if not jump:
                return 0.0
            return split_loss(cur["G"] / G, prev["Re"], channels.friction(prev["Re"], prev["Dh"], prev["x"])) * G * G / (2.0 * prev["rho"])

        pp = p_a - f * dsp / prev["Dh"] * G * G / (2.0 * prev["rho"])
        cur = station(xb, rb, pp, H_a + prev["Qch"] * ds_ / mdot, s_a + ds_)
        for _ in range(30):
            Hn = H_a + 0.5 * (prev["Qch"] + cur["Qch"]) * ds_ / mdot
            fbar = 0.5 * (f + channels.friction(cur["Re"], cur["Dh"], cur["x"]))
            G2 = 0.5 * (prev["G"] ** 2 + cur["G"] ** 2)
            pn = p_a - fbar * dsp / (0.5 * (prev["Dh"] + cur["Dh"])) * G2 / (prev["rho"] + cur["rho"]) \
                - 0.5 * (prev["G"] + cur["G"]) * (cur["G"] / cur["rho"] - prev["G"] / prev["rho"]) - lost(cur)
            if pn <= 0:
                break
            new = station(xb, rb, pn, Hn, s_a + ds_)
            done = (abs(new["Qp"] - cur["Qp"]) <= 1e-8 * abs(cur["Qp"]) + 1e-300
                    and abs(new["rho"] - cur["rho"]) <= 1e-8 * cur["rho"])
            cur = new
            if done:
                if jump:
                    splits.append((0.5 * (xa + xb), lost(cur)))
                return cur, pn, H_a + 0.5 * (prev["Qch"] + cur["Qch"]) * ds_ / mdot, s_a + ds_, \
                    0.5 * (prev["Qch"] + cur["Qch"]) * ds_
        if depth >= 8:
            sw = prev["G"] / prev["rho"]
            hint = ""
            ts = getattr(coolant, "t_sat", lambda p: None)(p_a)
            if ts is not None and prev["Tb"] >= ts - 1.0:
                hint = (f" The bulk temperature is at the saturation temperature {ts:.1f} K for this pressure: the coolant is "
                        "boiling, two-phase flow is not modelled. Raise the jacket pressure above the critical pressure, "
                        "cool less of the wall, or raise the coolant flow.")
            raise RuntimeError(f"no steady solution past x = {xa:.4f} m: coolant at p = {p_a/1e5:.2f} bar, "
                               f"T = {prev['Tb']:.1f} K, rho = {prev['rho']:.1f} kg/m3, u = {sw:.1f} m/s. The momentum "
                               "balance has no root over a 2^-8 sub-step (pressure collapse / flow choking: the "
                               "channels cannot pass this flow with this heating)." + hint)
        xm, rm = 0.5 * (xa + xb), float(contour.radius(0.5 * (xa + xb)))
        mid, p_m, H_m, s_m, q1 = step(prev, xa, ra, xm, rm, p_a, H_a, s_a, depth + 1)
        end, p_b, H_b, s_b, q2 = step(mid, xm, rm, xb, rb, p_m, H_m, s_m, depth + 1)
        return end, p_b, H_b, s_b, q1 + q2

    prev = station(xs[0], rs[0], p, H, 0.0)
    rows = [(xs[0], 0.0, p, prev)]
    q_total = 0.0
    for i in range(1, len(xs)):
        cur, p, H, s_acc, dq = step(prev, xs[i - 1], rs[i - 1], xs[i], rs[i], p, H, s_acc)
        q_total += dq * channels.n
        rows.append((xs[i], s_acc, p, cur))
        prev = cur
    for x, s_, p_, c in rows:
        res.x.append(x); res.s.append(s_); res.q.append(c["q"]); res.T_wg.append(c["Twg"]); res.T_wc.append(c["Twc"])
        res.T_b.append(c["Tb"]); res.p.append(p_); res.h_c.append(c["hc"]); res.eta.append(c["eta"])
        res.velocity.append(c["G"] / c["rho"]); res.psi_floor.append(c["psi"]); res.boil.append(c["boil"]); res.Re.append(c["Re"]); res.flags.append([c["flag"]] if c["flag"] else [])
    res.splits = splits
    res.H_out = H
    res.H_in = st.h
    res.Qp = [r[3]["Qp"] for r in rows]
    res.Q_total = q_total
    return res


# --- adapters -------------------------------------------------------------------------------------------------

class ModuleRefPickle:
    """Instances hold module references (lazy imports); pickle them by module name so results can cross process
    boundaries (UI worker pool, report pool)."""

    def __getstate__(self):
        return {k: ("__module__", v.__name__) if isinstance(v, types.ModuleType) else v for k, v in self.__dict__.items()}

    def __setstate__(self, d):
        self.__dict__.update({k: importlib.import_module(v[1]) if isinstance(v, tuple) and len(v) == 2
                              and v[0] == "__module__" else v for k, v in d.items()})


class BartzGas(ModuleRefPickle):
    """Gas side by Bartz 1957 Eq 7 on a Contour (bsep_sim.heat.bartz); q = h (T0 - T_wg), Bartz's own driving
    potential. Stagnation transport (mu0, cp0, pr0), gamma and T0 come from the caller (e.g. CEA frozen chamber
    transport; T0 = Tc eta_c*^2 for a c* shortfall). Turbulent-regime accuracy: UNVALIDATED
    (docs/models/heat-gas-side.md)."""

    def __init__(self, contour, t0, gamma, cp0, mu0, pr0, mdot, r_curv, C=None, ratio=None):
        from bsep_sim.heat import bartz
        self._b = bartz
        self.contour, self.t0, self.gamma = contour, t0, gamma
        self.cp0, self.mu0, self.pr0, self.r_curv = cp0, mu0, pr0, r_curv
        self.g = mdot / (math.pi * contour.r_t ** 2)
        self.C = bartz.C_BARTZ_1957 if C is None else C
        self.ratio = ratio          # (x / r_t array, h / Bartz array) or None
        self._mach = {}

    def mach(self, x):
        eps = max(float(self.contour.area_ratio(x)), 1.0)
        return self._b.mach_from_area_ratio(eps, self.gamma, supersonic=x > 0) if eps > 1.0 else 1.0, eps

    def q(self, x, t_wg):
        if x not in self._mach:
            self._mach[x] = self.mach(x)
        m, eps = self._mach[x]
        h = self._b.h_gas(2 * self.contour.r_t, self.r_curv, self.mu0, self.cp0, self.pr0, self.g, eps, m,
                          self.gamma, t_wg / self.t0, C=self.C)
        if self.ratio is not None:
            h *= float(np.interp(x / self.contour.r_t, *self.ratio))
        return h * (self.t0 - t_wg), None

    def t_drive(self, x):
        return self.t0


class OxygenCoolant(ModuleRefPickle):
    """Oxygen states from bsep_sim.props.oxygen (Schmidt-Wagner EOS, Lemmon-Jacobsen transport, CoolProp).
    States above the EOS stated range (300 K, 80 MPa) are evaluated with extrapolation and counted in
    self.extrapolated_calls."""

    def __init__(self):
        from bsep_sim.props import oxygen
        self._o = oxygen
        self.extrapolated_calls = 0

    def _ret(self, st):
        if st.extrapolated:
            self.extrapolated_calls += 1
        return st

    def state_Tp(self, T, p):
        return self._ret(self._o.state_Tp(T, p, allow_extrapolation=True))

    def state_ph(self, p, h):
        return self._ret(self._o.state_ph(p, h, allow_extrapolation=True))


def h_spencer_rousar(ctx):
    """Coolant h from Spencer-Rousar 1977 Eq 7 (supercritical O2), with cp_bar = (h_w - h_b)/(T_w - T_b)."""
    from bsep_sim.heat import coolant as cl
    b, w = ctx["bulk"], ctx["wall"]
    cpbar = (w.h - b.h) / (w.T - b.T)
    nu = cl.spencer_rousar_eq7(ctx["Re"], ctx["Pr"], b.rho / w.rho, b.k / w.k, cpbar / b.cp, ctx["p"] / cl.P_CRIT_O2,
                               ctx["l_from_inlet"] / ctx["Dh"])
    return nu * b.k / ctx["Dh"]


def h_dittus_boelter(ctx):
    from bsep_sim.heat import coolant as cl
    b = ctx["bulk"]
    return cl.dittus_boelter(ctx["Re"], ctx["Pr"]) * b.k / ctx["Dh"]


class IPACoolant(ModuleRefPickle):
    """2-propanol states: Scalabrin-Stringari EOS (bsep_sim.props.ipa); viscosity by PC-SAFT entropy scaling
    (validated 273-403 K liquid, -17.5..+7.9 %); thermal conductivity by ethanol corresponding states anchored to one
    IPA point (held-out +0.1..+1.4 % at 293-323 K, 0.1 MPa; beyond that it rests on the ethanol
    similarity): coolant-side results above 323 K are UNVALIDATED. Density by Newton iteration from
    the nearest cached root (checked dp/drho > 0), falling back to the EOS's full root scan."""

    def __init__(self):
        from bsep_sim.props import ipa, ipa_transport
        self._ipa, self._tr = ipa, ipa_transport
        self._cache = {}
        self.extrapolated_calls = 0
        self.flags = {"conductivity: ethanol corresponding states, validated 293-323 K at 0.1 MPa only"}

    def _rho(self, T, p):
        ipa = self._ipa
        key = round(p, -4)
        near = self._cache.get(key)
        if near:
            r = min(near, key=lambda tr: abs(tr[0] - T))[1]
            for _ in range(30):
                pr, d = ipa.pressure_slope(T, r)
                f = pr - p
                if not d > 0:
                    break
                dr = f / d
                r -= dr
                if abs(dr) < 1e-10 * r:
                    pr, d = ipa.pressure_slope(T, r)
                    if d > 0 and abs(pr - p) < 1e-6 * p:
                        self._cache[key].append((T, r))
                        return r
                    break
        r = ipa.density(T, p, allow_extrapolation=True)
        self._cache.setdefault(key, []).append((T, r))
        return r

    def _cold(self, T, p):
        ipa = self._ipa
        return ipa._state_cold(T, p, ipa.state_Trho(ipa.T_MIN, self._rho(ipa.T_MIN, p)))

    def state_Tp(self, T, p):
        ipa = self._ipa
        T = ipa.check_cold(T)
        if T > ipa.T_MAX or p > ipa.P_MAX:
            self.extrapolated_calls += 1
        if ipa.T_COLD <= T < ipa.T_MIN:
            self.flags.add(ipa.COLD_NOTE)
            st = self._cold(T, p)
            return SimpleState(T=T, p=p, rho=st.rho, h=st.h, cp=st.cp, mu=self._tr.liquid_viscosity(T, p), k=self._tr.liquid_conductivity(T, p))
        r = self._rho(T, p)
        st = ipa.state_Trho(T, r)
        mu = self._tr.viscosity_es(T, p, allow_extrapolation=True)
        k = self._tr.conductivity_ethanol_cs(T, p, allow_extrapolation=True)
        return SimpleState(T=T, p=p, rho=st.rho, h=st.h, cp=st.cp, mu=mu, k=k)

    def t_sat(self, p):
        """Saturation temperature at p, K; None at or above the critical pressure or outside the held range."""
        try:
            return self._ipa.t_sat(p) if p < self._ipa.PC else None
        except ValueError:
            return None

    def state_ph(self, p, h):
        ipa = self._ipa
        g = lambda T: (self._cold(T, p) if ipa.T_COLD <= T < ipa.T_MIN else ipa.state_Trho(T, self._rho(T, p))).h - h
        ts = self.t_sat(p)
        hi = 1000.0
        if ts is not None:
            # Below p_crit the liquid root of the EOS is the only one that is a coolant state. Past T_sat the Newton density can
            # land on the metastable or vapour root, g(T) is then not monotone and brentq returns a wrong T (it depended on
            # which densities were cached): bracket on the liquid side and treat enthalpy beyond saturated liquid as boiling.
            hi = ts - 0.01
            if g(hi) < 0.0:
                raise ValueError(f"two-phase: IPA enthalpy is beyond saturated liquid at {p / 1e5:.2f} bar (T_sat {ts:.1f} K)")
        low = g(ipa.T_COLD)
        if low > 1.0:                                    # J/kg, less than 0.001 K
            raise ValueError(f"the coolant is colder than the property data held here, which start at {ipa.T_COLD:g} K. Warm the fuel")
        T = brentq(g, ipa.T_COLD, hi, xtol=1e-9) if low < 0.0 else ipa.T_COLD
        return self.state_Tp(T, p)


class IPATableCoolant(ModuleRefPickle):
    """Option for design studies (`analyze(..., ipa_table=True)`): IPACoolant tabulated on a 5 K x 5 bar grid (255-600 K,
    50-150 bar), bilinear. One march takes about a second instead of 10-20 s. Pressures outside the grid and bulk
    enthalpies above the 600 K node raise ValueError; wall states above 600 K are clamped (Dittus-Boelter does not use
    them). Off by default; the comparison with IPACoolant is in docs/models/optimise.md."""
    T = np.arange(255.0, 601.0, 5.0)
    P = np.arange(50.0, 151.0, 5.0) * 1e5
    _A = None
    _K = ("rho", "h", "cp", "mu", "k")

    def __init__(self):
        if IPATableCoolant._A is None:
            c = IPACoolant()
            IPATableCoolant._A = np.array([[[getattr(s, k) for k in self._K] for s in (c.state_Tp(float(t), float(q)) for t in self.T)]
                                           for q in self.P])
        self.extrapolated_calls = 0
        self.flags = {"IPA properties from a 5 K x 5 bar table of the direct model (design-study option)"}

    def _iso(self, p):
        if not self.P[0] <= p <= self.P[-1]:
            raise ValueError(f"IPA table covers {self.P[0] / 1e5:g}-{self.P[-1] / 1e5:g} bar, got {p / 1e5:.1f} bar")
        i = min(int((p - self.P[0]) // 5e5), len(self.P) - 2)
        a = (p - self.P[i]) / 5e5
        return (1 - a) * self._A[i] + a * self._A[i + 1]

    def _state(self, T, p, B):
        from bsep_sim.props import ipa
        T = ipa.check_cold(T)
        if T < ipa.T_MIN:
            self.flags.add(ipa.COLD_NOTE)
        j = min(int((T - self.T[0]) // 5.0), len(self.T) - 2)
        b = min((T - self.T[j]) / 5.0, 1.0)
        return SimpleState(T=T, p=p, **dict(zip(self._K, map(float, (1 - b) * B[j] + b * B[j + 1]))))

    def state_Tp(self, T, p):
        return self._state(T, p, self._iso(p))

    def state_ph(self, p, h):
        B = self._iso(p)
        if not B[0, 1] <= h <= B[-1, 1]:
            raise ValueError("coolant leaves the IPA property table")
        return self._state(float(np.interp(h, B[:, 1], self.T)), p, B)


class CoolPropCoolant:
    """Single-phase states of a CoolProp HEOS fluid (Water: IAPWS-95 with IAPWS viscosity/conductivity; Ethanol:
    Schroeder et al. 2014 EOS with CoolProp's transport models). Used for validation against other teams' engines.
    A two-phase (saturated) bulk state raises ValueError; boiling is not modelled."""

    def __init__(self, fluid):
        import CoolProp.CoolProp as CP
        self._CP = CP
        self._st = CP.AbstractState("HEOS", fluid)
        self.fluid = fluid
        self.extrapolated_calls = 0

    def __getstate__(self):
        return {"fluid": self.fluid, "extrapolated_calls": self.extrapolated_calls}

    def __setstate__(self, d):
        self.__init__(d["fluid"])
        self.extrapolated_calls = d["extrapolated_calls"]

    def _pack(self):
        s, CP = self._st, self._CP
        if s.phase() == CP.iphase_twophase:
            raise ValueError(f"{self.fluid}: two-phase state (boiling not modelled)")
        return SimpleState(T=s.T(), p=s.p(), rho=s.rhomass(), h=s.hmass(), cp=s.cpmass(), mu=s.viscosity(),
                           k=s.conductivity())

    def t_sat(self, p):
        """Saturation temperature at p, K; None at or above the critical pressure."""
        if p >= self._st.p_critical():
            return None
        return float(self._CP.PropsSI("T", "P", p, "Q", 0, self.fluid))

    def state_Tp(self, T, p):
        self._st.update(self._CP.PT_INPUTS, p, T)
        return self._pack()

    def state_ph(self, p, h):
        self._st.update(self._CP.HmassP_INPUTS, h, p)
        return self._pack()


@dataclass
class SimpleState:
    T: float
    p: float
    rho: float
    h: float
    cp: float
    mu: float
    k: float
