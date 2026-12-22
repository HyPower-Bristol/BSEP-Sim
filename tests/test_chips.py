# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed / Solve / Range / Target / Limit on every input that offers them (issue #8).

The chip logic runs in node exactly as the app runs it (web/js/states.js, cae/js/chips.js); each set it produces goes through the
server's state solver and calculation, and the result has to move the way the chip says."""
import copy
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from bsep_sim.server import inputs, store, tier3  # noqa: E402
from bsep_sim.server.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STATES_JS = ROOT / "bsep_sim" / "web" / "js" / "states.js"
CHIPS_JS = ROOT / "bsep_sim" / "web" / "cae" / "js" / "chips.js"
INPUTS_JS = ROOT / "bsep_sim" / "web" / "cae" / "js" / "inputs.js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")

CORE = ("thrust", "d_t", "mdot", "pc", "of", "eps", "pe")


def offered():
    """The modes each core chip offers, read from the front end so a new mode cannot go untested."""
    block = re.search(r"const CORE_STATES = \{(.*?)\};", INPUTS_JS.read_text()).group(1)
    return {k: re.findall(r"'(\w+)'", v) for k, v in re.findall(r"(\w+): \[(.*?)\]", block)}


def node(script, *args):
    r = subprocess.run([NODE, "-e", script, *args], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


def repair(design, states, now, key, spec):
    ch, op = design["chamber"], design["operating"]
    cfg = dict(pc=op["pc"], of=op["of"], eps=ch["eps"], thrust=ch.get("thrust"), r_t=ch.get("r_t"))
    return node("const S = require(process.argv[1]); const a = JSON.parse(process.argv[2]);"
                "console.log(JSON.stringify(S.repair(a.cfg, a.states, k => a.now[k], a.key, a.spec)));",
                str(STATES_JS), json.dumps(dict(cfg=cfg, states=states, now=now, key=key, spec=spec)))


class Design:
    """The client's side of engine.setQ: the config and states held, and the live values the server returns."""

    def __init__(self, client):
        self.client = client
        self.cfg = inputs.normalise(store.get_preset("demo_3kN_40bar"))
        self.cfg.pop("cooling", None)           # the core set does not depend on the jacket, and the march is slow
        self.cfg.pop("losses", None)
        self.states = {}
        self.run()

    def run(self):
        r = self.client.post("/api/tier1", json=dict(config=self.cfg, states=self.states))
        assert r.status_code == 200, r.json()
        t1 = r.json()
        p, g = t1["perf"], t1["geometry"]
        self.now = dict(thrust=p["thrust"], d_t=g["d_t"], mdot=p["mdot"], pc=p["pc"], of=p["of"], eps=p["eps"], pe=p["pe"])
        return self.now

    def set(self, key, mode, value=None):
        spec = None if mode is None else dict(state=mode, **({} if value is None else dict(value=value)))
        out = repair(self.cfg, self.states, self.now, key, spec)
        self.states = out["states"]
        for path, v in out["patch"].items():
            inputs.set_path(self.cfg, path, v)
        return self.run()


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(workers=1, warm=False), base_url="http://127.0.0.1") as c:
        yield c


def close(a, b, rel=1e-4):
    return abs(a - b) <= rel * abs(b)


# the quantity that is given while `key` is solved, and so must move it when it changes
DRIVER = dict(pc=("thrust", 1.08), of=("mdot", 1.005), eps=("pe", 0.9), thrust=("d_t", 1.05), d_t=("thrust", 1.08), mdot=("thrust", 1.08), pe=("eps", 1.1))
STEP = dict(thrust=1.1, d_t=1.05, mdot=1.1, pc=1.1, of=1.1, eps=1.15, pe=0.9)


def test_every_core_chip_is_covered():
    assert set(offered()) == set(CORE)
    for modes in offered().values():
        assert set(modes) <= {"fixed", "solve", "target", "range"}


