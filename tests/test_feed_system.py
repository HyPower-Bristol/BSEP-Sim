# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Feed system: part losses, sizes, tank gas and the burn, against worked examples of NASA SP-125 and closed forms."""
import copy
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bsep_sim.engine import io
from bsep_sim.feed import gas as G
from bsep_sim.feed import losses as L
from bsep_sim.feed import network as N
from bsep_sim.feed import system as S
from bsep_sim.feed.example import EXAMPLE
from bsep_sim.feed.spec import FeedSystem

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
BAR, PSI, FT, IN, LB = 1e5, 6894.757, 0.3048, 0.0254, 0.45359237
G0 = 9.80665
WATER = L.Liquid("water", 293.15, 998.2, 1.002e-3, 2339.0)


def example(**top):
    d = copy.deepcopy(EXAMPLE)
    d.update(top)
    return d


def _parts(*parts):
    d = copy.deepcopy(EXAMPLE["fuel"])
    d["line"] = list(parts)
    return FeedSystem(**example(fuel=d)).fuel.line


# --- SP-125 worked examples --------------------------------------------------------------------------------------------------

def test_sp125_bottle_example_5_2():
    """Sample calculation 5-2, cases b and d: helium, 4500 to 400 psia, 500 to 560 R, 2 % reserve. Case a prints 3.78 ft3, but its own
    line 9.975 / (0.374 x 6.9) is 3.87, so it is not used."""
    R = 5.0 / 9.0
    for net, lines, n, T2, V_min, m, V in ((10.65, 0.182, 1.67, 191.0, 4.2, 14.45, 4.82), (17.5, 0.059, 1.2, 336.0, 6.01, 20.6, 6.88)):
        o = G.bottle_for_net(net * LB, 4500 * PSI, 400 * PSI, 500 * R, 560 * R, n, 4.0e-3, lines * LB, 0.02)
        assert o["T_end"] / R == pytest.approx(T2, rel=0.01)
        assert o["V_min"] / FT ** 3 == pytest.approx(V_min, rel=0.01)
        assert o["m"] / LB == pytest.approx(m, rel=0.01)
        assert o["V"] / FT ** 3 == pytest.approx(V, rel=0.01)


def test_sp125_venturi_and_valve_examples_7_1_and_7_2():
    """7-1: LOx, 6 to 3 in, C_v 0.92, 22.5 psi inlet to throat: 180.2 lb/s (the inlet velocity head gives 1 / (1 - (d2/d1)^4)).
    7-2: butterfly valve at 101.6 ft/s in LOx: 24.6 psi."""
    rho = 71.38 * LB / FT ** 3
    m = L.venturi_flow(3 * IN, 0.92, 22.5 * PSI / (1 - (3 / 6) ** 4), 0.0, rho)
    assert m / LB == pytest.approx(180.2, rel=3e-3)
    valve = _parts(dict(kind="valve", type="butterfly", d=0.1))[0]
    dp = L.part_dp(valve, rho * L.area(0.1) * 101.6 * FT, L.Liquid("LOX", 90.0, rho, 2e-4, 1e5), 50 * BAR)
    assert dp / PSI == pytest.approx(24.6, rel=5e-3)


# --- losses --------------------------------------------------------------------------------------------------------------------

def test_laminar_pipe_is_hagen_poiseuille():
    mdot, d, ln, mu, rho = 0.01, 0.02, 3.0, 0.05, 900.0
    assert L.pipe_dp(mdot, d, ln, rho, mu, 5e-6) == pytest.approx(128 * mu * ln * (mdot / rho) / (math.pi * d ** 4), rel=1e-12)


