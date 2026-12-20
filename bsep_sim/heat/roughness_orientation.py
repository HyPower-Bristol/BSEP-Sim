# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant-channel roughness by print orientation (docs/models/heat-roughness-orientation.md).

Each face of a printed channel is given a roughness from the angle xi between its outward normal (metal to channel) and the
build direction: xi = 0 is a horizontal upskin face, 90 deg a vertical wall, 180 deg a horizontal downskin face. A roof held
45 deg from horizontal has xi = 135 deg. Build direction is +x for 'nozzle_up' (injector face on the plate), -x otherwise.

In the section normal to a channel (c across, n radial outward), with b = atan(dr/dx) and helix angle h, the build direction
has components U_c = sin(h) cos(b), U_n = -/+ sin(b) (nozzle up / down), the same as heat.regen.roof_angles. The metal-outward
face normals M give cos(xi) = U.M:
    liner (floor)   M = +n                       cos xi = U_n
    closeout        M = -n                       cos xi = -U_n
    plain side      M = +c                       cos xi = U_c
    roof facet 1    M = (-cos g1, +sin g1)       cos xi = -U_c cos g1 + U_n sin g1   (g1, g2: roof_angles / gable)
    roof facet 2    M = (-cos g2, -sin g2)       cos xi = -U_c cos g2 - U_n sin g2
Fillet arcs are not resolved: their length is taken off the faces they join, as heat.regen does for D_h.

Ra(xi) is tabulated from published IN718 data (CURVES); nothing is fitted. ks comes from Stimpson et al. 2016 Eq 9 face by face
(or from the area-weighted Ra, the basis Eq 9 was built on: see regen.Channels.friction).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

# Ra in um against xi in deg. Every value is read from a published figure or table; reading error is about 0.5 um on the
# Stimpson bars and 1 um on the Raeymaekers curve (no source states one for these read-offs).
STIMPSON_OP = ((45.0, 7.1), (90.0, 5.3), (135.0, 19.6))              # Stimpson et al. 2016 Fig 8a, Inco bars: up-, vertical, down-facing
RAEYMAEKERS_2C = ((0.0, 17.5), (5.0, 33.0), (10.0, 28.0), (15.0, 21.0), (20.0, 16.0), (25.0, 16.5), (30.0, 14.0), (35.0, 11.3),
                  (40.0, 8.6), (45.0, 10.2), (50.0, 7.0), (55.0, 8.2), (60.0, 5.9), (65.0, 5.7), (70.0, 6.0), (75.0, 5.7),
                  (80.0, 6.5), (85.0, 6.5), (90.0, 6.3))               # Raeymaekers and Berfield 2025 Fig 5a, specimen 9 (two contour passes), Sa
KASPEROVICH_LSM = ((45.0, 7.4), (90.0, 10.0), (135.0, 57.7))          # Kasperovich et al. 2021 Sec 3.1.2 text, Sa, flat external, unoptimised contour (0.113 J/mm), linear hatching
KASPEROVICH_LSM_OPT = ((45.0, 6.8), (90.0, 7.2), (135.0, 47.5))       # same, optimised contour (0.18 J/mm, Fig 8 and Sec 3.1.3), chess hatching

# the default curve: Raeymaekers up to 40 deg (the only IN718 upskin data below 45 deg), Stimpson from 45 deg
COMPOSITE = tuple(p for p in RAEYMAEKERS_2C if p[0] <= 40.0) + STIMPSON_OP

CURVES = {
    "composite": dict(points=COMPOSITE, valid=(0.0, 135.0),
                      source="Raeymaekers and Berfield 2025 (Sa, upskin, 0-40 deg) + Stimpson et al. 2016 (Ra, 45/90/135 deg); "
                             "the join at 40-45 deg is 8.6 -> 7.1 um"),
    "stimpson2016": dict(points=STIMPSON_OP, valid=(45.0, 135.0), source="Stimpson et al. 2016 Fig 8a, IN718, 45 deg build, optical profilometer"),
    "raeymaekers2025_2c": dict(points=RAEYMAEKERS_2C, valid=(0.0, 90.0), source="Raeymaekers and Berfield 2025 Fig 5a, IN718 EOS M290, upskin only, Sa"),
    "kasperovich2021_lsm": dict(points=KASPEROVICH_LSM, valid=(45.0, 135.0), source="Kasperovich et al. 2021, IN718, flat external faces, Sa (confocal), unoptimised contour"),
    "kasperovich2021_lsm_opt": dict(points=KASPEROVICH_LSM_OPT, valid=(45.0, 135.0), source="Kasperovich et al. 2021, optimised contour, Sa (LSM)"),
}

