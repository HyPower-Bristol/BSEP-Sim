# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Routes of the app for project files, versions of a design and the job list (docs/models/project-files.md, docs/models/job-list.md)."""
from __future__ import annotations

import json
import re
import shutil

import yaml
from fastapi import Request
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from bsep_sim.engine.migrate import CONFIG_VERSION
from bsep_sim.engine.provenance import manifest
from bsep_sim.project import bundle, history, private
from bsep_sim.server import inputs, store, wiring
from bsep_sim.textio import in_data, input_file

PROJECTS = "uploads/projects"


def _bad(path, message):
    return inputs.InputError([dict(path=path, message=message)])


def _of_design(folder, cfg) -> bool:
    """Whether the report in this folder is of this design: one with the same name can be of an earlier state of it or of another design."""
    try:
        old = json.loads((folder / "data" / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    now = manifest(cfg)
    return (folder / "report.html").is_file() and all(old.get(k) == now[k] for k in ("config_sha256", "input_files"))


def gathered(cd, cfg, d) -> bundle.Project:
    """The project of the design on the screen with the parts that `d` names: notes, hardware, measured (files under data/), report, versions (a saved design)."""
    from bsep_sim.engine.hardware import Hardware
    hw = None
    if d.get("hardware"):
        p = wiring.hardware_path(d["hardware"]) or inputs.safe_child(inputs.CONFIGS / "hardware", d["hardware"], suffix=wiring.HW_SUFFIX)
        hw = yaml.safe_load(Hardware.load(p).model_dump_json(exclude_none=True))
    measured = []
    for n in d.get("measured") or []:
        f = input_file(str(n), working_dir=False)
        if not in_data(f) or not f.is_file():
            raise _bad("measured", f"{n!r} is not a file inside the data folder")
        measured.append(f)
    results = []
    if d.get("report"):
        f = inputs.RUNS / (re.sub(r"[^A-Za-z0-9._-]", "_", cfg.name)[:60] + "_report")
        here = [q for q in (f, f.with_name(f.name + "_short")) if _of_design(q, cfg)]
        if not here:
            raise _bad("report", "no report of this design as it is now is here. Build it first, on the Results tab")
        results.append(max(here, key=lambda q: (q / "report.html").stat().st_mtime))
    old = []
    if d.get("versions"):
        store.list_versions(d["versions"])
        old = [(v["n"], history.text(store.DESIGNS, d["versions"], v["n"])) for v in history.versions(store.DESIGNS, d["versions"])]
    try:
        return bundle.build({"schema_version": CONFIG_VERSION, **cd}, cfg.name, hardware=hw, measured=measured, results=results, notes=str(d.get("notes") or "")[:200_000], versions=old)
    except bundle.ProjectError as e:
        raise _bad("project", str(e)) from e


def pack(cd, cfg, d) -> tuple[str, bytes]:
    p = gathered(cd, cfg, d)
    return re.sub(r"[^A-Za-z0-9._-]", "_", p.name) + bundle.SUFFIX, bundle.to_zip(p)


def _free(taken, name):
    n, out = 2, name
    while taken(out):
        out, n = f"{name}_{n}", n + 1
    return out


def open_project(data: bytes) -> dict:
    """Put a project file into this copy of the program: its files under data/uploads/projects/NAME, the design among the saved designs and the
    as-built engine among the hardware files. A name that is taken gets a number, and nothing is replaced."""
    try:
        p = bundle.read(data)
        name = re.sub(r"[^A-Za-z0-9._-]", "_", p.name).strip("._-")[:50] or "project"
        root = inputs.DATA / PROJECTS
        place = _free(lambda n: (root / n).exists(), name)
        f, changes = bundle.unpack(p, root / place, lambda n: f"data/{PROJECTS}/{place}/{n}")
    except bundle.ProjectError as e:
        raise _bad("project", str(e)) from e
    try:
        return _add(p, name, root / place, f"data/{PROJECTS}/{place}", changes)
    except BaseException:
        shutil.rmtree(root / place, ignore_errors=True)                     # the folder is new, `_free` chose its name
        raise


def _add(p, name, f, shown, changes) -> dict:
    design = _free(lambda n: (store.DESIGNS / f"{n}.yaml").exists() or history.folder(store.DESIGNS, n).exists(), name)
    d = inputs.load_yaml_file(f / "design.yaml")
    out = dict(name=p.name, folder=shown, design=design, changes=changes, remarks=p.files.get("notes.md", b"").decode("utf-8", errors="replace"),
               measured=[f"{shown}/{n}" for n in p.files if n.startswith("measured/")], files=p.table(), hardware=None)
    cfg, errs = inputs.validate(d)
    if cfg is None:
        raise inputs.InputError(errs)
    for n, b in sorted(p.files.items()):
        if n.startswith("versions/"):
            history.keep(store.DESIGNS, design, b.decode("utf-8", errors="replace"), "from the project file")
    store.save_design(design, d, note=f"from the project file {p.name}")
    if "hardware.yaml" in p.files:
        hw = _free(lambda n: wiring._hw_file(n, must=False).exists(), name)
        q = wiring._hw_file(hw, must=False)
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes((f / "hardware.yaml").read_bytes())
        out["hardware"] = "upload:" + hw
    return out


def add_routes(app, JSON, body, config_from, in_fast):
    jobs = lambda: app.state.s.jobs          # noqa: E731

    @app.post("/api/project/pack")
    async def project_pack(request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        name, data = await run_in_threadpool(pack, cd, cfg, d)
        return Response(data, media_type="application/zip", headers={"content-disposition": f'attachment; filename="{name}"'})

    @app.post("/api/project/contents")
    async def project_contents(request: Request):
        """What `pack` with the same body would put in, to be looked at first."""
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        p = await run_in_threadpool(gathered, cd, cfg, d)
        return JSON(dict(name=p.name, files=p.table(), remarks=p.files.get("notes.md", b"").decode("utf-8", errors="replace"), searched=private.SEARCHED))

    @app.post("/api/upload/project")
    async def project_open(request: Request):
        return JSON(await run_in_threadpool(open_project, await request.body()))

    @app.get("/api/report-zip/{name}")
    async def report_zip(name: str):
        """name: the folder of the report, NAME_report or NAME_report_short."""
        if not name.endswith(("_report", "_report_short")):
            raise _bad("name", "not the folder of a report")
        f = inputs.RUNS / inputs.safe_name(name)
        try:
            data = await run_in_threadpool(bundle.zip_folder, f)
        except bundle.ProjectError as e:
            raise _bad("name", str(e)) from e
        return Response(data, media_type="application/zip", headers={"content-disposition": f'attachment; filename="{name}.zip"'})

    @app.get("/api/designs/{name}/versions")
    async def versions(name: str):
        return JSON(dict(name=name, versions=store.list_versions(name)))

    @app.get("/api/designs/{name}/versions/{n}")
    async def version(name: str, n: int):
        return JSON(store.open_version(name, n))

    @app.post("/api/designs/{name}/versions/diff")
    async def versions_diff(name: str, request: Request):
        d = await body(request)
        return JSON(dict(name=name, rows=store.diff_versions(name, d.get("old"), d.get("new"), d.get("config"))))

    @app.post("/api/designs/{name}/versions/restore")
    async def versions_restore(name: str, request: Request):
        return JSON(store.restore_version(name, (await body(request)).get("version")))

    @app.get("/api/jobs")
    async def job_list():
        return JSON(dict(jobs=jobs().all()))

    @app.post("/api/jobs")
    async def job_add(request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(jobs().add(d.get("task"), cd, cfg, d.get("params"), d.get("title")))

    @app.get("/api/jobs/{n}")
    async def job(n: int):
        return JSON(jobs().public(jobs().get(n)))

    @app.get("/api/jobs/{n}/result")
    async def job_result(n: int):
        return JSON(jobs().result(n))

    @app.post("/api/jobs/{n}/cancel")
    async def job_cancel(n: int):
        return JSON(jobs().cancel(n))

    @app.delete("/api/jobs/{n}")
    async def job_remove(n: int):
        return JSON(jobs().remove(n))