def test_parts_and_inverse_sizing():
    v = 1.2 / (998.2 * L.area(0.0157))
    q = 0.5 * 998.2 * v * v
    line = _parts(dict(kind="fitting", type="elbow_90", d=0.0157, count=3), dict(kind="change", d_in=0.0157, d_out=0.0314), dict(kind="valve", type="ball", d=0.0157),
                  dict(kind="loss", kv=6.0), dict(kind="filter", dp_ref=5e4, mdot_ref=0.6, rho_ref=998.2, dirt_factor=2.0))
    dp = [L.part_dp(p, 1.2, WATER, 50 * BAR) for p in line]
    assert dp[0] == pytest.approx(3 * 0.90 * q)
    assert dp[1] == pytest.approx((1 - 0.25) ** 2 * q)                                   # Borda-Carnot
    assert dp[2] == pytest.approx(0.81 * q)
    assert dp[3] == pytest.approx((1.2 / 998.2 * 3600 / 6.0) ** 2 * BAR * 0.9982, rel=1e-9)   # definition of K_v
    assert dp[4] == pytest.approx(5e4 * 2.0 * 4.0)
    assert L.kv_needed(1.2, 998.2, dp[3]) == pytest.approx(6.0)
    f = L.pipe_dp(1.2, 0.0157, 2.0, 998.2, 1.002e-3, 1.5e-6)
    assert L.pipe_diameter(1.2, 2.0, 998.2, 1.002e-3, 1.5e-6, f) == pytest.approx(0.0157, rel=1e-6)
    assert L.valve_K("ball", 60) == pytest.approx(math.sqrt(1.58 * 3.6))
    with pytest.raises(ValueError):
        L.valve_K("ball", 5)
    with pytest.raises(ValueError):
        L.valve_K("poppet", 45)


def test_line_walk_and_tank_pressure_agree():
    fs = FeedSystem(**EXAMPLE)
    side, p = fs.fuel, 56 * BAR
    st = N.walk(side.line, WATER, 0.6, N.line_inlet(side, WATER, G0, p), G0, rows=True)
    assert st.p_out == pytest.approx(p + 998.2 * G0 * 0.4 - sum(r["dp"] for r in st.rows))
    assert N.tank_pressure_needed(side, WATER, 0.6, st.p_out) == pytest.approx(p, rel=1e-6)
    demand = lambda m: 30 * BAR + 20 * BAR * (m / 0.6) ** 2      # noqa: E731
    m, s2 = N.flow(side, WATER, p, demand)
    assert s2.p_out == pytest.approx(demand(m), rel=1e-6)


def test_smallest_part_leaves_no_spare():
    """Each part set to its smallest size, the others unchanged, brings the delivered pressure down to what the engine needs."""
    side = FeedSystem(**EXAMPLE).fuel
    p0 = N.line_inlet(side, WATER, G0, 56 * BAR)
    st = N.walk(side.line, WATER, 0.6, p0, G0, rows=True)
    need = st.p_out - 0.4 * BAR
    for i, (part, row) in enumerate(zip(side.line, st.rows)):
        z = L.smallest(part, 0.6, WATER, row["dp"], 0.4 * BAR)
        if part.kind == "pipe":
            new = part.model_copy(update=dict(d=z["d_min"]))
            assert z["d_min"] < part.d
        else:
            new = _parts(dict(kind="loss", kv=z["kv_min"]))[0]
            assert z["kv_min"] < z["kv"]
        line = [new if j == i else x for j, x in enumerate(side.line)]
        assert N.walk(line, WATER, 0.6, p0, G0).p_out == pytest.approx(need, abs=20.0)
    assert L.smallest(side.line[0], 0.6, WATER, 3e3, -1 * BAR).keys() == {"kv"}      # short by more than this part drops: no size helps


def test_cavitating_venturi_holds_the_flow():
    """Below the recovery limit the flow is Cd A sqrt(2 rho (p0 - pv)) whatever the engine pressure; above it the line and engine set it."""
    d = copy.deepcopy(EXAMPLE["fuel"])
    d["tank"]["head"] = 0.0
    d["line"] = [dict(kind="venturi", d_throat=3.0e-3, cd=0.95)]
    side, p = FeedSystem(**example(fuel=d)).fuel, 60 * BAR
    hand = 0.95 * math.pi / 4 * 3.0e-3 ** 2 * math.sqrt(2 * 998.2 * (p - 2339.0))
    for back in (5, 20, 45):
        m, st = N.flow(side, WATER, p, lambda x, b=back: b * BAR)
        assert m == pytest.approx(hand, rel=1e-6) and st.p_out == pytest.approx(back * BAR)
    m, _ = N.flow(side, WATER, p, lambda x: 0.95 * p)
    assert m < 0.9 * hand
    assert L.venturi_throat(hand, 0.95, p, 2339.0, 998.2) == pytest.approx(3.0e-3)


