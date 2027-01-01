# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Design config -> PicoGK parameters (JSON, mm). The C# generator (bsep_sim/cad/picogk) reads only this and draws what it is given.

Channel definition, as the test-print coupons (tools/print_coupons.py, tools/print_split.py) and the sim (bsep_sim.engine.analysis.build_channels):
  * width normal to the channel, constant with depth; gable roof following the local wall slope (roof_facets), mean width unchanged;
  * liner and closeout measured along the wall normal; 0.2 mm (config corner_fillet) on the four corners, none on the apex;
  * helix angle (config helix_points, else helix_deg) held at the liner's coolant face, constant-pitch screw at depth (beta(R) = atan(R * dPhi/dm));
  * left-handed (angle decreasing up the engine), as the conjugate CFD meshed it;
  * n_channels channels, count, width, height, helix and roof all from the config; straight channels when the config has no helix;
  * with split_outside, each channel splits in two upstream of x1 * r_t and downstream of x2 * r_t (shape constants in shape_split), where those stations lie on
    the engine; without it the channels run through unsplit.
What cannot be drawn (unsupported) is refused with the reason: several circuits, multi-pass layouts, a jacket over part of the engine, no closeout thickness.
World frame: z up, flange back face (injector side) on the plate at z = 0, the injector face at z = zc0 = flange thickness, the nozzle exit at the top.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from bsep_sim.cad import fittings as _fittings
from bsep_sim.cad import injector as _injector
from bsep_sim.cad import outlet as _outlet
from bsep_sim.cad.artwork import plate_rows
from bsep_sim.cad.checks import USUAL_ROOF

ROOT = Path(__file__).resolve().parents[2]
VERSION = 1
DZ = 0.05                        # mm, table step along the axis
LINER_MARGIN = 0.005             # mm added to the liner thickness along the wall normal
T_DEG = 50.0                     # self-supporting flank and roof of the manifold rings, deg from horizontal (the legacy rings used 50)

# defaults for what the config does not carry: each is tagged in params["table"] (source: BSEP / E4 / DERIVED / ASSUMPTION)
DEFAULTS = dict(
    flange_t=8.0,             # E4 STL y 0..8
    bolt_d=6.5, bolt_n=6, bolt_phase=30.0, lobe_R=7.5,      # E4 INJ s5; count and phase ASSUMPTION (E4 has 12 on a 119.6 mm bore)
    angle_rule="at_depth",    # "at_depth": channel width holds square to the channel at every depth. "gas_wall": angle from the length along the gas wall, for widths that allow for the curvature
    ring_style="outer",       # "outer": cavities outside the closeout, one slot per channel, ribs run through; "liner": cavities open on the liner, no ribs under them
    ring_past=1.0,            # mm, outer: the channels start this far below the injector face, inside the flange, so the wall at the face has coolant behind it
    ring_cap=1.0,             # mm, outer: solid metal between the channel ends and the nozzle exit plane, at the liner
    ring_floor=0.3,           # mm, outer: head cavity floor above the injector face
    ring_slot_factor=1.5,     # outer: slot flow area over the channel's flow area
    ring_wall=1.1,            # 1.0 mm shell limit + 0.1 mm margin (legacy margins.shell)
    joint_blend=3.0,          # mm, blend where the rings and ports meet the body and each other: a filled corner, never metal taken away
    ring_k=1.0,               # mm, rounding of the ring cavity corners
    ring_area_factor=1.12,    # over the sum of channel areas it serves (manifold-distribution.md asks 1.05; the rest covers the rounding)
    ring_u_max=8.0,           # mm, ring depth beyond the liner's coolant face
    ring_gap=1.0,             # mm, liner style: solid between the exit ring and the nozzle exit plane
    ring_gap_head=3.5,        # mm, liner style: above the injector face: the igniter and PT passages enter the chamber under the head ring
    pas_out=5.7,              # mm, plate-side radius of the igniter and PT passages beyond the piston bore: 58 deg from horizontal through an 8 mm flange
    # liner style only: with the channels running past the face these passages would cut them, so the outer style leaves them to the injector
    pas_ig_d=3.0, pas_pt_d=1.6, pas_ig_deg=180.0, pas_pt_deg=(120.0, 240.0), pas_z_in=0.7,    # E4 INJ s4/s8 sizes; routing and angles as in the E4 build
    port_beta=-50.0,          # deg from horizontal, inlet bore; negative descends away from the ring (no height above the exit plane), positive rises (adds about 29 mm of height)
    port_cap_deg=50.0,       # surface angle from horizontal of the cone ending the head-ring outlet bore
    outlet_deg=0.0, inlet_deg=180.0,    # angular positions of the head-ring outlet and the exit-ring inlet
    tap_clear=3.0,            # mm, inlet tap clear of the nozzle's outer wall
    inlet_tap_d=19.0, inlet_tap_depth=16.0, inlet_bore_d=12.0, inlet_boss_R=11.5,      # E4 CH s1, s3
    phase_deg=5.16,           # channel pattern phase about the axis; no physical meaning (the coupons' is matched by a registration, see tests)
    base_h=10.0,              # mm sacrificial base under the flange (E4 depowdering base), counted in the assembly's print height
    stock_h=0.3,              # mm machining stock on the print height
    height_limit=300.0,       # mm, printer build height (override with build_params(height_limit=...))
    overhang_limit=45.0,      # deg from horizontal
    min_channel=1.0,          # mm, usual smallest passage that loose powder leaves
    min_wall=0.8,             # liner, normal (hard fail), shell 1.0 mm
    stock=0.0,                # mm, finishing stock on the hot wall (the method is open: nothing is added)
    finish_skin=0.5,          # mm, depth of the tag body that marks the finished hot-wall zone
)


