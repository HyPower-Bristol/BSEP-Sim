# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Outside results in the app: POST /api/upload/outside and what the task adds for the page (bsep_sim/server/outside_tasks.py)."""
import json
from functools import partial
from pathlib import Path

import numpy as np
import pytest
import yaml

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from bsep_sim.engine import io  # noqa: E402
from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.server import app as server_app  # noqa: E402
from bsep_sim.server import inputs, outside_tasks  # noqa: E402
from bsep_sim.validation import outside as o  # noqa: E402

DEMO = Path(__file__).resolve().parents[1] / "configs/demo_3kN_40bar.yaml"


class Ctx:
    def progress(self, *a): pass
    def check(self): pass


@pytest.fixture(scope="module")
def cfg():
    return io.load(DEMO)


@pytest.fixture(scope="module")
def own(cfg):
    """x in mm and the hot wall of the march, as a file of another program would hold them."""
    leg = analyze(cfg).circuits[0]["legs"][0].arrays()
    order = np.argsort(leg["x"])
    return np.asarray(leg["x"])[order] * 1e3, np.asarray(leg["T_wg"])[order]


@pytest.fixture(scope="module")
def client():
    with TestClient(server_app.create_app(workers=1), base_url="http://127.0.0.1") as c:
        yield c


def result(cfg, file="wall.csv", **more):
    d = dict(kind="coolant", name="app_run", source=dict(program="Code 1", date="2026-01-31"), design=o.design_of(cfg), settled=True,
             limits_before_run=True, limits_set_by="A. Tester",
             values=dict(T_hot=dict(file=file, x_column="x", x_unit="mm", column="T", unit="K", limit_percent=5,
                                    coarse=dict(file=file, x_column="x", column="T"), mesh_limit_percent=2)))
    d.update(more)
    return yaml.safe_dump(d)


def csv_text(x, T, end="\n"):
    return "x,T" + end + "".join(f"{a},{b}{end}" for a, b in zip(x, T))


def send(client, params):
    return client.post("/api/upload/outside", json=dict(config=yaml.safe_load(DEMO.read_text(encoding="utf-8")), params=params))


def message(r):
    assert r.status_code in (413, 422), r.text
    return r.json()["error"]["message"]


def test_route_verdict_curves_and_report(client, cfg, own):
    """The march fed back, with one point raised by 10 %: that point is judged and stays in the thinned curve. A file name without
    its folder and CRLF line ends, as a browser gives them. Larger than a normal request."""
    x, T = own
    xx = np.linspace(x[0], x[-1], 40_000)
    TT = np.interp(xx, x, T)
    TT[777] *= 1.1
    text = csv_text(xx, TT, "\r\n")
    assert len(text) > inputs.MAX_BYTES
    r = send(client, dict(text=result(cfg, "runs/wall.csv"), tables={"wall.csv": text}))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["status"] == "FAIL" and not d["recorded"] and "Result: FAIL" in d["report"]
    c = d["curves"][0]
    assert c["label"] == "T_hot" and c["unit"] == "K" and len(c["x"]) == len(c["y"]) == len(c["difference"]) < 2000
    assert max(c["difference"]) == pytest.approx(d["rows"][0]["difference"], abs=1e-9) == pytest.approx(0.1, abs=1e-3)
    assert len(c["px"]) == len(c["py"]) == len(x)


def test_route_keeps_the_rules(client, cfg, own):
    """Limits written after the run stay NOT CHECKED, a small difference or not."""
    r = send(client, dict(text=result(cfg, limits_before_run=False), tables={"wall.csv": csv_text(*own)})).json()
    assert r["status"] == "NOT CHECKED" and "after the run" in r["checks"][0]["why"]
    assert r["curves"][0]["difference"] == pytest.approx([0.0] * len(own[0]), abs=1e-9)


@pytest.mark.parametrize("params, want", [
    (dict(text="kind: [", tables={}), "no YAML or JSON"),
    (dict(text="- 1\n- 2\n"), "needs the entries"),
    (dict(text=""), "needs the entries"),
    (dict(text=5), "text of the result file"),
    (dict(text="a: &a [1]\nb: *a\n"), "aliases"),
    (dict(text="kind: coolant\nname: 2026-13-45\n"), "no YAML or JSON"),
    (dict(text="kind: nothing\n"), "kind: one of"),
    (dict(text="x: 1", tables=[1]), "file names with their text"),
    (dict(text="x: 1", record="yes"), "true or false"),
    ({}, "the result has to be a table"),
])
def test_route_bad_input(client, params, want):
    assert want in message(send(client, params))


def test_route_bad_files(client, cfg, own):
    tables = {"wall.csv": csv_text(*own)}
    # no file of this computer is read for a name in the result file
    for name in ("/etc/passwd", "../configs/demo_3kN_40bar.yaml", str(DEMO)):
        assert "was not given" in message(send(client, dict(text=result(cfg, name), tables=tables)))
    assert "was not given" in message(send(client, dict(text=result(cfg), tables={})))
    assert "header line" in message(send(client, dict(text=result(cfg), tables={"wall.csv": ""})))
    assert "no column" in message(send(client, dict(text=result(cfg), tables={"wall.csv": "a,b\nhello,world\n"})))
    huge = "kind: coolant\nname: a\nsource: {program: p}\nvalues: {dp: {value: 1" + "0" * 400 + ", unit: Pa}}\n"
    assert "cannot be read" in message(send(client, dict(text=huge)))


def test_route_size_and_shape(client, monkeypatch):
    assert client.post("/api/upload/outside", content=b"not json").status_code == 422
    assert client.post("/api/upload/outside", json=[1]).status_code == 422
    assert client.post("/api/upload/outside", json=dict(params=dict(text="x"))).status_code == 422
    assert client.post("/api/upload/outside", json=dict(params={}), headers={"origin": "http://example.org"}).status_code == 403
    monkeypatch.setattr(outside_tasks, "MAX_BYTES", 100)
    assert "larger than" in message(send(client, dict(text="x" * 200)))


def test_record_once_and_two_tables_of_one_name(cfg, own, tmp_path, monkeypatch):
    monkeypatch.setattr(o, "record", partial(o.record, root=tmp_path))
    p = dict(text=result(cfg), tables={"wall.csv": csv_text(*own)}, record=True)
    assert outside_tasks.outside_compare(cfg, p, Ctx())["recorded"]
    kept = json.loads((tmp_path / o.RECORDS / "app_run.json").read_text(encoding="utf-8"))
    assert "curves" not in kept and "report" not in kept and kept["status"] == "pass"
    with pytest.raises(inputs.InputError, match="exists"):
        outside_tasks.outside_compare(cfg, p, Ctx())
    # two tables of one short name: one upload does not stand for both
    doc = yaml.safe_load(result(cfg, "fine/wall.csv"))
    doc["values"]["T_hot"]["coarse"]["file"] = "coarse/wall.csv"
    with pytest.raises(inputs.InputError, match="was not given"):
        outside_tasks.outside_compare(cfg, dict(text=yaml.safe_dump(doc), tables={"wall.csv": csv_text(*own)}), Ctx())
