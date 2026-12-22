# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The model tree of parts. Each node builds from the design config on its own (PicoGK, bsep_sim/cad/picogk) and has its own checks;
a node's `needs` lists what its own build assumes about the others (shared parameters), not a build order.

  simple            coupon_ring   channel ring at the injector end, compared with the test-print coupon
                    plate         flat plate: disc with centre bore and bolt circle
  engine            chamber       jacket from the injector face to the throat: channels, the n -> 2n split if the config has one, hot-wall finish tag
                    nozzle        jacket from the throat to the exit plane
                    head_ring     outlet manifold at the injector end (collects every channel), outlet bore through the flange
                    exit_ring     inlet manifold at the nozzle end (feeds every channel), inclined tapped inlet boss
                    flange        chamber flange: disc, piston bore, bolt circle, outlet bore
                    assembly      the five bodies above carved together
  injector          face, posts   two machined plates of a coaxial swirl injector, an initial design from the injector output (injector.py)
The compiled kernel goes to BSEP_CAD_BUILD (default ~/picogk-builds/bsep). Full-resolution meshes and their result JSON go to
BSEP_CAD_OUT (default: the "out" folder inside the build directory), under the size limit of cache.py.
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
from bsep_sim.cad import cache as _cache
from bsep_sim.cad import checks as _checks
from bsep_sim.cad import flow as _flow
from bsep_sim.cad import injector as _injector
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
    Node("coupon_ring", "simple", "Channel coupon ring", "coupon_ring", 0.1, "the channels at the injector end, 20 mm tall: the test-print chamber section", window=(0.01, 20.01)),
    Node("plate", "simple", "Flat plate", "plate", 0.1, "disc with centre bore and bolt circle (the flange blank)"),
    Node("chamber", "engine", "Chamber jacket", "jacket_chamber", 0.2, "injector face to throat: liner, channels, their split if the config has one, finished hot-wall tag", tag="finish"),
    Node("nozzle", "engine", "Nozzle jacket", "jacket_nozzle", 0.2, "throat to exit plane: liner and channels", support=("jacket_chamber",)),
    Node("head_ring", "engine", "Head manifold", "head_ring", 0.2, "outlet ring at the injector end and its bore through the flange", support=("flange", "jacket_chamber")),
    Node("exit_ring", "engine", "Inlet manifold", "exit_ring", 0.2, "inlet ring at the nozzle end and the inclined tapped boss", support=("jacket_nozzle",)),
    Node("flange", "engine", "Flange", "flange", 0.15, "chamber flange: disc, piston bore, bolt circle, outlet bore"),
    Node("injector_face", "injector", "Injector face plate", "injector_face", 0.1, "initial design: fuel swirl stages, fuel manifold, seal grooves and ports, drawn from the injector output", machined=True),
    Node("injector_posts", "injector", "LOx post plate", "injector_posts", 0.1, "initial design: LOx posts, swirl stages and manifold, drawn from the injector output", machined=True),
    Node("assembly", "engine", "Engine assembly", "assembly", 0.25, "all printed bodies carved together; height and fit checks"),
]
BY_NAME = {n.name: n for n in NODES}


def tree():
    """The tree as plain data for the UI."""
    return dict(version=_params.VERSION, nodes=[dict(name=n.name, group=n.group, label=n.label, voxel_mm=n.voxel, what=n.what) for n in NODES],
                groups=[dict(name="simple", label="Simple parts"), dict(name="engine", label="Engine"), dict(name="injector", label="Injector, initial design")])


def _stamp(cfg_name, phash, node, voxel, window):
    return f"{cfg_name}_{phash}_{node.name}_{voxel:g}" + (f"_{window[0]:g}-{window[1]:g}" if window else "")


def _key(P, node, voxel, window):
    """(parameter blob, hash, build folder) of one build: a change of any parameter or of the generator source gives a new folder."""
    blob = json.dumps(P, separators=(",", ":")).encode()
    phash = hashlib.sha256(blob + str(_params.VERSION).encode() + _build.source_hash().encode()).hexdigest()[:10]
    return blob, phash, OUT / _stamp(P["name"], phash, node, voxel, window)


