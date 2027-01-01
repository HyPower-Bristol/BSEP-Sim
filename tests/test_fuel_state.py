# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""State of the fuel in the enthalpy that CEA gets: methane against NASA SP-3074, the pressure option, and throats sharper than the discharge series."""
import copy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig, Operating
from bsep_sim.thermochem import cea
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
R_CH4 = 518.26                          # J/(kg K), the gas constant of SP-3074
SP = pd.read_csv(ROOT / "data/validation/methane_sp3074.csv", comment="#")
DFH = "chao_rossini_1965"


def h(T, p):
    return cea.methane_card_enthalpy(T, p) / cea.CH4_M


def psat(T):
    """Vapour pressure of methane, Pa: SP-3074 Eq. B16."""
    return 10 ** (8.30516 - 296.1 / T - 8000.0 / T ** 2 + (0.257 * (T / 118.83 - 1) ** 1.32 if T > 118.83 else 0.0))


def test_methane_gas_and_supercritical_against_sp3074():
    """Independent of the equation in the program: SP-3074 uses the 1969 equation of Vennix and Kobayashi. Its enthalpy zero is removed at 190 K, ideal gas."""
    zero = SP[(SP.T_K == 190) & (SP.p_bar == 0)].H_over_R_K.item() * R_CH4 - h(190.0, 1.0)
    for r in SP.itertuples():
        d = (h(r.T_K, max(r.p_bar * 1e5, 1.0)) - (r.H_over_R_K * R_CH4 - zero)) / 1e3
        assert abs(d) < (0.1 if r.p_bar == 0 else 1.5 if r.T_K >= 190 else 10.0), (r.T_K, r.p_bar, d)          # kJ/kg. The table is stated from 130 K, and is weakest near the vapour line
        if r.Z == r.Z:
            import CoolProp.CoolProp as CP
            rho = r.p_bar * 1e5 / (r.Z * R_CH4 * r.T_K)
            assert CP.PropsSI("D", "T", r.T_K, "P", r.p_bar * 1e5, "Methane") == pytest.approx(rho, rel=0.013), (r.T_K, r.p_bar)


@pytest.mark.parametrize("T", [115.0, 130.0, 150.0, 170.0, 180.0])
def test_methane_liquid_by_the_vapour_pressure_of_sp3074(T):
    """Heat of vaporisation T dv dp/dT from the published vapour pressure, against the step of the card enthalpy across the boiling point."""
    import CoolProp.CoolProp as CP
    dp = (psat(T + 0.01) - psat(T - 0.01)) / 0.02
    dv = 1 / CP.PropsSI("D", "T", T, "Q", 1, "Methane") - 1 / CP.PropsSI("D", "T", T, "Q", 0, "Methane")
    p = CP.PropsSI("P", "T", T, "Q", 0, "Methane")
    assert p == pytest.approx(psat(T), rel=0.011)
    assert cea.methane_state(T, 1.02 * p) == "liquid" and cea.methane_state(T, 0.98 * p) == "gas"
    assert h(T, 0.9999 * p) - h(T, 1.0001 * p) == pytest.approx(T * dv * dp, rel=0.015)


def test_methane_state_names():
    assert [cea.methane_state(*s) for s in ((200.0, 60e5), (200.0, 30e5), (185.0, 60e5), (150.0, 1e5))] == ["supercritical", "gas", "liquid", "gas"]


def _methane(T, pc=30e5, **op):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/example_2kN_30bar_lox_methane.yaml").read_text(encoding="utf-8"))
    d["operating"].update(fuel_T=T, pc=pc, **op)
    d.update(cooling=None, structures=None, transient=None, losses=None)
    return EngineConfig.model_validate(d)


def test_methane_engine_runs_between_boiling_and_critical():
    """At 30 bar and 36 bar ahead of the injector methane boils near 183 K, so it is liquid at 150 K and gas at 187 K."""
    isp, says = {}, {}
    for T in (111.6, 111.7, 150.0, 187.0):
        r = analysis.analyze(_methane(T))
        isp[T], says[T] = r.summary["isp_sl"], " ".join(f for f in r.flags if f.startswith("fuel enthalpy"))
    assert says[111.6] == "" and "36.0 bar, where methane is liquid" in says[150.0] and "36.0 bar, where methane is gas" in says[187.0]
    assert 0 < isp[111.7] - isp[111.6] < 0.05                   # no step where the pressure starts to count
    assert isp[111.7] < isp[150.0] < isp[187.0] and isp[187.0] - isp[150.0] > 0.7
    assert _methane(150.0).operating.prop["fuel"] == "METHANE:p=x1.2" and _methane(460.0).operating.prop["fuel"] == "METHANE"


