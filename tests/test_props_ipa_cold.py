# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""2-propanol from 255 to 280 K (bsep_sim/props/ipa.py, docs/models/props-ipa.md). The comparisons use sources that are not in the model."""
import math
from pathlib import Path

import pytest

from bsep_sim.props import ipa, ipa_transport as tr

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
R = 8.314472


@pytest.mark.parametrize("p", [1e5, 60e5, 150e5])
def test_nothing_steps_at_280(p):
    a, b = ipa.state_Tp(280.0 - 1e-6, p), ipa.state_Tp(280.0, p)
    for k in ("rho", "h", "s", "cp", "u"):
        assert getattr(a, k) == pytest.approx(getattr(b, k), rel=1e-7), k
    assert (a.cv, a.w) == pytest.approx((b.cv, b.w), rel=1e-5)
    assert tr.liquid_viscosity(280.0 - 1e-6, p) == pytest.approx(tr.liquid_viscosity(280.0, p), rel=1e-6)
    assert tr.liquid_conductivity(280.0 - 1e-6, p) == pytest.approx(tr.liquid_conductivity(280.0, p), rel=1e-6)


def test_measured_points_below_280():
    """Kerscher et al. 2024: density at 278.15 K and 1 bar (stated error 0.06 %), viscosity of the boiling liquid at 273.15 K (1.6 %)."""
    assert ipa.state_Tp(278.15, 1e5).rho == pytest.approx(797.37, rel=0.002)                      # +0.16 %
    assert tr.liquid_viscosity(273.15, 1e5) == pytest.approx(4.625e-3, rel=0.06)                    # +5.5 %, too thick, so friction and wall temperature come out high


def test_heat_to_warm_by_hand():
    """Heat from 255 to 280 K with the heat capacity of the critically reviewed monograph of Zabransky et al. (1996): R (A1 + A2 t + A3 t^2 + A4 t^3), t = T/100, in two
    pieces that meet at 270 K. Integrated by hand, piece by piece."""
    F = lambda a, T: R * 100 * sum(c * (T / 100) ** (i + 1) / (i + 1) for i, c in enumerate(a)) / 60.096e-3                          # noqa: E731
    lo, hi = (-11.2427, 32.7459, -15.5078, 2.65121), (112.266, -104.486, 35.319, -3.6237)
    want = F(lo, 270) - F(lo, 255) + F(hi, 280) - F(hi, 270)
    got = ipa.state_Tp(280.0, 1e5).h - ipa.state_Tp(255.0, 1e5).h
    assert want == pytest.approx(56e3, rel=0.02) and got == pytest.approx(want, rel=0.01)


def test_enthalpy_and_heat_capacity_agree():
    for T in (256.0, 268.0, 279.0):
        a, b = ipa.state_Tp(T - 0.5, 50e5), ipa.state_Tp(T + 0.5, 50e5)
        assert b.h - a.h == pytest.approx(ipa.state_Tp(T, 50e5).cp, rel=1e-5) and b.s - a.s == pytest.approx(ipa.state_Tp(T, 50e5).cp / T, rel=1e-5)


def test_change_with_temperature_against_a_second_handbook():
    """VDI Heat Atlas (2010) equations for the boiling liquid, as a ratio to 280 K."""
    def rho(T):
        x = 1 - T / 508.25
        return 273 + 865.9165 * x ** 0.35 - 744.0943 * x ** (2 / 3) + 975.9052 * x - 381.1278 * x ** (4 / 3)

    def mu(T):
        x = (580.414 - T) / (T + 62.691)
        return 7.42e-6 * math.exp(3.07172 * x ** (1 / 3) + 3.84587 * x ** (4 / 3))
    k = lambda T: 0.2028 - 2.238e-4 * T - 3.1e-8 * T ** 2 + 8.3e-11 * T ** 3 - 6.9e-14 * T ** 4                                    # noqa: E731
    for T in (255.0, 265.0, 275.0):
        assert ipa.density(T, 1e5) / ipa.density(280.0, 1e5) == pytest.approx(rho(T) / rho(280.0), rel=0.003)
        assert tr.liquid_viscosity(T, 1e5) / tr.liquid_viscosity(280.0, 1e5) == pytest.approx(mu(T) / mu(280.0), rel=0.02)
        assert tr.liquid_conductivity(T, 1e5) / tr.liquid_conductivity(280.0, 1e5) == pytest.approx(k(T) / k(280.0), rel=0.005)