def test_two_phase_n2o_is_refused():
    with pytest.raises(ValueError, match="two phases"):
        L.liquid("N2O", 280.0, 50 * BAR)


# --- gas -----------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("gas,n", [("N2", 1.4), ("HE", 5 / 3)])
def test_blowdown_limits_at_low_pressure(gas, n):
    """At 2 bar the real gas is ideal to 0.2 %, so the stepped volume must give p V^gamma and p V constant."""
    for iso, e in ((False, n), (True, 1.0)):
        v = G.Volume(gas, 2 * BAR, 300.0, 1e-3, iso)
        m0 = v.m
        for _ in range(40):
            v.expand(1e-3 / 40)
        assert v.p == pytest.approx(2 * BAR * 0.5 ** e, rel=2e-3) and v.m == m0


def test_blowdown_follows_the_real_gas_isentrope():
    v = G.Volume("N2", 60 * BAR, 293.15, 2e-3)
    for _ in range(40):
        v.expand(3e-3 / 40)
    assert v.p == pytest.approx(G.isentropic_state("N2", 60 * BAR, 293.15, rho=v.m / v.V)[0], rel=1e-4)


@pytest.mark.parametrize("gas", ["N2", "HE"])
@pytest.mark.parametrize("model", ["adiabatic", "isothermal"])
def test_bottle_against_closed_form_and_end_state(model, gas):
    """4 L of each liquid out of tanks. Low pressure against V (p0 - p) = [gamma] p_tank dV, 300 bar against the end-state balance."""
    def run(p_bottle, p_tank, V):
        d = example(gas=gas, gas_model=model, bottle=dict(volume=V, p=p_bottle))
        for s in ("fuel", "ox"):
            d[s] = copy.deepcopy(d[s])
            d[s]["tank"].update(p=p_tank)
            d[s]["regulator"] = {}
        fs = FeedSystem(**d)
        g = S.GasSystem(fs)
        for _ in range(60):
            g.step(dict(fuel=4e-3 / 60, ox=4e-3 / 60))
        return fs, g
    fs, g = run(8 * BAR, 1.0 * BAR, 10e-3)
    hand = G.bottle_end_pressure_ideal(1.0 * BAR, 8e-3, 8 * BAR, 10e-3, gas, model)
    assert 8 * BAR - g.bottle.p == pytest.approx(8 * BAR - hand, rel=0.02)
    fs, g = run(300 * BAR, 55 * BAR, 10e-3)
    tanks = [(55 * BAR, 293.15, x.tank.volume - x.tank.liquid, 4e-3, 55 * BAR) for x in (fs.fuel, fs.ox)]
    assert g.bottle.p == pytest.approx(G.bottle_end_state(gas, (300 * BAR, 293.15, 10e-3), tanks, model == "isothermal"), rel=3e-3)


def test_bottle_volume_needed_ends_at_the_limit():
    fs = FeedSystem(**EXAMPLE)
    vol = dict(fuel=3.8e-3, ox=3.2e-3)
    V = S.bottle_volume_needed(fs, vol)
    g = S.GasSystem(fs, V)
    for _ in range(30):
        g.step({s: v / 30 for s, v in vol.items()})
    assert g.bottle.p == pytest.approx(69.8 * BAR, rel=2e-3)              # 60.8 - 1.0 droop + 10 across the regulator


def test_a_burn_far_longer_than_the_tanks_ends_with_a_volume():
    """`bsep feed --burn 500` never ended: one step took the tank gas to a solid, and no bottle was ever large enough."""
    fs = FeedSystem(**EXAMPLE)
    one, ten = (S.bottle_volume_needed(fs, dict(fuel=k * 0.02, ox=k * 0.017)) for k in (1, 10))
    assert one == pytest.approx(0.0204, rel=0.2) and 9 < ten / one < 11
    assert S.bottle_volume_needed(fs, dict(fuel=0.0, ox=0.0)) >= 0


