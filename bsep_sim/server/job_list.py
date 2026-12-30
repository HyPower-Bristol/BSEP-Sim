# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The job list of the server: calculations that go on when their page is closed (docs/models/job-list.md).

A job runs one task of the server on one design. At most one job fewer than there are workers runs at a time, so the page that is open keeps a
worker. A finished result is kept in runs/cache/jobs under a key of everything it depends on, and the same question is answered from there."""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import itertools
import json
import re
import time

from bsep_sim.server import inputs
from bsep_sim.server.jsonio import clean

KEEP_JOBS, KEEP_FILES, KEEP_BYTES = 100, 300, 500 * 2 ** 20
ENDED = ("done", "failed", "cancelled")


def folder():
    return inputs.RUNS / "cache" / "jobs"


def key(kind, task, cfg, params) -> str:
    """One name for a question: the task and its settings, the design with every default, the files it reads, the data tables and the code."""
    from bsep_sim.engine import provenance
    from bsep_sim.server.workers import code_stamp
    q = dict(kind=kind, task=task, params=params or {}, config=json.loads(cfg.model_dump_json()), files=provenance.input_files(cfg), code=provenance.code_version(),
             data=provenance.data_version(), stamp=code_stamp())
    return hashlib.sha256(json.dumps(clean(q, text=False), sort_keys=True).encode()).hexdigest()


def _sums(files) -> dict:
    """The checksum of each file that a result names, None for one that is not there."""
    fs = {str(f): inputs.RUNS / str(f) for f in files.values()} if isinstance(files, dict) else {}
    return {n: hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None for n, f in fs.items() if not f.is_dir()}


def stored(k):
    """The kept result of a key, or None. The files it names must still be the ones it wrote: another design with the same name writes to the same folder."""
    p = folder() / f"{k}.json"
    try:
        r = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(r, dict):
        return r
    now, then = _sums(r.get("files")), r.pop("file_sums", {})
    return r if now == then and None not in now.values() else None


def _store(k, result):
    d = folder()
    d.mkdir(parents=True, exist_ok=True)
    t = d / f"{k}.part"
    if isinstance(result, dict) and isinstance(result.get("files"), dict):
        result = dict(result, file_sums=_sums(result["files"]))
    t.write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
    t.replace(d / f"{k}.json")
    size = 0
    for i, p in enumerate(sorted(d.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)):
        size += p.stat().st_size
        if i and (i >= KEEP_FILES or size > KEEP_BYTES):
            p.unlink(missing_ok=True)


class JobList:
    """Jobs of this server, oldest first. Every change goes to each listener, a function that takes the job as a dict."""

    def __init__(self, pool):
        self.pool, self.jobs, self.listeners = pool, {}, set()
        self._ids = itertools.count(1)
        self.limit = max(1, pool.n - 1)

    @staticmethod
    def public(j):
        return {k: v for k, v in j.items() if not k.startswith("_")}

    def all(self):
        return [self.public(j) for j in reversed(self.jobs.values())]

    def _tell(self, j):
        for f in list(self.listeners):
            with contextlib.suppress(Exception):         # a page that has gone does not stop a job
                f(self.public(j))

    def get(self, n):
        try:
            return self.jobs[int(n)]
        except (KeyError, TypeError, ValueError) as e:
            raise inputs.InputError([dict(path="id", message=f"no job {n!r}")]) from e

    def add(self, task, config, cfg, params=None, title=""):
        """Queue one task on a validated design. A question that was answered before is done at once."""
        from bsep_sim.server import tier3
        if task != "convergence" and task not in tier3.TASKS:
            raise inputs.InputError([dict(path="task", message=f"no task {task!r}")])
        if params is not None and not isinstance(params, dict):
            raise inputs.InputError([dict(path="params", message="expected an object")])
        params, kind = params or {}, "convergence" if task == "convergence" else "task"
        k = key(kind, task, cfg, params)
        same = next((j for j in self.jobs.values() if j["key"] == k and j["state"] in ("queued", "running")), None)
        if same:
            return self.public(same)
        title = " ".join(str(title or "").split())[:80] or tier3.DESCRIPTIONS.get(task, task).split(" (")[0]
        j = dict(id=next(self._ids), task=task, title=title, design=cfg.name, state="queued", frac=None, message="", submitted=time.time(), started=None, ended=None,
                 cached=False, error="", key=k, _payload=dict(config=config, task=task, params=params, options=dict(params, n=params.get("n"))), _kind=kind, _run=None)
        self.jobs[j["id"]] = j
        if stored(k) is not None:
            j.update(state="done", cached=True, ended=time.time())
        for old in [x for x in self.jobs.values() if x["state"] in ENDED][:max(0, len(self.jobs) - KEEP_JOBS)]:
            del self.jobs[old["id"]]
        self._tell(j)
        self._next()
        return self.public(j)

    def _next(self):
        busy = sum(j["state"] == "running" for j in self.jobs.values())
        for j in list(self.jobs.values()):
            if busy >= self.limit:
                return
            if j["state"] == "queued":
                j.update(state="running", started=time.time())
                j["_run"] = asyncio.get_running_loop().create_task(self._do(j))
                j["_run"].add_done_callback(lambda _, j=j: self._never_ran(j))
                busy += 1
                self._tell(j)

    async def _do(self, j):
        def progress(d):
            j.update(frac=d.get("frac"), message=str(d.get("msg") or ""))
            self._tell(j)
        try:
            r = await self.pool.run(j["_kind"], j["_payload"], progress, "job list")
            await asyncio.to_thread(_store, j["key"], r)
            j.update(state="done", frac=1.0, message="")
        except asyncio.CancelledError:
            j.update(state="cancelled", message="")
        except Exception as e:      # noqa: BLE001 - shown in the list
            from bsep_sim.server.app import classify
            j.update(state="failed", message="", error=classify(e)[1]["error"]["message"])
        j.update(ended=time.time(), _run=None)
        self._tell(j)
        self._next()

    def _never_ran(self, j):
        """A job that was cancelled before its first step: `_do` did not start, so nothing else ends it."""
        if j["state"] == "running":
            j.update(state="cancelled", message="", ended=time.time(), _run=None)
            self._tell(j)
            self._next()

    def cancel(self, n):
        """Stop a job. A running one stops at the next step of its calculation, and its worker is replaced when it does not."""
        j = self.get(n)
        if j["state"] == "running" and j["_run"]:
            j["message"] = "stopping"
            j["_run"].cancel()
        elif j["state"] == "queued":
            j.update(state="cancelled", ended=time.time())
        self._tell(j)
        return self.public(j)

    def remove(self, n):
        """Take an ended job off the list. Its result stays kept."""
        j = self.get(n)
        if j["state"] not in ENDED:
            raise inputs.InputError([dict(path="id", message="this job has not ended. Cancel it first")])
        del self.jobs[j["id"]]
        return dict(id=j["id"], removed=True)

    def result(self, n):
        j = self.get(n)
        if j["state"] != "done":
            raise inputs.InputError([dict(path="id", message=f"this job is {j['state']}" + (f": {j['error']}" if j["error"] else ""))])
        r = stored(j["key"])
        if r is None:
            raise inputs.InputError([dict(path="id", message="the result is no longer kept. Run the job again")])
        return r


def file_name(j) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", f"{j['design']}_{j['task']}")[:90] + ".json"


# ---------- `bsep jobs`: the list of a server that is running ----------
def add_cli(sub):
    p = sub.add_parser("jobs", help="jobs of the running app or server: list, add, cancel, wait for a result")
    s = p.add_subparsers(dest="action", required=True, metavar="action")
    s.add_parser("list", help="every job with its state")
    a = s.add_parser("add", help="queue a task of the server on a design")
    a.add_argument("task", help="name of the task, such as transient, plan or report (http://127.0.0.1:8765/api/tasks lists them)")
    a.add_argument("config")
    a.add_argument("--params", default=None, metavar="JSON", help="settings of the task")
    a.add_argument("--title", default="", help="name in the list")
    c = s.add_parser("cancel", help="stop a job")
    c.add_argument("id", type=int)
    r = s.add_parser("result", help="wait for a job and write its result")
    r.add_argument("id", type=int)
    r.add_argument("-o", "--out", default=None, help="JSON file (default DESIGN_TASK.json)")
    for q in s.choices.values():
        q.add_argument("--port", type=int, default=8765, help="port of the server")


class NoServer(RuntimeError):
    pass


def _ask(port, method, path, body=None):
    import urllib.error
    import urllib.request
    q = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, headers={"content-type": "application/json"}, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=60) as r:          # this computer, never through a proxy
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            raise ValueError(json.loads(e.read())["error"]["message"]) from None
        except (KeyError, TypeError, json.JSONDecodeError):
            raise ValueError(f"the server answered {e.code}") from None
    except (urllib.error.URLError, OSError) as e:
        raise NoServer(f"no server on port {port}. Start `bsep app` or `bsep serve` first") from e


def cli_main(a) -> int:
    from bsep_sim.cli import _table
    from pathlib import Path

    def show(jobs):
        _table([dict(id=j["id"], state=j["state"] + (" (kept result)" if j["cached"] else ""), done="" if j["frac"] is None else f"{100 * j['frac']:.0f} %",
                     design=j["design"], job=j["title"], note=j["error"] or j["message"]) for j in jobs])
    if a.action == "list":
        jobs = _ask(a.port, "GET", "/api/jobs")["jobs"]
        show(jobs)
        if not jobs:
            print("no jobs")
        return 0
    if a.action == "add":
        from bsep_sim.engine import io
        cfg = io.load(a.config)
        try:
            params = json.loads(a.params) if a.params else {}
        except ValueError as e:
            raise ValueError(f"--params is not JSON: {e}") from e
        show([_ask(a.port, "POST", "/api/jobs", dict(task=a.task, params=params, title=a.title, config=json.loads(cfg.model_dump_json(exclude_unset=True))))])
        return 0
    if a.action == "cancel":
        show([_ask(a.port, "POST", f"/api/jobs/{a.id}/cancel", {})])
        return 0
    while (j := _ask(a.port, "GET", f"/api/jobs/{a.id}"))["state"] not in ENDED:
        time.sleep(0.5)
    if j["state"] != "done":
        print(f"job {a.id} {j['state']}" + (f": {j['error']}" if j["error"] else ""))
        return 1
    out = Path(a.out or file_name(j))
    out.write_text(json.dumps(_ask(a.port, "GET", f"/api/jobs/{a.id}/result"), indent=1), encoding="utf-8")
    print(f"written to {out}")
    return 0
