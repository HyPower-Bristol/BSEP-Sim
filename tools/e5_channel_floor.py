# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Liner thickness across the channel floor, measured on geometry rather than read from a definition (docs/e5/channel-floor.md).

Sources, each cut by planes perpendicular to the engine axis (an axial plane for the CFD export, a z plane for the STLs):
  cfd     Windows' export of the conjugate-CFD mesh: data/verification/coolant_cht_final/geometry/channel_geometry_planes.csv
  stl     any watertight STL whose axis is z (coupons in cad/print_coupons/, PicoGK chamber in cad/e5_picogk/out/)
Per plane and channel loop the floor is the contiguous run of the loop's lower envelope around its lowest point where the radial
thickness changes by less than 0.35 per mm of arc, trimmed by 0.25 mm at each end to leave the 0.2 mm corner fillets out.
Reported there, as radial (r_loop - r_hot at the same angle) and normal (shortest distance from the point to the hot profile
r_hot(z) in its meridian plane, which is what the printing limit measures):
  t_min    smallest thickness anywhere on the loop
  centre, edge   mean over the middle 0.3 mm and over the outer 0.3 mm of the floor run
  curv     d2(t_rad)/d(arc)^2 / 2 from a quadratic fit: 0 for an arc at constant radius, 1/(2 r_hot) for a straight chord
Usage: python tools/e5_channel_floor.py cfd | stl FILE z0 z1 slab [picogk_params.json | split[=config.yaml,x0,x1]] [--min]  ->  data/e5/e5_channel_floor_<tag>.csv"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.interpolate import CubicSpline
from shapely.geometry import LineString, Point

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "data/verification/coolant_cht_final/geometry"
TRIM, SLOPE, END = 0.25, 0.35, 0.3


def floor_stats(y, z, r_hot, hot_line, x):
    """y, z: points of one channel loop (mm) in a plane at axial position x; hot_line: shapely LineString of (x, r_hot)."""
    rr = np.hypot(y, z)
    th = np.arctan2(z, y)
    th = (th - np.arctan2(np.sum(np.sin(th)), np.sum(np.cos(th))) + np.pi) % (2 * np.pi) - np.pi
    arc = r_hot * th
    tr = rr - r_hot
    tn = np.array([hot_line.distance(Point(x, v)) for v in rr])
    o = np.argsort(arc)
    arc, tr, tn = arc[o], tr[o], tn[o]
    cand = np.where(tr < tr.min() + 0.6)[0]                       # floor, fillets and the foot of the side walls; roof and top left out
    nb = max(8, int((arc[cand].max() - arc[cand].min()) / 0.05))
    edges = np.linspace(arc[cand].min(), arc[cand].max() + 1e-9, nb + 1)
    k = np.digitize(arc[cand], edges) - 1
    env = np.array([cand[k == b][np.argmin(tr[cand][k == b])] for b in range(nb) if np.any(k == b)])
    a, t = arc[env], tr[env]
    slope = np.abs(np.gradient(t, a))
    i0 = int(np.argmin(t))
    lo = hi = i0
    while lo > 0 and slope[lo - 1] < SLOPE:
        lo -= 1
    while hi < len(a) - 1 and slope[hi + 1] < SLOPE:
        hi += 1
    sel = (arc >= a[lo] + TRIM) & (arc <= a[hi] - TRIM) & (tr < t.min() + 0.6)
    if sel.sum() < 6:
        return None
    af, trf, tnf = arc[sel], tr[sel], tn[sel]
    mid, W = 0.5 * (af.max() + af.min()), af.max() - af.min()
    cen = np.abs(af - mid) < 0.5 * END
    edg = np.abs(af - mid) > 0.5 * W - END
    return dict(r_hot=r_hot, floor_width=W, t_rad_min=float(tr.min()), t_nrm_min=float(tn.min()),
                t_nrm_centre=float(tnf[cen].mean()), t_nrm_edge=float(tnf[edg].mean()),
                t_rad_centre=float(trf[cen].mean()), t_rad_edge=float(trf[edg].mean()),
                curv=float(np.polyfit(af - mid, trf, 2)[0]), chord_curv=0.5 / r_hot)


def cfd():
    d = pd.read_csv(GEO / "channel_geometry_planes.csv")
    s = pd.read_csv(GEO / "plane_summary.csv")
    xs = np.linspace(s.x_mm.min(), s.x_mm.max(), 8001)
    hot = LineString(np.column_stack([xs, CubicSpline(s.x_mm.values, s.r_hot_mean_mm.values)(xs)]))
    rows = []
    for _, r in s[s.channel_closed.astype(str) == "yes"].iterrows():
        c = d[(np.isclose(d.x_mm, r.x_mm)) & (d["loop"] == "channel")]
        st = floor_stats(c.y_mm.values, c.z_mm.values, r.r_hot_mean_mm, hot, r.x_mm)
        if st:
            rows.append(dict(x_mm=r.x_mm, **st))
    return pd.DataFrame(rows)


