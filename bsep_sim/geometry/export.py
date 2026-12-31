# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Contour and channel export: CSV tables and a minimal hand-written DXF (AutoCAD R12 ASCII, POLYLINE entities).

The DXF follows the published R12 structure (SECTION/ENTITIES, POLYLINE with VERTEX and SEQEND records, group codes as
paired lines: 0 entity type, 8 layer, 10/20/30 point, 66 vertices-follow, 70 flags). Plain 2-D polylines, millimetres,
x along the axis from the throat (+ downstream), y the radius; the mirrored half (-y) is added on request. No library.
Layers: CONTOUR (hot-gas wall), AXIS, and when a channel set is given LINER_COLD (channel floor, t square to the wall)
and CHANNEL_TOP (t + h square to the wall). Every number is the model's geometry, nothing is added or smoothed.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np


def contour_rows(contour):
    """One row per contour point: x, r in mm, local area ratio, segment name."""
    x, r = np.asarray(contour.x), np.asarray(contour.r)
    rows = []
    for xi, ri in zip(x, r):
        seg = next((n for n, a, b in contour.segments if a - 1e-12 <= xi <= b + 1e-12), "")
        rows.append(dict(x_mm=xi * 1e3, r_mm=ri * 1e3, area_ratio=(ri / contour.r_t) ** 2, segment=seg))
    return rows


def channel_rows(contour, channels, x_from=None, x_to=None, n=200):
    """Channel dimensions at n stations of [x_from, x_to] (default the whole contour), mm and degrees: hot-wall radius,
    liner thickness, channel width (circumferential), height, land, pitch, helix angle, and the radii of the channel
    floor (r + t) and roof (r + t + h). `channels` is a heat.regen.Channels."""
    x0 = contour.x_injector if x_from is None else x_from
    x1 = contour.x_exit if x_to is None else x_to
    rows = []
    for x in np.linspace(x0, x1, n):
        r = float(contour.radius(x))
        w, h, t, pitch, land, area, dh = channels.section(float(x), r)
        c = 1.0 / channels.path_factor(float(x))
        a = math.degrees(math.acos(c)) if channels.helix else 0.0
        rows.append(dict(x_mm=x * 1e3, r_hot_wall_mm=r * 1e3, liner_t_mm=t * 1e3, width_circ_mm=w / c * 1e3,
                         height_mm=h * 1e3, land_circ_mm=land / c * 1e3, pitch_mm=pitch * 1e3, helix_deg=a,
                         r_channel_floor_mm=(r + t) * 1e3, r_channel_roof_mm=(r + t + h) * 1e3,
                         area_mm2=area * 1e6, d_hydraulic_mm=dh * 1e3, n_channels=channels.n_wall))
    return rows


def write_csv(path, rows):
    rows = list(rows)
    if not rows:
        raise ValueError("no rows to write")
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _polyline(layer, pts, closed=False):
    out = ["0", "POLYLINE", "8", layer, "66", "1", "70", "1" if closed else "0"]
    for x, y in pts:
        out += ["0", "VERTEX", "8", layer, "10", f"{x:.6f}", "20", f"{y:.6f}", "30", "0.0"]
    out += ["0", "SEQEND", "8", layer]
    return out


def dxf_text(layers, mirror=True):
    """layers: dict name -> list of (x_mm, y_mm). Returns the DXF file text."""
    ent = []
    for name, pts in layers.items():
        if len(pts) < 2:
            raise ValueError(f"layer {name}: need at least 2 points")
        ent += _polyline(name, pts)
        if mirror and name != "AXIS":
            ent += _polyline(name, [(x, -y) for x, y in pts])
    names = list(layers)
    tbl = ["0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", str(len(names))]
    for n in names:
        tbl += ["0", "LAYER", "2", n, "70", "0", "62", "7", "6", "CONTINUOUS"]
    tbl += ["0", "ENDTAB", "0", "ENDSEC"]
    head = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "0", "ENDSEC"]
    body = ["0", "SECTION", "2", "ENTITIES"] + ent + ["0", "ENDSEC", "0", "EOF"]
    return "\n".join(head + ["999", UNIT_NOTE] + tbl + body) + "\n"


def write_dxf(path, contour, channels=None, mirror=True, n_channel=200):
    x, r = np.asarray(contour.x) * 1e3, np.asarray(contour.r) * 1e3
    layers = {"CONTOUR": list(zip(x.tolist(), r.tolist())),
              "AXIS": [(float(x[0]), 0.0), (float(x[-1]), 0.0)]}
    if channels is not None:
        rows = channel_rows(contour, channels, n=n_channel)
        xs, rs, t, h = (np.array([q[k] for q in rows]) for k in ("x_mm", "r_hot_wall_mm", "liner_t_mm", "height_mm"))
        slope = np.gradient(rs, xs)
        q = np.hypot(1.0, slope)
        for name, d in (("LINER_COLD", t), ("CHANNEL_TOP", t + h)):            # offset square to the wall, as liner.stl
            layers[name] = list(zip((xs - d * slope / q).tolist(), (rs + d / q).tolist()))
    Path(path).write_text(dxf_text(layers, mirror), encoding="utf-8")