@pytest.mark.parametrize("pc", [30e5, 60e5])
def test_methane_has_no_step_at_the_critical_temperature(pc):
    """At 60 bar the specific impulse jumped by 1.1 s between 190.5 and 190.6 K. The pressure counts until the two enthalpies are within 20 kJ/kg."""
    ts = [185.0, 190.5, 190.6, 200.0, *np.arange(220.0, 560.0, 20.0)]
    isp = [analysis.analyze(_methane(T, pc)).summary["isp_sl"] for T in ts]
    assert abs(isp[2] - isp[1]) < 0.02 and all(0 <= b - a < 0.6 for a, b in zip(isp, isp[1:]))
    fuel = [_methane(T, pc).operating.prop["fuel"] for T in ts]
    last = max(i for i, f in enumerate(fuel) if f != "METHANE")
    assert fuel[1:last + 1] == ["METHANE:p=x1.2"] * last and set(fuel[last + 1:]) == {"METHANE"}
    assert abs(h(ts[last], cea.P_ATM) - h(ts[last], 1.2 * pc)) > cea.H_SHIFT > abs(h(ts[last + 1], cea.P_ATM) - h(ts[last + 1], 1.2 * pc))


def test_the_default_is_unchanged_and_the_option_reaches_every_cea_call(monkeypatch):
    seen, obj = [], cea._obj
    monkeypatch.setattr(cea, "_obj", lambda dfh, T, p, *a, **k: seen.append(p) or obj(dfh, T, p, *a, **k))
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    a = analysis.analyze(cfg)
    assert set(seen) == {cea.P_ATM} and cfg.operating.prop["fuel"] == "IPA"
    seen.clear()
    b = analysis.analyze(EngineConfig.model_validate({**cfg.model_dump(), "operating": {**cfg.operating.model_dump(), "fuel_p": "injector"}}))
    assert np.allclose(sorted(set(seen)), 48e5, rtol=0.035)               # 46.5 to 48 bar: the grown throat of the survival check runs at a lower chamber pressure
    assert 0 < b.summary["isp_sl_delivered"] - a.summary["isp_sl_delivered"] < 0.1


def test_pressure_option_values():
    o = dict(pc=40e5, of=1.2, eta_cstar=0.93)
    assert Operating(**o, fuel_p=5e6).prop["fuel"] == "IPA:p=5000000.0"
    assert cea.fuel_pressure("IPA:w=0.1:p=x1.2", 300.0, 40e5) == pytest.approx(48e5) and cea.parse_fuel("IPA:w=0.1:p=x1.2") == ("IPA", 0.1)
    for bad in (dict(fuel_p=-1.0), dict(fuel_p="pc"), dict(fuel_p="injector", fuel="RP1")):
        with pytest.raises(ValueError):
            Operating(**o, **bad)
    with pytest.raises(ValueError, match="fuel_p: injector"):
        cea.performance(30e5, 1.5, 5.0, DFH, fuel="ETHANOL", fuel_T=400.0)
    hot = cea.performance(30e5, 1.5, 5.0, DFH, fuel="ETHANOL:p=x1.2", fuel_T=400.0)
    assert hot.isp_vac > cea.performance(30e5, 1.5, 5.0, DFH, fuel="ETHANOL", fuel_T=300.0).isp_vac


@pytest.mark.parametrize("p", [48.0, 39.9e5])
def test_a_fuel_pressure_below_the_chamber_is_refused(p):
    """48, meant as bar, took cold IPA as vapour and added 6.7 s."""
    with pytest.raises(ValueError, match="below the chamber pressure of 40 bar.*A design file gives it in Pa"):
        Operating(pc=40e5, of=1.2, eta_cstar=0.93, fuel_p=p)


