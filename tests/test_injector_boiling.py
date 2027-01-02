# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Boiling at the injector for every propellant and element type (bsep_sim/injector/boiling.py, docs/models/injector-n2o.md#boiling)."""
import math
import re
from pathlib import Path

import CoolProp.CoolProp as CP
import pytest
import yaml

from bsep_sim.engine import analysis, hardware as H, offdesign as od
from bsep_sim.engine.config import EngineConfig
from bsep_sim.injector import boiling as B, design, n2o as I
from bsep_sim.injector.plain_orifice import size_orifice
from bsep_sim.props import n2o
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
T = 293.15
CD = dict(cd_ox=0.75, cd_fuel=0.75)
HOLES = dict(orifice_injector=dict(n_holes_ox=24, n_holes_fuel=24, cd_ox=0.7, cd_fuel=0.7), injector=None)
FACE = dict(injector=dict(type="showerhead", n_elements=6, element=CD), orifice_injector=None)


def engine(name, change=None, cooled=False, **operating):
    d = yaml.safe_load(design_path(name).read_text(encoding="utf-8"))
    for k in ("structures", "transient", "losses") + (() if cooled else ("cooling",)):
        d.pop(k, None)
    d["operating"].update(operating)
    d.update(change or {})
    return analysis.analyze(EngineConfig.model_validate(d))


@pytest.mark.parametrize("ratio", [1.1, 1.0, 0.8])
def test_n2o_at_and_below_its_vapour_pressure(ratio):
    pv = CP.PropsSI("P", "T", T, "Q", 0, "NitrousOxide")
    p1, p2 = ratio * pv, 20e5
    up = n2o.liquid(T, p1)
    if ratio >= 1.0:
        assert not up.boiled and up.T == T and I.flux("nhne", T, p1, p2) == I.flux("nhne", T, p1, p2, boil=True) and I.all_models(T, p1, p2)["note"] is None
        assert I.size(0.5, T, p1, p2, 0.66, 10)["note"] is None
        return
    for call in (lambda: I.flux("spi", T, p1, p2), lambda: I.size(0.5, T, p1, p2, 0.66, 10)):
        with pytest.raises(ValueError, match=rf"vapour pressure of {pv / 1e5:.1f} bar"):
            call()
    h = lambda q, **k: CP.PropsSI("H", *[x for kv in k.items() for x in kv], "Q", q, "NitrousOxide")               # noqa: E731
    x = (h(0, T=T) - h(0, P=p1)) / (h(1, P=p1) - h(0, P=p1))                                                       # by hand: constant enthalpy
    assert up.boiled and up.vapour == pytest.approx(x, rel=1e-6) and 0.1 < x < 0.15 and up.T == pytest.approx(CP.PropsSI("T", "P", p1, "Q", 0, "NitrousOxide"))
    vl, vv = (1 / CP.PropsSI("D", "P", p1, "Q", q, "NitrousOxide") for q in (0, 1))
    assert up.vapour_volume == pytest.approx(x * vv / (x * vv + (1 - x) * vl), rel=1e-6)
    s = I.size(0.5, T, p1, p2, 0.66, 10, boil=True)
    assert s["note"].startswith("NOT CHECKED") and "boiled before it gets there" in s["note"] and s["G"] == I.flux("nhne", T, p1, p2, boil=True)
    from bsep_sim.validation.handcalc import hem_flux_hand
    assert hem_flux_hand(T, p1, p2) == pytest.approx(I.g_hem(T, p1, p2), rel=0.005)