def read_dxf_polylines(path):
    """Minimal reader for R12 POLYLINE files such as those written here: list of (layer, [(x, y), ...]) in file order.
    Used by the tests."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    pairs = [(lines[i].strip(), lines[i + 1].strip()) for i in range(0, len(lines) - 1, 2)]
    out, cur, layer = [], None, None
    for code, val in pairs:
        if code == "0" and val == "POLYLINE":
            cur, layer = [], None
        elif code == "0" and val == "SEQEND":
            out.append((layer, [tuple(p) for p in cur]))
            cur = None
        elif cur is not None and code == "8" and layer is None:
            layer = val
        elif cur is not None and code == "10":
            cur.append([float(val), None])
        elif cur is not None and code == "20":
            cur[-1][1] = float(val)
    return out


# --- DXF contour import -------------------------------------------------------------------------------------------------

UNIT_NOTE = "units: mm"            # DXF comment (group 999): R12 has no unit variable
_INSUNITS = {1: 0.0254, 2: 0.3048, 4: 1e-3, 5: 1e-2, 6: 1.0}      # DXF reference, $INSUNITS: 1 in, 2 ft, 4 mm, 5 cm, 6 m
_SUPPORTED = ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "SPLINE")
_IGNORED = ("TEXT", "MTEXT", "POINT", "DIMENSION", "VIEWPORT", "HATCH", "LEADER")


def _dxf_pairs(path):
    raw = Path(path).read_bytes()
    if raw[:22].startswith(b"AutoCAD Binary DXF"):
        raise ValueError(f"{path}: binary DXF is not supported. Save as ASCII DXF (R12 or later)")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    lines = text.splitlines()
    if len(lines) < 4:
        raise ValueError(f"{path}: not a DXF file (too short)")
    pairs = []
    for i in range(0, len(lines) - 1, 2):
        try:
            pairs.append((int(lines[i].strip()), lines[i + 1].strip()))
        except ValueError:
            raise ValueError(f"{path}: not a valid ASCII DXF (group code expected at line {i + 1}, found {lines[i][:20]!r})") from None
    return pairs


def _dxf_entities(pairs):
    """[(type, [(code, value)...])] of the ENTITIES section; POLYLINE keeps its VERTEX records in a 'verts' list."""
    ents, i, n = [], 0, len(pairs)
    while i < n and not (pairs[i] == (2, "ENTITIES") and i > 0 and pairs[i - 1] == (0, "SECTION")):
        i += 1
    if i >= n:
        raise ValueError("no ENTITIES section in the DXF")
    i += 1
    cur = None
    while i < n:
        c, v = pairs[i]
        if c == 0 and v == "ENDSEC":
            break
        if c == 0:
            if cur is not None:
                ents.append(cur)
            cur = (v, [])
        elif cur is not None:
            cur[1].append((c, v))
        i += 1
    if cur is not None:
        ents.append(cur)
    out, k = [], 0
    while k < len(ents):
        t, d = ents[k]
        if t == "POLYLINE":
            verts, k = [], k + 1
            while k < len(ents) and ents[k][0] == "VERTEX":
                verts.append(ents[k][1])
                k += 1
            out.append(("POLYLINE", d, verts))
            if k < len(ents) and ents[k][0] == "SEQEND":
                k += 1
            continue
        out.append((t, d, None))
        k += 1
    return out


def _f(d, code, default=None):
    for c, v in d:
        if c == code:
            return float(v)
    return default


def _layer(d):
    for c, v in d:
        if c == 8:
            return v
    return "0"


def _arc_points(cx, cy, r, a0, a1, step_deg=1.0):
    if a1 <= a0:
        a1 += 360.0
    n = max(int(math.ceil((a1 - a0) / step_deg)), 2)
    a = np.radians(np.linspace(a0, a1, n + 1))
    return np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)])


def _bulge_points(p, q, b, step_deg=1.0):
    """Arc between p and q with bulge b = tan(theta/4) (DXF LWPOLYLINE): chord points on the circle."""
    th = 4.0 * math.atan(b)
    ch = math.hypot(q[0] - p[0], q[1] - p[1])
    if ch < 1e-15:
        return np.array([p, q])
    r = ch / (2.0 * math.sin(abs(th) / 2.0))
    mx, my = 0.5 * (p[0] + q[0]), 0.5 * (p[1] + q[1])
    s = 1.0 if th > 0 else -1.0
    h = s * r * math.cos(abs(th) / 2.0)                 # centre: left of p->q for a CCW arc, right for CW
    lx, ly = -(q[1] - p[1]) / ch, (q[0] - p[0]) / ch
    cx, cy = mx + h * lx, my + h * ly
    a0, a1 = math.atan2(p[1] - cy, p[0] - cx), math.atan2(q[1] - cy, q[0] - cx)
    n = max(int(math.ceil(abs(math.degrees(th)) / step_deg)), 2)
    if th > 0:
        if a1 <= a0:
            a1 += 2 * math.pi
    else:
        if a1 >= a0:
            a1 -= 2 * math.pi
    a = np.linspace(a0, a1, n + 1)
    pts = np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)])
    pts[0], pts[-1] = p, q
    return pts


def _spline_points(d, what):
    from scipy.interpolate import BSpline
    deg = int(_f(d, 71, 3))
    knots = [float(v) for c, v in d if c == 40]
    xs = [float(v) for c, v in d if c == 10]
    ys = [float(v) for c, v in d if c == 20]
    fx = [float(v) for c, v in d if c == 11]
    fy = [float(v) for c, v in d if c == 21]
    wts = [float(v) for c, v in d if c == 41]
    if len(xs) >= deg + 1 and len(knots) == len(xs) + deg + 1:
        if wts and (len(wts) != len(xs) or max(wts) - min(wts) > 1e-9):
            raise ValueError(f"{what}: rational SPLINE (non-uniform weights) is not supported. Export it as a non-rational "
                             "spline or as a polyline")
        t = np.linspace(knots[deg], knots[-deg - 1], 400)
        c = np.column_stack([xs, ys])
        return BSpline(np.array(knots), c, deg)(t)
    if len(fx) >= 2:
        return np.column_stack([fx, fy])           # fit points only: joined by straight chords (flagged by the caller)
    raise ValueError(f"{what}: SPLINE with neither a valid control polygon (knots, control points) nor fit points")


def read_dxf_contour(path, *, layer: str | None = None, unit: str = "auto", axis: str = "x", tol_rel: float = 1e-3):
    """Hot-wall contour from an ASCII DXF as an (n, 2) array [x, r] in metres, x increasing (injector to exit).

    Supported entities: LINE, LWPOLYLINE (with bulge arcs), POLYLINE/VERTEX (R12), ARC, SPLINE (non-rational B-spline from
    its knots and control points; fit points only are joined by chords). Other geometry (CIRCLE, ELLIPSE, 3DFACE, INSERT,
    ...) raises; text, points and dimensions are ignored. The pieces of the chosen layer are joined end to end (gaps above
    tol_rel x the extent raise and name the gap); entities lying on the axis and vertical lines at the ends (the injector
    face) are dropped; a profile on both sides of the axis (as `write_dxf` mirrors) is reduced to the upper half.
    layer: None = 'CONTOUR' if present, else every layer. unit: 'm', 'mm', 'in' or 'auto' ($INSUNITS in the header or the comment `write_dxf` leaves, else an
    error: a DXF has no reliable unit). axis: 'x' (axial coordinate is x, radius y) or 'y'."""
    pairs = _dxf_pairs(path)
    scale = None
    for i, (c, v) in enumerate(pairs):
        if c == 9 and v == "$INSUNITS" and i + 1 < len(pairs):
            u = int(float(pairs[i + 1][1]))
            scale = _INSUNITS.get(u)
    if scale is None and (999, UNIT_NOTE) in pairs:
        scale = 1e-3
    if unit == "auto":
        if scale is None:
            raise ValueError(f"{path}: the DXF header has no usable $INSUNITS. Give unit='m', 'mm' or 'in'")
    else:
        scale = {"m": 1.0, "mm": 1e-3, "in": 0.0254}.get(unit)
        if scale is None:
            raise ValueError("unit must be 'auto', 'm', 'mm' or 'in'")
    if axis not in ("x", "y"):
        raise ValueError("axis must be 'x' or 'y'")
    ents = _dxf_entities(pairs)
    layers = sorted({_layer(d) for t, d, _ in ents})
    if layer is None:
        layer = "CONTOUR" if "CONTOUR" in layers else None
    use = [(t, d, v) for t, d, v in ents if layer is None or _layer(d) == layer]
    if not use:
        raise ValueError(f"{path}: no entities on layer {layer!r}. Layers present: {layers}")
    bad = sorted({t for t, d, _ in use if t not in _SUPPORTED and t not in _IGNORED and t != "SEQEND"})
    if bad:
        raise ValueError(f"{path}: unsupported entity type(s) {bad} on the contour layer (supported: {', '.join(_SUPPORTED)}); "
                         "explode or redraw them as lines, arcs, polylines or splines")
    pieces, notes = [], []
    for t, d, verts in use:
        if t == "LINE":
            pieces.append(np.array([[_f(d, 10), _f(d, 20)], [_f(d, 11), _f(d, 21)]]))
        elif t == "ARC":
            pieces.append(_arc_points(_f(d, 10), _f(d, 20), _f(d, 40), _f(d, 50), _f(d, 51)))
        elif t == "SPLINE":
            if not any(c == 40 for c, _ in d):
                notes.append("a SPLINE has fit points only: joined by chords")
            pieces.append(_spline_points(d, "SPLINE"))
        elif t == "LWPOLYLINE":
            vs, cur = [], None
            for c, v in d:
                if c == 10:
                    cur = [float(v), None, 0.0]
                    vs.append(cur)
                elif c == 20 and cur is not None:
                    cur[1] = float(v)
                elif c == 42 and cur is not None:
                    cur[2] = float(v)
            closed = int(_f(d, 70, 0)) & 1
            if len(vs) < 2:
                continue
            pts = []
            seq = vs + ([vs[0]] if closed else [])
            for a, b in zip(seq[:-1], seq[1:]):
                seg = _bulge_points(a[:2], b[:2], a[2]) if abs(a[2]) > 1e-12 else np.array([a[:2], b[:2]])
                pts.append(seg if not pts else seg[1:])
            pieces.append(np.vstack(pts))
        elif t == "POLYLINE":
            pts = np.array([[_f(vd, 10), _f(vd, 20)] for vd in verts if _f(vd, 10) is not None])
            if len(pts) >= 2:
                pieces.append(pts)
    pieces = [p for p in pieces if len(p) >= 2]
    if not pieces:
        raise ValueError(f"{path}: no supported geometry found")
    if axis == "y":
        pieces = [p[:, ::-1] for p in pieces]
    allp = np.vstack(pieces)
    ext = max(np.ptp(allp[:, 0]), np.ptp(allp[:, 1]))
    tol = tol_rel * ext
    # drop pieces on the axis
    pieces = [p for p in pieces if np.max(np.abs(p[:, 1])) > tol]
    if not pieces:
        raise ValueError(f"{path}: every entity lies on the axis (y = 0)")
    # keep the upper half if both halves are present
    if any(p[:, 1].max() > tol for p in pieces) and any(p[:, 1].min() < -tol for p in pieces):
        pieces = [p for p in pieces if p[:, 1].mean() > 0]
        notes.append("profile on both sides of the axis: upper half used")
    elif all(p[:, 1].max() < tol for p in pieces):
        pieces = [p * np.array([1.0, -1.0]) for p in pieces]
    chain = _join_pieces(pieces, tol, path)
    # strip vertical lines at the ends (injector face)
    vertical = lambda a, b: abs(b[0] - a[0]) <= 1e-6 * ext + 1e-3 * abs(b[1] - a[1])
    while len(chain) > 2 and vertical(chain[0], chain[1]):
        chain = chain[1:]
    while len(chain) > 2 and vertical(chain[-2], chain[-1]):
        chain = chain[:-1]
    if chain[0, 0] > chain[-1, 0]:
        chain = chain[::-1]
    if np.hypot(*(chain[0] - chain[-1])) <= tol:
        raise ValueError(f"{path}: the outline is closed. Give the hot-wall profile as an open curve from the injector face to the exit")
    dx = np.diff(chain[:, 0])
    if np.any(dx <= 1e-12 * ext):
        raise ValueError(f"{path}: the profile is not single-valued in x (a vertical or backward run inside the contour)")
    return chain * scale


def _join_pieces(pieces, tol, path):
    """Chain open pieces end to end by nearest endpoints; ValueError naming a gap larger than tol."""
    left = [p.copy() for p in pieces]
    chain = left.pop(0)
    while left:
        best = None
        for i, p in enumerate(left):
            for flip_new in (False, True):
                for at_end in (True, False):
                    q = p[::-1] if flip_new else p
                    a, b = (chain[-1], q[0]) if at_end else (q[-1], chain[0])
                    dd = float(np.hypot(*(a - b)))
                    if best is None or dd < best[0]:
                        best = (dd, i, flip_new, at_end)
        dd, i, flip_new, at_end = best
        if dd > tol:
            raise ValueError(f"{path}: the contour pieces are not connected: nearest gap {dd:.4g} drawing units (tolerance {tol:.3g}) "
                             f"near x = {chain[-1][0]:.4g}, y = {chain[-1][1]:.4g}")
        p = left.pop(i)
        q = p[::-1] if flip_new else p
        chain = np.vstack([chain, q[1:]]) if at_end else np.vstack([q[:-1], chain])
    return chain
