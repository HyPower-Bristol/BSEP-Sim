# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Propellant cards, blends, N2O state/feed and config rules (docs/models/propellants.md)."""
import copy
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine import io
from bsep_sim.engine.config import EngineConfig, Operating
from bsep_sim.thermochem import cea

ROOT = Path(__file__).resolve().parents[1]
DFH = "chao_rossini_1965"


def _cfg(name):
    return yaml.safe_load((ROOT / "configs" / name).read_text(encoding="utf-8"))


def test_demo_prop_dict_unchanged():
    o = Operating(pc=6e6, of=1.5, eta_cstar=0.94)
    assert o.prop == dict(fuel="IPA", ox="LOX", ox_T=None, ox_p=None)


def test_n2o_card_below_psat_is_saturated_liquid():
    from bsep_sim.props import n2o
    ps = n2o.psat(288.15)
    h_sat = cea.n2o_card_enthalpy(288.15, ps)
    assert cea.n2o_card_enthalpy(288.15, 0.8 * ps) == h_sat
    assert cea.n2o_card_enthalpy(288.15, None) == h_sat
    assert abs(cea.n2o_card_enthalpy(288.15, ps + 20e5) - h_sat) < 300.0           # compressed liquid: < 0.4 % of the sensible term


def test_methane_card_against_cea_own_liquid_card():
    """Held-out: CEA thermo.inp CH4(L) = -89233 J/mol at 111.643 K (McBride 1996); ours is built from the EOS."""
    assert cea.methane_card_enthalpy(111.643, 0.101325e6) == pytest.approx(-89233.0, abs=40.0)


def test_water_blend_equals_single_pseudo_species_card():
    """Independent construction: one card holding the blend's atoms and total enthalpy (per 100 g)."""
    from rocketcea.cea_obj import CEA_Obj, add_new_fuel
    w = 0.10
    ne, nw = 100 * (1 - w) / (cea.ETOH_M * 1e3), 100 * w / (cea.H2O_M * 1e3)
    H = ne * cea.ethanol_card_enthalpy(298.15) + nw * cea.water_card_enthalpy(298.15)
    add_new_fuel("BLND90", f"fuel BLND90 C {2 * ne:.8f} H {6 * ne + 2 * nw:.8f} O {ne + nw:.8f} wt%=100. "
                           f"h,cal={H / cea.CAL:.5f} t(k)=298.15")
    cea._rc.ROCKETCEA_DATA_DIR = cea._data_dir()
    ref = CEA_Obj(oxName="LOX", fuelName="BLND90").get_IvacCstrTc(Pc=30e5 * cea.PSIA_PER_PA, MR=1.5, eps=5.0)
    p = cea.performance(30e5, 1.5, 5.0, DFH, fuel="ETHANOL:w=0.1", fuel_T=298.15)
    assert p.cstar == pytest.approx(ref[1] * cea.FT, rel=1e-4)
    assert p.isp_vac == pytest.approx(ref[0], rel=1e-4)


def test_blend_ordering_and_neat_identity():
    a = cea.performance(30e5, 1.6, 5.0, DFH, fuel="ETHANOL")
    assert cea.performance(30e5, 1.6, 5.0, DFH, fuel="ETHANOL:w=0").cstar == a.cstar
    b10 = cea.performance(30e5, 1.6, 5.0, DFH, fuel="ETHANOL:w=0.1")
    b25 = cea.performance(30e5, 1.6, 5.0, DFH, fuel="ETHANOL:w=0.25")
    assert a.tc > b10.tc > b25.tc
    assert a.cstar > b10.cstar > b25.cstar


@pytest.mark.parametrize("spec", ["WATER", "METHANE:w=0.1", "ETHANOL:w=1.0", "ETHANOL:w=-0.1"])
def test_bad_fuel_spec(spec):
    with pytest.raises(ValueError):
        cea.parse_fuel(spec)


def test_methane_and_rp1_performance_sane():
    m = cea.performance(30e5, 3.0, 5.0, DFH, fuel="METHANE", fuel_T=111.7, fuel_p=30e5)
    k = cea.performance(30e5, 2.2, 5.0, DFH, fuel="RP1", fuel_T=298.15)
    assert 3300 < m.tc < 3500 and 1800 < m.cstar < 1900          # LOx/CH4 at 30 bar: published CEA runs sit near these
    assert 3400 < k.tc < 3500 and 1750 < k.cstar < 1850


