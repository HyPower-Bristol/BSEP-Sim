# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The full render in the app: the finished engine (bsep_sim/cad/hero.py) for the live view, and pictures, turntable and build-up videos of it made by Blender.

  POST /api/render/body   {config, draft, have, peek, page}   the meshes the 3-D view draws, coarse and quick with `draft`; only the name of the shape with `peek`. `page` names the window: a newer design stops the drawing of the older one of the same window
  GET  /api/render                                 {blender, how, job}
  POST /api/render        {config, kind}           start a render (kind still, turntable or build); one at a time
  POST /api/render/cancel                          stop it
  GET  /files/render/{name}                        a finished picture or video

Both are a look model: no result changes and nothing on it is strength checked.
"""
from __future__ import annotations

import base64
import functools
import glob
import gzip
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path

import numpy as np
import yaml

SCENE = Path(__file__).resolve().parents[1] / "cad" / "hero_scene.py"
HOW = ("Blender is needed for the full render and was not found. Install Blender 4.0 or later from blender.org/download "
       "(on a Mac, drag it to Applications), or set the variable BSEP_BLENDER to the program's path, then press Check again.")
KINDS = dict(still=dict(view="full", samples=96, size=(1800, 2600), ext="png"), turntable=dict(view="turn", samples=24, size=(1920, 1080), ext="mp4", frames=192),
             build=dict(view="build", samples=32, size=(1920, 1080), ext="mp4", frames=1200))
OUT = Path(tempfile.gettempdir()) / "bsep_render"


def find_blender():
    named = os.environ.get("BSEP_BLENDER")
    if named:
        return named if Path(named).is_file() else None
    found = shutil.which("blender")
    if found:
        return found
    for pattern in ("/Applications/Blender.app/Contents/MacOS/Blender", r"C:\Program Files\Blender Foundation\Blender*\blender.exe"):
        hits = sorted(glob.glob(pattern))
        if hits:
            return hits[-1]
    return None


ASSUMED_WALL = 1e-3      # m, outer wall of a design that gives none, as in the Plain 3-D view
ASSUMED_NOTE = "Drawn with an outer wall of 1 mm: this design does not give one (`structures.closeout_thickness`)."


def _no_wall(cfg):
    return bool(cfg.cooling) and (cfg.structures is None or cfg.structures.closeout_thickness is None)


def check(config):
    """The validated config, or ValueError with the reason it cannot be drawn. For the picture alone, an outer wall that is not given is taken as ASSUMED_WALL."""
    from bsep_sim.cad import params
    from bsep_sim.engine.config import EngineConfig, Structures

    cfg = EngineConfig.model_validate(config)
    if _no_wall(cfg):
        cfg = cfg.model_copy(update=dict(structures=(cfg.structures or Structures()).model_copy(update=dict(closeout_thickness=ASSUMED_WALL))))
    why = params.unsupported(cfg)
    if why:
        raise ValueError("this engine cannot be drawn: " + "; ".join(why))
    return cfg


KEPT = 12      # finished engines on disk, about 7 MB each
_cache: dict[str, dict] = {}      # shape, and draft or not, -> the reply of /api/render/body
_lock = threading.Lock()
_drawing = {True: threading.Lock(), False: threading.Lock()}      # a draft does not wait for the detail of an older design
_wanted: dict[str, str] = {}      # window of the app -> the design whose detail it asked for last


@functools.cache
def _drawn_by():
    """Changes with the code that draws the engine, so an update never shows what an older version kept."""
    h = hashlib.sha256((importlib.util.find_spec("build123d") is not None).to_bytes(1, "big"))
    for f in sorted(SCENE.parent.glob("*.py")):
        if f.name not in ("film.py", "build_scene.py", "hero_scene.py"):
            h.update(f.read_bytes())
    return h.hexdigest()


def shape(P, config):
    """Names the finished engine: the same for every design that looks the same, whatever else was changed in it."""
    seen = {k: v for k, v in P.items() if k not in ("config", "name", "limits", "injector_note")}
    more = [config.get("liner"), (config.get("structures") or {}).get("joints"), config.get("fittings"), config.get("isogrid"), config.get("body")]
    return hashlib.sha256(json.dumps([_drawn_by(), seen, more], sort_keys=True, default=str).encode()).hexdigest()[:24]


def _keep(name, made):
    """The finished engine on disk, for the next time the app is started. The newest KEPT stay."""
    folder = OUT / "engines"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        part = folder / f"{name}.{os.getpid()}.part"
        part.write_bytes(gzip.compress(json.dumps(made).encode(), 1))
        part.replace(folder / f"{name}.json.gz")
        for old in sorted(folder.glob("*.json.gz"), key=lambda f: f.stat().st_mtime)[:-KEPT]:
            old.unlink(missing_ok=True)
    except OSError:      # a full or locked disk costs the next start some time, nothing else
        pass


def _kept(name):
    f = OUT / "engines" / f"{name}.json.gz"
    try:
        made = json.loads(gzip.decompress(f.read_bytes()))
        os.utime(f)
        return made
    except (OSError, EOFError, ValueError, zlib.error):
        return None


def body(config, draft=False, have=(), peek=False, page=""):
    """The meshes of the finished engine. `have`: shapes the page holds, which are not sent again. `peek`: only which shape it is."""
    from bsep_sim.cad import hero
    from bsep_sim.engine.config import EngineConfig

    cfg = check({k: v for k, v in config.items() if k != "look"})
    plain = cfg.model_dump(mode="json")
    P, notes = hero.look_params(cfg)
    no_wall = _no_wall(EngineConfig.model_validate(config))
    name = shape(P, plain) + ("w" if no_wall else "")      # its own name: the note below stays with it
    if peek or name in have:
        return dict(shape=name, same=name in have)
    key = name + (" draft" if draft else "")
    if not draft:
        with _lock:
            _wanted.pop(page, None)
            _wanted[page] = key
            while len(_wanted) > 50:      # windows long closed
                del _wanted[next(iter(_wanted))]
    with _drawing[draft]:      # one at a time: a second request for the same design waits and takes the first one's answer
        if key not in _cache:
            made = None if draft else _kept(name)
            if made is None:
                got = hero.view_mesh(P, plain, 3.0 if draft else 1.5, lambda: not draft and key not in list(_wanted.values()))
                if got is None:
                    raise ValueError("a newer design was asked for")
                G, meshes = got
                b64 = lambda a, t: base64.b64encode(np.ascontiguousarray(a, t).tobytes()).decode()
                made = dict(shape=name, solid=any(m["name"].startswith("body-") for m in meshes), colour=list(G["colour"]), mottle=list(G["mottle"]), notes=[ASSUMED_NOTE] * no_wall + notes + G.get("notes", []),
                            meshes=[dict(name=m["name"], finish=m["finish"], positions=b64(m["positions"], "<f4"), normals=b64(m["normals"], "<f4"), tint=b64(m["tint"], "<f4"), index=b64(m["index"], "<u4")) for m in meshes])
                if made["solid"]:
                    _keep(name, made)
            if len(_cache) > 7:
                _cache.clear()
            _cache[key] = made
        return _cache[key]


class Job:
    def __init__(self, cfg, kind, blender):
        self.cfg, self.kind, self.blender = cfg, kind, blender
        self.state, self.step, self.frac, self.error, self.proc = "running", "Starting", 0.0, None, None
        self.notes = []      # what the picture leaves out, as hero.py prints it
        self.t0 = self.t1 = time.time()
        self.name = "".join(c if c.isalnum() or c in "._-" else "_" for c in cfg.name)[:40].strip(".") or "engine"
        self.name = f"{self.name}_{kind}_{int(self.t0 * 1000)}.{KINDS[kind]['ext']}"
        self.thread = threading.Thread(target=self.run, daemon=True)

    def view(self):
        done = self.state == "done"
        return dict(state=self.state, kind=self.kind, step=self.step, frac=round(self.frac, 3), error=self.error, notes=self.notes, name=self.name if done else None,
                    url="/files/render/" + self.name if done else None, seconds=round((time.time() if self.state == "running" else self.t1) - self.t0))

    def cancel(self):
        if self.state == "running":
            self.state = "cancelled"
            if self.proc:
                self.proc.kill()

    def call(self, args, watch=None):
        """One child process of the job. Raises on failure, returns quietly once cancelled."""
        if self.state != "running":
            return
        self.proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        if self.state != "running":
            self.proc.kill()
        tail = []
        for line in self.proc.stdout:
            tail = (tail + [line.rstrip()])[-6:]
            if watch:
                watch(line)
        if self.proc.wait() and self.state == "running":
            raise RuntimeError("\n".join(tail) or f"exit code {self.proc.returncode}")

    def watch(self, line):
        """Blender's progress: the frame of a video, then the sample within it."""
        k = KINDS[self.kind]
        frame = re.match(r"Fra:(\d+) ", line)
        sample = re.search(r"Sample (\d+)/(\d+)", line)
        done = re.search(r"append frame (\d+)", line)      # what newer versions of Blender say of a video
        if done and "frames" in k:
            self.step, self.frac = f"Rendering frame {done.group(1)} of {k['frames']}", 0.1 + 0.9 * int(done.group(1)) / k["frames"]
        if not frame or not sample:
            return
        f, part = int(frame.group(1)), int(sample.group(1)) / int(sample.group(2))
        if "frames" in k:
            self.step, done = f"Rendering frame {f} of {k['frames']}", (f - 1 + part) / k["frames"]
        else:
            self.step, done = f"Rendering, sample {sample.group(1)} of {sample.group(2)}", part
        self.frac = 0.1 + 0.9 * done

    def run(self):
        k = KINDS[self.kind]
        try:
            with tempfile.TemporaryDirectory(prefix="bsep_render_") as tmp:
                design = Path(tmp) / "design.yaml"
                design.write_text(yaml.safe_dump(self.cfg.model_dump(mode="json"), sort_keys=False), encoding="utf-8")
                self.step = "Building the body"
                self.call([sys.executable, "-m", "bsep_sim.cad.hero", str(design), tmp], lambda line: self.notes.append(line.split(":", 1)[1].strip()) if line.startswith("not in the render:") else None)
                self.step, self.frac = "Starting Blender", 0.1
                OUT.mkdir(parents=True, exist_ok=True)
                part = OUT / ("part_" + self.name)
                self.call([self.blender, "-b", "--python-exit-code", "1", "-P", str(SCENE), "--", tmp, str(part), str(k["samples"]), k["view"], *map(str, k["size"]), str(k.get("frames", 1))], self.watch)
                if self.state == "running":
                    if not part.is_file():
                        raise RuntimeError("Blender finished without writing the file.")
                    part.replace(OUT / self.name)
                    self.state, self.step, self.frac = "done", "Done", 1.0
                part.unlink(missing_ok=True)
        except Exception as e:      # noqa: BLE001 - shown on the page
            if self.state == "running":
                self.state, self.error = "failed", str(e)
        self.t1 = time.time()