def test_vapour_pressure_of_the_equation_carried_on():
    """McGarry (1983), a Wagner equation for 250 to 508.3 K."""
    for T in (255.0, 265.0, 275.0):
        x = 1 - T / 508.3
        want = 4742440 * math.exp((-8.16927 * x - 0.0943213 * x ** 1.5 - 8.1004 * x ** 3 + 7.85 * x ** 6) / (T / 508.3))
        assert ipa.saturation(T)[0] == pytest.approx(want, rel=0.04)


def test_colder_than_held_says_what_to_do():
    from bsep_sim.heat import regen
    for f in (lambda: ipa.state_Tp(250.0, 1e5), lambda: ipa.density(250.0, 1e5), lambda: ipa.saturation(250.0)):
        with pytest.raises(ValueError, match=r"start at 255 K \(-18.15 degC\).*Warm the fuel"):
            f()
    c = regen.IPACoolant()
    assert ipa.COLD_NOTE not in c.flags
    s = c.state_Tp(260.0, 60e5)
    assert ipa.COLD_NOTE in c.flags and c.extrapolated_calls == 0
    assert c.state_ph(60e5, s.h).T == pytest.approx(260.0, abs=1e-6) and s.rho == pytest.approx(ipa.state_Tp(260.0, 60e5).rho, rel=1e-9)
    with pytest.raises(ValueError, match="the coolant is colder than the property data"):
        c.state_ph(60e5, ipa.state_Tp(255.0, 60e5).h - 5e3)


def test_the_feed_line_uses_the_checked_viscosity():
    """It used the Chung method, which is 29 % low at 293 K. Measured: Kerscher et al. 2024, 2.41 mPa s at 293.16 K."""
    from bsep_sim.feed import losses as L
    assert L.liquid("IPA", 293.16, 1e5).mu == pytest.approx(2.41e-3, rel=0.03)
    assert L.liquid("IPA", 273.15, 1e5).mu == pytest.approx(4.625e-3, rel=0.06)


def test_a_fire_on_a_cold_day():
    from bsep_sim.engine import offdesign as od
    hw = od.load_hardware(DEMO)
    f = lambda T: od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2, burn=5.0, fuel_T=T), fast=True, suggest_backpressure=False)                    # noqa: E731
    warm, cold, low = f(293.15), f(265.0), f(250.0)
    assert cold.ok and any("below 280 K" in x and "265.0 K" in x for x in cold.flags) and not any("below 280 K" in x for x in warm.flags)
    q = lambda p, T: p.performance["mdot_fuel"] * (ipa.state_Tp(p.coolant["T_out"], p.coolant["p_out"]).h - ipa.state_Tp(T, p.coolant["p_in"]).h)     # noqa: E731
    assert cold.coolant["T_out"] < warm.coolant["T_out"] and q(cold, 265.0) == pytest.approx(cold.coolant["Q"], rel=0.02)                            # heat taken up is heat given off
    assert not low.ok and "Warm the fuel" in low.infeasible and "saturation" not in low.infeasible


def test_the_hand_check_of_an_unsolved_fire_is_not_a_pass():
    js = (ROOT / "bsep_sim/web/cae/js/test_fire.js").read_text(encoding="utf-8")
    assert "const has = isNum(r[1]) && isNum(r[2]) && r[2] !== 0" in js and "!has ? GL.need + '<span>Not checked</span>'" in js


LIMIT = -18.15 + 273.15                             # K, 254.99999999999997 in floating point


def test_shut_in_and_not_warmed_keeps_its_pressure():
    """The density below 280 K is joined, so the pressure has to come from the same model."""
    from bsep_sim.feed import relief, trapped
    from bsep_sim.structures import survival as sv
    f = relief.fluid("IPA")
    for T in (LIMIT, 255.0, 265.0, 279.99, 280.0, 293.15):
        assert ipa.liquid_pressure(T, ipa.density(T, 60e5)) == pytest.approx(60e5, rel=1e-6)
        assert trapped.pressure(f, T, 60e5, T) == pytest.approx(60e5, rel=1e-5) and sv.trapped_pressure(T, 60e5, T) == pytest.approx(60e5, rel=1e-5)
    for T in (255.0, 279.7):                         # first-order rise from the density alone, also across 280 K
        a, b, c = ipa.density(T, 60e5), ipa.density(T + 0.5, 60e5), ipa.density(T, 70e5)
        assert sv.trapped_pressure(T, 60e5, T + 0.5) - 60e5 == pytest.approx((a - b) / (c - a) * 10e5, rel=0.03)