def test_the_four_states():
    pc, p = 30e5, 36e5
    assert (B.check("LOX", 90.17, p, pc)["state"], B.check("LOX", 90.17, p, pc)["ok"]) == (B.LIQUID, True)
    a = B.check("LOX", 142.0, p, pc)                                      # oxygen at 142 K: 30.9 bar (NIST)
    assert a["state"] == B.HOLES and a["ok"] is None and a["p_vap"] == pytest.approx(31e5, rel=0.03) and a["text"].startswith("NOT CHECKED") and "above the 30.0 bar of the chamber" in a["text"]
    assert B.check("LOX", 150.0, p, pc)["state"] == B.BEFORE and "pure vapour" in B.check("LOX", 150.0, p, pc, as_gas=True)["text"]
    g = B.check("METHANE", 300.0, p, pc)
    assert g["state"] == B.GAS and g["ok"] is True and "critical temperature of 191 K" in g["text"]
    for fluid, T_, bar in (("ETHANOL", 351.4, 1.013), ("IPA", 355.4, 1.013), ("WATER", 373.12, 1.013)):          # normal boiling points
        assert B.vapour_pressure(fluid, T_)[0] == pytest.approx(bar * 1e5, rel=0.03), fluid
    n = B.check("N2O", 270.0, 40e5, 25e5, two_phase=True)
    assert n["state"] == B.HOLES and n["ok"] is True and "two-phase flow model covers" in n["text"] and B.check("N2O", 270.0, 40e5, 25e5)["ok"] is None
    assert B.check("N2O", 288.15, p, pc, two_phase=True)["ok"] is None and B.check("NOSUCHFLUID", 300.0, p, pc)["ok"] is None
    pv = n2o.psat(280.0)
    assert B.check("N2O", 280.0, pv, 0.7 * pv, two_phase=True)["state"] == B.HOLES


@pytest.mark.parametrize("inj", [HOLES, FACE], ids=["orifice", "showerhead"])
@pytest.mark.parametrize("name,ops,ox,fuel", [
    ("demo_3kN_40bar", {}, B.LIQUID, B.LIQUID), ("demo_3kN_40bar", dict(ox_T=290.0), B.GAS, B.LIQUID), ("demo_3kN_40bar", dict(ox_T=151.0), B.HOLES, B.LIQUID),
    ("demo_3kN_40bar", dict(pc=20e5, ox_T=150.0), B.BEFORE, B.LIQUID), ("example_2kN_30bar_n2o_ipa", {}, B.BEFORE, B.LIQUID), ("example_2kN_30bar_lox_methane", {}, B.LIQUID, B.GAS)])
def test_every_injector_result_says_it(inj, name, ops, ox, fuel):
    if inj is FACE and name.endswith("n2o_ipa"):
        inj = dict(FACE, injector=dict(FACE["injector"], element=dict(CD, n2o_model="nhne")))
    out = design.size(engine(name, inj, **ops))
    b = out["boiling"]
    assert (b["ox"]["state"], b["fuel"]["state"]) == (ox, fuel)
    bad = [x for x in b.values() if x["ok"] is None]
    assert out["verdict"] == ("not checked" if bad else "ok") and bool(bad) is (ox in (B.HOLES, B.BEFORE)) and all(x["text"] in out["flags"] for x in bad)
    assert all(f in out["flags"] for f in [b["ox"]["text"]] if ox != B.LIQUID)


def test_a_gas_oxidiser_is_no_bare_error():
    with pytest.raises(ValueError, match="needs a liquid.*critical temperature of 155 K.*orifice_injector"):
        design.size(engine("demo_3kN_40bar", ox_T=290.0))                 # swirl elements
    out = design.size(engine("demo_3kN_40bar", HOLES, ox_T=290.0))
    e = out["elements"][0]
    p1, p2, k = 48e5, 40e5, 1.4                                           # by hand, ideal gas
    rho = p1 / (8.314462 / 31.998e-3 * 290.0)
    G = math.sqrt(2 * k / (k - 1) * p1 * rho * ((p2 / p1) ** (2 / k) - (p2 / p1) ** ((k + 1) / k)))
    assert e["G_kg_m2s"] == pytest.approx(G, rel=0.04) and e["rho"] == pytest.approx(rho, rel=0.06) and "gas" in e["circuit"]
    from bsep_sim.validation import handcalc as hc
    for res in (engine("demo_3kN_40bar", HOLES, ox_T=290.0), engine("example_2kN_30bar_lox_methane", HOLES, cooled=True), engine("example_2kN_30bar_n2o_ipa")):
        assert {c.status for c in hc._orifice(res)} == {"lines up"}


def test_hot_methane_is_sized_as_a_gas():
    out = design.size(engine("example_2kN_30bar_lox_methane", cooled=True))
    f = out["elements"][1]
    assert out["boiling"]["fuel"]["state"] == B.GAS and f["rho"] < 30 and f["G_kg_m2s"] < math.sqrt(2 * f["rho"] * out["fluids"]["dp_fuel"])


