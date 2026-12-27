# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plain orifice sizing for any fluid (docs/models/injector-orifice.md)."""
import json
import math

import pytest

from bsep_sim import cli
from bsep_sim.injector import n2o
from bsep_sim.injector import plain_orifice as po

LB, IN, PSI = 0.45359237, 0.0254, 6894.757293168


@pytest.mark.parametrize("w,rho,dp,cd,area,d,v", [
    # Huzel and Huang, NASA SP-125, Sample Calculation 4-8: lb/s, lb/ft3, psi, Cd -> in2, in, ft/s as printed
    (1941, 71.38, 200, 0.75, 32.4, 0.172, 121),
    (827, 50.45, 200, 0.75, 16.4, 0.122, 144),
    (285.2, 71.38, 160, 0.62, 6.43, None, 89.6)])
def test_huzel_and_huang_sample_calculation_4_8(w, rho, dp, cd, area, d, v):
    o = po.size_orifice((1000 + dp) * PSI, 1000 * PSI, rho=rho * LB / (12 * IN) ** 3, mdot=w * LB,
                        n=1400 if d else 1, cd=cd)
    assert o["area_total"] / IN ** 2 == pytest.approx(area, rel=3e-3)
    assert o["velocity"] / (12 * IN) == pytest.approx(v, rel=4e-3)
    if d:
        assert o["d_hole"] / IN == pytest.approx(d, rel=3e-3)


def test_correlated_cd_hand_calc():
    o = po.size_orifice(40e5, 30e5, rho=998.0, mu=1.0e-3, d=1e-3, n=24, l_over_d=5)
    v = math.sqrt(2 * 10e5 / 998.0)
    cdu = 0.827 - 0.0085 * 5
    re = 998.0 * o["Cd"] * v * 1e-3 / 1.0e-3
    inv = 1 / cdu + 20 * (1 + 2.25 * 5) / re - 0.005 * 5 / (1 + 7.5 * math.log10(0.00015 * re) ** 2)
    assert o["Cd"] == pytest.approx(1 / inv, rel=1e-9)
    assert o["Cd"] == pytest.approx(0.7833, abs=2e-4)
    assert o["mdot"] == pytest.approx(o["Cd"] * 24 * math.pi / 4 * 1e-6 * 998.0 * v, rel=1e-12)
    assert o["mdot"] == pytest.approx(0.6597, rel=1e-3)
    assert any("above the Lichtarowicz fit" in f for f in o["flags"])


def test_ultimate_cd_and_ranges():
    assert po.cd_ultimate(2.0) == pytest.approx(0.810)
    assert po.cd_ultimate(10.0) == pytest.approx(0.742)
    assert po.cd_ultimate(1.7) == 0.81
    assert po.range_flags(5, 1e4) == []
    assert "extrapolated" in po.range_flags(12, 1e4)[0]
    assert "below" in po.range_flags(5, 5)[0]
    with pytest.raises(ValueError, match="thin orifices"):
        po.cd_ultimate(1.0)


def test_mass_flow_and_diameter_are_inverse():
    a = po.size_orifice(40e5, 30e5, fluid="water", T=293.15, mdot=0.5, n=24, l_over_d=4)
    b = po.size_orifice(40e5, 30e5, fluid="water", T=293.15, d=a["d_hole"], n=24, l_over_d=4)
    assert b["mdot"] == pytest.approx(0.5, rel=1e-9) and b["Cd"] == pytest.approx(a["Cd"], rel=1e-9)
    assert a["mdot_hole"] * 24 == pytest.approx(0.5) and a["CdA"] == pytest.approx(a["Cd"] * a["area_total"])
    assert a["rho"] == pytest.approx(999.5, abs=1.5) and a["regime"] == "liquid"


def test_cavitating_flow_uses_nurick_and_ignores_back_pressure():
    a = po.size_orifice(30e5, 1e5, fluid="water", T=293.15, d=1e-3, l_over_d=5)
    K = (30e5 - a["p_vap"]) / 29e5
    assert a["cavitating"] and a["K"] == pytest.approx(K)
    assert a["Cd"] == pytest.approx(0.62 * math.sqrt(K))
    b = po.size_orifice(30e5, 0.5e5, fluid="water", T=293.15, d=1e-3, l_over_d=5)
    assert b["mdot"] == pytest.approx(a["mdot"], rel=1e-9)         # Cc sqrt(K) sqrt(dP) depends on p1 - pv only


