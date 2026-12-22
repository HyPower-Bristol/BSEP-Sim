# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""App features against an independent answer (#226, docs/verification/app-features.md).

Each answer is worked out here from a published constant, a closed form, or the raw CEA and CoolProp programs. Nothing is taken from the
function that is being checked. Inputs that both sides share are named in the test."""
import functools
import itertools
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq, least_squares

from bsep_sim.engine import io
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.hardware import CdAValue, freeze
from bsep_sim.server import quantities as qs

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "bsep_sim/web"
BAR, ATM, G0, PSI = 1e5, 101325.0, 9.80665, 6894.757293168
RHO_IPA_20C = 785.1            # kg/m3 at 293.15 K and 1 atm, CRC Handbook of Chemistry and Physics (0.7851 g/cm3 for 2-propanol)
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def methane(**change):
    """The LOX/methane example without cooling. Its reactants are standard CEA cards and its fluids are in CoolProp, so the raw programs give
    every number."""
    d = json.loads(io.load(ROOT / "configs/example_2kN_30bar_lox_methane.yaml").model_dump_json())
    for k in ("cooling", "structures", "deposit", "gas_side", "transient", "losses", "limits", "injector"):
        d[k] = None
    for k, v in change.items():
        a, _, b = k.partition("__")
        d[a][b] = v
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def demo_hw():
    d = json.loads(io.load(ROOT / "configs/demo_3kN_40bar.yaml").model_dump_json())
    d["cooling"][0]["n_stations"] = 40
    d.update(losses=None, transient=None, structures=None)
    return freeze(EngineConfig.model_validate(d))


def fire(hw, **kw):
    p = od.predict_fire(hw, od.FireSetting(eta_cstar=0.93, **kw), fast=True, suggest_backpressure=False)
    assert p.ok, p.infeasible
    return p


# ---------- Test day ----------
def test_T07_longest_burn_from_the_tank_volumes(demo_hw):
    """burn = (tank volume x density - start and stop use) / flow, for the tank that empties first. Densities from the CRC Handbook and CoolProp."""
    import CoolProp.CoolProp as CP
    p = fire(demo_hw, pc=40 * BAR, of=1.2)
    fuel = (11.5e-3 * RHO_IPA_20C - 1.0) / p.performance["mdot_fuel"]
    ox = 157e-3 * CP.PropsSI("D", "T", 90.17, "P", 30e5, "Oxygen") / p.performance["mdot_ox"]
    assert p.propellant["burn_fuel_s"] == pytest.approx(fuel, rel=0.02)              # the app takes the density at 20 bar, 1 % higher
    assert p.propellant["burn_ox_s"] == pytest.approx(ox, rel=0.005)
    assert p.propellant["burn_available_s"] == min(p.propellant["burn_fuel_s"], p.propellant["burn_ox_s"])


def _cea(fuel="GCH4", ox="LOX"):
    """Raw CEA with its own cards: GCH4 is methane gas at 298.15 K, CH4 the liquid at its boiling point. A new object each time, because the
    app empties the table in which rocketcea keeps its objects."""
    from rocketcea.cea_obj import CEA_Obj
    return CEA_Obj(oxName=ox, fuelName=fuel)


def _pressure_fed(hw, p_ox, p_fuel, rho_ox, rho_fuel, eta, cstar):
    """(Pc, fuel flow, oxidiser flow) of a pressure-fed uncooled engine: two orifices with their lines in series and the throat."""
    At = math.pi * hw.r_t ** 2
    side = lambda cda, k, rho: 1.0 / (1.0 / (2 * rho * cda ** 2) + k / rho)                     # noqa: E731   dp = mdot^2 / side
    so, sf = side(hw.cda_ox.value, hw.k_lines_ox, rho_ox), side(hw.cda_fuel.value, hw.k_lines_fuel, rho_fuel)

    def flows(pc):
        return math.sqrt(sf * (p_fuel - pc)), math.sqrt(so * (p_ox - pc))
    pc = brentq(lambda q: sum(flows(q)) * eta * cstar(q, flows(q)[1] / flows(q)[0]) / At - q, 5e5, min(p_ox, p_fuel) * 0.999, xtol=1.0)
    return pc, *flows(pc)


def _t10(fuel_T, ox_T, card, design_T=111.6):
    """Two pressures given, raw CEA and CoolProp densities at the supply pressure in two orifice equations and the throat equation."""
    import CoolProp.CoolProp as CP
    hw = freeze(methane(operating__fuel_T=design_T))
    p = fire(hw, p_ox_delivery=45 * BAR, p_fuel_delivery=45 * BAR, ox_T=ox_T, fuel_T=fuel_T)
    rho_o, rho_f = CP.PropsSI("D", "T", ox_T, "P", 45e5, "Oxygen"), CP.PropsSI("D", "T", fuel_T, "P", 45e5, "Methane")
    pc, mf, mo = _pressure_fed(hw, 45 * BAR, 45 * BAR, rho_o, rho_f, 0.93, lambda q, of: _cea(card).get_Cstar(Pc=q / PSI, MR=of) * 0.3048)
    assert p.performance["mdot_ox"] == pytest.approx(mo, rel=0.01) and p.performance["mdot_fuel"] == pytest.approx(mf, rel=0.01)
    assert p.performance["pc_bar"] == pytest.approx(pc / BAR, rel=0.01)
    return p


@pytest.mark.parametrize("fuel_T, ox_T", [(111.6, 90.17), (111.6, 100.0), (111.6, 110.0), (100.0, 90.17)])
def test_T10_propellant_temperatures_other_than_the_design(fuel_T, ox_T):
    _t10(fuel_T, ox_T, "CH4")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="FAILED comparison: the injector density of a gaseous fuel is taken at 40 bar, whatever the supply pressure (offdesign._Ctx)")
def test_T10_gaseous_fuel():
    _t10(298.15, 90.17, "GCH4", design_T=298.15)


def test_M07_measured_throat_and_injector_on_test_day(demo_hw):
    """As-built hardware: the flow is held, so Pc goes with 1 / throat area, and the injector drop with 1 / CdA^2."""
    a = demo_hw
    b = a.with_as_built(throat_diameter=2 * a.r_t * 1.03, cda_ox=CdAValue(value=a.cda_ox.value * 0.9, kind="measured"))
    flows = dict(mdot_ox=0.72, mdot_fuel=0.60)
    pa, pb = fire(a, **flows), fire(b, **flows)
    slope = 0.0                                                                    # c* changes by less than 0.1 % over 6 % in Pc
    assert pb.performance["pc_bar"] / pa.performance["pc_bar"] == pytest.approx(1 / 1.03 ** 2 + slope, rel=2e-3)
    assert pb.injector["dp_ox"] / pa.injector["dp_ox"] == pytest.approx(1 / 0.9 ** 2, rel=2e-3)


@pytest.fixture(scope="module")
def made_up(demo_hw):
    """(comparison, record, hardware) of a record made from chosen values: c* efficiency 0.88, heat load 0.7, injector CdA 5 % low and 8 % high.
    It is compared with the untouched hardware."""
    hw, eta, heat = demo_hw, 0.88, 0.7
    made = hw.with_as_built(cda_ox=CdAValue(value=hw.cda_ox.value * 0.95, kind="measured"), cda_fuel=CdAValue(value=hw.cda_fuel.value * 1.08, kind="measured"))
    q = od.predict_fire(made, od.FireSetting(pc=38 * BAR, of=1.25, eta_cstar=eta, heat_factor=heat), fast=True, suggest_backpressure=False)
    P, C = q.performance, q.coolant
    m = od.Measured("made up", "made up", p_amb=ATM, pc=P["pc"], thrust=P["thrust"], mdot_ox=P["mdot_ox"], mdot_fuel=P["mdot_fuel"], T_fuel_delivery=293.15,
                    p_ox_manifold=P["pc"] + q.injector["dp_ox"], p_fuel_manifold=P["pc"] + q.injector["dp_fuel"], T_jacket_in=C["T_in"], T_jacket_out=C["T_out"])
    return od.compare_fire(hw, m), m, hw


def test_M08_T06_a_made_up_fire_gives_back_what_it_was_made_with(made_up):
    from bsep_sim.thermochem import cea
    c, m, hw = made_up
    o = hw.config.operating
    by_hand = m.pc * math.pi * hw.r_t ** 2 / ((m.mdot_ox + m.mdot_fuel) * cea.performance(m.pc, m.mdot_ox / m.mdot_fuel, 6.0, o.ipa_dfh_source, fuel_T=293.15).cstar)
    assert c.eta_achieved == pytest.approx(by_hand, rel=1e-4) == pytest.approx(0.88, rel=2e-3)
    assert c.inferred.cda_ox / hw.cda_ox.value == pytest.approx(0.95, rel=2e-3)
    assert c.inferred.heat_factor == pytest.approx(0.7, rel=0.02)
    r = {x["quantity"]: (x["predicted"], x["measured"]) for x in c.residuals_posterior}
    assert all(abs(p - q) < 0.02 * abs(q) for p, q in r.values()), r


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="FAILED comparison: the fuel CdA comes back as 1.114 for 1.080. compare_fire takes the fuel density at the coolant outlet "
                   "temperature it predicted before the heat load was inferred, and not at the measured one")
def test_M08_fuel_cda_of_the_made_up_fire(made_up):
    c, _, hw = made_up
    assert c.inferred.cda_fuel / hw.cda_fuel.value == pytest.approx(1.08, rel=1e-2)


def test_T04_W17_the_map_agrees_with_every_limit_worked_out_by_hand(demo_hw):
    """At each point of the map: flows from the throat equation, supply pressures from the orifice equation, separation from Schmucker's formula,
    and the state from the limits of the demo file (72 bar supply, 1255 K) and of the models. The hot wall, the coolant Reynolds number and the chug
    state are taken from the map."""
    hw, eta = demo_hw, 0.93
    g = od.envelope_grid(hw, pc=[30e5, 45e5, 60e5, 75e5], of=[1.0, 1.4, 1.8], base=dict(eta_cstar=eta), workers=3, cache=False)
    m = od.envelope_map(g, hw, 16, 9)
    At = math.pi * hw.r_t ** 2
    from bsep_sim.thermochem import cea
    o = hw.config.operating
    seen = set()
    for i, j in itertools.product(range(0, 16, 3), range(0, 9, 2)):
        if m.status[i, j] == "infeasible":
            continue
        pc, of = float(m.pc[i, j]), float(m.of[j])
        perf = cea.performance(pc, of, hw.config.chamber.eps, o.ipa_dfh_source, fuel_T=293.15, p_amb_pa=ATM)
        mdot = pc * At / (eta * perf.cstar)
        mo = mdot * of / (1 + of)
        p_ox = pc + mo ** 2 / (2 * 1141.0 * hw.cda_ox.value ** 2)                      # LOX 1141 kg/m3 at its boiling point (NIST), no line loss in the demo
        assert m.fields["mdot_ox"][i, j] == pytest.approx(mo, rel=0.01) and m.fields["p_ox_req"][i, j] == pytest.approx(p_ox, rel=0.02)
        T, F = m.fields["T_wg_max"][i, j], m.fields["thrust"][i, j]
        assert F == pytest.approx(mdot * eta * perf.cstar * perf.cf_amb, rel=0.03)         # the map takes the shape loss of the bell off, 1 to 2 %
        over = {"hot wall temperature": T > 1255, "oxidiser delivery pressure": m.fields["p_ox_req"][i, j] > 72e5,
                "fuel delivery pressure": m.fields["p_fuel_req"][i, j] > 72e5, "thrust": F > 10000, "critical heat flux margin": m.fields["chf_margin_min"][i, j] < 1.0,
                "nozzle separation": m.fields["pe_over_psep"][i, j] < 1.0, "chug": m.fields["chug_state"][i, j] == 2}
        # not shown: chugging without a lag of this propellant, a coolant too slow for its correlation, or boiling between two grid fires (m.limiting)
        open_ = m.fields["chug_state"][i, j] in (1, 3, 4) or m.fields["coolant_re_min"][i, j] < m.fields["coolant_re_limit"][i, j] or m.limiting[i, j] == od.BOIL_OPEN
        want = "fail" if any(over.values()) else "unvalidated" if open_ else "caution" if (T > 1033 or m.fields["chf_margin_min"][i, j] < 1.2 or m.fields["pe_over_psep"][i, j] < 1.2) else "ok"
        assert m.status[i, j] == want, (pc, of, over, T)
        seen.add(want)
    assert len(seen) >= 2


def test_T13_abort_limits_in_the_units_of_the_stand(demo_hw):
    """The table of the stand crew: 90 bar(g) on both sides, 1.4 and 3 kg/s and 10 kN from the stand's interface document, the rated pressure of the engine,
    and the hot wall marked as a number the stand cannot read."""
    from bsep_sim.engine.hardware import Stand
    demo_hw = demo_hw.model_copy(update=dict(stand=Stand()))
    plan = od.plan_fires(demo_hw, [od.FireSetting(pc=35 * BAR, of=1.2, eta_cstar=0.93)], spread={"as published": 1.0}, workers=1, fast=True)
    row = {a["key"]: a for a in plan.fires[0]["abort_limits"]}
    for key, value in dict(p_fuel_req=90.0, p_ox_req=90.0, mdot_fuel=1.4, mdot_ox=3.0, thrust=10000.0, pc=40.0, T_wg_max=1255.0).items():
        assert row[key]["limit"] == pytest.approx(value, rel=1e-6), key
    assert row["p_ox_req"]["unit"] == "bar(g)" and row["T_wg_max"]["readable"] is False and row["p_ox_req"]["readable"] is True


# ---------- Design: which quantity is given and which is solved ----------
DOF = dict(pc=30e5, of=2.6, eps=3.5, r_t=0.012)          # away from the area ratio of best thrust, where thrust says nothing about it
NAMES = ("thrust", "d_t", "pc", "of", "mdot", "eps", "pe")


@functools.lru_cache(maxsize=None)
def _raw(pc, of, eps, r_t, eta=0.95):
    """The seven linked quantities from raw CEA: c*, thrust coefficient at 1 atm, exit pressure."""
    c = _cea()
    cs = c.get_Cstar(Pc=pc / PSI, MR=of) * 0.3048 * eta
    cf = c.get_PambCf(Pamb=ATM / PSI, Pc=pc / PSI, MR=of, eps=eps)[1]
    At = math.pi * r_t ** 2
    return dict(thrust=cf * pc * At, d_t=2 * r_t, pc=pc, of=of, mdot=pc * At / cs, eps=eps, pe=pc / c.get_PcOvPe(Pc=pc / PSI, MR=of, eps=eps))


@functools.lru_cache(maxsize=1)
def _jacobian():
    """d ln(quantity) / d ln(pc, of, eps, r_t) of _raw at DOF."""
    b = _raw(**DOF)
    J = np.zeros((7, 4))
    for j, k in enumerate(DOF):
        up, dn = (_raw(**{**DOF, k: DOF[k] * f}) for f in (1.01, 0.99))
        J[:, j] = [(up[n] - dn[n]) / (0.02 * b[n]) for n in NAMES]
    return J


def _methane_states():
    d = json.loads(methane().model_dump_json())
    d["operating"].update(pc=DOF["pc"], of=DOF["of"], eta_cstar=0.95, p_amb=ATM, fuel_T=298.15)
    d["chamber"].update(eps=DOF["eps"], thrust=None, r_t=DOF["r_t"])
    return EngineConfig.model_validate(d)


def test_M10_which_sets_are_open_or_overdetermined():
    """All 127 sets of the seven quantities. The answer is the rank of the raw-CEA derivatives: a set fixes the engine when it has four members of rank 4."""
    cfg, J = _methane_states(), _jacobian()
    truth = _raw(**DOF)
    wrong = []
    for n in range(1, 8):
        for s in itertools.combinations(range(7), n):
            names = [NAMES[i] for i in s]
            sv = np.linalg.svd(J[list(s)], compute_uv=False)
            square = n == 4 and sv[-1] > 0.02
            loose = n == 4 and 0.002 < sv[-1] <= 0.02                                # nearly dependent: either answer is fair
            st = {q: dict(state="fixed", value=truth[q]) if q in names else dict(state="solve") for q in NAMES}
            try:
                qs.solve(cfg, st)
                got, msg = True, ""
            except qs.StateError as e:
                got, msg = False, str(e)
                assert len(msg) > 30 and "Traceback" not in msg
            if got != square and not loose:
                wrong.append((names, "solved" if got else msg[:90], round(float(sv[-1]), 4)))
    assert not wrong, "\n".join(map(str, wrong))


@pytest.mark.parametrize("given", [("thrust", "pc", "of", "eps"), ("d_t", "mdot", "of", "eps"), ("thrust", "d_t", "of", "pe"), ("mdot", "pc", "of", "pe")])
def test_M01_M02_solved_quantities_against_raw_cea(given):
    """Any four given. The other three from raw CEA and scipy, 7 % away from the design point so that nothing is already right."""
    target = _raw(DOF["pc"] * 1.07, DOF["of"] * 0.95, DOF["eps"] * 1.06, DOF["r_t"] * 1.04)
    r = qs.solve(_methane_states(), {q: dict(state="fixed", value=target[q]) if q in given else dict(state="solve") for q in NAMES})
    x = least_squares(lambda z: [_raw(*np.exp(z))[q] / target[q] - 1 for q in given], np.log(list(DOF.values())), xtol=1e-12, ftol=1e-14, diff_step=1e-4).x
    mine = _raw(*np.exp(x))
    for q in NAMES:
        assert r["values"][q] == pytest.approx(mine[q], rel=3e-3), (q, target[q])


# ---------- pages drawn from data: the page code runs in node ----------
def node(prog):
    r = subprocess.run(["node", "-e", prog], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[:800])
    return json.loads(r.stdout)


@needs_node
def test_X01_display_units_against_their_definitions():
    """1 psi, 1 inch, 1 pound and 1 pound-force by definition (NIST SP 811), and the way back."""
    src = (WEB / "js/core.js").read_text(encoding="utf-8")
    body = src[src.index("const UNITS = {"):src.index("const kdig")]
    out = node("const ls={get:(k,d)=>d};" + body.replace("const UNITS", "var UNITS").replace("const KIND", "var KIND")
               + ";const o={};for(const [u,s] of [['a',{p:'bar',t:'K',l:'mm',f:'N',m:'kg/s'}],['b',{p:'psi',t:'C',l:'in',f:'lbf',m:'lb/s'}]]){Object.assign(U,s);o[u]={};for(const k of ['P','T','Lmm','F','M'])"
                 "o[u][k]=[KIND[k].to(k==='Lmm'?0.123:4321.5),KIND[k].from(KIND[k].to(4321.5)),KIND[k].u()]}console.log(JSON.stringify(o))")
    want = dict(a=dict(P=4321.5 / 1e5, T=4321.5, Lmm=123.0, F=4321.5, M=4321.5),
                b=dict(P=4321.5 / 6894.757293168, T=4321.5 - 273.15, Lmm=0.123 / 0.0254, F=4321.5 / 4.4482216152605, M=4321.5 / 0.45359237))
    for s, w in want.items():
        for k, v in w.items():
            assert out[s][k][0] == pytest.approx(v, rel=1e-6), (s, k)
            assert out[s][k][1] == pytest.approx(4321.5, rel=1e-9)


@needs_node
def test_X07_undo_and_redo_against_a_list_of_states():
    """600 random edits, undos and redos against a plain list with a cursor."""
    src = (WEB / "js/engine.js").read_text(encoding="utf-8")
    prog = """
