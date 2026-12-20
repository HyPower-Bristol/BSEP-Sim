"""Axial scan of the coolant body (full fluid mesh) against the nominal contour: channel count per z, minimum liner and closeout,
inlet-fitting clearance to the nozzle wall, ring cavity area / outer wall / liner measured on axial sections of the chamber mesh.

  ~/.venvs/ahtr-cad/bin/python cad/e5_picogk/scan_checks.py OPT [--json OUT.json]

Liner = distance from a fluid vertex to the nominal hot wall r_hot(z) (normal distance ~ radial x cos(slope)); closeout = nominal outer
wall r_top(z) + closeout minus the vertex radius. Fitting clearance = smallest radial distance from the tap bore wall to the nominal outer wall.
"""
import argparse
import functools
import json
import math
from pathlib import Path

from shapely.geometry import MultiPoint, Polygon

import numpy as np
import trimesh

import checks as CK

HERE = Path(__file__).resolve().parent
LINER_MIN, SHELL_MIN, TOL = 0.80, 1.00, 0.005


@functools.lru_cache(maxsize=2)
def load_chamber(path):
    V, F = CK.load_stl(path)
    V, F, _ = CK.repair(V, F, verbose=False)         # the raw voxel mesh has a few non-manifold edges that break section loops
    return V, F


def ring_sections(P, chamber_stl, step=20):
    """Axial section planes through the axis every `step` degrees: ring cavity area (ring plus the channel entries that open into it),
    minimum wall from the cavity to the outer surface and to the bore. Azimuths within 30 degrees of the inlet tube (inlet ring) or of
    the outlet tube (head ring) are listed but left out of the minima, because the tube joins the ring there."""
    sw = P["swept"]; pr = P["profile"]; dz = pr["dz"]
    zr = np.arange(len(pr["r_hot"])) * dz
    V, F = load_chamber(str(chamber_stl))
    m = trimesh.Trimesh(V.astype(np.float64), F, process=False)
    res = {}
    for name, zlo, zhi, az0 in (("inlet", -1.0, sw["inlet"]["z0"] + sw["inlet"]["H"] + 2.0, sw["in_ang"]), ("head", sw["head"]["z0"] - 2.0, P["length"] + 5.0, sw["exit_ang"])):
        rows = []
        for ang in range(0, 360, step):
            t = math.radians(ang); d = np.array([math.cos(t), math.sin(t), 0.0])
            sec = m.section(plane_origin=[0, 0, 0], plane_normal=[-math.sin(t), math.cos(t), 0])
            if sec is None:
                continue
            polys = []
            for q in sec.discrete:
                q = np.asarray(q)
                if len(q) < 4 or (q @ d).mean() < 0:
                    continue
                polys.append(Polygon(np.c_[q @ d, q[:, 2]]).buffer(0))
            if not polys:
                continue
            wall = max(polys, key=lambda p: p.area)
            cav = [c for c in polys if c is not wall and zlo < c.centroid.y < zhi and c.area > 8]
            if not cav:
                continue
            cv = max(cav, key=lambda c: c.area)
            xy = np.asarray(wall.exterior.coords)
            bore = np.abs(xy[:, 0] - np.interp(np.clip(xy[:, 1], 0, P["length"]), zr, pr["r_hot"])) < 0.12
            band = (xy[:, 1] > zlo - 3) & (xy[:, 1] < zhi + 3)
            near_tube = abs((ang - az0 + 180) % 360 - 180) <= 30
            rows.append(dict(az=ang, area=round(cv.area, 1), outer_wall=round(float(MultiPoint(xy[~bore & band]).distance(cv)), 2),
                             liner=round(float(MultiPoint(xy[bore & band]).distance(cv)), 2), near_tube=bool(near_tube)))
        keep = [r for r in rows if not r["near_tube"]]
        res[name] = dict(area_min=min(r["area"] for r in keep), area_max=max(r["area"] for r in keep),
                         outer_wall_min=min(r["outer_wall"] for r in keep), liner_min=min(r["liner"] for r in keep),
                         design_area=sw[name]["area"], rule_1p05=round(1.05 * max(P["n_channels"] * P["channel"]["width_normal"] * P["channel"]["h_max"], 6.4 ** 2), 1),
                         sections=rows)
    return res


