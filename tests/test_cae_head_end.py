# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Card of the wall near the injector in the app (bsep_sim/web/cae/js/r14_headend.js) with the answers of the task behind it, without a browser."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bsep_sim.server import cae_opts
from test_heat_head_end import _cfg

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node not installed")


class Ctx:
    def progress(self, *a):
        pass


def _show(cfg, tasks, **kw):
    job = dict(script="r14_headend.js", cfg=json.loads(cfg.model_dump_json()), tasks=tasks, ids=["headendBody", "headend-x"], steps=[dict(card="headend")], **kw)
    r = subprocess.run([NODE, str(ROOT / "tests/cae_cards.js")], input=json.dumps(job), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


@pytest.fixture(scope="module")
def answer():
    c = _cfg()
    return c, json.loads(json.dumps(cae_opts.opts_results(c, {}, Ctx())))


def test_the_task_carries_the_numbers(answer):
    _, d = answer
    h = d["head"]
    assert len(h["x_mm"]) == len(h["q_march"]) == len(h["triplet"][1]) == len(h["platelet"][2]) > 3 and h["x_over_d"][0] == 0
    assert [f for f in d["flags"] if f.lower().startswith("wall near injector")]


@needs_node
def test_the_card_shows_the_flux_and_the_flag(answer):
    cfg, d = answer
    o = _show(cfg, dict(headend=d))
    s, t = d["summary"], _text(o["html"]["headendBody"])
    for k in ("head_q_march", "head_triplet_q_low", "head_triplet_q_mid", "head_triplet_q_high", "head_platelet_q_low", "head_platelet_q_mid", "head_platelet_q_high", "head_gox_q_low", "head_gox_q_mid", "head_gox_q_high", "head_worst_q"):
        assert f"{s[k] / 1e6:.2f}" in t, k
    assert f"{100 * s['head_platelet_Q_change_mid']:.1f} %".replace("-", "−") in t and f"{s['head_x_over_d_end']:.2f} chamber diameters" in t and "UNVALIDATED" in t and "Not checked" not in t
    assert [c["name"] for c in o["calls"]] == ["opts_results"] and [x["n"] for x in o["charts"][0]["series"]] == ["March", "Triplet", "Platelet", "Gaseous oxygen, highest"] and f"{s['head_worst_over_march']:.2f} times the march" in t
    assert o["charts"][0]["series"][0]["y"] == pytest.approx([v / 1e6 for v in d["head"]["q_march"]])


@needs_node
def test_the_card_says_not_checked_and_off():
    far = _cfg(dict(x_from=-0.02))
    d = json.loads(json.dumps(cae_opts.opts_results(far, {}, Ctx())))
    t = _text(_show(far, dict(headend=d))["html"]["headendBody"])
    assert "head" not in d and "Not checked" in t and "fewer than two stations" in t and "MW/m²" not in t
    t = _text(_show(_cfg(cooling=None), {})["html"]["headendBody"])
    assert "Not checked" in t and "needs a cooling circuit" in t
    o = _show(_cfg(screens=None), {})
    assert "Off." in o["html"]["headendBody"] and not o["calls"]
    assert "went wrong" in _text(_show(_cfg(), dict(headend=dict(error="went wrong")))["html"]["headendBody"])


@needs_node
def test_the_switch_and_the_place_on_the_page():
    o = _show(_cfg(screens=None), {})
    assert "Wall near the injector" in o["rows"]["cooling"]
    job = dict(script="r14_headend.js", cfg=dict(screens=dict(axial_conduction=True)), tasks={}, ids=[], steps=[{"select": "head_end", "value": "on", "set": dict(r14="head_end")}, dict(stage="cooling")])
    r = subprocess.run([NODE, str(ROOT / "tests/cae_cards.js")], input=json.dumps(job), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-600:]
    o = json.loads(r.stdout)
    assert o["edits"] == [["screens", dict(axial_conduction=True, ipa_decomposition=False, head_end=True)]]
    assert 'id="headendBody"' in o["stage"] and o["stage"].index('id="headendBody"') < o["stage"].index('class="side"')
