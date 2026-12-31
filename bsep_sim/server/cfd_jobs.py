# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""REST routes for OpenFOAM jobs, under /api/cfd: start a case, follow it, read its results and fields. The work is in
bsep_sim/cfd/jobs.py. Interface: docs/models/openfoam-runner.md."""
from __future__ import annotations

import asyncio
import functools
import io
import json
import zipfile
from dataclasses import asdict
from pathlib import Path

import numpy as np
import yaml
from fastapi import Request
from fastapi.responses import Response

from bsep_sim.cad import collector
from bsep_sim.cfd import cases, collector_case, fields, github, movie
from bsep_sim.cfd import jobs as cj
from bsep_sim.cfd import openfoam as of
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import Collector as CollectorSpec
from bsep_sim.engine.config import EngineConfig
from bsep_sim.feed import manifold as fm
from bsep_sim.feed.spec import ManifoldShape
from bsep_sim.server import inputs
from bsep_sim.server.jsonio import clean

SOURCE = ("case", "config", "kind", "cells_across", "iterations")


def _number(d, key, lo, hi, kind=int):
    v = d.get(key)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi or kind(v) != v:
        raise inputs.InputError([dict(path=key, message=f"a {'whole ' if kind is int else ''}number from {lo:g} to {hi:g}")])
    return kind(v)


def _source(d):
    """The case asked for: `case`, or `config` (engine) with `kind`, `cells_across`, `iterations`. Errors are tied to fields."""
    if (d.get("case") is None) == (d.get("config") is None):
        raise inputs.InputError([dict(path="case", message="send `case` (a named case) or `config` (an engine)")])
    if d.get("case") is not None:
        if not isinstance(d["case"], str) or d["case"] not in cases.CASES:
            raise inputs.InputError([dict(path="case", message=f"one of {', '.join(cases.CASES)}")])
        return dict(case=d["case"])
    cfg, errs = inputs.validate(d["config"])
    if cfg is None:
        raise inputs.InputError([dict(e, path="config." + e["path"]) for e in errs])
    kind = d.get("kind", "manifold_ring")
    if not isinstance(kind, str) or kind not in cases.ENGINE_KINDS:
        raise inputs.InputError([dict(path="kind", message=f"one of {', '.join(cases.ENGINE_KINDS)}")])
    return dict(config=inputs.normalise(d["config"]), kind=kind, cells_across=_number(d, "cells_across", 8, 64),
                iterations=_number(d, "iterations", 10, 50_000))


def verdict(folder):
    """How the checks of a finished run came out, for the list of runs: {total, passed, failed, open, not_checked} or {error}. A check without a limit is not
    counted, and one whose value is not a number is open whatever its status says."""
    try:
        r = clean(cases.read(folder), text=False)
    except (of.OpenFOAMError, OSError, ValueError, KeyError) as e:
        return dict(error=str(e))
    n = dict(total=0, passed=0, failed=0, open=0)
    for c in (r.get("checks") or {}).values():
        if c.get("limit") is None and c.get("status") != "NOT CHECKED":
            continue
        v = c.get("value")
        number = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (v if isinstance(v, list) else [v]))
        n["total"] += 1
        n["open" if not number or c.get("status") not in ("pass", "fail") else "passed" if c["status"] == "pass" else "failed"] += 1
    return dict(n, not_checked=r.get("not_checked"))


STORED = Path(__file__).resolve().parents[2] / "data/verification/collector_cfd/result.json"
VERSIONS = STORED.with_name("versions.json")      # the shape-tuned and topology-optimised versions of the demo engine
NAMES = dict(simple="Simple", tuned="Shape-tuned", topology="Topology optimised")


def stored_runs():
    """Each stored run of two mesh sizes."""
    runs = [json.loads(STORED.read_text(encoding="utf-8"))] if STORED.is_file() else []
    return runs + (list(json.loads(VERSIONS.read_text(encoding="utf-8")).values()) if VERSIONS.is_file() else [])


def collector_result(jobs, ring, target):
    """The 3-D result for this manifold: the stored demo run or a finished run on this computer, newest first, else None."""
    for s in stored_runs():
        if collector_case.same_shape(s["medium"]["ring"], ring):
            r = dict(s["medium"], settled=s["medium"]["settled"] and s["coarse"]["settled"])
            a = collector_case.compare(s["coarse"], s["medium"])
            return dict(source="stored demo run, two mesh sizes", result=r, agreement=a, verdict=collector_case.verdict(r, a, target))
    done, running = [], None
    for j in jobs.list():
        if not j["id"].startswith("collector-"):
            continue
        if j["state"] != "finished":
            running = running or (j["id"] if j["state"] in ("starting", "running") else None)
            continue
        try:
            r = cases.read(jobs.folder(j["id"]))
        except (of.OpenFOAMError, OSError, ValueError, KeyError):
            continue
        if collector_case.same_shape(r["ring"], ring):
            done.append(r)
    if not done:
        return dict(result=None, running=running)
    r = max(done, key=lambda x: x["cells"])          # the finest, checked against the next coarser size of the same shape
    other = next((x for x in sorted(done, key=lambda x: -x["cells"]) if x["cells"] < 0.6 * r["cells"]), None)
    a = collector_case.compare(other, r) if other else None
    return dict(source="run on this computer", result=r, agreement=a, running=running, verdict=collector_case.verdict(r, a, target))


def collector_versions(config):
    """The simple, shape-tuned and topology-optimised manifold of an engine config side by side: each shape (mm) and its figures."""
    base = EngineConfig.model_validate(config)
    res = analyze(base)
    c0 = fm.circuit(res, inlet=False)
    area, out = c0.n * c0.area * 1e6, []
    for key, name in NAMES.items():
        spec = dict(route="manifold", **(collector.tuned(c0.n, area) if key == "tuned" else dict(version="topology") if key == "topology" else {}))
        v = dict(key=key, name=name, settings=spec)
        try:
            cfg = base.model_copy(update=dict(collector=CollectorSpec(**spec), manifold_shape=None))
            c = collector_case.from_config(cfg, res)
            s = c.sizes
            if key == "topology":
                V, F, _, volume = collector.topology_at(c.r_in * 1e3, 0.0, c.n)
            else:
                V, F, _, volume = collector.fluid(c.r_in * 1e3, 0.0, area, c.n, side=s["side"], side_end=s["side_end"], blend=s["blend"], passages=c.passages, bore=s["d"])
        except ValueError as e:
            out.append(dict(v, error=str(e)))
            continue
        m = collector.measures(V, F, c.r_in * 1e3, 0.0)
        run = next((r for r in stored_runs() if collector_case.same_shape(r["medium"]["ring"], asdict(c))), None)
        flow = None
        if run:
            a = collector_case.compare(run["coarse"], run["medium"])
            m2 = run["medium"]
            flow = dict(dp=m2["dp"], dp_total=m2["dp_total"], spread=m2["spread"], dead=m2.get("dead"), difference=a["difference"],
                        agree=all(a["difference"][k] <= a["limit"][k] for k in a["limit"]), settled=run["coarse"]["settled"] and m2["settled"],
                        unsettled=max(run["coarse"]["halves"]["dp"], m2["halves"]["dp"]))
        out.append(dict(v, V=np.round(V, 3).ravel().tolist(), F=F.ravel().tolist(), flow=flow, passages=c.passages, bore=s["d"], volume=volume, **m))
    return dict(versions=out, dp_jacket=c0.dp_ch)


def add_routes(app, body, root=None):
    jobs, seen = cj.Jobs(root or cj.RUNS), {}

    def listed():
        """The jobs with the verdict of each finished one, read again only when its job file has changed."""
        rows = jobs.list()
        for j in rows:
            if j["state"] == "finished":
                f = jobs.folder(j["id"])
                key = (j["id"], (f / "job.json").stat().st_mtime_ns)
                if key not in seen:
                    seen[key] = verdict(f)
                j["verdict"] = seen[key]
        return rows
    app.state.cfd = jobs

    def reply(o, status=200):
        """JSON as it is. The server's usual wording pass would change the names of commands and variables in the messages."""
        return Response(json.dumps(clean(o, text=False), allow_nan=False, separators=(",", ":")), status, media_type="application/json")

    async def call(fn, *a, **k):
        return await asyncio.get_running_loop().run_in_executor(None, functools.partial(fn, *a, **k))

    def route(method, path):
        """Register an endpoint, with the CFD errors as JSON: 404 no such job, 409 computer busy, 422 anything else."""
        def deco(fn):
            @functools.wraps(fn)
            async def inner(*a, **k):
                try:
                    r = await fn(*a, **k)
                except of.OpenFOAMError as e:
                    code, status = ("not_found", 404) if isinstance(e, cj.NotFound) else ("busy", 409) if isinstance(e, cj.Busy) else ("cfd", 422)
                    return reply(dict(error=dict(code=code, message=str(e), errors=[], fields=[], paths=[])), status)
                return r if isinstance(r, Response) else reply(r)
            return app.api_route("/api/cfd" + path, methods=[method])(inner)
        return deco

    def options(d):
        where = d.get("where", "local")
        if where not in ("local", "github"):
            raise inputs.InputError([dict(path="where", message="local or github")])
        m = of.machine()
        hours = _number(d, "time_limit_h", 0.01, 240, float)
        return dict(where=where, nprocs=_number(d, "nprocs", 1, m["cores"]), time_limit=hours * 3600 if hours else None)

    @route("GET", "")
    async def cfd_overview():
        inst = await call(of.find_install)
        return dict(openfoam=dict(found=inst is not None, source=inst.source if inst else None, message=None if inst else of.MISSING),
                    github=dict(found=await call(github.available), message=github.MISSING, note="Runs on GitHub are public"),
                    machine=await call(of.machine), reserve_gb=of.RESERVE_GB,
                    engine_kinds=[dict(kind=k, title=v, **cases.ENGINE_INPUTS[k]) for k, v in cases.ENGINE_KINDS.items()],
                    defaults=dict(cells_across=cases.CELLS_ACROSS, iterations=cases.ITERATIONS))

    @route("GET", "/cases")
    async def cfd_cases():
        return dict(cases=await call(jobs.cases))

    @route("POST", "/predict")
    async def cfd_predict(request: Request):
        return await call(jobs.predict, **_source(await body(request)))

    @route("POST", "/collector/versions")
    async def cfd_versions(request: Request):
        d = await body(request)
        src = _source(dict(config=d.get("config"), kind="collector"))
        return await call(collector_versions, src["config"])

    @route("POST", "/collector")
    async def cfd_collector(request: Request):
        d = await body(request)
        src = _source(dict(config=d.get("config"), kind="collector"))
        ring = (await call(jobs.predict, **src))["prediction"]["ring"]
        spec = src["config"].get("manifold_shape") or {}
        return await call(collector_result, jobs, ring, spec.get("target", ManifoldShape.model_fields["target"].default))

    @route("GET", "/jobs")
    async def cfd_jobs():
        return dict(jobs=await call(listed))

    @route("POST", "/jobs")
    async def cfd_new(request: Request):
        d = await body(request)
        src, opts = _source(d), options(d)
        if opts["where"] == "github" and "case" not in src:
            raise inputs.InputError([dict(path="where", message="runs on GitHub are public, so only the named cases can go there")])
        jid = await call(jobs.create, **src)
        if d.get("start", True):
            try:
                await call(jobs.start, jid, **opts)
            except of.OpenFOAMError as e:               # the case is written and can be started later, so say why it did not start
                return dict(await call(jobs.get, jid), started=False, not_started=str(e))
        return dict(await call(jobs.get, jid), started=bool(d.get("start", True)))

    @route("GET", "/jobs/{jid}")
    async def cfd_job(jid: str):
        return dict(await call(jobs.get, jid), planes=await call(cases.planes, jobs.folder(jid)))

    @route("POST", "/jobs/{jid}/start")
    async def cfd_start(jid: str, request: Request):
        await call(jobs.start, jid, **options(await body(request)))
        return await call(jobs.get, jid)

    @route("POST", "/jobs/{jid}/stop")
    async def cfd_stop(jid: str):
        await call(jobs.stop, jid)
        return await call(jobs.get, jid)

    @route("GET", "/jobs/{jid}/history")
    async def cfd_history(jid: str, points: int = 400):
        folder, points = jobs.folder(jid), min(max(points, 2), 5000)
        try:
            watch = await call(cases.monitor, folder, points)
        except of.OpenFOAMError:                        # the solver has not written any yet
            watch = dict(iteration=[], series=[])
        return dict(residuals=await call(of.residuals, folder, points), monitor=watch)

    @route("GET", "/jobs/{jid}/results")
    async def cfd_results(jid: str):
        return await call(cases.read, jobs.folder(jid))

    @route("GET", "/jobs/{jid}/fields/{plane}")
    async def cfd_field(jid: str, plane: str, format: str = "json"):
        f = await call(cases.field, jobs.folder(jid), plane)
        if format == "png":
            buf = io.BytesIO()
            await call(fields.png, f, buf)
            return Response(buf.getvalue(), media_type="image/png")
        return f

    def gz(data):
        return Response(data, media_type="application/json", headers={"Content-Encoding": "gzip"})

    @route("GET", "/movie")
    async def cfd_demo_movie(kind: str = "startup"):
        return gz(await call((movie.MANIFOLD if kind == "manifold" else movie.DEMO).read_bytes))

    @route("GET", "/jobs/{jid}/movie")
    async def cfd_movie(jid: str):
        return gz(await call(movie.packed, jobs.folder(jid)))

    @route("GET", "/jobs/{jid}/log")
    async def cfd_log(jid: str, stage: str | None = None):
        return await call(jobs.log, jid, stage)

    @route("GET", "/jobs/{jid}/outside.zip")
    async def cfd_outside(jid: str):
        doc, tables = await call(cases.outside_result, jobs.folder(jid))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("result.yaml", doc if isinstance(doc, str) else yaml.safe_dump(doc, sort_keys=False))
            for name, text in tables.items():
                z.writestr(name, text)
        return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{jid}-result.zip"'})

    @route("GET", "/jobs/{jid}/case.zip")
    async def cfd_pack(jid: str):
        return Response(await call(jobs.pack, jid), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{jid}.zip"'})