def test_a_fuel_pressure_equal_to_the_chamber_is_accepted():
    """30 bar typed in the app is 2999999.9999999995 Pa."""
    assert Operating(pc=30e5, of=1.2, eta_cstar=0.93, fuel_p=2999999.9999999995).fuel_p < 30e5
    with pytest.raises(ValueError, match="below the chamber pressure"):
        Operating(pc=30e5, of=1.2, eta_cstar=0.93, fuel_p=29.99e5)


def test_the_ideal_cstar_of_a_fire_counts_the_water_in_the_fuel():
    """The c* of fixed hardware was that of the fuel without its water: 1483.0 m/s on the N2O and ethanol example with 10 % water, where the design has 1487.6."""
    from bsep_sim.engine.offdesign import Cstar
    cfg = io.load(ROOT / "configs/example_2kN_30bar_n2o_ethanol90.yaml")
    o, dry = cfg.operating, cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=dict(fuel_water=0.0))))
    wet, no_water = (Cstar(c, o.p_amb, o.fuel_T, o.ox_T, o.ox_p).perf(o.pc, o.of, cfg.chamber.eps).cstar for c in (cfg, dry))
    assert o.fuel_water == 0.1 and wet == pytest.approx(analysis.analyze(cfg).perf.cstar, rel=1e-9)
    assert (wet, no_water) == pytest.approx((1487.6, 1483.0), abs=0.1)


@pytest.mark.parametrize("name, T, call", [("Methane", 150.0, cea.methane_card_enthalpy), ("Ethanol", 420.0, lambda T, p: cea.ethanol_card_enthalpy(T, p, True)),
                                           ("Water", 420.0, cea.water_card_enthalpy), ("IPA", 420.0, lambda T, p: cea.ipa_card_enthalpy(DFH, T, p, True))])
def test_on_the_vapour_line_the_fuel_is_a_liquid(name, T, call):
    import CoolProp.CoolProp as CP

    from bsep_sim.props import ipa
    ps = ipa.saturation(T)[0] if name == "IPA" else CP.PropsSI("P", "T", T, "Q", 0, name)
    for f in (1 - 1e-7, 1.0, 1 + 1e-7):
        assert call(T, ps * f) == pytest.approx(call(T, ps * 1.001), rel=1e-4)
    assert call(T, ps * 0.999) - call(T, ps) > 5e3                        # J/mol: vapour below the line


def test_two_engines_from_the_same_operating_block_keep_their_own_injector():
    a = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    o = a.operating
    b = EngineConfig.model_validate({**a.model_dump(), "operating": o, "feed": {**a.feed.model_dump(), "dp_inj_over_pc_fuel": 0.35}})
    assert (a.operating._inj_over_pc, b.operating._inj_over_pc) == pytest.approx((1.2, 1.35))


def test_an_engine_without_a_feed_block_says_which_pressure_it_uses():
    d = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_dump()
    d.update(feed=None, cooling=None, structures=None, transient=None, losses=None, injector=None, deposit=None)
    d["operating"]["fuel_p"] = "injector"
    f = " ".join(analysis.analyze(EngineConfig.model_validate(d)).flags)
    assert "IPA at 293.1 K and 40.0 bar" in f and "no feed block, so the chamber pressure stands for" in f


def test_the_film_loss_uses_the_pressure_of_the_fuel():
    """The film took its enthalpy at 1 atm, so ideal c* fell by 1.5 % while thrust, flow and throat stayed."""
    d = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_dump()
    d.update(film=dict(fraction=0.1, state="liquid"), structures=None, transient=None, losses=None, injector=None, deposit=None)
    r = []
    for p in (None, "injector"):
        d["operating"].update(fuel_T=480.0, fuel_p=p)
        r.append(analysis.analyze(EngineConfig.model_validate(copy.deepcopy(d)), run_regen=False))
    a, b = r
    assert b.perf.cstar / a.perf.cstar == pytest.approx(0.985, abs=0.002)
    assert b.cstar / a.cstar == pytest.approx(b.perf.cstar / a.perf.cstar, abs=0.004) and b.mdot > 1.01 * a.mdot