const isNum=v=>typeof v==='number'&&Number.isFinite(v),clone=o=>o===undefined?undefined:JSON.parse(JSON.stringify(o)),log=()=>{},api=async()=>({});
global.WebSocket=function(){};global.location={host:'x'};
const getPath=(o,p)=>p.split('.').reduce((c,s)=>c==null?undefined:c[s],o),setPath=(o,p,v)=>{const s=p.split('.');let c=o;for(const k of s.slice(0,-1)){if(c[k]==null)c[k]={};c=c[k]}c[s[s.length-1]]=v};
let now=0;Date.now=()=>now;
""" + src + """
let seed=7;const rnd=n=>{seed=(seed*1103515245+12345)%2147483648;return seed%n};
engine.load({operating:{pc:4e6,of:1.2},chamber:{eps:6},feed:null},{kind:'new'});
const snap=()=>JSON.stringify(engine.cfg);let list=[snap()],cur=0,bad=0,max=0;
for(let i=0;i<600;i++){now+=5000;const r=rnd(10);
 if(r<6){engine.edit(['operating.pc','operating.of','chamber.eps','feed'][rnd(4)],rnd(1000)+i/1000);list=list.slice(0,cur+1);list.push(snap());cur++}
 else if(r<8){engine.undo();if(cur>0&&engine.s.undo.length>=0)cur=Math.max(cur-1,0)}
 else{engine.redo();if(cur<list.length-1)cur++}
 max=Math.max(max,engine.s.undo.length);if(snap()!==list[cur])bad++}
