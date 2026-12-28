# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Job list of the server, and the project and version routes of the app (docs/models/job-list.md, docs/models/project-files.md)."""
import json
import os
import socket
import threading
import time
import zipfile
from io import BytesIO
from pathlib import Path

import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.project import bundle, history
from bsep_sim.server import inputs, job_list, project_routes, store
from bsep_sim.server.app import create_app

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"


@pytest.fixture(scope="module")
def place(tmp_path_factory):
    """The folders of the server for this module: nothing is written to the clone."""
    root = tmp_path_factory.mktemp("work")
    m = pytest.MonkeyPatch()
    m.setattr(inputs, "RUNS", root / "runs")
    m.setattr(inputs, "DATA", root / "data")
    m.setattr(store, "DESIGNS", root / "designs")
    (root / "runs").mkdir()
    yield root
    m.undo()


@pytest.fixture(scope="module")
def client(place):
    from fastapi.testclient import TestClient
    with TestClient(create_app(workers=2)) as c:
        yield c


def small(**operating):
    d = json.loads(io.load(DEMO).model_dump_json(exclude_unset=True))
    d["cooling"][0]["n_stations"] = 24
    d.update(transient=None, structures=None, losses=None)
    d["operating"].update(operating)
    return d


def ok(r):
    assert r.status_code == 200, r.text[:400]
    return r.json()


def wait(client, n, *states, t=120):
    end = time.time() + t
    while time.time() < end:
        j = ok(client.get(f"/api/jobs/{n}"))
        if j["state"] in states:
            return j
        time.sleep(0.1)
    raise AssertionError(f"job {n} is still {j}")


SLOW = dict(pc_bar=[20.0 + k for k in range(12)])          # a throttle map that runs long enough to be stopped


def test_a_job_goes_on_when_its_page_closes_and_the_answer_is_kept(client, place):
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        j = ok(client.post("/api/jobs", json=dict(task="throttle", params=dict(pc_bar=[38.0, 40.0]), config=small(), title="two pressures")))
        assert j["state"] in ("queued", "running") and j["title"] == "two pressures" and not any(k.startswith("_") for k in j)
        assert ws.receive_json()["type"] == "job"
    done = wait(client, j["id"], "done", "failed")
    assert done["state"] == "done" and done["cached"] is False and done["ended"] >= done["started"] >= done["submitted"]
    rows = ok(client.get(f"/api/jobs/{j['id']}/result"))["rows"]
    from bsep_sim.engine.analysis import throttle_map
    from bsep_sim.engine.config import EngineConfig
    direct = throttle_map(EngineConfig.model_validate(small()), [38e5, 40e5], workers=1)
    assert [r["T_wg_max_K"] for r in rows] == pytest.approx([r["T_wg_max_K"] for r in direct], abs=0.5) and [r["mdot"] for r in rows] == [r["mdot"] for r in direct]
    t = time.time()
    again = ok(client.post("/api/jobs", json=dict(task="throttle", params=dict(pc_bar=[38.0, 40.0]), config=small())))
    assert again["state"] == "done" and again["cached"] and time.time() - t < 5 and ok(client.get(f"/api/jobs/{again['id']}/result"))["rows"] == rows
    other = ok(client.post("/api/jobs", json=dict(task="throttle", params=dict(pc_bar=[38.0, 40.0]), config=small(of=1.25))))
    assert not other["cached"] and other["key"] != again["key"]
    wait(client, other["id"], "done")


def test_the_same_question_on_a_page_is_answered_from_the_list(client):
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json(dict(type="run", v=1, task="throttle", params=dict(pc_bar=[38.0, 40.0]), config=small()))
        got = ws.receive_json()
        while got["type"] == "job":
            got = ws.receive_json()
        assert got["type"] == "task" and len(got["data"]["rows"]) == 2          # no progress message first: nothing was calculated


