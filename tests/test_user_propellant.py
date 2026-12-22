# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""User-defined propellants (thermochem/userprop.py) and the comparison of pairs (optimise/propellants.py), docs/models/propellants.md."""
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig, UserPropellant
from bsep_sim.optimise import propellants as pr
from bsep_sim.optimise.sweeps import cstar_hand
from bsep_sim.thermochem import cea, userprop as up

ROOT = Path(__file__).resolve().parents[1]
DFH = "chao_rossini_1965"
PC = 40e5


def user(**kw):
    return UserPropellant(**{"name": "test", **kw})


def rocketcea(ox, fuel, of):
    from rocketcea.cea_obj import CEA_Obj
    i, c, t = CEA_Obj(oxName=ox, fuelName=fuel).get_IvacCstrTc(Pc=PC * cea.PSIA_PER_PA, MR=of, eps=6.0)
    return float(i), float(c) * 0.3048, float(t) / 1.8


def test_formula_and_molar_mass():
    assert up.parse_formula("C3H8O") == {"C": 3.0, "H": 8.0, "O": 1.0} == up.parse_formula("C 3 H 8 O 1")
    assert up.parse_formula("CH1.95") == {"C": 1.0, "H": 1.95} and up.parse_formula("CH3OH") == {"C": 1.0, "H": 4.0, "O": 1.0}
    assert up.molar_mass(up.parse_formula("H2O")) == pytest.approx(18.015e-3, rel=1e-4)
    for bad in ("", "Xx2", "c3h8", "C3H8+", "C0H4"):
        with pytest.raises(ValueError):
            up.parse_formula(bad)


@pytest.mark.parametrize("T", [298.15, 350.0])
def test_ipa_entered_by_hand_gives_the_built_in_card(T):
    h = cea.ipa_card_enthalpy(DFH, T, PC)
    a = cea.performance(PC, 1.6, 6.0, DFH, fuel=user(components=[dict(formula="C3H8O", enthalpy=h, T_ref=T)]).spec, fuel_T=T, p_amb_pa=101325.0)
    b = cea.performance(PC, 1.6, 6.0, DFH, fuel_T=T, fuel_p=PC, p_amb_pa=101325.0)
    assert (a.cstar, a.isp_vac, a.tc, a.isp_amb) == pytest.approx((b.cstar, b.isp_vac, b.tc, b.isp_amb), rel=1e-5)


def test_heat_capacity_moves_the_enthalpy():
    s = user(components=[dict(formula="C3H8O", enthalpy=-317020.0, cp=2600.0)]).spec
    assert up.enthalpy(up.decode(s)["comp"][0], 398.15) == pytest.approx(-317020.0 + 2600.0 * 60.096e-3 * 100.0, rel=1e-5)
    hot, cold = (cea.performance(PC, 1.6, 6.0, DFH, fuel=s, fuel_T=T).tc for T in (398.15, 298.15))
    assert 10.0 < hot - cold < 80.0


def test_thermo_record_against_rocketceas_methanol():
    s = user(components=[dict(thermo_name="CH3OH(L)")]).spec
    p = cea.performance(PC, 1.2, 6.0, DFH, fuel=s)
    i, c, t = rocketcea("LOX", "Methanol", 1.2)
    assert (p.isp_vac, p.cstar, p.tc) == pytest.approx((i, c, t), rel=1e-3)
    with pytest.raises(ValidationError, match="similar"):
        user(components=[dict(thermo_name="CH3OH(X)")])


def test_two_component_oxidiser_against_rocketceas_peroxide():
    s = user(components=[dict(thermo_name="H2O2(L)", mass_fraction=0.9), dict(formula="H2O", enthalpy=-285830.0, mass_fraction=0.1)]).spec
    p = cea.performance(PC, 5.0, 6.0, DFH, fuel="RP1", ox=s)
    i, c, t = rocketcea("90_H2O2", "RP1", 5.0)
    assert (p.isp_vac, p.cstar, p.tc) == pytest.approx((i, c, t), rel=3e-3)