def test_the_orifice_calculator():
    o = size_orifice(20e5, 10e5, fluid="LOX", T=130.0, mdot=0.1, cd=0.7)                       # boils in the hole: 17.5 bar
    assert any(f.startswith("NOT CHECKED: the downstream pressure") for f in o["flags"])
    o = size_orifice(15e5, 10e5, fluid="LOX", T=130.0, mdot=0.1, cd=0.7)
    assert any(f.startswith("NOT CHECKED: the vapour pressure of LOX") for f in o["flags"])
    assert any(f.startswith("NOT CHECKED: N2O at") for f in size_orifice(36e5, 30e5, fluid="N2O", T=288.15, mdot=0.1, cd=0.66)["flags"])
    with pytest.raises(ValueError, match="vapour pressure is 30.00 bar"):
        size_orifice(20e5, 10e5, rho=800.0, p_vap=30e5, mdot=0.1, cd=0.7)
    assert any("NOT CHECKED: no vapour pressure" in f for f in size_orifice(20e5, 10e5, rho=800.0, mdot=0.1, cd=0.7)["flags"])


def test_fixed_hardware_never_uses_vapour_for_liquid_n2o():
    rho = H.density("N2O", 288.15, 36e5)
    assert rho == pytest.approx(CP.PropsSI("D", "P", 36e5, "Q", 0, "NitrousOxide")) and rho > 800
    res = engine("example_2kN_30bar_n2o_ipa", cooled=True)
    hw = H.freeze(res.config)
    assert hw.design.rho_ox_inj == pytest.approx(rho, rel=1e-9)


def by_hand(T, p1, p2, n=4000):
    """NHNE mass flux from the saturation tables alone: Waxman 2013 Eqs 3, 4, 8 and 9, the largest of n outlet pressures."""
    f = "NitrousOxide"
    sat = lambda out, q, p: CP.PropsSI(out, "P", p, "Q", q, f)                                          # noqa: E731
    if CP.PropsSI("P", "T", T, "Q", 0, f) > p1:                                                          # the liquid left after boiling down to p1
        h1, s1, r1, pv = sat("H", 0, p1), sat("S", 0, p1), sat("D", 0, p1), p1
    else:
        (h1, s1, r1), pv = (CP.PropsSI(k, "T", T, "P", p1, f) for k in "HSD"), CP.PropsSI("P", "T", T, "Q", 0, f)
    best = 0.0
    for i in range(n):
        p = p2 + (min(p1, pv) - p2) * i / n
        x = (s1 - sat("S", 0, p)) / (sat("S", 1, p) - sat("S", 0, p))
        h = sat("H", 0, p) + x * (sat("H", 1, p) - sat("H", 0, p))
        r = 1 / (x / sat("D", 1, p) + (1 - x) / sat("D", 0, p))
        best = max(best, r * math.sqrt(max(0.0, 2 * (h1 - h))))
    k = math.sqrt((p1 - p2) / (pv - p2))
    return k / (1 + k) * math.sqrt(2 * r1 * (p1 - p2)) + best / (1 + k)


