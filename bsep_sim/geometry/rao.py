# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Transonic start line and thrust-optimised bell (Rao, Jet Propulsion 28(6):377, 1958) by the axisymmetric method of characteristics.

Same gas and characteristic relations as bsep_sim.geometry.moc. Lengths in throat radii, x = 0 at the throat.

Start line. The transonic field of a circular-arc throat of radius R1 upstream is the third-order series of Kliegel and Levine (AIAA J.
7(7):1375, 1969, Appendix A1 to A6, in 1/(1 + R1) by their Eqs 7 and 8; the z r^3 term of A6 with 1881, see
docs/sources/nozzle/transonic-series-derivation.md). The net starts on the C- line that leaves the wall at the throat plane and runs to the
axis. Everything upstream of it is set by R1 alone, everything downstream feels the arc R2.

Optimum bell. At fixed length and exit radius the thrust is greatest when the last left-running characteristic D-E, from the kernel to the
lip, carries (Rao Eqs 11 to 13)
    W cos(theta - alpha) / cos(alpha) = const   and   y rho W^2 sin^2(theta) tan(alpha) = const,
with alpha the Mach angle. A point D on a kernel line B-D fixes both constants. D-E is then drawn outward until the mass flow through it
equals that through B-D (Eq 19), which gives the lip E. The two free choices, the wall point B and the place of D, are solved for the wanted
area ratio and length. The wall from B to E is the streamline through the net between B-D and D-E. Eq 14 gives the ambient pressure at which
that exit radius is itself the best one for the length.
"""
from __future__ import annotations

import functools
import math

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from bsep_sim.geometry import moc

R1_MIN = 0.6                 # below this the third-order series diverges (nozzle.discharge.R_MIN)


# --- transonic start line -------------------------------------------------------------------------------------------------------

def transonic_velocity(x, r, g, R):
    """(u, v) over the critical speed at (x, r) in throat radii, wall radius of curvature R throat radii."""
    z = math.sqrt(2 * R / (g + 1)) * x
    r2, r3, r4 = r * r, r ** 3, r ** 4
    u1 = r2 / 2 - 0.25 + z
    v1 = r3 / 4 - r / 4 + r * z
    u2 = (2 * g + 9) / 24 * r4 - (4 * g + 15) / 24 * r2 + (10 * g + 57) / 288 + z * (r2 - 0.625) - (2 * g - 3) / 6 * z * z
    v2 = (g + 3) / 9 * r ** 5 - (20 * g + 63) / 96 * r3 + (28 * g + 93) / 288 * r + z * ((2 * g + 9) / 6 * r3 - (4 * g + 15) / 12 * r) + r * z * z
    u3 = ((556 * g * g + 1737 * g + 3069) / 10368 * r ** 6 - (388 * g * g + 1161 * g + 1881) / 2304 * r4 + (304 * g * g + 831 * g + 1242) / 1728 * r2
          - (2708 * g * g + 7839 * g + 14211) / 82944
          + z * ((52 * g * g + 51 * g + 327) / 384 * r4 - (52 * g * g + 75 * g + 279) / 192 * r2 + (92 * g * g + 180 * g + 639) / 1152)
          + z * z * (-(7 * g - 3) / 8 * r2 + (13 * g - 27) / 48) + (4 * g * g - 57 * g + 27) / 144 * z ** 3)
    v3 = ((6836 * g * g + 23031 * g + 30627) / 82944 * r ** 7 - (3380 * g * g + 11391 * g + 15291) / 13824 * r ** 5
          + (3424 * g * g + 11271 * g + 15228) / 13824 * r3 - (7100 * g * g + 22311 * g + 30249) / 82944 * r
          + z * ((556 * g * g + 1737 * g + 3069) / 1728 * r ** 5 - (388 * g * g + 1161 * g + 1881) / 576 * r3 + (304 * g * g + 831 * g + 1242) / 864 * r)
          + z * z * ((52 * g * g + 51 * g + 327) / 192 * r3 - (52 * g * g + 75 * g + 279) / 192 * r) - z ** 3 * (7 * g - 3) / 12 * r)
    d = 1 / (1 + R)
    u = 1 + u1 * d + (u1 + u2) * d * d + (u1 + 2 * u2 + u3) * d ** 3
    v = math.sqrt((g + 1) * d / 2) * (v1 * d + (1.5 * v1 + v2) * d * d + (15 / 8 * v1 + 2.5 * v2 + v3) * d ** 3)
    return u, v


def _state(u, v, g):
    """(theta, M) from velocity components over the critical speed."""
    w2 = u * u + v * v
    m2 = 2 * w2 / ((g + 1) - (g - 1) * w2)
    return math.atan2(v, u), math.sqrt(m2)


@functools.lru_cache(maxsize=32)
def start_line(g, R1, n=32):
    """The C- line from the throat wall (0, 1) to the axis in the transonic field: n + 1 rows (x, r, theta, nu), wall first."""
    if not R1 >= R1_MIN:
        raise ValueError(f"transonic start line: upstream throat radius {R1:g} throat radii is below {R1_MIN}, where the series diverges")

    def slope(r, y):
        th, M = _state(*transonic_velocity(float(y[0]), max(r, 0.0), g, R1), g)
        if M <= 1.0:
            raise ValueError("transonic start line: the characteristic from the throat wall meets subsonic flow")
        return [1 / math.tan(th - math.asin(1 / M))]
    rs = np.sin(np.linspace(math.pi / 2, 0, n + 1))          # closer together near the wall
    rs[-1] = 0.0
    s = solve_ivp(slope, (1.0, 0.0), [0.0], t_eval=rs, rtol=1e-9, atol=1e-11, max_step=0.05)
    out = []
    for r, x in zip(s.t, s.y[0]):
        th, M = _state(*transonic_velocity(float(x), float(r), g, R1), g)
        out.append((float(x), float(r), 0.0 if r in (0.0, 1.0) else th, moc.pm(M, g)))
    return np.array(out)


# --- kernel -----------------------------------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=16)
def kernel(g, R2, R1, th_max=math.radians(45.0), n=32, dth=math.radians(0.5)):
    """C- lines from the arc wall points to the axis, rows (x, r, theta, nu), until the wall angle passes th_max
    or the axis leaves the Mach range of the net.
    A wall point is placed every `dth` at the most, by interpolation on the previous line where the net would step further."""
    G = moc._Gas(g)
    line = [G.pt(*p) for p in start_line(g, R1, n)]
    lines = [np.array([p[:4] for p in line])]
    def wall_from(f):
        """The wall point on the C+ from the share f of the way to the first inner point, or None when it is beyond the arc."""
        try:
            return moc._wall_arc(G, G.pt(*[line[0][k] + f * (line[1][k] - line[0][k]) for k in range(4)]), R2)
        except ValueError:
            return None
    while line[0][2] < th_max:
        w, src = wall_from(1.0), line[2:]
        if w is None or w[2] - line[0][2] > dth:
            src, lo, hi, w = line[1:], 0.0, 1.0, None
            for _ in range(30):
                f = 0.5 * (lo + hi)
                q = wall_from(f)
                if q is not None and q[2] - line[0][2] <= dth:
                    lo, w = f, q
                    if q[2] - line[0][2] >= 0.8 * dth:
                        break
                else:
                    hi = f
            if w is None:
                return tuple(lines)
        nxt = [w]
        try:
            for p in src:
                nxt.append(moc._interior(G, p, nxt[-1]))
            nxt.append(moc._axis(G, nxt[-1]))
        except ValueError:                             # the axis end of the line is past the Mach range of the net: a hypersonic core
            return tuple(lines)
        line = nxt
        lines.append(np.array([p[:4] for p in line]))
        if len(lines) > 2000:
            raise ValueError("optimum bell: the kernel did not reach the wall angle asked for")
    return tuple(lines)


def _cluster(line, k):
    """k + 1 points on a line, by linear interpolation along its length, closer together at the first row (the wall)."""
    d = np.concatenate([[0], np.cumsum(np.hypot(np.diff(line[:, 0]), np.diff(line[:, 1])))])
    t = d[-1] * np.linspace(0, 1, k + 1) ** 2
    return np.column_stack([np.interp(t, d, line[:, c]) for c in range(4)])


# --- flow through a characteristic line ---------------------------------------------------------------------------------------------

def _mach(nu, g):
    nu_t, M_t = moc._pm_table(g)
    return np.interp(nu, nu_t, M_t)


def _flux(line, g, sign):
    """Cumulative (mass, axial force) through a C- line from the wall inwards (sign -1) or a C+ line from D outwards (sign +1), in units
    p0 = 1, rho0 = g, a0 = 1. dm = 2 pi r rho W sin(mu) ds. The force is the pressure on the projected ring plus the axial momentum."""
    x, r, th, nu = np.asarray(line).T
    M = _mach(nu, g)
    t = 1 + (g - 1) / 2 * M * M
    p, rho, W = t ** (-g / (g - 1)), g * t ** (-1 / (g - 1)), M / np.sqrt(t)
    ds, dr = np.hypot(np.diff(x), np.diff(r)), sign * np.diff(r)
    mid = lambda f: 0.5 * (f[1:] + f[:-1])
    k = 2 * math.pi * r * rho * W / M
    cum = lambda f: np.concatenate([[0.0], np.cumsum(f)])
    return cum(mid(k) * ds), cum(mid(2 * math.pi * r * p) * dr + mid(k * W * np.cos(th)) * ds)


def sonic_mass(g):
    """rho* a* pi in the same units: the 1-D mass flow of a unit throat."""
    return g * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1))) * math.pi


# --- optimum control surface ----------------------------------------------------------------------------------------------------------

def _inv(M, th, g):
    """Rao's two invariants of D-E without the radius: (W cos(theta - alpha) / cos(alpha), rho W^2 sin^2(theta) tan(alpha))."""
    al = np.arcsin(1 / M)
    t = 1 + (g - 1) / 2 * M * M
    return M / np.sqrt(t) * np.cos(th - al) / np.cos(al), M * M * t ** (-g / (g - 1)) * np.sin(th) ** 2 * np.tan(al)