def test_card_import():
    text = """
    fuel C2H5OH(L)   C 2 H 6 O 1   wt%=75.
      h,cal=-66326.0  t(k)=298.15      ! two lines
    fuel water H 2 O 1 wt%=25. h,kj=-285.83 t(c)=25.
    """
    c = up.from_card(text)
    assert [round(x["w"], 3) for x in c] == [0.75, 0.25] and c[1]["h"] == pytest.approx(-285830.0) and c[1]["T_ref"] == pytest.approx(298.15)
    a = cea.performance(PC, 1.2, 6.0, DFH, fuel=user(card=text).spec)
    b = cea.performance(PC, 1.2, 6.0, DFH, fuel="ETHANOL:w=0.25")
    assert (a.cstar, a.tc) == pytest.approx((b.cstar, b.tc), rel=2e-4)
    for bad in ("", "C 2 H 6 O 1 wt%=100", "fuel X C 1 H 4 wt%=100. h,cal=-1000.", "fuel NotThere wt%=100."):
        with pytest.raises(ValueError):
            up.from_card(bad)


def test_block_checks():
    ok = dict(formula="C3H8O", enthalpy=-3e5)
    for bad in (dict(), dict(components=[ok], card="x"), dict(components=[dict(ok, mass_fraction=0.5)]), dict(components=[dict(formula="C3H8O")]),
                dict(components=[dict(ok, thermo_name="CH3OH(L)")])):
        with pytest.raises(ValidationError):
            user(**bad)


def _cfg(**op):
    d = yaml.safe_load((ROOT / "configs/example_2kN_30bar_n2o_ethanol.yaml").read_text(encoding="utf-8"))
    d.update(cooling=None, structures=None, transient=None)
    d["operating"].update(dict(oxidizer="LOX", ox_T=None, ox_p=None, fuel="USER", of=1.3), **op)
    return d


def test_engine_with_a_user_fuel(tmp_path):
    from bsep_sim.engine import io
    from bsep_sim.validation import handcalc as H
    u = dict(name="methanol", components=[dict(thermo_name="CH3OH(L)", cp=2530.0)], density=791.0)
    cfg = EngineConfig.model_validate(_cfg(user_fuel=u))
    res = analysis.analyze(EngineConfig.model_validate(cfg.model_dump(mode="json")))          # survives a round trip
    assert any("USER PROPELLANT (fuel): methanol" in f for f in res.flags) and res.summary["thrust_sl"] > 0
    rows = H.engine_checks(res)
    perf = [c for c in rows if c.sim == "Performance"]
    assert len(perf) == 7 and all(c.status != "does not line up" for c in rows)
    from bsep_sim.injector import orifice
    assert orifice.size(res)["elements"][1]["rho"] == 791.0
    r2 = analysis.analyze(EngineConfig.model_validate(_cfg(user_fuel={**u, "density": None})))
    with pytest.raises(ValueError, match="density of methanol"):
        orifice.size(r2)
    p = tmp_path / "u.yaml"
    p.write_text(yaml.safe_dump(cfg.model_dump(mode="json")), encoding="utf-8")
    assert io.load(p).operating.prop == cfg.operating.prop


def test_user_block_goes_with_the_choice():
    with pytest.raises(ValidationError, match="go together"):
        EngineConfig.model_validate(_cfg())
    d = _cfg(user_fuel=dict(name="x", components=[dict(formula="CH4O", enthalpy=-2.4e5)]))
    d["operating"]["fuel"] = "IPA"
    with pytest.raises(ValidationError, match="go together"):
        EngineConfig.model_validate(d)


# --- pairs side by side ---------------------------------------------------------------------------------------

