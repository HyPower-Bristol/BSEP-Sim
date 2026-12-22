# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Worker processes with cooperative cancellation.

Each worker is a spawned process that has already imported the engine. The march calls `regen.solve_station` about
10 times per station; the worker wraps that function to (a) raise Cancelled when the cancel flag is set and (b) report
progress. A newer request therefore stops an older run within one station solve, and the worker stays warm. A worker
that does not stop within CANCEL_GRACE seconds (a task that never reaches a station solve) is killed and replaced.
"""
from __future__ import annotations

import asyncio
import contextlib
import gc
import itertools
import multiprocessing as mp
import threading
import time
import traceback

CANCEL_GRACE = 2.5
SOLVES_PER_STATION = 9.5      # measured: 1430 solve_station calls for three 150-station marches of the p_in iteration


class Cancelled(Exception):
    pass


# ------------------------------------------------------------------------------------------------ worker process side
def _worker_main(conn, cancel):
    import warnings
    warnings.filterwarnings("ignore")
    from bsep_sim.server import perf
    perf.install()
    from bsep_sim.heat import regen
    from bsep_sim.server import jobs, tier3
    import bsep_sim.engine.analysis  # noqa: F401  (warm the import)
    state = dict(job=None, calls=0, est=1.0, last=0.0, own=False)

    def send(kind, job, data=None):
        try:
            conn.send((kind, job, data))
        except (BrokenPipeError, ConnectionResetError, EOFError):
            raise SystemExit(0)     # the server has gone (window closed while starting): leave quietly

    orig = regen.solve_station

    def solve_station(*a, **k):
        if cancel.is_set():
            raise Cancelled()
        state["calls"] += 1
        now = time.monotonic()
        if now - state["last"] > 0.1 and state["job"] is not None and not state["own"]:
            state["last"] = now
            over = state["calls"] > state["est"]
            send("progress", state["job"], dict(frac=None if over else min(0.97, state["calls"] / state["est"]), msg="cooling march, taking longer than estimated" if over else "cooling march"))
        return orig(*a, **k)

    regen.solve_station = solve_station

    class WCtx(tier3.Ctx):
        def progress(self, frac=None, msg=""):
            send("progress", state["job"], dict(frac=frac, msg=msg))

        def own_progress(self):
            state["own"] = True

        def check(self):
            if cancel.is_set():
                raise Cancelled()

        def cancelled(self):
            return cancel.is_set()

    from bsep_sim.heat import regen as _r
    _r.IPATableCoolant()        # build the property table now, not inside the first request
    send("ready", None)
    while True:
        try:
            msg = conn.recv()
        except (EOFError, ConnectionResetError):
            return
        if msg is None:
            return
        job, kind, payload = msg
        state.update(job=job, calls=0, last=0.0, own=False)
        n = 150
        try:
            n = sum(int(k.get("n_stations", 150)) * max(1, int(k.get("passes", 3)) if k.get("layout") == "multi_pass" else
                                                          2 if k.get("layout") == "up_and_back" else 1)
                    for k in (payload["config"].get("cooling") or [{}]))
        except Exception:       # noqa: BLE001 - estimate only
            pass
        state["est"] = SOLVES_PER_STATION * n * (2 if kind == "convergence" else 1)
        try:
            out = jobs.run(kind, payload, WCtx())
            send("done", job, out)
        except Cancelled:
            send("cancelled", job)
        except Exception as e:      # noqa: BLE001 - reported to the client, never swallowed
            errors = getattr(e, "errors", None)
            fields = getattr(e, "fields", None)
            send("error", job, dict(type=type(e).__name__, message=str(e), errors=errors, fields=fields,
                                    not_available=type(e).__name__ == "NotAvailable",
                                    trace=traceback.format_exc()[-1500:]))
        finally:
            state["job"] = None


# ------------------------------------------------------------------------------------------------ server side
PKG = __import__("pathlib").Path(__file__).resolve().parents[1]
_stamp_cache = [0.0, 0.0]


def _walk_stamp():
    m = 0.0
    for root, dirs, files in __import__("os").walk(PKG):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "web", "ui")]
        for f in files:
            if f.endswith(".py") and not f.startswith("."):
                try:
                    m = max(m, (__import__("pathlib").Path(root) / f).stat().st_mtime)
                except OSError:
                    pass
    return m


def code_stamp():
    """Newest modification time of any python file of the package: workers started before it run old code.
    Only the first call walks the tree in the caller. Later walks run in a thread, because on a slow drive a walk takes
    many seconds and every solve waited for it."""
    now = time.monotonic()
    if not _stamp_cache[0]:
        _stamp_cache[:] = [now, _walk_stamp()]
    elif now - _stamp_cache[0] > 5.0:
        _stamp_cache[0] = now
        threading.Thread(target=lambda: _stamp_cache.__setitem__(1, _walk_stamp()), daemon=True).start()
    return _stamp_cache[1]


class _W:
    def __init__(self, ctx, idx):
        self.idx, self.ctx = idx, ctx
        self.parent, child = ctx.Pipe(duplex=True)
        self.cancel = ctx.Event()
        self.proc = ctx.Process(target=_worker_main, args=(child, self.cancel), daemon=True, name=f"bsep-worker-{idx}")
        self.proc.start()
        child.close()
        self.ready, self.job, self.dead = False, None, False
        self.stamp, self.stale = code_stamp(), False


class Job:
    _ids = itertools.count(1)

    def __init__(self, kind, payload, on_progress, affinity, loop):
        self.id = next(self._ids)
        self.kind, self.payload, self.on_progress, self.affinity = kind, payload, on_progress, affinity
        self.future = loop.create_future()
        self.worker, self.cancelled, self.started, self.submitted = None, False, None, time.monotonic()


class Pool:
    def __init__(self, n=2):
        self.n = n
        self.ctx = mp.get_context("spawn")
        self.workers: list[_W] = []
        self.queue: list[Job] = []
        self.loop = None
        self.closing = False
        self.last_worker: dict = {}

    def start(self, loop):
        self.loop = loop
        for i in range(self.n):
            self._spawn(i)

    def _spawn(self, idx):
        w = _W(self.ctx, idx)
        if idx < len(self.workers):
            self.workers[idx] = w
        else:
            self.workers.append(w)
        threading.Thread(target=self._reader, args=(w,), daemon=True).start()

    def _reader(self, w):
        while True:
            try:
                kind, job, data = w.parent.recv()
            except (EOFError, OSError):
                with contextlib.suppress(RuntimeError):        # loop already closed at shutdown
                    self.loop.call_soon_threadsafe(self._died, w)
                return
            try:
                self.loop.call_soon_threadsafe(self._message, w, kind, job, data)
            except RuntimeError:
                return

    def _message(self, w, kind, job_id, data):
        if w.dead:
            return
        if kind == "ready":
            w.ready = True
            return self._dispatch()
        j = w.job
        if j is None or j.id != job_id:
            return
        if kind == "progress":
            if j.on_progress and not j.cancelled:
                j.on_progress(data)
            return
        w.job = None
        w.cancel.clear()
        if w.stale:
            w.ready = False
            w.proc.terminate()
        if not j.future.done():
            if kind == "done" and not j.cancelled:
                j.future.set_result(data)
            elif kind == "error" and not j.cancelled:
                j.future.set_exception(JobError(data))
            else:
                j.future.cancel()
        self._dispatch()

    def _died(self, w):
        if w.dead:
            return
        w.dead = True
        j, w.job = w.job, None
        if j is not None and not j.future.done():
            j.future.set_exception(JobError(dict(type="WorkerDied", message="the worker process stopped", errors=None, fields=None,
                                                 not_available=False)))
        if not self.closing:
            self._spawn(w.idx)

    def _dispatch(self):
        while self.queue:
            idle = [w for w in self.workers if w.ready and w.job is None and not w.dead]
            if not idle:
                return
            j = self.queue.pop(0)
            if j.future.done() or j.cancelled:
                continue
            pref = [w for w in idle if w.idx == self.last_worker.get(j.affinity)]
            w = (pref or idle)[0]
            w.job, j.worker, j.started = j, w, time.monotonic()
            w.cancel.clear()
            self.last_worker[j.affinity] = w.idx
            w.parent.send((j.id, j.kind, j.payload))

    def refresh_code(self):
        """Restart workers that were started before the code last changed (idle ones now, busy ones after their job)."""
        st = code_stamp()
        for w in self.workers:
            if w.stamp < st and not w.dead:
                if w.job is None:
                    w.ready = False
                    w.proc.terminate()
                else:
                    w.stale = True

    def submit(self, kind, payload, on_progress=None, affinity=None) -> Job:
        self.refresh_code()
        j = Job(kind, payload, on_progress, affinity, self.loop)
        self.queue.append(j)
        self._dispatch()
        return j

    def cancel(self, j: Job):
        if j.cancelled:
            return
        j.cancelled = True
        if j in self.queue:
            self.queue.remove(j)
            j.future.cancel()
            return
        w = j.worker
        if w is not None and w.job is j:
            w.cancel.set()
            self.loop.call_later(CANCEL_GRACE, self._kill_if_stuck, w, j)

    def _kill_if_stuck(self, w, j):
        if w.job is j and not w.dead:
            w.proc.terminate()      # reader sees EOF and respawns

    def shutdown(self):
        """Stop the workers and give their semaphores back here: a stop signal ends this process without its exit handlers, and Python then
        reports leaked semaphores."""
        self.closing = True         # a worker that dies now is not replaced
        for w in self.workers:
            try:
                w.parent.send(None)
            except Exception:       # noqa: BLE001
                pass
            w.proc.join(timeout=1.0)
            if w.proc.is_alive():
                w.proc.terminate()
            w.cancel = None
        gc.collect()

    async def run(self, kind, payload, on_progress=None, affinity=None):
        j = self.submit(kind, payload, on_progress, affinity)
        try:
            return await j.future
        except asyncio.CancelledError:
            self.cancel(j)
            raise


class JobError(Exception):
    def __init__(self, d):
        super().__init__(d.get("message", ""))
        self.data = d
