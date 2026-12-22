# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Axisymmetric thrust-chamber wall contour: cylinder, convergent (arc-cone-arc), throat arcs, conical or
parabolic-bell divergent. Pure geometry from explicit inputs; x = 0 at the throat, x < 0 upstream.

Divergent options follow Huzel & Huang, NASA SP-125 (1971), printed pp. 89-91:
- cone: half-angle alpha, downstream throat arc R2; length by Eq (4-7)
  L_n = [R_t (sqrt(eps) - 1) + R2 (sec(alpha) - 1)] / tan(alpha).
- parabola (Rao parabolic approximation, Fig 4-13): downstream arc R2 from the throat to N at wall angle theta_n,
  then a parabola from N to the exit E at angle theta_e. Length L_n = L_f x (Eq 4-7 at alpha = 15 deg, same R_t, R2,
  eps), the definition of fractional bell length on p. 90. The parabola is the unique one (quadratic Bezier) through
  N and E with the end slopes tan(theta_n), tan(theta_e). Huzel's figure uses R1 = 1.5 R_t and R2 = 0.382 R_t; here
  R1 and R2 are inputs. theta_n, theta_e are inputs (Fig 4-14 tabulates them only for eps >= 5).
- toc: thrust-optimised contour of the same length and exit radius (Rao 1958, bsep_sim.geometry.rao): arc R2, then the wall that gives
  the most thrust. Needs the gas gamma and the upstream throat arc.