def test_bottle_volume_needed_is_not_floored():
    """A large droop and a short burn need almost no gas: the answer may be far below the ideal-gas volume."""
    d = example()
    for s in ("fuel", "ox"):
        d[s] = copy.deepcopy(d[s])
        d[s]["regulator"] = dict(dp_min=10e5, droop=3e5)
    fs = FeedSystem(**d)
    vol = dict(fuel=5e-5, ox=5e-5)
    V = S.bottle_volume_needed(fs, vol)
    ideal = sum(G.bottle_volume_ideal(p * BAR, vol[s], 300 * BAR, 67.8 * BAR, "N2", "adiabatic") for s, p in (("fuel", 57.8), ("ox", 54.5)))
    g = S.GasSystem(fs, V)
    for _ in range(30):
        g.step({s: v / 30 for s, v in vol.items()})
    assert V < 0.3 * ideal and g.bottle.p == pytest.approx(67.8 * BAR, rel=1e-2)


def test_regulator_area_against_ideal_choked_flow():
    a, choked = G.regulator_area("HE", 0.01, 20 * BAR, 300.0, 2 * BAR)
    g, R = 5 / 3, G.R_U / G.MOLAR["HE"]
    assert choked and a == pytest.approx(0.01 * math.sqrt(R * 300) / (20 * BAR * math.sqrt(g) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))), rel=0.01)


# --- with the demo engine --------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def demo():
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.server.compute import analyse_cooled
    res = analyse_cooled(io.load(DEMO))[0]
    return res, freeze(res)


@pytest.mark.slow
def test_size_flags_a_short_supply(demo):
    o = S.size(demo[0], FeedSystem(**EXAMPLE), 5.0)
    assert all(o["sides"][s]["margin"] > 0 for s in S.SIDES) and not [f for f in o["flags"] if f.startswith("FEED")]
    assert any("table coefficients" in f and "UNVALIDATED" in f for f in o["flags"])
    for s in S.SIDES:
        d = o["sides"][s]
        assert d["p_tank"] - d["p_tank_needed"] == pytest.approx(d["margin"], rel=0.02)
    d = example(bottle=dict(volume=2e-3, p=300e5))
    d["fuel"] = copy.deepcopy(d["fuel"])
    d["fuel"]["tank"]["p"] = 50e5
    f = " ".join(S.size(demo[0], FeedSystem(**d), 20.0)["flags"])
    assert "the line delivers" in f and "the tank gives" in f and "L bottle" in f


@pytest.mark.slow
def test_regulated_burn_holds_the_engine(demo):
    b = S.burn(demo[1], FeedSystem(**EXAMPLE), 5.0)
    assert b.series["pc"][0] == pytest.approx(b.series["pc"][1], rel=1e-4) and b.series["p_tank_fuel"][0] == pytest.approx(59.8 * BAR)      # the droop is there from the first point
    s = b.summary
    assert s["end"] == "burn time reached" and s["regulated_until"] is None
    assert abs(s["pc_drift"]) < 0.02 and s["of_end"] == pytest.approx(s["of_start"], rel=0.01)
    r = {c["quantity"]: c["ratio"] for c in b.checks}
    assert r["Chamber pressure at the end, full cooling march"] == pytest.approx(1.0, abs=2e-3)
    assert r["Bottle pressure at the end"] == pytest.approx(1.0, abs=5e-3)
    rho = L.liquid("IPA", 293.15, 60.8e5).rho                                      # liquid out of the tank = integral of the flow
    assert (5.0e-3 - s["liquid_left_fuel"]) * rho == pytest.approx(s["used_fuel"], rel=2e-3)


