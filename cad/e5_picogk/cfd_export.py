"""CFD fluid-volume export for one option: inlet domain (feed port -> nozzle-side ring -> channels, cut downstream) and head
domain (channels, cut upstream -> head ring -> outlet port to the flange face). One STL per named patch, metres.

usage: ./build.sh run OPT --voxel 0.15 --export --bodies fluidcfd --fclip ZIN,ZHEAD   (cut z printed by this script: --print-cuts)
       cfd_export.py OPT [--fluid ~/picogk-builds/e5/out_full/E5_OPT_fluid_cfd.stl] [--out cad/e5_picogk/out/cfd/OPT] [--cut-len 30]
         --cut-len = kept channel path length beyond the ring, mm (axial = len x cos(helix)); the cut is made in the voxel field
Patches (inlet domain, prefix none; head domain prefix head_):
  inlet_port            the fluid inlet boundary (flat disc at the fitting end), flow into the domain
  port_walls            feed bore, cone, tube
  ring_walls            ring cavity
  channel_walls         channel walls (liner floor, ribs, closeout)
  channel_outlet_k      cut faces k = 1..N, numbered by azimuth increasing (CCW from +x), flow out of the domain
  head_channel_inlet_k  (head domain) cut faces, flow into the domain
  head_ring_outlet_port (head domain) flat disc at the flange face, flow out
Each domain is also written as one multi-solid STL (<domain>_all.stl) that is closed and watertight.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import trimesh
import fast_simplification as fs

HERE = Path(__file__).resolve().parent
CUT_EXTRA = 1.0      # mm: the voxel cut is made this far beyond the final plane, then the mesh is sliced and capped exactly (marching cubes bevels a voxel-cut face by ~0.1 mm)


def decimate(mesh, max_mb):
    n_max = int(max_mb * 1e6 / 84)
    if len(mesh.faces) <= n_max:
        return mesh
    v, f = fs.simplify(mesh.vertices.astype(np.float32), mesh.faces.astype(np.int32), target_count=n_max, agg=5)
    return trimesh.Trimesh(v, f, process=False)


def split(mesh, tests):
    """tests: ordered list of (name, predicate(face_centroids, face_normals) -> bool mask); first match wins."""
    c = mesh.triangles_center
    n = mesh.face_normals
    taken = np.zeros(len(mesh.faces), bool)
    out = {}
    for name, fn in tests:
        m = fn(c, n) & ~taken
        out[name] = m
        taken |= m
    return out, taken


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("opt")
    ap.add_argument("--fluid", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--cut-len", type=float, default=30.0)
    ap.add_argument("--print-cuts", action="store_true")
    ap.add_argument("--max-mb", type=float, default=20.0)
    a = ap.parse_args()
    P = json.loads((HERE / "params" / f"{a.opt}.json").read_text())
    sw = P["swept"]
    L = P["length"]
    fluid = Path(a.fluid) if a.fluid else Path.home() / "picogk-builds/e5/out_full" / f"E5_{a.opt}_fluid_cfd.stl"
    out = Path(a.out) if a.out else HERE / "out" / "cfd" / a.opt
    import shutil
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    helix = math.radians(P["helix_deg"])
    cut_ax = a.cut_len * math.cos(helix)
    inlet = sw["inlet"]; head = sw["head"]
    z_cut_in = inlet["z0"] + inlet["H"] + cut_ax
    z_cut_head = head["z0"] - cut_ax
    if a.print_cuts:
        print(f"{z_cut_in + CUT_EXTRA:.2f},{z_cut_head - CUT_EXTRA:.2f}")
        return
    import checks
    V, F = checks.load_stl(fluid)
    V, F, rep = checks.repair(V, F, min_shell_mm3=1.0, verbose=False)
    if not rep["watertight"]:
        raise SystemExit(f"fluid mesh not watertight after repair: {rep['after']}")
    m = trimesh.Trimesh(V.astype(np.float64), F, process=False)
    comps = m.split(only_watertight=False)
    comps = sorted(comps, key=lambda c: -len(c.faces))
    print(f"fluid: {len(m.faces)} faces, {len(comps)} shells, watertight {m.is_watertight}, bbox {m.bounds.tolist()}")
    inl = min(comps[:2], key=lambda c: c.centroid[2])
    hd = max(comps[:2], key=lambda c: c.centroid[2])
    inl = slice_cap(inl, z_cut_in, True)
    hd = slice_cap(hd, z_cut_head, False)
    for nm, dm in (("inlet", inl), ("head", hd)):
        if not dm.is_watertight:
            raise SystemExit(f"{nm} domain not watertight after the exact cut")
    n_ch = P["n_channels"]
    info = {"option": a.opt, "units": "m", "design_flow_kg_s": 0.314, "fluid": "IPA", "n_channels": n_ch,
            "channel_path_length_mm": a.cut_len, "channel_axial_length_mm": round(cut_ax, 2), "domains": {}}

    # ---------------- inlet domain
    th = math.radians(sw["in_ang"]); beta = math.radians(sw["beta_in_deg"])
    z_ring_top = inlet["z0"] + inlet["H"]
    t_hat = np.array([-math.sin(th), math.cos(th), 0.0])
    in_d = -t_hat * math.cos(beta) + np.array([0, 0, math.sin(beta)])
    in_p = np.array([inlet["pc_r"] * math.cos(th), inlet["pc_r"] * math.sin(th), inlet["pc_z"]])
    # axial coordinate of the fitting end: end of the tap bore (s_tap + depth + 1)
    dom = inl
    s_end = max((dom.vertices - in_p) @ in_d)
    info["domains"]["inlet"] = domain(dom, dict(z_cut=z_cut_in, ring_top=z_ring_top, in_p=in_p, in_d=in_d, s_end=s_end), P, a, out, "in")
    # ---------------- head domain
    z_ring_floor = head["z0"]
    r_exit = sw["r_exit"]; ex = math.radians(sw["exit_ang"]); z_top = L + sw["exit_top"]
    run = math.sqrt(r_exit ** 2 - head["pc_r"] ** 2)
    ths = ex - math.atan2(run, head["pc_r"])
    o0 = np.array([head["pc_r"] * math.cos(ths), head["pc_r"] * math.sin(ths), head["pc_z"]])
    o1 = np.array([r_exit * math.cos(ex), r_exit * math.sin(ex), z_top])
    dom = hd
    z_face = float(dom.vertices[:, 2].max())
    o2 = np.array([o1[0], o1[1], z_face])
    info["domains"]["head"] = domain(dom, dict(z_cut=z_cut_head, ring_floor=z_ring_floor, z_face=z_face, o0=o0, o1=o1, o2=o2), P, a, out, "head")
    info["ring"] = dict(inlet=inlet, head=head, port_r_mm=sw["port_r"], boss_R_mm=sw["boss_R"], beta_in_deg=sw["beta_in_deg"],
                        r_exit_mm=sw["r_exit"], exit_ang_deg=sw["exit_ang"], in_ang_deg=sw["in_ang"], tap_d_mm=P["inlet"]["tap_d"],
                        bore_d_mm=P["inlet"]["bore_d"], helix_deg=P["helix_deg"], channel_w_mm=P["channel"]["width_normal"])
    (out / "cfd_manifest.json").write_text(json.dumps(info, indent=1))
    print("wrote", out)


def slice_cap(mesh, zc, keep_below):
    """Cut a watertight mesh at z = zc, keep the side below (inlet domain) or above (head domain), close the cut with fans from each loop's centroid
    (every channel cut face is convex), return one watertight mesh with exact planar cut faces."""
    cut = trimesh.intersections.slice_mesh_plane(mesh, [0, 0, -1.0 if keep_below else 1.0], [0, 0, zc], cap=False)
    if keep_below:                                   # the inlet fitting rises through the plane: put back its part above it (largest piece of the far side)
        far = trimesh.intersections.slice_mesh_plane(mesh, [0, 0, 1.0], [0, 0, zc], cap=False)
        pieces = sorted(far.split(only_watertight=False), key=lambda q: -len(q.faces))
        cut = trimesh.util.concatenate([cut, pieces[0]])
    from scipy.spatial import cKDTree
    pairs = cKDTree(cut.vertices).query_pairs(1e-5, output_type="ndarray")      # the two cuts of the same plane differ by ~1e-7 mm
    if len(pairs):
        import scipy.sparse as sp
        from scipy.sparse.csgraph import connected_components
        nv = len(cut.vertices)
        _, lab = connected_components(sp.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(nv, nv)), directed=False)
        first = np.zeros(lab.max() + 1, int); first[lab[::-1]] = np.arange(nv)[::-1]
        cut = trimesh.Trimesh(cut.vertices[first][np.arange(lab.max() + 1)], lab[cut.faces], process=False)
    cut.update_faces(cut.nondegenerate_faces()); cut.remove_unreferenced_vertices()
    ed = cut.edges_sorted
    uniq, cnt = np.unique(ed, axis=0, return_counts=True)
    bnd = uniq[cnt == 1]
    if not len(bnd):
        return cut
    import networkx as nx
    g = nx.Graph(); g.add_edges_from(bnd.tolist())
    V = cut.vertices.copy(); newf = []
    dir_b = {(int(a_), int(b_)) for f in cut.faces for a_, b_ in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0]))} & {(int(u), int(v)) for u, v in bnd} | {(int(a_), int(b_)) for f in cut.faces for a_, b_ in ((f[1], f[0]), (f[2], f[1]), (f[0], f[2])) if False}
    for comp in nx.connected_components(g):
        idx = list(comp)
        if len(idx) == 3:                                            # sliver hole left by the two slicings: one triangle, wound against its neighbours
            u_, v_, w_ = idx
            for p_, q_, r_ in ((u_, v_, w_), (v_, w_, u_), (w_, u_, v_)):
                if (p_, q_) in dir_b:
                    newf.append([q_, p_, r_]); break
            continue
        if len(idx) < 4:
            continue
        pts = V[idx]; cen = pts.mean(0)
        ci = len(V); V = np.vstack([V, cen])
        for u, v in nx.Graph(g.subgraph(idx)).edges:
            a, b = V[u], V[v]
            nrm = np.cross(a - cen, b - cen)[2]
            want = 1.0 if keep_below else -1.0          # outward normal of the cap: +z below the cut (keep z<zc), -z above
            newf.append([u, v, ci] if nrm * want > 0 else [v, u, ci])
    out = trimesh.Trimesh(V, np.vstack([cut.faces, np.array(newf)]), process=False)
    out.merge_vertices(); out.remove_unreferenced_vertices()
    return out


def domain(dom, g, P, a, out, tag):
    n_ch = P["n_channels"]
    c = dom.triangles_center
    nrm = dom.face_normals
    zc = g["z_cut"]
    on_cut = (np.abs(dom.triangles[:, :, 2] - zc) < 0.05).all(axis=1) & (np.abs(np.abs(nrm[:, 2]) - 1) < 1e-3)
    masks = {}
    if tag == "in":
        rel = c - g["in_p"]
        s_ax = rel @ g["in_d"]
        d_ax = np.linalg.norm(rel - np.outer(s_ax, g["in_d"]), axis=1)
        masks["inlet_port"] = (s_ax > g["s_end"] - 0.15) & (np.abs(nrm @ g["in_d"]) > 0.99) & ~on_cut
        masks["_cut"] = on_cut
        rest = ~(masks["inlet_port"] | on_cut)
        port = rest & (s_ax > 4.0) & (d_ax < 10.5)
        masks["port_walls"] = port
        masks["ring_walls"] = rest & ~port & (c[:, 2] < g["ring_top"])
        masks["channel_walls"] = rest & ~port & ~masks["ring_walls"]
    else:
        masks["head_ring_outlet_port"] = (np.abs(c[:, 2] - g["z_face"]) < 0.05) & (np.abs(np.abs(nrm[:, 2]) - 1) < 1e-3)
        masks["_cut"] = on_cut
        rest = ~(masks["head_ring_outlet_port"] | on_cut)
        o0, o1, o2 = g["o0"], g["o1"], g["o2"]
        def seg(pt, a, b):
            ab = b - a; t = np.clip(((pt - a) @ ab) / (ab @ ab), 0, 1)
            return np.linalg.norm(pt - (a + np.outer(t, ab)), axis=1), t * np.linalg.norm(ab)
        d1, s1 = seg(c, o0, o1); d2, _ = seg(c, o1, o2)
        rt = P["swept"]["port_r"] + 0.45
        port = rest & (((d1 < rt) & (s1 > 4.0)) | (d2 < rt))
        masks["head_port_walls"] = port
        masks["head_ring_walls"] = rest & ~port & (c[:, 2] > g["ring_floor"] + 3.0)
        masks["head_channel_walls"] = rest & ~port & ~masks["head_ring_walls"]
    # cut faces -> one patch per channel by azimuth
    cut_idx = np.where(masks.pop("_cut"))[0]
    sub = dom.submesh([cut_idx], append=True) if len(cut_idx) else None
    patches = {}
    for k, v in masks.items():
        if v.any():
            patches[k] = dom.submesh([np.where(v)[0]], append=True)
    chan_info = []
    if sub is not None:
        parts = sub.split(only_watertight=False)
        parts = [p for p in parts if p.area > 0.3]
        cen = [p.centroid for p in parts]
        order = np.argsort([math.atan2(q[1], q[0]) % (2 * math.pi) for q in cen])
        kind = "channel_outlet_" if tag == "in" else "head_channel_inlet_"
        for k, i in enumerate(order, 1):
            patches[f"{kind}{k}"] = parts[i]
            chan_info.append(dict(k=k, area_mm2=round(float(parts[i].area), 3), centroid_mm=[round(float(v), 2) for v in cen[i]],
                                  azimuth_deg=round(math.degrees(math.atan2(cen[i][1], cen[i][0])) % 360, 2)))
    if len(chan_info) != n_ch:
        print(f"WARNING {tag}: {len(chan_info)} channel cut faces found, expected {n_ch}")
    d = out / tag
    d.mkdir(parents=True, exist_ok=True)
    areas = {}
    for name, pm in patches.items():
        pm = decimate(pm, a.max_mb)
        pm = trimesh.Trimesh(pm.vertices * 1e-3, pm.faces, process=False)
        pm.export(d / f"{name}.stl")
        areas[name] = round(float(pm.area) * 1e6, 3)          # mm2
    dec = decimate(dom, 30.0)
    trimesh.Trimesh(dec.vertices * 1e-3, dec.faces, process=False).export(d / f"{tag}_all.stl")
    print(tag, {k: round(v, 1) for k, v in areas.items()}, "domain watertight", dom.is_watertight, f"volume {dom.volume / 1e3:.2f} cm3")
    return dict(patch_area_mm2=areas, channels=chan_info, z_cut_mm=round(float(zc), 2), watertight=bool(dom.is_watertight),
                volume_cm3=round(float(dom.volume) / 1e3, 3), faces=len(dom.faces))


if __name__ == "__main__":
    main()
