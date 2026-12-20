"""Repair, check and decimate the full-resolution PicoGK STLs (kept off the drive) into cad/e5_picogk/out.

  ~/.venvs/ahtr-cad/bin/python cad/e5_picogk/postprocess.py --option A [--full ~/picogk-builds/e5/out_full] [--max-faces 2000000]
        [--render-max-faces 4000000] [--hi-faces 6000000] [--vox-check 0.3] [--no-voxel] [--only-checks] [--no-fail]

Per STL in <full>: checks.repair (degenerate/duplicate faces, floating shells < 0.5 mm3, coplanar abutting sheets, hole fill) BEFORE
decimation; integrity (boundary / non-manifold edges, enclosed voids by voxelisation, overhang bins) for the main bodies and any
fluid body; then decimation. Writes out/E5_<opt>_<body>[_cut|_cutz].stl (cut and cutz variants go to the render dir) and
out/E5_<opt>_checks.json (throat diameter, channel count and area, liner / closeout, volume, mass, overhang, integrity, mesh
edge length before / after). Face budget: mean edge <= 1.5 x build voxel where the file stays <= max-faces (binary STL = 50 bytes
per triangle, 2.0M faces = 100 MB); when the budget binds, mesh_budget_limited is true in the json. Exit status 1 if any body is
still not watertight after repair (all outputs are written first; --no-fail to override).
"""
import argparse
import json
import sys
from pathlib import Path

import checks as CK
import fast_simplification as fs
import numpy as np
import trimesh
from shapely.geometry import MultiPoint, Polygon

HERE = Path(__file__).resolve().parent
DENS = {"fluid": None, "chamber": 8.19, "base_plate": 7.99, "mid_plate": 7.99, "top_plate": 7.99}   # g/cm3: IN718 LPBF, 316L (ASSUMPTION: handbook values)


LINER_MIN, SHELL_MIN, TOL = 0.80, 1.00, 0.005     # Ethan's manufacturing limits (mm); TOL is the 2-decimal measurement resolution


def section_polys(mesh, z):
    s = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None:
        return None
    loops = [Polygon(np.asarray(d)[:, :2]) for d in s.discrete if len(d) > 3]
    return [l.buffer(0) for l in loops]


def check_chamber(mesh, par):
    prof = par["profile"]; dz = prof["dz"]
    n = par["n_channels"]; helix = par["helix_deg"]
    out = {}
    zt = float(np.argmin(prof["r_hot"]) * dz)
    top_lo = max([rg["z0"] + rg["height"] for rg in par.get("multi", {}).get("rings", []) if not rg["hi"]] + [0.0])
    z_noz = max(35.0, 0.5 * (top_lo + 22.0 + zt)) if top_lo else 35.0
    for tag, z in (("throat", zt + 0.5),   # 0.5 mm upstream of the throat plane: clear of the TC1 pilot at x = 0
                    ("chamber", 0.5 * par["length"]), ("nozzle", z_noz)):
        polys = section_polys(mesh, z)
        if not polys:
            out[tag] = None
            continue
        ext = max(polys, key=lambda p: p.area)
        holes = [h for h in polys if h is not ext]
        bore = max(holes, key=lambda h: h.area)
        i = min(max(int(round(z / dz)), 0), len(prof["r_hot"]) - 1)
        chans = [h for h in holes if h is not bore and h.area > 0.5            # drops TC pilot sections
                 and np.hypot(h.centroid.x, h.centroid.y) < prof["r_top"][i]]  # and TC tap bores, which sit above the closeout
        r_bore = float(np.sqrt(bore.area / np.pi))
        i = int(round(z / dz)); i = min(max(i, 0), len(prof["r_hot"]) - 1)
        liner = min(bore.exterior.distance(c) for c in chans) if chans else None
        xy = np.asarray(ext.exterior.coords)
        rr = np.hypot(xy[:, 0], xy[:, 1])
        skin = xy[(rr > prof["r_top"][i] + 0.8) & (rr < prof["r_top"][i] + 1.2)]     # closeout surface only: not the TC tap / pilot, which open to the outside
        closeout = float(min(MultiPoint(skin).distance(c) for c in chans)) if chans and len(skin) else None
        a_plane = float(np.mean([c.area for c in chans])) if chans else None
        out[tag] = dict(z_mm=z, bore_d_area_equiv_mm=2 * r_bore, bsep_bore_d_mm=2 * prof["r_hot"][i],
                        n_channels=len(chans), channel_area_perp_mm2=(a_plane * np.cos(np.radians(helix)) if a_plane else None),
                        bsep_channel_area_mm2=par["channel"]["width_normal"] * (prof["r_top"][i] - prof["r_floor"][i]),
                        liner_min_mm=liner, closeout_min_mm=closeout)
    return out


