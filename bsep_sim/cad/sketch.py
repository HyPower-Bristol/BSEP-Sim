# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sizes for the drawings the Make pages make themselves (web/cae/js/vx_make.js). In a file of its own: a build of a part is found again by the source of
cad/mounts.py and cad/body.py (cad/tree.py), and a drawing does not change the part."""
from bsep_sim.cad import body, isogrid, mounts


def sketch(P, spec, mount, grid):
    """Sizes for the page's own drawings beside the 3-D view, mm: stations from the injector face, radii and angles about the axis as in the CAD frame."""
    f, head = P["flange"], P["parts"]["head_ring"]
    out = dict(zc0=P["frame"]["zc0"], flange=dict({k: f[k] for k in ("R", "t", "pcd", "bolt_d", "n", "phase")}, scallop=body.scallop_depth(P, spec)))
    if head["port"].get("z_face"):
        out["head"] = {k: head[k] for k in ("cavity", "shell", "voids", "solids", "port")}
        out["flange"]["boss"] = [*head["port"]["plug"][:2], f["solids"][0]["r"]]
    out["spec"] = dict(body=spec, mount=mount, isogrid=grid)      # with the values a short config leaves out
    lo, hi = body.limits(P)
    if spec.get("ribs") and hi - lo >= 10:
        L, blend = P["wall"]["L"], spec["fillet"] * 1e3
        out["ribs"] = [max(spec["ribs"]["start"] * L, lo + blend), min(spec["ribs"]["end"] * L, hi - blend)]
    if grid:
        out["grid"] = isogrid.extent(P, grid)
    if mount:
        out["mount"] = dict({k: v for k, v in mounts.layout(P, mount).items() if k != "notes"}, angles=mounts._angles(mount, mount["type"]), plate_R=mounts.plate_radius(P, mount))
    return out
