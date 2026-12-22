# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Passes the app gave without a check: a feed short of oxidiser (issue 275), limits that are never read (279) and the pressure parts after an edit (281)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from bsep_sim.engine.config import LIMIT_SIDES, check_limits  # noqa: E402
from bsep_sim.server import compute, inputs, store  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def cfg(patch=None, preset="demo_3kN_40bar"):
    c, errs = inputs.validate(inputs.apply_patch(inputs.normalise(store.get_preset(preset)), patch or {}))
    assert c is not None, errs
    for k in c.cooling or []:
        k.n_stations = 40
    return c


def badge(c, stage, **more):
    """The status and the reasons the app shows for a stage, from the server's results."""
    m = dict(cfg=json.loads(c.model_dump_json()), t1=json.loads(json.dumps(compute.clean(compute.tier1(c)))), t2=json.loads(json.dumps(compute.clean(compute.tier2(c, dict(hand_checks=False))))), **more)
    js = f"""const F = require({json.dumps(str(JS / 'fix5.js'))}), S = require({json.dumps(str(JS / 'state.js'))}), m = JSON.parse(require('fs').readFileSync(0));
      m.valid = {{ok: true}}; m.reasons = F.reasons(m); const s = S.computeState(m).stages[{json.dumps(stage)}]; console.log(JSON.stringify([s.base, s.why, s.reasons.map(r => r.text)]));"""
    r = subprocess.run(["node", "-e", js], input=json.dumps(m), capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


@needs_node
@pytest.mark.parametrize("patch,says", [({"feed.p_ox_delivery": 1e6}, "Spare oxidiser pressure -"), ({"feed.mdot_ox_max": 0.1}, "Oxidiser flow 0.722 kg/s > 0.100 kg/s"), ({"feed.mdot_fuel_max": 0.1}, "Fuel flow 0.602 kg/s > 0.100 kg/s")])
def test_feed_fails_when_either_propellant_is_short(patch, says):
    status, why, reasons = badge(cfg(patch), "feed")
    assert status == "fail" and any(says in r for r in reasons) and says in why


@needs_node
def test_feed_passes_with_enough_of_both():
    assert badge(cfg(), "feed")[0] == "pass"


def test_the_oxidiser_margin_is_a_limit_of_every_design():
    c = cfg({"feed.p_ox_delivery": 1e6})
    row = next(x for x in compute.tier2(c, dict(hand_checks=False))["limits"] if x["name"] == "ox_p_margin")
    assert row["ok"] is False and row["value"] < -3e6


@pytest.mark.parametrize("bad,says", [
    ({"T_wg_max": {"maximum": 300}}, "maximum is not read"), ({"T_wg_max": {}}, "needs a maximum"), ({"T_wg_max": {"max": None}}, "needs a maximum"), ({"T_wg_max": {"min": 300}}, "needs a maximum"),
    ({"T_wg": {"max": 900}}, "did you mean T_wg_max?"), ({"T_wg_max": 900}, "write it as"), ({"rib_min": {"unit": "m"}}, "needs a minimum"), ({"T_wg_max": {"max": "900"}}, "expected a number"),
    ({"T_wg_max": {"max": float("nan")}}, "expected a number"), ({"wall": {"max": 1}}, "no such limit"), ({"l_star": {}}, "needs a minimum or a maximum")])
def test_a_limit_that_nothing_would_check_is_refused(bad, says):
    d = inputs.normalise(store.get_preset("demo_3kN_40bar"))
    d["limits"] = bad
    c, errs = inputs.validate(d)
    assert c is None and says in errs[0]["message"], errs
    with pytest.raises(inputs.InputError):
        compute.merged_limits(bad, cfg())


def test_good_limits_and_every_shipped_design_load():
    assert check_limits(None) is None and check_limits({"T_wg_max": None, "rib_min": {"min": 8e-4}, "l_star": {"max": 2.0}})
    assert set(compute.LPBF_IN718_LIMITS) | set(compute.BASE_LIMITS) <= set(LIMIT_SIDES)
    for p in store.list_presets() if hasattr(store, "list_presets") else []:
        inputs.validate(inputs.normalise(store.get_preset(p if isinstance(p, str) else p["name"])))
    assert compute.evaluate_limits(dict(a=1.0), dict(a=dict(unit="K"))) == []      # no number, no row that reads as passed


def test_the_datasheet_says_when_nothing_was_checked():
    from bsep_sim.report import datasheet
    assert datasheet._lim(1.0) == ("none held", "NOT CHECKED")


@needs_node
def test_make_and_cooling_say_not_checked_without_a_limit():
    bare = cfg({"limits": None, "limits_profile": None})
    status, why, _ = badge(bare, "make")
    assert status == "warn" and "NOT CHECKED" in why
    assert badge(cfg({"limits": {"rib_min": {"min": 1e-4}}}), "make")[0] == "pass"
    none = {"limits": None, "limits_profile": None}
    status, why, _ = badge(bare, "cooling")
    assert status == "warn" and "NOT CHECKED" in why and "melting" in why      # no strength limit is held for the Haynes plate
    assert badge(cfg({**none, "liner": "IN718"}), "cooling")[0] == "pass"      # held to the tensile data of IN718, and under it
    status, why, _ = badge(cfg({**none, "liner": "IN718", "deposit": None, "gas_side.scale": 1.2}), "cooling")
    assert status == "fail" and "1,255 K" in why and "tensile data" in why, why
    status, why, _ = badge(cfg({**none, "liner": "AlSi10Mg_LPBF_asbuilt_0deg"}), "cooling")
    assert status == "warn" and "NOT CHECKED" in why and "melting" not in why


@needs_node
def test_the_pressure_parts_are_not_checked_until_their_check_has_run():
    js = f"""const P = require({json.dumps(str(JS / 'chips.js'))}), s = {{summary: {{min_sf_yield: 1.2}}}};
      console.log(JSON.stringify([P.pressureParts(s, null, []), P.pressureParts(s, {{assessed: true}}, []), P.pressureParts(s, {{assessed: false, why: 'no data'}}, []), P.pressureParts(null, null, []),
        P.pressureParts(s, null, [{{text: 'Pressure parts NOT CHECKED: x'}}])]));"""
    got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert got[0]["st"] == "warn" and "NOT CHECKED" in got[0]["text"] and got[1] is None and "no data" in got[2]["text"] and got[3:] == [None, None]
