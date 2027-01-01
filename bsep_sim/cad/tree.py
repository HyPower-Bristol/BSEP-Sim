# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The model tree of parts. Each node builds from the design config on its own (PicoGK, bsep_sim/cad/picogk) and has its own checks;
a node's `needs` lists what its own build assumes about the others (shared parameters), not a build order.

  simple            coupon_ring   channel ring at the injector end, compared with the test-print coupon
                    plate         flat plate: disc with centre bore and bolt circle
  engine            chamber       jacket from the injector face to the throat: channels, the n -> 2n split if the config has one, hot-wall finish tag
                    nozzle        jacket from the throat to the exit plane
                    head_ring     outlet manifold at the injector end (collects every channel): an outside port, or the built-in manifold (cad/outlet.py)
                    exit_ring     inlet manifold at the nozzle end (feeds every channel), inclined tapped inlet boss
                    flange        chamber flange: disc, piston bore, bolt circle, manifold passages
                    assembly      the five bodies above carved together
  bought            fittings      the chosen coolant fittings in their ports, placed as in the assembly (fittings.py). Drawn without PicoGK
  injector          face, posts   two machined plates of a coaxial swirl injector, an initial design from the injector output (injector.py)
The compiled kernel goes to BSEP_CAD_BUILD (default ~/picogk-builds/bsep). Full-resolution meshes and their result JSON go to
BSEP_CAD_OUT (default: the "out" folder inside the build directory), under the size limit of cache.py.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from bsep_sim.cad import build as _build
from bsep_sim.cad import cache as _cache
from bsep_sim.cad import checks as _checks
from bsep_sim.cad import fittings as _fittings
from bsep_sim.cad import flow as _flow
from bsep_sim.cad import injector as _injector
from bsep_sim.cad import plates as _plates
from bsep_sim.cad import params as _params
from bsep_sim.cad import collector as _collector
from bsep_sim.cad import outlet as _outlet
from bsep_sim.cad import walls as _walls
from bsep_sim.cad import body as _body
from bsep_sim.cad import body_shapes as _shapes
from bsep_sim.cad import isogrid as _isogrid
from bsep_sim.cad import mounts as _mounts
from bsep_sim.structures import isogrid as _smear
from bsep_sim.cad import engraving as _engraving

TIP_ROOM = 0.4                # mm either side of the drawn tip of a divider within which the mesh may first show the channel as divided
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
    Node("head_ring", "engine", "Head manifold", "head_ring", 0.2, "outlet ring at the injector end, with its outside port or its passages into the injector", support=("flange", "jacket_chamber")),
    Node("exit_ring", "engine", "Inlet manifold", "exit_ring", 0.2, "inlet ring at the nozzle end and the inclined tapped boss", support=("jacket_nozzle", "jacket_chamber")),
    Node("flange", "engine", "Flange", "flange", 0.15, "chamber flange: disc, piston bore, bolt circle, manifold passages"),
    Node("injector_face", "injector", "Injector face plate", "injector_face", 0.1, "initial design: fuel swirl stages, fuel manifold, seal grooves and ports, drawn from the injector output", machined=True),
    Node("injector_posts", "injector", "LOx post plate", "injector_posts", 0.1, "initial design: LOx posts, swirl stages and manifold, drawn from the injector output", machined=True),
    Node("assembly", "engine", "Engine assembly", "assembly", 0.25, "all printed bodies carved together. Height and fit checks"),
    Node("fittings", "bought", "Fittings", "fittings", 0.1, "the coolant fittings, bought and screwed in: placed where they sit on the engine assembly", machined=True),
]
BY_NAME = {n.name: n for n in NODES}


def tree():
    """The tree as plain data for the UI."""
    return dict(version=_params.VERSION, nodes=[dict(name=n.name, group=n.group, label=n.label, voxel_mm=n.voxel, what=n.what) for n in NODES],
                groups=[dict(name="simple", label="Simple parts"), dict(name="engine", label="Engine"), dict(name="bought", label="Bought parts"), dict(name="injector", label="Injector, initial design")])