@pytest.mark.parametrize("ox_T", [288.15, 278.15])                                                       # boiled before the holes, and in them
def test_one_n2o_injector_has_one_area(ox_T):
    res = engine("example_2kN_30bar_n2o_ipa", cooled=True, ox_T=ox_T)
    hw, inj = H.freeze(res.config), design.size(res)
    holes = inj["elements"][0]
    drilled = holes["n_holes"] * math.pi / 4 * (holes["d_hole_mm"] * 1e-3) ** 2
    assert hw.cda_ox.value == pytest.approx(0.66 * drilled, rel=1e-6)
    assert hw.cda_ox.value == pytest.approx(float(res.mdot_ox) / by_hand(ox_T, 36e5, 30e5), rel=2e-3)
    assert hw.cda_ox.value > 1.1 * float(res.mdot_ox) / math.sqrt(2 * hw.design.rho_ox_inj * 6e5)         # the liquid formula gives too little area
    p = od.predict_fire(hw, od.FireSetting(pc=30e5, of=res.config.operating.of), fast=True, suggest_backpressure=False)        # no oxidiser temperature typed: the design's
    assert p.injector["dp_ox"] == pytest.approx(6e5, rel=1e-3)
    row = {c.name: c for c in p.checks}["oxidiser boiling at the injector"]
    assert row.status == ("not checked" if ox_T > 280 else "ok") and "boil" in row.note
    more = od.predict_fire(hw, od.FireSetting(pc=30e5, of=1.13 * res.config.operating.of), fast=True, suggest_backpressure=False)
    P = more.performance
    assert P["mdot_ox"] / by_hand(ox_T, 30e5 + more.injector["dp_ox"], 30e5) == pytest.approx(hw.cda_ox.value, rel=2e-3)
    fires = od.compare_fire(hw, od.Measured(label="made up", source="", window=(0, 1), p_amb=101325.0, pc=30e5, mdot_ox=P["mdot_ox"], mdot_fuel=P["mdot_fuel"], p_ox_manifold=38e5), infer_heat=False, startup=False)
    assert fires.inferred.cda_ox == pytest.approx(P["mdot_ox"] / by_hand(ox_T, 38e5, 30e5), rel=2e-3)


OLD = {"vapour": (7.627592e-05, "rho 90.7 kg/m3"), "liquid": (2.452786e-05, "rho 877.1 kg/m3")}         # as saved by the two earlier versions


@pytest.mark.parametrize("which", OLD)
def test_a_file_with_an_earlier_n2o_area_says_so(which, tmp_path):
    v, rho = OLD[which]
    hw = H.freeze(engine("example_2kN_30bar_n2o_ipa", cooled=True).config)
    old = hw.model_copy(update=dict(cda_ox=H.CdAValue(value=v, kind="designed", fluid="N2O", dp=6e5, source=f"design flow 0.7957 kg/s, dp 6 bar = 0.2 Pc, {rho}")))
    f = old.save(tmp_path / "old.hardware.yaml")
    text = f.read_bytes()
    h = od.load_hardware(f)
    say = h.old_n2o_area()
    assert len(say) == 1 and say[0].startswith("NOT CHECKED") and "Freeze it again" in say[0] and f"{v * 1e6:.2f}" in say[0] and f"{hw.cda_ox.value * 1e6:.2f}" in say[0]
    p = od.predict_fire(h, od.FireSetting(pc=30e5, of=3.0), fast=True, suggest_backpressure=False)
    assert say[0] in p.flags and {c.name: c.status for c in p.checks}["area of the oxidiser injector"] == "not checked" and p.status in ("not checked", "fail")
    assert say[0] in od.supply_not_checked(h) and "freeze it again" in h.effective_cda("ox")[1]           # maps, plans and every place that names the area
    assert h.cda_ox.value == v and f.read_bytes() == text                                                 # shown, never changed
    assert hw.old_n2o_area() == [] and "NOT CHECKED" not in hw.effective_cda("ox")[1]
    measured = h.with_as_built(cda_ox=H.CdAValue(value=2.7e-5, kind="measured", fluid="WATER"))
    assert measured.old_n2o_area() == []                                                                  # the old area is not used any more
    assert h.model_copy(update=dict(cda_ox=H.CdAValue(value=v, source="given"))).old_n2o_area() == []


def test_an_earlier_n2o_line_orifice_says_so_and_lox_never_does():
    cfg = engine("example_2kN_30bar_n2o_ipa", cooled=True).config
    cfg = cfg.model_copy(update=dict(feed=cfg.feed.model_copy(update=dict(dp_orifice_ox=3e5))))
    hw = H.freeze(cfg)
    assert hw.orifice_cda_ox and hw.old_n2o_area() == []
    say = hw.model_copy(update=dict(orifice_cda_ox=3.1 * hw.orifice_cda_ox)).old_n2o_area()
    assert len(say) == 1 and "oxidiser orifice" in say[0]
    lox = H.freeze(engine("demo_3kN_40bar", cooled=True).config)
    assert lox.model_copy(update=dict(cda_ox=lox.cda_ox.model_copy(update=dict(value=1e-4)))).old_n2o_area() == []


