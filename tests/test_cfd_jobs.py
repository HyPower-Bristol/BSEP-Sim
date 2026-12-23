# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CFD jobs: the `bsep cfd` command, the /api/cfd routes, GitHub runs, histories and field pictures. No OpenFOAM and no
network: a stand-in program plays the solver and a stand-in function plays GitHub."""
import gzip
import io
import json
import math
import os
import re
import subprocess
import sys
import tarfile
import threading
import time
import zipfile
from pathlib import Path

import numpy as np
import pytest
from test_cfd_openfoam import FAKE, fake, small  # noqa: F401

from bsep_sim import cli
from bsep_sim.cfd import cases, github
from bsep_sim.cfd import jobs as cj
from bsep_sim.cfd import manifold_case as mc
from bsep_sim.cfd import openfoam as of
from bsep_sim.cfd.__main__ import _plain


def table(folder, name, rows, start="0"):
    p = folder / "postProcessing" / name / start
    p.mkdir(parents=True, exist_ok=True)
    (p / "surfaceFieldValue.dat").write_text("# Time v\n" + "".join("\t".join(f"{v:.10g}" for v in r) + "\n" for r in rows), encoding="utf-8")


def ring_history(folder, c, times, flow, port_total=5.5e5):
    """Write the tables of a ring run. flow(j, t) is the stub flow over the mean, pressures are constant."""
    q = c.mdot / c.rho / c.n
    for j in range(c.n):
        table(folder, f"q{j}", [(t, q * flow(j, t)) for t in times])
        for k in ("entry", "open", "exit"):
            table(folder, f"{k}{j}", [(t, 1.0, 2.0) for t in times])
        for k in "ab":
            table(folder, f"node{j}{k}", [(t, 1.0) for t in times])
    table(folder, "port", [(t, 1.0, port_total) for t in times])


# ------------------------------------------------------------ state of a job

def test_a_dead_runner_is_reported_as_interrupted(tmp_path):
    d = of.write_case(small(), tmp_path / "c")
    job = of.status(d)
    of._save(d, dict(job, state="running", pid=2 ** 22 + 1, stage="simpleFoam"))
    if sys.platform != "win32":
        assert of.status(d)["state"] == "interrupted"
    text = json.loads((d / "job.json").read_text(encoding="utf-8"))
    text.update(updated=time.time() - 2 * of.STALE_S)
    (d / "job.json").write_text(json.dumps(text), encoding="utf-8")
    assert of.status(d)["state"] == "interrupted"


def test_a_running_case_is_not_started_twice(tmp_path):
    d = of.write_case(small(), tmp_path / "c")
    of._save(d, dict(of.status(d), state="running", pid=os.getpid()))
    with pytest.raises(of.OpenFOAMError, match="already running"):
        of.run(d, of.Install([], "x"), check_memory=False)


posix = pytest.mark.skipif(sys.platform == "win32", reason="the solver of a closed runner is looked up with ps")


def until(ok, seconds=20):
    for _ in range(seconds * 10):
        if ok():
            return
        time.sleep(0.1)
    raise AssertionError("waited too long")


@posix
def test_stop_reaches_a_solver_whose_runner_is_gone(tmp_path):
    d = of.write_case(small(), tmp_path / "c")
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "simpleFoam"])
    try:
        of._save(d, dict(of.status(d), state="running", pid=2 ** 22 + 1, solver_pid=p.pid, stage="simpleFoam"))
        with pytest.raises(of.OpenFOAMError, match="still going"):
            of.run(d, of.Install([], "x"), check_memory=False)
        of.stop(d)
        assert "stopAt writeNow" in (d / "system/controlDict").read_text(encoding="utf-8")
    finally:
        p.kill()
        p.wait()


@posix
def test_stop_leaves_a_process_that_got_the_old_number(tmp_path):
    """The number of an ended solver now belongs to another solver: same program, other start time."""
    d = of.write_case(small(), tmp_path / "c")
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "simpleFoam"], start_new_session=True)
    try:
        job = dict(of.status(d), state="running", pid=2 ** 22 + 1, solver_pid=p.pid, solver_started=of._started(p.pid), stage="simpleFoam")
        of._save(d, job)
        assert of.solver_alive(of.status(d))
        for other in (dict(solver_started="1"), dict(stage="pimpleFoam")):
            of._save(d, dict(job, **other))
            assert not of.solver_alive(of.status(d))
            (d / "STOP").touch()
            os.utime(d / "STOP", (1, 1))                    # asked long ago, so a solver of this job would be ended now
            of.stop(d)
            time.sleep(0.2)
            assert p.poll() is None and "writeNow" not in (d / "system/controlDict").read_text(encoding="utf-8")
        of._save(d, job)
        os.utime(d / "STOP", (1, 1))
        of.stop(d)
        assert p.wait(10) != 0
    finally:
        p.kill()
        p.wait()


@posix
def test_a_deaf_solver_without_its_runner_is_killed(tmp_path, monkeypatch):
    monkeypatch.setattr(of, "KILL_S", 0.5)
    d = of.write_case(small(), tmp_path / "c")
    p = subprocess.Popen([sys.executable, "-c", "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print(1, flush=True); time.sleep(60)",
                          "simpleFoam"], start_new_session=True, stdout=subprocess.PIPE)
    try:
        p.stdout.readline()
        of._save(d, dict(of.status(d), state="running", pid=2 ** 22 + 1, solver_pid=p.pid, solver_started=of._started(p.pid), stage="simpleFoam"))
        of.stop(d)
        assert p.poll() is None                             # only asked to write and end
        os.utime(d / "STOP", (1, 1))
        of.stop(d)
        assert p.wait(5) == -9
    finally:
        p.kill()
        p.wait()


@posix
def test_a_killed_runner_leaves_the_number_of_its_solver(tmp_path):
    """The runner dies before its first look at the solver (2 s): job.json already has the solver, not the stage before it."""
    f = tmp_path / "fake.py"
    f.write_text(FAKE, encoding="utf-8")
    d = of.write_case(small(100_000), tmp_path / "c")
    env = dict(os.environ, **{of.ENV: f'"{sys.executable}" "{f}"'})
    r = subprocess.Popen([sys.executable, "-m", "bsep_sim.cfd", "run", str(d), "--no-memory-check"], cwd=cj.ROOT, env=env, stdout=subprocess.DEVNULL)
    log = d / "log.simpleFoam"
    for _ in range(600):
        if log.is_file() and "Time = 1\n" in log.read_text(encoding="utf-8"):
            break
        time.sleep(0.05)
    r.kill()
    r.wait()
    job = of.status(d)
    assert job["state"] == "interrupted" and job["stage"] == "simpleFoam" and job["time"] == 0          # it never got to its first look
    assert of.solver_alive(job)
    of.stop(d)
    until(lambda: not of.solver_alive(of.status(d)))


@posix
def test_a_solver_that_does_not_answer_is_ended(tmp_path, monkeypatch):
    f = tmp_path / "deaf.py"
    f.write_text("import signal, sys, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\nprint('Time = 1\\n', flush=True)\n"
                 "time.sleep(60 if 'simpleFoam' in sys.argv else 0)\n", encoding="utf-8")
    monkeypatch.setattr(of, "STOP_S", 0.3)
    monkeypatch.setattr(of, "KILL_S", 0.5)
    monkeypatch.setattr(of, "_grace", lambda job: 0.3)
    d = of.write_case(small(), tmp_path / "c")
    j = of.run(d, of.Install([sys.executable, str(f)], "deaf"), poll=0.05, time_limit=0.5, check_memory=False)
    assert j["state"] == "stopped" and "did not answer" in j["stop_reason"] and not of._pid_alive(j["solver_pid"])


def test_a_stop_early_in_a_run_is_not_lost(tmp_path, fake, monkeypatch):  # noqa: F811
    """OpenFOAM ignores a control file changed within 5 s of the change before, so a request has to be dated later than that. A
    request seen between two stages does not start the next one."""
    d = of.write_case(small(400), tmp_path / "a")
    threading.Timer(0.5, of.stop, [d]).start()
    before = time.time()
    assert of.run(d, fake, poll=0.05, check_memory=False)["state"] == "stopped"
    assert (d / "system/controlDict").stat().st_mtime > before + 5.5
    d = of.write_case(small(5, [of.Stage(["blockMesh"]), of.Stage(["checkMesh"]), of.Stage(["simpleFoam"], solver=True)]), tmp_path / "c")
    keep = of._save

    def save(folder, job):
        keep(folder, job)
        if job["done"] == 1:
            of.stop(d)
    with monkeypatch.context() as m:
        m.setattr(of, "_save", save)
        j = of.run(d, fake, poll=0.05, check_memory=False)
    assert j["state"] == "stopped" and j["done"] == 1 and not (d / "log.checkMesh").exists()
    assert of.run(d, fake, poll=0.05, check_memory=False)["state"] == "finished"


def test_stop_while_the_mesh_is_made(tmp_path):
    f = tmp_path / "slow.py"
    f.write_text("import time; time.sleep(30)", encoding="utf-8")
    d = of.write_case(small(5), tmp_path / "c")
    j = of.run(d, of.Install([sys.executable, str(f)], "slow"), poll=0.05, time_limit=0.3, check_memory=False)
    assert j["state"] == "stopped" and j["stage"] == "blockMesh" and j["done"] == 0 and "error" not in j
    f.write_text(FAKE, encoding="utf-8")
    assert of.run(d, of.Install([sys.executable, str(f)], "slow"), poll=0.05, check_memory=False)["state"] == "finished"


def test_a_refused_start_leaves_its_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(of, "find_install", lambda env=None: None)
    d = of.write_case(small(), tmp_path / "c")
    with pytest.raises(of.OpenFOAMError):
        of.run(d)
    assert of.status(d)["state"] == "written" and "openfoam.com" in of.status(d)["error"]


# ------------------------------------------------------------ histories and fields

def test_half_written_line_is_dropped(tmp_path):
    f = tmp_path / "a.dat"
    f.write_text("# t v\n10 1.5\n20 2.", encoding="utf-8")
    assert of.read_table(f) == [[10.0, 1.5]]


def test_thin_keeps_the_ends():
    assert of.thin(list(range(1000)), 5)[::4] == [0, 999] and len(of.thin(list(range(1000)), 5)) == 5
    assert of.thin([1, 2], 5) == [1, 2]


def test_residuals_and_monitor(tmp_path):
    c = mc.SQUARE_RING
    d = of.write_case(cases.build("square_ring_coarse"), tmp_path / "c")
    assert of.residuals(d) == dict(iteration=[], fields={})
    with pytest.raises(of.OpenFOAMError, match="no results yet"):
        cases.monitor(d)
    (d / "log.simpleFoam").write_text("".join(
        f"Time = {t}\n\nGAMG:  Solving for p, Initial residual = {1 / t}, Final residual = 0, No Iterations 1\n"
        f"GAMG:  Solving for p, Initial residual = 9, Final residual = 0, No Iterations 1\nExecutionTime = 1 s\n" for t in range(1, 101))
        + "Time = 101\n\nGAMG:  Solving for p, Initial residual = 5, Final", encoding="utf-8")
    r = of.residuals(d, 10)
    assert len(r["iteration"]) == 10 and r["iteration"][-1] == 100 and r["fields"]["p"][-1] == pytest.approx(0.01)
    ring_history(d, c, range(10, 1010, 10), lambda j, t: 1.0 + 0.001 * j)
    m = cases.monitor(d, 20)
    assert len(m["iteration"]) == 20 and len(m["series"]) == c.n + 1
    assert m["series"][3]["values"][-1] == pytest.approx(1.003) and m["series"][-1]["values"][0] == pytest.approx(5.5)


def ring_picture(folder, t, c, n=240):
    """A mid-plane picture with p/rho = x and speed 2, on a polar grid of the ring."""
    a, r = np.meshgrid(np.linspace(0, 2 * math.pi, n, endpoint=False), np.linspace(c.r_c - 0.45 * c.side, c.r_c + 0.45 * c.side, 8))
    x, y = (r * np.cos(a)).ravel(), (r * np.sin(a)).ravel()
    p = folder / "postProcessing/pictures" / str(t)
    p.mkdir(parents=True)
    for name, cols in (("p", [x]), ("U", [0 * x, 2 + 0 * x, 0 * x])):
        rows = np.column_stack([x, y, 0 * x, *cols])
        (p / f"{name}_ring.raw").write_text(f"# {name}  FACE_DATA {len(x)}\n# x y z  v\n" + "".join(" ".join(f"{v:.9g}" for v in q) + "\n" for q in rows), encoding="utf-8")
    return p


def test_field_picture(tmp_path):
    c = mc.SQUARE_RING
    d = of.write_case(cases.build("square_ring_coarse"), tmp_path / "c")
    with pytest.raises(of.OpenFOAMError, match="no field pictures"):
        cases.field(d, "ring")
    ring_picture(d, 500, c)
    newest = ring_picture(d, 1000, c)
    f = newest / "U_ring.raw"
    f.write_text(f.read_text(encoding="utf-8")[:-200], encoding="utf-8")                                  # still being written: the older pair is used
    r = cases.field(d, "ring")
    assert r["iteration"] == 500 and r["speed"] == pytest.approx(2.0)
    assert r["p"] == pytest.approx(r["x"] * 1e-3 * c.rho / 1e5)
    x, y = r["x"][r["triangles"]], r["y"][r["triangles"]]
    area = abs((x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])).sum() / 2
    assert area == pytest.approx(math.pi * 4 * c.r_c * 0.45 * c.side * 1e6, rel=0.01)      # the annulus, with its hole left open
    assert cli.main(["cfd", "status", str(d)]) == 0
    from bsep_sim.cfd import fields
    assert fields.png(r, io.BytesIO()).getvalue()[:4] == b"\x89PNG"
    with pytest.raises(of.OpenFOAMError, match="unknown plane"):
        cases.field(d, "nope")


# ------------------------------------------------------------ time-resolved ring

def test_time_resolved_ring(tmp_path):
    c = mc.SQUARE_RING
    case = mc.build_time(c, 0.4e-3)
    # by hand: ring volume 2 pi 30.1 x 6.4^2 = 7746.6 mm3, flow 0.314 / 792 = 396.5 cm3/s, 19.54 ms to fill, port speed 9.68 m/s
    assert case.meta["fill_time"] == pytest.approx(19.54e-3, rel=1e-3)
    assert case.dt == pytest.approx(1.5 * 0.4e-3 / 9.68, rel=0.02)
    assert case.end == pytest.approx(10 * 19.54e-3, rel=0.01) and case.stages[-1].argv == ["pimpleFoam"]
    ctl = case.files["system/controlDict"]
    assert "pimpleFoam" in ctl and "simpleFoam" not in ctl and "steadyState" not in case.files["system/fvSchemes"]
    d = of.write_case(case, tmp_path / "c")
    times = [10 * case.dt * i for i in range(1, round(case.end / case.dt / 10) + 1)]
    # a fast ripple of 1 % that averages out, and a slow start that lies outside the average
    ring_history(d, c, times, lambda j, t: 1.0 + 0.005 * math.sin(2 * math.pi * t / (20 * case.dt)) + (0.1 if t < 0.03 else 0.0))
    of._save(d, dict(of.status(d), state="finished", time=case.end, solver_seconds=100.0, nprocs=2))
    r = mc.read(d)
    assert r["ring"] == of.status(d)["meta"]["ring"]                 # says which ring it is of
    assert r["flow_settled"] and max(r["halves_flow"]) < 1e-4 and r["min_over_mean"] == pytest.approx(1.0, abs=1e-3)
    ring_history(d, c, times, lambda j, t: 1.0 + 0.1 * t)               # still drifting
    assert not mc.read(d)["flow_settled"]


# ------------------------------------------------------------ a run that cannot be judged

def steady_ring(folder, times, flow=lambda j, t: 1.0, **job):
    d = of.write_case(cases.build("square_ring_coarse"), folder)
    ring_history(d, mc.SQUARE_RING, times, flow)
    of._save(d, dict(of.status(d), solver_seconds=10.0, nprocs=2, time=times[-1], **job))
    return d


def not_judged(r, why):
    return r["flow_settled"] is None and why in r["not_checked"] and all(k["ok"] is None and k["status"] == "NOT CHECKED" for k in r["checks"].values())


def test_a_full_steady_run_is_judged(tmp_path):
    r = mc.read(steady_ring(tmp_path / "a", range(10, 3010, 10), state="finished"))
    assert r["flow_settled"] is True and r["not_checked"] is None and r["checks"]["swing_200_max"]["status"] == "pass"
    r = mc.read(steady_ring(tmp_path / "b", range(10, 3010, 10), lambda j, t: 1.0 + 0.002 * (j == 5 and t == 2900), state="finished"))
    assert r["flow_settled"] is False and r["checks"]["swing_200_max"]["status"] == "fail"
    assert mc.read(steady_ring(tmp_path / "c", range(10, 510, 10), state="finished", converged=True))["flow_settled"] is True


@pytest.mark.parametrize("iteration", [11, 19])
def test_a_run_that_barely_started_is_not_settled(tmp_path, iteration):
    """One history row (window 10) stands still by itself."""
    r = mc.read(steady_ring(tmp_path / "a", [10], state="stopped"), window=10)
    assert not_judged(r, "has not finished")
    d = steady_ring(tmp_path / "b", [10], state="finished")
    of._save(d, dict(of.status(d), time=iteration))
    assert not_judged(mc.read(d, window=10), "1 of the 20 samples")
    assert not_judged(mc.read(steady_ring(tmp_path / "c", range(10, 200, 10), state="finished")), "19 of the 20 samples")


@pytest.mark.parametrize("name", ["q5", "node3b", "port"])
def test_a_diverged_run_is_not_settled(tmp_path, name):
    """q5 is not a number after row 9 of 100. The largest swing passes over it, because comparisons with it are false."""
    times = list(range(10, 1010, 10))
    d = steady_ring(tmp_path / "a", times, state="finished")
    table(d, name, [(t, *([math.nan if i > 9 else 1.0] * 2)) for i, t in enumerate(times, 1)])
    r = mc.read(d)
    assert not_judged(r, name)
    assert json.loads(json.dumps(_plain(r), allow_nan=False))["flow_settled"] is None


def test_a_time_resolved_run_cut_short_is_not_settled(tmp_path):
    c = mc.SQUARE_RING
    case = mc.build_time(c, 0.4e-3)
    d = of.write_case(case, tmp_path / "c")
    times = [10 * case.dt * i for i in range(1, round(case.end / case.dt / 10) + 1)]
    for part, why in ((times[:200], "of the 252 samples"), (times[:-10], "planned length"), (times[:-1], "planned length")):
        ring_history(d, c, part, lambda j, t: 1.0)
        of._save(d, dict(of.status(d), state="finished", time=part[-1], solver_seconds=1.0, nprocs=1))
        assert not_judged(mc.read(d), why)


# ------------------------------------------------------------ command line

def test_bsep_cfd_command(tmp_path, capsys):
    assert cli.main(["cfd", "write", str(tmp_path / "c"), "--case", "duct_coarse"]) == 0
    assert cli.main(["cfd", "status", str(tmp_path / "c")]) == 0
    assert json.loads(capsys.readouterr().out)["state"] == "written"
    assert cli.main(["cfd", "results", str(tmp_path / "c")]) == 1
    assert "no results yet" in capsys.readouterr().err
    assert cli.main(["cfd", "predict", "--case", "duct_coarse"]) == 0
    assert json.loads(capsys.readouterr().out)["prediction"]["f_re"] == pytest.approx(56.908, abs=1e-3)
    assert cli.main(["cfd", "write", str(tmp_path / "d"), "--engine", str(tmp_path / "missing.yaml")]) == 1


# ------------------------------------------------------------ server

@pytest.fixture
def api(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from bsep_sim.server.app import create_app
    f = tmp_path / "fake.py"
    f.write_text(FAKE, encoding="utf-8")
    monkeypatch.setenv(of.ENV, f'"{sys.executable}" "{f}"'.replace("\\", "/"))
    app = create_app(workers=1, warm=False)
    app.state.cfd.root = tmp_path / "jobs"
    with_jobs = TestClient(app)                 # the calculation workers are not started, these routes do not use them
    yield with_jobs
    for j in app.state.cfd.procs.values():
        j.kill()
        j.wait()


def wait(api, jid, states, seconds=40):
    for _ in range(seconds * 5):
        j = api.get(f"/api/cfd/jobs/{jid}").json()
        if j["state"] in states:
            return j
        time.sleep(0.2)
    raise AssertionError(f"still {j['state']}")


def test_job_through_the_server(api):
    o = api.get("/api/cfd").json()
    assert o["openfoam"] == dict(found=True, source=of.ENV, message=None) and o["engine_kinds"][0]["kind"] == "manifold_ring"
    own = next(k for k in o["engine_kinds"] if k["kind"] == "nozzle_plume")
    assert own == dict(kind="nozzle_plume", title="Nozzle and plume of this engine", cells="cells across the exit radius", cells_across=44, iterations=None)
    j = api.post("/api/cfd/jobs", json=dict(case="duct_coarse", nprocs=1)).json()
    assert j["started"] and j["cells"] == 34816 and [p["name"] for p in j.get("planes", [])] == []
    second = api.post("/api/cfd/jobs", json=dict(case="duct_coarse", nprocs=1)).json()
    assert not second["started"] and "is running on this computer" in second["not_started"] and second["state"] == "written"
    assert api.post(f"/api/cfd/jobs/{second['id']}/start", json={}).status_code == 409
    wait(api, j["id"], ["running"])
    for _ in range(100):                        # let the solver make some iterations
        if api.get(f"/api/cfd/jobs/{j['id']}").json()["time"] > 3:
            break
        time.sleep(0.2)
    api.post(f"/api/cfd/jobs/{j['id']}/stop")
    done = wait(api, j["id"], ["stopped"])
    assert done["can_start"] and not done["can_stop"] and 3 < done["time"] < 1000 and done["planes"][0]["name"] == "duct"
    h = api.get(f"/api/cfd/jobs/{j['id']}/history").json()
    assert h["residuals"]["iteration"][-1] == done["time"] and h["monitor"] == dict(iteration=[], series=[])
    assert "Time = 1" in api.get(f"/api/cfd/jobs/{j['id']}/log").json()["text"]
    assert [x["id"] for x in api.get("/api/cfd/jobs").json()["jobs"]][-1] == j["id"]
    z = zipfile.ZipFile(io.BytesIO(api.get(f"/api/cfd/jobs/{j['id']}/case.zip").content))
    assert f"{j['id']}/system/controlDict" in z.namelist()
    r = api.get(f"/api/cfd/jobs/{j['id']}/results")
    assert r.status_code == 422 and "no results yet" in r.json()["error"]["message"]


@posix
def test_a_solver_without_its_runner_can_be_stopped_and_keeps_the_computer_busy(api):
    jobs = api.app.state.cfd
    get = lambda i: api.get(f"/api/cfd/jobs/{i}").json()  # noqa: E731
    jid = api.post("/api/cfd/jobs", json=dict(case="duct_coarse", nprocs=1)).json()["id"]
    until(lambda: get(jid)["time"] > 3, 60)
    jobs.procs[jid].kill()                                              # the runner dies, the server stays
    until(lambda: get(jid)["state"] != "running")
    second = api.post("/api/cfd/jobs", json=dict(case="duct_coarse", start=False)).json()["id"]
    for server in ("same", "restarted"):
        if server == "restarted":
            jobs.procs = {}
        j = get(jid)
        assert j["state"] == "interrupted" and j["solver_alone"] and j["can_stop"] and not j["can_start"], server
        assert api.post(f"/api/cfd/jobs/{second}/start", json={}).status_code == 409
        assert "still going" in api.post(f"/api/cfd/jobs/{jid}/start", json={}).json()["error"]["message"]
    assert api.post(f"/api/cfd/jobs/{jid}/stop").status_code == 200
    until(lambda: not get(jid)["solver_alone"])
    j = get(jid)
    assert j["state"] == "interrupted" and j["can_start"] and not j["can_stop"]
    assert api.post(f"/api/cfd/jobs/{second}/start", json=dict(nprocs=1)).status_code == 200


def test_server_refuses_bad_requests(api, monkeypatch):
    from bsep_sim.server import inputs
    cfg = inputs.load_yaml_file(cases.DEMO)
    paths = lambda d: [e["path"] for e in api.post("/api/cfd/jobs", json=d).json()["error"]["errors"]]     # noqa: E731
    assert paths({}) == ["case"] and paths(dict(case="nope")) == ["case"]
    assert paths(dict(case=[1])) == ["case"] and paths(dict(config=cfg, kind=[1])) == ["kind"]
    assert api.post("/api/cfd/predict", json=dict(case=[1])).status_code == 422
    assert paths(dict(config=cfg, cells_across=500)) == ["cells_across"]
    assert paths(dict(config=cfg, where="github")) == ["where"]
    assert paths(dict(case="duct_coarse", nprocs=0)) == ["nprocs"]
    assert paths(dict(config=dict(cfg, name=3)))[0].startswith("config.")
    for bad in ("nope", "a..b", "a-20260101-000000"):
        assert api.get(f"/api/cfd/jobs/{bad}").status_code == 404
    monkeypatch.setattr(of, "find_install", lambda env=None: None)
    j = api.post("/api/cfd/jobs", json=dict(case="duct_coarse")).json()
    assert not j["started"] and "BSEP_OPENFOAM" in j["not_started"]


def test_job_from_an_engine(api):
    from bsep_sim.server import inputs
    j = api.post("/api/cfd/jobs", json=dict(config=inputs.load_yaml_file(cases.DEMO), cells_across=8, iterations=50, start=False)).json()
    assert j["state"] == "written" and j["end"] == 50 and j["meta"]["ring"]["n"] == 24 and not j["started"]
    assert (api.app.state.cfd.folder(j["id"]) / "engine.yaml").is_file()


# ------------------------------------------------------------ GitHub

class GitHub:
    """Answers like api.github.com for one run."""

    def __init__(self, result):
        self.result, self.calls, self.run, self.job = result, [], None, None

    def __call__(self, *args):
        self.calls.append(args)
        path = next(a for a in args if a.startswith("repos/"))
        if path.endswith("/dispatches"):
            tag = next(a for a in args if a.startswith("inputs[tag]=")).split("=")[1]
            self.run = dict(id=77, html_url="https://github.com/x/actions/runs/77", display_title=f"cfd duct_coarse {tag}", status="queued", conclusion=None)
            return b""
        if "/runs?" in path:
            return json.dumps(dict(workflow_runs=[dict(self.run, id=1, display_title="cfd duct_coarse other"), self.run])).encode()
        if "/jobs?" in path:
            return json.dumps(dict(jobs=[self.job] if self.job else [])).encode()
        if "/artifacts?" in path:
            return json.dumps(dict(artifacts=[dict(id=i, name=n, expired=False) for i, n in enumerate(
                ("results-duct_coarse-part1", "results-duct_coarse-part2", "results-duct_coarse_x-part3"))])).encode()
        if path.endswith("/zip"):
            assert "/artifacts/1/" in path                              # the last part of this case
            return self.result
        return json.dumps(self.run).encode()


def result_zip(folder, **job):
    of.write_case(cases.build("duct_coarse"), folder)
    of._save(folder, dict(of.status(folder), **job))
    table(folder, "p1", [(10, 3.0)])
    tar, z = io.BytesIO(), io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w:gz") as t:
        t.add(folder / "job.json", "job.json")
        t.add(folder / "postProcessing", "postProcessing")
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("history.tar.gz", tar.getvalue())
    return z.getvalue()


def test_github_run(tmp_path, monkeypatch):
    gh = GitHub(result_zip(tmp_path / "r", state="finished", time=113.0, nprocs=4))
    monkeypatch.setattr(github, "_api", gh)
    d = of.write_case(cases.build("duct_coarse"), tmp_path / "c")
    assert github.start(d)["state"] == "queued" and of.status(d)["where"] == "github"
    with pytest.raises(of.OpenFOAMError, match="not been run"):
        github.start(d)
    n = len(gh.calls)
    gh.run["status"], gh.job = "in_progress", dict(name="part1 (duct_coarse)", status="in_progress")
    j = github.sync(d)
    assert j["state"] == "running" and j["run_id"] == 77 and j["stage"] == "part1 (duct_coarse)"
    n = len(gh.calls)
    assert github.sync(d)["state"] == "running" and len(gh.calls) == n          # not asked again within CHECK_S
    gh.run.update(status="completed", conclusion="success")
    j = github.sync(d, force=True)
    assert j["state"] == "finished" and j["time"] == 113 and j["where"] == "github" and "77" in j["url"]
    assert of.history(d, "p1") == [[10.0, 3.0]]


def test_github_takes_named_cases_only(tmp_path, monkeypatch):
    monkeypatch.setattr(github, "_api", lambda *a: pytest.fail("nothing may be sent"))
    d = of.write_case(small(), tmp_path / "c")
    with pytest.raises(of.OpenFOAMError, match="public"):
        github.start(d)


def test_github_message_hides_signed_addresses(monkeypatch):
    class R:
        returncode, stdout, stderr = 1, b"", b'Get "https://store.example/x?sig=SECRET&se=1": Forbidden'
    monkeypatch.setattr(github.shutil, "which", lambda n: "gh")
    monkeypatch.setattr(github.subprocess, "run", lambda *a, **k: R)
    with pytest.raises(of.OpenFOAMError) as e:
        github._api("x")
    assert "SECRET" not in str(e.value) and "store.example" in str(e.value)


def test_job_ids_are_unique_and_checked(tmp_path, monkeypatch):
    monkeypatch.setattr(cj, "_cli", lambda cmd, folder, *a, **k: of.write_case(small(), folder) and "")
    jobs = cj.Jobs(tmp_path)
    a, b = jobs.create(case="duct_coarse"), jobs.create(case="duct_coarse")
    assert a != b and cj.ID.fullmatch(a) and cj.ID.fullmatch(b)
    with pytest.raises(cj.NotFound):
        jobs.folder("../" + a)


def together(fn, n=6):
    """What n calls at the same moment give back: results and errors."""
    gate, out = threading.Barrier(n), []

    def one():
        gate.wait()
        try:
            out.append(fn())
        except of.OpenFOAMError as e:
            out.append(e)
    ts = [threading.Thread(target=one) for _ in range(n)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return out


def test_two_requests_at_once_start_one_run_and_fetch_once(tmp_path, monkeypatch):
    gh, seen = GitHub(result_zip(tmp_path / "r", state="finished", time=113.0, nprocs=4)), []

    def slow(*args):
        time.sleep(0.05)
        seen.append(next(a for a in args if a.startswith("repos/")).split("/")[-1])
        return gh(*args)
    monkeypatch.setattr(github, "_api", slow)
    d = of.write_case(cases.build("duct_coarse"), tmp_path / "c")
    got = together(lambda: github.start(d))
    assert seen.count("dispatches") == 1 and sum(isinstance(g, dict) for g in got) == 1 and all("sent to GitHub" in str(g) for g in got if not isinstance(g, dict))
    gh.run.update(status="completed", conclusion="success")
    got = together(lambda: github.sync(d, force=True))
    assert seen.count("zip") == 1 and {g["state"] for g in got} <= {"queued", "finished"} and of.status(d)["state"] == "finished"
    assert github.sync(d, force=True)["state"] == "finished" and seen.count("zip") == 1


def test_a_refused_start_can_be_tried_again(tmp_path, monkeypatch):
    def refuse(*args):
        assert of.status(d)["state"] == "queued" and "tag" in of.status(d)      # written down before GitHub is asked
        raise of.OpenFOAMError("no")
    monkeypatch.setattr(github, "_api", refuse)
    d = of.write_case(cases.build("duct_coarse"), tmp_path / "c")
    with pytest.raises(of.OpenFOAMError, match="no"):
        github.start(d)
    assert of.status(d)["state"] == "written" and "where" not in of.status(d)


def test_the_claim_of_an_ended_program_is_lifted(tmp_path):
    code = f"from bsep_sim.cfd import github\nimport os\nc = github._claim({str(tmp_path)!r})\nprint(c.__enter__(), flush=True)\nos._exit(1)"
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", cwd=Path(__file__).resolve().parents[1])
    assert r.stdout.strip() == "True"
    with github._claim(tmp_path) as mine, github._claim(tmp_path) as other:
        assert mine and not other


def test_results_of_another_case_leave_the_folder_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(github, "_api", GitHub(result_zip(tmp_path / "r", name="duct_fine", state="finished")))
    with pytest.raises(of.OpenFOAMError, match="are for duct_fine"):
        github.fetch(tmp_path / "c", 77, "duct_coarse")
    assert [p.name for p in (tmp_path / "c").iterdir()] == [".github.lock"]


def test_actions_of_the_cfd_workflow_are_pinned_to_a_commit():
    text = (Path(__file__).resolve().parents[1] / ".github/workflows/cfd.yml").read_text(encoding="utf-8")
    uses = re.findall(r"uses: (\S+)", text)
    assert len(uses) == 6 and all(re.fullmatch(r"[\w-]+/[\w-]+@[0-9a-f]{40}", u) for u in uses)


def test_a_fetch_that_failed_can_be_tried_again(tmp_path, monkeypatch, capsys):
    """A wrong run number first, then the right one into the same folder."""
    from bsep_sim.cfd.__main__ import main
    good = GitHub(result_zip(tmp_path / "r", state="finished", time=113.0, nprocs=4))

    def none(*args):
        return json.dumps(dict(artifacts=[])).encode()
    d = tmp_path / "c"
    monkeypatch.setattr(github, "_api", none)
    assert main(["fetch", str(d), "76", "duct_coarse"]) != 0 and "no results" in "".join(capsys.readouterr())
    monkeypatch.setattr(github, "_api", good)
    assert main(["fetch", str(d), "77", "duct_coarse"]) == 0 and of.status(d)["state"] == "finished"
    assert main(["fetch", str(d), "77", "duct_coarse"]) != 0 and "is not empty" in "".join(capsys.readouterr())


class Killed(BaseException):
    pass


@pytest.mark.parametrize("sent", [False, True])
def test_a_start_cut_off_by_a_kill_is_not_stuck(tmp_path, monkeypatch, sent):
    """The program ends while it asks GitHub. If the request got through, the run is found by its tag. If not, the job can be started again."""
    gh = GitHub(result_zip(tmp_path / "r", state="finished", time=113.0, nprocs=4))

    def cut(*args):
        if any(a.endswith("/dispatches") for a in args):
            if sent:
                gh(*args)
            raise Killed
        return gh(*args) if sent else json.dumps(dict(workflow_runs=[])).encode()
    monkeypatch.setattr(github, "_api", cut)
    d = of.write_case(cases.build("duct_coarse"), tmp_path / "c")
    with pytest.raises(Killed):
        github.start(d)
    assert of.status(d)["state"] == "queued"
    if sent:
        assert github.sync(d, force=True)["run_id"] == 77
        return
    assert github.sync(d, force=True)["state"] == "queued"                  # a run can take a moment to be listed
    with pytest.raises(of.OpenFOAMError, match="try again"):
        github.cancel(d)
    now = time.time()
    monkeypatch.setattr(github.time, "time", lambda: now + github.LISTED_S + 1)
    github.cancel(d)
    j = of.status(d)
    assert j["state"] == "written" and "where" not in j and "tag" not in j and "did not reach GitHub" in j["note"]
    monkeypatch.setattr(github, "_api", gh)
    assert github.start(d)["state"] == "queued" and "note" not in of.status(d) and github.sync(d, force=True)["run_id"] == 77


def test_a_run_that_github_never_lists_ends_as_failed(tmp_path, monkeypatch):
    monkeypatch.setattr(github, "_api", lambda *a: b"" if any(x.endswith("/dispatches") for x in a) else json.dumps(dict(workflow_runs=[])).encode())
    d = of.write_case(cases.build("duct_coarse"), tmp_path / "c")
    github.start(d)
    now = time.time()
    monkeypatch.setattr(github.time, "time", lambda: now + 5 * github.LISTED_S)
    assert github.sync(d, force=True)["state"] == "queued"
    monkeypatch.setattr(github.time, "time", lambda: now + 11 * github.LISTED_S)
    j = github.sync(d, force=True)
    assert j["state"] == "failed" and "never listed" in j["error"]


def damaged(blob, how):
    """The results with the inner archive cut short, with one byte changed, or with a last member that points out of the folder."""
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        tar = z.read("history.tar.gz")
    if how == "cut":
        tar = tar[:-40]
    elif how == "changed":
        i = len(tar) // 2
        tar = tar[:i] + bytes([tar[i] ^ 0xFF]) + tar[i + 1:]
    else:
        raw, out = gzip.decompress(tar), io.BytesIO()
        with tarfile.open(fileobj=io.BytesIO(raw), encoding="utf-8") as a, tarfile.open(fileobj=out, mode="w:gz", encoding="utf-8") as b:
            for m in a.getmembers():
                b.addfile(m, a.extractfile(m) if m.isfile() else None)
            m = tarfile.TarInfo("../../out.txt")
            m.size = 1
            b.addfile(m, io.BytesIO(b"x"))
        tar = out.getvalue()
    new = io.BytesIO()
    with zipfile.ZipFile(new, "w") as f:
        f.writestr("history.tar.gz", tar)
    return new.getvalue()


@pytest.mark.parametrize("how", ["cut", "changed", "outside"])
def test_a_damaged_archive_leaves_nothing_and_can_be_fetched_again(tmp_path, monkeypatch, capsys, how):
    from bsep_sim.cfd.__main__ import main
    blob = result_zip(tmp_path / "r", state="finished", time=113.0, nprocs=4)
    d = tmp_path / "c"
    monkeypatch.setattr(github, "_api", GitHub(damaged(blob, how)))
    assert main(["fetch", str(d), "77", "duct_coarse"]) == 1 and "could not be unpacked" in "".join(capsys.readouterr())
    assert [p.name for p in d.iterdir()] == [github.LOCK] and not (tmp_path / "out.txt").exists() and not (tmp_path.parent / "out.txt").exists()
    monkeypatch.setattr(github, "_api", GitHub(blob))
    assert main(["fetch", str(d), "77", "duct_coarse"]) == 0 and of.history(d, "p1") and sorted(p.name for p in d.iterdir()) == [github.LOCK, "job.json", "postProcessing"]


def test_no_changed_byte_in_the_results_is_taken_as_good(tmp_path, monkeypatch):
    """Each byte of the inner archive changed in turn. Bytes 4 to 9 are the time and the system in the gzip header: they carry no results. Every other one is
    refused, the checksum at the end included."""
    blob = result_zip(tmp_path / "r", state="finished", time=113.0, nprocs=4)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        tar = z.read("history.tar.gz")
    taken = []
    for i in range(len(tar)):
        new = io.BytesIO()
        with zipfile.ZipFile(new, "w") as f:
            f.writestr("history.tar.gz", tar[:i] + bytes([tar[i] ^ 0xFF]) + tar[i + 1:])
        monkeypatch.setattr(github, "_api", GitHub(new.getvalue()))
        try:
            github.fetch(tmp_path / f"c{i}", "77", "duct_coarse")
            taken.append(i)
        except of.OpenFOAMError as e:
            assert "could not be unpacked" in str(e)
    assert set(taken) <= set(range(4, 10))


def test_a_fetch_cut_off_by_a_kill_can_be_tried_again(tmp_path, monkeypatch):
    """The program ends while it unpacks. What it left is cleared by the next fetch."""
    from bsep_sim.cfd.__main__ import main
    blob = result_zip(tmp_path / "r", state="finished", time=113.0, nprocs=4)
    monkeypatch.setattr(github, "_api", GitHub(blob))
    d = tmp_path / "c"
    (d / github.PART / "postProcessing").mkdir(parents=True)
    (d / github.PART / "postProcessing" / "half").write_text("1", encoding="utf-8")
    assert main(["fetch", str(d), "77", "duct_coarse"]) == 0
    assert sorted(p.name for p in d.iterdir()) == [github.LOCK, "job.json", "postProcessing"] and not (d / "postProcessing/half").exists()


def test_a_damaged_archive_ends_a_job_of_the_app_as_failed(tmp_path, monkeypatch):
    gh = GitHub(damaged(result_zip(tmp_path / "r", state="finished", time=113.0, nprocs=4), "cut"))
    monkeypatch.setattr(github, "_api", gh)
    d = of.write_case(cases.build("duct_coarse"), tmp_path / "c")
    before = sorted(p.name for p in d.iterdir())
    github.start(d)
    gh.run.update(status="completed", conclusion="success")
    j = github.sync(d, force=True)
    assert j["state"] == "failed" and "could not be unpacked" in j["error"] and sorted(p.name for p in d.iterdir() if p.name != github.LOCK) == before


def test_a_job_queued_by_the_older_code_does_not_stay_queued(tmp_path, monkeypatch):
    """It holds no time of the request. The wait counts from the first look, and a run that shows up is still taken."""
    monkeypatch.setattr(github, "_api", lambda *a: json.dumps(dict(workflow_runs=[])).encode())
    now = time.time()
    clock = [now]
    monkeypatch.setattr(github.time, "time", lambda: clock[0])
    d = of.write_case(cases.build("duct_coarse"), tmp_path / "c")
    old = dict(of.status(d), where="github", state="queued", tag="job-old", checked=0.0)
    of._save(d, old)
    assert github.sync(d, force=True)["state"] == "queued"
    clock[0] = now + 5 * github.LISTED_S
    assert github.sync(d, force=True)["state"] == "queued"
    clock[0] = now + 11 * github.LISTED_S
    j = github.sync(d, force=True)
    assert j["state"] == "failed" and "never listed" in j["error"]
    of._save(d, old)
    gh = GitHub(b"")
    gh.run = dict(id=77, html_url="u", display_title="cfd duct_coarse job-old", status="queued", conclusion=None)
    monkeypatch.setattr(github, "_api", gh)
    assert github.sync(d, force=True)["run_id"] == 77


WINDOW = """
import sys, time
from bsep_sim.cfd import jobs, openfoam as of
j = jobs.Jobs(sys.argv[1])
of.check_machine = lambda *a, **k: {}
print("ready", flush=True)
sys.stdin.readline()
try:
    j.start(sys.argv[2], nprocs=1)
    print("started", flush=True)
    j.procs[sys.argv[2]].wait()
