# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tasks on an STL file of the user (docs/models/stl-check.md). The files are those uploaded to data/uploads/stl.

  stl_files   {files: [name]}
  stl_check   params {name, build?, unit?, limits?: {height, overhang_deg, min_wall, min_channel}}: the result of cad/stl_check.py
  stl_geometry  params {name, axis?, unit?, injector?, step?}: the result of cad/stl_geometry.py with the comparison to the open design, both tables as CSV text, and the
                channel sizes as a cooling block
  stl_contour   the same params: the contour written to data/uploads/contour and read by contour_import, whose answer has the chamber for the design
"""
from __future__ import annotations

from bsep_sim.server import inputs


def _file(p):
    from bsep_sim.server.wiring import upload_path
    f = upload_path("stl", p.get("name"))
    if f.suffix.lower() != ".stl":
        raise inputs.InputError([dict(path="name", message="an STL file")])
    return f


def stl_files(cfg, p, ctx):
    from bsep_sim.cad.stl_check import limits
    from bsep_sim.server.wiring import _upload_dir
    d = _upload_dir("stl")
    return dict(task="stl_files", files=sorted(f.name for f in d.glob("*") if f.suffix.lower() == ".stl") if d.is_dir() else [], limits=limits())


def stl_check(cfg, p, ctx):
    from bsep_sim.cad import stl_check as sc
    from bsep_sim.engine.wall_limit import design_limits
    f, lim = _file(p), p.get("limits") or {}
    if not isinstance(lim, dict) or set(lim) - set(sc.limits()) or any(isinstance(v, bool) for v in lim.values()):
        raise inputs.InputError([dict(path="limits", message="one of " + ", ".join(sc.limits()))])
    own = (design_limits(cfg).get("roof_min") or {}).get("min")      # the design's print limit, unless one is typed
    if own is not None:
        lim = dict({"overhang_deg": own}, **lim)
    ctx.progress(0.1, "measuring the mesh")
    try:
        r = sc.check(f, p.get("build", "+z"), p.get("unit", "mm"), lim)
    except ValueError as e:
        raise inputs.InputError([dict(path="name", message=str(e))]) from e
    return dict(r, task="stl_check")


def _read(p):
    from bsep_sim.cad import stl_geometry as sg
    step = p.get("step", 1.0)
    if isinstance(step, bool) or not isinstance(step, (int, float)):
        raise inputs.InputError([dict(path="step", message="a number")])
    try:
        return sg.read(_file(p), p.get("axis", "auto"), p.get("unit", "mm"), p.get("injector", "auto"), float(step))
    except ValueError as e:
        raise inputs.InputError([dict(path="name", message=str(e))]) from e


def stl_geometry(cfg, p, ctx):
    from bsep_sim.cad import stl_geometry as sg
    ctx.progress(0.1, "cutting the mesh")
    d = _read(p)
    ctx.progress(0.8, "comparing with the design")
    try:
        d["against"] = sg.compare(d, cfg)
    except ValueError as e:                                     # a design that cannot be worked out yet
        d["against"] = []
        d["flags"].append(f"NOT CHECKED against the design: {e}")
    return dict(d, task="stl_geometry", contour_csv=sg.contour_csv(d), channels_csv=sg.channels_csv(d) if d["counts"] else None, cooling=sg.sizes(d))


def stl_contour(cfg, p, ctx):
    from bsep_sim.cad import stl_geometry as sg
    from bsep_sim.server import wiring
    d = _read(p)
    up = wiring.save_upload_kind("contour", d["file"].rsplit(".", 1)[0] + "_from_stl.csv", sg.contour_csv(d).encode())
    return dict(wiring.contour_import(cfg, dict(file=up["name"], unit="mm"), ctx), task="stl_contour")


TASKS = dict(stl_files=stl_files, stl_check=stl_check, stl_geometry=stl_geometry, stl_contour=stl_contour)
DESCRIPTIONS = dict(stl_geometry="contour and cooling channels read back from an STL file", stl_contour="the contour of an STL file as the chamber of the design",
                    stl_files="STL files sent to the app", stl_check="print check of an STL file: closed mesh, height, overhang, walls, gaps and trapped powder")