class CadInputError(ValueError):
    """The config lacks something the CAD needs, or asks for something it cannot draw."""


class RingTooSmall(CadInputError):
    """No manifold ring of the allowed depth and height has the flow area the channels need."""


def unsupported(cfg):
    """Reasons why this config has no printable jacket (empty list = it can be built)."""
    out = []
    if not cfg.cooling:
        return ["there is no cooling circuit: add a `cooling` block"]
    if cfg.structures is None or cfg.structures.closeout_thickness is None:
        out.append("the closeout thickness is missing: set `structures.closeout_thickness`")
    if len(cfg.cooling) > 1:
        out.append(f"it has {len(cfg.cooling)} cooling circuits and the CAD draws one")
    k = cfg.cooling[0]
    if k.layout != "single":
        out.append(f"cooling layout '{k.layout}' needs a return manifold that is not modelled: only 'single' is drawn")
    if (k.x_from, k.x_to) not in (("injector", "exit"), ("exit", "injector")):
        out.append(f"the jacket runs from {k.x_from} to {k.x_to}: only a jacket from the injector to the exit is drawn")
    return out


def _envelope(zs, ax, rad):
    """Largest radius of the polyline (ax, rad) at each height: the outer surface where a normal offset folds over itself."""
    out = np.empty(len(zs))
    for i, z in enumerate(zs):
        d = ax - z
        j = np.nonzero(d[:-1] * d[1:] <= 0)[0]
        if not len(j):
            raise ValueError(f"outer surface does not reach z = {z}")
        w = d[j] / (d[j] - d[j + 1] + 1e-300)
        out[i] = np.max(rad[j] + w * (rad[j + 1] - rad[j]))
    return out


def load_config(cfg):
    from bsep_sim.engine import io
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.textio import WORK
    if isinstance(cfg, EngineConfig):
        return cfg, "<object>"
    p = Path(cfg)
    if not p.is_absolute():
        p = WORK / p
    return io.load(p), str(p)


def shape_split(w_mm, pitch18_mm, L=10.0, b0=0.9, rn=0.25):
    """Channel split shape constants (mm): nose position sn = (2 b0 + 2 rn - w) / pitch18 * L."""
    return dict(W=w_mm, P=pitch18_mm, L=L, b0=b0, rn=rn, sn=(2 * b0 + 2 * rn - w_mm) / pitch18_mm * L)


def wall_tables(cfg, res, dz=DZ):
    """Axis tables of the jacket wall (mm), uniform in x_c = x - x_injector."""
    from bsep_sim.engine.analysis import build_channels
    con, k = res.contour, cfg.cooling[0]
    ch = build_channels(k, con)
    x0 = float(con.x_injector) * 1e3
    L = float(con.x_exit) * 1e3 - x0
    n = int(round(L / dz)) + 1
    xc = np.linspace(0.0, L, n)
    x_m = (xc + x0) * 1e-3
    r = np.array([float(con.radius(x)) for x in x_m]) * 1e3
    rp = np.gradient(r, xc)
    q = np.sqrt(1 + rp ** 2)
    m = np.concatenate([[0.0], np.cumsum(0.5 * (q[1:] + q[:-1]) * np.diff(xc))])
    t = np.array([ch.wall(x) for x in x_m]) * 1e3 + LINER_MARGIN       # 0.805 nominal so that voxel discretisation cannot take the measured liner under 0.8 (measured with walls.gaps)
    h = np.array([ch.height(x) for x in x_m]) * 1e3
    hx = np.array([ch.helix(x) if ch.helix else 0.0 for x in x_m])      # channel angle at the liner face along the axis (helix_points, else constant)
    w = np.array([ch.width(x) * math.cos(h_) for x, h_ in zip(x_m, hx)]) * 1e3          # normal width, the roof gable keeps it as the mean
    fac = [ch.roof_facets(x) for x in x_m]
    g1 = np.array([f[0] for f in fac]); g2 = np.array([f[1] for f in fac]); fap = np.array([f[2] for f in fac])
    rl = r + t / q                                        # liner coolant face radius (normal offset t, radial part)
    Phi = np.concatenate([[0.0], np.cumsum(0.5 * (np.tan(hx[1:]) / rl[1:] + np.tan(hx[:-1]) / rl[:-1]) * np.diff(m))])
    clo = cfg.structures.closeout_thickness * 1e3
    T = t + h + clo
    ext = np.arange(1, 41) * dz * 5                       # the offset surface stops short of the end planes: continue the contour straight
    xe = np.concatenate([xc, xc[-1] + ext]); re_ = np.concatenate([r, r[-1] + rp[-1] * ext])
    rpe = np.gradient(re_, xe); qe = np.sqrt(1 + rpe ** 2)
    Te = np.concatenate([T, np.full(len(ext), T[-1])])
    ro = _envelope(xc, xe + Te * (-rpe / qe), re_ + Te / qe)
    w_end = (float(k.split_outside[0]) * float(con.r_t) * 1e3 - x0, float(k.split_outside[1]) * float(con.r_t) * 1e3 - x0) if k.split_outside else (None, None)

    def split_at(x_c, side):
        """Split station at x_c with the branches on `side` (-1 toward the injector, +1 toward the exit); None when it is off the engine."""
        if x_c is None or not 0.0 < x_c < L:
            return None
        x = (x_c + x0) * 1e-3
        sec = ch.section(x + side * 1e-6, float(con.radius(x)))
        sh = shape_split(sec[0] * 1e3, (sec[0] + sec[4]) * 1e3)
        return dict(sh, x_c=x_c, m0=float(np.interp(x_c, xc, m)))
    split, split_exit = split_at(w_end[0], -1), split_at(w_end[1], 1)
    branches = np.array([ch.branches(x) for x in x_m])
    return dict(dz=dz, L=L, x_injector_mm=x0, x_throat_c=-x0, r_t=float(con.r_t) * 1e3, z=xc, r=r, m=m, t=t, h=h, w=w, t1=np.tan(g1), t2=np.tan(g2), fap=fap,
                rl=rl, Phi=Phi, tb=np.tan(hx), ro=ro, clo=clo, helix_deg=float(k.helix_deg), n9=int(k.n_channels), fillet=(k.corner_fillet or 0.0) * 1e3,
                split=split, split_exit=split_exit, lean=k.roof_shape == "parallelogram", branches=branches, ch=ch, con=con, k=k)