def _stamp(cfg_name, phash, node, voxel, window):
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(cfg_name)).strip("_")[:60] or "engine"          # the config's name is free text: no separators or dots reach the path
    return f"{name}_{phash}_{node.name}_{voxel:g}" + (f"_{window[0]:g}-{window[1]:g}" if window else "")


def _key(P, node, voxel, window):
    """(parameter blob, hash, build folder) of one build: a change of any parameter or of the generator source gives a new folder."""
    blob = json.dumps(P, separators=(",", ":")).encode()
    drawn = b"".join(Path(m.__file__).read_bytes() for m in (_body, _shapes, _mounts)) if P.get("body") or P.get("mount") else b""
    drawn += b"".join(Path(m.__file__).read_bytes() for m in (_body, _isogrid, _smear)) if P.get("isogrid") else b""      # features drawn in Python are part of the mesh
    drawn += Path(_engraving.__file__).read_bytes() if P.get("engraving") else b""
    drawn += b"".join(Path(m.__file__).read_bytes() for m in (_collector, _outlet)) if P.get("manifold") else b""
    drawn += b"".join(_model(q["fitting"]) for _, q in _fittings.ports(P)) if node.kind in ("assembly", "fittings") else b""
    phash = hashlib.sha256(blob + str(_params.VERSION).encode() + _build.source_hash().encode() + drawn).hexdigest()[:10]
    d = OUT / _stamp(P["name"], phash, node, voxel, window)
    if d.resolve().parent != OUT.resolve():
        raise _params.CadInputError(f"the build folder {d} is not directly inside the mesh folder {OUT}")
    return blob, phash, d


def _model(f):
    """The bytes of a maker's model, so that a changed file gives a new build. Nothing for the plain shape or a file that is not here."""
    file = _fittings.folder() / f["file"] if f["file"] in _fittings.files() else None
    return file.read_bytes() if file else b""


def checker_hash():
    """Changes with the check code, so a result made by an older version of the checks is never shown."""
    h = hashlib.sha256()
    for m in (_body, _shapes, _mounts, _isogrid, _smear, _engraving, _collector, _outlet, _fittings, _checks, _flow, _injector, _plates, _walls):
        h.update(Path(m.__file__).read_bytes())
    h.update(Path(__file__).read_bytes())
    return h.hexdigest()[:10]


def _held(d):
    """The finished result in build folder d, or None (never built, cancelled, its mesh is gone, or it was checked by an older version of the checks)."""
    try:
        r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return dict(r, cached=True) if Path(r["stl"]).is_file() and r.get("checker") == checker_hash() else None


def held(cfg, voxel=None, P=None):
    """Results already built for this exact config, by node name: at `voxel`, else at each node's default resolution. Builds nothing."""
    P = P or _params.build_params(cfg)
    out = {}
    for n in NODES:
        r = _held(_key(P, n, float(voxel or n.voxel), n.window)[2])
        if r:
            out[n.name] = r
    return out


# What a build costs, from builds of the demo engine on GitHub's Mac (tools/cad_sizes.py). Per part: surface of the mesh in mm2 as triangles times voxel size squared,
# the box it is built in, cm3, then a fit of the time: seconds per million voxels of that box, which only the rings need, and per million triangles.
DEMO = dict(chamber=(335e3, 1500, 0.0, 35.0), nozzle=(96.5e3, 420, 0.0, 35.0), head_ring=(84.6e3, 510, 1.5, 35.0), exit_ring=(89e3, 361, 4.1, 35.0),
            flange=(47.5e3, 126, 0.0, 8.0), assembly=(573e3, 4154, 0.0, 35.0))
DEMO_WALL = (259.79, 33.0)      # its length and largest outside radius, mm
TRIANGLE_BYTES, BASE_BYTES = 300.0, 0.3e9


def machine_bytes():
    """Memory of this machine, bytes, or None where it cannot be read."""
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, ValueError, OSError):
        pass
    try:
        import ctypes
        kb = ctypes.c_ulonglong()
        return kb.value * 1024 if ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kb)) else None
    except (AttributeError, OSError):
        return None