def control_surface(D, m_need, g, n=200, extra=0.0):
    """D-E from D = (x, r, theta, nu): rows (x, r, theta, nu) to the lip E where the mass through it is m_need, and the lip radius, or
    None if it is not reached. `extra` continues the line past E by that share of its height, for the net. The flow angle falls from D to E
    while the Mach number passes a minimum where theta = alpha, so the angle is the parameter."""
    xD, rD, thD, nuD = (float(v) for v in D)
    MD = float(_mach(nuD, g))
    c1, c2 = _inv(MD, thD, g)
    th = thD * (1 - np.linspace(0, 1, 4 * n) ** 1.3 * 0.995)
    M = np.full(len(th), MD)
    for _ in range(40):                                       # Newton for M at each angle on the first invariant
        t = 1 + (g - 1) / 2 * M * M
        W, k = M / np.sqrt(t), np.sqrt(M * M - 1)
        f = W * (np.cos(th) + np.sin(th) / k) - c1
        df = t ** -1.5 * (np.cos(th) + np.sin(th) / k) - W * np.sin(th) * M / k ** 3
        with np.errstate(all="ignore"):
            step = np.clip(np.where(np.abs(df) > 1e-9, f / df, 0.0), -0.2, 0.2)
        M = np.maximum(M - step, 1.05)
        if np.max(np.abs(step)) < 1e-12:
            break
    r = rD * c2 / _inv(M, th, g)[1]
    up = np.concatenate([[True], (np.diff(r) > 0) & (np.abs(np.diff(M)) < 0.2)])
    k = len(up) if up.all() else int(np.argmin(up))
    if k < 4:
        return None
    M, th, r = M[:k], th[:k], r[:k]
    a = math.sqrt((g + 1) / (g - 1))
    nu = a * np.arctan(np.sqrt(M * M - 1) / a) - np.arctan(np.sqrt(M * M - 1))
    cot = 1 / np.tan(th + np.arcsin(1 / M))
    x = xD + np.concatenate([[0], np.cumsum(0.5 * (cot[1:] + cot[:-1]) * np.diff(r))])
    L = np.column_stack([x, r, th, nu])
    m = _flux(L, g, 1)[0]
    if m[-1] <= m_need:
        return None
    rE = float(np.interp(m_need, m, r))
    rr = np.linspace(rD, min(rE + extra * (rE - rD), r[-1]), n + 1)
    if extra:
        rr = np.unique(np.append(rr, rE))
    return np.column_stack([np.interp(rr, r, L[:, c]) for c in range(4)]), rE