def _held(d):
    """The finished result in build folder d, or None (never built, cancelled, or its mesh is gone)."""
    try:
        r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return dict(r, cached=True) if Path(r["stl"]).is_file() else None


def held(cfg, voxel=None, P=None):
    """Results already built for this exact config, by node name: at `voxel`, else at each node's default resolution. Builds nothing."""
    P = P or _params.build_params(cfg)
    out = {}
    for n in NODES:
        r = _held(_key(P, n, float(voxel or n.voxel), n.window)[2])
        if r:
            out[n.name] = r
    return out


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
    e = w["ends"]
    if e and node.kind != "assembly":      # over the slots the closeout is open, and the ring that covers them is not part of this body
        lo, hi = z0, z1
        z0, z1 = max(z0, zc0 + e["head_z"] + 1.0), min(z1, zc0 + e["exit_floor"] - 1.0)
        what = "whole part" if (lo, hi) == (z0, z1) else "whole part except the slots into the ring"
    ctx and ctx.progress(0.85, "liner thickness on the mesh")
    r = _checks.liner_check(stl, P, z0, z1)
    lim = P["limits"]["min_wall"]
    worst = min(r["by_band"], key=lambda b: b[1])
    rows = [dict(name="min liner mm (mesh)", value=round(r["min"], 4), limit=lim, ok=bool(r["min"] >= lim), note=f"{what}; checks.liner_check on {r['n']} bore points, 1 % quantile {r['p1']:.4f}, median {r['median']:.4f}; thinnest 10 mm band from z = {worst[0]} mm: {worst[1]:.4f}")]
    ctx and ctx.progress(0.9, "rib and closeout on the mesh")
    noses = []
    for sp, side in ((w["split"], -1), (w["split_exit"], 1)):
        if sp:      # the divider between the two branches grows from its rounded tip (rn) over L along the channel, toward the injector (-1) or the exit (+1)
            cb = 1.0 / math.sqrt(1.0 + float(np.interp(sp["x_c"], w["z"], w["tb"])) ** 2)
            a, b = sorted((sp["x_c"] - side * 1.0, sp["x_c"] + side * (sp["L"] * cb + 1.0)))
            noses.append((zc0 + a, zc0 + b, 2 * sp["rn"]))
    q = _checks.wall_check(stl, P, z0, z1, n_band=300, noses=[n[:2] for n in noses])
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
        zt = ", ".join(f"{a:.1f} to {b:.1f}" for a, b in nz["z"])
        rows.append(dict(name="split nose rib mm (mesh)", value=round(nz["min"], 4), limit=None, ok=True,
                         note=f"informational: divider tip of the split, z {zt} mm; it grows from the {noses[0][2]:g} mm rounded tip, so it is under 0.8 mm for its first stretch by the split shape; excluded from the rib row above"))
    return dict(rows=rows, detail=dict(liner=r, wall=q))


def cover_rows(P, stl):
    """Check rows for hot wall with no rib or no coolant behind it, from checks.cover_check on the whole chamber."""
    q = _checks.cover_check(stl, P)
    at = lambda v: "x_c " + ", ".join(f"{a:g} to {b:g}" for a, b in v) + " mm" if v else "none"
    note = "sections of the mesh every 0.5 mm from the injector face, followed round a circle a quarter of the channel depth outside the liner"
    return [dict(name="hot wall with no ribs mm", value=round(q["no_rib_mm"], 1), limit=0.0, ok=q["no_rib_mm"] == 0.0,
                 note=f"{at(q['no_rib_at'])}; length where coolant runs on for a whole channel pitch ({q['pitch_deg']:.1f} deg) or more, widest {q['widest_void_deg']:.1f} deg; {note}"),
            dict(name="hot wall with no coolant mm", value=round(q["no_coolant_mm"], 1), limit=0.0, ok=q["no_coolant_mm"] == 0.0,
                 note=f"{at(q['no_coolant_at'])}; length where metal runs on for a whole channel pitch or more, widest {q['widest_metal_deg']:.1f} deg; the closed channel ends at the exit plane ({q['solid_end_mm']:.1f} mm) are allowed up to 2.5 mm; {note}")], q