def test_the_app_can_set_the_fuel_pressure():
    from bsep_sim.server import schema
    f = next(x for x in schema.field_list() if x["path"] == "operating.fuel_p")
    assert (f["kind"], f["words"], f["nullable"], f["display_unit"]) == ("number", ["injector"], True, "bar")
    js = (ROOT / "bsep_sim/web/cae/js/inputs.js").read_text(encoding="utf-8")
    assert js.count("path: 'operating.fuel_p'") == 2


def test_hot_ipa_warns_that_1_atm_is_another_state():
    d = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_dump()
    d.update(cooling=None, structures=None, transient=None, losses=None, injector=None, deposit=None)
    for T, op, want in ((293.15, {}, False), (480.0, {}, True), (480.0, dict(fuel_p="injector"), False)):
        c = copy.deepcopy(d)
        c["operating"].update(fuel_T=T, **op)
        assert any("FUEL ENTHALPY AT 1 ATM" in f for f in analysis.analyze(EngineConfig.model_validate(c)).flags) is want


def _tic(r1, start="uniform", **more):
    d = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_dump()
    d["chamber"].update(divergent="tic", moc_start=start, r1_over_rt=r1, theta_n_deg=None, theta_e_deg=None)
    d["cooling"][0]["n_stations"] = 30
    d.update(structures=None, transient=None, injector=None, **more)
    return EngineConfig.model_validate(d)


def test_a_throat_under_0p6_runs_with_the_uniform_start_as_the_message_says():
    with pytest.raises(ValueError, match="moc_start: uniform goes without it"):
        _tic(0.5, "transonic")
    r = analysis.analyze(_tic(0.5, gas_side=dict(model="integral")))
    assert "cd_inviscid" not in r.summary and any(f.startswith("throat Cd NOT CHECKED: r1_over_rt 0.5") for f in r.flags)
    assert r.summary["isp_sl_delivered"] > 0 and r.contour.r.min() == pytest.approx(r.contour.r_t, rel=1e-4)
    with pytest.raises(ValueError, match="sharper than the throats that the Bartz equation covers.*140 K colder on the demo engine. The engine itself is no cooler"):
        analysis.analyze(_tic(0.5))


@pytest.mark.parametrize("name", ["example_2kN_30bar_lox_rp1", "example_2kN_30bar_lox_methane", "demo_3kN_40bar"])
def test_the_nozzle_check_takes_the_fuel_temperature_of_the_design(name):
    """It took every fuel at 298.15 K. The RP-1 example, whose fuel leaves the jacket at 580 K, read 2.9 s too low for a nozzle that flows full."""
    cfg = io.load(design_path(name))
    r = analysis.analyze(cfg, run_regen=False)
    o, full = cfg.operating, r.perf.cstar * (r.perf.cf_vac - cfg.operating.p_amb * cfg.chamber.eps / cfg.operating.pc) * cfg.operating.eta_cstar / 9.80665
    assert not r.summary["nozzle_separated"] and r.summary["isp_sl_nozzle"] == pytest.approx(full, abs=0.03)
    assert analysis.exit_pressure(r) == pytest.approx(o.pc / cea._obj(o.ipa_dfh_source, o.fuel_T, cea.fuel_pressure(o.prop["fuel"], o.fuel_T, o.pc), o.ox_T, o.prop["ox_p"],
                                                                     o.prop["fuel"], o.prop["ox"])[0].get_PcOvPe(Pc=o.pc * cea.PSIA_PER_PA, MR=o.of, eps=cfg.chamber.eps), rel=1e-9)


def test_a_fire_above_the_fuel_pressure_of_the_design_is_solved():
    """fuel_p of 48 bar in the design ended a fire at 50 bar in a validation error. A fire has its own pressure ahead of the injector."""
    from bsep_sim.engine import offdesign as od
    from bsep_sim.engine.hardware import freeze
    d = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_dump()
    d["cooling"][0]["n_stations"] = 30
    out = []
    for p in (48e5, "injector"):
        d["operating"]["fuel_p"] = p
        out.append(od.predict_fire(freeze(EngineConfig.model_validate(d)), od.FireSetting(pc=50e5, of=1.2), fast=True))
    assert out[0].ok and out[0].performance["thrust"] == pytest.approx(out[1].performance["thrust"], rel=1e-9)