def forecast(P, node, voxel, built=None):
    """Expected dict(seconds, stl_bytes, memory_bytes, fits, measured) of a build of an engine part, or None for the other parts, which are small.
    built: the result of the same part at another voxel size, which knows this design and the speed of this machine."""
    if node.name not in DEMO:
        return None
    area, box, cell_s, triangle_s = DEMO[node.name]
    L, R = P["wall"]["L"] / DEMO_WALL[0], max(P["wall"]["ro"]) / DEMO_WALL[1]
    area, box, speed = area * L * R, box * L * R * R, 1.0
    count = lambda h: (area / h ** 2, 1e3 * box / h ** 3)
    cost = lambda h: (cell_s * count(h)[1] + triangle_s * count(h)[0]) / 1e6
    if built and built.get("triangles"):
        area = built["triangles"] * built["voxel_mm"] ** 2
        speed = built["seconds"] / cost(built["voxel_mm"]) if built.get("seconds") else 1.0
    n = count(voxel)[0]
    need, has = BASE_BYTES + TRIANGLE_BYTES * n, machine_bytes()
    return dict(seconds=round(speed * cost(voxel)), stl_bytes=round(84 + 50 * n), memory_bytes=round(need), machine_bytes=has, fits=has is None or need < 0.9 * has, measured=bool(built))


def forecasts(P, voxel):
    """The forecast of every engine part at one voxel size, by part."""
    out = {n.name: forecast(P, n, voxel, _held(_key(P, n, n.voxel, n.window)[2]) if voxel != n.voxel else None) for n in NODES}
    return {k: v for k, v in out.items() if v}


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
    return _checks.row("min wall mm (by construction)", round(float(v), 3), lim, bool(v >= lim - 1e-9), what + ". From the parameters, not measured on the mesh")


def _reach(P, node, voxel, window):
    """Where the walls of a part are measured, in build-frame z: dict(zc0, liner, closeout, channels), each (z0, z1). None for a part without channels."""
    w, zc0, e = P["wall"], P["frame"]["zc0"], P["wall"]["ends"]
    ends = {"assembly": (0.0, w["L"]), "jacket_chamber": (0.0, w["x_throat_c"]), "jacket_nozzle": (w["x_throat_c"], w["L"]), "coupon_ring": window}.get(node.kind)
    if ends is None:
        return None
    if node.kind == "coupon_ring":
        zc0 = -window[0]
    a, b = ends[0] + 3 * voxel, ends[1] - 3 * voxel                  # clear of the cut faces, whose edges the mesher bevels over about 2.5 voxels
    if e:
        liner = (-e["past"] + voxel if node.kind == "assembly" else a, b)          # the channels start below the injector face, inside the flange
        # over a slot's sloping roof the closeout thins to an edge by design, so it is measured from where it has its full thickness
        clo, ch = (max(a, e["head_z"] + w["clo"] * math.sqrt(1.0 + e["tan"] ** 2)), min(b, e["exit_floor"] - w["clo"])), (a, min(b, e["exit_apex"] + 0.5 * w["clo"]))
    elif node.kind == "assembly":                                                # rings cut down to the liner: no ribs or closeout under them, which cover_rows reports
        liner = (a, b)
        clo = ch = (max(a, P["parts"]["head_ring"]["zb"] + 1.0), min(b, P["parts"]["exit_ring"]["za"] - 1.0))
    else:
        liner = clo = ch = (a, b)
    return dict(zc0=zc0, **{k: (zc0 + v[0], zc0 + v[1]) for k, v in (("liner", liner), ("closeout", clo), ("channels", ch))})


def _tip(w, sp, side):
    """(lowest, highest) x_c at which the divider of a split starts, over the depths at which channels are counted. It is the end of the rounded tip, `sn` along the channel from
    the split station (shape_split, drawn by Wall.Void1). On a sloping wall a point deeper in the wall is at another height."""
    tb = float(np.interp(sp["x_c"], w["z"], w["tb"]))
    cb = 1.0 / math.sqrt(1.0 + tb * tb)
    centre = -0.5 * sp["P"] * min(max(sp["sn"] / sp["L"], 0.0), 1.0)          # of the tip across the channel, which a helix turns into height
    foot = float(np.interp(sp["m0"] + side * cb * (sp["sn"] + sp["rn"]) + centre * tb * cb, w["m"], w["z"])) - side * sp["rn"]
    slope = float(np.interp(foot, w["z"], np.gradient(np.array(w["r"], float), np.array(w["z"], float))))
    f = _walls.DEPTHS[_walls.COUNT]
    t, h = (float(np.interp(foot, w["z"], w[k])) for k in ("t", "h"))
    x = [foot - (t + v * h) * slope / math.sqrt(1.0 + slope * slope) for v in (f[0], f[-1])]
    return min(x), max(x)