def _line_at(lines, th):
    """The kernel line whose wall angle is th, between two stored ones."""
    w = [ln[0, 2] for ln in lines]
    k = int(np.clip(np.searchsorted(w, th), 1, len(lines) - 1))
    f = (th - w[k - 1]) / (w[k] - w[k - 1])
    return (1 - f) * _cluster(lines[k - 1], 400) + f * _cluster(lines[k], 400)


def _split(line, s, g):
    """The part of a kernel line from the wall to where it has passed the share s of its mass flow, and the point there."""
    m = _flux(line, g, -1)[0]
    m = m / m[-1]
    p = np.array([np.interp(s, m, line[:, c]) for c in range(4)])
    return np.vstack([line[m < s - 1e-12], p]), p


# --- the bell -------------------------------------------------------------------------------------------------------------------------

def _lip(lines, th_b, s, g, extra=0.0, n=200):
    """(B-D, D-E, y_E) for the kernel line at wall angle th_b cut at the share s, or None."""
    BD, D = _split(_line_at(lines, th_b), s, g)
    if D[1] < 1e-3 or D[2] <= 1e-6:
        return None
    m = _flux(BD, g, -1)[0][-1]
    out = control_surface(D, m, g, n, extra)
    return None if out is None else (BD, *out)


def _wall(G, BD, DE, rE, K=120):
    """Wall streamline from B through the net between B-D and D-E to the lip. DE runs past the lip. Rows (x, r, theta, nu), and the net's
    C- lines for drawing."""
    first = _cluster(BD, K)[::-1]                              # D first, B last
    prev = [G.pt(*p) for p in first]
    wall, net = [BD[0]], []
    for q in DE[1:]:
        cur = [G.pt(*q)]
        for i in range(1, K + 1):
            cur.append(moc._interior(G, prev[i], cur[i - 1]))
        a = np.array([c[:4] for c in cur])
        x0, r0, t0 = wall[-1][:3]
        tb, hit = t0, None
        for _ in range(4):
            h = a[:, 1] - (r0 + math.tan(tb) * (a[:, 0] - x0))
            k = np.nonzero((h[:-1] <= 0) & (h[1:] > 0))[0]
            if not len(k):
                hit = None
                break
            f = h[k[0]] / (h[k[0]] - h[k[0] + 1])
            hit = (1 - f) * a[k[0]] + f * a[k[0] + 1]
            tb = 0.5 * (t0 + hit[2])
        if hit is None or q[1] >= rE:                         # the streamline has met D-E: the lip
            break
        net.append(a[:, :3])
        wall.append(hit)
        prev = cur
    E = np.array([np.interp(rE, DE[:, 1], DE[:, c]) for c in range(4)])
    slip = float(wall[-1][1] + math.tan(0.5 * (wall[-1][2] + E[2])) * (E[0] - wall[-1][0]) - E[1])
    w = np.array([p for p in wall if p[0] < E[0] - 1e-9] + [E])
    return w, net, slip


