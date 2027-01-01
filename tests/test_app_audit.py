# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Passes the app gave without a check: a feed short of oxidiser (issue 275), limits that are never read (279) and the pressure parts after an edit (281)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

pytest.importorskip("fastapi")

from bsep_sim.engine.config import LIMIT_SIDES, check_limits  # noqa: E402
from bsep_sim.server import compute, inputs, store  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def cfg(patch=None, preset="demo_3kN_40bar"):
    c, errs = inputs.validate(inputs.apply_patch(inputs.normalise(yaml.safe_load(next(p for p in (ROOT / f"tests/data/designs-before-alpha-2/{preset}.yaml", ROOT / f"configs/{preset}.yaml") if p.is_file()).read_text(encoding="utf-8"))), patch or {}))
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
    loss = dict(K=0.5, bore=0.02, source="made-up")
    path = dict(inlet_fitting=loss, inlet_manifold=loss, turn_in=dict(K=0.5, source="made-up"), turn_out=dict(fitting="exit"), injector_manifold=loss)
    assert badge(cfg({"feed.path_fuel": path, "feed.path_ox": {k: loss for k in ("inlet_fitting", "injector_manifold")}}), "feed")[0] == "pass"
    assert badge(cfg(), "feed")[0] == "warn"                                                   # with blank losses it is not checked


def test_the_oxidiser_margin_is_a_limit_of_every_design():
    c = cfg({"feed.p_ox_delivery": 1e6})
    row = next(x for x in compute.tier2(c, dict(hand_checks=False))["limits"] if x["name"] == "ox_p_margin")
    assert row["ok"] is False and row["value"] < -3e6


@pytest.mark.parametrize("bad,says", [
    ({"T_wg_max": {"maximum": 300}}, "unknown key 'maximum'"), ({"print_height": {}}, "needs a maximum"), ({"print_height": {"max": None}}, "needs a maximum"), ({"T_wg_max": {"min": 300}}, "needs a maximum"),
    ({"T_wg": {"max": 900}}, "did you mean T_wg_max?"), ({"T_wg_max": 900}, "is no limit. Give the number"), ({"rib_min": {"unit": "m"}}, "needs a minimum"), ({"T_wg_max": {"max": "hot"}}, "is not a number"),
    ({"T_wg_max": {"max": float("nan")}}, "is not a number"), ({"wall": {"max": 1}}, "no such limit"), ({"l_star": {}}, "needs a minimum or a maximum")])
def test_a_limit_that_nothing_would_check_is_refused(bad, says):
    d = inputs.normalise(yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8")))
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
    for c in (bare, cfg({**none, "liner": "IN718"})):      # held to the tensile data of IN718, and under it. What is left open is the coolant side
        status, why, _ = badge(c, "cooling")
        assert status != "fail" and "Hot wall" not in why, why
    status, why, _ = badge(cfg({**none, "liner": "IN718", "deposit": None, "gas_side.scale": 1.2}), "cooling")
    assert status == "fail" and "1,255 K" in why, why
    status, why, _ = badge(cfg({**none, "liner": "AlSi10Mg_LPBF_asbuilt_0deg"}), "cooling")
    assert status == "warn" and "NOT CHECKED" in why and "melting" not in why


@needs_node
def test_the_pressure_parts_are_not_checked_until_their_check_has_run():
    js = f"""const P = require({json.dumps(str(JS / 'chips.js'))}), s = {{summary: {{min_sf_yield: 1.2}}}};
      console.log(JSON.stringify([P.pressureParts(s, null, []), P.pressureParts(s, {{assessed: true}}, []), P.pressureParts(s, {{assessed: false, why: 'no data'}}, []), P.pressureParts(null, null, []),
        P.pressureParts(s, null, [{{text: 'Pressure parts NOT CHECKED: x'}}])]));"""
    got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert got[0]["st"] == "warn" and "NOT CHECKED" in got[0]["text"] and got[1] is None and "no data" in got[2]["text"] and got[3:] == [None, None]


def heat_choices(c):
    js = f"const H = require({json.dumps(str(JS / 'r12_heat.js'))}); console.log(JSON.stringify(H.patchesOf(H.grab({c.model_dump_json()}))));"
    return {p["id"]: p for p in json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)}