def _count_faults(w, counts, noses, voxel, zc0):
    """[(x_c, channels counted, channels drawn)] of every cut with the wrong number of channels. Where a channel divides, each cut must show the undivided number before the
    divider's tip and twice that after it. At the tip itself some may divide a cut before others, but once all have divided they must stay divided."""
    n, bad = w["n9"], []
    at = []
    for a, b, _, (lo, hi), side in noses:
        lo, hi = lo - TIP_ROOM - voxel, hi + TIP_ROOM + voxel
        split = [side * z for z, *c in counts if lo <= z <= hi and c == [2 * n, 2 * n]]
        at.append((min(a, lo), max(b, hi), lo, hi, side, min(split) if split else math.inf))
    for z, *c in counts:
        ok = {n * _branches(w, z - zc0)}
        for a, b, lo, hi, side, first in at:
            if a <= z <= b:
                ok = (set(range(n, 2 * n + 1)) if side * z < first else {2 * n}) if lo <= z <= hi else {2 * n if side * (z - lo) > 0 else n}
        if not set(c) <= ok:
            want = max(ok)
            bad.append((z - zc0, c[0] if c[0] not in ok else c[1], want))
    return bad


def _noses(w, zc0):
    """(z0, z1, tip width, (lowest, highest) z of the tip, side) of the stretch where the divider of each split channel grows from its rounded tip, toward the injector (side -1) or the exit (+1)."""
    out = []
    for sp, side in ((w["split"], -1), (w["split_exit"], 1)):
        if sp:
            cb = 1.0 / math.sqrt(1.0 + float(np.interp(sp["x_c"], w["z"], w["tb"])) ** 2)
            a, b = sorted((sp["x_c"] - side * 1.0, sp["x_c"] + side * (sp["L"] * cb + 1.0)))
            out.append((zc0 + a, zc0 + b, 2 * sp["rn"], tuple(zc0 + v for v in _tip(w, sp, side)), side))
    return out


