# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Start and stop on the feed lines, and liquid shut in between valves, against closed forms and separate balances."""
import copy
import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.engine import io
from bsep_sim.feed import gas as G
from bsep_sim.feed import losses as L
from bsep_sim.feed import relief as R
from bsep_sim.feed import transient as X
from bsep_sim.feed import trapped as Y
from bsep_sim.feed.example import EXAMPLE
from bsep_sim.feed.spec import FeedSystem, Trapped

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
BAR = 1e5
C = 1481.0
WATER = L.Liquid("water", 293.15, 998.2, 1.002e-3, 2339.0)


def line(parts, valve, m=0.6, k_engine=0.0, tank=50 * BAR, reaches=20, smooth=True):
    d = copy.deepcopy(EXAMPLE["fuel"])
    d["tank"].update(p=tank, head=0.0)
    d["line"] = parts
    fs = FeedSystem(**{**copy.deepcopy(EXAMPLE), "fuel": d})
    ln = X.Line(fs.fuel, WATER, m, k_engine, 9.80665, valve, C)
    if smooth:
        for q in ln.pipes:
            q.R = 0.0
    dt, err = X.time_step([ln], reaches)
    ln.grid(dt)
    return ln, dt, err


def test_wave_speed_in_an_elastic_pipe():
    """1/a^2 = rho (1/K + D (1 - nu^2) / (E e)): compressibility of the liquid and hoop growth of the wall, added."""
    a = X.wave_speed(C, 998.2, 0.0157, 1.65e-3, 193e9, 0.29)
    hand = 1.0 / math.sqrt(998.2 * (1.0 / (998.2 * C * C) + 0.0157 * (1 - 0.29 ** 2) / (193e9 * 1.65e-3)))
    assert a == pytest.approx(hand, rel=1e-12) and a < C and X.wave_speed(C, 998.2) == C