@pytest.mark.slow
def test_helium_burn_at_another_ambient_pressure(demo):
    """Helium runs to the end with its end-state check, and the thrust is that of `bsep fire` at the same chamber pressure, not the ideal one of the design."""
    hw = demo[1]
    b = S.burn(hw, FeedSystem(**example(gas="HE")), 5.0, steps=10)
    r = {c["quantity"]: c["ratio"] for c in b.checks}
    assert r["Bottle pressure at the end"] == pytest.approx(1.0, abs=5e-3)
    from bsep_sim.engine.offdesign import FireSetting, predict_fire
    d, s = hw.design, b.series
    fire = predict_fire(hw, FireSetting(pc=float(s["pc"][0]), of=float(s["of"][0])), fast=True).performance["thrust"]
    assert s["thrust"][0] == pytest.approx(fire, rel=2e-3) and fire < 0.995 * d.thrust * s["pc"][0] / d.pc          # the losses are in it
    pa, Ae = hw.config.operating.p_amb, hw.throat_area * hw.config.chamber.eps
    assert (s["thrust"][-1] + pa * Ae) / s["pc"][-1] == pytest.approx((s["thrust"][0] + pa * Ae) / s["pc"][0], rel=1e-9)
    assert any("DESIGN ASSUMPTION" in f for f in b.flags)
    low = hw.model_copy(update=dict(config=hw.config.model_copy(update=dict(operating=hw.config.operating.model_copy(update=dict(p_amb=8e4))))))
    assert S.EngineLoad(low).S.p_amb == 8e4


@pytest.mark.slow
def test_blowdown_burn_drops_pressure_and_shifts_of(demo):
    d = example(bottle=None)
    for s in ("fuel", "ox"):
        d[s] = copy.deepcopy(d[s])
        d[s]["pressurisation"] = "blowdown"
        d[s]["tank"]["volume"] = 15e-3
    b = S.burn(demo[1], FeedSystem(**d), 5.0)
    s = b.summary
    assert s["pc_end"] < 0.85 * s["pc_start"] and s["of_end"] != pytest.approx(s["of_start"], rel=0.02)
    r = {c["quantity"]: c["ratio"] for c in b.checks}
    assert r["Chamber pressure at the end, full cooling march"] == pytest.approx(1.0, abs=5e-3)
    assert r["Tank pressure at the end, fuel"] == pytest.approx(1.0, abs=1e-3)


@pytest.mark.slow
def test_venturi_sets_the_lox_flow_in_the_burn(demo):
    d = example()
    d["ox"] = copy.deepcopy(d["ox"])
    d["ox"]["tank"]["p"] = 70e5
    d["ox"]["regulator"]["droop"] = 0.0
    d["ox"]["line"] = [dict(kind="venturi", d_throat=2.75e-3, cd=0.95)]
    b = S.burn(demo[1], FeedSystem(**d), 3.0, steps=15)
    q = L.liquid("LOX", S.LOX_T, 70e5)
    assert b.summary["venturi_limited"] == ["ox"]
    hand = L.venturi_flow(2.75e-3, 0.95, 70e5 + q.rho * G0 * 0.4, q.p_vap, q.rho)
    assert b.series["mdot_ox"][-1] == pytest.approx(hand, rel=2e-3)


def test_a_burn_time_far_past_the_liquid_ends_when_the_tank_is_empty(demo):
    """The longest fire on a stand tank can be 249.6 s, while the fuel here lasts (5.0 - 0.15) L x 791 kg/m3 / 0.721 kg/s = 5.3 s."""
    fs = FeedSystem(**EXAMPLE)
    a, b = (S.burn(demo[1], fs, d) for d in (249.6, 8.0))
    assert a.summary["burn"] == pytest.approx(4.85e-3 * 791.0 / 0.721, rel=0.01) and a.summary["burn"] == pytest.approx(b.summary["burn"], rel=1e-6)
    assert any(f.startswith("FEED: the burn stops at 5.3") and f.endswith("of 249.6 s: fuel used up") for f in a.flags)
    assert a.summary["p_bottle_end"] == pytest.approx(b.summary["p_bottle_end"], rel=1e-6)
    assert next(c for c in a.checks if c["quantity"] == "Bottle pressure at the end")["ratio"] == pytest.approx(1.0, abs=2e-3)


