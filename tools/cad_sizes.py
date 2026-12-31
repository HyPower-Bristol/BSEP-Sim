# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build one part of the demo engine, or of another config, at several voxel sizes and print the time, the file size, the memory and the checks of each, for the forecast in
bsep_sim/cad/tree.py. On GitHub each line is also a note on the run. Usage: python tools/cad_sizes.py PART[+FEATURE...][@CONFIG] VOXEL [VOXEL ...]"""
import sys
import tempfile
from pathlib import Path

import yaml

from bsep_sim.cad import tree
from bsep_sim.engine import io

MARKS = [dict(text="BSEP-SIM", place="chamber", mode="raised", size=0.012, station=0.5, angle=118.0, tilt=-90.0),
         dict(text="3 KN LOX/IPA", place="nozzle", mode="raised", size=0.006, station=0.6, angle=270.0), dict(text="BSEP", place="flange", mode="cut", size=0.005, angle=90.0)]
FEATURES = dict({k: dict(mount=dict(type=k)) for k in ("lugs", "struts", "gimbal", "trunnion")}, **{k: dict(isogrid=dict(pattern=k)) for k in ("iso", "ortho", "diamond", "hex")},
                marks=dict(engraving=dict(marks=MARKS)), ribs=dict(body=dict(ribs={}, scallop=0.004)),
                small=dict(fittings=dict(inlet=dict(size="1/4", thread="NPT"), outlet=dict(size="1/4", thread="BSPP"))),
                mixed=dict(fittings=dict(inlet=dict(size="1/2", thread="NPT"), outlet=dict(size="3/8", thread="BSPP"))))


def main(what, *voxels):
    names, _, design = what.partition("@")
    part, *features = names.split("+")
    config = yaml.safe_load(Path(design or "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    for f in features:
        config.update(FEATURES[f])
    path = Path(tempfile.mkdtemp()) / "cad_sizes.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    ok = True
    for v in map(float, voxels):
        r = tree.build_node(io.load(path), part, voxel=v)
        bad = [f"{c['name']} {c['value']}" for c in r["checks"] if c["state"] == "fail"]
        ok = ok and not bad
        o = r["overhang"] or {}
        print(f"::notice title={what} {v:g}::{r['seconds']:.0f} s in all, {r['build_seconds']:.0f} s to mesh, {r.get('triangles')} triangles, {(r.get('peak_bytes') or 0) / 1e9:.2f} GB, "
              f"{r['volume_mm3']:.0f} mm3, overhang {o.get('significant_mm2')} mm2 and {o.get('ignored_narrow_mm2')} mm2 in patches under 0.6 mm wide, failed: {'; '.join(bad) or 'none'}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
