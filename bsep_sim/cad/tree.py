# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The model tree of parts. Each node builds from the design config on its own (PicoGK, bsep_sim/cad/picogk) and has its own checks;
a node's `needs` lists what its own build assumes about the others (shared parameters), not a build order.

  simple            coupon_ring   channel ring at the injector end, compared with the test-print coupon
                    plate         flat plate: disc with centre bore and bolt circle
  engine            chamber       jacket from the injector face to the throat: channels, the 9 -> 18 split, hot-wall finish tag
                    nozzle        jacket from the throat to the exit plane
                    head_ring     outlet manifold at the injector end (collects the 18 channels), outlet bore through the flange
                    exit_ring     inlet manifold at the nozzle end (feeds the 9 channels), inclined tapped inlet boss
                    flange        chamber flange: disc, piston bore, bolt circle, outlet bore
                    assembly      the five bodies above carved together
The compiled kernel goes to BSEP_CAD_BUILD (default ~/picogk-builds/bsep). Full-resolution meshes and their result JSON go to
BSEP_CAD_OUT (default: the "out" folder inside the build directory).
"""
from __future__ import annotations

import hashlib
import json
import os
import numpy as np
import math
import time
from dataclasses import dataclass
from pathlib import Path

from bsep_sim.cad import build as _build
from bsep_sim.cad import checks as _checks
from bsep_sim.cad import params as _params

OUT = Path(os.environ.get("BSEP_CAD_OUT") or _build.BUILD / "out")


@dataclass(frozen=True)
class Node:
    name: str
    group: str
    label: str
    kind: str                 # builder part name in the C# generator
    voxel: float              # mm, default build resolution
    what: str
    window: tuple | None = None
    tag: str | None = None
    machined: bool = False    # machined, not printed: overhang is informational
    support: tuple = ()       # neighbours the part sits on while printing: meshed with it, inside its box, for the overhang check


NODES = [
    Node("coupon_ring", "simple", "Channel coupon ring", "coupon_ring", 0.1, "18 channels at the injector end, 20 mm tall: the test-print chamber section", window=(0.01, 20.01)),
    Node("plate", "simple", "Flat plate", "plate", 0.1, "disc with centre bore and bolt circle (the flange blank)"),
    Node("chamber", "engine", "Chamber jacket", "jacket_chamber", 0.2, "injector face to throat: liner, helical channels, the 9 to 18 split, finished hot-wall tag", tag="finish"),
    Node("nozzle", "engine", "Nozzle jacket", "jacket_nozzle", 0.2, "throat to exit plane: liner and 9 channels", support=("jacket_chamber",)),
    Node("head_ring", "engine", "Head manifold", "head_ring", 0.2, "outlet ring at the injector end and its bore through the flange", support=("flange", "jacket_chamber")),
    Node("exit_ring", "engine", "Inlet manifold", "exit_ring", 0.2, "inlet ring at the nozzle end and the inclined tapped boss", support=("jacket_nozzle",)),
    Node("flange", "engine", "Flange", "flange", 0.15, "chamber flange: disc, piston bore, bolt circle, outlet bore"),
    Node("injector_base", "injector", "Injector base plate", "injector_base", 0.1, "machined 316L plate, E4 heritage design (cad/e5_picogk Injector.cs)", machined=True),
    Node("injector_mid", "injector", "Injector mid plate", "injector_mid", 0.1, "machined 316L plate, E4 heritage design", machined=True),
    Node("injector_top", "injector", "Injector top plate", "injector_top", 0.1, "machined 316L plate, E4 heritage design", machined=True),
    Node("assembly", "engine", "Engine assembly", "assembly", 0.25, "all printed bodies carved together; height and fit checks"),
]
BY_NAME = {n.name: n for n in NODES}


def tree():
    """The tree as plain data for the UI."""
    return dict(version=_params.VERSION, nodes=[dict(name=n.name, group=n.group, label=n.label, voxel_mm=n.voxel, what=n.what) for n in NODES],
                groups=[dict(name="simple", label="Simple parts"), dict(name="engine", label="Engine"), dict(name="injector", label="Injector plates")])


def _stamp(cfg_name, phash, node, voxel, window):
    return f"{cfg_name}_{phash}_{node.name}_{voxel:g}" + (f"_{window[0]:g}-{window[1]:g}" if window else "")


def wall_row(P, node):
    """Thinnest wall by construction (liner and closeout from the wall tables, ring shell from the parameters). The mesh is not measured for wall thickness."""
    w = P["wall"]
    if node.kind in ("jacket_chamber", "jacket_nozzle", "coupon_ring"):
        v, what = min(min(w["t"]), w["clo"]), "liner and closeout along the wall normal"
    elif node.kind in ("head_ring", "exit_ring"):
        v, what = P["defaults"]["ring_wall"], "manifold ring shell"
    else:
        return None
    lim = P["limits"]["min_wall"]
    return dict(name="min wall mm (by construction)", value=round(float(v), 3), limit=lim, ok=bool(v >= lim - 1e-9), note=what + "; from the parameters, not measured on the mesh")


def liner_row(P, node, stl, ctx=None, voxel=0.2):
    """Mesh-measured liner (shortest distance from the hot wall to any channel surface), the floor-curvature acceptance check. Throat window for the assembly,
    the whole part (1.5 mm clear of the cut faces) for the jackets. Fails below the 0.8 mm minimum wall."""
    w, zc0 = P["wall"], P["frame"]["zc0"]
    xt = w["x_throat_c"]
    if node.kind == "assembly":
        z0, z1, what = zc0 + xt - 15.0, zc0 + xt + 15.0, "throat window, x_c throat -15 to +15 mm"
    elif node.kind == "jacket_chamber":
        z0, z1, what = zc0 + 1.5, zc0 + xt - 1.5, "whole part"
    elif node.kind == "jacket_nozzle":
        z0, z1, what = zc0 + xt + 1.5, zc0 + w["L"] - 1.5, "whole part"
    else:
        return None
    ctx and ctx.progress(0.85, "liner thickness on the mesh")
    r = _checks.liner_check(stl, P, z0, z1)
    lim = P["limits"]["min_wall"]
    worst = min(r["by_band"], key=lambda b: b[1])
    rows = [dict(name="min liner mm (mesh)", value=round(r["min"], 4), limit=lim, ok=bool(r["min"] >= lim), note=f"{what}; tools/e5_channel_floor.py min_liner on {r['n']} bore points, 1 % quantile {r['p1']:.4f}, median {r['median']:.4f}; thinnest 10 mm band from z = {worst[0]} mm: {worst[1]:.4f}")]
    ctx and ctx.progress(0.9, "rib and closeout on the mesh")
    sp = w["split"]
    cb = 1.0 / math.sqrt(1.0 + float(np.interp(sp["x_c"], w["z"], w["tb"])) ** 2)
    nose = (zc0 + sp["x_c"] - 1.0, zc0 + sp["x_c"] + sp["L"] * cb + 1.0)      # the divider between the two branches grows from its rounded tip (rn) over L along the channel
    q = _checks.wall_check(stl, P, z0, z1, n_band=300, nose=nose)
    tol = 0.5 * voxel                                  # each of the two faces of a rib is placed to within half a voxel
    for key, label, lm in (("rib", "min rib mm (mesh)", 0.8), ("closeout", "min closeout mm (mesh)", 0.8)):
        a = q[key]
        if a is None:
            continue
        extra = f"; lowest {q['rib_lowest']} (mm, z), {q['rib_under_0.8']} samples under 0.8" if key == "rib" else ""
        rows.append(dict(name=label, value=round(a["min"], 4), limit=lm, ok=bool(a["min"] >= lm - tol),
                         note=f"{what}; ray from {a['n']} sampled channel faces along the inward normal to the first surface, 1 % quantile {a['p1']:.3f}, median {a['median']:.3f}; passes at half a voxel ({tol:g} mm) under the limit, which is the placement accuracy of two voxel faces{extra}"))
    if q.get("nose"):
        nz = q["nose"]
        rows.append(dict(name="split nose rib mm (mesh)", value=round(nz["min"], 4), limit=None, ok=True,
                         note=f"informational: divider tip of the 8 to 16 split, z {nz['z'][0]:.1f} to {nz['z'][1]:.1f} mm; it grows from the {2 * sp['rn']:g} mm rounded tip, so it is under 0.8 mm for its first stretch by the split shape of tools/e5_channel_split.py; excluded from the rib row above"))
    return dict(rows=rows, detail=dict(liner=r, wall=q))


def build_node(cfg, name, *, voxel=None, window=None, force=False, deep=False, ctx=None, over=None, recheck=False):
    """Build one node from a config (path or EngineConfig) and check it. Returns the result dict (also written next to the mesh)."""
    node = BY_NAME[name]
    voxel = float(voxel or node.voxel)
    window = tuple(window) if window else node.window
    t0 = time.time()
    ctx and ctx.progress(0.02, "parameters from the config")
    P = _params.build_params(cfg, **(over or {}))
    blob = json.dumps(P, separators=(",", ":")).encode()
    phash = hashlib.sha256(blob + str(_params.VERSION).encode() + _build.source_hash().encode()).hexdigest()[:10]
    d = OUT / _stamp(P["name"], phash, node, voxel, window)
    d.mkdir(parents=True, exist_ok=True)
    pj = d / "params.json"
    pj.write_bytes(blob)
    res_f = d / "result.json"
    if res_f.exists() and not force and not recheck:
        r = json.loads(res_f.read_text())
        if not deep or r.get("deep"):
            r["cached"] = True
            return r
    ctx and ctx.progress(0.05, f"building {node.label} at {voxel:g} mm voxels")
    rep = _build.run_part(pj, node.kind, d, voxel=voxel, window=window, ctx=ctx, reuse=recheck)
    ctx and ctx.progress(0.80, "print checks")
    limits = dict(height=P["limits"]["height"], overhang_deg=P["limits"]["overhang_deg"], min_wall=P["limits"]["min_wall"])
    oh_stl, oh_note = None, ""
    if node.support:
        ctx and ctx.progress(0.7, "meshing with the neighbours it sits on")
        sr = _build.run_part(pj, node.kind, d, voxel=voxel, with_parts=node.support, ctx=ctx, reuse=recheck)
        oh_stl, oh_note = sr["stl"], "overhang measured with " + ", ".join(node.support) + " in place"
    chk = _checks.check(rep, limits, oh_stl=oh_stl, oh_note=oh_note, machined=node.machined)
    out = dict(node=name, label=node.label, config=P["name"], params_hash=phash, params_json=str(pj), voxel_mm=voxel, window=window, stl=rep["stl"], volume_mm3=rep["volume_mm3"],
               bbox=chk["bbox"], topology=rep.get("topology"), checks=chk["rows"], overhang=chk["overhang"], ok=chk["ok"], build_seconds=rep["seconds"], cached=False)
    if node.kind == "assembly":
        add = P["defaults"]["base_h"] + P["defaults"]["stock_h"]
        for c in out["checks"]:
            if c["name"].startswith("build height"):
                c["value"] = round(c["value"] + add, 2)
                c["ok"] = bool(c["value"] <= c["limit"])
                c["note"] += f"; plus {P['defaults']['base_h']:g} mm sacrificial base and {P['defaults']['stock_h']:g} mm stock"
        out["ok"] = all(c["ok"] for c in out["checks"])
    lr = liner_row(P, node, rep["stl"], ctx, voxel)
    if lr:
        out["checks"] += lr["rows"]
        out["liner"] = lr["detail"]
        out["ok"] = out["ok"] and all(c["ok"] for c in lr["rows"])
    wr = wall_row(P, node)
    if wr:
        out["checks"].append(wr)
    if voxel > node.voxel + 1e-9:
        out["coarse"] = True
        for c in out["checks"]:
            if c["name"].startswith("overhang"):
                c["note"] += f"; built at {voxel:g} mm, coarser than this node's {node.voxel:g} mm: the 45 deg faces carry voxel noise, so the overhang row is not reliable"
    if node.tag:
        ctx and ctx.progress(0.9, f"building the {node.tag} tag body")
        tr = _build.run_part(pj, node.kind, d, voxel=voxel, tag=node.tag, ctx=ctx)
        out["tags"] = {node.tag: dict(stl=tr["stl"], volume_mm3=tr["volume_mm3"], z_c=P["finish"]["z_c"], skin_mm=P["finish"]["skin"])}
    out["seconds"] = round(time.time() - t0, 1)
    res_f.write_text(json.dumps(out, indent=1))
    ctx and ctx.progress(1.0, "done")
    return out