def test_a_nearly_full_tank_does_not_break_the_gas_balance(demo):
    """5 mL of gas over 5.995 L of fuel: one step of a 5 s burn takes 19 times that. The end state, worked out without steps, agrees."""
    d = example()
    d["fuel"]["tank"]["liquid"] = 5.995e-3
    fs = FeedSystem(**d)
    b = S.burn(demo[1], fs, 5.0)
    assert b.summary["burn"] == 5.0 and b.summary["regulated_until"] is None
    assert next(c for c in b.checks if c["quantity"] == "Bottle pressure at the end")["ratio"] == pytest.approx(1.0, abs=2e-3)
    vol = dict(fuel=3.9e-3, ox=3.2e-3)
    assert S.bottle_volume_needed(fs, vol) == pytest.approx(S.bottle_volume_needed(FeedSystem(**EXAMPLE), vol), rel=0.01)


@pytest.mark.slow
def test_small_bottle_and_empty_tank_end_the_burn(demo):
    b = S.burn(demo[1], FeedSystem(**example(bottle=dict(volume=2.5e-3, p=300e5))), 20.0)
    assert 0 < b.summary["regulated_until"] < b.summary["burn"] < 20.0
    assert "used up" in b.summary["end"] or "no longer runs" in b.summary["end"]


@pytest.mark.slow
def test_cli_and_server_tasks(demo, tmp_path, capsys):
    from bsep_sim.cli import main
    from bsep_sim.server import tier3
    assert main(["feed", str(DEMO), "--example", "--burn", "2", "-o", str(tmp_path)]) == 3
    out = json.loads((tmp_path / "feed.json").read_text(encoding="utf-8"))
    assert out["burn"]["summary"]["end"] == "burn time reached" and (tmp_path / "feed_burn.csv").is_file()
    assert "tank pressure needed" in capsys.readouterr().out

    class Ctx:
        def progress(self, *a): pass
        def own_progress(self): pass
        def check(self): pass
    cfg = io.load(DEMO)
    with pytest.raises(ValueError, match="feed_system"):
        tier3.TASKS["feed_system"](cfg, {}, Ctx())
    ex = tier3.TASKS["feed_example"](cfg, {}, Ctx())["system"]
    cfg = type(cfg)(**{**cfg.model_dump(), "feed_system": ex})
    assert tier3.TASKS["feed_system"](cfg, dict(burn_s=5), Ctx())["bottle"]["volume_needed"] < 0.010
    assert len(tier3.TASKS["feed_burn"](cfg, dict(burn_s=1, steps=10), Ctx())["t"]) == 11


# --- registration ----------------------------------------------------------------------------------------------------------------

def test_registered_and_does_not_rerun_the_cooling_march():
    from bsep_sim.server import compute, tier3
    for k in ("feed_example", "feed_system", "feed_burn"):
        assert k in tier3.TASKS and k in tier3.DESCRIPTIONS
    cfg = io.load(DEMO)
    with_ = type(cfg)(**{**cfg.model_dump(), "feed_system": EXAMPLE})
    assert compute._march_key(cfg) == compute._march_key(with_)


def test_app_page_parses_and_links():
    js = ROOT / "bsep_sim/web/cae/js/st_feed.js"
    src = js.read_text(encoding="utf-8")
    for k in ("'feed_system'", "'feed_burn'", "'feed_example'", "sec-lines", "sec-gas", "sec-burn"):
        assert k in src
    wm = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    doc = (ROOT / "docs/models/feed-system.md").read_text(encoding="utf-8")
    for a in re.findall(r"models/feed-system/#([\w-]+)", wm):
        assert f'id="{a}"' in doc
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(js)], check=True)