def _ring_polygon(rl_fn, z_ref, za, H, u1, U, T=T_DEG):
    """Ring cavity in (r, z): flat floor to u = u1 from its inner face, flank rising outward at T, roof descending outward at T from the
    inner face at the top, vertical outer side at U. u from rl_fn(z_ref), the inner face: the liner's coolant face, or the closeout's outer surface for a ring
    outside the jacket. Clipped by the true inner face."""
    from shapely.geometry import Polygon
    tn = math.tan(math.radians(T))
    r0 = rl_fn(z_ref)
    zb = za + H
    # polygon in (r, z): start at the liner at the floor, go out along the floor, up the flank, the outer side, down the roof to the apex
    ust = (zb - za + u1 * tn) / (2 * tn)       # roof/flank intersection
    U = min(U, ust)
    pts = [(r0 - 3.0, za), (r0 + u1, za), (r0 + U, za + (U - u1) * tn) if U > u1 else (r0 + u1, za),
           (r0 + U, zb - U * tn), (r0, zb), (r0 - 3.0, zb)]
    poly = Polygon(pts)
    zz = np.linspace(za - 2, zb + 2, 200)
    liner = Polygon([(0.0, zz[0])] + list(zip(np.asarray(rl_fn(zz)).tolist(), zz.tolist())) + [(0.0, zz[-1])])
    return poly.difference(liner)


def _with_skirt(shell, tab, p, zsup=None):
    """Adds a 45 deg skirt under the lowest outer point of the shell so the ledge between the shell and the jacket wall prints without a flat underside.
    The skirt runs from the outermost-lowest point (support point in the direction (1, -1)) down and inward until it is inside the jacket's outer wall,
    or down to zsup (the flange top) if that comes first."""
    from shapely.geometry import Polygon
    if hasattr(shell, "geoms"):
        shell = max(shell.geoms, key=lambda g: g.area)
    co = np.array(shell.exterior.coords)
    q = co[int(np.argmax(co[:, 0] - co[:, 1]))]
    ro = lambda z: float(np.interp(z, tab["z"], tab["ro"]))
    t = 0.0
    while t < 40.0:
        zt = q[1] - t
        if (zsup is not None and zt <= zsup) or q[0] - t <= ro(zt) - 0.5:
            break
        t += 0.05
    ez = q[1] - t if zsup is None else max(q[1] - t, zsup)
    er = q[0] - (q[1] - ez)
    zlow = ez if zsup is None else ez - 0.5          # sit 0.5 mm into the flange
    wedge = Polygon([tuple(q), (er, ez), (er - 0.5, zlow), (er - 0.5, q[1])])
    return shell.union(wedge.buffer(0))