def bore_profile(mesh, zs):
    """Bore radius at each z of a z-axis STL (circle fitted to the interior loop centred on the axis)."""
    from shapely.geometry import Polygon
    out = []
    for z in zs:
        sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        if sec is None:
            continue
        p2, T = sec.to_2D()
        for pol in p2.polygons_full:
            for ring in pol.interiors:
                q = Polygon(np.asarray(ring.coords) @ T[:2, :2].T + T[:2, 3])       # back to the mesh's x, y
                if np.hypot(*q.centroid.coords[0]) < 0.05 * np.sqrt(q.area):
                    out.append((z, float(np.sqrt(q.area / np.pi))))
    return np.array(out).T


def floor_faces(mesh, zp, rp, z0, z1, slab=0.5, ang_tol=20.0, band=(0.55, 1.3), gap_deg=4.0):
    """Channel-floor triangles of a z-axis STL: faces whose outward normal lies within ang_tol of the hot wall's outward normal and
    whose centroid is 0.55-1.3 mm from the hot profile (liner top), cut in z slabs. Per slab and channel (clusters in angle) the
    normal thickness (distance to the hot profile (z, r_hot(z)) in the meridian plane) against arc position is fitted with
    a + b arc^2 over the central 60 % of the floor faces (clear of the 0.2 mm fillets); the floor width is their arc extent;
    edge_minus_centre = b (0.3 W)^2 is the fitted rise from the centre to 30 % of the width either side, chord_edge_minus_centre the same for a straight floor."""
    from scipy.spatial import cKDTree
    zz = np.linspace(zp.min(), zp.max(), 40001)
    prof = np.column_stack([zz, CubicSpline(zp, rp)(zz)])
    tree = cKDTree(prof)
    c, n = mesh.triangles_center, mesh.face_normals
    r = np.hypot(c[:, 0], c[:, 1])
    ok = (c[:, 2] >= z0) & (c[:, 2] <= z1) & (c[:, 2] > zp.min()) & (c[:, 2] < zp.max())
    c, n, r = c[ok], n[ok], r[ok]
    d, _ = tree.query(np.column_stack([c[:, 2], r]))
    rhot = np.interp(c[:, 2], zz, prof[:, 1])
    sl = np.interp(c[:, 2], zz[1:-1], np.gradient(prof[:, 1], zz)[1:-1])
    er = np.column_stack([c[:, 0] / r, c[:, 1] / r, np.zeros(len(r))])
    Nw = (er + np.column_stack([np.zeros(len(r)), np.zeros(len(r)), -sl])) / np.sqrt(1 + sl ** 2)[:, None]
    cosang = np.einsum("ij,ij->i", n, Nw)
    sel = (cosang > np.cos(np.radians(ang_tol))) & (d > band[0]) & (d < band[1]) & (r > rhot)
    c, r, d, rhot = c[sel], r[sel], d[sel], rhot[sel]
    th = np.degrees(np.arctan2(c[:, 1], c[:, 0]))
    rows = []
    for zs in np.arange(z0, z1, slab):
        m = (c[:, 2] >= zs) & (c[:, 2] < zs + slab)
        if m.sum() < 12:
            continue
        o = np.argsort(th[m])
        ts, ds, rs, rh = th[m][o], d[m][o], r[m][o], rhot[m][o]
        cuts = np.where(np.diff(ts) > gap_deg)[0] + 1
        for grp in np.split(np.arange(len(ts)), cuts):
            if len(grp) < 8:
                continue
            tc = ts[grp].mean()
            arc = np.radians(ts[grp] - tc) * rh[grp]
            W = arc.max() - arc.min()
            if W < 0.5:
                continue
            cen = np.abs(arc - 0.5 * (arc.max() + arc.min())) < 0.3 * W        # central 60 %, clear of the fillets
            if cen.sum() < 6:
                continue
            bq = np.polyfit(arc[cen] - 0.5 * (arc.max() + arc.min()), ds[grp][cen], 2)
            rows.append(dict(z_mm=zs + 0.5 * slab, theta_deg=tc, r_hot=float(rh[grp].mean()), floor_width=W, n_faces=len(grp),
                             t_nrm_min=float(ds[grp].min()), t_nrm_mean=float(ds[grp].mean()), t_nrm_max=float(ds[grp].max()),
                             t_rad_min=float((rs[grp] - rh[grp]).min()), curv_nrm=float(bq[0]), edge_minus_centre=float(bq[0] * (0.3 * W) ** 2), chord_edge_minus_centre=float(0.5 / rh[grp].mean() * (0.3 * W) ** 2),
                             chord_curv=0.5 / float(rh[grp].mean())))
    return pd.DataFrame(rows)


