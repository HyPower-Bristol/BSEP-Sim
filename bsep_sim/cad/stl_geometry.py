# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The hot-wall contour and the cooling channels of a chamber read back from its STL file (docs/models/stl-geometry.md).

The mesh is cut square to the engine axis at many stations. In each cut, rays from the axis give the hot wall, the metal behind it and the void behind that. Voids that repeat evenly
round the engine are channels: closed ones inside a jacket, or open ones between the ribs of a liner. The columns are those of geometry/export.py.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from bsep_sim.cad.checks import _slice, crossings

RAYS = 2879                    # round the engine, one every 0.125 deg. A prime number, so that the rays fall on another place of each channel
SLIVER = 0.03                  # mm: a gap or a skin thinner than this between two bodies that touch is no gap
LEAST = 0.2                    # mm, smallest channel height and width that is read
EVEN = 0.15                    # largest scatter of the spacing of channels, over the pitch
AXES = ("x", "y", "z")
COLUMNS = ("x_mm", "r_hot_wall_mm", "liner_t_mm", "width_circ_mm", "height_mm", "land_circ_mm", "pitch_mm", "helix_deg", "n_channels", "r_channel_floor_mm", "r_channel_roof_mm", "r_outside_mm")


class Cuts:
    """The sections of a triangle array (n, 3, 3) whose axis is z."""

    def __init__(self, V):
        lo = V[:, :, 2].min(axis=1)
        o = np.argsort(lo)
        self.V, self.lo = V[o], lo[o]
        self.tall = float((V[:, :, 2].max(axis=1) - lo).max())

    def at(self, z, centre=(0.0, 0.0)):
        i, j = np.searchsorted(self.lo, z - self.tall), np.searchsorted(self.lo, z, side="right")
        return _slice(self.V[i:j], z) - np.asarray(centre)


def rays(s, n=RAYS):
    """Radii where rays from the centre cross the section s, sorted, (n, k) with NaN after the last. A metal or void sliver is left out."""
    th = (np.arange(n) + 0.5) * 2 * math.pi / n
    if not len(s):
        return th, np.full((n, 2), np.nan)
    a = np.arctan2(s[:, :, 1], s[:, :, 0])
    d = np.angle(np.exp(1j * (a[:, 1] - a[:, 0])))                                     # the short way round, a section edge never passes the centre
    lo = np.where(d >= 0, a[:, 0], a[:, 0] + d) % (2 * math.pi)
    k0 = np.ceil(lo / (2 * math.pi) * n - 0.5).astype(int)
    k1 = np.ceil((lo + np.abs(d)) / (2 * math.pi) * n - 0.5).astype(int)
    m = k1 - k0
    seg = np.repeat(np.arange(len(s)), m)
    ray = (np.repeat(k0, m) + np.arange(len(seg)) - np.repeat(np.cumsum(m) - m, m)) % n
    c, sn = np.cos(th[ray]), np.sin(th[ray])
    p, q = s[seg, 0], s[seg, 1]
    v0, v1 = p[:, 1] * c - p[:, 0] * sn, q[:, 1] * c - q[:, 0] * sn
    u0, u1 = p[:, 0] * c + p[:, 1] * sn, q[:, 0] * c + q[:, 1] * sn
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.where(v0 != v1, u0 + v0 / (v0 - v1) * (u1 - u0), 0.5 * (u0 + u1))
    o = np.lexsort((r, ray))
    ray, r = ray[o], r[o]
    close = np.zeros(len(r), bool)                                                      # both sides of a sliver go
    i = 0
    near = (ray[1:] == ray[:-1]) & (np.diff(r) < SLIVER)
    while i < len(near):
        if near[i]:
            close[i] = close[i + 1] = True
            i += 2
        else:
            i += 1
    ray, r = ray[~close], r[~close]
    cnt = np.bincount(ray, minlength=n)
    out = np.full((n, max(int(cnt.max()), 2) if len(cnt) else 2), np.nan)
    out[ray, np.arange(len(r)) - np.repeat(np.cumsum(cnt) - cnt, cnt)] = r
    return th, out


