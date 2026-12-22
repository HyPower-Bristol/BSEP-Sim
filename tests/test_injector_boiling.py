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

ROOT = Path(__file__).resolve().parents[1]
T = 293.15
CD = dict(cd_ox=0.75, cd_fuel=0.75)
HOLES = dict(orifice_injector=dict(n_holes_ox=24, n_holes_fuel=24, cd_ox=0.7, cd_fuel=0.7), injector=None)
FACE = dict(injector=dict(type="showerhead", n_elements=6, element=CD), orifice_injector=None)


def engine(name, change=None, cooled=False, **operating):
    d = yaml.safe_load((ROOT / "configs" / f"{name}.yaml").read_text(encoding="utf-8"))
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
    assert hw.cda_ox.value == pytest.approx(float(res.mdot_ox) / math.sqrt(2 * rho * 6e5), rel=1e-6)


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
