# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ideal and truncated-ideal (TIC) bell contours by the axisymmetric method of characteristics.

Calorically perfect gas, one gamma, irrotational, isentropic. Compatibility relations (Zucrow & Hoffman, Gas
Dynamics Vol. 2, 1977, ch. 16; Anderson, Modern Compressible Flow, 3rd ed., sec. 11.13), written with dx so they stay
finite where theta = mu:
    along C+ (dr/dx = tan(theta + mu)):  d(theta - nu) = -sin(mu) sin(theta) / (r cos(theta + mu)) dx
    along C- (dr/dx = tan(theta - mu)):  d(theta + nu) = +sin(mu) sin(theta) / (r cos(theta - mu)) dx
Euler predictor with three averaged corrector passes. On the axis the source term is taken from the off-axis end.

Design (the classical ideal nozzle, Rao 1958 and Zucrow & Hoffman sec. 16.6):
1. Start. With R1 given: the characteristic from the throat wall to the axis in the Kliegel-Levine transonic field of the upstream
   throat arc (bsep_sim.geometry.rao.start_line), so the curved sonic line and the throat flow deficit enter the contour. Without R1:
   uniform parallel flow at M0 = 1.01 on the throat plane, the earlier start, kept for comparison.
2. Kernel: the wall follows the downstream throat arc R2. The characteristic net is marched until the C- line from the
   last wall point reaches the axis at the design Mach M_D. That wall point T ends the arc (its angle is theta_max).
3. Turning region: Goursat problem between the kernel's last C- line T-A and the C+ line A-E of uniform parallel flow
   at M_D. The wall is the streamline from T, traced through it to E, where it becomes axial.
4. TIC: the ideal contour cut at the bell length L = l_frac x the 15 deg cone length (the same length definition as
   the parabola, Huzel & Huang Eq 4-7). M_D is solved so the cut radius equals the exit radius sqrt(eps) r_t.

Mass check (the hand check): through the start line rho u = rho0 a0 f(M0) over pi r_t^2; downstream of A-E the flow is
uniform at M_D, so the ideal exit radius must satisfy (r_E/r_t)^2 = (A/A*)(M_D) / (A/A*)(M0). With the transonic start 1 / (A/A*)(M0) is
the discharge coefficient of the start line. ideal() reports the relative error of the net against that.