def _runs(mask):
    """(first, length) of each stretch of True round the circle."""
    if mask.all() or not mask.any():
        return np.zeros((0, 2), int)
    k = int(np.flatnonzero(~mask)[0])
    m = np.roll(mask, -k)
    d = np.diff(np.concatenate([[0], m.astype(int), [0]]))
    a = np.flatnonzero(d == 1)
    return np.column_stack([(a + k) % len(mask), np.flatnonzero(d == -1) - a])


def station(s):
    """One section: dict(r, out, n, floor, roof, area, phase, open), lengths in mm, or None without a round bore."""
    th, R = rays(s)
    r1, r2 = R[:, 0], R[:, 1]
    if np.isnan(r2).mean() > 0.02:
        return None
    r = float(np.nanmedian(r1))
    if np.nanpercentile(np.abs(r1 - r), 90) > 0.02 * r:
        return None
    last = np.nanmax(R, axis=1)
    out = dict(r=r, out=float(np.nanmedian(last)), n=0)
    third = R[:, 2] if R.shape[1] > 2 else np.full(len(R), np.nan)

    def pattern(mask):
        q = _runs(mask)
        w = 2 * math.pi / len(mask)
        q = q[q[:, 1] * w * r >= LEAST]
        if len(q) < 3:
            return None
        c = np.sort((q[:, 0] + q[:, 1] / 2) * w % (2 * math.pi))
        gap = np.diff(np.append(c, c[0] + 2 * math.pi))
        return (q, c) if np.abs(gap - gap.mean()).max() <= max(EVEN * gap.mean(), 2 * w) else None
    shut = np.isfinite(third) & (third - r2 >= LEAST)
    found, top, is_open = pattern(shut), third, False
    if found is None and not shut.any():                                               # no void inside the metal: ribs standing on a liner
        lo, hi = np.nanpercentile(last, 2), np.nanpercentile(last, 98)
        if hi - lo >= LEAST:
            low = last < 0.5 * (lo + hi)
            found, is_open = pattern(low), True
            top, shut, r2 = np.full(len(R), hi), low, last
    if found is None:
        return out
    q, c = found
    keep = np.zeros(len(R), bool)
    mid = np.zeros(len(R), bool)
    for a, m in q:
        keep[(a + np.arange(m)) % len(R)] = True
        mid[(a + m // 4 + np.arange(max(m - 2 * (m // 4), 1))) % len(R)] = True          # the middle half: the corners are round
    floor, roof = float(np.nanmedian(r2[mid])), float(np.nanmedian(top[mid]))
    area = float(np.nansum((top[keep] ** 2 - r2[keep] ** 2) / 2)) * 2 * math.pi / len(R) / len(q)
    out.update(n=len(q), floor=floor, roof=roof, area=area, open=is_open)
    return out


def _along(V, axis):
    """The triangles with `axis` along z."""
    i = AXES.index(axis)
    return V[:, :, [(i + 1) % 3, (i + 2) % 3, i]]


def _centre(C, zs):
    """Axis position (x, y) from circles through the bore at the heights zs, and the largest distance of one from the mean."""
    from scipy.optimize import least_squares
    c = []
    for z in zs:
        s = C.at(z)
        if not len(s):
            continue
        p = s.reshape(-1, 2)
        g = 0.5 * (p.min(axis=0) + p.max(axis=0))
        for _ in range(3):
            th, R = rays(s - g)
            r = R[:, 0]
            ok = np.isfinite(r)
            if ok.mean() < 0.95:
                break
            q = np.column_stack([r * np.cos(th), r * np.sin(th)])[ok]
            f = least_squares(lambda v: np.hypot(q[:, 0] - v[0], q[:, 1] - v[1]) - v[2], [0, 0, np.median(r[ok])], loss="soft_l1", f_scale=0.05)
            g = g + f.x[:2]
        else:
            c.append(g)
    if not c:
        return None, None
    m = np.median(c, axis=0)
    return m, float(np.linalg.norm(np.array(c) - m, axis=1).max())


def read(path, axis="auto", unit="mm", injector="auto", step=1.0):
    """dict(rows, throat, axis, injector, centre, flags, ...). rows: one dict per station with the COLUMNS, x from the throat, negative toward the injector. Channel columns are None
    where no even pattern of channels is found. injector: auto, or the end of the axis where the injector sits, low or high."""
    from bsep_sim.cad.stl_check import load
    if axis not in ("auto", *AXES):
        raise ValueError("axis: auto, x, y or z")
    if injector not in ("auto", "low", "high"):
        raise ValueError("injector: auto, low or high")
    if not 0.05 <= step <= 20:
        raise ValueError("step: 0.05 to 20 mm")
    m = load(path, unit)
    flags = []
    if not m.is_watertight:
        flags.append("NOT CHECKED: the mesh is not closed. A cut through a hole in it can be read wrongly")
    size = np.ptp(m.bounds, axis=0)
    if axis == "auto":
        axis = AXES[int(size.argmax())]
        flags.append(f"the engine axis is taken along {axis}, the longest side of the part")
    V = _along(m.triangles.astype(np.float64), axis)
    C = Cuts(V)
    z0, z1 = float(V[:, :, 2].min()), float(V[:, :, 2].max())
    if (z1 - z0) / step > 4000:
        raise ValueError("more than 4000 stations: use a larger step")
    centre, off = _centre(C, np.linspace(z0, z1, 13)[1:-1] + 0.0137)
    if centre is None:
        raise ValueError(f"no round bore is found along {axis}. Choose another axis, or check that the file holds the chamber")
    zs = np.linspace(z0 + 0.02, z1 - 0.02, max(int(math.ceil((z1 - z0) / step)), 20) + 1)
    got = [(z, station(C.at(z, centre))) for z in zs]
    got = [(z, g) for z, g in got if g]
    if len(got) < 15:
        raise ValueError(f"only {len(got)} cuts along {axis} show a round bore. Choose another axis, or check that the file holds the chamber")
    if off > 0.2:
        flags.append(f"the bore is off its mean axis by up to {off:.2f} mm")
    z, r = np.array([a for a, _ in got]), np.array([g["r"] for _, g in got])
    i = int(r.argmin())
    if r[i] > 0.99 * min(r[0], r[-1]):
        raise ValueError("the bore is nowhere narrower than at both of its ends, so the part holds no throat")
    zt, rt = _throat(z, r, i, lambda v: (station(C.at(v, centre)) or {}).get("r"))
    if injector == "auto":
        k = max(len(r) // 10, 2)
        a, b = abs(r[k] - r[0]) / r[0], abs(r[-1] - r[-1 - k]) / r[-1]
        injector = "low" if a <= b else "high"
        flags.append(f"the injector is taken at the {injector} end of {axis}, where the bore changes least")
    sign = 1.0 if injector == "low" else -1.0
    mid = np.array([0.5 * (g["floor"] + g["roof"]) if g["n"] else np.nan for _, g in got])
    lean = np.gradient(mid, z)                                   # slope of the surface at mid height of the channels, NaN beside a station without them
    rows = []
    for (zz, g), rm, dr in zip(got, mid, lean):
        row = dict.fromkeys(COLUMNS)
        row.update(x_mm=sign * (zz - zt), r_hot_wall_mm=g["r"], r_outside_mm=g["out"], n_channels=g["n"])
        if g["n"]:
            t = _turn(C, zz, centre, rm, dr, g["n"], 0.1 * 2 * math.pi * rm / g["n"]) if np.isfinite(dr) else None
            row.update(r_channel_floor_mm=g["floor"], r_channel_roof_mm=g["roof"], _w=g["area"] / (g["roof"] - g["floor"]), _turn=None if t is None else sign * t)
        rows.append(row)
    rows.sort(key=lambda d: d["x_mm"])
    _square(rows)
    n = [d["n_channels"] for d in rows]
    if any(n):
        gone = [d["x_mm"] for d in rows if not d["n_channels"]]
        if gone:
            flags.append(f"no even pattern of channels at {len(gone)} of {len(rows)} stations, between x = {min(gone):.1f} and {max(gone):.1f} mm: rings, ports, a flange or solid ends")
    else:
        flags.append("no cooling channels are found, only the contour")
    if any(g.get("open") for _, g in got):
        flags.append("the channels are open at the top, so their height is that of the ribs")
    return dict(file=Path(path).name, axis=axis, unit=unit, injector=injector, centre=[float(v) for v in centre], step=float(zs[1] - zs[0]), throat=dict(r_mm=rt, at=zt), length=float(rows[-1]["x_mm"] - rows[0]["x_mm"]), rows=rows,
                counts=sorted({d["n_channels"] for d in rows if d["n_channels"]}), flags=flags)


def _square(rows):
    """Liner thickness and channel height square to the hot wall, and width, pitch and helix at the channel floor, as the design states them. A cut across the axis meets the channel at
    another place of the wall than the hot face, so on a bend the slope alone is not enough: from each wall point the normal is followed to the floor, the middle and the roof of the
    channel. The width square to the flow is the same at each depth, and the helix goes with the radius."""
    x, r = (np.array([d[k] for d in rows]) for k in ("x_mm", "r_hot_wall_mm"))
    k = np.flatnonzero([d["n_channels"] > 0 for d in rows])
    if len(k) < 5:
        for i in k:
            rows[i].update(dict.fromkeys(("r_channel_floor_mm", "r_channel_roof_mm")), n_channels=0)
        return
    slope = np.gradient(r, x)
    q = np.sqrt(1 + slope ** 2)
    get = lambda c: np.array([np.nan if rows[i].get(c) is None else rows[i][c] for i in k], float)                   # noqa: E731
    floor, roof = get("r_channel_floor_mm"), get("r_channel_roof_mm")

    def reach(y):
        """Distance along each normal to the surface with radii y."""
        d = np.zeros(len(x))
        for _ in range(60):
            d += 0.7 * q * (np.interp(x - slope / q * d, x[k], y) - r - d / q) / np.maximum(q ** 2, 1.0)
        return d
    t, top = reach(floor), reach(roof)
    foot = x - slope / q * 0.5 * (t + top)                         # where each normal is at mid height
    r_floor, r_mid = r + t / q, r + 0.5 * (t + top) / q
    w, turn = get("_w"), get("_turn")
    w = np.interp(foot, x[k], w)
    ok = np.isfinite(turn)
    turned = np.interp(foot, x[k][ok], turn[ok]) / q if ok.sum() > 2 else np.zeros(len(x))            # angle per mm along the channel's middle
    along = np.gradient(foot, x)                                                                      # the design counts the length along the hot face
    along[k[0]], along[k[-1]] = along[k[1]], along[k[-2]]                                              # at the ends the slope is half that of the wall beyond
    tan = r_floor * turned * along
    w = w * np.cos(np.arctan(turned * r_mid)) / np.cos(np.arctan(tan))
    for i in k:
        d = rows[i]
        pitch = 2 * math.pi * r_floor[i] / d["n_channels"]
        d.update(liner_t_mm=float(t[i]), height_mm=float(top[i] - t[i]), width_circ_mm=float(w[i]), pitch_mm=float(pitch), land_circ_mm=float(pitch - w[i]),
                 helix_deg=None if d["_turn"] is None else abs(math.degrees(math.atan(tan[i]))))
    for d in rows:
        d.pop("_w", None)
        d.pop("_turn", None)


def _turn(C, z, centre, R, slope, n, dz):
    """Angle per mm by which the pattern of n channels turns between two cuts dz apart, on a circle at mid height of the channel in each cut. None where a circle does not cross it 2 n times."""
    ph = []
    for v in (z - dz / 2, z + dz / 2):
        th, metal = crossings(C.at(v, centre), R + slope * (v - z))
        if len(th) != 2 * n:
            return None
        gap = np.diff(np.append(th, th[0] + 2 * math.pi))
        k = slice(1 if metal else 0, None, 2)                    # the void arcs
        ph.append(np.angle(np.exp(1j * n * (th + gap / 2)[k]).mean()))
    return float(np.angle(np.exp(1j * (ph[1] - ph[0])))) / n / dz


def _throat(z, r, i, at):
    """Height and radius of the narrowest place: one parabola for each side, with their tops together, through cuts where the radius is within 1 % of the least. The two arcs of a
    throat differ in curvature, so one parabola would put it off to a side."""
    from scipy.optimize import least_squares
    near = np.flatnonzero(r <= 1.01 * r[i])
    a, b = z[max(near.min() - 1, 0)], z[min(near.max() + 1, len(z) - 1)]
    v = np.linspace(a, b, 41)
    y = np.array([at(k) or np.nan for k in v])
    k = y <= 1.01 * np.nanmin(y)
    v, y = v[k], y[k]
    if len(v) < 6:
        return float(z[i]), float(r[i])
    f = least_squares(lambda p: p[1] + np.where(v < p[0], p[2], p[3]) * (v - p[0]) ** 2 - y, [v[int(y.argmin())], y.min(), 0.03, 0.03], x_scale=[0.1, 0.01, 0.01, 0.01])
    return float(f.x[0]), float(f.x[1])


def contour_csv(d):
    """x_mm, r_mm of the hot wall, for `bsep` and the contour import."""
    return f"# hot wall read from {d['file']}\nx_mm,r_mm\n" + "".join(f"{r['x_mm']:.4f},{r['r_hot_wall_mm']:.4f}\n" for r in d["rows"])


def channels_csv(d):
    s = lambda v: "" if v is None else str(v) if isinstance(v, int) else f"{v:.4f}"                    # noqa: E731
    return f"# channels read from {d['file']}\n" + ",".join(COLUMNS) + "\n" + "".join(",".join(s(r[c]) for c in COLUMNS) + "\n" for r in d["rows"] if r["n_channels"])


def sizes(d):
    """Channel sizes in the form of a design's cooling block, m: count, helix, and width, height and liner at the injector end, the throat and the exit. None without channels or where
    their number changes along the part. Between the three places the design has its own law, so compare() tells how well they fit."""
    rows = [r for r in d["rows"] if r["n_channels"] and r["width_circ_mm"] is not None]
    if len(rows) < 5 or len(d["counts"]) != 1:
        return None
    ends = dict(chamber=rows[1], throat=min(rows, key=lambda r: abs(r["x_mm"])), exit=rows[-2])           # the first and last cuts can touch the end of a channel
    helix = [r["helix_deg"] for r in rows if r["helix_deg"] is not None]
    a = float(np.median(helix)) if helix else 0.0
    return dict(n_channels=d["counts"][0], helix_deg=round(a, 1) if a > 0.5 else 0.0, **{k: {e: round(r[c], 2) / 1e3 for e, r in ends.items()} for k, c in (("width", "width_circ_mm"), ("height", "height_mm"), ("wall", "liner_t_mm"))})


def compare(d, cfg):
    """The design beside the file: [dict(key, label, stations, worst, at_x, mean)], differences file minus design in mm, degrees or channels, over the stations that both hold."""
    from bsep_sim.engine.analysis import _where, analyze, build_channels
    from bsep_sim.geometry import export
    res = analyze(cfg, run_regen=False)
    con = res.contour
    x = np.array([r["x_mm"] for r in d["rows"]])
    ok = (x >= con.x_injector * 1e3) & (x <= con.x_exit * 1e3)
    out = []

    def row(key, label, have, want):
        a = np.array([np.nan if v is None else v for v in have], float) - want
        if np.isfinite(a).any():
            i = int(np.nanargmax(np.abs(a)))
            out.append(dict(key=key, label=label, stations=int(np.isfinite(a).sum()), mean=float(np.nanmean(a)), worst=float(a[i]), at_x=float(x[i])))
    row("r_hot_wall_mm", "Hot wall radius", [r["r_hot_wall_mm"] if k else None for r, k in zip(d["rows"], ok)], np.array([float(con.radius(v / 1e3)) * 1e3 if k else np.nan for v, k in zip(x, ok)]))
    if cfg.cooling and d["counts"]:
        k = cfg.cooling[0]
        a, b = sorted((_where(k.x_from, con), _where(k.x_to, con)))
        c = export.channel_rows(con, build_channels(k, con), a, b, n=1000)
        t = {n: [v[n] for v in c] for n in c[0]}
        tx = np.asarray(t["x_mm"], float)
        o = np.argsort(tx)
        inside = (x >= tx.min()) & (x <= tx.max())
        for key, label in (("liner_t_mm", "Liner thickness"), ("height_mm", "Channel height"), ("width_circ_mm", "Channel width, round the engine"), ("helix_deg", "Helix angle"), ("n_channels", "Number of channels")):
            y = np.asarray(t[key], float)[o]
            want = y[np.clip(np.searchsorted(tx[o], x), 0, len(o) - 1)] if key == "n_channels" else np.interp(x, tx[o], y)
            row(key, label, [r[key] if r["n_channels"] else None for r in d["rows"]], np.where(inside, want, np.nan))
    return out
