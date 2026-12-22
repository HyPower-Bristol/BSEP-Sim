# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep printcheck`: print check of any STL file (docs/models/stl-check.md). Exit code 0 when every check passes, 1 when one fails or could not be made."""
from __future__ import annotations

import json
from pathlib import Path


def add_cli(sub):
    p = sub.add_parser("printcheck", help="print check of any STL file: closed mesh, height, overhang, thinnest wall, narrowest gap and trapped powder")
    p.add_argument("stl", help="STL file, binary or text")
    p.add_argument("--build", default="+z", choices=("+x", "-x", "+y", "-y", "+z", "-z"), help="build direction in the file, plate at the low end. Write a negative one as --build=-z")
    p.add_argument("--unit", default="mm", choices=("mm", "cm", "m", "inch"), help="unit of the file, which an STL does not hold (default mm)")
    p.add_argument("--wall", type=float, default=None, metavar="MM", help="thinnest wall the printer makes (default 0.8)")
    p.add_argument("--gap", type=float, default=None, metavar="MM", help="narrowest gap that powder leaves (default 1)")
    p.add_argument("--overhang", type=float, default=None, metavar="DEG", help="lowest angle from horizontal without support (default 45)")
    p.add_argument("--height", type=float, default=None, metavar="MM", help="build height of the printer (default 300)")
    p.add_argument("--json", default=None, metavar="FILE", help="write the whole result")


def cli_main(a):
    from bsep_sim.cad import stl_check as sc
    r = sc.check(a.stl, a.build, a.unit, dict(min_wall=a.wall, min_channel=a.gap, overhang_deg=a.overhang, height=a.height))
    print(f"{r['file']}, {r['triangles']} triangles, {' x '.join(f'{v:.1f}' for v in r['size'])} mm in build {r['build']}" + (f", {r['volume_mm3'] / 1000:.2f} cm3" if r["volume_mm3"] else ""))
    for c in r["checks"]:
        print(f"  {c['state'] if c['ok'] else c['state'].upper():16s} {c['name']}: {'-' if c['value'] is None else c['value']}" + ("" if c["limit"] is None else f"  limit {c['limit']}") + f"\n{'':19s}{c['note']}")
    print("\n  build  height mm  overhang mm2")
    for b in r["builds"]:
        print(f"  {b['build']:5s} {b['height']:10.1f} {b['overhang_mm2']:13.1f}")
    for f in r["flags"]:
        print(f"  {f}")
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1, default=float) + "\n", encoding="utf-8")
    return 0 if r["ok"] else 1
