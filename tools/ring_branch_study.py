# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Where the pressure of the square ring goes, beyond the 1-D model (docs/verification/manifold-cfd-results.md).

    python tools/ring_branch_study.py             # the gap of the stored ring runs in five parts, and the stored runs of one branch
    python tools/ring_branch_study.py --run DIR   # run one branch by itself in OpenFOAM on five meshes, with and without its porous block

Written before the branch was run on its five meshes (2026-12-22), after one trial on the coarsest: if the porous part of the gap comes from the branch and not from the
ring, the branch by itself gives it within 2 kPa on the three meshes of the ring, and the two meshes that resolve the wall agree within 1 kPa."""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.cfd import manifold_case as mc  # noqa: E402
from bsep_sim.cfd import openfoam as of  # noqa: E402

RUNS = ("square_ring_coarse", "square_ring_medium", "square_ring_fine", "square_ring_coarse_time", "square_ring_medium_time", "square_ring_slip_coarse_time", "square_ring_slip_medium_time")
STORE = ROOT / "data/verification/manifold_ring/branch_study.json"
# cells across the short and the long side, along the open part and the porous one, and largest over smallest cell across. The first three are the
# branch meshes of the coarse, medium and fine ring. The last two resolve the wall
MESHES = dict(ring_coarse=(6, 12, 20, 25, 1), ring_medium=(9, 17, 28, 34, 1), ring_fine=(12, 24, 38, 48, 1), wall=(32, 48, 60, 90, 12), wall_fine=(48, 72, 90, 135, 12))


def parts(r, c=mc.SQUARE_RING):
    """The gap between the port pressure of a ring run and the 1-D model (speed kept in the ring, gamma 1), Pa, in five parts that add up to it."""
    n, m0 = c.n, c.mdot / c.n
    m = lambda k: sum(r[k]) / n  # noqa: E731
    p = mc.predict(c)[1]
    up = c.L_open / c.L
    return dict(port=r["port_total"] - m("node_static") - (p["port_total"] - p["node_minus_exit_static"]), entry=m("node_static") - m("entry_total") - 0.5 * c.q_stub,
                open_friction=m("entry_total") - m("open_total") - c.friction_dp(m0) * up, profile=m("open_total") - m("open_static") - c.q_stub,
                porous=m("open_static") - (c.porous_dp(m0) + c.friction_dp(m0) * (1 - up))), r["port_total"] - p["port_total"]


LAYER = 2 * math.sqrt(3) * (math.sqrt(3) - math.sqrt(2))


def thin_layer(c):
    """Pressure drop of the porous part by hand with the layer on its walls, laminar. The resistance 0.5 rho f u^2 holds the core at one speed Uc, and the
    wall slows a layer in which nu u'' = f/2 (u^2 - Uc^2). Its first integral is u' = (1 - u) ((u + 2) / 3)^0.5 in speeds of Uc and lengths of
    (nu / (f Uc))^0.5, which gives the displacement LAYER. The shear on the wall is the resistance that the layer saves, so the whole drop is that of
    the core, 0.5 rho f Uc^2 L, with nothing to add. The formula of the case adds the friction of a developed pipe flow to an even flow."""
    m0 = c.mdot / c.n
    u = m0 / (c.rho * c.a_stub)
    core, wet = u, 2 * (c.w + c.h) / c.a_stub
    for _ in range(60):
        d = LAYER * math.sqrt(c.mu / c.rho / (c.f_porous * core))
        core = u / (1 - d * wet)
    return dict(displacement=d, core_over_mean=core / u, drop=c.porous_dp(m0) * (core / u) ** 2, formula=c.porous_dp(m0) + c.friction_dp(m0) * (1 - c.L_open / c.L))


def branch(c, mesh, porous=True):
    """OpenFOAM case of one straight branch of ring `c`: open part, porous part, even inflow. Same solver, schemes and wall treatment as the ring."""
    nx, ny, n1, n2, g = MESHES[mesh]
    base = mc.build(c, 1e-3)
    u = c.mdot / c.n / (c.rho * c.a_stub)
    z = [0.0, c.L_open, c.L]
    v = [(x, y, zz) for zz in z for x, y in ((0, 0), (c.w, 0), (c.w, c.h), (0, c.h))]
    grade = "1" if g == 1 else f"((0.5 0.5 {g})(0.5 0.5 {1 / g:.9g}))"
    hexes = [f"  hex ({' '.join(str(4 * i + k) for k in (0, 1, 2, 3, 4, 5, 6, 7))}) {zone} ({nx} {ny} {nz}) simpleGrading ({grade} {grade} 1)" for i, (zone, nz) in enumerate((("", n1), ("porous", n2)))]
    side = lambda i: " ".join(f"({4 * i + a} {4 * i + b} {4 * i + b + 4} {4 * i + a + 4})" for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)))  # noqa: E731
    files = {k: t for k, t in base.files.items() if not k.startswith("system/controlDict") and not k.startswith("system/blockMesh")}
    k0, om = 1.5 * (0.05 * u) ** 2, math.sqrt(1.5) * 0.05 * u / (0.09 ** 0.25 * 0.07 * 2 * c.w * c.h / (c.w + c.h))
    for f in ("0/U", "0/k", "0/omega"):
        t = files[f]
        t = t.replace(f"volumetricFlowRate {c.mdot / c.rho:.9g}", f"volumetricFlowRate {c.mdot / c.n / c.rho:.9g}")
        files[f] = t
    if not porous:
        files["constant/fvOptions"] = of.foam_header("fvOptions")
    files["system/blockMeshDict"] = (of.foam_header("blockMeshDict") + "scale 1;\nvertices\n(\n" + "\n".join(f"  ({a:.9g} {b:.9g} {d:.9g})" for a, b, d in v) + "\n);\nblocks\n(\n" + "\n".join(hexes)
                                     + f"\n);\nboundary\n(\n  walls {{ type wall; faces ({side(0)} {side(1)}); }}\n  inlet {{ type patch; faces ((0 3 2 1)); }}\n  outlet0 {{ type patch; faces ((8 9 10 11)); }}\n);\n")
    plane = lambda n, zz, op, what: (f"  {n} {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 10; log false; writeFields false; regionType sampledSurface; name {n}; "  # noqa: E731
                                     f"operation {op}; fields ({what});\n    sampledSurfaceDict {{ type plane; point (0 0 {zz:.9g}); normal (0 0 1); interpolate true; }} }}")
    files["system/controlDict"] = (of.foam_header("controlDict") + "application simpleFoam;\nstartFrom latestTime;\nstartTime 0;\nstopAt endTime;\nendTime 4000;\ndeltaT 1;\nwriteControl timeStep;\nwriteInterval 1000;\n"
                                   "purgeWrite 1;\nwriteFormat binary;\nwritePrecision 9;\nrunTimeModifiable true;\nfunctions\n{\n" + "\n".join(plane(f"p{i}", zz, "areaAverage", "p") for i, zz in enumerate((1e-6, c.L_open, c.L_open + 0.5 * (c.L - c.L_open)))) + "\n}\n")
    stages = [of.Stage(["blockMesh"]), of.Stage(["checkMesh"]), of.Stage(["decomposePar"]), of.Stage(["simpleFoam"], parallel=True, solver=True)]
    return of.Case("ring_branch", files, stages, nx * ny * (n1 + n2), 4000.0, 1.0, meta=dict(kind="ring_branch", ring=vars(c), mesh=mesh, porous=porous, k=k0, omega=om))


def run(folder):
    c, out = mc.SQUARE_RING, {}
    m0 = c.mdot / c.n
    for mesh in MESHES:
        for porous in (True, False):
            d = Path(folder) / f"{mesh}_{'porous' if porous else 'open'}"
            if not d.exists():
                of.write_case(branch(c, mesh, porous), d)
            if of.status(d)["state"] != "finished":
                of.run(d, nprocs=4)
            h = [np.array(of.history(d, f"p{i}"))[:, 1] * c.rho for i in range(3)]
            job = of.status(d)
            hand = c.friction_dp(m0) * (1 - c.L_open / c.L) + (c.porous_dp(m0) if porous else 0.0)
            out[f"{mesh}_{'porous' if porous else 'open'}"] = dict(cells=job["cells"], iterations=job["time"], converged=job.get("converged", False), inlet=float(h[0][-1]), start=float(h[1][-1]), middle=float(h[2][-1]),
                                                                  moved=float(np.ptp(h[1][-20:])), hand=hand)
            print(mesh, porous, out[f"{mesh}_{'porous' if porous else 'open'}"], flush=True)
    STORE.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", metavar="DIR")
    a = ap.parse_args()
    if a.run:
        run(a.run)
    print(f"{'kPa':28s}{'port':>8s}{'entry':>8s}{'open':>8s}{'profile':>8s}{'porous':>8s}{'sum':>8s}{'gap':>8s}")
    for f in RUNS:
        p, gap = parts(json.loads((ROOT / f"data/verification/manifold_ring/cfd/{f}.json").read_text(encoding="utf-8")))
        print(f"{f:28s}" + "".join(f"{v / 1e3:8.2f}" for v in (*p.values(), sum(p.values()), gap)))
    h = thin_layer(mc.SQUARE_RING)
    print(f"\nporous part by hand with its wall layer ({h['displacement'] * 1e6:.0f} um thick): {h['drop'] / 1e3:.1f} kPa. Formula of the case: {h['formula'] / 1e3:.1f} kPa")
    if STORE.exists():
        print("\none branch by itself, second part of it, kPa: calculated, by hand, difference")
        for k, r in json.loads(STORE.read_text(encoding="utf-8")).items():
            print(f"{k:22s}{r['cells']:9d} cells {r['start'] / 1e3:9.2f}{r['hand'] / 1e3:9.2f}{(r['start'] - r['hand']) / 1e3:+8.2f}")


if __name__ == "__main__":
    main()
