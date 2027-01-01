# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks for printable CAD from the design config (bsep_sim/cad, docs/models/geometry-export.md). Each task runs in a worker process: it builds with PicoGK
(a dotnet child process, killed on cancel), checks the mesh and returns the STL path and the check rows. Nothing here changes a solver number.

  cad_tree    the model tree (nodes, groups, default voxel), what the toolchain has installed or lacks, why this config cannot be drawn (problems), the parts
              already built for it (held) and the mesh folder (cache)
  cad_part    build and check one node of the tree: params {part, voxel?, window?, deep?, force?}
  cad_engine  build and check every engine node in order, then the assembly: params {voxel?, force?, parts?}
  cad_surfaces  STL of the gas volume, liner and channels from the analytic surfaces (no PicoGK): files [{file, what, triangles, volume_mm3, url}]

Result fields (additive, so the UI can render a part card from one payload):
  part, label, ok, stl (full-resolution mesh, a local path), urls {stl, preview, result, params} (files of the build folder, served by /files/cad/), volume_mm3, bbox [[min],[max]],
  topology {watertight, open_edges, nonmanifold_edges, components, inner_shells}, checks [{name, value, limit, ok, note}], overhang {...}, tags {finish: {stl, ...}},
  params_hash, voxel_mm, seconds, cached
"""
from __future__ import annotations

import json
from pathlib import Path

from bsep_sim.server import inputs

FILES = {"result.json": "application/json", "params.json": "application/json", "preview.mesh": "application/octet-stream", "fittings.mesh": "application/octet-stream"}      # and the STLs


def _need_cooling(cfg):
    from bsep_sim.cad import params
    why = params.unsupported(cfg)
    if why:
        raise ValueError("this engine cannot be drawn: " + "; ".join(why))


def _num(p, key, lo, hi, default=None):
    v = p.get(key, default)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not lo <= v <= hi:
        raise inputs.InputError([dict(path=key, message=f"a number from {lo:g} to {hi:g}")])
    return float(v)


def cad_tree(cfg, p, ctx):
    from bsep_sim.cad import build, cache, params, tree
    out = tree.tree()
    out["task"] = "cad_tree"
    out["toolchain"] = build.doctor()
    out["problems"] = params.unsupported(cfg)
    out["held"], out["forecast"], out["injector_note"] = {}, {}, None
    if not out["problems"]:
        ctx.progress(0.3, "parameters from the config")
        P = params.build_params(cfg)
        out["injector_note"] = P["injector_note"]
        if p.get("voxel"):
            out["forecast"] = tree.forecasts(P, _num(p, "voxel", 0.04, 1.0))
        out["held"] = {k: _publish(r) for k, r in tree.held(cfg, _num(p, "voxel", 0.04, 1.0), P=P).items()}
    out["cache"] = cache.info(tree.OUT)
    return out


def _publish(res):
    """Add the addresses the page fetches the build's files from."""
    d = Path(res["params_json"]).parent.name
    url = lambda f: f"/files/cad/{d}/{Path(f).name}"
    res["urls"] = dict(stl=url(res["stl"]), result=url("result.json"), params=url("params.json"), preview=url("preview.mesh") if res.get("preview") else None)
    res["bytes"] = {k: Path(res[k]).stat().st_size for k in ("stl", "fittings") if res.get(k) and Path(res[k]).is_file()}      # shown before the download
    if res.get("fittings"):      # beside an assembly: the bought parts, placed on it
        res["urls"].update(fittings=url(res["fittings"]), fittings_preview=url("fittings.mesh"))
    return res


def cad_file(folder, name):
    """One file of one build folder made by this feature. Refuses anything else in or outside the output folder."""
    from bsep_sim.cad import cache, tree
    d = tree.OUT / folder
    p = d / name
    plain = all(x and "/" not in x and "\\" not in x and not x.startswith(".") for x in (folder, name))
    if not plain or d.is_symlink() or p.is_symlink() or not (d / cache.MARK).is_file() or not p.is_file() or not (name in FILES or p.suffix == ".stl"):
        raise inputs.InputError([dict(path="file", message="no such file: the build may have been removed to stay under the mesh cache limit. Build the part again.")])
    return p


def download_name(d, file):
    """The name a file of build folder d is saved under: design and part. The stored name carries the parameter hash, which the cache needs and the reader does not."""
    from bsep_sim.cad import cache, tree
    m = json.loads((Path(d) / cache.MARK).read_text(encoding="utf-8"))
    design = "".join(c if c.isalnum() or c in "_-" else "_" for c in m.get("config") or "design")[:40]
    f, node = Path(file), tree.BY_NAME.get(m.get("node"))
    stem = f.stem
    if node:
        part, stem = node.name.replace("_", "-"), dict(result="checks", params="parameters").get(stem, stem)
        stem = part + stem[len(node.kind):] if stem.startswith(node.kind) else f"{part}_{stem}"      # a mesh is stored under the builder's name for the part
    return f"{design}_{stem}{f.suffix}"