console.log(JSON.stringify({bad,max,n:list.length}));process.exit(0)
"""
    out = node(prog)
    assert out["bad"] == 0 and out["max"] > 20


@needs_node
def test_W19_isp_losses_add_up_from_ideal_to_delivered():
    """The bars of the chart against raw differences: ideal x efficiency, minus divergence, boundary layer and reaction rates."""
    out = node("global.window=undefined;const F=require(" + json.dumps(str(WEB / "cae/js/fix5.js")) + ");console.log(JSON.stringify([F.ispChain({eta_cstar:.93,isp_sl:232.5,isp_sl_div:229.1},"
               "{isp_sl_delivered:226.0,d_isp_bl:2.2,d_isp_kin:0.9}),F.ispChain({eta_cstar:.93,isp_sl:232.5,isp_sl_div:229.1},null)]))")
    full, part = out
    bars = [i["v"] for i in full["items"] if i.get("t") is None]
    assert full["ideal"] == pytest.approx(232.5 / 0.93) and full["ideal"] + sum(bars) == pytest.approx(226.0, abs=1e-9)
    assert bars == pytest.approx([232.5 - 250.0, -3.4, -2.2, -0.9]) and part["delivered"] is None and part["items"][-1]["l"] == "Divergence loss only"


@needs_node
def test_W18_feed_pressure_steps_add_up():
    """Delivery less lines, orifice, injector and chamber is what is left for the jacket, by hand from the feed block of the demo."""
    from bsep_sim.server import compute
    d = json.loads(io.load(ROOT / "configs/demo_3kN_40bar.yaml").model_dump_json())
    d["feed"].update(dp_lines_fuel=1.5e5, dp_orifice_fuel=2.5e5)
    t = compute.tier1(EngineConfig.model_validate(d))
    f, pc = d["feed"], d["operating"]["pc"]
    left = f["p_fuel_delivery"] - 1.5e5 - 2.5e5 - f["dp_inj_over_pc_fuel"] * pc - pc
    assert t["feed"]["fuel"]["available_for_jacket"] == pytest.approx(left, abs=1.0)
    src = (WEB / "js/p_design.js").read_text(encoding="utf-8")
    fn = src[src.index("function waterfallConv"):src.index("document.addEventListener('click', e => { if (e.target.closest('#addFeed'))")]
    out = node("const KIND={P:{to:v=>v/1e5}},IC={},upr=()=>'bar',kv=(k,v)=>String(v/1e5),roList=x=>JSON.stringify(x);let items;const waterfallHTML=i=>{items=i;return ''};" + fn
               + f"const txt=waterfallConv({json.dumps(t['feed']['fuel'])},12.5e5,{pc},'Fuel',null,0.6,false);console.log(JSON.stringify({{items,txt}}))")
    steps = [i["v"] for i in out["items"] if i.get("t") is None]
    assert out["items"][0]["v"] + sum(steps) == pytest.approx(out["items"][-1]["v"]) == pytest.approx((left - 12.5e5) / 1e5)


# ---------- geometry and stability pages ----------
def test_W01_contour_against_circles_and_lines():
    """Demo engine: throat from the thrust equation, exit from the area ratio, arc radii 1.5 and 0.8 of the throat, a 35 deg cone, and the chamber
    volume from trapezoids."""
    from bsep_sim.server import compute
    cfg = io.load(ROOT / "configs/demo_3kN_40bar.yaml")
    g, c = compute.tier1(cfg, geometry_points=400)["geometry"], cfg.chamber
    x, r = np.array(g["contour_x_mm"]) * 1e-3, np.array(g["contour_r_mm"]) * 1e-3
    rt = r.min()
    assert abs(x[r.argmin()]) < 2e-4 and math.pi * rt ** 2 == pytest.approx(g["A_t"], rel=1e-6)
    assert r[-1] / rt == pytest.approx(math.sqrt(c.eps), rel=1e-6) and r[0] / rt == pytest.approx(math.sqrt(c.contraction), rel=1e-6)
    up = (x < 0) & (x > -c.r1_over_rt * rt * math.sin(math.radians(20)))
    assert np.allclose(r[up], rt + c.r1_over_rt * rt - np.sqrt((c.r1_over_rt * rt) ** 2 - x[up] ** 2), atol=2e-6)
    down = (x > 0) & (x < c.r2_over_rt * rt * math.sin(math.radians(15)))
    assert np.allclose(r[down], rt + c.r2_over_rt * rt - np.sqrt((c.r2_over_rt * rt) ** 2 - x[down] ** 2), atol=2e-6)
    slope = np.gradient(r, x)
    assert math.degrees(math.atan(-slope.min())) == pytest.approx(c.theta_conv_deg, abs=0.3)
    cone = (math.sqrt(c.eps) - 1) * rt + c.r2_over_rt * rt * (1 / math.cos(math.radians(15)) - 1)
    assert x[-1] == pytest.approx(c.l_frac * cone / math.tan(math.radians(15)), rel=2e-3)
    full = c.l_star * math.pi * rt ** 2
    v = np.trapezoid(math.pi * r[x <= 0] ** 2, x[x <= 0])
    assert v == pytest.approx(full, rel=2e-3)


def test_W25_stability_page_against_the_printed_formulas():
    """Gains of NASA TN D-3080 (Wenzel and Szuch) with a central difference of raw c*, and acoustic modes from the zeros of the Bessel derivative
    (1.8412, 3.0542, 3.8317, published tables)."""
    from bsep_sim.server import tier3
    c = methane(operating__fuel_T=298.15)
    out = tier3.run_task("stability", c, {})
    o, f = c.operating, c.feed
    cs = lambda of: _cea().get_Cstar(Pc=o.pc / PSI, MR=of)                                      # noqa: E731
    nu = (math.log(cs(o.of * 1.01)) - math.log(cs(o.of * 0.99))) / (math.log(1.01) - math.log(0.99))
    A, B = 0.5 / f.dp_inj_over_pc_ox * (o.of / (o.of + 1) + nu), 0.5 / f.dp_inj_over_pc_fuel * (1 / (o.of + 1) - nu)
    assert out["A_o"] == pytest.approx(A, rel=0.01) and out["B_f"] == pytest.approx(B, rel=0.02)
    for row in out["gain_map"][::12]:
        k = 0.5 / row["dp_over_pc"]
        assert row["K"] == pytest.approx(k, rel=1e-6) and row["gain_sum"] == pytest.approx(k * (abs(o.of / (o.of + 1) + nu) + abs(1 / (o.of + 1) - nu)), rel=0.02)
    a = out["acoustics"]
    mw, gam = _cea().get_Chamber_MolWt_gamma(Pc=o.pc / PSI, MR=o.of)
    sound = math.sqrt(gam * 8314.462618 / mw * _cea().get_Tcomb(Pc=o.pc / PSI, MR=o.of) / 1.8)
    assert a["c"] == pytest.approx(sound, rel=5e-3)
    for mode, z in (("1T", 1.8412), ("2T", 3.0542), ("1R", 3.8317)):
        assert a["modes"][mode] == pytest.approx(z * a["c"] / (math.pi * a["D_mm"] * 1e-3), rel=1e-3), mode
    assert a["modes"]["1L"] == pytest.approx(a["c"] / (2 * a["L_mm"] * 1e-3), rel=1e-6)


# ---------- files that leave the app ----------
def dxf_lines(text):
    """{layer: [(x, y)]} of the polylines and lines of a DXF, read pair by pair as the format is defined (group code, value)."""
    it = iter(text.splitlines())
    pairs = [(int(a), b.strip()) for a, b in zip(it, it)]
    out, layer, x, on = {}, None, None, False
    for code, v in pairs:
        if code == 0:
            on = v in ("LWPOLYLINE", "VERTEX", "LINE")
        elif on and code == 8:
            layer = v
        elif on and code in (10, 11):
            x = float(v)
        elif on and code in (20, 21):
            out.setdefault(layer, []).append((x, float(v)))
    return out


def test_X10_exported_files_hold_the_engine_worked_out_by_hand():
    """Contour CSV and DXF, channel CSV and the YAML of the demo, read back with the format rules. Throat from F = Cf Pc At is shared, the other radii
    are by hand, and a channel's rib and pitch come from the circle through its floor."""
    import csv
    import io as sio

    from bsep_sim.server import app
    cfg = io.load(ROOT / "configs/demo_3kN_40bar.yaml")
    rows = list(csv.DictReader(sio.StringIO(app._export_geometry(cfg, "csv", "contour"))))
    x, r = (np.array([float(q[k]) for q in rows]) for k in ("x_mm", "r_mm"))
    dxf = dxf_lines(app._export_geometry(cfg, "dxf", "contour"))
    both = np.array(dxf["CONTOUR"])
    dx, mirror = both[both[:, 1] > 0], both[both[:, 1] < 0]
    assert np.array_equal(dx, mirror * [1, -1]) and {y for _, y in dxf["AXIS"]} == {0.0}
    c = cfg.chamber
    for xs, rs in ((x, r), (dx[:, 0], dx[:, 1])):
        rt = rs.min()
        assert rs[-1] / rt == pytest.approx(math.sqrt(c.eps), rel=1e-4) and rs[0] / rt == pytest.approx(math.sqrt(c.contraction), rel=1e-4)
        assert 12.0 < rt < 13.2 and abs(xs[rs.argmin()]) < 0.2                          # mm in both files
    assert np.interp(-20.0, x, r) == pytest.approx(np.interp(-20.0, dx[:, 0], dx[:, 1]), abs=2e-3)
    ch = [{k: float(v) if v not in ("", "None") else math.nan for k, v in q.items()} for q in csv.DictReader(sio.StringIO(app._export_geometry(cfg, "csv", "channels")))]
    k = cfg.cooling[0]
    q = min(ch, key=lambda q: abs(q["x_mm"]))
    floor = q["r_channel_floor_mm"]
    assert floor == pytest.approx(np.interp(q["x_mm"], x, r) + k.wall.throat * 1e3, abs=0.03)
    assert q["r_channel_roof_mm"] - floor == pytest.approx(k.height.throat * 1e3, abs=0.03)