- tic: truncated ideal contour by the axisymmetric method of characteristics (bsep_sim.geometry.moc): downstream arc R2
  to the angle the characteristic net sets, then the wave-cancelling wall, cut at L_f x the 15 deg cone length (the
  parabola's length definition). Needs the gas gamma. With moc_start "transonic" the net starts in the transonic field of the arc R1.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


L_CYL_MAX = 1e5     # cylinder length over throat radius: _join merges points 1e-9 of the length apart, so a longer one loses the throat


def cone_length(r_t, eps, r2, alpha):
    """Huzel & Huang Eq (4-7)."""
    return (r_t * (math.sqrt(eps) - 1.0) + r2 * (1.0 / math.cos(alpha) - 1.0)) / math.tan(alpha)


@dataclass(frozen=True)
class Contour:
    x: np.ndarray        # m, axial, throat at 0, increasing
    r: np.ndarray        # m, wall radius
    r_t: float
    x_injector: float
    x_exit: float
    segments: tuple      # (name, x_start, x_end)

    def radius(self, x):
        return np.interp(x, self.x, self.r)

    def area_ratio(self, x):
        return (self.radius(x) / self.r_t) ** 2

    def chamber_volume(self):
        """Gas volume from injector face to throat (m3)."""
        m = self.x <= 0.0
        return float(np.trapezoid(math.pi * self.r[m] ** 2, self.x[m]))

    def l_star(self):
        return self.chamber_volume() / (math.pi * self.r_t ** 2)


def _arc(cx, cy, R, a0, a1, n, below=True):
    """Points on a circle of radius R centred (cx, cy); angle a measured so that x = cx + R sin(a),
    r = cy - R cos(a) (arc below its centre, as at a throat) or r = cy + R cos(a) (above)."""
    a = np.linspace(a0, a1, n)
    return cx + R * np.sin(a), (cy - R * np.cos(a)) if below else (cy + R * np.cos(a))


def _join(pts):
    """One x-ordered wall from the segments. Neighbouring segments both hold their joint, and the two copies can differ by
    a rounding step (about 1e-18 m), so points closer than 1e-9 of the wall length count as one."""
    x, idx = np.unique(np.concatenate([p[0] for p in pts]), return_index=True)
    r = np.concatenate([p[1] for p in pts])[idx]
    keep = np.append(True, np.diff(x) > 1e-9 * (x[-1] - x[0]))
    return x[keep], r[keep]


def build(r_t, r_c, l_cyl, theta_conv, r_cu, r1, r2, eps, divergent="parabola", alpha=None,
          theta_n=None, theta_e=None, l_frac=None, n=200, gamma=None, moc_start="transonic"):
    """Angles in radians. r_c chamber radius, l_cyl cylindrical length, r_cu chamber-to-cone arc radius,
    r1/r2 throat upstream/downstream arc radii."""
    for k, v in dict(r_t=r_t, r_c=r_c, theta_conv=theta_conv, eps=eps).items():
        if not v > 0:
            raise ValueError(f"{k} must be > 0")
    for k, v in dict(l_cyl=l_cyl, r_cu=r_cu, r1=r1, r2=r2).items():
        if v < 0:
            raise ValueError(f"{k} must be >= 0")
    if r_c <= r_t:
        raise ValueError("r_c must exceed r_t")
    if eps <= 1:
        raise ValueError("eps must exceed 1")
    tc = theta_conv
    # throat upstream arc (centre (0, r_t + r1)), angle 0..tc going upstream
    x1 = -r1 * math.sin(tc)
    y1 = r_t + r1 * (1 - math.cos(tc))
    # chamber arc end on the cone
    y2 = r_c - r_cu * (1 - math.cos(tc))
    if y2 < y1:
        raise ValueError("convergent arcs overlap: reduce r1/r_cu or increase r_c or theta_conv")
    x2 = x1 - (y2 - y1) / math.tan(tc)
    x_cu = x2 - r_cu * math.sin(tc)
    x_inj = x_cu - l_cyl
    pts = []
    segs = []
    if l_cyl > 0:
        xs = np.linspace(x_inj, x_cu, n)
        pts.append((xs, np.full_like(xs, r_c)))
        segs.append(("cylinder", x_inj, x_cu))
    if r_cu > 0:
        a = np.linspace(0.0, tc, n)
        pts.append((x_cu + r_cu * np.sin(a), r_c - r_cu * (1 - np.cos(a))))
        segs.append(("chamber arc", x_cu, x2))
    xs = np.linspace(x2, x1, n)
    pts.append((xs, y2 - (xs - x2) * math.tan(tc)))
    segs.append(("cone (convergent)", x2, x1))
    if r1 > 0:
        a = np.linspace(tc, 0.0, n)
        pts.append((-r1 * np.sin(a), r_t + r1 * (1 - np.cos(a))))
        segs.append(("throat arc R1", x1, 0.0))
    r_e = r_t * math.sqrt(eps)
    if divergent in ("tic", "toc"):
        if gamma is None or l_frac is None:
            raise ValueError(f"{divergent} divergent needs gamma and l_frac")
        from bsep_sim.geometry import moc
        if divergent == "toc":
            from bsep_sim.geometry import rao
            b = rao.bell(*rao.key(gamma, r1 / r_t, r2 / r_t, eps, l_frac))
            mx, mr, th_T, name = b["x"], b["r"], b["theta_n"], "thrust-optimised contour (Rao)"
        else:
            mx, mr, _, _, th_T, _, _ = moc.tic(round(float(gamma), 5), r2 / r_t, eps, l_frac, round(r1 / r_t, 6) if moc_start == "transonic" else None)
            name = "ideal contour (MOC, truncated)"
        xT = r2 * math.sin(th_T)
        pts.append((mx * r_t, mr * r_t))
        segs.append(("throat arc R2", 0.0, xT))
        segs.append((name, xT, float(mx[-1] * r_t)))
        x, r = _join(pts)
        return Contour(x=x, r=r, r_t=r_t, x_injector=x_inj, x_exit=float(mx[-1] * r_t), segments=tuple(segs))
    if divergent == "cone":
        if alpha is None or not 0 < alpha < math.pi / 2:
            raise ValueError("cone divergent needs 0 < alpha < pi/2")
        th = alpha
    elif divergent == "parabola":
        if None in (theta_n, theta_e, l_frac):
            raise ValueError("parabola divergent needs theta_n, theta_e, l_frac")
        if not (0 < theta_e < theta_n < math.pi / 2) or not l_frac > 0:
            raise ValueError("need 0 < theta_e < theta_n < pi/2 and l_frac > 0")
        th = theta_n
    else:
        raise ValueError("divergent must be 'cone', 'parabola', 'tic' or 'toc'")
    xn, yn = r2 * math.sin(th), r_t + r2 * (1 - math.cos(th))
    if yn >= r_e:
        raise ValueError("downstream arc reaches the exit radius: reduce r2")
    if r2 > 0:
        a = np.linspace(0.0, th, n)
        pts.append((r2 * np.sin(a), r_t + r2 * (1 - np.cos(a))))
        segs.append(("throat arc R2", 0.0, xn))
    if divergent == "cone":
        xe = xn + (r_e - yn) / math.tan(th)
        xs = np.linspace(xn, xe, n)
        pts.append((xs, yn + (xs - xn) * math.tan(th)))
        segs.append(("cone (divergent)", xn, xe))
    else:
        xe = l_frac * cone_length(r_t, eps, r2, math.radians(15.0))
        if xe <= xn:
            raise ValueError("bell length shorter than the downstream arc")
        # control point: intersection of the tangents at N and E
        tn, te = math.tan(theta_n), math.tan(theta_e)
        qx = (r_e - yn + tn * xn - te * xe) / (tn - te)
        qy = yn + tn * (qx - xn)
        if not xn < qx < xe:
            raise ValueError("theta_n/theta_e inconsistent with N and E: no monotone parabola")
        t = np.linspace(0.0, 1.0, n)
        pts.append(((1 - t) ** 2 * xn + 2 * t * (1 - t) * qx + t ** 2 * xe,
                    (1 - t) ** 2 * yn + 2 * t * (1 - t) * qy + t ** 2 * r_e))
        segs.append(("parabola", xn, xe))
    x, r = _join(pts)
    return Contour(x=x, r=r, r_t=r_t, x_injector=x_inj, x_exit=xe, segments=tuple(segs))


def l_cyl_for_lstar(l_star, **kw):
    """Cylinder length giving a target L* (m), other inputs as build()."""
    base = build(l_cyl=0.0, **kw)
    v_need = l_star * math.pi * kw["r_t"] ** 2 - base.chamber_volume()
    if v_need < 0:
        raise ValueError(f"L* (chamber.l_star) of {l_star:.3g} m is too short: the convergent section alone exceeds it, at {base.l_star():.3g} m")
    l_cyl = v_need / (math.pi * kw["r_c"] ** 2)
    if not l_cyl <= L_CYL_MAX * kw["r_t"]:
        raise ValueError(f"L* (chamber.l_star) of {l_star:.3g} m is too long: the cylinder would be {l_cyl:.3g} m, over {L_CYL_MAX:.0e} throat radii")
    return l_cyl