@needs_node
def test_no_silica_layer_is_the_same_engine_without_the_layer():
    """Issue 293: the choice also set the scale and a measured-nozzle table, so the demo engine passed at 1,152 K. Without the layer alone it fails at 1,373 K."""
    from bsep_sim.engine import offdesign as od
    c = inputs.validate(inputs.normalise(yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))))[0]
    p = heat_choices(c)["nosilica"]["patch"]
    assert p == dict(scale=c.gas_side.scale, table=c.gas_side.ratio_table, model=c.gas_side.model, deposit=None)
    d = inputs.apply_patch(json.loads(c.model_dump_json()), {"gas_side.scale": p["scale"], "gas_side.ratio_table": p["table"], "gas_side.model": p["model"], "deposit": p["deposit"]})
    app = compute.tier2(inputs.validate(d)[0], dict(hand_checks=False))["summary"]["T_wg_max"]
    fire = od.predict_fire(od.load_hardware(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"), od.FireSetting(pc=40e5, of=1.2, eta_cstar=0.93, pdms=False))
    assert app == pytest.approx(fire.thermal["T_wg_max"], abs=1.0) and app > 1255


@needs_node
def test_the_measured_nozzle_choice_says_what_it_is_and_a_bare_design_has_no_layer_to_drop():
    c = inputs.validate(inputs.normalise(yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))))[0]
    ch = heat_choices(c)
    assert ch["jpl"]["lab"] == "Measured nozzle, no silica layer" and "jpl" in ch["jpl"]["patch"]["table"] and ch["jpl"]["patch"]["deposit"] is None
    assert "nosilica" not in heat_choices(cfg({"deposit": None})) and "nosilica" not in heat_choices(cfg({"deposit.thickness": 0}))
    own = heat_choices(cfg({"gas_side.scale": 0.9, "gas_side.model": "integral"}))["nosilica"]["patch"]
    assert (own["scale"], own["model"]) == (0.9, "integral")


def test_a_silica_layer_of_zero_is_no_layer():
    c = cfg({"deposit.thickness": 0})
    assert c.deposit is None
    bare = cfg({"deposit": None})
    assert compute.tier2(c, dict(hand_checks=False))["summary"]["T_wg_max"] == compute.tier2(bare, dict(hand_checks=False))["summary"]["T_wg_max"]
    src = (ROOT / "bsep_sim/web/js/engine.js").read_text(encoding="utf-8")
    assert "ch.deposit = null" in src


def test_every_registry_status_has_a_label_and_a_colour():
    """A row that reads FAILED was shown as neutral information."""
    from bsep_sim.validation import registry
    for f in ("cae/js/results.js", "js/p_trust.js"):
        table = re.search(r"const VSTAT = \{.*\};", (ROOT / "bsep_sim/web" / f).read_text(encoding="utf-8"))[0]
        assert [s for s in registry.STATUSES if f"{s}: [" not in table and f"'{s}': [" not in table] == [], f
        kind, words = re.search(r"FAILED: \['(\w+)', '([^']+)'\]", table).groups()
        assert kind in ("failed", "err") and words.startswith("Failed")


def short_transient(burn=1.0, **patch):
    """The demo engine with a coarse march and a short burn: enough for the windows of the two cases."""
    c = cfg({"transient": dict(profile="ramp", burn=burn, n_stations=15, t_after=1.0), **patch})
    c.cooling[0].n_stations = 20
    return c


class Ctx:
    def check(self):
        pass

    def progress(self, *a):
        pass

    own_progress = progress


@pytest.fixture(scope="module")
def cases():
    from bsep_sim.server import tier3
    return tier3.transient(short_transient(), {}, Ctx())


def case_says(name, window, limit=1255.0, check=None):
    js = f"const P = require({json.dumps(str(JS / 'cases.js'))}); console.log(JSON.stringify(P.reasons({json.dumps(name)}, {json.dumps(window)}, {json.dumps(limit)}, '', {{T: v => Math.round(v) + ' K', x: v => v.toFixed(1) + ' mm'}}, {json.dumps(check)})));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


@needs_node
def test_a_shutdown_that_boils_does_not_pass(cases):
    """Issue 296: the Shutdown case read Pass, the margin of the steady wall, while the coolant boiled."""
    down, up = cases["cases"]["shutdown"], cases["cases"]["startup"]
    assert down["boil_t"] == pytest.approx(cases["summary"]["bulk_boiling_t_s"]) and down["boil_x_mm"] is not None and down["superheat_s"] > 0
    said = case_says("Shutdown", down)
    assert said[0]["st"] == "fail" and f"boils from {down['boil_t']:.2f} s" in said[0]["text"] and "x = " in said[0]["text"]
    assert up["boil_t"] is None and all(r["st"] != "fail" for r in case_says("Start-up", up))      # the start does not boil
    assert up["T_wg_max"] <= max(cases["T_wg_max"]) + 15 and down["T_wg_max_t"] >= up["T_wg_max_t"]