def test_X17_live_result_against_the_full_property_model():
    """The live page uses a table of the coolant. The same designs are run with the property model itself, for four inputs changed in turn."""
    from bsep_sim.engine import analysis
    from bsep_sim.server import compute
    base = json.loads(io.load(ROOT / "configs/demo_3kN_40bar.yaml").model_dump_json())
    base.update(losses=None, transient=None, structures=None)
    base["cooling"][0]["n_stations"] = 40
    seen = []
    for change in ({}, dict(operating__pc=45e5), dict(cooling__0__n_stations=80), dict(cooling__0__wall=dict(chamber=1e-3, throat=1e-3, exit=1e-3)), dict(operating__of=1.4)):
        d = json.loads(json.dumps(base))
        for k, v in change.items():
            *p, last = [int(s) if s.isdigit() else s for s in k.split("__")]
            functools.reduce(lambda t, s: t[s], p, d)[last] = v
        cfg = EngineConfig.model_validate(d)
        live = compute.tier2(cfg, dict(hand_checks=False))["summary"]
        full = analysis.analyze(cfg, ipa_table=False).summary
        assert live["T_wg_max"] == pytest.approx(full["T_wg_max"], abs=0.5) and live["fuel_p_margin"] == pytest.approx(full["fuel_p_margin"], abs=2e3)
        seen.append(round(live["T_wg_max"], 3))
    assert len(set(seen)) == len(seen)                                                # every one of the inputs moves the live result