def liner_scan(P, chamber_stl_mesh, step=20):
    """Wall thickness between the hot wall and every coolant cavity over the whole length, normal to the surface: axial section planes every
    `step` degrees (offset half a step), Euclidean distance from the bore points of the section to each cavity polygon (ring cavities and channel cuts alike).
    Section loops that carry bore points are wall pieces (the plane may fragment the wall near a tube); all others are cavities or tap/pilot holes."""
    pr = P["profile"]; zr = np.arange(len(pr["r_hot"])) * pr["dz"]
    out = []
    for ang in range(step // 2, 360, step):
        t = math.radians(ang); d = np.array([math.cos(t), math.sin(t), 0.0])
        sec = chamber_stl_mesh.section(plane_origin=[0, 0, 0], plane_normal=[-math.sin(t), math.cos(t), 0])
        if sec is None:
            continue
        loops = []
        for q in sec.discrete:
            q = np.asarray(q)
            if len(q) < 4:
                continue
            loops.append((np.c_[q @ d, q[:, 2]], Polygon(np.c_[q @ d, q[:, 2]]).buffer(0)))
        bp_all = []; cav = []
        for xy, pg in loops:
            bore = (np.abs(xy[:, 0] - np.interp(np.clip(xy[:, 1], 0, P["length"]), zr, pr["r_hot"])) < 0.12) & (xy[:, 0] > 0)
            sel = bore & (xy[:, 1] > 1.0) & (xy[:, 1] < P["length"] - 1.0)
            if sel.sum() > 20:
                bp_all.append(xy[sel])
            elif pg.centroid.x > 0:
                cav.append(pg)
        if not bp_all:
            raise SystemExit(f"liner scan: no bore points at azimuth {ang}")
        mp = MultiPoint(np.vstack(bp_all))
        for c in cav:
            if c.area < 0.5 or not (1.0 < c.centroid.y < P["length"] - 1.0):
                continue
            if c.centroid.x > np.interp(c.centroid.y, zr, pr["r_top"]) + 1.5 and c.area < 30:      # TC pilot / tap sections sit above the closeout
                continue
            out.append((float(mp.distance(c)), ang, float(c.centroid.y)))
    bad = [o for o in out if not math.isfinite(o[0])]
    if bad:
        raise SystemExit(f"liner scan produced {len(bad)} non-finite distances (first at az {bad[0][1]}, z {bad[0][2]:.1f})")
    out.sort()
    return dict(min=round(out[0][0], 3), at_az=out[0][1], at_z=round(out[0][2], 1), n_cavities=len(out), worst5=[(round(a, 3), b, round(c, 1)) for a, b, c in out[:5]])


def multi_ring_sections(P, chamber_stl, step=20):
    """Multi-pass rings: axial sections every `step` degrees. For each ring: cavity area (the part outside the skin, pickups excluded), minimum wall to the
    outside, to the channels under it and to the neighbouring ring cavities, and the liner is covered by liner_scan. Azimuths within 35 degrees of an
    inlet / outlet boss (tangent bore) are listed and left out of the minima."""
    pr = P["profile"]; zr = np.arange(len(pr["r_hot"])) * pr["dz"]
    ro = pr.get("r_out") or [t + P["channel"]["closeout"] for t in pr["r_top"]]
    V, F = load_chamber(str(chamber_stl))
    m = trimesh.Trimesh(V.astype(np.float64), F, process=False)
    rings = P["multi"]["rings"]
    boss_az = [P["ring"]["inlet_angle"], P["ring"]["inlet_angle"] + 180.0]
    out = []
    for ri, g in enumerate(rings):
        z0, z1 = g["z0"] - 1.0, g["z0"] + g["height"] + 1.0
        zz = np.linspace(g["z0"] - 1.0, g["z0"] + g["height"] + 1.0, 60)
        skin = Polygon([(0.0, z0)] + [(float(np.interp(q, zr, ro)) + 0.06, float(q)) for q in zz] + [(0.0, z1)])
        rows = []
        for ang in range(0, 360, step):
            t = math.radians(ang); d = np.array([math.cos(t), math.sin(t), 0.0])
            sec = m.section(plane_origin=[0, 0, 0], plane_normal=[-math.sin(t), math.cos(t), 0])
            if sec is None:
                continue
            polys = []
            for q in sec.discrete:
                q = np.asarray(q)
                if len(q) < 4 or (q @ d).mean() < 0:
                    continue
                polys.append(Polygon(np.c_[q @ d, q[:, 2]]).buffer(0))
            wall = max(polys, key=lambda p: p.area)
            cav = [c for c in polys if c is not wall and c.area > 5]
            mine = [c for c in cav if g["z0"] - 1 < c.centroid.y < g["z0"] + g["height"] + 1 and c.centroid.x > float(np.interp(c.centroid.y, zr, ro))]
            if not mine:
                continue
            cv = max(mine, key=lambda c: c.area).difference(skin)
            if cv.is_empty:
                continue
            xy = np.asarray(wall.exterior.coords)
            bore = np.abs(xy[:, 0] - np.interp(np.clip(xy[:, 1], 0, P["length"]), zr, pr["r_hot"])) < 0.12
            band = (xy[:, 1] > z0 - 3) & (xy[:, 1] < z1 + 3)
            outer = float(MultiPoint(xy[~bore & band]).distance(cv))
            under = [c for c in cav if c.centroid.x <= float(np.interp(c.centroid.y, zr, pr["r_top"])) + 1.5 and abs(c.centroid.y - g["zp"]) < g["height"] and c.area < 30]
            inner = min((float(c.distance(cv)) for c in under), default=None)
            others = [c.difference(Polygon([(0.0, -5.0)] + [(float(np.interp(q, zr, ro)) + 0.06, float(q)) for q in np.linspace(0, P["length"], 200)] + [(0.0, P["length"] + 5)])) for c in cav if abs(c.centroid.y - g["zp"]) > 0.4 * g["height"] and c.centroid.x > float(np.interp(c.centroid.y, zr, ro)) and c.area > 20]
            gap = min((float(c.distance(cv)) for c in others if not c.is_empty), default=None)
            near = min(abs((ang - b + 180) % 360 - 180) for b in boss_az) <= 35
            rows.append(dict(az=ang, area=round(cv.area, 1), outer_wall=round(outer, 2), inner_wall=None if inner is None else round(inner, 2),
                             to_next_ring=None if gap is None else round(gap, 2), near_tube=bool(near)))
        keep = [r for r in rows if not r["near_tube"]]
        walls = [r["outer_wall"] for r in keep] + [r["inner_wall"] for r in keep if r["inner_wall"] is not None] + [r["to_next_ring"] for r in keep if r["to_next_ring"] is not None]
        out.append(dict(ring=ri, role=g["role"], hi=g["hi"], z0=g["z0"], height=g["height"], design_area=g["area"], area_min=min(r["area"] for r in keep),
                        area_max=max(r["area"] for r in keep), outer_wall_min=min(r["outer_wall"] for r in keep),
                        inner_wall_min=min((r["inner_wall"] for r in keep if r["inner_wall"] is not None), default=None),
                        shell_min=min(walls), sections=rows))
    return out


def main_multi(a, P):
    cstl = a.chamber or Path(a.full) / f"E5_{a.opt}_chamber.stl"
    out = {"option": a.opt}
    out["ring_sections"] = multi_ring_sections(P, cstl)
    Vc_, Fc_ = load_chamber(str(cstl))
    m = trimesh.Trimesh(Vc_.astype(np.float64), Fc_, process=False)
    out["liner_normal_scan"] = liner_scan(P, m)
    pr = P["profile"]; zr = np.arange(len(pr["r_hot"])) * pr["dz"]
    rg = P["multi"]["rings"]
    lo = max(g["z0"] + g["height"] for g in rg if not g["hi"]) + 3.0
    hi = min(g["z0"] for g in rg if g["hi"]) - 3.0
    zs = np.arange(lo, hi, 4.0); counts = []
    Vf, Ff = CK.load_stl(Path(a.full) / f"E5_{a.opt}_fluid.stl")        # cavities only: the chamber mesh would also count the bore and outer-skin loops
    mf = trimesh.Trimesh(Vf.astype(np.float64), Ff, process=False)
    for zq in zs:
        s = mf.section(plane_origin=[0, 0, float(zq)], plane_normal=[0, 0, 1]); n = 0
        if s is not None:
            for d in s.discrete:
                if len(d) >= 4 and np.hypot(*np.asarray(d)[:, :2].mean(0)) < np.interp(zq, zr, pr["r_top"]) + P["channel"]["closeout"]:
                    n += 1
        counts.append(n)
    counts = np.array(counts)
    out["channel_count_scan"] = dict(z_from=float(zs[0]), z_to=float(zs[-1]), step_mm=4.0, min=int(counts.min()), max=int(counts.max()),
                                     z_at_min=[round(float(q), 1) for q in zs[counts != P["n_channels"]][:12]])
    fails = []
    for r in out["ring_sections"]:
        tag = f"ring {r['ring']} ({r['role']}, {'head' if r['hi'] else 'nozzle'})"
        if r["shell_min"] < SHELL_MIN - TOL:
            fails.append(f"{tag} shell {r['shell_min']} mm < {SHELL_MIN}")
    if out["liner_normal_scan"]["min"] < LINER_MIN - TOL:
        fails.append(f"liner (normal) {out['liner_normal_scan']['min']} mm < {LINER_MIN} at az {out['liner_normal_scan']['at_az']} z {out['liner_normal_scan']['at_z']}")
    if out["channel_count_scan"]["min"] != P["n_channels"] or out["channel_count_scan"]["max"] != P["n_channels"]:
        fails.append("channel count changes along the length")
    out["limits"] = dict(liner_min_mm=LINER_MIN, shell_min_mm=SHELL_MIN, tolerance_mm=TOL, fails=fails)
    print(json.dumps({k: v for k, v in out.items() if k != "ring_sections"}, indent=1))
    for r in out["ring_sections"]:
        print({k: v for k, v in r.items() if k != "sections"})
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))
    if fails:
        raise SystemExit("LIMIT FAIL: " + "; ".join(fails))