def size_rows(P, node, stl, voxel, window=None, ctx=None):
    """Check rows for the liner, ribs, closeout and channels of a part, measured on the mesh over the whole cooled length (walls.py), and the numbers behind them."""
    at = _reach(P, node, voxel, window)
    if at is None:
        return [], None
    w, zc0, lim = P["wall"], at["zc0"], P["limits"]
    wall, V = _walls.Wall(P, zc0), _checks.read_stl(stl)
    span = lambda k: f"x_c {at[k][0] - zc0:.1f} to {at[k][1] - zc0:.1f} mm of {w['L']:.1f}"
    ctx and ctx.progress(0.85, "liner and closeout on the mesh")
    g = _walls.gaps(V, wall, *at["liner"], *at["closeout"], voxel)
    ctx and ctx.progress(0.9, "ribs and channels on the mesh")
    noses = _noses(w, zc0)
    s = _walls.sweep(V, wall, *at["channels"], voxel, [n[:2] for n in noses], lim["min_channel"])
    rows = []
    for key, name in (("liner", "min liner mm (mesh)"), ("closeout", "min closeout mm (mesh)")):
        a = g[key] or {}
        note = f"{span(key)}. Shortest distance between the two surfaces, from all {a.get('n', 0)} mesh vertices on them" + (f". Thinnest at x_c {a['z'] - zc0:.1f} mm" if a else "")
        if key == "closeout" and w["ends"]:
            note += ". The slots into the rings and the wedge over each are left out"
        rows.append(_checks.size_row(name, a.get("min"), lim["min_wall"], voxel, note, chord=voxel ** 2 / (4.0 * min(w["r"]))))      # the sagitta on the throat of the longest edge of a mesh, the diagonal of a voxel's face
    cuts = f"{span('channels')}. {s['heights']} cuts {s['step']:.3f} mm apart"
    rows.append(_checks.size_row("min rib mm (mesh)", s["rib"], lim["min_wall"], voxel, f"{cuts}, each followed round {len(_walls.DEPTHS)} circles between the floor and the roof of the channels"
                                 + (f". Thinnest at x_c {s['rib_z'] - zc0:.1f} mm" if s["rib_z"] is not None else "")))
    if s["nose"] is not None:
        rows.append(_checks.row("split nose rib mm (mesh)", round(s["nose"], 4), None, True, "informational: divider of the split, x_c " + ", ".join(f"{a - zc0:.1f} to {b - zc0:.1f}" for a, b, *_ in noses)
                                + f" mm. It grows from a {noses[0][2]:g} mm rounded tip, so it is under the limit for its first stretch. Left out of the rib row"))
    bad = _count_faults(w, s["count"], noses, voxel, zc0)
    rows.append(_checks.row("channels open at every height", not bad if s["count"] else None, True, (not bad) if s["count"] else None,
                            (f"{bad[0][1]} channels at x_c {bad[0][0]:.1f} mm where {bad[0][2]} are drawn, wrong at {len(bad)} heights, " if bad else "as many as drawn at every height, ") + cuts))
    rows.append(_checks.size_row("narrowest channel mm (mesh)", s["width"], lim["min_channel"], voxel, "largest ball that fits in each channel at each height, which is what loose powder has to pass"
                                 + (f". Narrowest at x_c {s['width_z'] - zc0:.1f} mm" if s["width"] is not None else "") + f", {cuts}"))
    s.pop("count")
    return rows, dict(g, sweep=s)


def cover_rows(P, stl):
    """Check rows for hot wall with no rib or no coolant behind it, from checks.cover_check on the whole chamber."""
    q = _checks.cover_check(stl, P)
    at = lambda v: "x_c " + ", ".join(f"{a:g} to {b:g}" for a, b in v) + " mm" if v else "none"
    note = "sections of the mesh every 0.5 mm from the injector face, followed round a circle a quarter of the channel depth outside the liner"
    return [_checks.row("hot wall with no ribs mm", round(q["no_rib_mm"], 1), 0.0, q["no_rib_mm"] == 0.0,
                        f"{at(q['no_rib_at'])}. Length where coolant runs on for a whole channel pitch ({q['pitch_deg']:.1f} deg) or more, widest {q['widest_void_deg']:.1f} deg. {note}"),
            _checks.row("hot wall with no coolant mm", round(q["no_coolant_mm"], 1), 0.0, q["no_coolant_mm"] == 0.0,
                        f"{at(q['no_coolant_at'])}. Length where metal runs on for a whole channel pitch or more, widest {q['widest_metal_deg']:.1f} deg. The closed channel ends at the exit plane ({q['solid_end_mm']:.1f} mm) are allowed up to 2.5 mm. {note}")], q