# ---------- charts and tables ----------
def test_W16_throttle_chart_against_raw_cea():
    """The same throat and nozzle at other chamber pressures: thrust, flow and Isp from raw CEA, and separation from Schmucker's printed
    formula, p_sep / p_amb = (1.88 M - 1)^-0.64, at the exit Mach number of CEA."""
    from bsep_sim.engine import analysis as an
    cfg = methane(operating__fuel_T=298.15)                      # the state of the GCH4 card
    r_t = an.analyze(cfg, run_regen=False).contour.r_t
    of, eps, eta = cfg.operating.of, cfg.chamber.eps, cfg.operating.eta_cstar
    pcs = [9e5, 18e5, 24e5, 30e5, 36e5]
    rows = an.throttle_map(cfg, pcs, workers=1)
    c = _cea()
    for pc, r in zip(pcs, rows):
        want = _raw(pc, of, eps, r_t, eta)
        assert r["pc_bar"] == pytest.approx(pc / BAR) and r["mdot"] == pytest.approx(want["mdot"], rel=3e-3)
        assert r["thrust_sl_ideal_N"] == pytest.approx(want["thrust"], rel=5e-3)
        assert r["isp_sl_ideal"] == pytest.approx(want["thrust"] / want["mdot"] / G0, rel=5e-3)
        mach = c.get_MachNumber(Pc=pc / PSI, MR=of, eps=eps)
        margin = want["pe"] / (ATM * (1.88 * mach - 1) ** -0.64)
        # the margin in the chart takes p_sep where the flow would separate, not at the exit, so only the verdict is compared
        assert abs(margin - 1) > 0.15 and bool(r["nozzle_separated"]) == (margin < 1)
    assert rows[0]["nozzle_separated"] and not rows[-1]["nozzle_separated"]