def test_a_running_and_a_waiting_job_can_be_stopped(client):
    a, b = (ok(client.post("/api/jobs", json=dict(task="throttle", params=SLOW, config=small(of=o)))) for o in (1.31, 1.32))
    assert ok(client.post("/api/jobs", json=dict(task="throttle", params=SLOW, config=small(of=1.32))))["id"] == b["id"]          # asked twice, queued once
    wait(client, a["id"], "running")
    assert ok(client.get(f"/api/jobs/{b['id']}"))["state"] == "queued"                                                         # two workers, one for the open page
    assert client.delete(f"/api/jobs/{b['id']}").status_code == 422
    assert ok(client.post(f"/api/jobs/{b['id']}/cancel", json={}))["state"] == "cancelled"
    t = time.time()
    ok(client.post(f"/api/jobs/{a['id']}/cancel", json={}))
    assert wait(client, a["id"], "cancelled", t=20)["state"] == "cancelled" and time.time() - t < 15
    r = client.get(f"/api/jobs/{a['id']}/result")
    assert r.status_code == 422 and "cancelled" in r.json()["error"]["message"]
    assert ok(client.delete(f"/api/jobs/{a['id']}"))["removed"] and a["id"] not in [j["id"] for j in ok(client.get("/api/jobs"))["jobs"]]
    c = ok(client.post("/api/jobs", json=dict(task="throttle", params=dict(pc_bar=[40.0]), config=small())))                    # the list goes on
    assert wait(client, c["id"], "done", "failed")["state"] == "done"


def test_a_failed_job_says_why_and_a_bad_one_is_refused(client):
    j = ok(client.post("/api/jobs", json=dict(task="throttle", params=dict(pc_bar=[]), config=small())))
    j = wait(client, j["id"], "failed", "done")
    assert j["state"] == "failed" and "chamber pressures" in j["error"]
    for body in (dict(task="nothing", config=small()), dict(task="throttle", params=[1], config=small()), dict(task="throttle", config=dict(name="x"))):
        assert client.post("/api/jobs", json=body).status_code == 422
    assert client.get("/api/jobs/99999").status_code == 422


def test_the_key_follows_everything_a_result_depends_on(tmp_path, monkeypatch):
    from bsep_sim.engine import provenance
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.server import workers
    (tmp_path / "start.csv").write_text("t,pc\n0,0\n1,1\n", encoding="utf-8")
    d = small()
    d["transient"] = dict(profile="table", table_file=str(tmp_path / "start.csv"))
    k = lambda **kw: job_list.key("task", kw.get("task", "throttle"), EngineConfig.model_validate(kw.get("d", d)), kw.get("params", {}))          # noqa: E731
    base = k()
    assert k() == base and k(d=json.loads(json.dumps(d))) == base
    assert len({base, k(task="plan"), k(params=dict(a=1)), k(d={**d, "name": "other"})}) == 4
    (tmp_path / "start.csv").write_text("t,pc\n0,0\n2,1\n", encoding="utf-8")
    assert k() != base
    base = k()
    monkeypatch.setattr(workers, "code_stamp", lambda: 1.0)
    changed = k()
    monkeypatch.setattr(provenance, "data_version", lambda: dict(sha256="other", files=1))
    assert len({base, changed, k()}) == 3


def test_kept_results_stay_within_their_limit(tmp_path, monkeypatch):
    import os
    monkeypatch.setattr(inputs, "RUNS", tmp_path)
    monkeypatch.setattr(job_list, "KEEP_FILES", 3)
    for i in range(6):
        job_list._store(f"k{i}", dict(n=i))
        os.utime(job_list.folder() / f"k{i}.json", (i + 1, i + 1))
    job_list._store("new", dict(n=9))
    assert sorted(p.stem for p in job_list.folder().iterdir()) == ["k4", "k5", "new"] and job_list.stored("new") == dict(n=9) and job_list.stored("k0") is None
    job_list._store("files", dict(files=dict(html="x_report/report.html")))
    assert job_list.stored("files") is None                       # the report it names is gone
    f = inputs.RUNS / "x_report/report.html"
    f.parent.mkdir(parents=True)
    f.write_text("design A", encoding="utf-8")
    job_list._store("files", dict(files=dict(html="x_report/report.html", data="x_report")))
    assert job_list.stored("files") == dict(files=dict(html="x_report/report.html", data="x_report"))
    f.write_text("design B", encoding="utf-8")                      # another design with the same name was reported since
    assert job_list.stored("files") is None