def test_the_saved_hardware_page_and_the_cold_flow_table_say_so(tmp_path, monkeypatch):
    from bsep_sim.server import tier3, wiring
    v, rho = OLD["vapour"]
    cfg = engine("example_2kN_30bar_n2o_ipa", cooled=True).config
    f = H.freeze(cfg).model_copy(update=dict(cda_ox=H.CdAValue(value=v, kind="designed", fluid="N2O", dp=6e5, source=f"design flow, {rho}"))).save(tmp_path / "old.hardware.yaml")
    monkeypatch.setattr(wiring, "_hw_file", lambda name, must=True: f)
    assert "Freeze it again" in wiring.hardware_get(cfg, dict(name="upload:old"), None)["flags"][0]
    assert "Freeze it again" in tier3.cold_flow(cfg, dict(hardware="upload:old"), None)["flags"][0]
    with pytest.raises(ValueError, match="N2O boils"):
        od.cold_flow(od.load_hardware(f), fluid_ox="N2O")


def test_n2o_pressure_drop_turns_the_flux_round():
    from bsep_sim.injector import n2o
    for T, p1, p2 in ((288.15, 36e5, 30e5), (288.15, 60e5, 30e5), (278.15, 36e5, 30e5), (265.0, 36e5, 30e5), (288.15, 31e5, 30.5e5)):
        for m in n2o.MODELS:
            assert n2o.drop(n2o.flux(m, T, p1, p2, boil=True), T, p2, m) == pytest.approx(p1 - p2, rel=1e-4)
    with pytest.raises(ValueError, match="no inlet pressure"):
        n2o.drop(1e6, 288.15, 30e5)


@pytest.mark.parametrize("ox_T,state", [(None, "ok"), (151.0, "not checked"), (200.0, "not checked")])
def test_a_fire_that_boils_reads_not_checked(ox_T, state):
    res = engine("demo_3kN_40bar", cooled=True)
    hw = H.freeze(res.config)
    p = od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2, ox_T=ox_T), fast=True, suggest_backpressure=False)
    c = {k.name: k for k in p.checks}
    assert c["oxidiser boiling at the injector"].status == state and c["fuel boiling at the injector"].status == "ok"
    assert any("NOT CHECKED" in f and ("boil" in f) for f in p.flags) is (state != "ok")
    if ox_T is None:
        assert c["oxidiser boiling at the injector"].value == pytest.approx(1.0, abs=0.02)


def test_the_envelope_says_where_a_propellant_boils():
    from types import SimpleNamespace

    import numpy as np
    hw = H.freeze(engine("demo_3kN_40bar", cooled=True).config)
    g = lambda T, lo, **base: SimpleNamespace(pc=np.array([lo, 40e5]), fields=dict(T_out=np.array([[T, np.nan]])), base=base)        # noqa: E731
    assert od._boiling_on_map(hw, g(404.0, 20e5)) == []
    f = od._boiling_on_map(hw, g(404.0, 20e5, ox_T=140.0))                                    # oxygen at 140 K: 27.9 bar (NIST)
    assert len(f) == 1 and re.search(r"oxidiser boils at the injector below a chamber pressure of 2[78]\.\d bar", f[0])
    assert "fuel boils" in od._boiling_on_map(hw, g(470.0, 20e5))[0] and "enters as a gas" in od._boiling_on_map(hw, g(404.0, 20e5, ox_T=200.0))[0]
    assert od._boiling_on_map(hw, g(470.0, 20e5, coolant="WATER")) == []


def test_page_and_docs():
    js = (ROOT / "bsep_sim/web/cae/js/st_inj.js").read_text(encoding="utf-8")
    for s in (B.LIQUID, B.HOLES, B.BEFORE, B.GAS, B.UNKNOWN):
        assert re.search(rf"(?:'{s}'|\b{s}): \[", js), s
    st = (ROOT / "bsep_sim/web/cae/js/state.js").read_text(encoding="utf-8")
    assert "now('injector', 'injector')" in st and "k.verdict === 'not checked'" in st
    assert 'id="boiling"' in (ROOT / "docs/models/injector-n2o.md").read_text(encoding="utf-8")