def coolant_rows(P, stl):
    """Check rows for coolant that leaks through a wall and channels that do not connect the two rings, from flow.coolant_check on the whole chamber."""
    q = _flow.coolant_check(stl, P)
    note = f"void of the mesh followed on a {q['step']:g} mm grid with both port bores plugged, so a gap narrower than that can be missed"
    where = f"; way out near x, y, z = {q['leak_at']} mm" if q["leak_at"] else ""
    d = [P["parts"][k]["port"]["d"] for k in ("exit_ring", "head_ring")]
    return [dict(name="coolant sealed from gas and outside", value=q["sealed"], limit=True, ok=q["sealed"], note=note + where),
            dict(name="powder can leave (mm3 left behind)", value=q["stranded_mm3"], limit=0.0, ok=bool(q["joined"] and q["stranded_mm3"] == 0.0),
                 note=f"the way out of every channel is through the rings and their bores, {d[0]:.1f} mm and {d[1]:.1f} mm across; the two rings are " + ("" if q["joined"] else "not ")
                 + "connected through the channels; volume of any space neither ring reaches; " + note)], q


def passage_rows(P, node, stl, window=None):
    """Check rows for the number and the narrowest width of the channels, from flow.passages at 13 heights."""
    w, zc0 = P["wall"], P["frame"]["zc0"]
    lo, hi = {"assembly": (3.0, w["L"] - 6.0), "jacket_chamber": (3.0, w["x_throat_c"] - 3.0), "jacket_nozzle": (w["x_throat_c"] + 3.0, w["L"] - 6.0)}.get(node.kind, (None, None))
    if node.kind == "coupon_ring":
        lo, hi = window[0] + 3.0, window[1] - 3.0
        zc0 = -window[0]
    if lo is None:
        return [], None
    xt = w["x_throat_c"]
    at = np.unique(np.concatenate([np.linspace(lo, hi, 12), [xt] if lo < xt < hi else []]))
    for sp in (w["split"], w["split_exit"]):                  # where a channel divides, the count is between the two values
        if sp:
            at = at[np.abs(at - sp["x_c"]) > sp["L"] + 3.0]
    q = _flow.passages(stl, dict(P, frame=dict(P["frame"], zc0=zc0)), at + zc0)
    want = [w["n9"] * _branches(w, x) for x in at]
    bad = [f"{a['n']} at z = {a['z']:g} mm, {n} expected" for a, n in zip(q, want) if a["n"] != n]
    thin = min(q, key=lambda a: a["narrowest"])
    lim = P["limits"]["min_channel"]
    note = f"cut through the wall at {len(q)} heights on a 0.15 mm grid"
    return [dict(name="channels open at every height", value=not bad, limit=True, ok=not bad, note=("; ".join(bad) if bad else f"{want[0]} to {want[-1]} separate passages, as designed") + "; " + note),
            dict(name="narrowest channel mm (mesh)", value=thin["narrowest"], limit=lim, ok=bool(thin["narrowest"] >= lim - 0.15),
                 note=f"largest ball that fits in the channel, least value at z = {thin['z']:g} mm; the limit is the usual one for getting powder out; passes at one grid cell (0.15 mm) under it; " + note)], q


def _branches(w, x):
    lo, hi = w["split"], w["split_exit"]
    return w["branches"][0] if lo and x < lo["x_c"] else w["branches"][1] if hi and x > hi["x_c"] else 1


def build_node(cfg, name, *, voxel=None, window=None, force=False, deep=False, ctx=None, over=None, recheck=False):
    """Build one node from a config (path or EngineConfig) and check it. Returns the result dict (also written next to the mesh)."""
    node = BY_NAME[name]
    voxel = float(voxel or node.voxel)
    window = tuple(window) if window else node.window
    t0 = time.time()
    ctx and ctx.progress(0.02, "parameters from the config")
    P = _params.build_params(cfg, **(over or {}))
    if node.group == "injector" and P["injector"] is None:
        raise _params.CadInputError("the injector plates cannot be drawn: " + P["injector_note"])
    _cache.limit_bytes()                 # a wrong setting fails here, not after a long build
    blob, phash, d = _key(P, node, voxel, window)
    r = None if force or recheck else _held(d)
    if r and (not deep or r.get("deep")):
        _cache.used(d)
        return r
    _cache.start(d, config=P["name"], node=name, voxel_mm=voxel)
    try:
        return _make(P, node, d, blob, phash, voxel, window, ctx, t0, recheck)
    finally:
        _cache.used(d)                   # a cancelled or failed build is released too, so the size limit can remove it


