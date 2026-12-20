# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""3-D print check of the channel split (tools/print_split.py shape: unrolled level set warped onto the contour), config-driven.
Builds the split's solid as print_split does, then reads the down-facing triangles of the world mesh (build direction +x): smallest angle
from horizontal per triangle, and the area under 45, 40 and 35 degrees. Triangle angles at creases read a few degrees either way (the
mesher), so the result is a screen, as in cad/print_coupons/README.md. The helix is held at its value at the split.
Usage: python tools/e5_split_check.py <config.yaml> [x_lo x_hi] [edge_mm]"""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import print_split as ps  # noqa: E402


def analyse(full):
    m = full.to_mesh()
    V = np.asarray(m.vert_properties)[:, :3]
    F = np.asarray(m.tri_verts)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    n = np.cross(b - a, c - a)
    area = 0.5 * np.linalg.norm(n, axis=1)
    n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
    bed = np.maximum.reduce([a[:, 2], b[:, 2], c[:, 2]]) < 1e-3          # the coupon's flat bottom is the build plate, not an overhang
    down = (n[:, 2] < 0) & ~bed
    ang = np.degrees(np.arccos(np.clip(-n[:, 2], -1, 1)))
    A = area[down].sum()
    out = dict(down_area_mm2=float(A))
    for lim in (45, 40, 35, 30):
        out[f"area_under_{lim}_mm2"] = float(area[down & (ang < lim)].sum())
        out[f"frac_under_{lim}"] = float(area[down & (ang < lim)].sum() / A)
    out["min_angle_deg"] = float(ang[down].min())
    cen = (a + b + c) / 3
    j = np.where(down)[0][np.argsort(ang[down])[:20]]
    out["lowest_20"] = [dict(angle=round(float(ang[i]), 1), x_mm=round(float(cen[i, 2] + ps.X_LO), 2), area=round(float(area[i]), 5)) for i in j]
    return out


def main():
    a = sys.argv[1:]
    cfg = a[0]
    x_lo, x_hi = (float(a[1]), float(a[2])) if len(a) >= 3 else (-40.0, -10.0)
    edge = float(a[3]) if len(a) >= 4 else 0.1
    (ROOT / "data/e5/channel_opt/split_check").mkdir(parents=True, exist_ok=True)
    ps.CFG, ps.PREFIX, ps.X_LO, ps.X_HI = cfg, "chk", x_lo, x_hi
    G0 = ps.geometry
    def geometry():
        G = G0()
        import yaml
        from bsep_sim.engine.analysis import analyze, build_channels
        from bsep_sim.engine.config import EngineConfig
        c = EngineConfig.model_validate(yaml.safe_load(open(ROOT / cfg)))
        r = analyze(c, run_regen=False)
        ch = build_channels(c.cooling[0], r.contour)
        G["helix"] = float(ch.helix(G["x0"] * 1e-3))
        print("helix at the split %.2f deg, x0 = %.2f mm, n = %d, fillet %.3f mm, clo %.2f mm" % (math.degrees(G["helix"]), G["x0"], G["n9"], G["fillet"], G["clo"]), flush=True)
        return G
    ps.geometry = geometry
    G, full = ps.build(edge)
    np.savez_compressed(ROOT / "data/e5/channel_opt/split_check" / (Path(cfg).stem + "_mesh.npz"), V=np.asarray(full.to_mesh().vert_properties)[:, :3], F=np.asarray(full.to_mesh().tri_verts))
    res = analyse(full)
    res.update(config=cfg, x0_mm=G["x0"], n_channels=G["n9"], edge_mm=edge)
    print(json.dumps(res, indent=1))
    out = ROOT / "data/e5/channel_opt/split_check" / (Path(cfg).stem + ".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main()