def ring(tab, z_lo, z_hi, area_req, p, side):
    """Cavity polygon of a ring at the end of the channels. `side` 'head' (injector end, floor at z_lo) or 'exit' (top, roof at z_hi).
    ring_style 'liner' opens the cavity on the liner, which removes the ribs there; 'outer' keeps it outside the closeout.
    Returns dict(cavity, shell, area, H, U, za, zb) with polygons as (r, z) vertex lists, z_c coordinates."""
    from shapely.geometry import box
    outer = p["ring_style"] == "outer"
    face = tab["ro"] if outer else tab["rl"]
    rl_fn = lambda z: np.interp(z, tab["z"], face)      # takes one height or all of them at once
    u1 = 2.0 * p["ring_k"] if outer else float(np.interp(0.5 * (z_lo + z_hi), tab["z"], tab["h"]))
    k = p["ring_k"]
    best = None
    for H in np.arange(6.0, 40.0, 0.2):
        za = z_lo if side == "head" else z_hi - H
        if outer and side == "exit":      # the roof leaves the closeout at z_hi, on the same cone as the slot ceilings
            for _ in range(50):
                za = z_hi - H + (rl_fn(z_hi) - rl_fn(za + 0.5 * H)) * math.tan(math.radians(T_DEG))
        zref = za + 0.5 * H
        for U in np.arange(u1 + 1.0, p["ring_u_max"] + 1e-9, 0.25):
            raw = _ring_polygon(rl_fn, zref, za, H, u1, U)
            if raw.is_empty:
                continue
            cav = raw.buffer(-k).buffer(k)
            # the fillet on the roof apex would leave a flat ceiling: keep the apex sharp (a pointed roof prints without a bridge)
            # (its height is where the roof meets the liner, below za + H where the nozzle flares)
            top = raw.bounds[3]
            apex = raw.intersection(box(-1e3, top - 3.0, 1e3, top + 1.0))
            cav = cav.union(apex)
            if outer and side == "head":      # the slots open at the foot of the closeout, so the floor runs square up to it
                cav = cav.union(raw.intersection(box(-1e3, za, rl_fn(za) + k, za + k)))
            if cav.area >= area_req:
                best = (H, U, za, cav)
                break
        if best:
            break
    if best is None:
        raise RingTooSmall("no ring cavity reaches the required area inside the radial limit")
    H, U, za, cav = best
    shell = cav.buffer(p["ring_wall"], quad_segs=12)
    shell = _with_skirt(shell, tab, p, zsup=0.0 if side == "head" else None)
    xy = lambda g: [list(map(float, c)) for c in g.exterior.coords][:-1]
    return dict(cavity=xy(max(cav.geoms, key=lambda g: g.area) if hasattr(cav, "geoms") else cav), shell=xy(max(shell.geoms, key=lambda g: g.area) if hasattr(shell, "geoms") else shell),
                area=float(cav.area), H=float(H), U=float(U), za=float(za), zb=float(za + H), area_req=float(area_req))


def slots(tab, p):
    """The channel ends and slots of the outer rings (z_c, mm). Each channel runs from ring_past below the injector face to ring_cap below the exit plane. Its last
    stretch opens through the closeout into the ring over a slot height that passes ring_slot_factor times the channel's flow area. Every ceiling is a cone falling
    outward at T_DEG, given by a point (r, z) on it, so the ends print without support."""
    tn = math.tan(math.radians(T_DEG))
    f = lambda k, z: float(np.interp(z, tab["z"], tab[k]))
    L = tab["L"]

    def height(z):      # the slot crosses the closeout with the channel's normal width, over H / cos(beta) of its length
        tb = f("tb", z) * f("ro", z) / f("rl", z)
        return p["ring_slot_factor"] * f("h", z) / math.sqrt(1.0 + tb * tb)
    tip = 0.2                                                                  # mm the pointed end of each channel is cut back: a flat about 0.2 mm wide, narrow enough to bridge
    ze = L - p["ring_cap"] + tip
    exit_top = (f("rl", ze), ze)                                               # on the liner face; the cavity roof is the same cone, further out
    zo = ze
    for _ in range(50):                                                        # where that cone leaves the closeout
        zo = exit_top[1] - (f("ro", zo) - exit_top[0]) * tn
    hs, he = height(0.0), height(zo)
    return dict(past=p["ring_past"], tan=tn, clear=0.1, exit_r=exit_top[0], exit_z=exit_top[1], exit_top=L - p["ring_cap"], exit_apex=zo, exit_floor=zo - he,
                head_floor=p["ring_floor"], head_r=f("ro", 0.0), head_z=p["ring_floor"] + hs, h_head=hs, h_exit=he)


def _cyl(a, b, r, r1=None, **kw):
    d = dict(kind="cone" if r1 is not None else "cyl", a=[round(float(v), 4) for v in a], b=[round(float(v), 4) for v in b], r=round(float(r), 4))
    if r1 is not None:
        d["r1"] = round(float(r1), 4)
    d.update(kw)
    return d


def _centroid(poly_xy):
    from shapely.geometry import Polygon
    pg = Polygon(poly_xy)
    return pg.centroid.x, pg.centroid.y


def head_ports(ring_, zc0, p, r_clear=0.0):
    """Outlet of the head ring: one vertical bore of the ring's flow area from the ring down through the flange to its plate-side face. The bore stays outside r_clear."""
    rc, zc = _centroid(ring_["cavity"])
    rp = math.sqrt(ring_["area"] / math.pi)
    rc = max(rc, r_clear + rp)
    th = math.radians(p["outlet_deg"])
    x, y = rc * math.cos(th), rc * math.sin(th)
    zm = zc0 + zc
    tn = math.tan(math.radians(p["port_cap_deg"]))                    # the bore ends in a cone so that its end prints (a flat end is a horizontal roof where it leaves the cavity)
    ws = p["ring_wall"] / math.sin(math.radians(p["port_cap_deg"]))   # solid cone offset by ring_wall along its normal
    voids = [_cyl((x, y, -1.0), (x, y, zm), rp), _cyl((x, y, zm), (x, y, zm + rp * tn), rp, r1=0.05)]
    solids = [_cyl((x, y, 0.0), (x, y, zm), rp + ws), _cyl((x, y, zm), (x, y, zm + (rp + ws) * tn), rp + ws, r1=0.05)]
    return dict(voids=voids, solids=solids, port=dict(r=rp, d=2 * rp, centre_r=rc, angle_deg=p["outlet_deg"], z_mid=zm, plug=[round(x, 4), round(y, 4), 3.0], axis=[0.0, 0.0, 1.0], kind="vertical bore through the flange, exits on the plate-side face"))