def coolant_rows(P, stl):
    """Check rows for coolant that leaks through a wall and channels that do not connect the two rings, from flow.coolant_check on the whole chamber."""
    q = _flow.coolant_check(stl, P)
    note = f"void of the mesh followed on a {q['step']:g} mm grid with both port bores plugged, so a gap narrower than that can be missed"
    where = f". Way out near x, y, z = {q['leak_at']} mm" if q["leak_at"] else ""
    d = [P["parts"][k]["port"]["d"] for k in ("exit_ring", "head_ring")]
    return [_checks.row("coolant sealed from gas and outside", q["sealed"], True, q["sealed"], note + where),
            _checks.row("powder can leave (mm3 left behind)", q["stranded_mm3"], 0.0, bool(q["joined"] and q["stranded_mm3"] == 0.0),
                        f"the way out of every channel is through the rings and their bores, {d[0]:.1f} mm and {d[1]:.1f} mm across. The two rings are " + ("" if q["joined"] else "not ")
                        + "connected through the channels. Volume of any space neither ring reaches, followed for all channels together, " + note)], q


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
    if node.group == "bought" and not _fittings.ports(P):
        raise _params.CadInputError("no fitting is chosen: set `fittings` in the design, or choose a size under Make, Fittings")
    _cache.limit_bytes()                 # a wrong setting fails here, not after a long build
    blob, phash, d = _key(P, node, voxel, window)
    r = None if force or recheck else _held(d)
    if r and (not deep or r.get("deep")):
        _cache.used(d)
        return r
    cost = forecast(P, node, voxel)
    if cost and not cost["fits"] and not window:
        raise _params.CadInputError(f"{node.label} at {voxel:g} mm voxels needs about {cost['memory_bytes'] / 1e9:.0f} GB of memory and this machine has "
                                    f"{cost['machine_bytes'] / 1e9:.0f} GB. Build it with larger voxels, or build its parts one by one")
    recheck = recheck or (not force and (d / "result.json").is_file())          # a mesh checked by an older version of the checks is checked again, not built again
    _cache.start(d, config=P["name"], node=name, voxel_mm=voxel)
    try:
        return _make(P, node, d, blob, phash, voxel, window, ctx, t0, recheck)
    finally:
        _cache.used(d)                   # a cancelled or failed build is released too, so the size limit can remove it


def _put_fittings(P, d, view="fittings.mesh"):
    """Writes the chosen fittings into build folder d, placed as in the assembly: (STL, viewport mesh, their volume mm3)."""
    from bsep_sim.cad import preview
    got = _fittings.placed(P)
    stl = d / "fittings.stl"
    _body.write_stl(stl, [(V, F) for _, V, F in got])
    t = np.concatenate([V[F] for _, V, F in got])
    return str(stl), preview.write(stl, d / view), float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6.0), t


def _bought(P, node, d, pj, phash, voxel, t0):
    """The result of the part `fittings`, in the form of a built part."""
    stl, view, volume, t = _put_fittings(P, d, "preview.mesh")
    rows = _fittings.rows(P)
    return dict(node=node.name, label=node.label, config=P["name"], params_hash=phash, params_json=str(pj), voxel_mm=voxel, window=None, stl=stl, preview=view, volume_mm3=volume,
                bbox=[t.min((0, 1)).tolist(), t.max((0, 1)).tolist()], topology=None, checks=rows, overhang=None, ok=all(c["ok"] for c in rows), coarse=False,
                checker=checker_hash(), cached=False, seconds=round(time.time() - t0, 1))


