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
GB_PER_MCELL = 1.6
GB_PER_RANK = 0.15
SECONDS_PER_CELL_ITER = 8.0e-6      # one core
# More processes than physical cores, no core binding: settings read by Open MPI 4 and by Open MPI 5. Other MPIs ignore them.
MPI_ENV = {"OMPI_MCA_rmaps_base_oversubscribe": "1", "OMPI_MCA_hwloc_base_binding_policy": "none",
           "PRTE_MCA_rmaps_default_mapping_policy": ":oversubscribe", "PRTE_MCA_hwloc_default_binding_policy": "none"}
RESERVE_GB = 1.0                    # left for the rest of the machine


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
              (line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines() if ":" in line)}
        return dict(cores=cores, total_gb=kb["MemTotal"] / 1048576, available_gb=kb["MemAvailable"] / 1048576)
    if sys.platform == "darwin":
        total = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, check=True).stdout)
        out = subprocess.run(["vm_stat"], capture_output=True, text=True, check=True).stdout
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
    meta: dict = field(default_factory=dict)


def foam_header(obj, cls="dictionary"):
    return f"FoamFile {{ version 2.0; format ascii; class {cls}; object {obj}; }}\n"


def decompose_dict(nprocs):
    return foam_header("decomposeParDict") + f"numberOfSubdomains {nprocs};\nmethod scotch;\n"


def _job(folder):
    return Path(folder) / "job.json"


def _save(folder, job):
    tmp = _job(folder).with_suffix(".tmp")
    tmp.write_text(json.dumps(job, indent=1), encoding="utf-8")
    for _ in range(20):                     # Windows refuses the swap while a reader has the file open
        try:
            os.replace(tmp, _job(folder))
            return
        except PermissionError:
            time.sleep(0.05)
    os.replace(tmp, _job(folder))


def status(folder):
    """Last recorded state of the job in `folder` (dict; keys in docs/models/openfoam-runner.md)."""
    f = _job(folder)
    if not f.is_file():
        raise OpenFOAMError(f"no job.json in {folder}")
    return json.loads(f.read_text(encoding="utf-8"))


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
                       end=case.end, dt=case.dt, time=0.0, residuals={}, solver_seconds=0.0, meta=case.meta))
    return folder


def stop(folder):
    """Ask a running job to write its fields and end."""
    (Path(folder) / "STOP").touch()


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
    """Rows of an OpenFOAM postProcessing .dat file (scalars and vectors flattened), comments dropped."""
    rows = []
    for line in Path(path).read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            rows.append([float(v) for v in line.replace("(", " ").replace(")", " ").split()])
    return rows


def history(folder, function, file="surfaceFieldValue.dat"):
    """All rows of one function object over every start time, in time order. A resumed run replaces the overlapped rows."""
    base = Path(folder) / "postProcessing" / function
    rows = {}
    for d in sorted((p for p in base.iterdir() if p.is_dir()), key=lambda p: float(p.name)):
        start = float(d.name)
        rows = {t: r for t, r in rows.items() if t <= start}
        for f in sorted(d.glob(Path(file).stem + "*.dat")):
            rows.update({r[0]: r for r in read_table(f)})
    return [rows[t] for t in sorted(rows)]


# ---------------------------------------------------------------- running

def _set_stop_at(folder, value):
    f = Path(folder) / "system/controlDict"
    f.write_text(re.sub(r"\bstopAt\s+\w+;", f"stopAt {value};", f.read_text()), newline="\n")


def _rss_gb(program):
    """Resident memory of every process running `program`, GB. 0 where ps is missing."""
    if os.name == "nt":
        return 0.0
    out = subprocess.run(["ps", "-axo", "rss=,comm="], capture_output=True, text=True).stdout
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
    if job["state"] == "finished":
        return job
    inst = install or require_install()
    nprocs = job.setdefault("nprocs", int(nprocs))
    (folder / "STOP").unlink(missing_ok=True)
    est = job["estimate"] = estimate(job["cells"], max(1, job["end"] / job["dt"]), nprocs)
    if check_memory:
        job["machine"] = check_machine(est)
    (folder / "system/decomposeParDict").write_text(decompose_dict(nprocs), newline="\n")
    _set_stop_at(folder, "endTime")
    t0 = time.monotonic()
    env = dict(os.environ, **MPI_ENV)

    while job["done"] < len(job["stages"]):
        _run_stage(folder, job, Stage(**job["stages"][job["done"]]), inst, nprocs, env, t0, time_limit, progress, poll)
        if job["state"] == "stopped":
            return job
        job["done"] += 1
        _save(folder, job)
    job["state"] = "finished"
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
    log = folder / f"log.{app}"
    job.update(state="running", stage=app)
    _save(folder, job)
    start, before, asked = time.monotonic(), job["solver_seconds"], False
    with open(log, "ab") as fh:
        offset = fh.tell()
        proc = subprocess.Popen(inst.command(argv, folder), cwd=folder, stdout=fh, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, env=env, start_new_session=os.name != "nt")
        try:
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
                if (late or (folder / "STOP").exists()) and not asked:
                    if not st.solver:
                        raise OpenFOAMError(f"{app}: time limit or stop request reached before the solver started")
                    _set_stop_at(folder, "writeNow")
                    job["stop_reason"], asked = "time limit" if late else "stop request", True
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
        if asked and not job["converged"] and job["time"] < job["end"] - 0.5 * job["dt"]:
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
    with contextlib.suppress(ProcessLookupError, PermissionError):
        if os.name == "nt":
            proc.kill()
        else:
            os.killpg(proc.pid, 15)
    with contextlib.suppress(subprocess.TimeoutExpired):
        proc.wait(20)


def measured_rate(job):
    """Core-seconds per cell and iteration of a run, for estimate()."""
    n = job["time"] / job["dt"]
    return job["solver_seconds"] * job["nprocs"] / (job["cells"] * n) if n > 0 else None
