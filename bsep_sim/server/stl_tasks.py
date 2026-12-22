# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tasks on an STL file of the user (docs/models/stl-check.md). The files are those uploaded to data/uploads/stl.

  stl_files   {files: [name]}
  stl_check   params {name, build?, unit?, limits?: {height, overhang_deg, min_wall, min_channel}}: the result of cad/stl_check.py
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
    f, lim = _file(p), p.get("limits") or {}
    if not isinstance(lim, dict) or set(lim) - set(sc.limits()) or any(isinstance(v, bool) for v in lim.values()):
        raise inputs.InputError([dict(path="limits", message="one of " + ", ".join(sc.limits()))])
    ctx.progress(0.1, "measuring the mesh")
    try:
        r = sc.check(f, p.get("build", "+z"), p.get("unit", "mm"), lim)
    except ValueError as e:
        raise inputs.InputError([dict(path="name", message=str(e))]) from e
    return dict(r, task="stl_check")


TASKS = dict(stl_files=stl_files, stl_check=stl_check)
DESCRIPTIONS = dict(stl_files="STL files sent to the app", stl_check="print check of an STL file: closed mesh, height, overhang, walls, gaps and trapped powder")
