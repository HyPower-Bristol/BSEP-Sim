# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CFD jobs of the app: one folder per job under runs/cfd, each run by its own process (`python -m bsep_sim.cfd run`), so a job
goes on when the app is closed and is found again when it opens. Building a case runs the engine analysis, whose CEA library is
not safe in the server's threads, so that also happens in a separate process. No web code here."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

from bsep_sim.textio import WORK

from . import cases, github
from . import openfoam as of

ROOT = Path(__file__).resolve().parents[2]
RUNS = WORK / "runs" / "cfd"
ID = re.compile(r"[a-z0-9_]+-\d{8}-\d{6}(-\d+)?")
CAN_START = ("written", "stopped", "interrupted", "failed")
START_LOCK = ".start.lock"  # in the folder of all runs: one window of the app at a time starts a job on this computer
LAUNCH_S = 60.0             # seconds that a runner may take until it writes its own state


class Busy(of.OpenFOAMError):
    """Another job is using this computer."""


class NotFound(of.OpenFOAMError):
    pass


def _cli(*args, text=None):
    """Run `python -m bsep_sim.cfd ...` to the end and return what it prints."""
    r = subprocess.run([sys.executable, "-m", "bsep_sim.cfd", *map(str, args)], cwd=ROOT, input=text or "", capture_output=True,
                       text=True, encoding="utf-8", env=dict(os.environ, PYTHONUTF8="1"))
    if r.returncode:
        raise of.OpenFOAMError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "the case could not be built")
    return r.stdout


def _case_args(case=None, config=None, kind="manifold_ring", cells_across=None, iterations=None):
    """Command-line arguments and standard input that name a case: a named one, or `kind` built from an engine config (dict)."""
    if (case is None) == (config is None):
        raise of.OpenFOAMError("send either a case name or an engine config")
    if case is not None:
        if case not in cases.CASES:
            raise of.OpenFOAMError(f"unknown case {case!r}")
        return ["--case", case], None
    args = ["--engine", "-", "--kind", kind]
    if cells_across is not None:
        args += ["--cells-across", cells_across]
    if iterations is not None:
        args += ["--iterations", iterations]
    return args, json.dumps(config)


