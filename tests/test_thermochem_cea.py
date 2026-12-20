# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from bsep_sim.thermochem import cea


def test_dlr_sart_lox_ipa_benchmark():
    """Burkhardt et al. 2004, DLR SART TN-003/2004 Table 8: CEA86, Pc 1.034214 MPa, eps 40, IPA liquid
    dfH -317 kJ/mol at 298.15 K, LOx at its normal boiling point: Ropt 2.03, Ivac 344.7 s, Tc 3266 K.
    Pass criterion (docs/research/01 dataset 1, set before this code existed): 0.5 s at Ropt."""
    ofs = np.round(np.arange(1.95, 2.12, 0.01), 2)
    perf = [cea.performance(1.034214e6, of, 40.0, "chao_rossini_1965") for of in ofs]
    best = max(perf, key=lambda p: p.isp_vac)
    assert best.of == pytest.approx(2.03, abs=0.005)
    assert best.isp_vac == pytest.approx(344.7, abs=0.5)
    assert best.tc == pytest.approx(3266, abs=15)


def test_card_path_matches_builtin_cards():
    from rocketcea.cea_obj import CEA_Obj, add_new_fuel, add_new_oxidizer
    add_new_fuel("TSTF", "fuel IPA-liq-bsep C 3 H 8 O 1 wt%=100. h,cal=-65133.0 t(k)=298.15")
    add_new_oxidizer("TSTO", "oxid LOX-bsep O 2 wt%=100. h,cal=-3102.0 t(k)=90.18")
    a = CEA_Obj(oxName="LOX", fuelName="Isopropanol").get_IvacCstrTc(290.0, 1.8, 10.0)
    b = CEA_Obj(oxName="TSTO", fuelName="TSTF").get_IvacCstrTc(290.0, 1.8, 10.0)
    assert a == b


def test_identities_and_spread():
    s = cea.performance_spread(30e5, 2.0, 8.0, p_amb_pa=101325.0)
    for p in s.values():
        assert p.isp_vac * cea.G0 == pytest.approx(p.cstar * p.cf_vac, rel=1e-12)
        assert p.isp_amb < p.isp_vac
    # less negative dfH -> more energy -> higher c*
    assert s["chao_rossini_1965"].cstar > s["snelson_skinner_1961"].cstar > s["parks_1950"].cstar


def test_injection_state_enthalpy():
    h298 = cea.ipa_card_enthalpy("chao_rossini_1965")
    h350 = cea.ipa_card_enthalpy("chao_rossini_1965", 350.0, 3e6)
    # liquid cp about 2.6-3.3 kJ/(kg K) over 298-350 K (Scalabrin Table 26) -> 8-10 kJ/mol
    assert 8e3 < h350 - h298 < 10.5e3
    assert cea.lox_card_enthalpy() == cea.O2L_H_CEA
    # subcooled-to-warmer LOx at 120 K, 5 MPa carries more enthalpy than NBP liquid
    assert cea.lox_card_enthalpy(120.0, 5e6) > cea.O2L_H_CEA
    hot = cea.performance(30e5, 2.0, 8.0, "chao_rossini_1965", fuel_T=400.0, fuel_p=6e6)
    cold = cea.performance(30e5, 2.0, 8.0, "chao_rossini_1965")
    assert hot.cstar > cold.cstar