def tapping(p, spec, over):
    """Sizes of a tapped port, mm, as `inlet_*` settings: those of `spec`, the chosen fitting or the plain port. A size set by hand (`over`) wins."""
    t = _fittings.port(spec.size, spec.thread)
    return {k: t[v] for k, v in (("inlet_tap_d", "tap_d"), ("inlet_tap_depth", "depth"), ("inlet_boss_R", "boss_R")) if k not in over}


def exit_ports(ring_, tab, zc0, p, fitting=None):
    """Inlet of the exit ring: a straight bore from the ring along its tangent, backwards and rising at port_beta, with a tapped boss on a 46 deg underside cut.
    With a fitting chosen the boss is long enough for its thread below a face machined square, and stands clear for a spanner."""
    rc, zc = _centroid(ring_["cavity"])
    rt = math.sqrt(ring_["area"] / math.pi)
    if p["ring_style"] == "outer":      # the bore must not cut the closeout
        rc = max(rc, float(np.interp(zc + rt, tab["z"], tab["ro"])) + rt)
    th = math.radians(p["inlet_deg"])
    beta = math.radians(p["port_beta"])
    that = np.array([-math.sin(th), math.cos(th), 0.0])
    P0 = np.array([rc * math.cos(th), rc * math.sin(th), zc0 + zc])
    d = -that * math.cos(beta) + np.array([0, 0, math.sin(beta)])
    rtap, rbore, depth = p["inlet_tap_d"] / 2, p["inlet_bore_d"] / 2, p["inlet_tap_depth"]
    rbore = min(rbore, rtap - 0.5)
    L = tab["L"]
    Rb = p["inlet_boss_R"]
    if beta < 0 and p["ring_style"] == "outer":
        Rb = max(Rb, rt * math.hypot(1.0, math.tan(beta)) + p["ring_wall"])      # it closes the end of the flow bore, whatever the thread
    clear = max(rtap, Rb - 2.0)
    sweep = _outlet.spanner_radius(fitting)
    across = np.array([np.cross(d, [0.0, 0.0, 1.0]) / math.cos(beta), np.zeros(3)])
    across[1] = np.cross(d, across[0])
    turn = np.linspace(0.0, 2.0 * math.pi, 48, endpoint=False)
    circle = sweep * np.stack([np.cos(turn), np.sin(turn)], 1) @ across
    out = tab["ro"].copy()
    for u, v in ring_["shell"]:
        out[np.abs(tab["z"] - v) < 0.5] = np.maximum(out[np.abs(tab["z"] - v) < 0.5], u)

    def spanner(s):      # the circle a spanner sweeps on the fitting, along its length, stays off the wall and the ring
        q = (P0 + d * (s + depth) + circle)[:, None] + d * np.linspace(0.0, 40.0, 41)[:, None]
        z = q[..., 2] - zc0
        return bool(np.all((np.hypot(q[..., 0], q[..., 1]) > np.interp(z, tab["z"], out) + p.get("raised", 0.0) + _outlet.SPANNER_GAP) | (z > L)))
    sTap = None
    for s in np.arange(10.0, 140.0, 0.5):
        ok = True
        for s2 in np.arange(s, s + depth + 0.1, 0.5):
            q = P0 + d * s2
            zq = q[2] - zc0
            if zq > L + rtap:
                continue
            if math.hypot(q[0], q[1]) - clear < float(np.interp(min(max(zq, 0.0), L), tab["z"], tab["ro"])) + p["tap_clear"]:
                ok = False
                break
        if ok and (not fitting or spanner(max(s, 20.0))):
            sTap = float(s)
            break
    if sTap is None:
        raise ValueError("the inlet tap cannot clear the nozzle wall")
    sTap = max(sTap, 20.0)
    # the printed end is cut at 50 deg (below), so the face machined square lies this much further in than its lower rim
    sLs = sTap + depth + (2.0 * Rb * math.tan(max(abs(beta) - math.radians(40.0), 0.0)) if fitting and beta < 0 else 0.0)
    e_h = np.array([-that[0] * 1.0, -that[1] * 1.0, 0.0])
    thp = math.radians(46.0)
    n_into = e_h * math.sin(thp) + np.array([0, 0, math.cos(thp)])
    A = lambda s_: P0 + d * s_
    if beta >= 0:
        voids = [_cyl(A(-2.0), A(sTap - 18.0), rt), _cyl(A(sTap - 18.0), A(sTap - 10.0), rt, r1=rbore), _cyl(A(sTap - 10.0), A(sTap), rbore),
                 _cyl(A(sTap), A(sLs + 1.0), rtap)]
    else:
        # a descending boss opens downward, so a bore that widens toward the opening has a ceiling flatter than 45 deg once it widens by more than 5 deg:
        # only the flow bore at the ring-port diameter is printed; the 12 mm bore and the tap are drilled after printing
        voids = [_cyl(A(-2.0), A(sLs + 2.0), rt)]
    soft = {}
    if beta >= 0:
        # rising boss: the flat end cap is 40 deg from horizontal (normal -d, d rises beta): cut it with a plane at 55 deg so no downward face is under 45 deg
        tcap = math.radians(55.0)
        n_cap = -that * math.sin(tcap) + np.array([0, 0, math.cos(tcap)])
        solids = [_cyl(A(-3.0), A(sLs), Rb, clip_n=[round(float(v), 5) for v in n_into], clip_p=[round(float(v), 4) for v in P0],
                       clip2_n=[round(float(v), 5) for v in n_cap], clip2_p=[round(float(v), 4) for v in P0])]
    else:
        # descending boss: its underside is beta deg from horizontal and the end cap faces up, so no cut is needed
        cap = math.radians(50.0)      # the end face is 40 deg from horizontal when square to the axis: cut it at 50 deg; the spot face is machined square afterwards
        n_far = that * math.sin(cap) + np.array([0, 0, math.cos(cap)])
        r_up = -that * math.sin(abs(beta)) + np.array([0, 0, math.cos(abs(beta))])       # across the boss, up, in the vertical plane of the axis
        top_edge = A(sLs) - r_up * Rb                                                     # the plane passes through the lower rim: it is steeper than the square end, so it removes the whole square face above it
        solids = [_cyl(A(0.0), A(sLs), Rb, clip_n=[round(float(v), 5) for v in n_far], clip_p=[round(float(v), 4) for v in top_edge])]
        solids[0]["chamfer"] = 0.5      # the spot face inside the rim is machined afterwards
        if p["ring_style"] == "outer":
            # the bore lies further out than the ring, so its upper end would open to the outside: end it on a vertical wall in a hood of the ring's thickness
            back, wall = [round(float(-v), 5) for v in that], p["ring_wall"]
            voids = [_cyl(A(-3.0 * rt), A(sLs + 2.0), rt, clip_n=back, clip_p=[round(float(v), 4) for v in P0])]
            small = rtap - 0.5
            if rt > small:      # a small fitting: the bore narrows before the thread, or there is no metal left to tap
                voids = [_cyl(A(-3.0 * rt), A(sTap - 2.0 * (rt - small)), rt, clip_n=back, clip_p=voids[0]["clip_p"]),
                         _cyl(A(sTap - 2.0 * (rt - small) - 0.01), A(sTap), rt, r1=small), _cyl(A(sTap - 0.05), A(sLs + 2.0), small)]
            # a domed end: a flat one stands proud of the ring as a disc and a thin hood. On a small engine the dome is cut off at the exit plane, never into the bore's wall
            end = [float(P0[0]), float(P0[1]), float(max(zc0 + tab["L"], P0[2] + rt + wall))]
            solids.append(dict(kind="ball", a=[round(float(v), 4) for v in P0], b=[round(float(v), 4) for v in P0], r=Rb, clip_n=[0.0, 0.0, -1.0], clip_p=[round(v, 4) for v in end]))
        soft = dict(soft_axis=[round(float(v), 4) for v in (*A(0.0), *A(sLs), zc0 + tab["L"])])      # no blend at the clipped top: two faces in one plane would swell
    pts = [A(0.0), A(sLs)]
    bb = [float(min(q[0] for q in pts) - Rb), float(min(q[1] for q in pts) - Rb), float(min(q[2] for q in pts) - Rb),
          float(max(q[0] for q in pts) + Rb), float(max(q[1] for q in pts) + Rb), float(max(q[2] for q in pts) + Rb)]
    return dict(voids=voids, solids=solids, bbox=bb, **soft, port=dict(r=rt, d=2 * rt, tap_s=sTap, tip_z=float(A(sLs)[2]), tip_z_over_exit=float(A(sLs)[2] - zc0 - L + Rb * math.cos(beta)),
                                                                dir=[round(float(v), 4) for v in d], plug=[round(float(v), 4) for v in A(0.8 * sTap)], axis=[round(float(v), 6) for v in d], angle_deg=p["inlet_deg"], beta_deg=p["port_beta"], boss_R=Rb,
                                                                face=[round(float(v), 4) for v in A(sTap + depth)], sweep_r=round(sweep, 4)))