@pytest.mark.parametrize("key,mode", [(k, m) for k, ms in offered().items() for m in ms if m != "range"])
def test_core_chip(client, key, mode):
    d = Design(client)
    before = dict(d.now)
    if mode in ("fixed", "target"):
        want = before[key] * STEP[key]
        now = d.set(key, mode, want)
        assert close(now[key], want), (key, now[key], want)
        moved = [k for k in CORE if k != key and not close(now[k], before[k])]
        assert moved, "nothing else responded"
    else:
        same = d.set(key, "solve")
        assert close(same[key], before[key]), "choosing Solve alone must not move the design"
        driver, factor = DRIVER[key]
        now = d.set(driver, "fixed", d.now[driver] * factor)
        assert close(now[driver], before[driver] * factor)
        assert not close(now[key], before[key], 1e-3), (key, now[key], before[key])
        state = d.states.get(key, {}).get("state", "solve")
        assert state == "solve", d.states
    back = d.set(key, None)           # Fixed again, at the present value
    assert close(back[key], d.now[key])


@pytest.mark.parametrize("first", ["pc", "of", "eps"])
def test_core_chips_one_after_another(client, first):
    """Any chip after any other leaves a set the server can solve."""
    for second, modes in offered().items():
        for mode in modes:
            if mode == "range":
                continue
            d = Design(client)
            d.set(first, "solve")
            d.set(second, mode, d.now[second] if mode != "solve" else None)


def test_range_values_and_limit_check():
    out = node("const P = require(process.argv[1]); console.log(JSON.stringify([P.rangeValues(1, 2, 5), P.rangeValues(30, 33, 5, true),"
               "P.outside(1.0, 1.1, null), P.outside(1.2, 1.1, 1.3), P.outside(1.4, 1.1, 1.3), P.outside(1.1, 1.1, 1.3), P.outside(null, 1, 2)]));", str(CHIPS_JS))
    assert out == [[1, 1.25, 1.5, 1.75, 2], [30, 31, 32, 33], True, False, True, False, False]


RANGE_CASES = [
    (["operating.pc"], [3.0e6, 4.0e6, 5.0e6], "d_t"),
    (["operating.of"], [1.0, 1.2, 1.4], "isp_s"),
    (["chamber.eps"], [4.0, 6.0, 8.0], "isp_s"),
    (["cooling.0.n_channels"], [30, 40, 50], "jacket_dp_bar"),
    (["cooling.0.wall.chamber", "cooling.0.wall.throat", "cooling.0.wall.exit"], [0.8e-3, 1.0e-3, 1.2e-3], "T_wg_max_K"),
    (["operating.fuel"], ["IPA", "ETHANOL"], "isp_s"),
]


@pytest.mark.parametrize("paths,values,moves", RANGE_CASES, ids=[c[0][0] for c in RANGE_CASES])
def test_range_gives_a_result_per_value(paths, values, moves):
    cfg, errs = inputs.validate(store.get_preset("demo_3kN_40bar"))
    assert cfg is not None, errs
    cfg.cooling[0].n_stations = 40
    out = tier3.run_task("st_range", cfg, dict(paths=paths, values=values))
    assert [r["x"] for r in out["rows"]] == values
    assert not [r for r in out["rows"] if "error" in r], out["rows"]
    got = [r[moves] for r in out["rows"]]
    assert len({round(v, 6) for v in got}) == len(values), (moves, got)


def test_range_point_with_no_solution_is_reported_not_raised():
    cfg, _ = inputs.validate(store.get_preset("demo_3kN_40bar"))
    cfg.cooling[0].n_stations = 40
    out = tier3.run_task("st_range", cfg, dict(paths=["cooling.0.n_channels"], values=[40, 100000]))
    assert "error" not in out["rows"][0] and out["rows"][1]["error"]
    with pytest.raises(inputs.InputError):
        tier3.run_task("st_range", cfg, dict(paths=[], values=[1]))
    assert copy.deepcopy(cfg)