Everything is computed for r_t = 1 and scaled. Results are cached per (gamma, R1/r_t, R2/r_t, M_D or eps, l_frac).
"""

from __future__ import annotations

import functools
import math

import numpy as np
from scipy.optimize import brentq

M0 = 1.01
MASS_TOL = 0.005                 # mass-check error above which a contour is refused (the method's own check)
THETA_CAP = math.radians(60.0)


def pm(M, g):
    """Prandtl-Meyer angle [rad]."""
    a = math.sqrt((g + 1) / (g - 1))
    return a * math.atan(math.sqrt((M * M - 1) / (a * a))) - math.atan(math.sqrt(M * M - 1))


def area_ratio(M, g):
    return (1 / M) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * M * M)) ** ((g + 1) / (2 * (g - 1)))


@functools.lru_cache(maxsize=16)
def _pm_table(g):
    M = np.concatenate([np.linspace(1.0, 1.2, 4001)[1:], np.linspace(1.2, 12.0, 40000)[1:]])
    a = math.sqrt((g + 1) / (g - 1))
    nu = a * np.arctan(np.sqrt((M * M - 1) / (a * a))) - np.arctan(np.sqrt(M * M - 1))
    return nu, M


class _Gas:
    def __init__(self, g):
        if not (1.0 < g < 1.7):
            raise ValueError(f"gamma must be in (1, 1.7), got {g}")
        self.g = g
        self.nu_t, self.M_t = _pm_table(g)

    def pt(self, x, r, th, nu):
        if not (math.isfinite(nu) and nu > 0):
            raise ValueError("characteristic net left the supersonic range")
        M = float(np.interp(nu, self.nu_t, self.M_t))
        return (x, r, th, nu, math.asin(1.0 / M), M)


def _q(p, s):
    """Source term coefficient; None on the axis."""
    x, r, th, nu, mu, M = p
    if r < 1e-9:
        return None
    return math.sin(mu) * math.sin(th) / (r * math.cos(th + s * mu))


def _avg(a, b):
    v = [q for q in (a, b) if q is not None]
    return sum(v) / len(v) if v else 0.0


def _interior(G, p1, p2):
    """Point on the C+ through p1 and the C- through p2."""
    p3 = None
    for _ in range(4):
        if p3 is None:
            tp, tm, Qp, Qm = p1[2] + p1[4], p2[2] - p2[4], _avg(_q(p1, 1), None), _avg(_q(p2, -1), None)
        else:
            tp, tm = 0.5 * (p1[2] + p1[4] + p3[2] + p3[4]), 0.5 * (p2[2] - p2[4] + p3[2] - p3[4])
            Qp, Qm = _avg(_q(p1, 1), _q(p3, 1)), _avg(_q(p2, -1), _q(p3, -1))
        mp, mm = math.tan(tp), math.tan(tm)
        x3 = (p2[1] - p1[1] + mp * p1[0] - mm * p2[0]) / (mp - mm)
        r3 = p1[1] + mp * (x3 - p1[0])
        kp = (p1[2] - p1[3]) - Qp * (x3 - p1[0])
        km = (p2[2] + p2[3]) + Qm * (x3 - p2[0])
        p3 = G.pt(x3, r3, 0.5 * (kp + km), 0.5 * (km - kp))
    return p3


def _axis(G, p2):
    """Point on the axis on the C- through p2."""
    p3 = None
    Qm = _avg(_q(p2, -1), None)
    for _ in range(4):
        tm = p2[2] - p2[4] if p3 is None else 0.5 * (p2[2] - p2[4] - p3[4])
        x3 = p2[0] - p2[1] / math.tan(tm)
        p3 = G.pt(x3, 0.0, 0.0, p2[2] + p2[3] + Qm * (x3 - p2[0]))
    return p3


def _wall_arc(G, p1, R2):
    """Point on the downstream throat arc (centre (0, 1 + R2)) on the C+ through p1."""
    rw = lambda x: 1.0 + R2 - math.sqrt(R2 * R2 - x * x)
    xcap = R2 * math.sin(THETA_CAP)
    p3 = None
    for _ in range(4):
        if p3 is None:
            tp, Qp = p1[2] + p1[4], _avg(_q(p1, 1), None)
        else:
            tp, Qp = 0.5 * (p1[2] + p1[4] + p3[2] + p3[4]), _avg(_q(p1, 1), _q(p3, 1))
        m = math.tan(tp)
        f = lambda x: rw(x) - (p1[1] + m * (x - p1[0]))
        if f(xcap) > 0:
            raise ValueError("MOC kernel: the throat arc passes 60 deg before reaching the design Mach number; "
                             "increase r2_over_rt or lower the area ratio")
        x3 = brentq(f, max(p1[0], 0.0), xcap, xtol=1e-12)
        th = math.asin(x3 / R2)
        p3 = G.pt(x3, rw(x3), th, th - ((p1[2] - p1[3]) - Qp * (x3 - p1[0])))
    return p3


@functools.lru_cache(maxsize=16)
def _kernel(g, R2, M_max, n=24):
    """Characteristic net of the arc expansion; returns the C- lines started from wall points (top -> axis), each as
    an array of (x, r, theta, nu), until the axis Mach number passes M_max."""
    G = _Gas(g)
    nu0 = pm(M0, g)
    P = {(k, k): G.pt(0.0, k / n, 0.0, nu0) for k in range(n + 1)}
    lines = []
    b = 0
    while True:
        b += 1
        if b <= n:
            top = b
        else:
            top = 2 * n - b
            P[(top, b)] = _wall_arc(G, P[(top, b - 1)], R2)
        for a in range(top - 1, -b, -1):
            P[(a, b)] = _interior(G, P[(a, b - 1)], P[(a + 1, b)])
        P[(-b, b)] = _axis(G, P[(-b + 1, b)])
        if b > n:
            lines.append(np.array([P[(a, b)][:4] for a in range(top, -b - 1, -1)]))
            if P[(-b, b)][5] >= M_max:
                return tuple(lines)
        if b > 4000:
            raise ValueError("MOC kernel did not reach the design Mach number")
        for key in [k for k in P if k[1] == b - 2]:
            del P[key]


def _resample(line, K):
    s = np.linspace(0, 1, len(line))
    t = np.linspace(0, 1, K)
    return np.column_stack([np.interp(t, s, line[:, c]) for c in range(4)])


@functools.lru_cache(maxsize=32)
def start_flow(g, R1=None):
    """(mass flow over the 1-D choked flow, axial force over p0 A_t, wall Prandtl-Meyer angle) at the start of the net."""
    if R1 is None:
        p, mom, _ = _flow(M0, g)
        return 1 / area_ratio(M0, g), p + mom, pm(M0, g)
    from bsep_sim.geometry import rao
    line = rao.start_line(g, R1, 192)
    m, F = (float(c[-1]) for c in rao._flux(line, g, -1))
    return m / rao.sonic_mass(g), F / math.pi, float(line[0, 3])


def _turning(G, TA, M_D, J=80, cap=None, cd=None):
    """Wall streamline from T (TA[0]) to E through the Goursat region T-A-E. Returns wall x, r, theta (from T)."""
    g = G.g
    cd = cd or 1 / area_ratio(M0, g)
    nuD, muD = pm(M_D, g), math.asin(1 / M_D)
    TA = TA[::-1]                                        # i = 0 at A (axis) .. N at T
    N = len(TA) - 1
    xA = TA[0, 0]
    rE_est = math.sqrt(area_ratio(M_D, g) * cd)
    s = np.linspace(0, 1.25 * rE_est / math.sin(muD), J + 1)
    AE = [G.pt(xA + si * math.cos(muD), si * math.sin(muD), 0.0, nuD) for si in s]
    prev = [G.pt(*TA[i]) for i in range(N + 1)]           # C- line j = 0 (T-A), index i
    wx, wr, wt, wn = [TA[N, 0]], [TA[N, 1]], [TA[N, 2]], [TA[N, 3]]
    for j in range(1, J + 1):
        cur = [AE[j]]
        for i in range(1, N + 1):
            cur.append(_interior(G, prev[i], cur[i - 1]))
        if cap is not None:
            cap.append(np.array([c[:3] for c in cur]))
        # streamline from the last wall point to this C- line (polyline cur[0..N])
        x0, r0, t0 = wx[-1], wr[-1], wt[-1]
        tb, hit = t0, None
        for _ in range(3):
            m = math.tan(tb)
            hit = None
            for i in range(N):
                (xa, ra, ta, na), (xb, rb, tb_, nb) = cur[i][:4], cur[i + 1][:4]
                da = ra - (r0 + m * (xa - x0))
                db = rb - (r0 + m * (xb - x0))
                if da == 0 or da * db < 0 or db == 0:
                    w = da / (da - db) if da != db else 0.0
                    hit = (xa + w * (xb - xa), ra + w * (rb - ra), ta + w * (tb_ - ta), i + w, na + w * (nb - na))
                    break
            if hit is None:
                raise ValueError("MOC turning region: the wall streamline left the characteristic net")
            tb = 0.5 * (t0 + hit[2])
        if hit[3] < 1.0 or hit[2] <= 0.0:
            # crossed into the uniform region: the wall meets A-E at E and is axial from there
            m = math.tan(0.5 * (t0 + 0.0))
            mE = math.tan(muD)
            xE = (r0 - m * x0 - (0.0 - mE * xA)) / (mE - m)
            wx.append(xE), wr.append(r0 + m * (xE - x0)), wt.append(0.0), wn.append(nuD)
            return np.array(wx), np.array(wr), np.array(wt), np.array(wn)
        wx.append(hit[0]), wr.append(hit[1]), wt.append(hit[2]), wn.append(hit[4])
        prev = cur
    raise ValueError("MOC turning region: A-E too short to reach the exit; report this case")


def ideal(g, R2, M_D, n=48, K=96, J=160, R1=None):
    return _ideal(g, R2, M_D, n, K, J, None, R1)


def _ideal_body(g, R2, M_D, n, K, J, cap, R1=None):
    """Ideal contour for r_t = 1: (x, r, theta) arrays from the throat (x = 0) to the axial exit, the wall angle at the
    arc end, the mass-check error (r_E^2 against the 1-D area ratio), and the wall points (x, r, theta, nu)."""
    if not R2 > 0:
        raise ValueError("MOC contour needs a downstream throat arc: r2_over_rt > 0")
    if not M_D > 1.05:
        raise ValueError("design Mach number must exceed 1.05")
    G = _Gas(g)
    nuD = pm(M_D, g)
    cd, _, nu_w = start_flow(g, R1)
    if R1 is not None:
        from bsep_sim.geometry import rao
        resample = rao._cluster
    else:
        resample = lambda ln, k: _resample(ln, k + 1)
    for nn in (n, 2 * n, 4 * n, 8 * n):              # at least 20 wall points on the arc before the design Mach
        lines = rao.kernel(g, R2, R1, math.radians(45.0), nn, math.radians(0.5 * n / nn)) if R1 is not None else _kernel(g, R2, round(M_D * 1.02 + 0.05, 2), nn)
        ax = [ln[-1, 3] for ln in lines]
        k = next((i for i, v in enumerate(ax) if v >= nuD), None)
        if k is None:
            raise ValueError("MOC kernel: the throat arc passes 45 deg before the axis reaches the design Mach number. Increase r2_over_rt "
                             "or lower the area ratio")
        if k >= 20:
            break
    if k == 0:
        TA = resample(lines[0], K - 1)
    else:
        f = (nuD - ax[k - 1]) / (ax[k] - ax[k - 1])
        TA = (1 - f) * resample(lines[k - 1], K - 1) + f * resample(lines[k], K - 1)
    th_T = TA[0, 2]
    TA[0, :3] = (R2 * math.sin(th_T), 1 + R2 * (1 - math.cos(th_T)), th_T)
    TA[-1, 1:4] = (0.0, 0.0, nuD)
    if cap is not None:
        cap['kernel'] = [ln[:, :3] for ln in lines[:k]] + [TA[:, :3]]
        cap['turn'] = []
        cap['T'] = (float(TA[0, 0]), float(TA[0, 1]))
        cap['A'] = (float(TA[-1, 0]), 0.0)
    wx, wr, wt, wn = _turning(G, TA, M_D, J, None if cap is None else cap['turn'], cd)
    a = np.linspace(0, th_T, 60)
    x = np.concatenate([R2 * np.sin(a), wx[1:]])
    r = np.concatenate([1 + R2 * (1 - np.cos(a)), wr[1:]])
    t = np.concatenate([a, wt[1:]])
    target = area_ratio(M_D, g) * cd
    # wall Prandtl-Meyer angle for the thrust integral: start point, kernel wall points on the arc, turning region
    arc = [ln[0] for ln in lines[:k] if ln[0, 0] > 0] + [TA[0]]
    wall = np.array([(0.0, 1.0, 0.0, nu_w)] + [tuple(p_) for p_ in arc] + list(zip(wx[1:], wr[1:], wt[1:], wn[1:])))
    return x, r, t, th_T, r[-1] ** 2 / target - 1.0, wall


_ideal = functools.lru_cache(maxsize=64)(_ideal_body)


@functools.lru_cache(maxsize=16)
def net(g, R2, M_D, n_lines=12, pts=40, R1=None):
    """The characteristic net of an ideal contour for r_t = 1, for drawing: the C- lines of the arc expansion that end on the
    axis before the design Mach number, the last one (T-A), and the C- lines of the turning region (each from the A-E line
    to the wall). Every line is (x, r) resampled to `pts` points; n_lines of each family, evenly picked. The third item holds
    the arc-end wall point T, the axis point A where the last arc line meets the axis, the design Mach angle mu and the A-E
    line (C+ from A at mu, long enough to reach the wall)."""
    cap = {}
    _ideal_body(g, R2, M_D, 48, 96, 160, cap, R1)

    def pick(lines, n):
        idx = sorted({int(round(i)) for i in np.linspace(0, len(lines) - 1, min(n, len(lines)))})
        return [lines[i] for i in idx]

    def rs(line):
        t = np.linspace(0, 1, len(line))
        u = np.linspace(0, 1, pts)
        return np.column_stack([np.interp(u, t, line[:, 0]), np.interp(u, t, line[:, 1])])

    mu = math.asin(1.0 / M_D)
    xA = cap['A'][0]
    far = 1.25 * math.sqrt(area_ratio(M_D, g)) / math.sin(mu)
    ae = np.array([[xA, 0.0], [xA + far * math.cos(mu), far * math.sin(mu)]])
    marks = dict(T=cap['T'], A=cap['A'], mu=mu, ae=ae)
    return tuple(rs(l) for l in pick(cap['kernel'], n_lines)), tuple(rs(l) for l in pick(cap['turn'], n_lines)), marks


def cone_length(eps, R2):
    """Huzel & Huang Eq (4-7) at 15 deg, r_t = 1."""
    a = math.radians(15.0)
    return ((math.sqrt(eps) - 1.0) + R2 * (1.0 / math.cos(a) - 1.0)) / math.tan(a)


@functools.lru_cache(maxsize=64)
def tic(g, R2, eps, l_frac, R1=None):
    """Truncated ideal contour for r_t = 1 reaching radius sqrt(eps) at length l_frac x the 15 deg cone length.
    Returns (x, r, theta, M_D, theta_max, mass_err, lambda_div)."""
    if not eps > 1.5:
        raise ValueError("area ratio must exceed 1.5 for an MOC contour")
    if not l_frac > 0:
        raise ValueError("l_frac must be > 0")
    re, L = math.sqrt(eps), l_frac * cone_length(eps, R2)
    cd = start_flow(g, R1)[0]
    M_full = brentq(lambda M: area_ratio(M, g) * cd - eps, 1.06, 12.0)

    def r_at(M):
        x, r, _, _, _, _ = ideal(g, R2, round(M, 6), R1=R1)
        return float(np.interp(L, x, r)) if L <= x[-1] else float("nan")

    x_full = ideal(g, R2, round(M_full, 6), R1=R1)[0][-1]
    if L >= x_full * 0.999:
        x, r, t, thT, err, wall = ideal(g, R2, round(M_full, 6), R1=R1)
        return x, r, t, M_full, thT, err, lambda_wall(g, wall, x[-1], eps, R1)
    hi = M_full
    for _ in range(40):
        hi *= 1.08
        if r_at(hi) >= re:
            break
    else:
        raise ValueError(f"no ideal contour reaches area ratio {eps:g} within l_frac {l_frac:g}: lengthen the bell")
    M_D = brentq(lambda M: r_at(M) - re, M_full, hi, xtol=1e-5)
    x, r, t, thT, err, wall = ideal(g, R2, round(M_D, 6), R1=R1)
    if abs(err) > MASS_TOL:
        raise ValueError(f"MOC contour refused: l_frac {l_frac:g} at area ratio {eps:g} needs design Mach {M_D:.1f}, where the "
                         f"characteristic net's mass check misses by {err:+.1%} (limit {MASS_TOL:.1%}); lengthen the bell")
    keep = x < L
    xe = np.append(x[keep], L)
    return (xe, np.append(r[keep], re), np.append(t[keep], float(np.interp(L, x, t))), M_D, thT, err,
            lambda_wall(g, wall, L, eps, R1))


def _flow(M, g):
    """p/p0, rho u^2 / p0, rho u / (rho0 a0) at Mach M (units p0 = 1, rho0 = gamma, a0 = 1)."""
    t = 1 + (g - 1) / 2 * M * M
    p, rho = t ** (-g / (g - 1)), g * t ** (-1 / (g - 1))
    u = M / math.sqrt(t)
    return p, rho * u * u, rho * u


def lambda_wall(g, wall, L, eps, R1=None):
    """Divergence efficiency of the contour cut at x = L: vacuum thrust from the start-line momentum and pressure plus
    the wall-pressure integral, against the 1-D nozzle of the same mass flow and exit area,
    lambda = (F_vac - p_e A_e) / (mdot u_e), the SP-125 definition (lambda multiplies the momentum thrust)."""
    w = wall[wall[:, 0] <= L]
    if w[-1, 0] < L:
        last = np.array([L] + [float(np.interp(L, wall[:, 0], wall[:, c])) for c in (1, 2, 3)])
        w = np.vstack([w, last])
    nu_t, M_t = _pm_table(g)
    Mw = np.interp(w[:, 3], nu_t, M_t)
    pw = (1 + (g - 1) / 2 * Mw * Mw) ** (-g / (g - 1))
    cd, f0, _ = start_flow(g, R1)
    F_wall = float(np.sum(0.5 * (pw[1:] + pw[:-1]) * math.pi * np.diff(w[:, 1] ** 2)))
    F = f0 * math.pi + F_wall
    mdot = cd * _flow(1.0, g)[2] * math.pi
    Ae = math.pi * w[-1, 1] ** 2
    Me = brentq(lambda M: area_ratio(M, g) * cd - w[-1, 1] ** 2, 1.0001, 30.0)
    pe, _, _ = _flow(Me, g)
    ue = Me / math.sqrt(1 + (g - 1) / 2 * Me * Me)
    return (F - pe * Ae) / (mdot * ue)
