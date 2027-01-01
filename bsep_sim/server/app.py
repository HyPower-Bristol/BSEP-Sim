# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""FastAPI app: REST under /api, WebSocket at /ws, test page at /dev, run files at /files/runs/, the built docs site (mkdocs, read only) at /wiki/.

Local only: refuses requests whose Host or Origin is not 127.0.0.1 / localhost / [::1], and binds 127.0.0.1.
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import copy
import csv
import io
import json
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import yaml
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse, Response

from bsep_sim import ranks
from bsep_sim.cad import collector, fittings
from bsep_sim.engine import provenance
from bsep_sim.server import catalog, compute, inputs, perf, prep, quantities, schema, store, tier3, wiki
from bsep_sim.server import job_list
from bsep_sim.server.job_list import JobList
from bsep_sim.server.jsonio import clean, dumps
from bsep_sim.server.workers import JobError, Pool, code_stamp

PROTOCOL = 1
HOSTS = {"127.0.0.1", "localhost", "[::1]", "::1", "testserver"}
STATIC = Path(__file__).parent / "static"
WEB = Path(__file__).resolve().parents[1] / "web"
PREVIEW_STATIONS = 40
PREVIEW_FROM = 100          # full run at or above this many stations gets a coarse preview first


def _tris(V, F):
    """Positions and flat normals of every triangle corner, as the 3-D view reads them."""
    t = V[F]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    return dict(positions=np.round(t.ravel(), 3).tolist(), normals=np.round(np.repeat(n, 3, axis=0).ravel(), 3).tolist())


class JSON(Response):
    media_type = "application/json"

    def render(self, content):
        return dumps(content).encode()


def err_body(code, message, errors=None, fields=None, paths=None, **more):
    return dict(error=dict(code=code, message=message, errors=errors or [], fields=fields or [], paths=paths or [], **more))


def _range_message(what):
    return f"these inputs give a number the model cannot work with ({what}). Look for a value far outside its usual range"


def classify(e):
    """Exception -> (http status, error body)."""
    if isinstance(e, JobError):
        d = e.data
        if d.get("not_available"):
            return 501, err_body("not_available", d["message"])
        if d["type"] == "InputError":
            return 422, err_body("invalid_input", d["message"], d.get("errors"))
        if d["type"] == "StateError":
            return 422, err_body("states", d["message"], fields=d.get("fields"))
        if d["type"] in ("ValueError", "RuntimeError", "KeyError"):
            return 422, err_body("model", d["message"])
        if d["type"] in ("ZeroDivisionError", "OverflowError", "FloatingPointError"):
            return 422, err_body("model", _range_message(d["message"]))
        return 500, err_body("server", f"{d['type']}: {d['message']}")
    if isinstance(e, inputs.Outdated):
        return 409, err_body("outdated", e.errors[0]["message"], version=e.version)
    if isinstance(e, inputs.InputError):
        return 422, err_body("invalid_input", str(e), e.errors)
    if isinstance(e, quantities.StateError):
        return 422, err_body("states", str(e), fields=e.fields, paths=e.paths)
    if isinstance(e, tier3.NotAvailable):
        return 501, err_body("not_available", str(e))
    if isinstance(e, ArithmeticError) or (isinstance(e, ValueError) and str(e) == "math domain error"):
        return 422, err_body("model", _range_message(e))
    if isinstance(e, (ValueError, RuntimeError)):
        return 422, err_body("model", f"{type(e).__name__}: {e}")
    return 500, err_body("server", f"{type(e).__name__}: {e}")


class State:
    """Process-wide: the worker pool and the thread that runs tier 1 (CEA is not re-entrant, so one at a time)."""

    def __init__(self, workers=2):
        self.pool = Pool(workers)
        self.jobs = JobList(self.pool)
        self.fast = ThreadPoolExecutor(1, thread_name_prefix="tier1")
        self.t_start = time.time()
        self.stamp0 = code_stamp()