@pytest.mark.parametrize("T", [LIMIT, 265.0])
def test_a_cold_shut_in_segment(T):
    from bsep_sim.feed import trapped
    from bsep_sim.feed.spec import Trapped
    seg = lambda T_env: Trapped(name="line", side="fuel", volume=1e-4, p=60e5, limit=90e5, T_env=T_env, relief=80e5, heat=10.0)                       # noqa: E731
    o, warm = trapped.assess(seg(300.0), "IPA", T), trapped.assess(seg(320.0), "IPA", 293.15)
    assert 60e5 + o["rate"] * o["rise_limit"] == pytest.approx(90e5, rel=0.03)
    assert any(ipa.COLD_NOTE in x for x in o["flags"]) and not any(ipa.COLD_NOTE in x for x in warm["flags"])


def test_the_lowest_temperature_written_in_degC():
    from bsep_sim.engine import hardware, offdesign as od
    from bsep_sim.heat import regen
    assert LIMIT < 255.0
    want = ipa.state_Tp(255.0, 60e5)
    assert ipa.state_Tp(LIMIT, 60e5) == want == ipa.state_Tp(LIMIT, 60e5, allow_extrapolation=True) and hardware.density("IPA", LIMIT, 60e5) == want.rho
    assert tr.liquid_viscosity(LIMIT, 60e5) == tr.liquid_viscosity(255.0, 60e5) and tr.liquid_conductivity(LIMIT, 60e5) == tr.liquid_conductivity(255.0, 60e5)
    for c in (regen.IPACoolant(), regen.IPATableCoolant(), od.IPATableWide()):
        s = c.state_Tp(LIMIT, 60e5)
        assert s.rho == pytest.approx(want.rho, rel=1e-6) and s.h == pytest.approx(want.h, abs=1.0) and ipa.COLD_NOTE in c.flags
        assert c.state_ph(60e5, s.h).T == pytest.approx(255.0, abs=1e-6)


def test_the_cold_note_reaches_every_page_of_a_test_day(tmp_path, monkeypatch):
    from bsep_sim.data import live
    from bsep_sim.engine import offdesign as od
    hw = od.load_hardware(DEMO)
    has = lambda xs: any(x.startswith(ipa.COLD_NOTE) for x in xs)                                                       # noqa: E731
    fires = [od.FireSetting(label=n, pc=40e5, of=1.2, burn=5.0, fuel_T=T) for n, T in (("warm", 293.15), ("cold", 265.0), ("too cold", 250.0))]
    assert has(live.expect(hw, fires[1]).flags) and not has(live.expect(hw, fires[0]).flags)
    plan, warm = od.plan_fires(hw, fires, {"as published": 1.0}, workers=1), od.plan_fires(hw, fires[:1], {"as published": 1.0}, workers=1)
    assert has(plan.notes) and not has(warm.notes) and [("cold_fuel_note" in r) for r in plan.rows()] == [False, True, False]
    assert ipa.COLD_NOTE in plan.to_html(tmp_path / "p.html").read_text(encoding="utf-8") and ipa.COLD_NOTE in plan.to_csv(tmp_path / "p.csv").read_text(encoding="utf-8")
    # the map says it, and one solved before the cold model changed is not taken from the cache
    keys = []
    monkeypatch.setattr(od, "hashlib_sha", lambda s: keys.append(s) or "x")
    monkeypatch.setattr(od, "CACHE_DIR", tmp_path)
    grid = lambda T: od.envelope_grid(hw, [38e5, 40e5], [1.1, 1.2], dict(fuel_T=T), workers=1)                          # noqa: E731
    g = grid(265.0)
    assert has(od.envelope_map(g, hw, n_pc=3, n_of=3).notes)
    grid(293.15)
    assert [k for k in keys if "joined at 280 K" in k] == keys[:1] and len(keys) == 2