def build_params(cfg, **over):
    """The whole parameter set for one config (config path or EngineConfig)."""
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.wall_limit import design_limits
    cfgo, src = load_config(cfg)
    why = unsupported(cfgo)
    if why:
        raise CadInputError("this engine cannot be drawn: " + "; ".join(why))
    p = dict(DEFAULTS, **over)
    for key, value in (("flange_t", cfgo.body and cfgo.body.flange_t and 1e3 * cfgo.body.flange_t), ("bolt_n", cfgo.body and cfgo.body.bolts)):
        if value and key not in over:
            p[key] = value
            if key == "bolt_n" and "bolt_phase" not in over:
                p["bolt_phase"] = 180.0 / value      # the outlet at 0 deg stands between two bolts
    res = analyze(cfgo, run_regen=False)
    tab = wall_tables(cfgo, res)
    flT = p["flange_t"]
    L = tab["L"]
    n9 = tab["n9"]
    flow_area = lambda i: float(tab["branches"][i]) * n9 * float(tab["w"][i]) * float(tab["h"][i])      # all channels at that end, normal to the flow
    if p["angle_rule"] not in ("at_depth", "gas_wall"):
        raise CadInputError(f"angle_rule '{p['angle_rule']}': at_depth or gas_wall")
    if p["ring_style"] not in ("outer", "liner"):
        raise CadInputError(f"ring_style '{p['ring_style']}': outer or liner")
    outer = p["ring_style"] == "outer"
    sl = slots(tab, p) if outer else None
    z_head = p["ring_floor"] if outer else p["ring_gap_head"]
    z_exit = sl["exit_apex"] if outer else L - p["ring_gap"]
    head = ring(tab, z_head, z_head + 24, p["ring_area_factor"] * flow_area(0), p, "head")
    exitr = ring(tab, z_exit - 20, z_exit, p["ring_area_factor"] * flow_area(-1), p, "exit")
    if outer:
        for g, hs, name in ((head, sl["h_head"], "head"), (exitr, sl["h_exit"], "exit")):
            if g["H"] < hs:
                raise CadInputError(f"the {name} ring cavity is {g['H']:.1f} mm tall and the channel slots need {hs:.1f} mm")
    coll, manifold = cfgo.collector, None
    fits, co = cfgo.fittings, cfgo.cooling[0].direction == "co"
    chosen = dict(head_ring=fits and (fits.inlet if co else fits.outlet), exit_ring=fits and (fits.outlet if co else fits.inlet))
    k = cfgo.cooling[0]
    mdot = k.mdot if k.mdot is not None else (res.mdot_ox if k.coolant == "LOX" else res.mdot_fuel) * k.flow_fraction
    plain = SimpleNamespace(size=_fittings.plain_size(mdot / _outlet.density(k)), thread="BSPP", file=None)
    sized = {n: f or plain for n, f in chosen.items()}
    p["raised"] = 1e3 * (cfgo.isogrid.skin + cfgo.isogrid.rib_h) if cfgo.isogrid else 0.0      # the ports stand clear of the rib pattern too
    if coll and coll.route == "manifold":
        if not outer:
            raise CadInputError("the built-in manifold is drawn with ring_style outer only")
        try:
            head, manifold = _outlet.manifold(coll, tab, p, flow_area(0), n9)
        except ValueError as e:
            raise CadInputError(str(e)) from None
        if head["zb"] < sl["head_z"]:
            raise CadInputError(f"the manifold ring is {head['H']:.1f} mm tall between its passages and the channel slots need {sl['head_z'] - head['za']:.1f} mm")
    elif outer:
        voids, solids, port = _outlet.port(head, tab, dict(p, **tapping(p, sized["head_ring"], over)), sized["head_ring"])
        head.update(voids=voids, solids=solids, port=port)
        if len(solids) > 2:      # no blend in the corner under the web: filled, it is a ceiling. The blend at the foot of the boss stays
            head["soft_axis"] = [*solids[2]["a"], *solids[2]["b"], 1e3, flT + 2.0]
    else:
        head.update(head_ports(head, flT, p, 0.0))
    exitr.update(exit_ports(exitr, tab, flT, dict(p, **tapping(p, sized["exit_ring"], over)), chosen["exit_ring"]))
    rm_e = max(v[0] for v in exitr["shell"]) + 0.5
    ze = [flT + v[1] for v in exitr["shell"]]
    b_ = exitr["bbox"]
    exitr["bbox"] = [min(b_[0], -rm_e), min(b_[1], -rm_e), min(b_[2], min(ze) - 1.0), max(b_[3], rm_e), max(b_[4], rm_e), max(b_[5], max(ze) + 1.0)]
    rmax_head = max(v[0] for v in head["shell"])
    if manifold:
        rmax_head = manifold["r_in"] + manifold["side"] + p["ring_wall"]
    else:
        reach = rmax_head
        if outer:      # the flange keeps the size a bore through it would need, and reaches past the outlet's boss, which stands on it between two bolts
            old = head_ports(head, flT, p, float(np.interp(head["zb"], tab["z"], tab["ro"])))
            boss = head["port"]["centre_r"] + head["solids"][0]["r"]
            rmax_head = max(rmax_head, old["port"]["centre_r"] + old["solids"][0]["r"])
            reach = max(rmax_head, boss)
        top = max(flT + max(v[1] for v in head["shell"]), head["port"].get("z_face", 0.0)) + 1.0
        head["bbox"] = [-reach - 0.5, -reach - 0.5, -1.0, reach + 0.5, reach + 0.5, top]
    pcd = rmax_head + p["bolt_d"] / 2 + 2.0
    R_f = pcd + 1.5 * p["bolt_d"]      # NASA-STD-5020 (2012) page 20: hole centre to edge at least 1.5 bolt diameters. The hole is taken for the bolt, the safe side
    rb = float(tab["r"][0]) + 0.1
    rin = float(tab["r"][0]) - 0.3
    pas_r = rb + p["pas_out"]
    pas = []
    for ang, dd in [] if outer else [(p["pas_ig_deg"], p["pas_ig_d"])] + [(a, p["pas_pt_d"]) for a in p["pas_pt_deg"]]:
        c, sn_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        pas.append(_cyl((pas_r * c, pas_r * sn_, -1.0), (rin * c, rin * sn_, flT + p["pas_z_in"]), dd / 2))
    flange = dict(t=flT, R=R_f, pcd=pcd, bolt_d=p["bolt_d"], n=p["bolt_n"], phase=p["bolt_phase"], bore_clear=0.1,
                  voids=([] if outer else [head["voids"][0]]) + pas, solids=[], passages=dict(r=pas_r, ig_deg=p["pas_ig_deg"], pt_deg=list(p["pas_pt_deg"]), ig_d=p["pas_ig_d"], pt_d=p["pas_pt_d"]))
    if outer and not manifold:      # a round lobe of the flange under the outlet's boss, which stands past the rim. It is wider by the blend, which needs a floor to run out on
        axis = head["solids"][0]
        flange["solids"] = [_cyl((axis["a"][0], axis["a"][1], 0.0), (axis["a"][0], axis["a"][1], flT), axis["r"] + p["joint_blend"])]
        reach = max(R_f, boss + p["joint_blend"]) + 1.0
        flange["bbox"] = [-reach, -reach, -0.5, reach, reach, flT + 0.5]
        head["port"]["dp_bar"] = round(_outlet.passage_dp(head, k, mdot), 3)
    for ring_, part in (("head_ring", head), ("exit_ring", exitr)):
        q, f = part["port"], chosen[ring_]
        if "face" not in q:      # not a tapped port: the built-in manifold, or the plain bore of ring_style liner
            continue
        g = sized[ring_]
        t, thread = dict(p, **tapping(p, g, over)), _fittings.port(g.size, g.thread)
        q.update(tap_d=t["inlet_tap_d"], depth=t["inlet_tap_depth"], boss_R=part["solids"][0]["r"], size=g.size, pitch=thread["pitch"], major=thread["major"], sweep_r=round(_outlet.spanner_radius(g), 4))
        if f:
            speed = mdot / (_outlet.density(k) * math.pi / 4 * (1e-3 * _fittings.bore(f.size)) ** 2)
            q["fitting"] = dict(port="inlet" if (ring_ == "exit_ring") != co else "outlet", size=f.size, thread=f.thread, file=f.file, flip=f.flip,
                                speed=round(speed, 1), head_bar=round(0.5e-5 * _outlet.density(k) * speed ** 2, 2))
    plate = dict(R=R_f, t=flT, bore_r=rb, pcd=pcd, hole_d=p["bolt_d"], n=p["bolt_n"], phase=p["bolt_phase"])
    parts = dict(head_ring=head, exit_ring=exitr, plate=plate)
    inj, inj_note = None, None
    if cfgo.injector is None and cfgo.orifice_injector is None:
        inj_note = "the config has no injector block"
    else:
        from bsep_sim.injector import design as _design
        try:
            d_ = _injector.drawing(_design.size(res)["geometry"])      # a plate that cannot take the manifold's fuel is not drawn without its holes
            inj = _injector.feed(d_, dict(manifold, bolt_in=pcd - p["bolt_d"] / 2)) if manifold else d_
        except ValueError as e:      # the jacket, rings and flange do not depend on the elements: only the plates are refused, with this reason
            inj_note = str(e)
    fin = cfgo.gas_side.roughness if cfgo.gas_side else None
    roof = (design_limits(cfgo).get("roof_min") or {}).get("min")      # the design's print limit, from horizontal. Absent from the result where it is the usual one
    z_fin = [0.0, float(fin.finished_to) * 1e3 + tab["x_throat_c"]] if getattr(fin, "finished_from", None) == "injector" and getattr(fin, "finished_to", None) is not None else None
    arrs = {k_: np.round(tab[k_], 5).tolist() for k_ in ("z", "r", "m", "t", "h", "w", "t1", "t2", "fap", "rl", "Phi", "tb")}
    out = dict(
        version=VERSION, config=src, name=cfgo.name, units="mm", frame=dict(zc0=flT, lefthand=True, beta_mode="screw", phase_deg=p["phase_deg"]),
        limits=dict(height=p["height_limit"], overhang_deg=p["overhang_limit"], min_wall=p["min_wall"], min_channel=p["min_channel"], **({} if roof in (None, USUAL_ROOF) else dict(print_deg=float(roof)))),
        wall=dict(dz=DZ, L=L, x_throat_c=tab["x_throat_c"], r_t=tab["r_t"], n9=n9, helix_deg=tab["helix_deg"], clo=tab["clo"], fillet=tab["fillet"], **arrs,
                  ro=np.round(tab["ro"], 5).tolist(), split=tab["split"], split_exit=tab["split_exit"], ends=sl, lean=tab["lean"], branches=[int(tab["branches"][0]), int(tab["branches"][-1])],
                  angle_rule=p["angle_rule"]),
        finish=dict(z_c=z_fin, stock=p["stock"], skin=p["finish_skin"]),
        flange=flange,
        parts=parts, injector=inj, injector_note=inj_note, defaults=p,
    )
    if manifold:
        out["manifold"] = manifold
    if cfgo.body and (cfgo.body.ribs or cfgo.body.scallop or cfgo.body.ring_ribs is not None):      # only then, so that the hash of a build without them does not move
        out["body"] = cfgo.body.model_dump()
    if cfgo.isogrid:
        out["isogrid"] = cfgo.isogrid.model_dump()
    if cfgo.mount:
        out["mount"] = cfgo.mount.model_dump()
    if cfgo.engraving and any(m.on for m in cfgo.engraving.marks):
        out["engraving"] = cfgo.engraving.model_dump()
        if any(m.art == "plate" for m in cfgo.engraving.marks):
            out["engraving"]["data"] = plate_rows(cfgo)
    return out


def params_json(cfg, **over):
    d = build_params(cfg, **over)
    return d


def write(cfg, path, **over):
    d = build_params(cfg, **over)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
    return d, hashlib.sha256(path.read_bytes()).hexdigest()[:12]


if __name__ == "__main__":
    d, h = write(sys.argv[1] if len(sys.argv) > 1 else "configs/demo_3kN_40bar.yaml", sys.argv[2] if len(sys.argv) > 2 else "/tmp/p.json")
    print(h, {k: v for k, v in d["wall"].items() if not isinstance(v, list)})
    print({k: {kk: vv for kk, vv in v.items() if kk not in ("cavity", "shell")} for k, v in d["parts"].items()})
