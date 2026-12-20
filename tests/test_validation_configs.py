# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Liner registry, water/ethanol coolants and N2O/ethanol propellant cards (validation configurations)."""
import pytest
from rocketcea.cea_obj import CEA_Obj

from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.materials import liner
from bsep_sim.thermochem import cea


def test_every_liner_loads_and_interpolates_inside_its_span():
    for name in liner.LINERS:
        L = liner.get(name)
        lo, hi = L.T_range
        k = L.conductivity(0.5 * (lo + hi))
        assert 5 < k < 450
    g = liner.get("GRCop42_LPBF_HIP")
    assert g.conductivity(298.15) == pytest.approx(328.7)   # Chen 2023 eq. 3 table row
    n = g.extrapolated_calls
    g.conductivity(1200.0)
    assert g.extrapolated_calls == n + 1


def test_ethanol_card_reproduces_cea_library_at_reference_state():
    ours = cea.performance(30e5, 1.5, 5.0, "chao_rossini_1965", fuel="ETHANOL").cstar
    lib = CEA_Obj(oxName="LOX", fuelName="Ethanol").get_Cstar(Pc=30e5 * cea.PSIA_PER_PA, MR=1.5) * cea.FT
    assert ours == pytest.approx(lib, rel=2e-3)


def test_n2o_card_is_liquid_below_psat_and_below_the_cea_gas_card():
    """An N2O injection pressure below p_sat(T) is the tank's saturated liquid (not the gas); CEA's gas card (dfH 81.6 kJ/mol,
    the 1 atm gas state) carries the latent heat more, so c* is higher by about 1 % (0.989 here)."""
    ours = cea.performance(20e5, 5.0, 4.0, "chao_rossini_1965", fuel="ETHANOL", ox="N2O", ox_T=298.15,
                           ox_p=0.101325e6).cstar
    lib = CEA_Obj(oxName="N2O", fuelName="Ethanol").get_Cstar(Pc=20e5 * cea.PSIA_PER_PA, MR=5.0) * cea.FT
    assert 0.985 < ours / lib < 0.995
    liquid = cea.performance(20e5, 5.0, 4.0, "chao_rossini_1965", fuel="ETHANOL", ox="N2O", ox_T=298.15,
                             ox_p=60e5).cstar
    assert liquid == pytest.approx(ours, rel=5e-4)          # compressed and saturated liquid differ by < 0.05 %


def test_water_cooled_copper_liner_runs_and_flags():
    d = io.load("configs/e4_like.yaml").model_dump()
    d["liner"] = "CuCrZr_wrought_SAA"
    d["structures"] = None
    k = d["cooling"][0]
    k.update(coolant="WATER", mdot=3.0, p_in=20e5, T_in=290.0, n_stations=40)
    r = analyze(EngineConfig.model_validate(d))
    assert r.summary["c0_WATER_T_out"] > 290.0
    assert any(f.startswith("WATER coolant") for f in r.flags)
    lo = analyze(EngineConfig.model_validate({**d, "liner": "IN718"}))
    assert r.summary["T_wg_max"] < lo.summary["T_wg_max"]   # copper conducts ~20x better


def test_config_guards():
    d = io.load("configs/e4_like.yaml").model_dump()
    with pytest.raises(ValueError):
        EngineConfig.model_validate({**d, "operating": {**d["operating"], "oxidizer": "N2O"}})
    with pytest.raises(ValueError):
        EngineConfig.model_validate({**d, "liner": "unobtainium"})
    bad = {**d, "cooling": [{**d["cooling"][0], "coolant": "WATER", "mdot": None}]}
    with pytest.raises(ValueError):
        EngineConfig.model_validate(bad)


def test_in718_haynes_liner_span():
    from bsep_sim.materials import liner
    L = liner.get("IN718_wrought_Haynes")
    assert L.T_range == pytest.approx((298.15, 1273.15))
    assert L.conductivity(1273.15) == pytest.approx(27.1)
    assert L.extrapolated_calls == 0
