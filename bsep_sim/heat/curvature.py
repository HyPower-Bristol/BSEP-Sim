# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Curved coolant channels, and the buoyancy and acceleration groups of a heated channel above the critical pressure.

Curvature factor (config cooling[].curvature = "taylor", off by default):
  X = Re_b (r/R)^2, r = Dh/2, R = radius of curvature of the channel path normal to the wall
  concave face: h = h_straight X^0.05        convex face: h = h_straight X^-0.05        friction: f = f_straight X^0.05
Sources: M. F. Taylor, NASA TM X-52437 (1968) Eqs 4 and 5 (heat transfer), NASA TM X-52793 (1970) (friction exponent +0.05
for both senses of the bend, because the wetted surface sees both faces), after H. Ito, J. Basic Eng. 81 (1959) 123.
X is held at 1 or above, so a nearly straight channel keeps the straight-channel values. The two side walls keep them too.

Path curvature of a channel at angle b to the generatrix on a surface of revolution (Euler and Meusnier):
  k_n = cos(phi)/r_mid sin^2 b - k_m cos^2 b,   k_m = r'' / (1 + r'^2)^1.5,   phi = wall slope
Positive: the centre of curvature is on the gas side, so the liner face of the channel is convex and loses heat transfer
(a helix on a cylinder). Negative: the liner face is concave and gains (an axial channel at the throat).

Regime groups (config screens.supercritical_regime, off by default), no effect on any result:
  buoyancy      Gr/Re_b^2.7 with Gr = g rho_b (rho_b - rho_m) Dh^3/mu_b^2, rho_m = mean density over T_b to T_wc
                (Jackson and Hall 1979, about 5 % effect at 1e-5, vertical tubes)
  acceleration  K = mu_b/(rho_b u) (1/u) du/ds along the channel path
Docs: docs/models/heat-coolant-curvature.md."""
from __future__ import annotations

import math

import numpy as np

EXPONENT = 0.05                     # Taylor 1968 Eqs 4, 5; Taylor 1970 friction
BUOYANCY_LIMIT = 1.0e-5             # Jackson and Hall 1979, vertical tubes
K_NOZZLE = 3.3e-6                   # NASA SP-8124 Eq 4, nozzle boundary layers. Quoted for scale, no heated-channel limit is held
MEYER_RE, MEYER_RATIO = (2.5e5, 1.6e6), (33.0, 58.0)    # Meyer, NASA TM-107426 Table 3: Re_b and 2 R_c/d_h of the curved sections
G0 = 9.80665


def group(re, dh, k_n):
    """X = Re (r/R)^2 with r = dh/2 and 1/R = |k_n| [1/m]."""
    return re * (0.5 * dh * abs(k_n)) ** 2


def face_factor(re, dh, k_n):
    """Factor on h at the liner face of the channel: below 1 where it is convex (k_n > 0), above 1 where it is concave.
    The closeout face takes the reciprocal."""
    x = group(re, dh, k_n)
    return 1.0 if x <= 1.0 else x ** (-EXPONENT if k_n > 0 else EXPONENT)


def friction_factor_ratio(re, dh, k_n):
    """f_curved / f_straight."""
    return max(group(re, dh, k_n), 1.0) ** EXPONENT


class PathCurvature:
    """k_n(x) [1/m] of a circuit's channels at mid-height. The contour is a polyline of its exact arcs, so r'' is a central
    difference over a step of 2 % of the throat radius; the hot-wall profile stands in for the channel's own."""

    def __init__(self, contour, wall, height, helix=None):
        self.con, self.wall, self.height, self.helix = contour, wall, height, helix

    def __call__(self, x):
        con, e = self.con, 0.02 * self.con.r_t
        xm = min(max(x, con.x_injector + e), con.x_exit - e)
        ra, rm, rb = (float(con.radius(v)) for v in (xm - e, xm, xm + e))
        s, c = (rb - ra) / (2.0 * e), (ra - 2.0 * rm + rb) / e ** 2
        q = math.hypot(1.0, s)
        b = self.helix(x) if self.helix else 0.0
        r_mid = float(con.radius(x)) + (self.wall(x) + 0.5 * self.height(x)) / q
        return math.sin(b) ** 2 / (q * r_mid) - c / q ** 3 * math.cos(b) ** 2


def report(res):
    """Summary and flags of every circuit that uses the factor."""
    for i, c in enumerate(res.circuits):
        ch = c["channels"]
        if ch.curvature is None:
            continue
        re, ratio, fr, psi = [], [], [], []
        for leg in c["legs"]:
            a = leg.arrays()
            for x, T, p, f in zip(a["x"], a["T_b"], a["p"], a["psi_floor"] / a["boil"]):
                *_, area, dh = ch.section(float(x), float(res.contour.radius(x)))
                r = c["mdot"] / (ch.n * ch.branches(float(x)) * area) * dh / c["cool"].state_Tp(float(T), float(p)).mu
                k = ch.curvature(float(x))
                re.append(r)
                ratio.append(2.0 / (abs(k) * dh) if k else math.inf)
                fr.append(friction_factor_ratio(r, dh, k))
                psi.append(float(f))
        psi, re, ratio, fr = map(np.asarray, (psi, re, ratio, fr))
        on = fr > 1.0
        res.summary.update({f"c{i}_curv_h_factor_min": float(psi.min()), f"c{i}_curv_h_factor_max": float(psi.max()),
                            f"c{i}_curv_f_factor_max": float(fr.max()), f"c{i}_curv_active_fraction": float(on.mean())})
        if not on.any():
            res.flags.append(f"COOLANT CURVATURE FACTOR (circuit {i + 1}): Re (r/R)^2 is below 1 at every station, so the channel counts as straight")
            continue
        n_in = int((on & (re >= MEYER_RE[0]) & (re <= MEYER_RE[1]) & (ratio >= MEYER_RATIO[0]) & (ratio <= MEYER_RATIO[1])).sum())
        res.flags.append(
            f"COOLANT CURVATURE FACTOR (circuit {i + 1}): h on the liner face of the channel x {psi.min():.2f} to {psi.max():.2f}, friction up to "
            f"x {fr.max():.2f}, active at {int(on.sum())}/{len(on)} stations. Taylor 1968 (about 90 % of curved-tube hydrogen data within 20 %). "
            f"{n_in} of those stations lie inside the curved-channel test range of Meyer 1997 (nitrogen, Re 2.5e5-1.6e6, 2R/Dh 33-58), here "
            f"Re {re[on].min():.2g}-{re[on].max():.2g} and 2R/Dh from {ratio[on].min():.0f}. The factor is for a fully developed bend and "
            "over-predicts at a bend entry such as the throat. UNVALIDATED for this coolant")


def critical_pressure(coolant):
    """Critical pressure [Pa] of a config coolant name."""
    if coolant == "IPA":
        from bsep_sim.props import ipa
        return ipa.PC
    import CoolProp.CoolProp as CP
    from bsep_sim.props.fluids import COOLPROP
    return CP.PropsSI("Pcrit", {"LOX": "Oxygen", "WATER": "Water"}.get(coolant) or COOLPROP[coolant])


def buoyancy_group(state, T_b, T_w, p, re, dh, g=G0, n=9):
    """Gr/Re^2.7, Gr = g rho_b (rho_b - rho_m) dh^3 / mu_b^2, rho_m = 1/(T_w - T_b) integral of rho dT (n-point Gauss)."""
    b = state(T_b, p)
    if T_w <= T_b:
        return 0.0
    z, w = np.polynomial.legendre.leggauss(n)
    rho_m = 0.5 * sum(wi * state(0.5 * (T_b + T_w) + 0.5 * (T_w - T_b) * zi, p).rho for zi, wi in zip(z, w))
    return g * b.rho * (b.rho - rho_m) * dh ** 3 / b.mu ** 2 / re ** 2.7


def regime(res):
    """Buoyancy and acceleration groups along every circuit at stations above the coolant's critical pressure."""
    rows, n_all = [], 0
    for i, c in enumerate(res.circuits):
        ch, pc = c["channels"], critical_pressure(c["cfg"].coolant)
        for j, leg in enumerate(c["legs"]):
            a = leg.arrays()
            xs = a["x"]
            n_all += len(xs)
            pf = np.array([ch.path_factor(float(x)) for x in xs])
            s = np.concatenate([[0.0], np.cumsum(np.diff(a["s"]) * 0.5 * (pf[1:] + pf[:-1]))])
            sec = [ch.section(float(x), float(res.contour.radius(x))) for x in xs]
            area = np.array([v[5] * ch.branches(float(x)) for v, x in zip(sec, xs)])
            dlnu, dlnA = np.gradient(np.log(a["velocity"]), s), np.gradient(np.log(area), s)
            for m, x in enumerate(xs):
                p = float(a["p"][m])
                if p < pc:
                    continue
                Tb, Tw, u, dh = float(a["T_b"][m]), float(a["T_wc"][m]), float(a["velocity"][m]), sec[m][6]
                b = c["cool"].state_Tp(Tb, p)
                nu = b.mu / b.rho
                re = u * dh / nu
                rows.append(dict(circuit=i, leg=j, x=float(x), p=p, Re=re, buoyancy=buoyancy_group(c["cool"].state_Tp, Tb, Tw, p, re, dh),
                                 K=nu / u * dlnu[m], K_heating=nu / u * (dlnu[m] + dlnA[m])))
    res.supercritical = rows
    if not rows:
        res.flags.append("SUPERCRITICAL REGIME CHECK: no station lies above the coolant's critical pressure, nothing to check")
        return
    top = max(rows, key=lambda r: r["buoyancy"])
    ka, kh = max(rows, key=lambda r: r["K"]), max(rows, key=lambda r: r["K_heating"])
    res.summary.update(sc_buoyancy_max=top["buoyancy"], sc_buoyancy_over_limit=top["buoyancy"] / BUOYANCY_LIMIT,
                       sc_K_max=ka["K"], sc_K_heating_max=kh["K_heating"], sc_stations=float(len(rows)))
    verdict = "below" if top["buoyancy"] < BUOYANCY_LIMIT else "ABOVE"
    res.flags.append(
        f"SUPERCRITICAL REGIME CHECK ({len(rows)} of {n_all} stations above the critical pressure): buoyancy group Gr/Re^2.7 at most "
        f"{top['buoyancy']:.1e} at x = {top['x'] * 1e3:.0f} mm, {verdict} the 1e-5 of Jackson and Hall 1979 (vertical tubes, 1 g, about 5 % effect). "
        f"Acceleration parameter K at most {ka['K']:.1e} at x = {ka['x'] * 1e3:.0f} mm, of which heating alone gives at most {kh['K_heating']:.1e}. "
        f"No verified K limit for a heated channel is held (nozzle boundary layers: {K_NOZZLE:.1e}, SP-8124). UNVALIDATED for this coolant")
