"""Injector-stack isolation check on the full-resolution plate meshes (single-pass options).

  ~/.venvs/ahtr-cad/bin/python cad/e5_picogk/stack_check.py OPT [--vox 0.15] [--json OUT.json]

The three plates are voxelised together with zero interface gap and the void space is labelled (6-connected). Virtual caps close every
external opening: injector face (z = L - 0.5 .. L), a solid stand-in for the chamber flange (with the transfer-port hole), and a lid on
top of the top plate. Each probe point (LOx inlet bore, IPA feed hole, LOx and IPA element outlets, igniter and PT passages) then
belongs to one void component; LOx and IPA must be different components, and neither may share one with the ambient void or with
the igniter / PT passages. O-ring grooves appear as enclosed pockets; one that touches a circuit shows as that circuit's volume jump.
Exit status 1 if the LOx and IPA circuits are connected to each other or to ambient.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

import checks as CK

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("opt")
    ap.add_argument("--vox", type=float, default=0.15)
    ap.add_argument("--full", default=str(Path.home() / "picogk-builds/e5/out_full"))
    ap.add_argument("--json")
    a = ap.parse_args()
    P = json.loads((HERE / "params" / f"{a.opt}.json").read_text())
    L = P["length"]; sw = P["swept"]; inj = P["injector"]; pa = sw["passages"]
    Vs, Fs, off = [], [], 0
    for b in ("base_plate", "mid_plate", "top_plate"):
        V, F = CK.load_stl(Path(a.full) / f"E5_{a.opt}_{b}.stl")
        Vs.append(V); Fs.append(F + off); off += len(V)
    V = np.concatenate(Vs); F = np.concatenate(Fs)
    ztop = float(V[:, 2].max()); Rf = P["flange"]["R_f"]
    vox = a.vox
    solid, lo = CK.voxelise(V, F, vox, pad=int(np.ceil(1.0 / vox)) + 6)
    nx, ny, nz = solid.shape
    xs = lo[0] + (np.arange(nx) + 0.5) * vox
    ys = lo[1] + (np.arange(ny) + 0.5) * vox
    zs = lo[2] + (np.arange(nz) + 0.5) * vox
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    R = np.hypot(X, Y)
    disc = R < Rf + 1.0
    flT = P["flange"]["t"] + 0.3

    kz = lambda z0, z1: np.where((zs >= z0) & (zs < z1))[0]  # noqa: E731
    for k in kz(L - 0.5, L):
        solid[:, :, k] |= disc
    rexit = sw["r_exit"]
    port = np.hypot(X - rexit * math.cos(math.radians(sw["exit_ang"])), Y - rexit * math.sin(math.radians(sw["exit_ang"]))) < sw["port_r"]
    plug_r = P["profile"]["r_hot"][-1] + 0.1
    for k in kz(L, L + flT):
        solid[:, :, k] |= (disc & (R > plug_r) & ~port)
    zface = float(Vs[2][:, 2].min()) + inj["top_t"]
    hexR = inj["lox_hex_af"] / math.sqrt(3.0) + 1.0
    for k in kz(zface, zface + 0.5):
        solid[:, :, k] |= disc & (R > hexR)
    for k in kz(ztop, ztop + 0.5):
        solid[:, :, k] |= R <= hexR
    void = ~solid
    lab, n = ndimage.label(void)
    sizes = np.bincount(lab.ravel(), minlength=n + 1) * vox ** 3

    def at(x, y, z):
        i = int(round((x - lo[0]) / vox - 0.5)); j = int(round((y - lo[1]) / vox - 0.5)); k = int(round((z - lo[2]) / vox - 0.5))
        for di in (0, -1, 1):
            for dj in (0, -1, 1):
                v = lab[i + di, j + dj, k]
                if v:
                    return int(v)
        return 0

    pr = {}
    pr["ambient"] = at(lo[0] + vox, lo[1] + vox, lo[2] + vox)
    pr["LOx inlet bore"] = at(0.0, 0.0, ztop - 3.0)
    pr["IPA feed hole"] = at(rexit * math.cos(math.radians(sw["exit_ang"])), rexit * math.sin(math.radians(sw["exit_ang"])), L + flT + 2.0)
    n_el = inj["n_el"]
    for e in range(n_el):
        ang = math.radians(inj["phase_deg"] + 360.0 * e / n_el)
        cx, cy = inj["pcd_r"] * math.cos(ang), inj["pcd_r"] * math.sin(ang)
        pr[f"LOx element {e}"] = at(cx, cy, L + 1.0)
        rm = 0.5 * (inj["lox"]["R_n"] + inj["t_post"] + inj["ipa"]["R_n"])
        pr[f"IPA element {e}"] = at(cx + rm, cy, L + 1.0)
    pr["igniter passage"] = at(pa["r"] * math.cos(math.radians(pa["ig_ang"])), pa["r"] * math.sin(math.radians(pa["ig_ang"])), L + flT + 6.0)
    for i, t in enumerate(pa["pt_ang"]):
        pr[f"PT passage {i}"] = at(pa["r"] * math.cos(math.radians(t)), pa["r"] * math.sin(math.radians(t)), L + flT + 6.0)
    comp = {k: dict(component=v, volume_mm3=round(float(sizes[v]), 1) if v else None) for k, v in pr.items()}
    lox = {pr[k] for k in pr if k.startswith("LOx")}
    ipa = {pr[k] for k in pr if k.startswith("IPA")}
    other = {pr[k] for k in pr if k.startswith(("igniter", "PT"))}
    res = dict(option=a.opt, voxel_mm=vox, n_void_components=int(n), probes=comp,
               lox_one_circuit=len(lox) == 1 and 0 not in lox, ipa_one_circuit=len(ipa) == 1 and 0 not in ipa,
               lox_ipa_isolated=not (lox & ipa), circuits_isolated_from_ambient=pr["ambient"] not in (lox | ipa),
               igniter_pt_isolated_from_lox_ipa=not (other & (lox | ipa)))
    res["pass"] = bool(res["lox_one_circuit"] and res["ipa_one_circuit"] and res["lox_ipa_isolated"] and res["circuits_isolated_from_ambient"]
                       and res["igniter_pt_isolated_from_lox_ipa"])
    print(json.dumps(res, indent=1))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1))
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