def net(*k, n_lines=12, pts=40):
    """The net of a bell for drawing, in the form of moc.net: lines of the arc expansion that end on the axis, the last one from the end of
    the arc, the lines of the turning region, and the marks T (end of the arc), A (the point D where the control surface leaves the kernel)
    and ae (the control surface D-E)."""
    b = bell(*k)
    pick = lambda ls: [ls[i] for i in sorted({int(round(i)) for i in np.linspace(0, len(ls) - 1, min(n_lines, len(ls)))})]
    rs = lambda q: np.column_stack([np.interp(np.linspace(0, 1, pts) ** 2, np.linspace(0, 1, len(q)), q[:, c]) for c in (0, 1)])
    w = b["net"]
    return (tuple(rs(q) for q in pick(w["kernel"] + [w["BD"]])), tuple(rs(q) for q in pick(w["turning"])),
            dict(T=tuple(w["BD"][0]), A=tuple(w["DE"][0]), mu=math.asin(1 / b["mach_e"]), ae=w["DE"]))


def key(gamma, r1, r2, eps, l_frac):
    """Arguments of bell() for a throat arc pair, area ratio and share of the 15 degree cone's length, rounded so that the cache is hit."""
    return round(float(gamma), 5), round(r1, 6), round(r2, 6), eps, l_frac * moc.cone_length(eps, r2)