FACES = ("floor", "closeout", "plain", "roof1", "roof2")


def curve_points(name=None, points=None):
    """(xi_deg, Ra_m) arrays and the valid range for a named curve or a user table [(xi deg, Ra m), ...]."""
    if points is not None:
        pts = sorted((float(a), float(r)) for a, r in points)
        if len(pts) < 2 or any(b[0] <= a[0] for a, b in zip(pts, pts[1:])) or any(r < 0 for _, r in pts):
            raise ValueError("roughness_orientation.points: need at least 2 rows, xi increasing, Ra >= 0")
        return np.array([p[0] for p in pts]), np.array([p[1] for p in pts]), (pts[0][0], pts[-1][0])
    if name not in CURVES:
        raise ValueError(f"unknown roughness curve {name!r}: {sorted(CURVES)}")
    c = CURVES[name]
    return np.array([p[0] for p in c["points"]]), np.array([p[1] * 1e-6 for p in c["points"]]), c["valid"]


def ra_at(xi_deg, xs, ras):
    """Ra (m) at xi by linear interpolation; held at the end values outside the table."""
    return float(np.interp(xi_deg, xs, ras))


def face_angles(helix, slope, g1, g2, nozzle_up=True, parallelogram=False):
    """xi (deg) of floor, closeout, plain side and the two roof facets of a helical channel. Parallelogram: one of g1, g2 is zero
    (the other leans both side walls); the plain side is then the roof facet turned about, and the unused facet keeps its (unused) value."""
    b = math.atan(slope)
    uc, un = math.sin(helix) * math.cos(b), (-1.0 if nozzle_up else 1.0) * math.sin(b)
    c = dict(floor=un, closeout=-un, plain=uc,
             roof1=-uc * math.cos(g1) + un * math.sin(g1), roof2=-uc * math.cos(g2) - un * math.sin(g2))
    if parallelogram:
        c["plain"] = -c["roof1"] if g1 > 0 or g2 <= 0 else -c["roof2"]
    return {k: math.degrees(math.acos(max(-1.0, min(1.0, v)))) for k, v in c.items()}


def face_lengths(channels, x, w, h):
    """Perimeter length (m) of the five faces at x, normal to the channel; they sum to the perimeter used for D_h."""
    floor, sides = channels.heat_widths(w, h, x)
    g1, g2, f = channels.roof_facets(x)
    cut = 2.0 * channels.fillet * (1.0 - math.pi / 4.0)
    plain = (h / math.cos(max(g1, g2)) if channels.roof_shape == "parallelogram" else h) - cut
    l1, l2 = f * h / math.cos(g1), (1.0 - f) * h / math.cos(g2)
    roof = sides - plain
    s1 = roof * l1 / (l1 + l2)
    return dict(floor=floor, closeout=floor, plain=plain, roof1=s1, roof2=roof - s1)


@dataclass
class FaceMap:
    """x -> [(Ra_m, perimeter weight, face, xi_deg), ...] for one channel set; used as regen.Channels.ra_faces."""
    channels: object
    contour: object
    helix: object
    nozzle_up: bool
    xs: np.ndarray
    ras: np.ndarray
    valid: tuple

    def __post_init__(self):
        self._cache, self.xi_min, self.xi_max, self.clamped = {}, 180.0, 0.0, False

    def slope(self, x):
        e, lo, hi = 1e-5, self.contour.x_injector, self.contour.x_exit
        a, b = max(x - e, lo), min(x + e, hi)
        return (float(self.contour.radius(b)) - float(self.contour.radius(a))) / (b - a)

    def __call__(self, x):
        hit = self._cache.get(x)
        if hit is not None:
            return hit
        ch = self.channels
        r = float(self.contour.radius(x))
        w, h, *_ = ch.section(x, r)
        g1, g2, _ = ch.roof_facets(x)
        ang = face_angles(self.helix(x) if self.helix else 0.0, self.slope(x), g1, g2, self.nozzle_up, ch.roof_shape == "parallelogram")
        ln = face_lengths(ch, x, w, h)
        tot = sum(ln.values())
        out = []
        for k in FACES:
            xi = ang[k]
            self.xi_min, self.xi_max = min(self.xi_min, xi), max(self.xi_max, xi)
            if not self.valid[0] - 1e-9 <= xi <= self.valid[1] + 1e-9:
                self.clamped = True
            out.append((ra_at(xi, self.xs, self.ras), ln[k] / tot, k, xi))
        self._cache[x] = out
        return out


def make(channels, contour, helix, nozzle_up, curve="composite", points=None):
    xs, ras, valid = curve_points(curve, points)
    return FaceMap(channels, contour, helix, nozzle_up, xs, ras, valid)
