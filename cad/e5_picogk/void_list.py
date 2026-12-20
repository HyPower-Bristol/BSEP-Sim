"""Itemise enclosed voids (powder traps) of a full-resolution chamber mesh at a given voxel: location, volume, extent.
  ~/.venvs/ahtr-cad/bin/python cad/e5_picogk/void_list.py OPT [VOXEL_MM] [--json OUT]"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

import checks as CK


def main():
    opt = sys.argv[1]; vox = float(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else 0.12
    V, F = CK.load_stl(Path.home() / f"picogk-builds/e5/out_full/E5_{opt}_chamber.stl")
    V, F, rep = CK.repair(V, F, verbose=False)
    solid, origin = CK.voxelise(V, F, vox, pad=6)
    lab, n = ndimage.label(~solid)
    ext = lab[0, 0, 0]
    sizes = np.bincount(lab.ravel(), minlength=n + 1)
    ids = [i for i in range(1, n + 1) if i != ext]
    ids.sort(key=lambda i: -sizes[i])
    objs = ndimage.find_objects(lab)
    rows = []
    for i in ids:
        sl = objs[i - 1]
        lo = origin + np.array([s.start for s in sl]) * vox; hi = origin + np.array([s.stop for s in sl]) * vox
        c = 0.5 * (lo + hi)
        rows.append(dict(volume_mm3=round(float(sizes[i] * vox ** 3), 4), voxels=int(sizes[i]), centre_mm=c.round(2).tolist(),
                         r_mm=round(float(np.hypot(c[0], c[1])), 2), az_deg=round(float(np.degrees(np.arctan2(c[1], c[0])) % 360), 1),
                         extent_mm=(hi - lo).round(2).tolist()))
    out = dict(option=opt, voxel_mm=vox, count=len(rows), total_volume_mm3=round(sum(r["volume_mm3"] for r in rows), 4), voids=rows)
    print(json.dumps(out, indent=1))
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
