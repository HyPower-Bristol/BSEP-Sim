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
    d = yaml.safe_load((ROOT / "configs/example_2kN_30bar_lox_methane.yaml").read_text(encoding="utf-8"))
    d["operating"].update(fuel_T=T, pc=pc, **op)
    d.update(cooling=None, structures=None, transient=None)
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
    assert _methane(150.0).operating.prop["fuel"] == "METHANE:p=x1.2" and _methane(300.0).operating.prop["fuel"] == "METHANE"


def test_the_default_is_unchanged_and_the_option_reaches_every_cea_call(monkeypatch):
    seen, obj = [], cea._obj
    monkeypatch.setattr(cea, "_obj", lambda dfh, T, p, *a, **k: seen.append(p) or obj(dfh, T, p, *a, **k))
    cfg = io.load(ROOT / "configs/demo_3kN_40bar.yaml")
    a = analysis.analyze(cfg)
    assert set(seen) == {cea.P_ATM} and cfg.operating.prop["fuel"] == "IPA"
    seen.clear()
    b = analysis.analyze(EngineConfig.model_validate({**cfg.model_dump(), "operating": {**cfg.operating.model_dump(), "fuel_p": "injector"}}))
    assert np.allclose(sorted(set(seen)), 48e5, rtol=0.03)                # 47 and 48 bar: the grown throat of the survival check runs at a lower chamber pressure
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


def test_hot_ipa_warns_that_1_atm_is_another_state():
    d = io.load(ROOT / "configs/demo_3kN_40bar.yaml").model_dump()
    d.update(cooling=None, structures=None, transient=None, losses=None, injector=None, deposit=None)
    for T, op, want in ((293.15, {}, False), (480.0, {}, True), (480.0, dict(fuel_p="injector"), False)):
        c = copy.deepcopy(d)
        c["operating"].update(fuel_T=T, **op)
        assert any("FUEL ENTHALPY AT 1 ATM" in f for f in analysis.analyze(EngineConfig.model_validate(c)).flags) is want


def _tic(r1, start="uniform", **more):
    d = io.load(ROOT / "configs/demo_3kN_40bar.yaml").model_dump()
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
    with pytest.raises(ValueError, match="sharper than the throats that the Bartz equation covers"):
        analysis.analyze(_tic(0.5))