@needs_node
def test_what_a_case_says_without_boiling_and_without_a_result():
    calm = dict(boil_t=None, boil_x_mm=None, superheat_s=0.0, T_wg_max=1100.0)
    assert case_says("Shutdown", calm) == []
    assert case_says("Shutdown", dict(calm, superheat_s=0.4)) == []      # the time above boiling is in the summary table, it is no verdict
    assert "hot wall 1300 K > 1255 K" in case_says("Start-up", dict(calm, T_wg_max=1300.0))[0]["text"]
    assert "NOT CHECKED" in case_says("Shutdown", None)[0]["text"]
    chips = (JS / "chips.js").read_text(encoding="utf-8")
    assert "C.cases.peak()" in chips and "C.cases.reasons()" in chips      # the limit card and the stage follow the case


@needs_node
def test_a_case_takes_the_boiling_verdict_and_words_of_the_server():
    """boiling_check of a transient (issue 301): one verdict, made on the server. The page does not work out a second one from the window."""
    window = dict(boil_t=5.1, boil_x_mm=-120.8, superheat_s=6.0, T_wg_max=1100.0)
    fail = dict(status="FAIL", before_cutoff="PASS", after_cutoff="FAIL", text="The coolant boils from t = 5.10 s, 0.08 s after cut-off, at x = -121 mm")
    assert case_says("Shutdown", window, check=fail) == [dict(st="fail", text="Shutdown: " + fail["text"])]
    assert case_says("Start-up", window, check=fail) == []                                     # it boils after cut-off only
    early = dict(fail, before_cutoff="FAIL")
    assert [r["st"] for name in ("Start-up", "Shutdown") for r in case_says(name, window, check=early)] == ["fail", "fail"]
    left = dict(status="NOT CHECKED", before_cutoff="PASS", after_cutoff="NOT CHECKED", text="The run ends 6.0 s after cut-off while the coolant still heats")
    assert case_says("Shutdown", dict(window, boil_t=None), check=left) == [dict(st="warn", text="Shutdown NOT CHECKED: " + left["text"])]
    assert case_says("Shutdown", window, check=dict(status="PASS", before_cutoff="PASS", text="No boiling")) == []


def test_the_reason_of_a_wall_screen_that_could_not_run_is_the_failure():
    """For a liner with registry data the first STRUCTURES flag only says where the material properties come from."""
    from bsep_sim.server.cae_studies import _screen_reason
    source = "STRUCTURES: material properties from the registry entry for liner CuCrZr (structures.tensile/modulus/expansion_condition are IN718 tables and are not used)"
    failed = "STRUCTURES: no allowable data (station x = -3.1 mm: 1290 K is outside the tabulated range); design outside the material tables"
    missing = "STRUCTURES: no data for modulus for liner X: structures not assessed (the thermal result does not need them)"
    assert "1290 K is outside" in _screen_reason([source, failed]) and "registry entry" not in _screen_reason([source, failed])
    assert "no data for modulus" in _screen_reason([missing])
    assert _screen_reason([source]) == "The wall screen did not run: the wall is outside the material tables."


def _report_in_a_daemon(q):
    from bsep_sim.report import build
    try:
        d = build(short_transient(injector=None, losses=None), band=False, transient=True)
        q.put((d.transient_note, None if d.run is None else d.run.summary["bulk_boiling_t_s"]))
    except Exception as e:      # noqa: BLE001 - the parent reads it
        q.put((f"{type(e).__name__}: {e}", None))


def test_the_report_with_start_up_and_shutdown_is_built_in_a_daemon_worker(cases):
    """Issue 297: "daemonic processes are not allowed to have children". The app builds the report in a daemon worker."""
    import multiprocessing as mp
    ctx = mp.get_context("spawn")
    q = ctx.Queue()
    p = ctx.Process(target=_report_in_a_daemon, args=(q,), daemon=True)
    p.start()
    try:
        note, boil = q.get(timeout=240)
    finally:
        p.terminate()
    assert boil is not None, note
    assert boil == pytest.approx(cases["summary"]["bulk_boiling_t_s"], abs=0.02)      # the same run as the app's own case


def test_a_report_without_the_transient_says_so_and_keeps_a_fuller_one(tmp_path):
    from types import SimpleNamespace

    from bsep_sim.engine import analysis
    from bsep_sim.report import document
    from bsep_sim.report.collect import LEFT_OUT, ReportData
    c = short_transient()
    d = ReportData(c, analysis.analyze(c), transient_note=LEFT_OUT)
    row = next(r for r in document.checks(d) if r[0] == "Transient: coolant bulk boiling")
    assert row[3] == "NOT RUN" and "not calculated" in row[2]
    (tmp_path / "figures").mkdir()
    assert document.fuller(tmp_path, d) == []
    (tmp_path / "figures" / "transient.svg").write_text("<svg/>", encoding="utf-8")
    assert document.fuller(tmp_path, d) == ["start-up and shutdown"] and document.fuller(tmp_path, SimpleNamespace(run=object(), band=None)) == []


@needs_node
def test_every_script_of_the_app_parses():
    for f in sorted(JS.glob("*.js")):
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, f"{f.name}: {r.stderr[:400]}"
