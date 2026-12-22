# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks for printable CAD from the design config (bsep_sim/cad, docs/models/geometry-export.md). Each task runs in a worker process: it builds with PicoGK
(a dotnet child process, killed on cancel), checks the mesh and returns the STL path and the check rows. Nothing here changes a solver number.

  cad_tree    the model tree (nodes, groups, default voxel) and what the toolchain has installed
  cad_part    build and check one node of the tree: params {part, voxel?, window?, deep?, force?}
  cad_engine  build and check every engine node in order, then the assembly: params {voxel?, force?, parts?}

Result fields (additive, so the UI can render a part card from one payload):
  part, label, ok, stl (full-resolution mesh, off the exFAT drive, a local path), preview_url (coarse mesh under runs/cad, /files/runs/...), volume_mm3, bbox [[min],[max]],
  topology {watertight, open_edges, nonmanifold_edges, components, inner_shells}, checks [{name, value, limit, ok, note}], overhang {...}, tags {finish: {stl, ...}},
  params_hash, voxel_mm, seconds, cached
"""
from __future__ import annotations

from bsep_sim.server import inputs


def _need_cooling(cfg):
    if cfg.cooling is None or cfg.structures is None or cfg.structures.closeout_thickness is None:
        raise ValueError("CAD needs a cooling circuit and a structures block with a closeout thickness in the config")


def _num(p, key, lo, hi, default=None):
    v = p.get(key, default)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not lo <= v <= hi:
        raise inputs.InputError([dict(path=key, message=f"a number from {lo:g} to {hi:g}")])
    return float(v)


def cad_tree(cfg, p, ctx):
    from bsep_sim.cad import build, tree
    out = tree.tree()
    out["task"] = "cad_tree"
    try:
        out["toolchain"] = build.doctor()
    except Exception as e:      # noqa: BLE001 - reported, the tree itself is still useful
        out["toolchain"] = dict(error=str(e))
    return out


def _publish(res):
    """Copy the check result next to the other run files so the UI can fetch it (the full-resolution mesh stays off the drive)."""
    from pathlib import Path
    import json
    d = inputs.RUNS / "cad" / Path(res["params_json"]).parent.name
    d.mkdir(parents=True, exist_ok=True)
    (d / "result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    res["urls"] = dict(result=f"/files/runs/cad/{d.name}/result.json")
    try:
        from bsep_sim.cad import preview
        pv = preview.write(res["stl"], d / f"{res['node']}_preview.stl", cell=max(0.4, min(2.0, max(b - a for a, b in zip(*res["bbox"])) / 180.0)))
        res["preview_url"] = f"/files/runs/cad/{d.name}/{res['node']}_preview.stl"
        res["preview"] = pv
    except Exception as e:      # noqa: BLE001 - the check result is still valid; the failure is reported in the payload
        res["preview_url"] = None
        res["preview_error"] = f"{type(e).__name__}: {e}"
    (d / "result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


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
    res["task"] = "cad_part"
    return _publish(res)


def cad_engine(cfg, p, ctx):
    from bsep_sim.cad import tree
    _need_cooling(cfg)
    names = p.get("parts") or [n.name for n in tree.NODES if n.group == "engine" and n.name != "assembly"] + ["assembly"]
    bad = [n for n in names if n not in tree.BY_NAME]
    if bad:
        raise inputs.InputError([dict(path="parts", message=f"unknown {bad}; one of {sorted(tree.BY_NAME)}")])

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
    fails = [dict(part=r["node"], check=c["name"], value=c["value"], limit=c["limit"], note=c["note"]) for r in rows for c in r["checks"] if not c["ok"]]
    return dict(task="cad_engine", ok=not fails, parts=rows, failures=fails)


TASKS = dict(cad_tree=cad_tree, cad_part=cad_part, cad_engine=cad_engine)
DESCRIPTIONS = {
    "cad_tree": "printable-CAD model tree and what the PicoGK toolchain has installed",
    "cad_part": "build one part of the printable engine from the config with PicoGK and check it (overhang, watertight, height)",
    "cad_engine": "build every engine part and the assembly from the config, each with its checks; lists the failed checks",
}