def add_routes(app):
    from fastapi.responses import FileResponse

    @app.get("/files/cad/{folder}/{name}")
    async def cad_file_route(folder: str, name: str):
        p = cad_file(folder, name)
        if p.suffix == ".stl":
            return FileResponse(p, media_type="model/stl", filename=download_name(p.parent, name))
        return FileResponse(p, media_type=FILES[name], headers={"Cache-Control": "no-cache"}, filename=download_name(p.parent, name) if p.suffix == ".json" else None)


def cad_part(cfg, p, ctx):
    from bsep_sim.cad import tree
    _need_cooling(cfg)
    name = p.get("part")
    if name not in tree.BY_NAME:
        raise inputs.InputError([dict(path="part", message=f"one of {sorted(tree.BY_NAME)}")])
    voxel = _num(p, "voxel", 0.04, 1.0)
    win = p.get("window")
    if win is not None:
        if not (isinstance(win, (list, tuple)) and len(win) == 2 and all(isinstance(v, (int, float)) for v in win) and 0 <= win[0] < win[1]):
            raise inputs.InputError([dict(path="window", message="[a, b] in mm along the axis from the injector face, a < b")])
    res = tree.build_node(cfg, name, voxel=voxel, window=win, force=bool(p.get("force")), deep=bool(p.get("deep")), ctx=ctx)
    from bsep_sim.cad import cache
    return dict(_publish(res), task="cad_part", cache=cache.info(tree.OUT))


def cad_surfaces(cfg, p, ctx):
    import hashlib

    from bsep_sim.cad import cache, surfaces, tree
    cache.limit_bytes()
    key = hashlib.sha256((cfg.model_dump_json() + Path(surfaces.__file__).read_text(encoding="utf-8")).encode()).hexdigest()[:10]
    d = tree.OUT / f"{''.join(c if c.isalnum() or c in '_-' else '_' for c in cfg.name)[:40]}_{key}_surfaces"
    cache.start(d, config=cfg.name, node="surfaces", voxel_mm=None)
    try:
        ctx.progress(0.2, "surfaces from the design")
        files = surfaces.export_stl(cfg, d)
    finally:
        cache.used(d)
    cache.prune(tree.OUT, keep=d)
    for f in files:
        f.update(url=f"/files/cad/{d.name}/{f['file']}", bytes=(d / f["file"]).stat().st_size)
    return dict(task="cad_surfaces", files=files, cache=cache.info(tree.OUT))


def cad_engine(cfg, p, ctx):
    from bsep_sim.cad import tree
    _need_cooling(cfg)
    names = p.get("parts") or [n.name for n in tree.NODES if n.group == "engine" and n.name != "assembly"] + ["assembly"]
    bad = [n for n in names if n not in tree.BY_NAME]
    if bad:
        raise inputs.InputError([dict(path="parts", message=f"unknown {bad}. One of {sorted(tree.BY_NAME)}")])

    class Sub:
        def __init__(self, i):
            self.i = i

        def progress(self, frac=None, msg=""):
            ctx.progress(None if frac is None else (self.i + frac) / len(names), f"{names[self.i]}: {msg}")

        def check(self):
            ctx.check()

    rows = []
    for i, n in enumerate(names):
        ctx.check()
        r = tree.build_node(cfg, n, voxel=_num(p, "voxel", 0.04, 1.0), force=bool(p.get("force")), ctx=Sub(i))
        rows.append(_publish(r))
    fails = [dict(part=r["node"], check=c["name"], state=c["state"], value=c["value"], limit=c["limit"], note=c["note"]) for r in rows for c in r["checks"] if not c["ok"]]
    return dict(task="cad_engine", ok=not fails, parts=rows, failures=fails)


TASKS = dict(cad_tree=cad_tree, cad_part=cad_part, cad_engine=cad_engine, cad_surfaces=cad_surfaces)
DESCRIPTIONS = {
    "cad_tree": "printable-CAD model tree and what the PicoGK toolchain has installed",
    "cad_part": "build one part of the printable engine from the config with PicoGK and check it (overhang, watertight, height)",
    "cad_surfaces": "STL of the gas volume, liner and coolant channels from the analytic surfaces of the config",
    "cad_engine": "build every engine part and the assembly from the config, each with its checks. Lists the failed checks",
}
