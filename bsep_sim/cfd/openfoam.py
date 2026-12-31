# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run an OpenFOAM case from Python: find an installed OpenFOAM, check the machine, run the stages, report progress and
residuals, stop and resume. OpenFOAM is an optional outside program (openfoam.com releases). Job interface for callers:
docs/models/openfoam-runner.md.

A case is a folder. `write_case` puts the OpenFOAM files and `job.json` in it, `run` works from the folder alone, so a
stopped job can be moved to another machine and resumed there. `status(folder)` reads the last recorded state and is safe
to call from another process while the job runs. Creating a file named STOP in the folder (or calling `stop(folder)`)
makes the solver write its fields and end at the next iteration.
"""

from __future__ import annotations

import contextlib
import ctypes
import glob
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

ENV = "BSEP_OPENFOAM"
MISSING = (
    "OpenFOAM was not found. It is an optional outside program, needed only for the 3-D and RANS cases. Install a release "
    "from openfoam.com, or set " + ENV + " to the command that runs OpenFOAM programs on this machine, for example "
    + ENV + "='/usr/bin/openfoam2512' or a 'docker exec -w {cwd} NAME openfoam' line ({cwd} is replaced by the case folder).")

# Memory and speed used by estimate(). Planning figures for incompressible steady k-omega SST with a GAMG pressure solve,
# measured on the runs listed in docs/models/openfoam-runner.md. They set no physical result.
GB_PER_MCELL = 1.7
GB_PER_RANK = 0.10
SECONDS_PER_CELL_ITER = 8.0e-6      # one core
# More processes than physical cores, no core binding: settings read by Open MPI 4 and by Open MPI 5. Other MPIs ignore them.
MPI_ENV = {"OMPI_MCA_rmaps_base_oversubscribe": "1", "OMPI_MCA_hwloc_base_binding_policy": "none",
           "PRTE_MCA_rmaps_default_mapping_policy": ":oversubscribe", "PRTE_MCA_hwloc_default_binding_policy": "none"}
RESERVE_GB = 1.0                    # left for the rest of the machine
STOP_S, KILL_S = 120.0, 20.0        # wait for a solver that was asked to stop, and for a process that was told to end
AHEAD_S = 10.0                      # date of a stop request ahead of now, see _set_stop_at
RUN_LOCK = ".run.lock"
STALE_S = 60.0                      # a running job writes job.json every few seconds, older than this means its process is gone


class OpenFOAMError(RuntimeError):
    pass


# ---------------------------------------------------------------- installation

@dataclass
class Install:
    prefix: list            # command put before every OpenFOAM program; "{cwd}" is replaced by the case folder
    source: str

    def command(self, argv, cwd):
        return [str(p).replace("{cwd}", str(cwd)) for p in self.prefix] + [str(a) for a in argv]


def find_install(env=None):
    """The OpenFOAM to use, or None. Order: BSEP_OPENFOAM, a sourced environment, an `openfoam` launcher, the usual folders."""
    env = os.environ if env is None else env
    if env.get(ENV):
        return Install(shlex.split(env[ENV]), ENV)
    path = env.get("PATH", "")
    if env.get("WM_PROJECT_DIR") and shutil.which("simpleFoam", path=path):
        return Install([], env["WM_PROJECT_DIR"])
    exe = shutil.which("openfoam", path=path)
    if exe:
        return Install([exe], exe)
    for pattern in ("/Applications/OpenFOAM-v*.app/Contents/Resources/etc/openfoam", "/usr/bin/openfoam[0-9]*",
                    "/usr/lib/openfoam/openfoam*/etc/openfoam", "/opt/openfoam*/etc/openfoam"):
        hits = sorted(glob.glob(pattern))
        if hits:
            return Install([hits[-1]], hits[-1])
    return None


def require_install():
    inst = find_install()
    if inst is None:
        raise OpenFOAMError(MISSING)
    return inst


# ---------------------------------------------------------------- machine and estimate

def machine():
    """Cores and memory of this machine, GB. available = memory a new program can take without swapping."""
    cores = os.cpu_count() or 1
    if sys.platform.startswith("linux"):
        kb = {k: float(v.split()[0]) for k, v in
              (line.split(":", 1) for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines() if ":" in line)}
        return dict(cores=cores, total_gb=kb["MemTotal"] / 1048576, available_gb=kb["MemAvailable"] / 1048576)
    if sys.platform == "darwin":
        total = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, check=True, encoding="utf-8").stdout)
        out = subprocess.run(["vm_stat"], capture_output=True, text=True, check=True, encoding="utf-8").stdout
        page = int(re.search(r"page size of (\d+)", out).group(1))
        n = {k: int(v) for k, v in re.findall(r"Pages ([a-z ]+):\s+(\d+)", out)}
        free = sum(n.get(k, 0) for k in ("free", "inactive", "speculative", "purgeable"))
        return dict(cores=cores, total_gb=total / 2**30, available_gb=free * page / 2**30)
    if os.name == "nt":
        class _Mem(ctypes.Structure):
            _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (k, ctypes.c_ulonglong) for k in ("total", "avail", "tpage", "apage", "tvirt", "avirt", "ext")]
        s = _Mem()
        s.size = ctypes.sizeof(s)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
        return dict(cores=cores, total_gb=s.total / 2**30, available_gb=s.avail / 2**30)
    raise OpenFOAMError(f"memory check is not written for {sys.platform}")


def estimate(cells, iterations, nprocs, s_per_cell_iter=SECONDS_PER_CELL_ITER, gb_per_mcell=GB_PER_MCELL):
    """Memory and wall time expected for a run. A planning figure, not a limit on the result."""
    if cells <= 0 or iterations <= 0 or nprocs < 1:
        raise ValueError("cells, iterations and nprocs must be positive")
    return dict(memory_gb=gb_per_mcell * cells / 1e6 + GB_PER_RANK * nprocs,
                seconds=s_per_cell_iter * cells * iterations / nprocs, nprocs=nprocs, cells=int(cells),
                iterations=int(iterations))


def job_estimate(job, nprocs):
    """estimate() for a job.json: its iterations, or its time steps times the passes in each."""
    return estimate(job["cells"], max(1, job["end"] / job["dt"] * job.get("passes", 1.0)), nprocs)


def check_machine(est, mach=None, reserve_gb=RESERVE_GB):
    """Raises OpenFOAMError when the machine does not have the memory for the estimate."""
    m = mach or machine()
    need = est["memory_gb"] + reserve_gb
    if need > m["available_gb"]:
        raise OpenFOAMError(
            f"Not started: {est['cells']:,} cells need about {est['memory_gb']:.1f} GB plus {reserve_gb:.1f} GB kept free, and "
            f"this machine has {m['available_gb']:.1f} GB available of {m['total_gb']:.1f} GB. Use a coarser mesh, close other "
            "programs, or run the case on another machine.")
    return m


# ---------------------------------------------------------------- case on disk

@dataclass
class Stage:
    argv: list
    parallel: bool = False
    solver: bool = False        # iterates, can be stopped and resumed


@dataclass
class Case:
    name: str
    files: dict                 # path in the case folder -> text
    stages: list                # of Stage, in order
    cells: int
    end: float                  # end time (iterations for a steady solver)
    dt: float = 1.0
    passes: float = 1.0         # pressure-velocity passes per step, for the time estimate
    meta: dict = field(default_factory=dict)


def foam_header(obj, cls="dictionary"):
    return f"FoamFile {{ version 2.0; format ascii; class {cls}; object {obj}; }}\n"


def decompose_dict(nprocs):
    return foam_header("decomposeParDict") + f"numberOfSubdomains {nprocs};\nmethod scotch;\n"


def _job(folder):
    return Path(folder) / "job.json"


def _save(folder, job):
    job["updated"] = time.time()
    tmp = _job(folder).with_suffix(".tmp")
    tmp.write_text(json.dumps(job, indent=1), encoding="utf-8")
    for _ in range(20):                     # Windows refuses the swap while a reader has the file open
        try:
            os.replace(tmp, _job(folder))
            return
        except PermissionError:
            time.sleep(0.05)
    os.replace(tmp, _job(folder))


@contextlib.contextmanager
def claim(folder, name):
    """True while this caller alone holds the lock file `name` in `folder`, False when another request, window or program has it. The
    lock belongs to the open file, so the system lifts it when the program ends, however it ends."""
    with open(Path(folder) / name, "a+b") as f:
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            if os.name == "nt":
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def _pid_alive(pid):
    if not pid:
        return False
    if os.name == "nt":                     # os.kill(pid, 0) sends Ctrl+C there. job.json's age decides on Windows
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _read(f):
    for _ in range(20):                     # Windows refuses to open the file while _save swaps it
        try:
            return f.read_text(encoding="utf-8")
        except PermissionError:
            time.sleep(0.05)
    return f.read_text(encoding="utf-8")


def status(folder):
    """Last recorded state of the job in `folder` (dict; keys in docs/models/openfoam-runner.md). A job recorded as running
    whose process is gone is reported as `interrupted`. It can be resumed."""
    f = _job(folder)
    if not f.is_file():
        raise OpenFOAMError(f"no job.json in {folder}")
    job = json.loads(_read(f))
    if job["state"] == "running" and job.get("where") != "github" and not (
            _pid_alive(job.get("pid")) and time.time() - job.get("updated", 0.0) < STALE_S):
        job["state"] = "interrupted"
    return job


def write_case(case, folder):
    """Write the OpenFOAM files and job.json. The folder must be new or empty."""
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()):
        raise OpenFOAMError(f"{folder} is not empty")
    for rel, text in case.files.items():
        p = folder / rel
        if not p.resolve().is_relative_to(folder.resolve()):
            raise OpenFOAMError(f"case file outside the case folder: {rel}")
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    _save(folder, dict(name=case.name, state="written", stages=[asdict(s) for s in case.stages], done=0, cells=case.cells,
                       end=case.end, dt=case.dt, passes=case.passes, time=0.0, residuals={}, solver_seconds=0.0, created=time.time(), meta=case.meta))
    return folder


def stop(folder):
    """Ask a running job to write its fields and end. The runner ends a solver that does not answer (`_grace`). Where the runner is gone
    and its solver is still going, the request goes to the solver directly, and a second request after that time ends the solver, with a kill
    when it ignores that for KILL_S."""
    job, flag = status(folder), Path(folder) / "STOP"
    if solver_alive(job):
        if flag.exists() and time.time() - flag.stat().st_mtime > _grace(job):
            _end_group(job["solver_pid"])
            until = time.monotonic() + KILL_S
            while solver_alive(job) and time.monotonic() < until:
                time.sleep(0.1)
            if solver_alive(job):
                _end_group(job["solver_pid"], signal.SIGKILL)
            return
        _set_stop_at(folder, "writeNow")
        if flag.exists():
            return                          # asked already: the time of the first request counts
    flag.touch()


def solver_alive(job):
    """Whether the runner of a job is gone and its solver is still going (macOS and Linux). The process must run the recorded
    program and have started when that solver did, because the system gives the numbers of ended processes out again."""
    pid = job.get("solver_pid")
    if job["state"] != "interrupted" or not job.get("stage") or os.name == "nt" or not _pid_alive(pid):
        return False
    return job["stage"] in _ps(pid, "args") and job.get("solver_started") in (None, _started(pid))


def _ps(pid, column):
    return subprocess.run(["ps", "-ww", "-o", f"{column}=", "-p", str(pid)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=dict(os.environ, LC_ALL="C")).stdout.strip()


def _started(pid):
    """When a process started: clock ticks since the machine started on Linux, a date elsewhere. None on Windows or without the process."""
    if os.name == "nt":
        return None
    try:
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace").rpartition(")")[2].split()[19]
    except OSError:
        return _ps(pid, "lstart") or None


def _grace(job):
    """Seconds a solver has to write its fields and end after it was asked: 2 minutes, or 20 of its steps when they are long."""
    steps = job["time"] / job["dt"]
    return max(STOP_S, 20 * job["solver_seconds"] / steps) if steps > 0 else STOP_S


# ---------------------------------------------------------------- log parsing

_TIME = re.compile(r"^Time = ([0-9.eE+-]+)s?\s*$", re.M)
_RES = re.compile(r"Solving for (\w+), Initial residual = ([0-9.eE+-]+)")


def parse_log(text):
    """Last time, initial residuals of the last full step (first solve of each field), whether SIMPLE converged."""
    marks = list(_TIME.finditer(text))
    out = dict(time=float(marks[-1].group(1)) if marks else None, residuals={},
               converged="solution converged in" in text)
    for i in range(len(marks) - 1, max(-1, len(marks) - 3), -1):
        block = text[marks[i].end():marks[i + 1].start() if i + 1 < len(marks) else len(text)]
        if i + 1 == len(marks) and "ExecutionTime" not in block:
            continue
        for name, v in _RES.findall(block):
            out["residuals"].setdefault(name, float(v))
        break
    return out


def _tail(path, n=200_000):
    with open(path, "rb") as fh:
        fh.seek(0, 2)
        fh.seek(max(0, fh.tell() - n))
        return fh.read().decode("utf-8", "replace")


def read_table(path):
    """Rows of an OpenFOAM postProcessing .dat file (scalars and vectors flattened), comments and a half-written last line dropped."""
    rows, text = [], Path(path).read_text(encoding="utf-8")
    for line in text[:text.rfind("\n") + 1].splitlines():
        if line.strip() and not line.startswith("#"):
            rows.append([float(v) for v in line.replace("(", " ").replace(")", " ").split()])
    return rows


def history(folder, function, file="surfaceFieldValue.dat"):
    """All rows of one function object over every start time, in time order. A resumed run replaces the overlapped rows."""
    base = Path(folder) / "postProcessing" / function
    if not base.is_dir():
        raise OpenFOAMError(f"no results yet in {folder}: {function} has not been written")
    rows = {}
    for d in sorted((p for p in base.iterdir() if p.is_dir()), key=lambda p: float(p.name)):
        start = float(d.name)
        rows = {t: r for t, r in rows.items() if t <= start}
        for f in sorted(d.glob(Path(file).stem + "*.dat")):
            rows.update({r[0]: r for r in read_table(f)})
    return [rows[t] for t in sorted(rows)]


def thin(rows, n):
    """At most n of the rows, evenly spaced, the last one kept."""
    if len(rows) <= n:
        return rows
    step = (len(rows) - 1) / (n - 1)
    return [rows[round(i * step)] for i in range(n)]


def residuals(folder, points=400):
    """Initial residual of every field against the iteration, from the solver log: {iteration: [...], fields: {name: [...]}}."""
    job = status(folder)
    solver = next((s["argv"][0] for s in job["stages"] if s["solver"]), None)
    log = Path(folder) / f"log.{solver}"
    rows, now, res = {}, None, {}
    if log.is_file():
        with open(log, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = _TIME.match(line)
                if m:
                    now, res = float(m.group(1)), {}
                elif now is not None and "Solving for" in line:
                    for name, v in _RES.findall(line):
                        res.setdefault(name, float(v))
                elif now is not None and line.startswith("ExecutionTime"):
                    rows[now] = res
    keep = thin([(t, rows[t]) for t in sorted(rows)], points)
    names = sorted({k for _, r in keep for k in r})
    return dict(iteration=[t for t, _ in keep], fields={k: [r.get(k) for _, r in keep] for k in names})


# ---------------------------------------------------------------- running

def _set_stop_at(folder, value):
    """Change stopAt. A running OpenFOAM program ignores a change made less than fileModificationSkew (5 s) after the one before, so
    the file is dated ahead, or a stop early in a run would be lost."""
    f = Path(folder) / "system/controlDict"
    f.write_text(re.sub(r"\bstopAt\s+\w+;", f"stopAt {value};", f.read_text(encoding="utf-8")), newline="\n", encoding="utf-8")
    if value != "endTime":
        os.utime(f, (time.time() + AHEAD_S,) * 2)


def _rss_gb(program):
    """Resident memory of every process running `program`, GB. 0 where ps is missing."""
    if os.name == "nt":
        return 0.0
    out = subprocess.run(["ps", "-axo", "rss=,comm="], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    kb = 0
    for line in out.splitlines():
        rss, _, comm = line.strip().partition(" ")
        if os.path.basename(comm.strip())[:15] == program[:15]:
            kb += int(rss)
    return kb / 1048576


def run(folder, install=None, nprocs=1, time_limit=None, progress=None, check_memory=True, poll=2.0):
    """Run or resume the job in `folder` until it ends, is stopped, or `time_limit` seconds pass. Returns the final status.

    progress: called with the status dict about every `poll` seconds. The number of processes is fixed when the mesh is
    split, a resumed job keeps it."""
    folder = Path(folder).resolve()
    job = status(folder)
    with claim(folder, RUN_LOCK) as mine:           # held to the end, so a second runner of the same folder never starts
        if not mine:
            raise OpenFOAMError(f"this case is already running (process {job.get('pid', 'just started')})")
        return _run(folder, install, nprocs, time_limit, progress, check_memory, poll)


def _run(folder, install, nprocs, time_limit, progress, check_memory, poll):
    job = status(folder)
    job.pop("launch", None)
    if job["state"] == "finished":
        return job
    if job.get("where") == "github":
        raise OpenFOAMError("this case ran on GitHub and only its results are here. Start it again to run it on this machine")
    if job["state"] == "running":
        raise OpenFOAMError(f"this case is already running (process {job['pid']})")
    if solver_alive(job):
        raise OpenFOAMError(f"the runner of this case was closed and its solver is still going (process {job['solver_pid']}). "
                            "Ask it to stop, wait for it to end, then resume")
    nprocs = int(job.get("nprocs", nprocs))
    try:
        inst = install or require_install()
        est = job_estimate(job, nprocs)
        if check_memory:
            job["machine"] = check_machine(est)
    except OpenFOAMError as e:
        _save(folder, dict(job, error=str(e)))
        raise
    job.update(nprocs=nprocs, estimate=est, pid=os.getpid())
    for k in ("error", "stop_reason"):
        job.pop(k, None)
    (folder / "STOP").unlink(missing_ok=True)
    for d in [folder / "system", *(p.parent for p in folder.glob("system/*/fvSolution"))]:      # one more for each region of a conjugate case
        (d / "decomposeParDict").write_text(decompose_dict(nprocs), newline="\n", encoding="utf-8")
    _set_stop_at(folder, "endTime")
    t0 = time.monotonic()
    env = dict(os.environ, **MPI_ENV)

    while job["done"] < len(job["stages"]):
        if (folder / "STOP").exists():      # asked for while the stage before was ending
            job.update(state="stopped", stop_reason="stop request")
            _save(folder, job)
            return job
        _run_stage(folder, job, Stage(**job["stages"][job["done"]]), inst, nprocs, env, t0, time_limit, progress, poll)
        if job["state"] == "stopped":
            return job
        job["done"] += 1
        _save(folder, job)
    job["state"] = "finished"
    job.pop("seconds_left", None)
    _save(folder, job)
    if progress:
        progress(job)
    return job


def _run_stage(folder, job, st, inst, nprocs, env, t0, time_limit, progress, poll):
    app = st.argv[0]
    argv = list(st.argv)
    if app in ("decomposePar", "reconstructPar") and nprocs == 1:
        return
    if st.parallel and nprocs > 1:
        argv = ["mpirun", "-np", str(nprocs), *argv, "-parallel"]
    if app == "decomposePar" and (folder / "processor0").exists():
        argv.append("-force")               # an earlier split that was cut short
    log = folder / f"log.{app}"
    for k in ("solver_pid", "solver_started"):
        job.pop(k, None)                    # of the stage before
    job.update(state="running", stage=app)
    _save(folder, job)
    start, before, asked = time.monotonic(), job["solver_seconds"], None
    with open(log, "ab") as fh:
        offset = fh.tell()
        proc = subprocess.Popen(inst.command(argv, folder), cwd=folder, stdout=fh, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, env=env, start_new_session=os.name != "nt")
        try:
            job.update(solver_pid=proc.pid, solver_started=_started(proc.pid))
            _save(folder, job)              # at once: without it nothing finds the solver when the runner is killed
            while True:
                with contextlib.suppress(subprocess.TimeoutExpired):
                    proc.wait(poll)
                    break
                if st.solver:
                    job.update(_progress(log, offset, job, start, before))
                job["peak_rss_gb"] = max(job.get("peak_rss_gb", 0.0), _rss_gb(app))
                _save(folder, job)
                if progress:
                    progress(job)
                late = time_limit is not None and time.monotonic() - t0 > time_limit
                if (late or (folder / "STOP").exists()) and asked is None:
                    job["stop_reason"], asked = "time limit" if late else "stop request", time.monotonic()
                    if not st.solver:       # nothing to keep: the stage runs again when the job is resumed
                        _kill(proc)
                        job["state"] = "stopped"
                        _save(folder, job)
                        return
                    _set_stop_at(folder, "writeNow")
                if asked is not None and time.monotonic() - asked > _grace(job):
                    _kill(proc)
                    job["stop_reason"] += ", the solver did not answer and was ended. It resumes from the last fields it wrote"
                    job["state"] = "stopped"
                    _save(folder, job)
                    return
        except BaseException:
            _kill(proc)
            job["state"] = "failed"
            _save(folder, job)
            raise
    text = _tail(log)
    if proc.returncode != 0:
        job.update(state="failed", error=text[-1500:])
        _save(folder, job)
        raise OpenFOAMError(f"{app} stopped with code {proc.returncode}. Last lines of {log}:\n{text[-1500:]}")
    if st.solver:
        job.update(_progress(log, offset, job, start, before))
        job["converged"] = parse_log(text)["converged"]
        if asked is not None and not job["converged"] and job["time"] < job["end"] - 0.5 * job["dt"]:
            job["state"] = "stopped"
            _save(folder, job)


def _progress(log, offset, job, start, before):
    p = parse_log(_tail(log) if log.stat().st_size > offset else "")
    sec = before + time.monotonic() - start
    out = dict(solver_seconds=sec)
    if p["time"] is not None:
        out.update(time=p["time"], residuals=p["residuals"] or job["residuals"])
        if p["time"] > 0:
            out["seconds_left"] = max(0.0, (job["end"] - p["time"]) * sec / p["time"])
    return out


def _kill(proc):
    """End a process this runner started, and its own group. A group that ignores the request is killed after KILL_S."""
    if os.name == "nt":
        with contextlib.suppress(PermissionError):
            proc.kill()
    else:
        _end_group(proc.pid)
    try:
        proc.wait(KILL_S)
    except subprocess.TimeoutExpired:
        if os.name != "nt":
            _end_group(proc.pid, signal.SIGKILL)
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(KILL_S)


def _end_group(pid, sig=signal.SIGTERM):
    """Signal the process group that `pid` leads. Every solver is started as the leader of its own group, so nothing else is reached."""
    with contextlib.suppress(ProcessLookupError, PermissionError):
        if os.getpgid(pid) == pid:
            os.killpg(pid, sig)


def measured_rate(job):
    """Core-seconds per cell and iteration (per pass, for a time-resolved run) of a run, for estimate()."""
    n = job["time"] / job["dt"] * job.get("passes", 1.0)
    return job["solver_seconds"] * job["nprocs"] / (job["cells"] * n) if n > 0 else None