def create_app(workers=2, warm=True) -> FastAPI:
    st = State(workers)

    @contextlib.asynccontextmanager
    async def lifespan(app):
        perf.install()
        st.pool.start(asyncio.get_running_loop())
        if warm:        # in the background: the first tier 1 request waits for it in the same thread, and a close during start-up does not
            asyncio.get_running_loop().run_in_executor(st.fast, _warm).add_done_callback(lambda f: f.cancelled() or not f.exception() or print(f"warm-up failed: {f.exception()}", flush=True))
        yield
        from bsep_sim.server import render_tasks
        render_tasks.cancel()
        st.pool.shutdown()
        st.fast.shutdown(wait=False, cancel_futures=True)

    app = FastAPI(title="BSEP-Sim live server", version="1", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.s = st

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        host = urlparse("//" + (request.headers.get("host") or "")).hostname or ""
        host = f"[{host}]" if ":" in host else host
        if host not in HOSTS:
            return JSON(err_body("forbidden", "local requests only"), status_code=403)
        origin = request.headers.get("origin")
        if origin and (urlparse(origin).hostname or "") not in {h.strip("[]") for h in HOSTS}:
            return JSON(err_body("forbidden", "cross-origin request refused"), status_code=403)
        up = request.url.path.startswith("/api/upload")          # a measured-fire file chosen on this computer: raw bytes, larger limit
        if not up and request.method in ("POST", "PUT", "PATCH") and "json" not in (request.headers.get("content-type") or ""):
            if int(request.headers.get("content-length") or 0) > 0:
                return JSON(err_body("invalid_input", "send application/json"), status_code=415)
        if int(request.headers.get("content-length") or 0) > (store.UPLOAD_MAX if up else inputs.MAX_BYTES):
            return JSON(err_body("invalid_input", "request larger than the limit"), status_code=413)
        try:
            return await call_next(request)
        except Exception as e:      # noqa: BLE001 - mapped to a JSON error, never swallowed
            code, body = classify(e)
            return JSON(body, status_code=code)

    async def body(request: Request) -> dict:
        raw = await request.body()
        if len(raw) > inputs.MAX_BYTES:
            raise inputs.InputError("request body too large")
        if not raw:
            return {}
        try:
            d = json.loads(raw)
        except json.JSONDecodeError as e:
            raise inputs.InputError(f"not valid JSON: {e}") from e
        if not isinstance(d, dict):
            raise inputs.InputError("expected a JSON object")
        inputs.check_size(d)
        return d

    def config_from(d, require=True):
        """-> (config dict after patch and states, quantity info | None, EngineConfig)."""
        base = d.get("config")
        if base is None and d.get("preset"):
            base = store.get_preset(d["preset"])
        if base is None and d.get("design"):
            base = store.get_design(d["design"])
        if base is None:
            if require:
                raise inputs.InputError([dict(path="config", message="send `config` (or `preset` / `design`)")])
            base = {}
        cd = inputs.apply_patch(base, d.get("patch"), d.get("merge"))
        if d.get("stations") is not None:
            n = d["stations"]
            for k in cd.get("cooling") or []:
                k["n_stations"] = n
        cd, info = compute.resolve_states(cd, d.get("states", d.get("quantities")))
        cfg, errs = inputs.validate(cd)
        if cfg is None:
            raise inputs.InputError(errs)
        return cd, info, cfg

    async def in_fast(fn, *a):
        """Run on the one tier-1 thread, so that edits are answered in order and the page is not held up."""
        return await asyncio.get_running_loop().run_in_executor(st.fast, lambda: fn(*a))

    async def job(kind, payload, affinity=None, on_progress=None):
        return await st.pool.run(kind, payload, on_progress, affinity)

    # ---- meta ----------------------------------------------------------------------------------------------------
    @app.get("/api/health")
    async def health():
        return JSON(dict(ok=True, version=provenance.version_text(), protocol=PROTOCOL, workers=len(st.pool.workers), ready=sum(w.ready for w in st.pool.workers),
                         uptime_s=time.time() - st.t_start, code_stale=code_stamp() > st.stamp0 + 0.5))

    @app.get("/api/schema")
    async def get_schema(json_schema: bool = False):
        out = dict(groups=schema.groups(), fields=schema.field_list(), station_limits=list(inputs.STATIONS),
                   limits=dict(max_request_bytes=inputs.MAX_BYTES, max_circuits=inputs.MAX_CIRCUITS))
        if json_schema:
            out["json_schema"] = schema.json_schema()
        return JSON(out)

    @app.get("/api/quantities")
    async def get_quantities():
        return JSON(dict(states=list(quantities.STATES), quantities=quantities.CORE, degrees_of_freedom=list(quantities.BASE),
                         note=quantities.__doc__))

    @app.get("/api/tasks")
    async def get_tasks():
        return JSON(dict(tasks=[dict(name=k, description=v) for k, v in tier3.DESCRIPTIONS.items()]))

    @app.get("/api/metrics")
    async def get_metrics():
        return JSON(catalog.metrics())

    @app.post("/api/metrics")
    async def metrics_of_design(request: Request):
        """The optimiser's goals, each with available and why for the config sent with the request."""
        from bsep_sim.optimise import list_metrics
        d = await body(request)
        return JSON(dict(optimiser=list_metrics(d.get("config") or {})))

    @app.get("/api/heatloads")
    async def get_heatloads():
        return JSON(dict(heat_loads=catalog.heat_loads()))

    @app.get("/api/liners")
    async def get_liners():
        from bsep_sim.materials.liner import LINERS
        out = {}
        for n in LINERS:
            se, md = compute.strength_end(n), compute.melting_data(n)
            out[n] = dict(strength_end=dict(value=se[0], source=se[1]) if se else None, melting=dict(value=md[0], source=md[1]) if md else None)
        return JSON(dict(liners=out))

    @app.get("/api/sweeps")
    async def get_sweeps():
        return JSON(dict(sweeps=catalog.SWEEPS))

    # ---- presets and designs ---------------------------------------------------------------------------------------
    @app.get("/api/fitting-files")
    def fitting_files():
        return JSON(dict(folder=str(fittings.folder()), files=fittings.files()))

    @app.get("/api/fitting")
    def fitting(size: str, thread: str, file: str | None = None, flip: bool = False):
        try:
            return JSON(fittings.mesh(size, thread, file or None, flip))
        except Exception as e:      # a user's own CAD file can fail in gmsh or trimesh in many ways: the message reaches the page
            return JSON(dict(error=str(e) or type(e).__name__), status_code=400)

    @app.get("/api/collector")
    def collector_mesh(r_in: float, x_head: float, area: float, n_channels: int, side: float | None = None, side_end: float | None = None,
                       blend: float | None = None, passages: int | None = None, bore: float | None = None, angle: float | None = None, version: str | None = None, stl: bool = False, name: str = ""):
        """The built-in manifold's inner fluid volume (mm in, mm out; side, side_end, blend and bore in mm, angle in deg)."""
        try:
            if not (0 < r_in < 2000 and abs(x_head) < 1e4 and 0 < area < 1e6 and 0 < n_channels < 5000 and all(v is None or 0 <= v <= 50 for v in (side, side_end, blend, bore))
                    and (angle is None or 0 <= angle <= 10) and bore != 0
                    and (passages is None or 1 <= passages <= 6) and side != 0 and side_end != 0):
                raise ValueError("a size is out of range")
            if version == "topology":
                V, F, used, volume = collector.topology_at(r_in, x_head, n_channels)
            else:
                V, F, used, volume = collector.fluid(r_in, x_head, area, n_channels, printable=True, side=side, side_end=side_end, blend=blend, passages=passages, bore=bore, angle=angle)
        except ImportError:
            return JSON(dict(error="manifold3d is not installed: pip install -e '.[cad]'"), status_code=400)
        except ValueError as e:
            return JSON(dict(error=str(e)), status_code=400)
        if stl:
            stem = "".join(c if c.isascii() and (c.isalnum() or c in "._-") else "_" for c in name)[:60] or "engine"
            return Response(collector.stl(V, F), media_type="model/stl", headers={"Content-Disposition": f'attachment; filename="{stem}_manifold_fluid_volume.stl"'})
        return JSON(dict(_tris(V, F), sizes=used, volume_mm3=volume, tuned=collector.tuned(n_channels, area)))

    eng_params = {}      # as body_params below, for the engraving page

    def _flange(body):
        """The part of `body` that sets the flange every other page and part stands on."""
        keep = {k: v for k, v in (body or {}).items() if k in ("flange_t", "bolts") and v is not None}
        return dict(body=keep) if keep else {}

    def _eng_params(cfg, cad_params, EngineConfig):
        cfg = {k: v for k, v in cfg.items() if k not in ("body", "engraving", "mount", "isogrid")} | _flange(cfg.get("body"))
        key = json.dumps(cfg, sort_keys=True)
        P = eng_params.get(key)
        if P is None:
            if len(eng_params) > 7:
                eng_params.clear()
            P = eng_params[key] = cad_params.build_params(EngineConfig.model_validate(cfg))
        return P

    body_params = {}      # config without `body` and `mount` -> CAD parameters and thrust: they take seconds and the features do not change them

    def body_design(d):
        from bsep_sim.cad import params as cad_params
        from bsep_sim.engine.analysis import analyze
        from bsep_sim.engine.config import Body, EngineConfig, Engraving, Isogrid, Mount
        cfg = dict(d["config"])
        marks = cfg.pop("engraving", None)
        spec, mount, grid = cfg.pop("body", None), cfg.pop("mount", None), cfg.pop("isogrid", None)
        grid = None if grid is None else Isogrid.model_validate(grid).model_dump()
        spec = Body.model_validate(spec or {}).model_dump()
        mount = Mount.model_validate(mount).model_dump() if mount else None
        cfg |= _flange(spec)
        key = json.dumps(cfg, sort_keys=True)
        got = body_params.get(key)
        if got is None:
            if len(body_params) > 7:
                body_params.clear()
            c = EngineConfig.model_validate(cfg)
            got = body_params[key] = (cad_params.build_params(c), float(analyze(c, run_regen=False).thrust), c)
        if grid and marks:      # the pattern leaves the marks bare
            got = (dict(got[0], engraving=Engraving.model_validate(marks).model_dump()), *got[1:])
        return spec, mount, grid, got

    def grid_shell(grid, P, thrust, cfg):
        """What structures/isogrid.analyse needs about the shell under the pattern."""
        from bsep_sim.cad import isogrid as solid
        from bsep_sim.materials import liner
        from bsep_sim.structures import allowables as al
        u0, u1 = solid.extent(P, grid)
        near = [r for u, r in zip(P["wall"]["z"], P["wall"]["ro"]) if u0 <= u <= u1]
        ten, mod, _ = al.liner_conditions(cfg.liner, cfg.structures, ("wrought_SM_T19", "wrought_SM_T4", "wrought_SM_T5"))
        return dict(R=max(near) / 1e3, L=(u1 - u0) / 1e3, t0=P["wall"]["clo"] / 1e3, thrust=thrust, rho=liner.thermal_mass(cfg.liner)[1],
                    E=al.youngs_modulus(grid["temperature"], mod, True), Sy=al.yield_strength(grid["temperature"], ten, True))

    def grid_report(grid, shell, P, volume):
        """Rows and check lines for the page."""
        from bsep_sim.structures import isogrid as mech
        kg = volume * 1e-9 * shell["rho"]
        rows = [["Cell width at the widest point", f"{2 * np.pi * shell['R'] / grid['cells'] * 1e3:.1f} mm"],
                ["Mass added", f"{kg * 1e3:.0f} g"]]
        faults = mech.print_faults(grid, P["defaults"]["min_wall"] / 1e3)
        if grid["mode"] == "look":
            return rows, [], faults
        if grid["pattern"] == "hex" or grid["twist"]:
            why = "hexagons" if grid["pattern"] == "hex" else "a spiralled pattern"
            return rows, [["Buckling and stress", "NOT CHECKED", f"no smeared-rib method here for {why}"]], faults
        r = mech.analyse(grid, shell)
        rows += [["Compression checked, with the factor", f"{r['N'] / 1e3:.0f} kN/m"], ["Whole shell buckles at", f"{r['Ncr'] / 1e3:.0f} kN/m"], ["The same shell with no ribs buckles at", f"{mech.plain_buckling(shell['t0'], shell['R'], shell['E']) / 1e3:.0f} kN/m"],
                 ["Bending stiffness over the plain shell", f"{r['stiffness']:.1f} times"], ["Highest skin stress", f"{r['skin_stress'] / 1e6:.0f} MPa"],
                 ["Highest rib stress", f"{r['rib_stress'] / 1e6:.0f} MPa"]]
        checks = [[name, "PASS" if m >= 0 else "FAIL", "margin over 100" if m > 100 else f"margin {m:.2f}"] for name, m in r["margins"].items()]
        if any(m["on"] and m["place"] != "flange" for m in (P.get("engraving") or {}).get("marks", [])):
            checks.append(["Ribs left off round engraved marks", "NOT CHECKED", "the margins above are for the full pattern"])
        return rows, checks, faults

    @app.post("/api/isogrid/optimise")
    def isogrid_optimise(d: dict):
        """The lightest pattern that passes the checks, beside the one set by hand."""
        try:
            from bsep_sim.structures import isogrid as mech
            _, _, grid, (P, thrust, cfg) = body_design(d)
            if not grid or grid["mode"] != "functional" or grid["pattern"] == "hex" or grid["twist"]:
                return JSON(dict(error="the search needs a functional pattern that is not hexagonal or spiralled"), status_code=400)
            shell = grid_shell(grid, P, thrust, cfg)
            got = mech.optimise(grid, shell, P["defaults"]["min_wall"] / 1e3)
            if not got:
                return JSON(dict(error="no rib size on the search grid passes every check at this load and stiffness"), status_code=400)
            best, r = got
            now = mech.analyse(grid, shell)
            show = lambda s, a: [s["cells"], f"{s['rib_w'] * 1e3:g}", f"{s['rib_h'] * 1e3:g}", f"{s['skin'] * 1e3:g}", f"{a['mass'] * 1e3:.0f}",
                                 f"{a['stiffness']:.1f}", "PASS" if min(a["margins"].values()) >= 0 else "FAIL"]
            return JSON(dict(best={k: best[k] for k in ("cells", "rib_w", "rib_h", "skin")}, now=show(grid, now), found=show(best, r)))
        except Exception as e:
            return JSON(dict(error=str(e) or type(e).__name__), status_code=400)

    @app.post("/api/body")
    def body_mesh(d: dict):
        """Preview solids of config `body` and `mount`, in the view frame: x = distance from the injector face, then the two CAD cross axes (mm).
        With `stl`, the mount's separate part as a finer STL file."""
        try:
            from bsep_sim.cad import body as feat
            from bsep_sim.cad import fittings, mounts, outlet, sketch
            spec, mount, grid, (P, thrust, cfg) = body_design(d)
            if d.get("stl"):
                part = mounts.bracket(P, mount, 0.7) if mount else None
                if not part:
                    return JSON(dict(error="this mount has no separate part"), status_code=400)
                with tempfile.TemporaryDirectory() as tmp:
                    f = Path(tmp) / "mount.stl"
                    feat.write_stl(f, [part[1:3]])
                    return Response(f.read_bytes(), media_type="model/stl")
            meshes, notes = feat.preview(P, spec, h=1.0)
            from bsep_sim.structures import mount_checks
            rows, checks = [], []
            if mount:
                more, why = mounts.preview(P, mount, h=1.0)
                if mounts.bracket_type(mount) and not spec.get("scallop"):
                    meshes.append(("flange", *feat._flange(P, dict(scallop=0), 2.0, True)))      # so that the bracket is not drawn in mid air
                fit = {}
                for port in ("inlet", "outlet"):
                    f = getattr(cfg.fittings, port) if cfg.fittings else None
                    if f:
                        m = fittings.mesh(f.size, f.thread, f.file, f.flip)
                        if not (port == "outlet" and cfg.collector and cfg.collector.route == "manifold"):
                            fit[port] = (m["u_max_mm"], m["radius_mm"])
                rows = mounts.report(P, mount, thrust, coflow=bool(cfg.cooling) and cfg.cooling[0].direction == "co", fitting=fit)
                meshes, notes = meshes + more, notes + why
                checks = mount_checks.check_mount(P, mount, cfg, thrust)
            iso = None
            if grid:
                from bsep_sim.cad import isogrid as solid
                got = solid.shell(P, grid, mount, h=0.6, hidden=False)
                if got:
                    meshes.append(("isogrid", *got[0]))
                    notes = notes + got[2]
                    iso = dict(zip(("rows", "checks", "faults"), grid_report(grid, grid_shell(grid, P, thrust, cfg), P, got[1])))
                else:
                    notes.append("No room for a rib pattern between the manifold rings in the chosen range.")
            zc0, bosses = P["frame"]["zc0"], {}
            # what the ports and features stand on, for the view cut open: the finished engine, which has it, is drawn whole only
            if not any(m[0] == "flange" for m in meshes):
                meshes.insert(0, ("cut-flange", *feat._flange(P, dict(scallop=0), 2.0, True)))
            try:
                for ring in ("head_ring", "exit_ring"):
                    V, F = outlet.ring_mesh(P, ring)
                    meshes.insert(0, (f"cut-{ring.replace('_', '-')}", V, F, feat.corner_normals(V, F)))
            except ImportError:      # as for the bosses below, which say so
                pass
            for ring in ("exit_ring", "head_ring"):
                q = P["parts"][ring]["port"]
                if "face" not in q:
                    continue
                port = "outlet" if (ring == "head_ring") != (cfg.cooling[0].direction == "co") else "inlet"
                (x, y, z), (i, j, k) = q["face"], q["axis"]
                bosses[port] = [round(z - zc0, 4), x, y, k, i, j]      # middle of the boss's face and the way out of it, view frame
                try:
                    V, F = outlet.boss_mesh(P, ring)
                except ImportError:      # the rest of the preview needs no manifold3d, so it is still drawn
                    notes = notes + [f"The {port} boss is not drawn: pip install -e '.[cad]'"]
                else:
                    meshes.insert(0, (f"{port}-boss", V, F, feat.corner_normals(V, F)))
            b64 = lambda x: base64.b64encode(np.ascontiguousarray(x, "<f4").tobytes()).decode()
            return JSON(dict(notes=notes, rows=rows, checks=checks, sketch=sketch.sketch(P, spec, mount, grid), body_checks=mount_checks.check_body(P, spec, cfg, thrust), iso=iso, ports=bosses, meshes=[dict(name=n, positions=b64(np.c_[V[:, 2] - zc0, V[:, 0], V[:, 1]][F]), normals=b64(N[..., [2, 0, 1]])) for n, V, F, N in ((n, sketch.seat(P, n, V), F, N) for n, V, F, N in meshes)]))
        except ImportError as e:
            return JSON(dict(error=str(e)), status_code=400)
        except Exception as e:      # an engine that cannot be drawn says why on the page
            return JSON(dict(error=str(e) or type(e).__name__), status_code=400)

    @app.post("/api/fittings")
    def fittings_placed(d: dict):
        """Check rows of the chosen fittings on the CAD parts. With `stl`, the fittings as an STL file, placed as in the engine assembly."""
        try:
            from bsep_sim.cad import body as feat
            from bsep_sim.cad import params as cad_params
            from bsep_sim.engine.config import EngineConfig
            P = _eng_params(d["config"], cad_params, EngineConfig)
            if d.get("stl"):
                with tempfile.TemporaryDirectory() as tmp:
                    f = Path(tmp) / "fittings.stl"
                    feat.write_stl(f, [(V, F) for _, V, F in fittings.placed(P)])
                    return Response(f.read_bytes(), media_type="model/stl")
            return JSON(dict(rows=fittings.rows(P)))
        except ImportError:
            return JSON(dict(error="manifold3d is not installed: pip install -e '.[cad]'"), status_code=400)
        except Exception as e:      # an engine that cannot be drawn, or a maker's file that does not load, says why on the page
            return JSON(dict(error=str(e) or type(e).__name__), status_code=400)

    @app.post("/api/collector/check")
    def collector_check(d: dict):
        """Strength rows of the built-in manifold's shell (structures/mount_checks.py, UNVALIDATED)."""
        try:
            from bsep_sim.cad import params as cad_params
            from bsep_sim.engine.config import EngineConfig
            from bsep_sim.structures import mount_checks
            cfg = EngineConfig.model_validate({k: v for k, v in d["config"].items() if k not in ("body", "engraving", "mount", "isogrid")})
            spec = cfg.collector.model_dump() if cfg.collector and cfg.collector.route == "manifold" else None
            if not spec:
                return JSON(dict(rows=[]))
            P = None if spec["version"] == "topology" else _eng_params(d["config"], cad_params, EngineConfig)
            return JSON(dict(rows=mount_checks.check_manifold(P, spec, cfg)))
        except Exception as e:
            return JSON(dict(error=str(e) or type(e).__name__), status_code=400)

    @app.post("/api/engraving")
    def engraving_mesh(d: dict):
        """Preview solids of config `engraving`, in the view frame of /api/body. A cut is drawn as a dark film: the view does not subtract it."""
        try:
            from bsep_sim.cad import engraving as feat
            from bsep_sim.cad import params as cad_params
            from bsep_sim.cad.artwork import plate_rows
            from bsep_sim.engine.config import Engraving, EngineConfig
            cfg = dict(d["config"])
            spec = Engraving.model_validate(cfg.pop("engraving") or {}).model_dump()
            P = _eng_params(cfg, cad_params, EngineConfig)
            body_spec = cfg.get("body")
            spec["data"] = plate_rows(EngineConfig.model_validate(cfg))
            rows = feat.build(dict(P, body=body_spec) if body_spec else P, spec, h=0.2, skin=True)
            from bsep_sim.structures import mount_checks
            checks = mount_checks.check_engraving(P, spec, EngineConfig.model_validate({k: v for k, v in cfg.items() if k not in ("body", "mount", "isogrid")}))
            zc0 = P["frame"]["zc0"]
            b64 = lambda x: base64.b64encode(np.ascontiguousarray(x, "<f4").tobytes()).decode()
            for m in rows:
                if "V" in m:
                    V, F, N = m.pop("V"), m.pop("F"), m.pop("N")
                    m.update(positions=b64(np.c_[V[:, 2] - zc0, V[:, 0], V[:, 1]][F]), normals=b64(N[..., [2, 0, 1]]))
            return JSON(dict(marks=rows, checks=checks))
        except Exception as e:      # an engine that cannot be drawn says why on the page
            return JSON(dict(error=str(e) or type(e).__name__), status_code=400)

    @app.get("/api/presets")
    async def presets():
        return JSON(dict(presets=store.list_presets()))

    @app.get("/api/presets/{name}")
    async def preset(name: str):
        return JSON(store.opened("preset", name))

    @app.get("/api/designs")
    async def designs():
        return JSON(dict(designs=store.list_designs()))

    @app.get("/api/designs/{name}")
    async def design(name: str):
        return JSON(store.opened("design", name))

    @app.put("/api/designs/{name}")
    async def save(name: str, request: Request):
        d = await body(request)
        return JSON(store.save_design(name, d.get("config"), overwrite=d.get("overwrite", True), note=d.get("note") or "", base=d.get("base")))

    @app.post("/api/designs/{name}/duplicate")
    async def duplicate(name: str, request: Request):
        return JSON(store.duplicate_design(name, (await body(request)).get("to")))

    @app.post("/api/designs/{name}/rename")
    async def rename(name: str, request: Request):
        return JSON(store.rename_design(name, (await body(request)).get("to")))

    @app.post("/api/upload")
    async def upload(request: Request, name: str = ""):
        return JSON(store.save_upload(name, await request.body()))

    @app.post("/api/upload/vehicle")
    async def upload_vehicle(request: Request):
        """An OpenRocket or RASAero file put into the flight config sent with it (JSON: name, data in base64, flight)."""
        from starlette.concurrency import run_in_threadpool
        from bsep_sim.server.st_vehicle import import_vehicle
        raw = await request.body()
        try:
            d = json.loads(raw)
        except ValueError as e:
            raise inputs.InputError("the request is not JSON") from e
        return JSON(await run_in_threadpool(import_vehicle, d if isinstance(d, dict) else {}))

    @app.post("/api/upload/outside")
    async def upload_outside(request: Request):
        """A result of an outside program with its tables, as text, beside the design sent with it (JSON: config, states, params of
        the outside_compare task). Under /api/upload because tables are files and larger than a normal request."""
        from bsep_sim.server import outside_tasks
        raw = await request.body()
        if len(raw) > outside_tasks.MAX_BYTES:
            return JSON(err_body("invalid_input", f"the files are larger than {outside_tasks.MAX_BYTES // 1_000_000} MB together"), status_code=413)
        try:
            d = json.loads(raw)
        except (ValueError, RecursionError) as e:
            raise inputs.InputError("the request is not JSON") from e
        p = d.pop("params", None) if isinstance(d, dict) else None
        if not isinstance(p, dict):
            raise inputs.InputError("expected an object with config and params")
        inputs.check_size(d)                    # the design. The task checks the files
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(await job("task", dict(config=cd, task="outside_compare", params=p)))

    @app.delete("/api/designs/{name}")
    async def trash(name: str):
        return JSON(store.trash_design(name))

    @app.post("/api/designs-trash/restore")
    async def untrash(request: Request):
        return JSON(store.restore_design((await body(request)).get("token")))

    # ---- calculation -------------------------------------------------------------------------------------------------
    @app.post("/api/validate")
    async def validate(request: Request):
        d = await body(request)
        try:
            cd, info, cfg = await in_fast(config_from, d)
        except inputs.InputError as e:
            return JSON(dict(ok=False, errors=e.errors))
        except quantities.StateError as e:
            return JSON(dict(ok=False, errors=[dict(path=p, message=str(e)) for p in (e.paths or [""])], fields=e.fields))
        return JSON(dict(ok=True, errors=[], config=json.loads(cfg.model_dump_json()), quantities=info and dict(
            values=info["values"], states=info["states"], solved=info["solved"], limits=info["limits"])))

    @app.post("/api/resolve")
    async def resolve(request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(info or dict(patch={}))

    @app.post("/api/tier1")
    async def tier1(request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(await in_fast(compute.tier1, cfg, d.get("states", d.get("quantities")), d.get("limits"), 200, info))

    @app.post("/api/tier2")
    async def tier2(request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(await job("tier2", dict(config=cd, options=d.get("options") or {})))

    @app.post("/api/arrays")
    async def arrays(request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        r = await job("tier2", dict(config=cd, options=dict(d.get("options") or {}, hand_checks=False)))
        keys = d.get("keys")
        circ = [dict(index=c["index"], legs=[{k: v for k, v in leg.items() if not keys or k in keys or k in ("leg", "x_mm")}
                                              for leg in c["legs"]]) for c in r["circuits"]]
        return JSON(dict(circuits=circ, contour=r["contour"]))

    @app.post("/api/convergence")
    async def convergence(request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(await job("convergence", dict(config=cd, options=dict(d.get("options") or {}, n=d.get("n"), tolerance=d.get("tolerance")))))

    @app.post("/api/handcalc")
    async def handcalc(request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(await job("task", dict(config=cd, task="handcalc", params={})))

    @app.post("/api/ranges")
    async def ranges(request: Request):
        d = await body(request)
        base = d.get("config")
        if base is None and d.get("preset"):
            base = store.get_preset(d["preset"])
        cfg = compute.lenient(inputs.apply_patch(base or {}, d.get("patch"), d.get("merge")))
        q = d.get("states", d.get("quantities")) or {}
        return JSON(dict(sweeps=await in_fast(quantities.range_sweep, cfg, q)))

    @app.post("/api/task/{name}")
    async def task(name: str, request: Request):
        if gone := tier3.unavailable().get(name):
            raise tier3.NotAvailable(gone)
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(await job("task", dict(config=cd, task=name, params=d.get("params") or {})))

    @app.post("/api/sweeps/{name}")
    async def sweep(name: str, request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(await job("task", dict(config=cd, task="sweep", params=dict(d.get("params") or {}, name=name))))

    @app.post("/api/heatmap/{kind}")
    async def heatmap(kind: str, request: Request):
        d = await body(request)
        task_name = dict(engine="engine_section", wall="wall2d", flow="flow").get(kind)
        if task_name is None:
            raise inputs.InputError([dict(path="kind", message="one of engine, wall, flow")])
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(await job("task", dict(config=cd, task=task_name, params=d.get("params") or {})))

    @app.post("/api/surface")
    async def surface(request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        return JSON(await job("task", dict(config=cd, task="surface", params=d.get("params") or {})))

    @app.get("/api/ranks")
    async def ranks_table():
        return JSON(ranks.table())

    @app.get("/api/verify")
    async def verify():
        return JSON(await job("task", dict(config=_MINIMAL, task="verify", params={})))

    @app.get("/api/examples")
    async def examples():
        return JSON(await job("task", dict(config=_MINIMAL, task="examples", params={})))

    @app.get("/api/verify/table")
    async def verify_table(n: int = 60):
        return JSON(await job("task", dict(config=_MINIMAL, task="table_check", params=dict(n=n))))

    # ---- exports ---------------------------------------------------------------------------------------------------------
    @app.post("/api/export/{fmt}")
    async def export(fmt: str, request: Request):
        d = await body(request)
        cd, info, cfg = await in_fast(config_from, d)
        name = "".join(c if c.isalnum() or c in "._-" else "_" for c in cfg.name)[:60]
        if fmt == "yaml":
            return PlainTextResponse(yaml.safe_dump(json.loads(cfg.model_dump_json()), sort_keys=False), media_type="application/x-yaml",
                                     headers={"Content-Disposition": f'attachment; filename="{name}.yaml"'})
        if fmt in ("csv", "dxf"):
            text = await in_fast(_export_geometry, cfg, fmt, d.get("what", "contour")) if d.get("what", "contour") != "stations" or fmt == "dxf" \
                else _stations_csv(await job("tier2", dict(config=cd, options=dict(hand_checks=False))))
            return PlainTextResponse(text, media_type="text/csv" if fmt == "csv" else "image/vnd.dxf",
                                     headers={"Content-Disposition": f'attachment; filename="{name}_{d.get("what", "contour")}.{fmt}"'})
        if fmt == "zip":
            import zipfile
            buf = io.BytesIO()
            r2 = await job("tier2", dict(config=cd, options=dict(hand_checks=False))) if cfg.cooling else None
            t1 = await in_fast(compute.tier1, cfg, d.get("states", d.get("quantities")), None, 200, info)
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("design.yaml", yaml.safe_dump(json.loads(cfg.model_dump_json()), sort_keys=False))
                z.writestr("contour.csv", await in_fast(_export_geometry, cfg, "csv", "contour"))
                if cfg.cooling:
                    z.writestr("channels.csv", await in_fast(_export_geometry, cfg, "csv", "channels"))
                    z.writestr("stations.csv", _stations_csv(r2))
                summary = dict(performance=t1["perf"], geometry={k: v for k, v in t1["geometry"].items() if not k.startswith("contour")}, feed=t1["feed"],
                               limits=t1["limits"], cooling=None if r2 is None else dict(summary=r2["summary"], limits=r2["limits"]), flags=t1["flags"] + ([] if r2 is None else r2["flags"]))
                z.writestr("summary.json", dumps(summary))
                z.writestr("README.txt", "BSEP-Sim data export. All values SI unless a column name says otherwise (x and r in mm, pressures in bar where the column says bar). "
                           "design.yaml is the full engine file. The file summary.json holds the headline numbers, limits in force and flags. The CSV files are the contour, the channel "
                           "sections and the cooling-march stations.\n")
            return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}_data.zip"'})
        if fmt == "report":
            r = await job("task", dict(config=cd, task="report", params=d.get("params") or {}))
            r["urls"] = {k: "/files/runs/" + v for k, v in r["files"].items()}
            return JSON(r)
        raise inputs.InputError([dict(path="fmt", message="one of csv, yaml, dxf, zip, report")])

    @app.get("/files/runs/{path:path}")
    async def run_file(path: str):
        return FileResponse(inputs.safe_run_file(path))

    # ---- pages -------------------------------------------------------------------------------------------------------------
    @app.get("/dev", response_class=HTMLResponse)
    async def dev():
        return HTMLResponse((STATIC / "dev.html").read_text(encoding="utf-8"))

    @app.get("/")
    async def root():
        return RedirectResponse("/cae/", headers={"Cache-Control": "no-cache"})

    @app.get("/old")
    async def index():
        p = WEB / "index.html"
        return FileResponse(p, headers={"Cache-Control": "no-cache"}) if p.is_file() else HTMLResponse('<meta http-equiv="refresh" content="0;url=/dev">')

    @app.get("/web/{path:path}")
    async def web_file(path: str):
        p = (WEB / path).resolve()
        if WEB.resolve() not in p.parents or not p.is_file() or any(part.startswith(".") for part in Path(path).parts):
            return JSON(err_body("not_found", "no such file"), status_code=404)
        return FileResponse(p, headers={"Cache-Control": "no-cache"})

    @app.get("/api/wiki/status")
    async def wiki_status():
        return JSON(await asyncio.get_running_loop().run_in_executor(None, wiki.status))

    @app.get("/wiki")
    async def wiki_root():
        return RedirectResponse("/wiki/")

    @app.get("/wiki/{path:path}")
    async def wiki_file(path: str):
        """Read-only copy of the built docs site (mkdocs build). Hidden files, '..' and anything outside the site folder are refused."""
        nocache = {"Cache-Control": "no-cache"}
        if not (wiki.SITE / "index.html").is_file():
            return HTMLResponse(wiki.not_built_page(), headers=nocache)
        p, was_dir = wiki.resolve(path)
        if p is None:
            return HTMLResponse(wiki.missing_page(path), status_code=404, headers=nocache)
        if was_dir and path and not path.endswith("/"):
            return RedirectResponse(f"/wiki/{path}/")
        return FileResponse(p, headers=nocache)

    @app.get("/api/flight/example")
    async def flight_example():
        return JSON(dict(name="flight_example", config=inputs.load_yaml_file(inputs.CONFIGS / "flight_example.yaml")))

    @app.get("/api/gallery")
    async def gallery():
        return JSON(dict(groups=[dict(title=t, doc=d, images=[dict(url=u, caption=c) for u, c in im], withdrawn=w) for t, d, im, w in prep.gallery()],
                         tag=prep.WITHDRAWN_TAG))

    @app.get("/cfdimg/{path:path}")
    async def cfd_image(path: str):
        p = (prep.IMG / path).resolve()
        if prep.IMG.resolve() not in p.parents or not p.is_file() or p.suffix.lower() not in (".png", ".jpg", ".svg") or any(
                part.startswith(".") for part in Path(path).parts):
            return JSON(err_body("not_found", "no such image"), status_code=404)
        return FileResponse(p)

    @app.websocket("/ws")
    async def ws(sock: WebSocket):
        origin = sock.headers.get("origin")
        if origin and (urlparse(origin).hostname or "") not in {h.strip("[]") for h in HOSTS}:
            await sock.close(code=1008)
            return
        await sock.accept()
        await Session(st, sock, config_from, in_fast).serve()

    from bsep_sim.server import project_routes
    project_routes.add_routes(app, JSON, body, config_from, in_fast)
    from bsep_sim.server import wiring
    wiring.add_routes(app, JSON, body)
    from bsep_sim.server import cae
    cae.add_routes(app)
    from bsep_sim.server import cae_test
    cae_test.add_routes(app, JSON)
    from bsep_sim.server import materials_curves
    materials_curves.add_routes(app, JSON)
    from bsep_sim.server import cae_fix
    cae_fix.add_routes(app, JSON, body)
    from bsep_sim.server import cfd_jobs
    cfd_jobs.add_routes(app, body)
    from bsep_sim.server import cad_tasks
    cad_tasks.add_routes(app)
    from bsep_sim.server import render_tasks
    render_tasks.add_routes(app, JSON)
    return app


_MINIMAL = dict(name="x", operating=dict(pc=6e6, of=1.5, eta_cstar=0.94), chamber=dict(
    thrust=2000.0, eps=9.0, contraction=5.0, l_star=1.2, theta_conv_deg=30.0, r_cu_over_rt=1.0, r1_over_rt=4.0, r2_over_rt=0.382,
    divergent="cone", alpha_deg=15.0))


def _warm():
    cfg, _ = inputs.validate(_MINIMAL)
    compute.tier1(cfg)


def _export_geometry(cfg, fmt, what):
    from bsep_sim.geometry import export
    if what == "contour_displaced":
        from bsep_sim.nozzle.losses import displaced_contour
        if cfg.losses is None or not cfg.losses.boundary_layer:
            raise inputs.InputError([dict(path="losses", message="the design has no boundary-layer loss to take the displacement from")])
        res = compute.an.analyze(cfg.model_copy(update=dict(structures=None, transient=None, injector=None, injector_face=None, losses=cfg.losses.model_copy(update=dict(kinetics=False)))))
        if getattr(res, "boundary_layer", None) is None:
            raise inputs.InputError([dict(path="what", message="no boundary layer worked out: the nozzle is separated at this point")])
        res.contour, what = displaced_contour(res.contour, res.boundary_layer), "contour"
    else:
        res = compute.an.analyze(cfg.model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None, injector_face=None, screens=None)))
    chs = [compute.an.build_channels(k, res.contour) for k in (cfg.cooling or [])]
    if fmt == "dxf":
        import numpy as np
        x, r = np.asarray(res.contour.x) * 1e3, np.asarray(res.contour.r) * 1e3
        layers = {"CONTOUR": list(zip(x.tolist(), r.tolist())), "AXIS": [(float(x[0]), 0.0), (float(x[-1]), 0.0)]}
        if chs:
            rows = export.channel_rows(res.contour, chs[0], n=200)
            layers["LINER_COLD"] = [(q["x_mm"], q["r_channel_floor_mm"]) for q in rows]
            layers["CHANNEL_TOP"] = [(q["x_mm"], q["r_channel_roof_mm"]) for q in rows]
        return export.dxf_text(layers, True)
    if what == "contour":
        rows = export.contour_rows(res.contour)
    elif what == "channels":
        if not chs:
            raise inputs.InputError([dict(path="what", message="no cooling circuit")])
        k = cfg.cooling[0]
        rows = export.channel_rows(res.contour, chs[0], *sorted((compute.an._where(k.x_from, res.contour), compute.an._where(k.x_to, res.contour))))
    else:
        raise inputs.InputError([dict(path="what", message="one of contour, contour_displaced, channels, stations")])
    return _csv_text(rows)


def _csv_text(rows):
    from bsep_sim.textio import csv_row
    buf = io.StringIO()
    w = csv.DictWriter(buf, list(rows[0]))
    w.writeheader()
    w.writerows(map(csv_row, clean(rows)))
    return buf.getvalue()


def _stations_csv(r):
    rows = []
    for c in r["circuits"]:
        for leg in c["legs"]:
            keys = [k for k, v in leg.items() if isinstance(v, list)]
            for i in range(len(leg["x_mm"])):
                rows.append(dict(circuit=c["index"], leg=leg["leg"], **{k: leg[k][i] for k in keys}))
    return _csv_text(rows)


# ------------------------------------------------------------------------------------------------------------ WebSocket
class Session:
    """One socket = one design under edit. The server keeps the last full input (not results). Every outgoing message
    carries `v`, the version of the patch it was computed for."""

    def __init__(self, st, sock, config_from, in_fast):
        self.st, self.sock, self.config_from, self.in_fast = st, sock, config_from, in_fast
        self.base: dict | None = None
        self.v = 0
        self.last = {}          # last full request pieces (config dict, options) for `run`
        self.q = None           # quantity states of the session
        self.tasks3: dict[str, asyncio.Task] = {}
        self.run_task: asyncio.Task | None = None
        self.tasks: set[asyncio.Task] = set()
        self.sid = id(self)

    async def send(self, v, type_, **kw):
        try:
            await self.sock.send_text(dumps(dict(type=type_, v=v, **kw)))
        except (RuntimeError, WebSocketDisconnect):
            pass

    async def serve(self):
        sending = set()          # not among self.tasks, which every edit of the design cancels

        def tell(j):
            t = asyncio.get_running_loop().create_task(self.send(self.v, "job", job=j))
            sending.add(t)
            t.add_done_callback(sending.discard)
        self.st.jobs.listeners.add(tell)
        try:
            await self._serve()
        finally:
            self.st.jobs.listeners.discard(tell)

    async def _serve(self):
        await self.send(0, "hello", protocol=PROTOCOL, tiers=dict(tier1="performance, geometry, feed", tier2="cooling march"),
                        stations=list(inputs.STATIONS), tasks=list(tier3.TASKS), unavailable=tier3.unavailable())
        try:
            while True:
                text = await self.sock.receive_text()
                if len(text) > inputs.MAX_BYTES:
                    await self.send(self.v, "error", where="request", error=err_body("invalid_input", "message too large")["error"])
                    continue
                try:
                    m = json.loads(text)
                    if not isinstance(m, dict):
                        raise ValueError("expected an object")
                    inputs.check_size(m)
                except (ValueError, inputs.InputError) as e:
                    task = m.get("task") if isinstance(m, dict) and m.get("type") == "run" and isinstance(m.get("task"), str) else None        # so that the page does not wait for a task that was refused
                    await self.send(self.v, "error", where=f"task:{task[:80]}" if task else "request", error=err_body("invalid_input", str(e))["error"])
                    continue
                await self.handle(m)
        except WebSocketDisconnect:
            pass
        finally:
            self.cancel_all()

    def cancel_all(self, tier3_too=True):
        for t in list(self.tasks):
            t.cancel()
        if tier3_too:
            for t in list(self.tasks3.values()):
                t.cancel()

    async def handle(self, m):
        t = m.get("type")
        if t == "ping":
            return await self.send(self.v, "pong", t=m.get("t"))
        if t == "cancel":
            name = m.get("task")
            if name is None:
                self.cancel_all()
            elif str(name) in self.tasks3:      # one run stops, the results the other pages wait for go on
                self.tasks3[str(name)].cancel()
            return await self.send(self.v, "cancelled", what="all" if name is None else str(name))
        v = m.get("v")
        if not isinstance(v, int) or isinstance(v, bool):
            v = self.v + 1
        if v < self.v:
            return await self.send(v, "stale", message=f"newer version {self.v} already received")
        if t == "patch":
            self.v = v
            self.cancel_all(tier3_too=False)
            err = None
            try:
                self.update_input(m)
            except Exception as e:      # noqa: BLE001 - reported by on_patch, never closes the socket
                err = e
            self.spawn(self.on_patch(m, v, err, copy.deepcopy(self.base), self.q))
        elif t == "run":
            old = self.tasks3.pop(str(m.get("task")), None)
            if old:
                old.cancel()
            task = asyncio.create_task(self.on_run(m, v))
            self.tasks3[str(m.get("task"))] = task
            task.add_done_callback(lambda _t, k=str(m.get("task")): self.tasks3.get(k) is _t and self.tasks3.pop(k, None))
        else:
            await self.send(v, "error", where="request", error=err_body("invalid_input", f"unknown message type {t!r}. Use patch, run, cancel, ping")["error"])

    def spawn(self, coro):
        t = asyncio.create_task(coro)
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)

    def current(self, v):
        return v == self.v

    def update_input(self, m):
        """Apply the message's input change to the stored input at once (not inside the cancellable run), so a patch that is
        superseded before it starts is still part of the next one."""
        if any(k in m for k in ("config", "preset", "design")):
            base = m.get("config")
            if base is None and m.get("preset"):
                base = store.get_preset(m["preset"])
            if base is None and m.get("design"):
                base = store.get_design(m["design"])
            if base is None:
                raise inputs.InputError([dict(path="config", message="`config`, `preset` or `design` is empty")])
            self.base = inputs.normalise(base)
        for key in ("states", "quantities"):       # `states` is the name; `quantities` kept as an alias
            if key in m:
                if m[key] is not None and not isinstance(m[key], dict):
                    raise inputs.InputError([dict(path=key, message="expected an object of quantity states")])
                self.q = m[key]
        if self.base is None:
            raise inputs.InputError([dict(path="config", message="the first message needs `config`, `preset` or `design`")])
        opts = m.get("options") or {}
        if not isinstance(opts, dict):
            raise inputs.InputError([dict(path="options", message="expected an object")])
        self.base = inputs.apply_patch(self.base, m.get("patch"), m.get("merge"))
        if opts.get("stations") is not None:
            for k in self.base.get("cooling") or []:
                k["n_stations"] = opts["stations"]

    async def on_patch(self, m, v, input_error=None, base=None, q=None):
        """Every patch is answered: whatever goes wrong becomes a message, so the page never waits for a reply that will not come."""
        try:
            await self._on_patch(m, v, input_error, base, q)
        except Exception as e:      # noqa: BLE001 - reported to the client, never swallowed
            if self.current(v):
                await self.send(v, "error", where="input", error=classify(e)[1]["error"])

    async def _on_patch(self, m, v, input_error, base, q):
        t0 = time.perf_counter()
        ms = lambda: round((time.perf_counter() - t0) * 1e3, 1)      # noqa: E731
        try:
            if input_error is not None:
                raise input_error
            opts = dict(m.get("options") or {})
            cd, info, cfg = await self.in_fast(self.config_from, dict(config=base, quantities=q))
            if not self.current(v):
                return
            self.base = cd
            self.last = dict(config=cd, options=opts)
        except inputs.InputError as e:
            return await self.send(v, "validation", ok=False, errors=e.errors, ms=ms())
        except quantities.StateError as e:
            return await self.send(v, "validation", ok=False, errors=[dict(path=p, message=str(e)) for p in (e.paths or [""])], fields=e.fields,
                                   code="states", ms=ms())
        try:
            r1 = await self.in_fast(compute.tier1, cfg, self.q, opts.get("limits"), 200, info)
        except Exception as e:      # noqa: BLE001
            return await self.send(v, "error", where="tier1", error=classify(e)[1]["error"])
        if not self.current(v):
            return
        r1["input_ms"] = ms()
        await self.send(v, "tier1", data=r1)
        if cfg.cooling is None or opts.get("tier2") is False:
            return
        await self.tier2(cd, cfg, opts, v)

    async def tier2(self, cd, cfg, opts, v):
        n = cfg.cooling[0].n_stations
        prog = lambda stage: (lambda d: self.spawn(self.send(v, "progress", tier=2, stage=stage, **d)))      # noqa: E731
        try:
            if n >= opts.get("preview_from", PREVIEW_FROM) and opts.get("preview", True):
                cdp = copy.deepcopy(cd)
                for k in cdp["cooling"]:
                    k["n_stations"] = PREVIEW_STATIONS
                r = await self.st.pool.run("tier2", dict(config=cdp, options=dict(opts, hand_checks=False, print_3d=False)), prog("preview"), self.sid)
                if not self.current(v):
                    return
                r["stage"], r["n_stations"] = "preview", PREVIEW_STATIONS
                await self.send(v, "tier2", stage="preview", data=r)
            r = await self.st.pool.run("tier2", dict(config=cd, options=dict(opts, hand_checks=False)), prog("full"), self.sid)
            if not self.current(v):
                return
            r["stage"], r["n_stations"] = "full", n
            await self.send(v, "tier2", stage="full", data=r)
            if opts.get("hand_checks", True):
                h = await self.st.pool.run("hand", dict(config=cd, options=opts), None, self.sid)
                if self.current(v):
                    await self.send(v, "hand", data=h)
            if cfg.losses is not None and opts.get("losses", True):
                lo = await self.st.pool.run("losses", dict(config=cd, options=opts), None, self.sid)
                if self.current(v):
                    await self.send(v, "losses", data=lo)
        except asyncio.CancelledError:
            raise
        except Exception as e:      # noqa: BLE001
            if self.current(v):
                code, body = classify(e)
                await self.send(v, "error", where="tier2", error=body["error"])

    async def on_run(self, m, v):
        """Tier-3 task on request: {type: run, task, params, v?}; uses the session's current inputs unless `config` is sent."""
        name = m.get("task")
        try:
            if m.get("config") is not None or m.get("patch") is not None:
                cd, info, cfg = await self.in_fast(self.config_from, dict(config=m.get("config") or (self.last or {}).get("config"), patch=m.get("patch"),
                                                                              quantities=m.get("states", m.get("quantities"))))
            else:
                if not self.last:
                    raise inputs.InputError([dict(path="config", message="send a patch first or include `config`")])
                cd = self.last["config"]
                cfg, errs = inputs.validate(cd)
                if cfg is None:
                    raise inputs.InputError(errs)
            kind = "convergence" if name == "convergence" else "task"
            payload = dict(config=cd, task=name, params=m.get("params") or {}, options=dict(m.get("params") or {}, n=(m.get("params") or {}).get("n")))
            r = None
            if name in {j["task"] for j in self.st.jobs.jobs.values() if j["state"] == "done"}:          # the same question was answered by the job list
                r = await asyncio.to_thread(lambda: job_list.stored(job_list.key(kind, name, cfg, m.get("params"))))
            if r is None:
                r = await self.st.pool.run(kind, payload, lambda d: self.spawn(self.send(v, "progress", tier=3, task=name, **d)), self.sid)
            await self.send(v, "task", task=name, data=r)
        except asyncio.CancelledError:
            raise
        except Exception as e:      # noqa: BLE001
            code, body = classify(e)
            await self.send(v, "error", where=f"task:{name}", error=body["error"])


def serve(port=8765, workers=2):
    """Run on 127.0.0.1 only. Blocks until stopped."""
    import uvicorn
    print(f"BSEP-Sim is at http://127.0.0.1:{port}/cae/  ({workers} worker processes, stop it with Ctrl+C)", flush=True)
    uvicorn.run(create_app(workers), host="127.0.0.1", port=port, log_level="warning", ws_max_size=inputs.MAX_BYTES)