def test_jobs_from_the_command_line(place, tmp_path, capsys):
    """A real server on a free port."""
    import uvicorn
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(workers=1, warm=False), host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    try:
        while not server.started:
            time.sleep(0.1)
        f = tmp_path / "e.yaml"
        f.write_text(yaml.safe_dump(small()), encoding="utf-8")
        p = ["--port", str(port)]
        assert cli.main(["jobs", "list", *p]) == 0 and "no jobs" in capsys.readouterr().out
        assert cli.main(["jobs", "add", "throttle", str(f), "--params", '{"pc_bar": [40]}', *p]) == 0
        assert cli.main(["jobs", "result", "1", "-o", str(tmp_path / "r.json"), *p]) == 0
        assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["rows"][0]["pc_bar"] == 40.0
        assert cli.main(["jobs", "list", *p]) == 0 and "done" in capsys.readouterr().out
        assert cli.main(["jobs", "add", "throttle", str(f), "--params", "{", *p]) == 2 and cli.main(["jobs", "cancel", "77", *p]) == 2
    finally:
        server.should_exit = True
        t.join(20)
    assert cli.main(["jobs", "list", "--port", str(port)]) == 1 and "no server on port" in capsys.readouterr().err


# ---------- project and version routes ----------
def test_a_project_goes_from_one_app_to_another(client, place):
    (inputs.DATA / "uploads").mkdir(parents=True, exist_ok=True)
    (inputs.DATA / "uploads/fire.csv").write_text("t_s,pc_bar\n0,1\n", encoding="utf-8")
    from bsep_sim import textio
    m = pytest.MonkeyPatch()
    m.setattr(textio, "WORK", place)
    m.setattr(textio, "ROOT", place)
    try:
        ok(client.put("/api/designs/mine", json=dict(config=small(of=1.1))))
        ok(client.put("/api/designs/mine", json=dict(config=small(), note="back to 1.2")))
        r = client.post("/api/project/pack", json=dict(design="mine", versions="mine", notes="# A note", measured=["data/uploads/fire.csv"], hardware="demo_3kN_40bar"))
        assert r.status_code == 200, r.text[:300]
        assert set(zipfile.ZipFile(BytesIO(r.content)).namelist()) == {"project.json", "design.yaml", "hardware.yaml", "notes.md", "measured/fire.csv", "versions/0001.yaml", "versions/0002.yaml"}
        got = [ok(client.post("/api/upload/project", content=r.content, headers={"content-type": "application/zip"})) for _ in range(2)]
        assert [g["design"] for g in got] == ["demo_3kN_40bar", "demo_3kN_40bar_2"] and got[0]["remarks"] == "# A note"          # nothing is replaced
        g = got[0]
        assert (place / g["measured"][0]).read_text(encoding="utf-8").startswith("t_s,pc_bar") and g["hardware"] == "upload:demo_3kN_40bar"
        d = ok(client.get(f"/api/designs/{g['design']}"))["config"]
        assert history.diff(d, small()) == []
        assert [v["remark"] for v in ok(client.get(f"/api/designs/{g['design']}/versions"))["versions"]] == ["from the project file", "from the project file"]
        for path in ("../../etc/passwd", "configs/demo_3kN_40bar.yaml", "data/uploads/none.csv"):
            assert client.post("/api/project/pack", json=dict(design="mine", measured=[path])).status_code == 422
        assert "private" in client.post("/api/project/pack", json=dict(design="mine", notes="password: hunter22")).json()["error"]["message"]
        assert client.post("/api/upload/project", content=b"no zip", headers={"content-type": "application/zip"}).status_code == 422
    finally:
        m.undo()


def test_versions_in_the_app(client):
    assert project_routes.PROJECTS == "uploads/projects"
    for o in (1.2, 1.3):
        ok(client.put("/api/designs/v", json=dict(config=small(of=o))))
    assert [v["n"] for v in ok(client.get("/api/designs/v/versions"))["versions"]] == [2, 1]
    assert ok(client.get("/api/designs/v/versions/1"))["config"]["operating"]["of"] == 1.2
    rows = ok(client.post("/api/designs/v/versions/diff", json=dict(old=1, config=small(of=1.4))))["rows"]
    assert [(r["path"], r["old_text"], r["new_text"]) for r in rows] == [("operating.of", "1.2", "1.4")]
    assert ok(client.post("/api/designs/v/versions/restore", json=dict(version=1)))["version"] == 3
    assert client.get("/api/designs/none/versions").status_code == 422 and client.get("/api/designs/v/versions/9").status_code == 422