def _make(P, node, d, blob, phash, voxel, window, ctx, t0, recheck):
    pj = d / "params.json"
    pj.write_bytes(blob)
    res_f = d / "result.json"
    res_f.unlink(missing_ok=True)        # a cancelled rebuild must not leave the old result beside a new mesh
    if node.group == "bought":
        out = _bought(P, node, d, pj, phash, voxel, t0)
        res_f.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
        out["cache_removed"] = _cache.prune(OUT, keep=d)
        return out
    ctx and ctx.progress(0.05, f"building {node.label} at {voxel:g} mm voxels")
    add, cut = (None, None) if window else _body.cad_files(P, node.kind, d, voxel)
    rep = _build.run_part(pj, node.kind, d, voxel=voxel, window=window, ctx=ctx, reuse=recheck, add=add, cut=cut)
    if not any(True for _ in _checks.blocks(rep["stl"])):
        raise _build.ToolchainError(f"{node.label}: the builder wrote an empty mesh at {voxel:g} mm voxels")
    ctx and ctx.progress(0.80, "print checks")
    limits = {k: v for k, v in P["limits"].items() if k != "min_channel"}
    oh_stl, oh_note = None, ""
    if node.support:
        ctx and ctx.progress(0.7, "meshing with the neighbours it sits on")
        sr = _build.run_part(pj, node.kind, d, voxel=voxel, with_parts=node.support, ctx=ctx, reuse=recheck, add=add, cut=cut)
        oh_stl, oh_note = sr["stl"], "overhang measured with " + ", ".join(node.support) + " in place"
    chk = _checks.check(rep, limits, oh_stl=oh_stl, oh_note=oh_note, machined=node.machined)
    out = dict(node=node.name, label=node.label, config=P["name"], params_hash=phash, params_json=str(pj), voxel_mm=voxel, window=window, stl=rep["stl"], volume_mm3=rep["volume_mm3"],
               bbox=chk["bbox"], topology=rep.get("topology"), checks=chk["rows"], overhang=chk["overhang"], ok=chk["ok"], build_seconds=rep["seconds"], triangles=rep.get("triangles"), peak_bytes=rep.get("peak_bytes") or None, checker=checker_hash(), cached=False)
    if node.kind == "assembly":
        add = P["defaults"]["base_h"] + P["defaults"]["stock_h"]
        for i, c in enumerate(out["checks"]):
            if c["name"].startswith("build height"):
                v = round(c["value"] + add, 2)
                out["checks"][i] = _checks.row(c["name"], v, c["limit"], v <= c["limit"], c["note"] + f". Plus {P['defaults']['base_h']:g} mm sacrificial base and {P['defaults']['stock_h']:g} mm stock")
    rows, sizes = size_rows(P, node, rep["stl"], voxel, window, ctx)
    out["checks"] += rows
    if (add or cut) and (P.get("body") or P.get("mount") or P.get("isogrid")):
        out["checks"].append(_checks.row("mount, ribs and scallops: strength", None, None, None, "no stress in these features is calculated here"))
    if P.get("engraving") and (add or cut):
        out["checks"] += [_checks.row(f"engraving '{name}': print limits", None, None, ok, why) for name, ok, why in _engraving.check_rows(P)]
    if sizes:
        out["sizes"] = sizes
    if node.kind == "assembly":
        ctx and ctx.progress(0.95, "ribs and coolant behind the hot wall")
        rows, out["cover"] = cover_rows(P, rep["stl"])
        ctx and ctx.progress(0.97, "following the coolant space")
        more, out["coolant"] = coolant_rows(P, rep["stl"])
        out["checks"] += rows + more
        if _fittings.ports(P):
            try:
                out["fittings"], out["fittings_preview"], *_ = _put_fittings(P, d)
                out["checks"] += _fittings.rows(P)
            except Exception as e:      # noqa: BLE001 - a maker's file can fail to load in many ways: the printed part is finished all the same
                out["checks"].append(_checks.row("fittings in place", None, None, None, f"the fittings could not be drawn: {e}"))
    if node.group == "injector":
        ctx and ctx.progress(0.85, "building the other plate for the checks of the two together")
        mate = _build.run_part(pj, _plates.MATE[node.kind], d, voxel=max(voxel, _plates.VOXEL), ctx=ctx, reuse=recheck)
        ctx and ctx.progress(0.9, "bores, posts and the two propellant sides on the mesh")
        rows = _plates.rows(P["injector"], node.kind, rep["stl"], voxel, mate=mate["stl"],
                            open_=[k for k, q in ((node.kind, rep), (_plates.MATE[node.kind], mate)) if q.get("topology", {}).get("watertight") is False])
        out["status"] = P["injector"]["status"]
        out["checks"] += rows
    out["checks"] += _outlet.rows(P, node.kind)
    wr = wall_row(P, node)
    if wr:
        out["checks"].append(wr)
    out["ok"] = all(c["ok"] for c in out["checks"])
    out["coarse"] = voxel > node.voxel + 1e-9
    if node.tag and P["finish"]["z_c"]:      # only when the config finishes the hot wall
        ctx and ctx.progress(0.9, f"building the {node.tag} tag body")
        tr = _build.run_part(pj, node.kind, d, voxel=voxel, tag=node.tag, ctx=ctx)
        out["tags"] = {node.tag: dict(stl=tr["stl"], volume_mm3=tr["volume_mm3"], z_c=P["finish"]["z_c"], skin_mm=P["finish"]["skin"])}
    out["seconds"] = round(time.time() - t0, 1)
    ctx and ctx.progress(0.97, "viewport mesh")
    from bsep_sim.cad import preview
    out["preview"] = preview.write(rep["stl"], d / "preview.mesh")
    res_f.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    out["cache_removed"] = _cache.prune(OUT, keep=d)
    ctx and ctx.progress(1.0, "done")
    return out