def test_blank_and_ideal_inputs_are_listed():
    e = copy.deepcopy(EXAMPLE)
    t = " ".join(S.not_checked(FeedSystem(**e), dict(fuel=(0.6, 0.6), ox=(0.72, 0.72))))
    assert "no regulator area" in t and "filter is taken as clean" in t and "bore goes" not in t
    e["bottle"] = None
    e["fuel"]["tank"].pop("unusable")
    e["fuel"]["regulator"] = {}
    e["fuel"]["line"].insert(2, dict(kind="pipe", d=0.010, length=0.1))
    t = " ".join(S.not_checked(FeedSystem(**e), dict(fuel=(0.6, 0.6), ox=(0.72, 0.72))))
    for w in ("no pressurant bottle", "every drop", "dp_min 0", "no droop", "no bore change part"):
        assert w in t


@pytest.mark.slow
def test_a_venturi_that_does_not_hold_the_flow_is_flagged(demo):
    def run(d, p):
        e = copy.deepcopy(EXAMPLE)
        e["ox"]["tank"]["p"] = p
        e["ox"]["line"][-1] = dict(kind="venturi", d_throat=d, cd=0.95)
        o = S.size(demo[0], FeedSystem(**e))
        return o["sides"]["ox"]["venturis"][0], [f for f in o["flags"] if "venturi does not" in f]
    for d in (4.2e-3, 8.5e-3):
        v, f = run(d, 57.5 * BAR)
        assert not v["cavitating"] and len(f) == 1 and "does not cavitate" in f[0]
    v, f = run(4.2e-3, 80 * BAR)                                                   # low outlet pressure, throat far too wide
    assert v["ratio"] < v["recovery"] and not v["cavitating"] and "does not hold the design flow" in f[0]
    v, f = run(v["throat_for_design"], 80 * BAR)
    assert v["cavitating"] and not f


@pytest.mark.slow
def test_a_burn_without_a_bottle_says_so(demo):
    e = copy.deepcopy(EXAMPLE)
    e["bottle"] = None
    assert any("no pressurant bottle" in f for f in S.burn(demo[1], FeedSystem(**e), 1.0, 10).flags)


def test_ipa_viscosity_of_the_line_against_published_measurements():
    """Every point near 1 bar of Kerscher et al. 2024 (doi 10.1007/s10765-023-03294-z), 283 to 353 K. The model of the cooling march is within 8 % of them. The general method of Chung,
    which the lines used before, is 38 % low at 283 K and 29 % low at 293 K."""
    import csv
    from bsep_sim.props import ipa_transport as tr
    with open(ROOT / "data/extracted/props/ipa_transport_exp.csv", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(x for x in f if not x.startswith("#")) if r["property"] == "viscosity" and "Kerscher2024" in r["table"] and 280 < float(r["T_K"]) < 355]
    assert len(rows) >= 14
    miss = {float(r["T_K"]): L.liquid("IPA", float(r["T_K"]), 1.0e5).mu / float(r["value_SI"]) - 1 for r in rows}
    assert max(abs(v) for v in miss.values()) < 0.08, miss
    assert L.liquid("IPA", 293.15, 50e5).mu == pytest.approx(tr.viscosity_es(293.15, 50e5), rel=1e-12)            # one model for lines, injector and jacket
    assert tr.viscosity(293.16, 1e5) / 2.41e-3 - 1 == pytest.approx(-0.29, abs=0.02)


def test_ipa_pipe_friction_by_hand():
    """0.6 kg/s of IPA at 293.15 K in a smooth-drawn 12 mm pipe 1 m long, with the measured 2.41 mPa s and 785.2 kg/m3: Re = 4 m / (pi d mu) = 26,415, Haaland friction factor for 2 um."""
    d, m, rho, mu, e = 0.012, 0.6, 785.2, 2.41e-3, 2e-6
    re = 4 * m / (math.pi * d * mu)
    f = (-1.8 * math.log10((e / d / 3.7) ** 1.11 + 6.9 / re)) ** -2
    want = f / d * (m / (math.pi * d * d / 4)) ** 2 / (2 * rho)
    q = L.liquid("IPA", 293.15, 1.0e5)
    assert re == pytest.approx(26415, rel=1e-3) and L.pipe_dp(m, d, 1.0, q.rho, q.mu, e) == pytest.approx(want, rel=0.025)