class Jobs:
    def __init__(self, root=RUNS):
        self.root = Path(root)
        self.procs = {}                     # id -> process started by this server
        self.lock = threading.Lock()
        self._cases = None

    # ---- before a run
    def cases(self):
        """Named cases with size and estimate (kept after the first call, which takes a few seconds)."""
        if self._cases is None:
            self._cases = json.loads(_cli("list", "--json"))
        return self._cases

    def predict(self, **source):
        """Size, estimate and the 1-D or exact answer of a case, without writing it."""
        args, text = _case_args(**source)
        return json.loads(_cli("predict", *args, text=text))

    def create(self, **source):
        """Write a new job folder. Returns its id."""
        args, text = _case_args(**source)
        stem = f"{source.get('case') or source.get('kind') or 'manifold_ring'}-{time.strftime('%Y%m%d-%H%M%S')}"
        with self.lock:
            n, jid = 1, stem
            while (self.root / jid).exists():
                n += 1
                jid = f"{stem}-{n}"
            (self.root / jid).mkdir(parents=True)
        try:
            _cli("write", self.root / jid, *args, text=text)
        except of.OpenFOAMError:
            if not any((self.root / jid).iterdir()):
                (self.root / jid).rmdir()
            raise
        return jid

    # ---- jobs
    def folder(self, jid):
        if not ID.fullmatch(str(jid)) or not (self.root / jid / "job.json").is_file():
            raise NotFound(f"no CFD job {jid!r}")
        return self.root / jid

    def get(self, jid):
        """job.json, with the id and what can be done with the job."""
        folder, proc = self.folder(jid), self.procs.get(jid)
        gone = proc is not None and proc.poll() is not None         # asked first: until then an ended runner still looks alive
        job = of.status(folder)
        if job.get("where") == "github":
            try:
                job = github.sync(folder)
            except of.OpenFOAMError as e:               # offline: show the last known state and say why it is old
                job["note"] = str(e)
        if proc is not None and job["state"] in CAN_START:
            if not gone:
                job["state"] = "starting"
            elif proc.returncode and not job.get("error") and job["state"] != "interrupted":    # interrupted: it can be stopped or resumed
                job.update(state="failed", error=of._tail(folder / "runner.log", 1500))
        elif proc is None and job["state"] in CAN_START and 0 <= time.time() - job.get("launch", -LAUNCH_S) < LAUNCH_S:
            job["state"] = "starting"                               # another window has just started it
        here = job.get("where", "local") == "local"
        alone = here and of.solver_alive(job)                       # the solver goes on without its runner
        return dict(job, id=jid, folder=str(folder), where=job.get("where", "local"), solver_alone=alone,
                    can_start=here and job["state"] in CAN_START and not alone, can_stop=job["state"] in ("running", "queued") or alone)

    def list(self):
        """All jobs, newest first."""
        ids = [p.name for p in self.root.iterdir() if ID.fullmatch(p.name) and (p / "job.json").is_file()] if self.root.is_dir() else []
        keep = ("id", "name", "state", "stage", "where", "cells", "time", "end", "seconds_left", "converged", "created", "error", "url", "solver_alone")
        rows = [{k: j[k] for k in keep if k in j} for j in map(self.get, ids)]
        return sorted(rows, key=lambda j: -j.get("created", 0.0))

    def start(self, jid, nprocs=None, time_limit=None, where="local"):
        """Start or resume a job. One job at a time runs on this computer."""
        folder = self.folder(jid)
        if where == "github":
            return github.start(folder)
        with self.lock, of.claim(self.root, START_LOCK) as mine:       # the first for this window, the second for the others
            if not mine:
                raise Busy("another window of the app is starting a job. Try again in a moment")
            job = self.get(jid)
            if not job["can_start"]:
                raise of.OpenFOAMError("the solver of this job is still going. Stop it, wait for it to end, then resume" if job["solver_alone"] else
                                       f"this job is {job['state']} and cannot be started" if job["where"] == "local" else
                                       "this case ran on GitHub and only its results are here. Make a new job to run it on this computer")
            busy = [j["id"] for j in self.list() if j.get("where") == "local" and (j["state"] in ("starting", "running") or j["solver_alone"])]
            if busy:
                raise Busy(f"{busy[0]} is running on this computer. Wait for it, or stop it first")
            of.require_install()
            n = int(job.get("nprocs") or nprocs or min(4, os.cpu_count() or 1))
            of.check_machine(of.job_estimate(job, n))
            cmd = [sys.executable, "-m", "bsep_sim.cfd", "run", str(folder), "--nprocs", str(n)]
            if time_limit:
                cmd += ["--time-limit", str(float(time_limit))]
            apart = dict(creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS) if os.name == "nt" else \
                dict(start_new_session=True)
            of._save(folder, dict({k: v for k, v in of.status(folder).items() if k != "error"}, launch=time.time()))
            with open(folder / "runner.log", "wb") as log:
                self.procs[jid] = subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, **apart)

    def stop(self, jid):
        job = self.get(jid)
        if job["where"] == "github":
            return github.cancel(self.folder(jid))
        if not job["can_stop"]:
            raise of.OpenFOAMError(f"this job is {job['state']}, there is nothing to stop")
        of.stop(self.folder(jid))

    def log(self, jid, stage=None, size=20_000):
        """End of the log of one stage, by default the current one."""
        folder = self.folder(jid)
        stage = stage or of.status(folder).get("stage") or ""
        f = folder / f"log.{stage}"
        if not re.fullmatch(r"\w+", stage) or not f.is_file():
            raise NotFound(f"no log of {stage or 'any stage'} yet")
        return dict(stage=stage, stages=sorted(p.name[4:] for p in folder.glob("log.*")), text=of._tail(f, size))

    def pack(self, jid):
        """The case as a zip: the OpenFOAM input files and job.json, without fields or results."""
        folder, buf = self.folder(jid), io.BytesIO()
        files = [folder / "job.json", folder / "engine.yaml", *sorted((folder / "0").glob("*"))]
        for d in ("system", "constant"):
            files += [p for p in sorted((folder / d).rglob("*")) if "polyMesh" not in p.parts]
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for p in files:
                if p.is_file():
                    z.write(p, f"{jid}/{p.relative_to(folder).as_posix()}")
        return buf.getvalue()