def test_best_mixture_ratio_against_a_fine_scan():
    r = pr.compare(["LOX/IPA", "N2O/IPA"], pc=PC, eps=6.0)["rows"]
    for row, lo in zip(r, (1.6, 5.4)):
        ox = row["pair"].split("/")[0]
        f = lambda x: cea.performance(PC, x, 6.0, DFH, p_amb_pa=101325.0, fuel_T=293.15, fuel_p=PC, ox=ox, ox_T=288.15 if ox == "N2O" else None).isp_amb          # noqa: B023, E731
        scan = {lo + 0.05 * i: f(lo + 0.05 * i) for i in range(26)}
        assert max(scan.values()) <= row["isp_amb_s"] + 1e-3 and abs(max(scan, key=scan.get) - row["of"]) < 0.1
        assert cstar_hand(row["tc_K"], row["mw"], row["gamma"]) == pytest.approx(row["cstar_m_s"], rel=0.03)       # c* from Tc, M and gamma
    rho_o, rho_f, x = 1145.0, 788.0, r[0]["of"]                                                                    # LOx at 90 K, IPA at 293 K
    assert (1 + x) / (x / rho_o + 1 / rho_f) == pytest.approx(r[0]["bulk_density"], rel=0.01)


def test_compare_options_and_errors():
    fixed = pr.compare(["lox/ethanol", "LOX/ETHANOL:w=0.25"], pc=PC, of=1.3, sweep=4)
    a, b = fixed["rows"]
    assert b["tc_K"] > a["tc_K"]                 # O/F counts the water, so at 1.3 the blend is nearer to stoichiometric (1.56 against 2.08)
    best = pr.compare(["LOX/ETHANOL", "LOX/ETHANOL:w=0.25"], pc=PC)["rows"]
    assert best[0]["isp_amb_s"] > best[1]["isp_amb_s"] and best[0]["of"] > best[1]["of"]
    assert a["of"] == b["of"] == 1.3 and b["bulk_density"] != b["bulk_density"] and len(fixed["curves"]["LOX/ETHANOL"]) == 4
    vac = pr.compare(["LOX/IPA"], pc=PC, basis="isp_vac")["rows"][0]
    assert vac["isp_vac_s"] >= pr.compare(["LOX/IPA"], pc=PC)["rows"][0]["isp_vac_s"] - 1e-6
    for bad in (["IPA/LOX"], ["LOX"], []):
        with pytest.raises(ValueError):
            pr.compare(bad)
    with pytest.raises(ValueError, match="outside"):
        pr.best_of(lambda x: type("P", (), dict(isp_amb=x)), 1.0, 2.0)


def test_cli_and_server(capsys, tmp_path):
    from bsep_sim import cli
    from bsep_sim.server import inputs, sim_extra
    d = _cfg(user_fuel=dict(name="methanol", components=[dict(thermo_name="CH3OH(L)")], density=791.0))
    p = tmp_path / "u.yaml"
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["propellants", str(p), "--pairs", "LOX/IPA", "-o", str(tmp_path / "o.csv")]) == 0
    out = capsys.readouterr().out
    assert "LOX/IPA" in out and "LOX/methanol" in out and (tmp_path / "o.csv").read_text(encoding="utf-8").startswith("pair,of")
    assert cli.main(["propellants", "--pairs", "IPA/LOX"]) != 0

    class Ctx:
        def progress(self, *a):
            pass
    r = sim_extra.propellant_compare(EngineConfig.model_validate(d), {"pairs": ["LOX/IPA"], "curve": 3}, Ctx())
    assert [x["pair"] for x in r["rows"]] == ["LOX/IPA", "LOX/methanol"] and r["columns"][0]["key"] == "of"
    for bad in ({"pairs": ["IPA"]}, {"curve": 1}, {"pairs": "LOX/IPA"}):
        with pytest.raises(inputs.InputError):
            sim_extra.propellant_compare(EngineConfig.model_validate(d), bad, Ctx())
