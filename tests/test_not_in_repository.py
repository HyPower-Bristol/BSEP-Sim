# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks whose code is not in the public repository say so and are never shown as a result (#262)."""
import asyncio
import json
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.server import tier3
from bsep_sim.validation import handcalc as hc
from test_server import DEMO, call, d, server, websockets  # noqa: F401  (fixtures)

WEB = Path(tier3.__file__).resolve().parents[1] / "web"


@pytest.fixture
def gone(monkeypatch):
    """A copy without the three-fire solver."""
    monkeypatch.setattr(tier3, "THREE_FIRES_TOOL", "not/in/this/copy.py")


def test_the_three_fire_task_says_what_is_missing(gone, server, d):  # noqa: F811
    code, j = call(server, "POST", "/api/task/three_fires", dict(config=d, params=dict(case="asis")))
    assert code != 200 and j["error"]["code"] == "not_available"
    said = j["error"]["message"]
    assert "not part of this version" in said and "No module named" not in said
    with pytest.raises(tier3.NotAvailable):
        tier3.run_task("three_fires", io.load(DEMO), {})


def test_the_pages_are_told_before_anyone_presses_run(gone, server):  # noqa: F811
    async def first():
        async with websockets.connect(f"ws://127.0.0.1:{server}/ws", origin=f"http://127.0.0.1:{server}") as ws:
            return json.loads(await asyncio.wait_for(ws.recv(), 30))
    hello = asyncio.run(first())
    assert list(hello["unavailable"]) == ["three_fires"] and "not part of this version" in hello["unavailable"]["three_fires"]
    for f in ("js/p_design.js", "cae/js/st_structure.js", "cae/js/cases.js"):
        assert "noTask('three_fires')" in (WEB / f).read_text(encoding="utf-8"), f


def test_nothing_is_listed_when_the_tool_is_there(monkeypatch, tmp_path):
    (tmp_path / tier3.THREE_FIRES_TOOL).parent.mkdir(parents=True)
    (tmp_path / tier3.THREE_FIRES_TOOL).write_text("", encoding="utf-8")
    monkeypatch.setattr(tier3.prep, "ROOT", tmp_path)
    assert tier3.unavailable() == {}


@pytest.mark.needs_data
def test_handcalc_cfd_checks_what_it_can_and_names_the_rest(capsys):
    assert cli.main(["handcalc", str(DEMO), "--cfd"]) == 0
    out = capsys.readouterr().out
    assert "Manifold CFD" in out
    checks, left = hc.cfd_checks()
    assert len(checks) >= 10 and (hc._root() / hc.CFD_TOOL).is_file() == (not left)
    for x in left:
        assert f"NOT CHECKED: {x}" in out
    if left:
        assert [x.split(":")[0] for x in left] == list(hc.CFD_GROUPS)


def test_an_installed_copy_without_the_result_files_says_so(monkeypatch, tmp_path):
    monkeypatch.setattr(hc, "_root", lambda: tmp_path)
    checks, left = hc.cfd_checks()
    assert checks == [] and [x.split(":")[0] for x in left] == ["Manifold CFD", *hc.CFD_GROUPS]
    assert "Not checked.** Wall FE" in hc.render([], left)