def test_input_cd_below_inception_is_flagged_not_changed():
    o = po.size_orifice(30e5, 1e5, fluid="water", T=293.15, d=1e-3, cd=0.8)
    assert o["Cd"] == 0.8 and any("cavitation is expected" in f for f in o["flags"])


def test_choked_and_subsonic_gas_against_ideal_gas():
    R, k, T, p1 = 296.8, 1.4, 293.15, 10e5
    o = po.size_orifice(p1, 1e5, fluid="Nitrogen", T=T, d=1e-3, cd=1.0)
    ideal = p1 * math.sqrt(k / (R * T)) * (2 / (k + 1)) ** ((k + 1) / (2 * (k - 1)))
    assert o["choked"] and o["regime"] == "gas" and o["G"] == pytest.approx(ideal, rel=6e-3)
    s = po.size_orifice(p1, 9e5, fluid="Nitrogen", T=T, d=1e-3, cd=1.0)
    ideal = p1 / math.sqrt(R * T) * math.sqrt(2 * k / (k - 1) * (0.9 ** (2 / k) - 0.9 ** ((k + 1) / k)))
    assert not s["choked"] and s["G"] == pytest.approx(ideal, rel=6e-3)


def test_named_fluids_and_states():
    ipa = po.size_orifice(40e5, 30e5, fluid="IPA", T=293.15, mdot=0.2, n=12, l_over_d=4)
    assert ipa["rho"] == pytest.approx(786, abs=6) and ipa["p_vap"] < 1e4
    lox = po.size_orifice(40e5, 30e5, fluid="LOX", T=92.0, mdot=0.5, n=24, cd=0.7)
    assert lox["regime"] == "liquid" and 1100 < lox["rho"] < 1160
    gox = po.size_orifice(40e5, 30e5, fluid="GOX", T=290.0, mdot=0.1, cd=0.8)
    assert gox["regime"] == "gas"


def test_n2o_uses_the_two_phase_model():
    o = po.size_orifice(40e5, 30e5, fluid="N2O", T=288.15, mdot=0.6, n=24, cd=0.66)
    s = n2o.size(0.6, 288.15, 40e5, 30e5, 0.66, 24, boil=True)
    assert o["d_hole"] == pytest.approx(s["d_hole"])
    with pytest.raises(ValueError, match="give Cd for N2O"):
        po.size_orifice(40e5, 30e5, fluid="N2O", T=288.15, mdot=0.6, l_over_d=4)


@pytest.mark.parametrize("kw,match", [
    (dict(fluid="water", T=293.0, cd=0.7), "exactly one of the mass flow"),
    (dict(fluid="water", T=293.0, mdot=1.0), "exactly one of Cd"),
    (dict(fluid="water", T=293.0, mdot=1.0, cd=1.2), "at most 1"),
    (dict(fluid="water", T=293.0, mdot=-1.0, cd=0.7), "mass flow must be > 0"),
    (dict(fluid="water", T=293.0, mdot=1.0, cd=0.7, n=0), "hole count"),
    (dict(fluid="water", T=600.0, mdot=1.0, l_over_d=4), "for liquids"),
    (dict(fluid="unobtainium", T=293.0, mdot=1.0, cd=0.7), "unknown fluid"),
    (dict(mdot=1.0, cd=0.7), "fluid name with T")])
def test_bad_inputs(kw, match):
    with pytest.raises(ValueError, match=match):
        po.size_orifice(40e5, 30e5, **kw)


@pytest.mark.parametrize("fluid,T,p1,p2,constant_k_over_real", [
    ("CO2", 310.0, 100e5, 60e5, 1.137), ("N2", 140.0, 60e5, 20e5, 1.131), ("methane", 220.0, 80e5, 30e5, 1.060),
    ("N2", 300.0, 20e5, 1e5, 1.002)])