def _t05(**temperatures):
    """What to set for two fires, from the throat equation with raw CEA and one orifice equation for each propellant."""
    import CoolProp.CoolProp as CP
    hw = freeze(methane(operating__fuel_T=111.6))          # both liquid at the boiling point, as on their CEA cards
    At, eta = math.pi * hw.r_t ** 2, 0.93
    want = [(28e5, 2.8, 4.0), (22e5, 3.2, 6.0)]
    plan = od.plan_fires(hw, [od.FireSetting(pc=p, of=m, eta_cstar=eta, burn=b, **temperatures) for p, m, b in want], spread={"published": 1.0}, workers=1)
    for (pc, of, burn), r in zip(want, plan.rows()):
        mdot = pc * At / (_cea("CH4").get_Cstar(Pc=pc / PSI, MR=of) * 0.3048 * eta)
        assert (r["pc_bar"], r["of"], r["burn_s"]) == pytest.approx((pc / BAR, of, burn))
        assert (r["mdot_ox"], r["mdot_fuel"]) == pytest.approx((mdot * of / (1 + of), mdot / (1 + of)), rel=3e-3)
        for key, m, cda, k, fluid, T in (("p_ox_set_barg", r["mdot_ox"], hw.cda_ox.value, hw.k_lines_ox, "Oxygen", 90.17),
                                         ("p_fuel_set_barg", r["mdot_fuel"], hw.cda_fuel.value, hw.k_lines_fuel, "Methane", 111.6)):
            rho = CP.PropsSI("D", "T", T, "P", 40e5, fluid)
            assert r[key] == pytest.approx((pc + (m / cda) ** 2 / (2 * rho) + k * m ** 2 / rho - ATM) / BAR, rel=0.01)