PASSAGE_TOL = 0.6


def passage_checks(P, V, F, in_p, in_d, s_len, rh, vox=0.15, step=0.25):
    """Every port / tube cavity must be a closed, full-length passage. The fluid body is voxelised and the design axis plus four generator lines
    (cavity radius - 0.25 mm) are walked from the start of the passage to its end; the length that is not fluid, outside the zone where the liner
    clamp legitimately trims the cavity (within 1.6 mm of the hot-wall radius) and outside +-2 mm of the outlet bend, is the deficit. Fails above
    PASSAGE_TOL mm on any line. Catches a passage cut flat by a fixed gate or bounding box."""
    sw = P["swept"]; L = P["length"]; flT = P["flange"]["t"]; rT = sw["port_r"]; hd = sw["head"]
    grid, org = CK.voxelise(V.astype(np.float64), F, vox)
    run = math.sqrt(sw["r_exit"] ** 2 - hd["pc_r"] ** 2)
    ea = math.radians(sw["exit_ang"]); ths = ea - math.atan2(run, hd["pc_r"])
    o0 = np.array([hd["pc_r"] * math.cos(ths), hd["pc_r"] * math.sin(ths), hd["pc_z"]])
    o1 = np.array([sw["r_exit"] * math.cos(ea), sw["r_exit"] * math.sin(ea), L + sw["exit_top"]])
    o2 = np.array([o1[0], o1[1], L + flT + 1.0])
    d0 = (o1 - o0) / np.linalg.norm(o1 - o0)
    z_face = L + flT + 0.3 - 0.1
    segs = {"outlet": [(o0 - 2.0 * d0, o1, False), (o1, o2, True)], "inlet": [(in_p - 2.0 * in_d, in_p + in_d * (s_len - 0.3), False)]}
    res = {}
    for name, ss in segs.items():
        worst = 0.0; length = 0.0; cav_len = 0.0; where = None
        offs = [(0.0, 0.0)] + [((rT - 0.25) * math.cos(q), (rT - 0.25) * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
        for k, (a, b, last) in enumerate(ss):
            seg = b - a; ln = float(np.linalg.norm(seg)); u = seg / ln
            n1 = np.cross(u, [0, 0, 1.0]); n1 = n1 / np.linalg.norm(n1) if np.linalg.norm(n1) > 1e-6 else np.array([1.0, 0, 0]); n2 = np.cross(u, n1)
            t = np.arange(0.0, ln, step)
            for (c, s_) in offs:
                pts = a + np.outer(t, u) + c * n1 + s_ * n2
                keep = pts[:, 2] <= z_face
                pts = pts[keep]; tt = t[keep]
                ix = np.floor((pts - org) / vox).astype(int)
                ok = (ix >= 0).all(1) & (ix < np.array(grid.shape)).all(1)
                ins = np.zeros(len(pts), bool); ins[ok] = grid[tuple(ix[ok].T)]
                rho = np.hypot(pts[:, 0], pts[:, 1])
                excused = (rho - rh(pts[:, 2]) < 1.6) | ((ln - tt < 2.0) & (k == 0) & (name == "outlet")) | ((tt < 2.0) & (k == 1))
                bad = ~ins & ~excused
                d = float(bad.sum() * step)
                if (c, s_) == (0.0, 0.0):
                    length += float(len(pts) * step); cav_len += float(ins.sum() * step)
                if d > worst:
                    worst = d; where = pts[bad][0].round(2).tolist() if bad.any() else None
        a0, b0, _ = ss[0]; u0 = (b0 - a0) / np.linalg.norm(b0 - a0)
        gold = np.pi * (3.0 - math.sqrt(5.0)); kk = np.arange(600)
        zc = 1.0 - 2.0 * (kk + 0.5) / 600; rc = np.sqrt(1.0 - zc ** 2)
        sph = np.c_[rc * np.cos(gold * kk), rc * np.sin(gold * kk), zc] * (rT - 0.25)
        sph = sph[sph @ u0 < 0.0] + a0                       # the rounded back end of the cavity
        ix = np.floor((sph - org) / vox).astype(int)
        ok = (ix >= 0).all(1) & (ix < np.array(grid.shape)).all(1)
        ins = np.zeros(len(sph), bool); ins[ok] = grid[tuple(ix[ok].T)]
        exc = np.hypot(sph[:, 0], sph[:, 1]) - rh(sph[:, 2]) < 1.6
        cap_miss = float(((~ins) & (~exc)).sum() / max(1, (~exc).sum())) if name == "outlet" else 0.0     # only the outlet capsule has a rounded back end
        res[name] = dict(design_len_mm=round(length, 2), axis_in_fluid_mm=round(cav_len, 2), worst_line_deficit_mm=round(worst, 2), first_gap_at=where, back_cap_missing_frac=round(cap_miss, 3))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("opt")
    ap.add_argument("--full", default=str(Path.home() / "picogk-builds/e5/out_full"))
    ap.add_argument("--json")
    ap.add_argument("--chamber", help="chamber STL for the ring sections (default: <full>/E5_<opt>_chamber.stl)")
    a = ap.parse_args()
    P = json.loads((HERE / "params" / f"{a.opt}.json").read_text())
    if "swept" not in P:
        return main_multi(a, P)
    sw = P["swept"]; dz = P["profile"]["dz"]
    zr = np.arange(len(P["profile"]["r_hot"])) * dz
    rh = lambda z: np.interp(z, zr, P["profile"]["r_hot"])  # noqa: E731
    rt = lambda z: np.interp(z, zr, P["profile"]["r_top"])  # noqa: E731
    co = P["channel"]["closeout"]
    V, F = CK.load_stl(Path(a.full) / f"E5_{a.opt}_fluid.stl")
    m = trimesh.Trimesh(V.astype(np.float64), F, process=False)
    r = np.hypot(V[:, 0], V[:, 1]); z = V[:, 2]
    inl = sw["inlet"]; hd = sw["head"]
    ring_lo = inl["z0"] + inl["H"] + 1.0; ring_hi = hd["z0"] - 1.0
    th = math.radians(sw["in_ang"]); beta = math.radians(sw["beta_in_deg"])
    in_d = np.array([math.sin(th) * math.cos(beta), -math.cos(th) * math.cos(beta), math.sin(beta)])
    in_p = np.array([inl["pc_r"] * math.cos(th), inl["pc_r"] * math.sin(th), inl["pc_z"]])
    w = V - in_p
    s_ax = w @ in_d
    d_ax = np.linalg.norm(w - np.outer(s_ax, in_d), axis=1)
    fit = (s_ax > 12.0) & (d_ax < 10.0)
    out = {"option": a.opt}
    chan = (z > ring_lo) & (z < ring_hi) & ~((s_ax > -2.0) & (d_ax < 10.5))
    # liner / closeout margins
    ml = (r - rh(z))[chan]
    mc = ((rt(z) + co) - r)[chan]
    out["liner_min_mm_radial"] = round(float(ml.min()), 3)
    out["closeout_min_mm_radial_vs_nominal"] = round(float(mc.min()), 3)
    # channel count by z
    counts = []
    zs = np.arange(ring_lo + 3.0, ring_hi - 3.0, 4.0)
    for zz in zs:
        s = m.section(plane_origin=[0, 0, float(zz)], plane_normal=[0, 0, 1])
        n = 0
        if s is not None:
            for d in s.discrete:
                if len(d) < 4:
                    continue
                c = np.asarray(d)[:, :2].mean(0)
                if np.hypot(*c) < rt(zz) + co:
                    n += 1
        counts.append(n)
    counts = np.array(counts)
    out["channel_count_scan"] = dict(z_from=float(zs[0]), z_to=float(zs[-1]), step_mm=4.0, min=int(counts.min()), max=int(counts.max()),
                                     z_at_min=[round(float(q), 1) for q in zs[counts != P["n_channels"]][:12]])
    # fitting clearance: tap bore wall (last 15.5 mm of the fitting axis) to the nominal gas bore and outer wall
    s_end = float(s_ax[fit].max())
    tap = (s_ax > s_end - 15.0) & (d_ax > 8.4) & (d_ax < 10.2)
    out["fitting_tap_wall_to_outer_wall_mm"] = round(float(((r - (rt(z) + co)))[tap].min()), 2)
    out["fitting_tap_wall_to_gas_bore_mm"] = round(float(((r - rh(z)))[tap].min()), 2)
    out["fitting_axis"] = dict(point_mm=in_p.round(2).tolist(), dir=in_d.round(3).tolist())
    out["fitting_end_axial_mm"] = round(s_end, 2)
    out["ring_areas_mm2"] = dict(head=hd["area"], inlet=inl["area"], channels_n_w_h=round(P["n_channels"] * P["channel"]["width_normal"] * P["channel"]["h_max"], 2))
    cstl = a.chamber or Path(a.full) / f"E5_{a.opt}_chamber.stl"
    out["ring_sections"] = ring_sections(P, cstl)
    Vc_, Fc_ = load_chamber(str(cstl))
    out["liner_normal_scan"] = liner_scan(P, trimesh.Trimesh(Vc_.astype(np.float64), Fc_, process=False))
    out["passages"] = passage_checks(P, V, F, in_p, in_d, s_end, rh)
    fails = []
    for name, rg in out["ring_sections"].items():
        if rg["liner_min"] < LINER_MIN - TOL:
            fails.append(f"{name} ring liner {rg['liner_min']} mm < {LINER_MIN}")
        if rg["outer_wall_min"] < SHELL_MIN - TOL:
            fails.append(f"{name} ring shell {rg['outer_wall_min']} mm < {SHELL_MIN}")
    if out["liner_normal_scan"]["min"] < LINER_MIN - TOL:
        fails.append(f"liner (normal) {out['liner_normal_scan']['min']} mm < {LINER_MIN} at az {out['liner_normal_scan']['at_az']} z {out['liner_normal_scan']['at_z']}")
    for nm, pc in out["passages"].items():
        if pc["worst_line_deficit_mm"] > PASSAGE_TOL or pc["back_cap_missing_frac"] > 0.02:
            fails.append(f"{nm} passage not full length: {pc['worst_line_deficit_mm']} mm of the cavity missing near {pc['first_gap_at']}, back cap missing {pc['back_cap_missing_frac']}")
    if out["channel_count_scan"]["min"] != P["n_channels"] or out["channel_count_scan"]["max"] != P["n_channels"]:
        fails.append("channel count changes along the length")
    out["limits"] = dict(liner_min_mm=LINER_MIN, shell_min_mm=SHELL_MIN, tolerance_mm=TOL, fails=fails)
    print(json.dumps({k: v for k, v in out.items() if k != "ring_sections"}, indent=1))
    for name, rg in out["ring_sections"].items():
        print(name, {k: v for k, v in rg.items() if k != "sections"})
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))
    if fails:
        raise SystemExit("LIMIT FAIL: " + "; ".join(fails))


if __name__ == "__main__":
    main()