except of.OpenFOAMError as e:
    print("refused", e, flush=True)
"""


@pytest.mark.parametrize("same", [True, False])
def test_three_windows_of_the_app_start_one_run(tmp_path, monkeypatch, same):
    """Each window has its own server. Pressed at the same moment, for one job or for three, one run starts and the others are told why theirs does not."""
    f = tmp_path / "fake.py"
    f.write_text(FAKE, encoding="utf-8")
    monkeypatch.setenv(of.ENV, f'"{sys.executable}" "{f}"'.replace("\\", "/"))
    root = tmp_path / "jobs"
    ids = [f"duct_coarse-20260101-00000{i}" for i in range(3)]
    for i in ids:
        of.write_case(cases.build("duct_coarse"), root / i)
    ps = [subprocess.Popen([sys.executable, "-c", WINDOW, str(root), ids[0] if same else i], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
                           cwd=Path(__file__).resolve().parents[1]) for i in ids]
    try:
        assert all(p.stdout.readline().strip() == "ready" for p in ps)
        for p in ps:
            p.stdin.write("go\n")
            p.stdin.flush()
        said = [p.stdout.readline().strip() for p in ps]
        assert sum(s == "started" for s in said) == 1 and all("another window" in s or "is running on this computer" in s or "cannot be started" in s for s in said if s != "started"), said
        assert sum((root / i / "runner.log").exists() for i in ids) == 1
        for _ in range(300):
            if any(of.status(root / i)["state"] == "running" for i in ids):
                break
            time.sleep(0.1)
        [of.stop(root / i) for i in ids if of.status(root / i)["state"] == "running"]
    finally:
        for p in ps:
            p.communicate(timeout=60)


def test_a_second_runner_of_a_folder_is_refused(tmp_path):
    d = of.write_case(cases.build("duct_coarse"), tmp_path / "c")
    with of.claim(d, of.RUN_LOCK) as mine, pytest.raises(of.OpenFOAMError, match="already running"):
        assert mine
        of.run(d)


def test_a_launch_that_never_wrote_its_state_is_not_stuck(tmp_path):
    """The mark of a window that is starting a job counts for a minute. After that the job can be started again."""
    jid = "duct_coarse-20260101-000000"
    d = of.write_case(cases.build("duct_coarse"), tmp_path / jid)
    of._save(d, dict(of.status(d), launch=time.time()))
    j = cj.Jobs(tmp_path).get(jid)
    assert j["state"] == "starting" and not j["can_start"]
    of._save(d, dict(of.status(d), launch=time.time() - cj.LAUNCH_S - 1))
    j = cj.Jobs(tmp_path).get(jid)
    assert j["state"] == "written" and j["can_start"]


@pytest.mark.parametrize("taken", [True, False])
def test_a_github_start_whose_answer_is_lost_stays_queued(tmp_path, monkeypatch, taken):
    """GitHub took the start and the answer came too late, or it never arrived. The job waits for its tag, and only a run that is not there after two minutes frees it."""
    gh, now = GitHub(b""), [1e9]

    def late(*args):
        if any(a.endswith("/dispatches") for a in args):
            if taken:
                gh(*args)
            now[0] += 300
            raise github.NoAnswer("GitHub did not answer in time")
        return gh(*args) if taken else json.dumps(dict(workflow_runs=[])).encode()
    monkeypatch.setattr(github, "_api", late)
    monkeypatch.setattr(github.time, "time", lambda: now[0])
    d = of.write_case(cases.build("duct_coarse"), tmp_path / "c")
    j = github.start(d)
    assert j["state"] == "queued" and j["where"] == "github" and "looked for" in j["note"]
    with pytest.raises(of.OpenFOAMError):
        github.start(d)                                     # no second run
    j = github.sync(d, force=True)
    assert j["state"] == "queued" and (j.get("run_id") == 77 and "note" not in j if taken else "run_id" not in j)
    if not taken:
        now[0] += github.LISTED_S + 1
        assert github.sync(d, force=True)["state"] == "written"


@pytest.mark.parametrize("said, lost", [(b"gh: Server Error (HTTP 502)", True), (b'Post "https://api.github.com/x": read: connection reset by peer', True), (b'Post "https://x": EOF', True),
                                        (b"gh: Not Found (HTTP 404)", False), (b"gh: Must have admin rights (HTTP 403)", False), (b"error connecting to api.github.com", False),
                                        (b"To get started with GitHub CLI, please run:  gh auth login", False)])
def test_a_refusal_is_told_from_a_lost_answer(monkeypatch, said, lost):
    class R:
        returncode, stdout, stderr = 1, b"", said
    monkeypatch.setattr(github.shutil, "which", lambda n: "gh")
    monkeypatch.setattr(github.subprocess, "run", lambda *a, **k: R)
    with pytest.raises(of.OpenFOAMError) as e:
        github._api("x")
    assert isinstance(e.value, github.NoAnswer) == lost


def test_a_changed_byte_of_the_outer_zip_ends_in_a_plain_refusal(tmp_path, monkeypatch):
    """Four of them ask for a way of packing that Python does not have. A change that is not seen, as in the date of a file, leaves the results as they are."""
    blob = result_zip(tmp_path / "r", state="finished", time=113.0, nprocs=4)
    good = {p.relative_to(tmp_path / "r").as_posix(): p.read_bytes() for p in (tmp_path / "r/postProcessing").rglob("*") if p.is_file()}
    for i in range(len(blob)):
        monkeypatch.setattr(github, "_api", GitHub(blob[:i] + bytes([blob[i] ^ 0xFF]) + blob[i + 1:]))
        d = tmp_path / f"c{i}"
        try:
            github.fetch(d, "77", "duct_coarse")
        except of.OpenFOAMError:
            continue
        assert {p.relative_to(d).as_posix(): p.read_bytes() for p in (d / "postProcessing").rglob("*") if p.is_file()} == good, i


def test_a_stop_during_the_swap_of_the_job_file_is_not_lost(tmp_path, monkeypatch):
    """Windows refuses to open job.json at the moment the runner swaps it. The request waits for that and goes through. A file that stays closed is still an error."""
    d = of.write_case(cases.build("duct_coarse"), tmp_path / "c")
    real, left = Path.read_text, [3]

    def read(self, *a, **k):
        if self.name == "job.json" and left[0] > 0:
            left[0] -= 1
            raise PermissionError(13, "Permission denied")
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", read)
    monkeypatch.setattr(of.time, "sleep", lambda s: None)
    of.stop(d)
    assert (d / "STOP").exists() and left[0] == 0
    left[0] = 10**6
    with pytest.raises(PermissionError):
        of.status(d)