_job: list[Job] = []


def status():
    blender = find_blender()
    return dict(blender=blender, how=None if blender else HOW, job=_job[0].view() if _job else None)


def start(config, kind):
    if kind not in KINDS:
        raise ValueError("kind is still, turntable or build")
    blender = find_blender()
    if not blender:
        raise ValueError(HOW)
    cfg = check(config)
    with _lock:
        if _job and _job[0].state == "running":
            raise ValueError("A render is already running. Cancel it first.")
        _job[:] = [Job(cfg, kind, blender)]
        _job[0].thread.start()
    return status()


def cancel():
    if _job:
        _job[0].cancel()
    return status()


def add_routes(app, JSON):
    from fastapi.responses import FileResponse

    def answer(fn, *a):
        try:
            return JSON(fn(*a))
        except Exception as e:      # noqa: BLE001 - the page shows the reason
            return JSON(dict(error=str(e) or type(e).__name__), status_code=400)

    @app.post("/api/render/body")
    def render_body(d: dict):
        return answer(body, d.get("config") or {}, bool(d.get("draft")), d.get("have") or (), bool(d.get("peek")), str(d.get("page") or ""))

    @app.get("/api/render")
    def render_status():
        return JSON(status())

    @app.post("/api/render")
    def render_start(d: dict):
        return answer(start, d.get("config") or {}, d.get("kind"))

    @app.post("/api/render/cancel")
    def render_cancel():
        return JSON(cancel())

    @app.get("/files/render/{name}")
    def render_file(name: str):
        p = OUT / name
        if "/" in name or "\\" in name or name.startswith((".", "part_")) or not p.is_file():
            return JSON(dict(error="no such file"), status_code=404)
        return FileResponse(p, media_type="video/mp4" if p.suffix == ".mp4" else "image/png")