def test_gas_near_the_critical_point_follows_the_real_isentrope(fluid, T, p1, p2, constant_k_over_real):
    """Against the largest rho sqrt(2 dh) of a fine pressure sweep written here, and the size of the error that the closed form
    with a constant exponent makes at the same state."""
    import CoolProp.CoolProp as CP
    name = {"methane": "Methane"}.get(fluid, fluid)
    h0, s0 = (CP.PropsSI(k, "T", T, "P", p1, name) for k in ("Hmass", "Smass"))
    G = max(CP.PropsSI("Dmass", "P", p, "Smass", s0, name) * math.sqrt(2 * (h0 - CP.PropsSI("Hmass", "P", p, "Smass", s0, name)))
            for p in [p2 + (0.999 * p1 - p2) * i / 3000 for i in range(3001)])
    o = po.size_orifice(p1, p2, fluid=fluid, T=T, d=1e-3, cd=1.0)
    assert -1e-8 < o["G"] / G - 1 < 1e-4                         # the sweep can only miss the peak from below
    st = po.properties(fluid, T, p1)
    assert po.gas_flux(p1, p2, st["rho"], st["kappa"])[0] / G == pytest.approx(constant_k_over_real, abs=2e-3)
    assert any("UNVALIDATED" in f for f in o["flags"])


@pytest.mark.parametrize("p1", [30e5, 60e5])
def test_choked_flow_needs_no_properties_below_the_throat(p1):
    """CO2 has no fluid properties at 1 bar on this isentrope, and the throat is far above that. The flow equals the flow to a
    back pressure that is still in range."""
    a, b = (po.size_orifice(p1, p2, fluid="CO2", T=300.0, d=1e-3, cd=0.8) for p2 in (1e5, 0.3 * p1))
    assert a["choked"] and b["choked"] and a["mdot"] == pytest.approx(b["mdot"], rel=1e-6)


def test_a_throat_at_the_critical_pressure_is_solved():
    a, b = (po.size_orifice(p1, 30e5, fluid="GOX", T=163.96, d=1e-3, cd=0.8)["mdot"] for p1 in (72.6126e5, 72.7e5))
    assert b / a == pytest.approx(1.0, abs=5e-3)


@pytest.mark.parametrize("p2", [1.0, 29.0])
def test_gas_result_is_written_as_json(tmp_path, p2):
    from bsep_sim import cli
    path = tmp_path / "o.json"
    assert not cli.main(["orifice", "--fluid", "N2", "--T", "293", "--p-up", "30", "--p-down", str(p2), "--d", "1", "--cd", "0.8",
                         "--json", str(path)])
    assert json.loads(path.read_text(encoding="utf-8"))["choked"] is (p2 == 1.0)


def test_long_tubes_are_refused_with_a_reason():
    with pytest.raises(ValueError, match="twice the range"):
        po.size_orifice(20e5, 10e5, rho=800.0, mu=1e-3, mdot=0.01, l_over_d=100)
    assert any("UNVALIDATED" in f for f in po.size_orifice(20e5, 10e5, rho=800.0, mu=1e-3, mdot=0.01, l_over_d=5)["flags"])


def test_pressures_must_fall():
    with pytest.raises(ValueError, match="upstream > downstream"):
        po.size_orifice(30e5, 30e5, fluid="water", T=293.0, mdot=1.0, cd=0.7)


def test_cli(tmp_path, capsys):
    out = tmp_path / "o.json"
    rc = cli.main(["orifice", "--fluid", "water", "--T", "293.15", "--p-up", "40", "--dp", "10", "--mdot", "0.5",
                   "--n", "24", "--l-over-d", "5", "--json", str(out)])
    assert rc == 0 and "hole diameter" in capsys.readouterr().out
    assert json.loads(out.read_text(encoding="utf-8"))["d_hole"] == pytest.approx(0.87e-3, rel=0.01)
    assert cli.main(["orifice", "--fluid", "water", "--p-up", "40", "--dp", "10", "--mdot", "0.5", "--cd", "0.7"]) != 0


def test_server_task():
    from bsep_sim.server import inputs, tier3
    r = tier3.TASKS["orifice"](None, dict(fluid="water", T=293.15, p_up=40e5, p_down=30e5, mdot=0.5, n=24, cd=0.7), None)
    assert r["task"] == "orifice" and r["d_hole"] > 0
    json.dumps(r, allow_nan=False)
    for bad in (dict(fluid="water"), dict(p_up=1e6, p_down=1e5, pc=1.0), dict(p_up="40", p_down=30e5)):
        with pytest.raises(inputs.InputError):
            tier3.TASKS["orifice"](None, bad, None)
