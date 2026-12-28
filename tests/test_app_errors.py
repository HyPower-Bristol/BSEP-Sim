# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Faults that emptied or froze an app page."""

import json
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "bsep_sim" / "web"


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_solved_quantity_without_a_unit_formats():
    """A solved O/F or area ratio has no unit kind. The formatter threw and left the Nozzle and chamber page blank."""
    js = f"""
const vm = require('vm');
const src = require('fs').readFileSync({json.dumps(str(WEB / "js" / "core.js"))}, 'utf8').split('/* ============ colour schemes')[0];
const ctx = {{}}; vm.createContext(ctx);
vm.runInContext(src + ';globalThis.out = [kd("", 6, 3), ku(""), kd("P", 4e6) + " " + ku("P")];', ctx);
console.log(JSON.stringify(ctx.out));
"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == ["6.000", "", "40.0 bar"]


@pytest.fixture
def client():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from bsep_sim.server.app import create_app
    with TestClient(create_app(workers=1, warm=False), base_url="http://127.0.0.1") as c:
        yield c


STATES = dict(pc=dict(state="solve"), of=dict(state="fixed", value=1.2), eps=dict(state="fixed", value=6.0), d_t=dict(state="fixed", value=0.0252), thrust=dict(state="fixed", value=3000.0))


def edit(client, **kw):
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json(dict(type="patch", v=1, preset="demo_3kN_40bar", options=dict(tier2=False), **kw))
        return ws.receive_json()


def test_every_cea_call_of_the_server_process_is_on_one_thread(client, monkeypatch):
    """Quantity states were solved on the event loop while tier 1 ran on its own thread. rocketcea is not thread safe: KeyError in its cache."""
    from bsep_sim.server import compute
    seen, solve, tier1 = [], compute.resolve_states, compute.tier1
    monkeypatch.setattr(compute, "resolve_states", lambda *a: (seen.append(threading.get_ident()), solve(*a))[1])
    monkeypatch.setattr(compute, "tier1", lambda *a: (seen.append(threading.get_ident()), tier1(*a))[1])
    assert edit(client, states=STATES)["type"] == "tier1"
    assert client.post("/api/tier1", json=dict(preset="demo_3kN_40bar", states=STATES)).status_code == 200
    assert len(seen) == 4 and len(set(seen)) == 1


def test_an_edit_that_fails_in_the_solver_is_answered(client, monkeypatch):
    """The page waited for ever: the exception was lost with the task."""
    from bsep_sim.server import compute

    def broken(*a):
        raise KeyError("LOX / IPA")

    monkeypatch.setattr(compute, "resolve_states", broken)
    m = edit(client, states=STATES)
    assert m["type"] == "error" and m["v"] == 1 and m["error"]["message"]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_channel_problem_shows_its_message():
    """The Make page showed [object Object] when a channel section could not be drawn: the server sends {x_mm, message}."""
    src = (WEB / "cae" / "js" / "fix5.js").read_text(encoding="utf-8")
    body = src[src.index("  FIX.problem = s => {"):]
    body = body[:body.index("\n  };") + 5]
    js = "const FIX = {}, nf = (v, d) => v.toFixed(d);" + body + "console.log(JSON.stringify([FIX.problem({x_mm: 1, message: 'no channel floor'}), FIX.problem('Circuit 1: no roof')]))"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == ["No channel floor", "No roof"]


def test_a_limit_table_that_fails_is_reported_and_logged(monkeypatch, caplog):
    """The test plan dropped its red lines without a word when the table could not be built (issue #39)."""
    from types import SimpleNamespace
    from bsep_sim.engine import offdesign as od
    from bsep_sim.server import tier3
    plan = SimpleNamespace(notes=("a note",), spread={}, rows=lambda: [], to_html=lambda p: Path(p).write_text("<html></html>", encoding="utf-8"))
    hw = SimpleNamespace(name="demo", config=SimpleNamespace(operating=SimpleNamespace(p_amb=101325.0)))
    ctx = SimpleNamespace(own_progress=lambda: None, progress=lambda *a: None, check=lambda: None)
    monkeypatch.setattr(tier3, "_hardware", lambda cfg, p: hw)
    monkeypatch.setattr(tier3, "_setting", lambda *a: None)
    monkeypatch.setattr(od, "plan_fires", lambda *a, **k: plan)

    def broken(*a):
        raise KeyError("T_wg_max")

    monkeypatch.setattr(od, "_limit_defs", broken)
    r = tier3.plan(None, dict(fires=[{}]), ctx)
    assert r["real_limits"] == [] and "red-line limit table could not be built" in r["notes"][-1]
    assert "red-line limit table" in caplog.text


def test_cancel_of_one_run_leaves_the_others(client, monkeypatch):
    """Cancel on one page stopped the runs of every page. The others were never answered and waited for ever."""
    import asyncio

    async def run(kind, payload, *a):
        await asyncio.sleep(30 if payload["task"] == "long" else 0.3)
        return dict(name=payload["task"])
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json(dict(type="patch", v=1, preset="demo_3kN_40bar", options=dict(tier2=False)))
        ws.receive_json()
        monkeypatch.setattr(client.app.state.s.pool, "run", run)
        for t in ("long", "short"):
            ws.send_json(dict(type="run", v=1, task=t))
        ws.send_json(dict(type="cancel", task="long"))
        got = [ws.receive_json() for _ in range(2)]
    assert [(m["type"], m.get("what") or m.get("task")) for m in got] == [("cancelled", "long"), ("task", "short")], got
