# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep printcheck`: print check of any STL file (docs/models/stl-check.md). Exit code 0 when every check passes, 3 when one fails, 1 when none fails and one could not be made.
`bsep readstl`: contour and channels of a chamber from its STL file (docs/models/stl-geometry.md)."""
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
    p.add_argument("--overhang", type=float, default=None, metavar="DEG", help="lowest angle from horizontal without support (default 35, an overhang of 55 from vertical)")
    p.add_argument("--height", type=float, default=None, metavar="MM", help="build height of the printer (default 300)")
    p.add_argument("--json", default=None, metavar="FILE", help="write the whole result")

    p = sub.add_parser("readstl", help="read the hot-wall contour and the cooling channels of a chamber back from its STL file")
    p.add_argument("stl", help="STL file of the chamber, liner or jacket")
    p.add_argument("--axis", default="auto", choices=("auto", "x", "y", "z"), help="engine axis in the file (default: the longest side)")
    p.add_argument("--injector", default="auto", choices=("auto", "low", "high"), help="end of the axis where the injector sits (default: where the bore changes least)")
    p.add_argument("--unit", default="mm", choices=("mm", "cm", "m", "inch"), help="unit of the file (default mm)")
    p.add_argument("--step", type=float, default=1.0, metavar="MM", help="distance between two cuts (default 1)")
    p.add_argument("--compare", default=None, metavar="CONFIG", help="design to put beside it")
    p.add_argument("-o", "--out", default=None, metavar="FOLDER", help="write contour.csv, channels.csv and result.json")


def read_main(a):
    from bsep_sim.cad import stl_geometry as sg
    d = sg.read(a.stl, a.axis, a.unit, a.injector, a.step)
    k = [r for r in d["rows"] if r["n_channels"]]
    print(f"{d['file']}: {len(d['rows'])} cuts along {d['axis']}, throat radius {d['throat']['r_mm']:.3f} mm, length {d['length']:.1f} mm, " + (f"{' and '.join(map(str, d['counts']))} channels" if k else "no channels"))
    cols = [("x_mm", "x mm"), ("r_hot_wall_mm", "hot wall"), ("liner_t_mm", "liner"), ("width_circ_mm", "width"), ("height_mm", "height"), ("helix_deg", "helix deg"), ("n_channels", "number")]
    print("  " + "".join(f"{n:>11s}" for _, n in cols))
    for r in d["rows"][::max(1, len(d["rows"]) // 14)]:
        print("  " + "".join(f"{'-' if r[c] is None else r[c] if isinstance(r[c], int) else format(r[c], '.3f'):>11}" for c, _ in cols))
    if a.compare:
        from bsep_sim.engine import io
        d["against"] = sg.compare(d, io.load(a.compare))
        print("\nfile less design\n  " + f"{'':34s}{'mean':>9s}{'largest':>9s}   at x mm")
        for r in d["against"]:
            print(f"  {r['label']:34s}{r['mean']:9.3f}{r['worst']:9.3f}{r['at_x']:10.1f}")
    for f in d["flags"]:
        print(f"  {f}")
    if a.out:
        o = Path(a.out)
        o.mkdir(parents=True, exist_ok=True)
        (o / "contour.csv").write_text(sg.contour_csv(d), encoding="utf-8")
        if k:
            (o / "channels.csv").write_text(sg.channels_csv(d), encoding="utf-8")
        (o / "result.json").write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
        print(f"written to {o}")
    return 0


def cli_main(a):
    if a.cmd == "readstl":
        return read_main(a)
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
    return 0 if r["ok"] else 3 if any(c["state"] == "fail" for c in r["checks"]) else 1