def mean_edge(V, F, step=1):
    f = F[::step]
    t = V[f].astype(np.float64)
    return float(np.mean([np.linalg.norm(t[:, 0] - t[:, 1], axis=1).mean(), np.linalg.norm(t[:, 1] - t[:, 2], axis=1).mean(),
                          np.linalg.norm(t[:, 2] - t[:, 0], axis=1).mean()]))


def voxel_sizes(full, opt):
    vs = {}
    for f in Path(full).glob(f"E5_{opt}_build_*.json"):
        try:
            j = json.loads(f.read_text())
            for b in j.get("bodies", {}):
                vs[b] = j["voxel_mm"]
        except Exception:
            pass
    return vs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--option", default="A")
    ap.add_argument("--full", default=str(Path.home() / "picogk-builds/e5/out_full"))
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--render-dir", default=str(Path.home() / "picogk-builds/e5/out_render"))
    ap.add_argument("--only-checks", action="store_true", help="re-run the chamber checks on the full mesh and update the checks json")
    ap.add_argument("--max-faces", type=int, default=2_000_000, help="face cap for files written to --out (2.0M = 100 MB)")
    ap.add_argument("--render-max-faces", type=int, default=4_000_000, help="face cap for files written to --render-dir (off-drive)")
    ap.add_argument("--hi-faces", type=int, default=6_000_000, help="face cap of the chamber render copy (off-drive)")
    ap.add_argument("--vox-check", type=float, default=0.3, help="voxel size (mm) of the enclosed-void / circuit check")
    ap.add_argument("--no-voxel", action="store_true")
    ap.add_argument("--no-fail", action="store_true", help="exit 0 even if a body is non-watertight after repair")
    a = ap.parse_args()
    par = json.loads((HERE / "params" / f"{a.option}.json").read_text())
    out = Path(a.out); out.mkdir(exist_ok=True)
    rend = Path(a.render_dir); rend.mkdir(parents=True, exist_ok=True)
    checks = {"option": a.option, "label": par["label"], "bodies": {}}
    if a.only_checks:
        cj = out / f"E5_{a.option}_checks.json"
        checks = json.loads(cj.read_text())
        V, F = CK.load_stl(Path(a.full) / f"E5_{a.option}_chamber.stl")
        m = trimesh.Trimesh(V, F, process=False)
        checks["bodies"]["chamber"]["checks"] = check_chamber(m, par)
        cj.write_text(json.dumps(checks, indent=1, default=float))
        print(json.dumps(checks["bodies"]["chamber"]["checks"], indent=1, default=float))
        return
    vox = voxel_sizes(a.full, a.option)
    bad = []
    for f in sorted(Path(a.full).glob(f"E5_{a.option}_*.stl")):
        name = f.stem[len(f"E5_{a.option}_"):]
        body = name.split("_cut")[0]
        is_main = name == body
        V, F = CK.load_stl(f)
        nf = len(F)
        e_full = mean_edge(V, F, max(1, nf // 2_000_000))
        V, F, rep = CK.repair(V, F, verbose=False)
        rec = dict(faces_full=nf, watertight=rep["watertight"], repair=rep)
        if not rep["watertight"]:
            bad.append(name)
        if is_main or body == "fluid":
            rec["overhang"] = CK.overhang_report(V, F)
        if is_main:
            vol = rep["volume_mm3"]
            rec.update(volume_cm3=vol / 1000.0, bbox_mm=[V.min(0).round(2).tolist(), V.max(0).round(2).tolist()])
            if DENS.get(body):
                rec["mass_g"] = vol / 1000.0 * DENS[body]
            if not a.no_voxel:
                rec["voxel"] = CK.voxel_report(V, F, a.vox_check)
            if body == "chamber":
                rec["checks"] = check_chamber(trimesh.Trimesh(V, F, process=False), par)
                for tag, c in rec["checks"].items():
                    if c is None:
                        continue
                    if c.get("liner_min_mm") is not None and c["liner_min_mm"] < LINER_MIN - TOL:
                        bad.append(f"limit: liner {c['liner_min_mm']:.3f} mm < {LINER_MIN} at {tag}")
                    if c.get("closeout_min_mm") is not None and c["closeout_min_mm"] < SHELL_MIN - TOL:
                        bad.append(f"limit: closeout {c['closeout_min_mm']:.3f} mm < {SHELL_MIN} at {tag}")
                ov = rec["overhang"]
                rec["overhang_area_fraction_45deg"] = (ov["critical_lt45_mm2"] + ov["build_plate_contact_mm2"]) / ov["total_area_mm2"]
        if body == "fluid" and is_main and not a.no_voxel:
            rec["fluid_circuits"] = CK.circuit_report_from_fluid(V, F, a.vox_check)
        # decimation: mean edge <= 1.5 x voxel where the budget allows, never above the cap
        cap = a.max_faces if is_main else a.render_max_faces
        vx = None if ("_cut_" in name or "_cutz_" in name) else vox.get(body)     # 0.1 mm section windows are kept at full resolution up to the render cap
        need = int(nf * (e_full / (1.5 * vx)) ** 2) if vx else nf
        target = min(nf, max(need, 1), cap) if vx else min(nf, cap)
        rec.update(voxel_mm=vx, mean_edge_full_mm=e_full, target_edge_mm=1.5 * vx if vx else None, faces_needed_for_target_edge=need if vx else None,
                   mesh_budget_limited=bool(vx and need > cap), face_cap=cap)
        if target < len(F):
            v2, f2 = fs.simplify(V.astype(np.float32), F.astype(np.int32), target_reduction=1.0 - target / len(F), agg=5)
            Vd, Fd = v2.astype(np.float32), f2.astype(np.int32)
            rec["volume_change_pct"] = (float(trimesh.Trimesh(Vd, Fd, process=False).volume) - rep["volume_mm3"]) / rep["volume_mm3"] * 100.0 if is_main else None
        else:
            Vd, Fd = V, F
        rec["faces_out"] = len(Fd)
        rec["mean_edge_out_mm"] = mean_edge(Vd, Fd, max(1, len(Fd) // 2_000_000))
        if is_main and body == "chamber":
            t2 = min(len(F), a.hi_faces)
            if t2 < len(F):
                v3, f3 = fs.simplify(V.astype(np.float32), F.astype(np.int32), target_reduction=1.0 - t2 / len(F), agg=5)
            else:
                v3, f3 = V, F
            CK.write_stl(rend / f"E5_{a.option}_chamber_hi.stl", v3.astype(np.float32), f3.astype(np.int32))
            rec["render_copy_faces"] = len(f3)
            rec["render_copy_mean_edge_mm"] = mean_edge(v3, f3, max(1, len(f3) // 2_000_000))
            del v3, f3
        dest = out if is_main else rend
        CK.write_stl(dest / f.name, Vd, Fd)
        rec["size_mb"] = round((dest / f.name).stat().st_size / 1e6, 1)
        checks["bodies"][name] = rec
        print(f"{name}: {nf} -> {rec['faces_out']} faces, {rec['size_mb']} MB, edge {e_full:.3f} -> {rec['mean_edge_out_mm']:.3f} mm"
              f"{' (budget-limited)' if rec['mesh_budget_limited'] else ''}, watertight={rep['watertight']}", flush=True)
        del V, F, Vd, Fd
    checks["all_watertight"] = not bad
    checks["non_watertight"] = bad
    (out / f"E5_{a.option}_checks.json").write_text(json.dumps(checks, indent=1, default=float))
    if bad:
        print("BUILD FAILED (non-watertight after repair, or manufacturing limit):", "; ".join(bad), file=sys.stderr)
        if not a.no_fail:
            sys.exit(1)


if __name__ == "__main__":
    main()
