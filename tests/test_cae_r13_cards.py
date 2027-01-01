# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the cards of the second physics round show: a pass, a fail, a case outside the data, a wait, an error (bsep_sim/web/cae/js/r13_models.js). The card script runs
in node on the answers of the tasks behind it (tests/cae_cards.js), without a server and without a browser."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import injector_face as jf, uncooled as unc
from bsep_sim.server import cae_opts

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")
SINK = dict(concept="heat_sink", thickness=dict(chamber=0.03, throat=0.03, exit=0.03), burn=1.0, emissivity=0.8, T_limit=900.0)


class Ctx:
    def progress(self, *a):
        pass


def _cfg(**over):
    d = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_dump(mode="json")
    d.update(structures=None, transient=None, losses=None, **over)
    if d["cooling"]:
        d["cooling"][0]["n_stations"] = 40
    return EngineConfig.model_validate(d)


def _j(o):
    return json.loads(json.dumps(o, default=lambda v: v.tolist()))


def _show(cfg, tasks, steps, ids):
    job = dict(script="r13_models.js", cfg=cfg if isinstance(cfg, dict) else _j(cfg.model_dump(mode="json")), tasks=tasks, ids=ids, steps=steps)
    r = subprocess.run([NODE, str(ROOT / "tests/cae_cards.js")], input=json.dumps(job), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def _chips(html):
    return [(c, _text(t)) for c, t in re.findall(r'<span class="rg (\w+)"[^>]*>(.*?)</span>', html, re.S)]


def _boxes(html):
    return dict(re.findall(r'data-r13="(\w+)" inputmode="decimal" size="7" value="([^"]*)"', html))


# --- face plate -------------------------------------------------------------------------------------------------------
def _face(**kw):
    c = _cfg(injector_face=dict(dict(thickness=3e-3, gallery_height=3e-3), **kw))
    return c, _j(cae_opts.injector_face(c, {}, Ctx()))


def _plate(c, d):
    return _show(c, dict(fplate=d), [dict(card="fplate")], ["fplateBody"])["html"]["fplateBody"]


def test_a_plate_outside_the_data_is_not_within():
    """The review case: data from 7.2 to 8.3 bar, an engine at 40 bar and a plate of 1338 K, above the conductivity data of IN718."""
    c, d = _face(T_limit=1400.0)
    assert d["summary"]["face_high_T_max"] == pytest.approx(1338, abs=2)
    html = _plate(c, d)
    assert _chips(html) == [("idle", "Outside the data")] * 3
    t = _text(html)
    assert "7.2 to 8.3 bar" in t and "1273 K" in t and "Within" not in t
    assert any("NOT CHECKED" in f and "1400 K" in f for f in d["flags"])


@pytest.mark.parametrize("pc,of", [(7.5e5, 1.2), (7.5e5, 2.0), (40e5, 1.2)])
def test_a_plate_with_another_propellant_is_not_within(pc, of):
    """The review case: LOx/IPA at 7.5 bar and O/F 1.2 read "Within" for all three cases. The data are N2O4/MMH at O/F 1.65 to 2.23."""
    c0 = _cfg()
    c = c0.model_copy(update=dict(operating=c0.operating.model_copy(update=dict(pc=pc, of=of))))
    why = jf.beyond_the_flux_data(c)
    assert "N2O4/MMH" in why[0] and "LOx" in why[0] and len(why) == 1 + (not 1.65 <= of <= 2.23) + (pc > 9e5)
    assert jf.verdict(500.0, 600.0, 900.0, why)["status"] == "outside"


def test_the_review_case_on_the_card():
    d = _cfg(injector_face=dict(thickness=1.0e-3, material="CuCrZr_wrought_SAA", h_back=3.0e4, T_limit=600.0)).model_dump(mode="json")
    d["operating"].update(pc=7.5e5, of=1.2)
    d.update(cooling=None, structures=None, transient=None, losses=None, coating=None, deposit=None)
    from bsep_sim.engine.config import EngineConfig
    c = EngineConfig.model_validate(d)
    a = _j(cae_opts.injector_face(c, {}, Ctx()))
    assert a["summary"]["face_high_T_max"] < 600.0                                         # below the limit, and still no pass
    html = _plate(c, a)
    assert _chips(html) == [("idle", "Outside the data")] * 3 and "N2O4/MMH" in _text(html) and "1.65 to 2.23" in _text(html)


def test_a_plate_above_melting_fails():
    assert jf.verdict(1540.0, 1600.0, 1273.0, (), 1533.0)["status"] == "fail" and jf.verdict(1540.0, None, 1273.0, (), 1533.0)["status"] == "fail"
    c, d = _face(T_limit=2500.0, heat_flux=2.0e7)
    assert d["summary"]["face_given_T_max"] > 1533.0 and _chips(_plate(c, d))[0][0] == "fail" and any("melting" in f for f in d["flags"])


def test_a_plate_over_the_limit_fails_also_outside_the_data():
    c, d = _face(T_limit=1100.0)
    assert _chips(_plate(c, d)) == [("idle", "Outside the data"), ("fail", "Over, outside the data"), ("fail", "Over, outside the data")]


def test_a_given_flux_in_range_can_pass_and_fail(monkeypatch):
    c, d = _face(T_limit=900.0, heat_flux=1.0e6, material="CuCrZr_wrought_SAA", h_back=3.0e4, gallery_height=None)
    v = d["verdicts"]["given"]
    T = d["summary"]["face_given_T_max"]
    assert v == dict(status="pass", outside=[]), (T, v)
    assert _chips(_plate(c, d)) == [("pass", "Within")]
    c, d = _face(T_limit=T - 20.0, heat_flux=1.0e6, material="CuCrZr_wrought_SAA", h_back=3.0e4, gallery_height=None)
    assert _chips(_plate(c, d)) == [("fail", "Over")] and any("above the user limit" in f for f in d["flags"])


def test_a_plate_without_a_limit_says_so():
    c, d = _face()
    assert _chips(_plate(c, d)) == [("idle", "No limit, outside the data")] * 3


def test_verdict_of_every_reason():
    ok = dict(T=500.0, limit=600.0, k_max=900.0)
    assert jf.verdict(**ok) == dict(status="pass", outside=[])
    assert jf.verdict(500.0, None, 900.0)["status"] == "no limit" and jf.verdict(700.0, 600.0, 900.0)["status"] == "fail"
    assert jf.verdict(950.0, 1000.0, 900.0)["status"] == "outside" and jf.verdict(500.0, 600.0, 900.0, ["x"]) == dict(status="outside", outside=["x"])


@pytest.mark.parametrize("mat,own", [("GRCop84_wrought", 973.0), ("IN718_wrought_Haynes", 1255.0), ("Haynes282_wrought_twostepaged", None)])
def test_a_plate_above_the_limit_of_its_material_does_not_pass(mat, own):
    """The review case: GRCop-84 at 1101 K with a user limit of 1150 K and a given flux read "Within", and the library limit of the material is 973 K."""
    from bsep_sim.materials import liner as lm, registry
    use, end = registry.get(mat).T_wg_limit, lm.get(mat).T_range[1]
    assert own is None or use == own
    assert use < end                                                                       # the gap: the conductivity data go on above the limit
    lo, T = 1.0e5, 0.5 * (use + min(end, use + 200.0))
    kw = dict(material=mat, h_back=3.0e4, gallery_height=None, T_limit=T + 50.0)
    hi = 6.0e7
    for _ in range(40):                                                                    # the flux that puts the plate between the two
        q = 0.5 * (lo + hi)
        c, d = _face(heat_flux=q, **kw)
        lo, hi = (q, hi) if d["summary"]["face_given_T_max"] < T else (lo, q)
        if abs(d["summary"]["face_given_T_max"] - T) < 1.0:
            break
    v = d["verdicts"]["given"]
    assert v["status"] == "outside" and any("limit of the material" in w for w in v["outside"])
    html = _plate(c, d)
    assert _chips(html) == [("idle", "Outside the data")] and f"{use:.0f} K applies" in _text(html)
    assert any("NOT CHECKED" in f for f in d["flags"])


def test_gaseous_methane_behind_the_plate_does_not_boil():
    from bsep_sim.heat import regen
    cool = regen.CoolPropCoolant("Methane")
    ts = cool.t_sat(38e5)
    assert 175.0 < ts < 190.0
    d = io.load(ROOT / "tests/data/designs-before-alpha-2/example_2kN_30bar_lox_methane.yaml").model_dump(mode="json")
    d.update(structures=None, transient=None, losses=None, cooling=None, coating=None, deposit=None, injector_face=dict(thickness=3e-3, gallery_height=3e-3, T_limit=1000.0))
    for T, boils in ((111.0, True), (300.0, False)):
        d["operating"]["fuel_T"] = T
        r = _j(cae_opts.injector_face(EngineConfig.model_validate(d), {}, Ctx()))
        said = any("saturation" in f for f in r["flags"]) or any("saturation" in w for v in r["verdicts"].values() for w in v["outside"])
        assert said is boils, (T, r["flags"])


def test_the_plate_card_waits_reports_errors_and_is_off():
    c = _cfg(injector_face=dict(thickness=3e-3, gallery_height=3e-3))
    run = lambda cfg, tasks: _text(_show(cfg, tasks, [dict(card="fplate")], ["fplateBody"])["html"]["fplateBody"])          # noqa: E731
    assert "Calculating" in run(c, {}) and "too many passages" in run(c, dict(fplate=dict(error="too many passages"))) and run(_cfg(), {}).startswith("Off.")


# --- chamber without a jacket -----------------------------------------------------------------------------------------
IDS = ["uncForm", "uncBody", "unc-msg", "unc-x", "unc-t"]


def _press(cfg, steps=(), tasks=None):
    return _show(cfg, tasks or {}, [dict(card="uncooled"), *steps, dict(click="unc-run")], IDS)


def test_the_form_starts_from_the_design_and_gives_its_result():
    c = _cfg(uncooled=SINK, cooling=None)
    o = _press(c)
    assert _boxes(o["html"]["uncForm"]) == dict(wall="30", burn="1", emis="0.8", lim="900") and '<option value="heat_sink" selected>' in o["html"]["uncForm"]
    p = o["calls"][-1]["params"]
    d = _j(cae_opts.uncooled_chamber(c, p, Ctx()))
    want = analysis.analyze(unc.without_jacket(c)).summary["unc_T_max"]                  # bsep uncooled CONFIG
    assert d["summary"]["unc_T_max"] == pytest.approx(want, abs=0.01) and want == pytest.approx(1339, abs=3)
    html = _press(c, tasks=dict(uncooled=d))["html"]["uncBody"]
    t = _text(html)
    assert f"{want:.0f}" in t.replace(",", "") and "30 mm" in t and "emissivity 0.8" in t and "Limit reached after" in t


def test_an_emptied_box_is_not_filled_from_the_design():
    c = _cfg(uncooled=SINK, cooling=None)
    p = _press(c, [dict(input="emis", value=""), dict(input="lim", value="")])["calls"][-1]["params"]
    assert p["emissivity"] is None and p["T_limit"] is None
    a = _j(cae_opts.uncooled_chamber(c, p, Ctx()))
    b = analysis.analyze(unc.without_jacket(c.model_copy(update=dict(uncooled=c.uncooled.model_copy(update=dict(emissivity=None, T_limit=None)))))).summary
    assert a["used"]["emissivity"] is None and a["summary"]["unc_T_outer_max"] == pytest.approx(b["unc_T_outer_max"], abs=0.01)
    assert cae_opts.uncooled_chamber(c, {}, Ctx())["used"]["emissivity"] == 0.8          # a call that leaves the field out keeps the design's value


def test_another_design_fills_the_form_again_and_a_typed_value_stays():
    a, b = _j(_cfg(cooling=None, uncooled=SINK).model_dump(mode="json")), _j(_cfg(cooling=None, uncooled=dict(SINK, burn=2.0, T_limit=None)).model_dump(mode="json"))
    o = _show(a, {}, [dict(card="uncooled"), dict(input="burn", value="3"), dict(card="uncooled"), dict(click="unc-run")], IDS)
    assert o["calls"][-1]["params"]["burn"] == 3
    o = _show(a, {}, [dict(card="uncooled"), dict(cfg=b), dict(card="uncooled")], IDS)
    assert _boxes(o["html"]["uncForm"]) == dict(wall="30", burn="2", emis="0.8", lim="")
    o = _show(_cfg(), {}, [dict(card="uncooled")], IDS)
    assert _boxes(o["html"]["uncForm"]) == dict(wall="10", burn="5", emis="", lim="")


def test_the_cooling_page_opens_for_a_design_without_a_jacket():
    """The page still holds the first pass of the last design while the new one runs. The input rows read the jacket of the new one, which has none."""
    t1 = dict(circuits=[dict(sections=dict(n_channels=[60, 30]))])
    job = lambda cfg: subprocess.run([NODE, str(ROOT / "tests/cae_cards.js")], capture_output=True, text=True, encoding="utf-8",          # noqa: E731
                                     input=json.dumps(dict(script="r13_models.js", cfg=_j(cfg.model_dump(mode="json")), t1=t1)))
    r = job(_cfg(cooling=None, uncooled=SINK))
    assert r.returncode == 0, r.stderr[-400:]
    assert any("at the injector" in u for u in json.loads(job(_cfg()).stdout)["units"]["cooling"])


def test_a_wall_that_varies_is_taken_from_the_design():
    c = _cfg(cooling=None, uncooled=dict(SINK, thickness=dict(chamber=0.02, throat=0.03, exit=0.01)))
    o = _press(c)
    assert _boxes(o["html"]["uncForm"])["wall"] == "" and "20, 30, 10" in o["html"]["uncForm"]
    p = o["calls"][-1]["params"]
    assert "thickness_mm" not in p
    d = _j(cae_opts.uncooled_chamber(c, p, Ctx()))
    assert d["used"]["thickness_mm"] == pytest.approx([20.0, 30.0, 10.0])
    o = _press(_cfg(), [dict(input="wall", value="")])
    assert not o["calls"] and "thickness" in o["html"]["unc-msg"]


def test_the_verdict_of_the_wall_is_on_the_card():
    """The review case: 1558 K against a limit of 1600 K showed "Below the limit by 42 K"."""
    c = _cfg(cooling=None, uncooled=dict(SINK, T_limit=1600.0, emissivity=None))
    seen = {}
    for burn in (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 0.9, 1.2, 1.6, 2.2, 3.0, 4.0):
        d = _j(cae_opts.uncooled_chamber(c, dict(burn=burn, T_limit=1600.0), Ctx()))
        T = d["summary"]["unc_T_max"]
        kind = "melts" if T >= 1533 else "none" if T > 1255 else "pass"
        if kind not in seen:
            html = _press(c, tasks=dict(uncooled=d))["html"]["uncBody"]
            seen[kind] = (_chips(html), "Below the limit by" in _text(html))
    assert seen == dict(melts=([("fail", "Melts")], False), none=([("idle", "Not checked")], False), **{"pass": ([("pass", "Below the limit")], True)})


def test_radiation_needs_an_emissivity_and_the_card_shows_errors():
    o = _press(_cfg(), [dict(select="concept", value="radiation")])
    assert not o["calls"] and "emissivity" in o["html"]["unc-msg"]
    o = _press(_cfg(), tasks=dict(uncooled=dict(error="no balance")))
    assert "no balance" in _text(o["html"]["uncBody"])


# --- the other cards --------------------------------------------------------------------------------------------------
def test_sizing_checks_chips():
    row = lambda s, **k: dict(dict(check="Contraction", value=5.0, unit="-", low=2.0, high=6.0, status=s, source="", note=""), **k)          # noqa: E731
    o = _show(_cfg(), dict(rules=dict(rows=[row("inside"), row("above", value=9.0), row("below", value=1.0), row("no range held", low=None, high=None)])), [dict(card="rules")], ["rulesBody"])
    assert _chips(o["html"]["rulesBody"]) == [("pass", "Inside"), ("warn", "Above"), ("warn", "Below"), ("idle", "Not checked")]


def test_products_and_expansion_show_the_numbers_of_the_task():
    c = _cfg()
    d = _j(cae_opts.TASKS["gas_products"](c, {}, Ctx()) if "gas_products" in cae_opts.TASKS else _tier3("gas_products")(c, {}, Ctx()))
    o = _show(c, dict(gasprod=d), [dict(card="products"), dict(card="expand")], ["prodBody", "expandBody"])
    t, e = _text(o["html"]["prodBody"]), _text(o["html"]["expandBody"])
    assert "Chamber Throat Exit" in t and f"{max(d['species']['H2O']):.4f}" in t and f"{d['finite_area']['mach']:.3f}" in e and "not in the performance numbers" in e
    assert f"{d['freeze'][0]['isp_vac_s']:.1f}" in e


def _tier3(name):
    from bsep_sim.server import tier3
    return tier3.TASKS[name]


def test_soak_back_card():
    s = dict(boiled_fraction=0.25, boiled_g=4.3, dry_start_s=None, vapour_rate_max_g_s=12.0, T_closeout_max_K=600.0, T_metal_end_max_K=590.0)
    b = dict(summary=s, t=[0, 1], T_wc_max=[900, 700], T_closeout_max=[400, 600], liquid_fraction=[1, 0.75])
    ids = ["soakForm", "soakBody", "soak-msg", "soak-T", "soak-m"]
    d = dict(time=60, bounds=dict(fast=b, slow=b), flags=["SOAK-BACK: UNVALIDATED"])
    o = _show(_cfg(), dict(soak=d), [dict(card="soak"), dict(click="soak-run")], ids)
    t = _text(o["html"]["soakBody"])
    assert "25 %" in t and "not reached" in t and "UNVALIDATED" in t and o["calls"][-1]["params"] == dict(time=60) and len(o["charts"]) == 2
    o = _show(_cfg(), dict(soak=d), [dict(card="soak"), dict(input="soak", value="-1"), dict(click="soak-run")], ids)
    assert not o["calls"] and "3600" in o["html"]["soak-msg"]