@functools.lru_cache(maxsize=32)
def bell(g, R1, R2, eps, L, n=64):
    """Thrust-optimised contour for r_t = 1 of area ratio eps and length L from the throat. Returns a dict: x, r, theta of the wall from the
    throat, theta_n and theta_e (rad), cf_vac, lambda_div, pa_opt over p0 (Rao Eq 14), mass and force closure, and the lines of the net."""
    if not eps > 1.5:
        raise ValueError("area ratio must exceed 1.5 for an optimum bell")
    G, re = moc._Gas(g), math.sqrt(eps)
    lines = kernel(g, R2, R1, math.radians(50.0), n, math.radians(0.5 if n <= 48 else 0.25))
    top = lines[-1][0, 2]

    def lip(th, s):
        got = _lip(lines, th, s, g, n=240)
        return None if got is None else [float(np.interp(got[2], got[1][:, 1], got[1][:, c])) for c in range(2)]

    @functools.lru_cache(maxsize=None)
    def cut_for(th):
        """(share s, lip x) at which the lip radius is the wanted one, on the kernel line of wall angle th."""
        a = None
        for s in np.concatenate([np.linspace(0.04, 0.96, 24), [0.98, 0.99]]):
            e = lip(th, s)
            if e is not None and e[1] >= re:
                if a is None:
                    return None
                s = brentq(lambda q: (lambda w: w[1] if w else 0.0)(lip(th, q)) - re, a, s, xtol=1e-10)
                e = lip(th, s) or lip(th, s - 1e-8)
                return None if e is None else (s, e[0])
            a = s if e is not None else a
        return None
    # a steeper wall reaches the exit radius sooner: scan for the bracket on the length, then solve
    prev = got = None
    for th in np.radians(np.arange(6.0, math.degrees(top), 1.0)):
        c = cut_for(float(th))
        if c is not None:
            if prev is not None and (prev[1] - L) * (c[1] - L) <= 0:
                got = prev[0], float(th)
                break
            prev = float(th), c[1]
    if got is None:
        raise ValueError(f"no thrust-optimised bell of area ratio {eps:g} at length {L:.2f} throat radii with a downstream throat radius of {R2:g}: "
                         "lengthen the bell or change the area ratio")
    th_b = brentq(lambda t: (lambda c: c[1] if c else 1e3)(cut_for(t)) - L, *got, xtol=1e-9)
    s = cut_for(th_b)[0]
    BD, DE, rE = _lip(lines, th_b, s, g, extra=0.06, n=160)
    w, net, slip = _wall(G, BD, DE, rE)
    a = np.linspace(0, th_b, 60)
    x = np.concatenate([R2 * np.sin(a), w[1:, 0]])
    r = np.concatenate([1 + R2 * (1 - np.cos(a)), w[1:, 1]])
    th = np.concatenate([a, w[1:, 2]])
    x[-1], r[-1] = L, re                                  # the solve leaves a few parts in a million
    # thrust from the start line and the wall pressure, and again through the control surface B-D-E
    m0, F0 = (c[-1] for c in _flux(lines[0], g, -1))
    arc = [ln[0] for ln in lines if ln[0, 2] < th_b - 1e-9] + [BD[0]]
    W = np.array([p for p in arc] + list(w[1:]))
    p = lambda nu: (1 + (g - 1) / 2 * _mach(nu, g) ** 2) ** (-g / (g - 1))
    pw = p(W[:, 3])
    F = F0 + float(np.sum(0.5 * (pw[1:] + pw[:-1]) * math.pi * np.diff(W[:, 1] ** 2)))
    d_e = DE[DE[:, 1] <= rE * (1 + 1e-12)]
    whole, part = (_flux(q, g, -1) for q in (_line_at(lines, th_b), BD))
    m_in, F_in = (float(a[-1] - b[-1]) for a, b in zip(whole, part))                            # D to the axis
    m_de, F_de = (float(c[-1]) for c in _flux(d_e, g, 1))
    ME, thE = float(_mach(w[-1, 3], g)), float(w[-1, 2])
    al = math.asin(1 / ME)
    pe = float(p(w[-1, 3]))
    pa = pe - math.sin(2 * thE) * math.tan(al) * 0.5 * g * ME * ME * pe
    Ae = math.pi * rE ** 2
    M1 = brentq(lambda M: moc._flow(M, g)[2] * Ae - m0, 1.0001, 40.0)
    p1, mom1, _ = moc._flow(M1, g)
    return dict(x=x, r=r, theta=th, theta_n=float(th_b), theta_e=thE, mach_e=ME, cf_vac=F / math.pi, cd=m0 / sonic_mass(g),
                lambda_div=(F - p1 * Ae) / (mom1 * Ae), cf_1d=(p1 + mom1) * eps, pa_opt=pa, slip=slip,
                mass_err=(m_in + m_de) / m0 - 1, force_err=(F_in + F_de) / F - 1, wall=W,
                net=dict(kernel=[ln[:, :2] for ln in lines if ln[0, 2] < th_b], turning=[k[:, :2] for k in net], BD=BD[:, :2], DE=d_e[:, :2]))