def _make(P, node, d, blob, phash, voxel, window, ctx, t0, recheck):
    pj = d / "params.json"
    pj.write_bytes(blob)
    res_f = d / "result.json"
    res_f.unlink(missing_ok=True)        # a cancelled rebuild must not leave the old result beside a new mesh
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
    out = dict(node=node.name, label=node.label, config=P["name"], params_hash=phash, params_json=str(pj), voxel_mm=voxel, window=window, stl=rep["stl"], volume_mm3=rep["volume_mm3"],
               bbox=chk["bbox"], topology=rep.get("topology"), checks=chk["rows"], overhang=chk["overhang"], ok=chk["ok"], build_seconds=rep["seconds"], cached=False)
    if node.kind == "assembly":
        add = P["defaults"]["base_h"] + P["defaults"]["stock_h"]
        for c in out["checks"]:
            if c["name"].startswith("build height"):
                c["value"] = round(c["value"] + add, 2)
                c["ok"] = bool(c["value"] <= c["limit"])
                c["note"] += f"; plus {P['defaults']['base_h']:g} mm sacrificial base and {P['defaults']['stock_h']:g} mm stock"
        out["ok"] = all(c["ok"] for c in out["checks"])
    rows, q = passage_rows(P, node, rep["stl"], window)
    if rows:
        out["checks"] += rows
        out["passages"] = q
        out["ok"] = out["ok"] and all(c["ok"] for c in rows)
    lr = liner_row(P, node, rep["stl"], ctx, voxel)
    if lr:
        out["checks"] += lr["rows"]
        out["liner"] = lr["detail"]
        out["ok"] = out["ok"] and all(c["ok"] for c in lr["rows"])
    if node.kind == "assembly":
        ctx and ctx.progress(0.95, "ribs and coolant behind the hot wall")
        rows, out["cover"] = cover_rows(P, rep["stl"])
        ctx and ctx.progress(0.97, "following the coolant space")
        more, out["coolant"] = coolant_rows(P, rep["stl"])
        rows += more
        out["checks"] += rows
        out["ok"] = out["ok"] and all(c["ok"] for c in rows)
    if node.group == "injector":
        ctx and ctx.progress(0.9, "bores and ports on the mesh")
        rows = _injector.rows(P["injector"], node.kind, rep["stl"], voxel)
        out["status"] = P["injector"]["status"]
        out["checks"] += rows
        out["ok"] = out["ok"] and all(c["ok"] for c in rows)
    wr = wall_row(P, node)
    if wr:
        out["checks"].append(wr)
    if voxel > node.voxel + 1e-9:
        out["coarse"] = True
        for c in out["checks"]:
            if c["name"].startswith("overhang"):
                c["note"] += f"; built at {voxel:g} mm, coarser than this node's {node.voxel:g} mm: the 45 deg faces carry voxel noise, so the overhang row is not reliable"
    if node.tag and P["finish"]["z_c"]:      # only when the config finishes the hot wall
        ctx and ctx.progress(0.9, f"building the {node.tag} tag body")
        tr = _build.run_part(pj, node.kind, d, voxel=voxel, tag=node.tag, ctx=ctx)
        out["tags"] = {node.tag: dict(stl=tr["stl"], volume_mm3=tr["volume_mm3"], z_c=P["finish"]["z_c"], skin_mm=P["finish"]["skin"])}
    out["seconds"] = round(time.time() - t0, 1)
    ctx and ctx.progress(0.97, "viewport mesh")
    from bsep_sim.cad import preview
    out["preview"] = preview.write(rep["stl"], d / "preview.mesh")
    res_f.write_text(json.dumps(out, indent=1), encoding="utf-8")
    out["cache_removed"] = _cache.prune(OUT, keep=d)
    ctx and ctx.progress(1.0, "done")
    return out