def min_liner(mesh, zp, rp, z0, z1, n=6000, seed=0):
    import trimesh
    """Shortest distance from the hot wall to any non-bore surface of the STL (channel floors, fillets, split nose): the true minimum liner,
    independent of how the channel is cut or tessellated. Samples n points on the bore surface in z0..z1, finds the closest point on the faces
    whose three vertices all lie more than 0.3 mm from the hot profile. Returns (distances, z, points)."""
    from scipy.spatial import cKDTree
    zz = np.linspace(zp.min(), zp.max(), 40001)
    tree = cKDTree(np.column_stack([zz, CubicSpline(zp, rp)(zz)]))
    V = mesh.vertices
    d, _ = tree.query(np.column_stack([V[:, 2], np.hypot(V[:, 0], V[:, 1])]))
    keep = np.all(d[mesh.faces] > 0.3, axis=1)
    sub = mesh.submesh([np.where(keep)[0]], append=True)
    fb = np.where(np.all(d[mesh.faces] < 0.02, axis=1))[0]                   # bore triangles
    bm = mesh.submesh([fb], append=True)
    pts, _ = trimesh.sample.sample_surface(bm, 4 * n, seed=seed)
    pts = pts[(pts[:, 2] >= z0) & (pts[:, 2] <= z1)][:n]
    _, dist, _ = sub.nearest.on_surface(pts)
    return dist, pts[:, 2], pts



def stl(path, z0, z1, slab, pstep=0.25, profile=None, **kw):
    import trimesh
    m = trimesh.load(path)
    zp, rp = profile if profile is not None else bore_profile(m, np.arange(z0 - 1.0, z1 + 1.0 + 1e-9, pstep))
    return floor_faces(m, zp, rp, z0, z1, slab, **kw)


def summary(df, label):
    pd.set_option("display.width", 220)
    print(f"--- {label}: {len(df)} rows")
    print(df.iloc[:: max(1, len(df) // 14)].round(4).to_string(index=False))
    e = (df.t_nrm_edge - df.t_nrm_centre) if "t_nrm_edge" in df else df.edge_minus_centre
    print("min normal %.4f   edge-centre (normal): mean %.4f  min %.4f  max %.4f   curv mean %.4f vs chord %.4f /mm" % (
        df.t_nrm_min.min(), e.mean(), e.min(), e.max(), df.curv.mean() if "curv" in df else df.curv_nrm.mean(), df.chord_curv.mean()))


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "cfd":
        df = cfd()
        df.to_csv(ROOT / "data/e5/e5_channel_floor_cfd.csv", index=False)
        summary(df, "CFD export")
    else:
        f = Path(sys.argv[2])
        z0, z1, slab = (float(v) for v in sys.argv[3:6])
        prof = None
        if len(sys.argv) > 6 and sys.argv[6].split("=")[0] == "split":   # split coupons: no bore slices, profile from the config, z = x - x0 (default: contraction-5 config, x -34 to -12)
            cfgp, sx0, sx1 = (sys.argv[6].split("=", 1)[1].split(",") if "=" in sys.argv[6] else ("configs/e5_60bar_2kN_design.yaml", "-34", "-12"))
            sx0, sx1 = float(sx0), float(sx1)
            sys.path.insert(0, str(ROOT))
            import yaml
            from bsep_sim.engine.analysis import analyze
            from bsep_sim.engine.config import EngineConfig
            con = analyze(EngineConfig.model_validate(yaml.safe_load(open(ROOT / cfgp))), run_regen=False).contour
            xm = np.linspace(sx0, sx1, 400)
            prof = (xm - sx0, np.array([float(con.radius(v * 1e-3)) for v in xm]) * 1e3)
        elif len(sys.argv) > 6 and sys.argv[6] != "--min":                          # PicoGK params JSON: r_hot on a dz grid, z along the build axis
            import json
            pr = json.loads(Path(sys.argv[6]).read_text())["profile"]
            prof = (np.arange(len(pr["r_hot"])) * pr["dz"], np.array(pr["r_hot"]))
        df = stl(f, z0, z1, slab, profile=prof)
        if "--min" in sys.argv:
            import trimesh
            m = trimesh.load(f)
            zp_, rp_ = prof if prof is not None else bore_profile(m, np.arange(z0 - 1.0, z1 + 1.0 + 1e-9, 0.25))
            dist, zs_, _ = min_liner(m, zp_, rp_, z0, z1)
            print("true min liner (bore vertex to nearest channel surface): min %.4f  p1 %.4f  p50 %.4f  n=%d" % (dist.min(), np.quantile(dist, 0.01), np.median(dist), len(dist)))
            for lo in np.arange(z0, z1, 4.0):
                k = (zs_ >= lo) & (zs_ < lo + 4.0)
                if k.any():
                    print("  z %5.1f-%5.1f  min %.4f" % (lo, lo + 4.0, dist[k].min()))
        df.to_csv(ROOT / f"data/e5/e5_channel_floor_{f.stem}.csv", index=False)
        summary(df, f.name)