def test_a_report_of_the_app_as_one_zip(client, place):
    f = inputs.RUNS / "demo_report"
    f.mkdir(parents=True, exist_ok=True)
    (f / "report.html").write_text(f"<p>{place / 'x.yaml'}</p>", encoding="utf-8")
    r = client.get("/api/report-zip/demo_report")
    assert r.status_code == 200 and zipfile.ZipFile(BytesIO(r.content)).read("demo_report/report.html") == b"<p>x.yaml</p>"
    assert all(client.get(f"/api/report-zip/{n}").status_code == 422 for n in ("none", "none_report", "demo")) and client.get("/api/report-zip/..%2F..%2Fx").status_code in (404, 422)
    assert bundle.SUFFIX == ".bsep.zip"
    (inputs.RUNS / "demo_report_short").mkdir()
    (inputs.RUNS / "demo_report_short/report.html").write_text("short", encoding="utf-8")
    assert zipfile.ZipFile(BytesIO(client.get("/api/report-zip/demo_report_short").content)).read("demo_report_short/report.html") == b"short"


def test_a_project_takes_the_newest_report_of_the_design_as_it_is(client, place):
    from bsep_sim.engine.provenance import manifest
    c, other = small(), small(of=1.3)
    c["name"] = other["name"] = "packed"
    ask = lambda: client.post("/api/project/contents", json=dict(config=c, report=True))                      # noqa: E731
    for i, (end, of) in enumerate((("_report", c), ("_report_short", c), ("_report", other))):
        f = inputs.RUNS / f"packed{end}"
        (f / "data").mkdir(parents=True, exist_ok=True)
        (f / "report.html").write_text(end, encoding="utf-8")
        os.utime(f / "report.html", (i + 1, i + 1))
        (f / "data/manifest.json").write_text(json.dumps(manifest(EngineConfig.model_validate(of))), encoding="utf-8")
        r = ask()
        assert r.status_code == 200 and {n["name"].split("/")[1] for n in r.json()["files"] if n["name"].startswith("results/")} == {f"packed{'_report' if i == 0 else '_report_short'}"}
    (inputs.RUNS / "packed_report_short/data/manifest.json").unlink()
    assert ask().status_code == 422


# ---------- review of 2026-12-23 ----------
def test_a_job_cancelled_before_its_first_step_ends_and_the_next_one_starts(place, monkeypatch):
    """The task of the job had not run yet when it was cancelled, so nothing marked it as ended."""
    import asyncio
    from types import SimpleNamespace
    monkeypatch.setattr(job_list, "key", lambda *a: f"none-{next(numbers)}")
    numbers = iter(range(100))

    async def main():
        done = asyncio.Event()

        async def run(kind, payload, progress, who):
            done.set()
            return dict(x=1)
        jobs, cfg = job_list.JobList(SimpleNamespace(n=2, run=run)), SimpleNamespace(name="e")
        a, b = jobs.add("transient", {}, cfg), jobs.add("transient", {}, cfg)
        jobs.cancel(a["id"])                                                   # at once, in the same step of the loop
        await asyncio.wait_for(done.wait(), 5)
        for _ in range(100):
            if jobs.get(b["id"])["state"] == "done":
                break
            await asyncio.sleep(0.02)
        return [jobs.get(j["id"]) for j in (a, b)]
    a, b = asyncio.run(main())
    assert a["state"] == "cancelled" and a["ended"] and b["state"] == "done"


def test_routes_answer_bad_requests_in_words(client, place):
    ok(client.put("/api/designs/twotabs", json=dict(config=small())))
    v = ok(client.get("/api/designs/twotabs"))["version"]
    ok(client.put("/api/designs/twotabs", json=dict(config=small(of=1.3), base=v)))
    r = client.put("/api/designs/twotabs", json=dict(config=small(of=1.4), base=v))
    assert r.status_code == 409 and r.json()["error"]["code"] == "outdated" and r.json()["error"]["version"] == v + 1
    for bad in ([1], "text"):
        r = client.post("/api/designs/twotabs/versions/diff", json=dict(old=1, config=bad))
        assert r.status_code == 422 and "expected an object" in r.json()["error"]["message"]
    history.keep(store.DESIGNS, "twotabs", "a: [\n")
    n = history.versions(store.DESIGNS, "twotabs")[-1]["n"]
    assert client.get(f"/api/designs/twotabs/versions/{n}").status_code == client.post("/api/designs/twotabs/versions/diff", json=dict(old=n, config=small())).status_code == 422
    d = ok(client.post("/api/project/contents", json=dict(config=small(), notes="look at me")))
    assert [f["file"] for f in d["files"]] == ["design.yaml", "notes.md"] and d["remarks"] == "look at me" and "not searched" in d["searched"]