# --- a given wall -------------------------------------------------------------------------------------------------------------------------

def wall_flow(g, R1, x, r, n=32, dth=math.radians(0.5), dx=0.06, gap=0.02):
    """Flow along a wall that is given (the direct problem): x from the throat and r in throat radii, r = 1 at x = 0. Returns a dict with
    the wall points (x, r, theta, nu), lambda_div, cf_vac, cd, the mass and force closure at the last whole characteristic, and the number of
    crossings. Where characteristics of one family meet, which is a weak compression wave, they are merged and the flow stays isentropic. A strong
    shock shows as a poor closure."""
    from scipy.interpolate import PchipInterpolator
    x, r = np.asarray(x, float), np.asarray(r, float)
    keep = [0]
    for i in range(1, len(x)):                               # points closer than `gap` throat radii only carry rounding
        if x[i] - x[keep[-1]] >= gap or i == len(x) - 1:
            keep.append(i)
    x, r = x[keep], r[keep]
    if len(x) < 6 or abs(x[0]) > 1e-9 or abs(r[0] - 1) > 1e-6 or r[-1] <= 1.05:
        raise ValueError("the wall must run from the throat (x = 0, r = 1) to a larger exit radius")
    f, G, end = PchipInterpolator(x, r), moc._Gas(g), float(x[-1])
    s = f.derivative()

    def on_wall(p1):
        p3 = None
        for _ in range(4):
            tp = p1[2] + p1[4] if p3 is None else 0.5 * (p1[2] + p1[4] + p3[2] + p3[4])
            Qp = moc._avg(moc._q(p1, 1), None if p3 is None else moc._q(p3, 1))
            m = math.tan(tp)
            h = lambda q: float(f(q)) - (p1[1] + m * (q - p1[0]))
            a = max(p1[0], 0.0)
            if h(a) <= 0:
                return "drop"
            if h(end) > 0:
                return None                                  # meets the wall beyond the exit
            xw = brentq(h, a, end, xtol=1e-12)
            th = math.atan(float(s(xw)))
            p3 = G.pt(xw, float(f(xw)), th, th - ((p1[2] - p1[3]) - Qp * (xw - p1[0])))
        return p3
    line = [G.pt(*p) for p in start_line(g, R1, n)]
    m0, F0 = (float(c[-1]) for c in _flux(start_line(g, R1, 192), g, -1))
    wall, whole, axis, merged = [line[0][:4]], None, True, 0
    for _ in range(4000):
        w, src, lo, hi = on_wall(line[1]), line[2:], 0.0, 1.0
        while isinstance(w, str) and len(line) > 2:           # the first inner point has run into the wall
            merged += 1
            line = [line[0]] + line[2:]
            w, src = on_wall(line[1]), line[2:]
        far = lambda q: q is None or abs(q[2] - line[0][2]) > dth or q[0] - line[0][0] > dx * line[0][1]
        if far(w):
            src, w = line[1:], None
            for _ in range(30):
                c = 0.5 * (lo + hi)
                q = on_wall(G.pt(*[line[0][k] + c * (line[1][k] - line[0][k]) for k in range(4)]))
                if far(q):
                    hi = c
                else:
                    lo, w = c, q
                    if hi - lo < 0.2 * lo:
                        break
        if w is None or w[0] <= line[0][0] + 1e-12:
            break
        nxt = [w]
        joined = False
        for j, p in enumerate(src):
            q = moc._interior(G, p, nxt[-1])
            while q[0] <= nxt[-1][0] + 1e-9 and len(nxt) > 1:  # two left-running lines have met: the earlier one ends here
                merged += 1
                nxt.pop()
                q = moc._interior(G, p, nxt[-1])
            if q[0] <= p[0] + 1e-9:                           # the line has met the right-running one before it and goes on along it
                merged += 1
                nxt += src[j:]
                joined = True
                break
            nxt.append(q)
            if q[0] > end:                  # nothing downstream of the exit plane reaches the wall
                axis = False
                break
        if axis and not joined:
            nxt.append(moc._axis(G, nxt[-1]))
            whole = len(wall), np.array([p[:4] for p in nxt])
        line = nxt
        wall.append(w[:4])
        if end - w[0] < 1e-6 or len(line) < 2:
            break
    W = np.array(wall)
    if end - W[-1, 0] > 0.15 * W[-1, 1]:
        raise ValueError(f"the net stopped at x = {W[-1, 0]:.2f} of {end:.2f} throat radii")
    if W[-1, 0] < end:                                        # the last short step, with the last pressure gradient
        a, b = W[-2], W[-1]
        t = (end - b[0]) / max(b[0] - a[0], 1e-9)
        W = np.vstack([W, [end, float(f(end)), math.atan(float(s(end))), b[3] + min(t, 1.0) * (b[3] - a[3])]])
    pw = (1 + (g - 1) / 2 * _mach(W[:, 3], g) ** 2) ** (-g / (g - 1))
    F = F0 + np.concatenate([[0.0], np.cumsum(0.5 * (pw[1:] + pw[:-1]) * math.pi * np.diff(W[:, 1] ** 2))])
    eps = W[-1, 1] ** 2
    M1 = brentq(lambda M: moc._flow(M, g)[2] * eps * math.pi - m0, 1.0001, 40.0)
    p1, mom1, _ = moc._flow(M1, g)
    out = dict(merged=merged, points=sum(1 for _ in W) * n, wall=W, cf_vac=F[-1] / math.pi, cd=m0 / sonic_mass(g), lambda_div=(F[-1] / math.pi - p1 * eps) / (mom1 * eps), mach_e=float(_mach(W[-1, 3], g)))
    if whole:
        m, q = (float(c[-1]) for c in _flux(whole[1], g, -1))
        out.update(mass_err=m / m0 - 1, force_err=q / F[whole[0]] - 1)
    return out


CLOSURE = 0.003        # largest mass or force error of an accepted net, of the throat flow: about 0.003 on lambda


@functools.lru_cache(maxsize=16)
def wall_flow_cached(g, R1, x, r):
    """wall_flow on the first grid that gets through: near-tangent crossings can stop one grid and pass the next."""
    err = None
    for kw in ({}, dict(gap=0.01), dict(n=48), dict(n=24, dth=math.radians(0.75)), dict(n=40, gap=0.04)):
        try:
            w = wall_flow(g, R1, x, r, **kw)
        except ValueError as e:
            err = err or e
            continue
        if max(abs(w.get("mass_err", 1.0)), abs(w.get("force_err", 1.0))) <= CLOSURE:
            return w
        err = err or ValueError(f"the characteristics close only to {max(abs(w.get('mass_err', 1.0)), abs(w.get('force_err', 1.0))):.1%} (likely a shock from the wall)")
    raise err