def test_T05_plan_gives_the_flows_and_supply_pressures_of_two_orifices():
    """The time traces of the plan are not covered."""
    _t05(fuel_T=111.6)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="FAILED comparison: without a fuel temperature a fire takes 293.15 K (FireSetting.fuel_T) and not the "
                                       "111.6 K of the design, so liquid methane is taken as a gas")
def test_T05_plan_of_a_cold_fuel_with_no_temperature_given():
    _t05()


def _page_csv(head, rows):
    core = (WEB / "js/core.js").read_text(encoding="utf-8")
    line = "\n".join(x for x in core.splitlines() if x.startswith(("const csvSafe", "const csvOf")))
    text = node(f"const isNum = v => typeof v === 'number' && isFinite(v); {line}; console.log(JSON.stringify(csvOf({json.dumps(head)}, {json.dumps(rows)})))")
    import csv
    return list(csv.reader(text.splitlines()))


@needs_node
def test_W32_csv_download_is_read_back_as_the_table():
    """The text that the page saves, read by another CSV reader: numbers in full, text with commas and quotes, empty cells."""
    rows = [["liner, hot", 0.1234567890123, None], ['the "short" one', -1.5e-7, 3]]
    got = _page_csv(["name", "x_mm", "n"], rows)
    assert got[0] == ["name", "x_mm", "n"]
    assert [[r[0], float(r[1]), r[2]] for r in got[1:]] == [["liner, hot", 0.1234567890123, ""], ['the "short" one', -1.5e-7, "3"]]


@needs_node
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="FAILED comparison: a column name with a comma, such as 'x, mm' of the figures, is not quoted by csvOf "
                                       "(web/js/core.js), so the header has one name more than the rows have cells")
def test_W32_column_names_with_a_comma():
    got = _page_csv(["series", "x, mm", "value"], [["hot wall", 1.0, 900.0]])
    if len(got) != 2 or len(got[1]) != 3:
        raise RuntimeError("the page code did not write two lines")          # another fault does not count as the expected one
    assert got[0] == ["series", "x, mm", "value"] and len(got[1]) == 3