def test_config_rules():
    base = _cfg("example_2kN_30bar_n2o_ipa.yaml")
    EngineConfig.model_validate(base)
    d = copy.deepcopy(base); del d["operating"]["ox_T"]
    with pytest.raises(ValueError, match="ox_T"):
        EngineConfig.model_validate(d)
    d = copy.deepcopy(base); d["operating"]["ox_T"] = 312.0
    with pytest.raises(ValueError, match="critical"):
        EngineConfig.model_validate(d)
    d = copy.deepcopy(base); d["operating"]["fuel_water"] = 0.1
    with pytest.raises(ValueError, match="water blend"):
        EngineConfig.model_validate(d)
    d = copy.deepcopy(base); d["cooling"][0]["coolant"] = "METHANE"
    with pytest.raises(ValueError, match="METHANE"):
        EngineConfig.model_validate(d)
    d = copy.deepcopy(base); d["injector"] = dict(n_elements=3, t_post=5e-4)
    with pytest.raises(ValueError):
        EngineConfig.model_validate(d)
    d = copy.deepcopy(base); d["operating"]["fuel"] = "METHANE"; d["operating"]["fuel_water"] = 0.1; d.pop("cooling")
    with pytest.raises(ValueError, match="IPA and ETHANOL"):
        EngineConfig.model_validate(d)


def test_n2o_ipa_example_no_cooling_runs_with_feed_summary():
    from bsep_sim.engine.analysis import analyze
    d = _cfg("example_2kN_30bar_n2o_ipa.yaml")
    d.pop("cooling"); d.pop("transient"); d.pop("structures")
    res = analyze(EngineConfig.model_validate(d), run_regen=False)
    assert res.summary["n2o_p_sat"] == pytest.approx(45.0e5, rel=0.01)
    assert res.summary["n2o_p_sat_margin"] > 0
    assert any("DECOMPOSITION" in f for f in res.flags)
    d["feed"]["p_ox_delivery"] = 6e6
    res = analyze(EngineConfig.model_validate(d), run_regen=False)
    assert any("supercharged tank" in f for f in res.flags)
    d["operating"]["pc"] = 4.4e6
    res = analyze(EngineConfig.model_validate(d), run_regen=False)
    assert res.summary["n2o_p_sat_margin"] < 0 and any("self-pressurisation cannot deliver" in f for f in res.flags)


def test_demo_has_no_propellant_flags():
    from bsep_sim.engine.analysis import analyze
    res = analyze(io.load(ROOT / "configs/demo_3kN_40bar.yaml"), run_regen=False)
    assert not any(k.startswith("n2o_") for k in res.summary)
    assert not any("propellants" in f or "DECOMPOSITION" in f for f in res.flags)


def test_methane_and_rp1_cooled_examples_run():
    from bsep_sim.engine.analysis import analyze
    for name, tag in (("example_2kN_30bar_lox_methane.yaml", "METHANE"), ("example_2kN_30bar_lox_rp1.yaml", "RP1")):
        d = _cfg(name)
        d["cooling"][0]["n_stations"] = 30
        res = analyze(EngineConfig.model_validate(d))
        assert res.summary[f"c0_{tag}_Q"] > 0
        assert any("UNVALIDATED" in f for f in res.flags)


def test_blend_hardware_density_refused():
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.injector import orifice
    d = _cfg("example_2kN_30bar_n2o_ethanol.yaml")
    d.pop("cooling"); d.pop("transient"); d.pop("structures")
    d["operating"]["fuel_water"] = 0.1
    res = analyze(EngineConfig.model_validate(d), run_regen=False)
    assert any("water" in f for f in res.flags)
    with pytest.raises(ValueError, match="water blends"):
        orifice.size(res)


def test_lox_ethanol_swirl_injector_sizes_to_the_design_pressure_drop():
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.injector import design
    d = _cfg("example_2kN_30bar_n2o_ethanol.yaml")
    for k in ("cooling", "transient", "structures", "orifice_injector"):
        d.pop(k)
    d["operating"].update(oxidizer="LOX", of=1.6)
    d["operating"].pop("ox_T")
    d["injector"] = dict(n_elements=6, t_post=5e-4)
    res = analyze(EngineConfig.model_validate(d), run_regen=False)
    out = design.size(res)
    for e in out["resized"]:
        assert e["dp_friction_bar"] == pytest.approx(e["dp_design_bar"], rel=1e-4)
    assert out["fluids"]["rho_fuel"] == pytest.approx(790.0, rel=0.02)           # ethanol at 293 K