def test_sudden_closure_is_joukowsky_with_period_4L_over_a():
    ln, dt, _ = line([dict(kind="pipe", d=0.0157, length=5.0), dict(kind="valve", type="ball", d=0.0157)], 1)
    ln.steady(50 * BAR, 0.6)
    ln.tau, p = 0.0, []
    n = round(4 * 5.0 / C / dt)
    for _ in range(2 * n):
        ln.step(50 * BAR, 1 * BAR)
        p.append(ln.pipes[0].p[-1])
    p = np.array(p)
    v = 0.6 / (998.2 * L.area(0.0157))
    assert p[5] - 50 * BAR == pytest.approx(998.2 * C * v, rel=1e-9)               # rho a v
    assert p[n // 4] == pytest.approx(p[5]) and p[n // 2 + 5] == pytest.approx(max(100 * BAR - p[5], 2339.0), rel=1e-6)
    assert p[n + 5] == pytest.approx(p[5], rel=1e-6)                               # back after 4 L / a


def test_opening_follows_the_rigid_column():
    """Long line, small waves: dm/dt = (A / L)(p0 - k m^2) has the solution m = m1 tanh(t / T), T = L m1 / (A p0)."""
    k = 1.0e4                                                                     # engine loss, Pa/(kg/s)^2
    ln, dt, _ = line([dict(kind="pipe", d=0.05, length=5.0), dict(kind="valve", type="ball", d=0.05), dict(kind="pipe", d=0.05, length=5.0)], 1, k_engine=k)
    ln.kv = 0.0
    p0 = 2 * BAR
    ln.rest(p0)
    ln.tau, ln.primed = 1.0, True
    for q in ln.pipes[1:]:
        q.p, q.m = np.full(q.n + 1, 0.0), np.zeros(q.n + 1)
    ln.pipes[0].p[:] = p0
    ln.liq = L.Liquid("water", 293.15, 998.2, 1.0e-3, -1e9)
    m1 = math.sqrt(p0 / k)
    T = 10.0 / L.area(0.05) * m1 / p0
    out = np.array([ln.step(p0, 0.0) for _ in range(int(3 * T / dt))])
    t = (np.arange(len(out)) + 1) * dt
    assert T > 10 * 10.0 / C                                                      # the wave travel time is short against T
    w = round(2 * 10.0 / C / dt)
    mean = np.convolve(out, np.ones(w) / w, "valid")                              # average over one wave trip
    assert np.abs(mean - m1 * np.tanh(t[w // 2:w // 2 + len(mean)] / T)).max() < 0.03 * m1


def test_filling_takes_volume_over_flow_and_ends_in_a_spike():
    """A large valve loss sets the filling flow. When the liquid reaches the closed-off end the pressure rises by a / A times the flow it loses."""
    ln, dt, _ = line([dict(kind="pipe", d=0.0157, length=1.0), dict(kind="valve", type="ball", d=0.0157), dict(kind="pipe", d=0.0157, length=1.0)], 1, k_engine=1e9)
    ln.kv = 2e7
    ln.rest(50 * BAR)
    ln.tau, t, V = 1.0, 0.0, L.area(0.0157) * 1.0
    while not ln.primed:
        m = ln.step(50 * BAR, 1 * BAR)
        ln.fill(m, dt, V, 1 * BAR)
        t += dt
    m_fill = math.sqrt(49 * BAR / 2e7)
    assert m == pytest.approx(m_fill, rel=0.01)
    assert t == pytest.approx(V * 998.2 / m_fill, rel=0.02)
    out = ln.step(50 * BAR, 1 * BAR)
    q = ln.pipes[1]
    assert q.p[-1] - 1 * BAR == pytest.approx(C / L.area(0.0157) * (m - out), rel=5e-3)


# O/F, bar: 10.5375 g of IPA and LOx at chemical equilibrium in 549.1 cm3, the energy of the liquids kept (Cantera 3.1, GRI-Mech 3.0 products). Run once, outside the package
UV = [(0.7, 160.2), (0.967467, 228.2), (1.2, 262.9), (1.8, 273.5), (3.6, 217.6)]


@pytest.mark.parametrize("of, exact", UV)
def test_the_hard_start_pressure_is_not_below_equilibrium_at_constant_volume(of, exact):
    RT, g = X.burnt_gas(40e5, of, 6.0, "chao_rossini_1965", fuel_T=293.15)
    assert 0.0 <= X.ignition_pressure(0.0105375, RT, g, 0.5491055e-3, 0.0) / (exact * BAR) - 1.0 < 0.06


def test_ignition_pressure_is_the_perfect_gas_at_constant_volume():
    g, R, Tc, V, m = 1.2, 380.0, 3000.0, 6e-4, 2e-3
    assert X.ignition_pressure(m, R * Tc, g, V, 1e5) == pytest.approx(1e5 + m * R * (g * Tc) / V, rel=1e-12)
    assert X.burnable(10.0, 100.0) == (pytest.approx(46.0), 3.6) and X.burnable(10.0, 0.0) == (0.0, None)
    assert X.burnable(10.0, 12.0)[0] == pytest.approx(22.0)


# --- shut-in liquid -----------------------------------------------------------------------------------------------------------

def seg(**k):
    return Trapped(**{**dict(side="fuel", volume=1e-4, p=50 * BAR, limit=100 * BAR, T_env=320.0), **k})


def test_shut_in_ipa_agrees_with_the_jacket_routine_and_the_first_order_rise():
    from bsep_sim.structures.survival import trapped_pressure
    o = Y.assess(seg(heat=10.0), "IPA", 293.15)
    assert Y.pressure(Y.fluid("IPA"), 293.15, 50 * BAR, 297.0) == pytest.approx(trapped_pressure(293.15, 50 * BAR, 297.0), rel=1e-4)
    assert o["rise_limit"] == pytest.approx(50 * BAR / o["rate"], rel=0.02)       # beta / kappa
    assert o["time_limit"] == pytest.approx(o["heat_limit"] / 10.0) and any("no relief" in f for f in o["flags"])


def test_wall_growth_and_gas_cushion_lower_the_pressure():
    f = Y.fluid("IPA")
    stiff = Y.pressure(f, 293.15, 50 * BAR, 297.0)
    pipe = dict(d=0.02, wall=0.5e-3, E=70e9, nu=0.33, alpha=23e-6)
    soft = Y.pressure(f, 293.15, 50 * BAR, 297.0, **pipe)
    rho, _, _ = f.pT(293.15, 50 * BAR)
    kappa = (f.pT(293.15, 60 * BAR)[0] / rho - 1) / 10e5
    beta = Y.expansion(f, 293.15, 50 * BAR)
    hand = (beta - 3 * 23e-6) * 3.85 / (kappa + 0.02 / (70e9 * 0.5e-3) * (1.25 - 0.33))
    assert soft < stiff and soft - 50 * BAR == pytest.approx(hand, rel=0.03)
    p = Y.pressure(f, 293.15, 50 * BAR, 320.0, gas_fraction=0.05)                  # gas squeezed into what the liquid leaves
    left = 1.0 - 0.95 * rho / f.pT(320.0, p)[0]
    assert p == pytest.approx(50 * BAR * 0.05 / left * 320.0 / 293.15, rel=1e-3) and p < 200 * BAR


def test_relief_flow_from_a_mass_and_energy_balance():
    """Hold a fixed volume at p_set over a small warming: the mass lost and the heat used, from the property tables alone."""
    f, p, V, dT = Y.fluid("LOX"), 70 * BAR, 1.2e-4, 0.02
    for T in (92.0, 140.0, 200.0):
        (r1, u1, _), (r2, u2, _) = f.pT(T, p), f.pT(T + dT, p)
        dm = V * (r1 - r2)
        h = 0.5 * (u1 + p / r1 + u2 + p / r2)
        Q = V * (r2 * u2 - r1 * u1) + dm * h
        o = Y.relief(f, T, T, p, 200.0, BAR)
        assert o["flow"] == pytest.approx(200.0 * dm / Q, rel=2e-3)
    warm = Y.relief(f, 90.17, 300.0, p, 200.0, BAR)
    assert warm["cda_needed"] > 3 * warm["cda_start"] and warm["T_worst"] > 120


def test_boiling_relief_and_mass_flux():
    import CoolProp.CoolProp as CP
    f, p = Y.fluid("LOX"), 20 * BAR
    o = Y.relief(f, 90.17, 300.0, p, 200.0, BAR)
    assert o["state"].startswith("boiling") and o["T_worst"] == pytest.approx(CP.PropsSI("T", "P", p, "Q", 0, "Oxygen"))
    g = 1.4                                                                       # near-ideal gas: the scan must give the choked flux
    ideal = 2 * BAR * math.sqrt(g / (G.R_U / G.MOLAR["N2"] * 300.0)) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))
    assert R.flux(R.CoolPropFluid("Nitrogen"), 2 * BAR, 0.5 * BAR, T=300.0) == pytest.approx(ideal, rel=5e-3)


def _cp_flux(name, p1, p2, k, v):
    """The same flux from CoolProp's own pressure-entropy flash."""
    import CoolProp.CoolProp as CP
    h0, s0 = CP.PropsSI("H", "P", p1, k, v, name), CP.PropsSI("S", "P", p1, k, v, name)
    best = 0.0
    for p in np.linspace(p2, 0.995 * p1, 150):
        try:
            h, r = CP.PropsSI("H", "P", p, "S", s0, name), CP.PropsSI("D", "P", p, "S", s0, name)
        except ValueError:                                                         # the flash fails here and there for ethanol
            continue
        best = max(best, r * math.sqrt(max(2.0 * (h0 - h), 0.0)))
    return best


@pytest.mark.parametrize("fluid,name,p,k,v", [("LOX", "Oxygen", 70, "T", 150.0), ("LOX", "Oxygen", 20, "Q", 0.0), ("LOX", "Oxygen", 20, "Q", 0.3), ("LOX", "Oxygen", 20, "Q", 1.0),
                                              ("ETHANOL", "Ethanol", 30, "T", 440.0), ("ETHANOL", "Ethanol", 30, "Q", 0.0), ("METHANE", "Methane", 30, "T", 150.0)])
def test_flashing_flux_against_the_coolprop_flash(fluid, name, p, k, v):
    g = R.flux(Y.fluid(fluid), p * BAR, BAR, **{"T" if k == "T" else "x": v})
    assert g == pytest.approx(_cp_flux(name, p * BAR, BAR, k, v), rel=0.01)


def test_boiling_ipa_relief():
    """IPA at 20 bar, relief at 30 bar, surroundings at 550 K, 200 W. It boils at 481 K, and liquid that reaches the valve flashes in it."""
    f, p, Q = Y.fluid("IPA"), 30 * BAR, 200.0
    o = Y.assess(seg(p=20 * BAR, relief=p, heat=Q, T_env=550.0, limit=100 * BAR), "IPA", 293.15)["relief"]
    T, rl, hl, _, rv, hv, _ = f.sat(p)
    # flow: a volume of boiling liquid and vapour at p takes in heat and loses liquid only, so the vapour made fills the volume the liquid leaves
    dv = 1e-6                                                                      # m3 of liquid replaced by vapour, in a fixed volume
    lost = dv * (rl - rv)                                                          # mass that left
    heat = dv * (rv * (hv - p / rv) - rl * (hl - p / rl)) + lost * hl              # rise of internal energy plus the enthalpy that left
    assert o["state"] == "boiling, liquid leaves" and o["T_worst"] == pytest.approx(T, abs=0.01)
    assert o["flow"] == pytest.approx(Q * lost / heat, rel=0.01)
    # flux: equilibrium-rate estimate for a saturated liquid
    cp = f.pT(T - 0.5, p)[2]
    ere = (hv - hl) / (1 / rv - 1 / rl) / math.sqrt(T * cp)
    assert o["flow"] / o["cda_needed"] == pytest.approx(ere, rel=0.25)
    single = Q * lost / heat / math.sqrt(2 * rl * (p - 101325.0))
    assert o["cda_needed"] > 3 * single > 3 * 0.07e-6                              # flashing asks for several times the area of plain liquid
    assert {c["state"].split(",")[0] for c in o["cases"]} == {"liquid", "boiling", "vapour"}
    hot = Y.assess(seg(p=20 * BAR, relief=p, heat=Q, T_env=450.0, limit=100 * BAR), "IPA", 293.15)["relief"]
    v = f.p_sat(450.0)                                                             # below boiling the flash limits the flow to about what the vapour pressure lets through
    assert hot["T_worst"] == pytest.approx(450.0) and hot["flow"] / hot["cda_needed"] == pytest.approx(math.sqrt(2 * f.pT(450.0, p)[0] * (p - v)), rel=0.05)


@pytest.mark.parametrize("T_env", [400.0, 450.0, 550.0])
def test_ethanol_relief_is_sized(T_env):
    o = Y.assess(seg(p=20 * BAR, relief=30 * BAR, heat=200.0, T_env=T_env), "ETHANOL", 293.15)
    assert o["relief"]["cda_needed"] > 0 and (T_env < 473) == o["relief"]["state"].startswith("liquid")


def test_a_relief_that_is_not_checked_says_so():
    def flags(fluid="IPA", T0=293.15, **k):
        o = Y.assess(seg(**{**dict(p=20 * BAR, relief=30 * BAR, relief_cda=1e-15, heat=200.0), **k}), fluid, T0)
        return o, [x for x in o["flags"] if x.startswith("NOT CHECKED")]
    o, f = flags(heat=None)
    assert "relief" not in o and o["relief_missing"] and any("relief valve is not sized" in x for x in f)
    o, f = flags(T_env=700.0)
    assert "relief" not in o and any("property model ends" in x for x in f) and any("nothing above" in x for x in f)
    o, f = flags(relief=47 * BAR, T_env=550.0)
    assert "relief" not in o and any("critical pressure" in x for x in f)
    o, f = flags(relief_cda=None)
    assert o["relief"]["cda_needed"] > 0 and any("no relief area is entered" in x for x in f)
    o, f = flags()
    assert not f and any("it needs" in x for x in o["flags"])
    assert any("at or below" in x for x in flags(relief=15 * BAR)[0]["flags"])


def test_pressure_is_never_below_the_vapour_pressure():
    f = Y.fluid("IPA")
    assert Y.pressure(f, 293.15, 2 * BAR, 440.0, 0.5) >= f.p_sat(440.0)


def test_segment_inputs():
    with pytest.raises(ValueError):
        seg(limit=40 * BAR)
    with pytest.raises(ValueError):
        seg(wall=1e-3)
    o = Y.assess(seg(relief=110 * BAR, heat=10.0, relief_cda=1e-12), "IPA", 293.15)
    assert any("at or above" in f for f in o["flags"]) and any("it needs" in f for f in o["flags"])


# --- demo engine --------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def hw():
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.server.compute import analyse_cooled
    return freeze(analyse_cooled(io.load(DEMO))[0])


def system(**ev):
    """The demo system with a hard start: valves of 50 ms, the fuel 100 ms after the LOx, 10 ms to burning. The values of `ev` go over these."""
    d = copy.deepcopy(EXAMPLE)
    d["start"]["fuel"].update(open_at=0.10, open_time=0.05)
    d["start"]["ox"].update(open_at=0.0, open_time=0.05)
    d["start"]["ignition_delay"] = 0.01
    for k, v in ev.items():
        d["start"][k].update(v) if isinstance(v, dict) else d["start"].update({k: v})
    return FeedSystem(**d)


@pytest.mark.slow
def test_start_reaches_the_steady_engine_and_does_not_hang_on_the_grid(hw):
    a, b = (X.run(hw, system(duration=0.3), "start", reaches=n) for n in (4, 8))
    for r in (a, b):
        c = {x["quantity"]: x["ratio"] for x in r.checks}
        assert c["Chamber pressure at the end of the run"] == pytest.approx(1.0, abs=1e-3)
    for s in ("fuel", "ox"):
        assert b.summary["sides"][s]["peak"] == pytest.approx(a.summary["sides"][s]["peak"], rel=0.05)
    assert b.summary["t_90"] == pytest.approx(a.summary["t_90"], rel=0.02)
    s = a.summary
    assert s["lead"] > 0 and s["p_bound"] > s["pc_steady"] and any("hard start" in f for f in a.flags)
    late = X.run(hw, system(duration=0.05), "start")
    assert late.summary["t_ignition"] is None and any("does not light" in f for f in late.flags)


@pytest.mark.slow
def test_the_demo_start_collects_little_before_it_lights(hw):
    """By hand: the design flow is 0.72 kg/s of LOx with 17.5 bar left for injector and line. Into an empty chamber 57 bar are left, so sqrt(57 / 17.5) = 1.8 times as
    much can enter, 1.3 g/ms. In the 0.6 ms delay that is at most 0.8 g, and at the fuel-rich limit O/F 0.7 it burns with 0.8 / 0.7 g of fuel, 1.9 g in all."""
    def go(ox=None):
        d = copy.deepcopy(EXAMPLE)
        d["start"]["ox"].update(ox or {})
        r = X.run(hw, FeedSystem(**d), "start")
        return r, r.summary, [f for f in r.flags if f.startswith("START")]
    r, s, bad = go()
    assert s["screened"] and not bad and s["p_bound"] < 0.75 * s["pc_steady"] and -1.3e-3 < s["lead"] < 0
    assert s["t_ignition"] - s["sides"]["ox"]["arrives"] == pytest.approx(6.0e-4, abs=1.0e-4)
    assert 0.4e-3 < s["held_ox"] < 0.8e-3 and s["burns"] == pytest.approx(s["held_ox"] * (1 + 1 / 0.7), rel=1e-6) and s["burns"] < 1.9e-3 < s["mass_at_pc"]
    _, early, bad = go(dict(open_at=0.006))         # fuel 4 ms first: the fuel that waits is flagged, the bound stays
    assert early["p_bound"] == pytest.approx(s["p_bound"], rel=0.05) and early["held_fuel"] > 1.5 * s["held_fuel"] and any("IPA collects" in f for f in bad)
    _, late, bad = go(dict(open_at=0.0))            # LOx 2 ms first: a hard start
    assert late["p_bound"] > 2 * s["pc_steady"] and any("hard start" in f for f in bad)


@pytest.mark.slow
@pytest.mark.parametrize("drop,word", [(dict(ignition_delay=None), "ignition delay"), (dict(ignition_delay=0.0), "ignition delay"), (dict(ignition_at=None), "igniter time"),
                                       (dict(fuel=dict(volume=None)), "fuel volume")])
def test_the_hard_start_screen_never_passes_on_a_blank(hw, drop, word):
    r = X.run(hw, system(duration=0.2, **drop), "start")
    s = r.summary
    assert s["screened"] is False and s["p_bound"] is None and s["burns"] is None and any(word in m for m in s["screen_missing"])
    assert any(f.startswith("NOT CHECKED hard start") and word in f for f in r.flags)
    if "ignition_delay" in drop:
        assert s["held_ox"] > 0.1 and any("collects in the chamber before ignition" in f for f in r.flags)


@pytest.mark.slow
def test_no_screen_when_the_run_ends_before_ignition(hw):
    """Both propellants are in the chamber but the delay is still running: 18 bar here would be 5900 bar in a longer run."""
    short, full = (X.run(hw, system(ignition_delay=0.05, duration=d), "start") for d in (0.15835, 0.3))
    s = short.summary
    assert s["screened"] is False and s["p_bound"] is None and s["t_ignition"] is None and "ignition in this run" in s["screen_missing"]
    assert any(f.startswith("NOT CHECKED hard start") for f in short.flags) and any("does not light" in f for f in short.flags)
    assert full.summary["screened"] and full.summary["p_bound"] > 1000 * BAR and any("START hard start" in f for f in full.flags)


@pytest.mark.slow
def test_stop_flags_reversed_flow_and_missing_rating(hw):
    r = X.run(hw, system(duration=0.1), "stop")
    assert r.series["mdot_ox"].min() < 0 and any("runs back" in f for f in r.flags) and any("no line rating" in f for f in r.flags)
    assert any("may be low" in f for f in r.flags)


@pytest.mark.slow
def test_sudden_stop_against_joukowsky(hw):
    r = X.run(hw, system(fuel=dict(close_at=0.0, close_time=0.0), ox=dict(close_at=0.0, close_time=0.0), duration=0.02), "stop")
    c = [x for x in r.checks if x["quantity"].startswith("Pressure rise")]
    assert len(c) == 2 and all(x["ratio"] == pytest.approx(1.0, abs=0.05) for x in c)
    soft = X.run(hw, system(duration=0.02), "stop")
    assert soft.summary["sides"]["fuel"]["peak"] < r.summary["sides"]["fuel"]["peak"] and soft.summary["pc_end"] < 0.05 * soft.summary["pc_steady"]


@pytest.mark.slow
def test_cli_and_server(tmp_path, capsys):
    from bsep_sim.cli import main
    from bsep_sim.server import tier3
    assert main(["feed", str(DEMO), "--example", "--no-march", "--transient", "start", "-o", str(tmp_path)]) == 3
    out = json.loads((tmp_path / "feed.json").read_text(encoding="utf-8"))
    assert out["start"]["summary"]["t_90"] > 0 and len(out["trapped"]) == 2 and (tmp_path / "feed_start.csv").is_file()
    assert "shut-in segments" in capsys.readouterr().out

    class Ctx:
        def progress(self, *a): pass
        def own_progress(self): pass
        def check(self): pass
    cfg = io.load(DEMO)
    cfg = type(cfg)(**{**cfg.model_dump(), "feed_system": EXAMPLE})
    assert tier3.TASKS["feed_transient"](cfg, dict(what="stop"), Ctx())["summary"]["what"] == "stop"
    assert len(tier3.TASKS["feed_trapped"](cfg, {}, Ctx())["segments"]) == 2
    with pytest.raises(Exception):
        tier3.TASKS["feed_transient"](cfg, dict(what="later"), Ctx())


def test_registered_and_linked():
    from bsep_sim.server import tier3
    for k in ("feed_transient", "feed_trapped"):
        assert k in tier3.TASKS and k in tier3.DESCRIPTIONS
    wm = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    doc = (ROOT / "docs/models/feed-transient.md").read_text(encoding="utf-8")
    anchors = re.findall(r"models/feed-transient/#([\w-]+)", wm)
    assert len(anchors) >= 2
    for a in anchors:
        assert f'id="{a}"' in doc
