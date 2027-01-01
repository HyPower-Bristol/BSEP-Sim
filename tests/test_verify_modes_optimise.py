# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent checks of the design modes and the optimiser: raw NASA CEA with an IPA card written here, the throat and orifice
equations by hand, problems with analytic optima, trying every design, and published standard-atmosphere values."""
import contextlib
import csv
import io as sio
import itertools
import math
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
import yaml

with contextlib.redirect_stdout(sio.StringIO()):
    from rocketcea.cea_obj import CEA_Obj, add_new_fuel

from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.optimise import Constraint, Method, Objective, Study, StudySpec, Variable, problems, run_study, sweeps
from bsep_sim.optimise.problem import Problem, StateError
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
DEMO = design_path("demo_3kN_40bar")
G0, PSI, ATM, ETA = 9.80665, 6894.757293168, 101325.0, 0.93
SOLVE = {"state": "solve"}

# Liquid 2-propanol: dfH(298.15) = -75.77 kcal/mol (Chao and Rossini 1965), less cp 155 J/(mol K) x 5 K to 293.15 K. LOx: CEA's own card.
add_new_fuel("IPAverify", "fuel IPAv C 3 H 8 O 1 wt%=100. h,cal=-75955 t(k)=293.15")


@lru_cache(maxsize=None)
def cea(pc, of=1.2, eps=6.0):
    """(c* m/s, sea-level Cf, exit pressure Pa) of shifting equilibrium, straight from RocketCEA."""
    c = CEA_Obj(oxName="LOX", fuelName="IPAverify")
    cs = c.get_Cstar(Pc=pc / PSI, MR=of) * 0.3048
    cf = c.get_PambCf(Pamb=ATM / PSI, Pc=pc / PSI, MR=of, eps=eps)[1]
    return cs, cf, pc / c.get_PcOvPe(Pc=pc / PSI, MR=of, eps=eps)


def size(thrust=3000.0, pc=40e5, of=1.2, eps=6.0, eta=ETA):
    """At = F / (Cf pc), mdot = pc At / (eta c*)."""
    cs, cf, pe = cea(pc, of, eps)
    at = thrust / (cf * pc)
    mdot = pc * at / (eta * cs)
    return dict(d_t=2 * math.sqrt(at / math.pi), at=at, mdot=mdot, mdot_fuel=mdot / (1 + of), mdot_ox=mdot * of / (1 + of), cf=cf, pe=pe, cstar=eta * cs, isp=eta * cs * cf / G0)


def demo_dict(**top):
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    d.update(structures=None, losses=None, transient=None, injector=None)
    d.update(top)
    return d


def bare(**chamber):
    d = demo_dict(cooling=None, feed=None, deposit=None, gas_side=None)
    d["chamber"].update(chamber)
    return d


def light(stations=30, **top):
    d = demo_dict(**{**dict(deposit=None, gas_side=None), **top})
    d["cooling"][0]["n_stations"] = stations
    return d


# --- M01, M02: given and solved quantities -----------------------------------------------------------------------------

@pytest.mark.parametrize("given, out", [
    (dict(thrust=2500, pc=43e5, of=1.35, eps=5.5), dict(d_t=SOLVE)),
    (dict(thrust=2500, d_t="d_t", of=1.35, eps=5.5), dict(pc=SOLVE)),
    (dict(mdot="mdot", d_t="d_t", of=1.35, eps=5.5), dict(pc=SOLVE)),
    (dict(mdot_ox="mdot_ox", pc=43e5, of=1.35, eps=5.5), {}),
    (dict(mdot_fuel="mdot_fuel", pc=43e5, of=1.35, eps=5.5), {}),
    (dict(thrust=2500, mdot="mdot", pc=43e5, of=1.35, eps=5.5), dict(eta_cstar=SOLVE)),
    (dict(thrust=2500, pc=43e5, of=1.35, pe="pe"), dict(eps=SOLVE)),
])
def test_solved_states_invert_the_hand_calculation(given, out):
    """The quantities of one design by hand (raw CEA) are given in turn and the rest solved. Every answer must be that design."""
    h = size(2500, 43e5, 1.35, 5.5)
    s = Problem(str(DEMO), {**{k: h[v] if isinstance(v, str) else v for k, v in given.items()}, **out}).solve()
    want = dict(pc=43e5, of=1.35, eps=5.5, eta_cstar=ETA, thrust=2500, d_t=h["d_t"], mdot=h["mdot"])
    for k, v in want.items():
        assert s["values"][k] == pytest.approx(v, rel=1e-4), k


def test_new_design_range_target_and_limit_states():
    """M02 and M01: thrust, Pc, O/F and area ratio fixed. A target is an equation, a range is a sweep, a limit is judged at the value itself."""
    v = Problem(str(DEMO), {"thrust": 3000, "pc": 40e5, "of": 1.2, "eps": 6.0}).solve()["values"]
    for k in ("d_t", "mdot", "mdot_fuel", "mdot_ox", "cf", "isp"):
        assert v[k] == pytest.approx(size()[k], rel=1e-4), k
    res = analysis.analyze(EngineConfig.model_validate(bare()))
    assert 2e-3 * res.summary["r_t_mm"] == pytest.approx(size()["d_t"], rel=1e-4) and res.mdot == pytest.approx(size()["mdot"], rel=1e-4)
    t = Problem(str(DEMO), {"thrust": {"state": "target", "value": 3000}, "d_t": 0.022, "pc": SOLVE}).solve()["values"]
    assert t["pc"] * math.pi * 0.011 ** 2 * cea(round(t["pc"]))[1] == pytest.approx(3000, rel=1e-4)
    r = Problem(str(DEMO), {"thrust": 3000, "of": {"state": "range", "min": 1.0, "max": 1.6, "n": 4}, "isp": {"state": "limit", "min": 0}}).solve()
    assert [x["of"] for x in r["rows"]] == pytest.approx([1.0, 1.2, 1.4, 1.6])
    for x in r["rows"]:
        assert x["d_t"] == pytest.approx(size(of=round(x["of"], 6))["d_t"], rel=1e-4)
    for lim, ok in ((v["mdot"], True), (v["mdot"] * (1 - 1e-9), False)):          # a limit at the value itself passes
        assert Problem(str(DEMO), {"mdot": {"state": "limit", "max": lim}, "thrust": 3000}).solve()["limits"][0]["ok"] is (lim >= v["mdot"]) is ok


@pytest.mark.parametrize("name, lo, hi", [("thrust", 2000, 2600), ("isp", 200, 220)])
def test_a_range_on_a_result_is_refused(name, lo, hi):
    with pytest.raises(StateError, match="range on a result"):
        Problem(str(DEMO), {"d_t": 0.022, "pc": 40e5, name: {"state": "range", "min": lo, "max": hi, "n": 3}})


@pytest.mark.parametrize("name, lim", [("thrust", dict(min=100)), ("d_t", dict(max=0.03))])
def test_a_limit_does_not_free_the_size(name, lim):
    assert Problem(str(DEMO), {name: {"state": "limit", **lim}}).solve()["values"]["thrust"] == pytest.approx(3000)


@pytest.mark.parametrize("q", [dict(isp=220, eps=SOLVE), dict(cstar=1400, eta_cstar=SOLVE)])
def test_a_target_that_holds_no_size_keeps_the_design_size(q):
    assert Problem(str(DEMO), q).solve()["values"]["thrust"] == pytest.approx(3000)


# --- M10: over- and under-determined sets ------------------------------------------------------------------------------

def test_every_set_of_givens_is_counted_as_by_hand():
    """Four degrees of freedom: Pc, O/F, area ratio, size (thrust or flow). Strict mode: nothing comes from the design."""
    pool = dict(pc=40e5, of=1.2, eps=6.0, thrust=3000.0, mdot=1.3)
    for n in range(len(pool) + 1):
        for keys in itertools.combinations(pool, n):
            d = Problem(str(DEMO), {k: pool[k] for k in keys}, strict=True).dof()
            free = 4 - sum(k in keys for k in ("pc", "of", "eps"))
            eqs = sum(k in keys for k in ("thrust", "mdot"))
            assert d["ok"] == (free == eqs), keys
            if eqs < free:
                assert "under-determined" in d["message"], keys
            elif eqs > free:
                assert "cannot all hold" in d["message"] or "Free one of" in d["message"], keys


def test_the_fix_list_names_what_is_free():
    m = Problem(str(DEMO), {"thrust": 3000.0}, strict=True).dof()["message"]
    assert all(f"fix {w}" in m for w in ("pc", "of", "eps"))


def test_the_over_determined_fix_list_leaves_out_what_cannot_move_thrust():
    """Thrust = Cf pc At, so c* efficiency does not move it on a given throat and chamber pressure."""
    with pytest.raises(StateError) as e:
        Problem(str(DEMO), {"thrust": 2500.0, "d_t": 0.024}).solve()
    assert "Free one of: pc, of, eps," in str(e.value) and "eps, eta_cstar" not in str(e.value)


# --- M03 to M07: presets on fixed or resized hardware -------------------------------------------------------------------

@pytest.mark.parametrize("thrust, pc, rule", [(4200.0, 55e5, "geometric"), (1500.0, 30e5, "velocity")])
def test_resize_at_a_new_thrust_and_pressure(thrust, pc, rule):
    """M03: At = F / (Cf pc) with Cf of the new pressure. Widths scale with the throat radius, or with the root of the flow."""
    from bsep_sim.engine.presets import resize_only
    cfg = io.load(DEMO)
    r = resize_only(cfg, thrust=thrust, pc=pc, channel_rule=rule)
    new, old = size(thrust, pc), size()
    f = new["d_t"] / old["d_t"] if rule == "geometric" else math.sqrt(new["mdot"] / old["mdot"])
    assert r.d_t_new == pytest.approx(new["d_t"], rel=1e-4) and r.factor == pytest.approx(f, rel=1e-3)
    assert r.config.cooling[0].width.throat == pytest.approx(1.4e-3 * f, rel=1e-3) and r.config.cooling[0].n_channels == 24


def test_change_nozzle_only_and_channels_only():
    """M04, M05: the throat stays, so thrust goes with Cf of the new area ratio and the flow not at all. A channel change moves neither."""
    from bsep_sim.optimise.evaluate import Problem as Ev
    for path, vals, extra in (("@extension.eps", (8.0, 10.0), dict(macros={})), ("cooling.0.n_channels", (20, 30), {})):
        s = StudySpec(name="n", base=light(), variables=[Variable(path=path, low=vals[0], high=vals[1], kind="int" if "n_ch" in path else "float")],
                      objectives=[Objective(metric="thrust_N")], record=["mdot_kg_s", "r_t_mm"], ipa_table=True, **extra)
        for x in vals:
            rec = Ev(s).evaluate({path: x})
            m = {k.split("@")[0]: v for k, v in rec["metrics"].items()}
            assert rec["status"] == "ok", rec["reason"]
            eps = x if path.startswith("@") else 6.0
            assert m["thrust_N"] == pytest.approx(3000 * cea(40e5, eps=eps)[1] / cea(40e5)[1], rel=1e-4)
            assert m["mdot_kg_s"] == pytest.approx(size()["mdot"], rel=1e-4) and 2e-3 * m["r_t_mm"] == pytest.approx(size()["d_t"], rel=1e-4)
        d = Ev(s).design({path: vals[1]})
        if path.startswith("@"):
            assert d["cooling"][0]["n_channels"] == 24 and EngineConfig.model_validate(d).feed == EngineConfig.model_validate(Ev(s).base).feed
        else:
            assert d["chamber"] == Ev(s).base["chamber"] and d["feed"] == Ev(s).base["feed"]


@pytest.fixture(scope="module")
def hardware():
    from bsep_sim.engine.hardware import freeze
    return freeze(io.load(DEMO))


def lox_density(p, T=90.17):
    from CoolProp.CoolProp import PropsSI
    return PropsSI("D", "T", T, "P", p, "Oxygen")


def predict(hw, **kw):
    from bsep_sim.engine.offdesign import FireSetting, predict_fire
    p = predict_fire(hw, FireSetting(eta_cstar=ETA, **kw), fast=True, suggest_backpressure=False)
    assert p.ok, p.infeasible
    return p


def check_hardware(p, at, cda_ox):
    """pc = mdot eta c* / At and dp_ox = (mdot / CdA)^2 / (2 rho), by hand."""
    v = p.performance
    assert v["pc"] * at == pytest.approx(v["mdot_total"] * ETA * cea(round(v["pc"]), round(v["of"], 6))[0], rel=3e-3)
    assert p.injector["dp_ox"] == pytest.approx((v["mdot_ox"] / cda_ox) ** 2 / (2 * lox_density(v["pc"] * 1.2)), rel=1e-2)


def design_cda_ox():
    """CdA = design flow / sqrt(2 rho dp), dp = 0.2 pc, density at 1.2 pc."""
    return size()["mdot_ox"] / math.sqrt(2 * lox_density(48e5) * 0.2 * 40e5)


def test_reused_injector_and_hardware_on_test_day(hardware):
    """M06, M07: the design's CdA and throat are held at other delivery flows. Then a measured throat and a measured CdA replace them."""
    from bsep_sim.engine.hardware import CdAValue
    at, cda = size()["at"], design_cda_ox()
    assert hardware.cda_ox.value == pytest.approx(cda, rel=3e-3) and math.pi * hardware.r_t ** 2 == pytest.approx(at, rel=1e-4)
    check_hardware(predict(hardware, mdot_ox=0.55, mdot_fuel=0.40), at, cda)
    built = hardware.with_as_built(throat_diameter=26.0e-3, cda_ox=CdAValue(value=0.9 * cda, kind="measured", fluid="LOX"))
    check_hardware(predict(built, mdot_ox=0.55, mdot_fuel=0.40), math.pi * 0.013 ** 2, 0.9 * cda)


def test_reused_injector_in_a_resized_engine():
    """M06: the small engine's CdA in the 4.5 kN engine at a delivery pressure that leaves the design Pc."""
    from bsep_sim.engine.offdesign import FireSetting
    from bsep_sim.engine.presets import resize_only, reuse_injector
    cfg = io.load(DEMO)
    p, hw, _ = reuse_injector(cfg, FireSetting(pc=30e5, of=1.3, eta_cstar=ETA), into=resize_only(cfg, thrust=4500.0).config, fast=True)
    check_hardware(p, size(4500.0)["at"], design_cda_ox())
    assert p.performance["pc"] == pytest.approx(30e5) and p.performance["of"] == pytest.approx(1.3)


# --- M08: match a measured fire ----------------------------------------------------------------------------------------

def test_a_made_up_fire_gives_back_its_efficiency_and_flow_area(hardware):
    """A record made by hand with eta_c* 0.90, oxidiser CdA 1.07 times the design's. No heat load: its value would only come from the code."""
    from bsep_sim.engine.offdesign import Measured, compare_fire
    mo, mf, at, cda = 0.60, 0.48, math.pi * hardware.r_t ** 2, 1.07 * design_cda_ox()
    pc = 40e5
    for _ in range(8):
        pc = (mo + mf) * 0.90 * cea(round(pc), round(mo / mf, 6))[0] / at
    pox = pc + (mo / cda) ** 2 / (2 * lox_density(1.2 * pc))
    c = compare_fire(hardware, Measured(label="f", source="by hand", pc=pc, mdot_ox=mo, mdot_fuel=mf, p_ox_manifold=pox, p_amb=ATM), infer_heat=False)
    assert c.inferred.eta_cstar == pytest.approx(0.90, rel=3e-3) and c.inferred.cda_ox == pytest.approx(cda, rel=1e-2)


# --- O06, K05: metrics, sweeps and trade tables ------------------------------------------------------------------------

def test_objective_metrics_by_hand():
    """O06: each derived metric against the throat equation, raw CEA, the pressure budget added up, and the tank volumes."""
    from bsep_sim.optimise import metrics as mt
    d = light()
    d["feed"].update(mdot_fuel_max=1.4, mdot_ox_max=3.0)
    res = analysis.analyze(EngineConfig.model_validate(d), ipa_table=True, judge_wall=False)
    flight = yaml.safe_load((ROOT / "configs/flight_example.yaml").read_text(encoding="utf-8"))
    par = {"pressure_margin_stacked_bar": dict(dp_factor=1.5, manifold_bar=2.0, injector_cd_bar=1.0), **{n: dict(flight=flight) for n in ("flight_burn_s", "liftoff_mass_kg")}}
    m = mt.compute(["thrust_N", "mdot_kg_s", "mdot_fuel_kg_s", "mdot_ox_kg_s", "isp_ideal_s", "cstar_m_s", "r_t_mm", "jacket_dp_bar", "pressure_margin_bar",
                    "ox_pressure_margin_bar", "pressure_margin_stacked_bar", "mdot_fuel_margin_kg_s", "mdot_ox_margin_kg_s", "flight_burn_s", "liftoff_mass_kg"], res, par)
    h = size()
    for k, v in dict(thrust_N=3000, mdot_kg_s=h["mdot"], mdot_fuel_kg_s=h["mdot_fuel"], mdot_ox_kg_s=h["mdot_ox"], isp_ideal_s=h["isp"], cstar_m_s=h["cstar"], r_t_mm=500 * h["d_t"]).items():
        assert m[k] == pytest.approx(v, rel=1e-4), k
    dp = m["jacket_dp_bar"]
    fuel = 72 - (40 * 1.2 + 1.5 + dp)          # delivery - (Pc + injector 0.2 Pc + lines + jacket), bar. The march closes the jacket outlet pressure to under 0.01 bar
    assert m["pressure_margin_bar"] == pytest.approx(fuel, abs=0.01) and m["ox_pressure_margin_bar"] == pytest.approx(72 - 48, abs=1e-9)
    assert m["pressure_margin_stacked_bar"] == pytest.approx(fuel - 0.5 * dp - 2 - 1, abs=0.01)
    assert m["mdot_fuel_margin_kg_s"] == pytest.approx(1.4 - h["mdot_fuel"], abs=2e-3) and m["mdot_ox_margin_kg_s"] == pytest.approx(3.0 - h["mdot_ox"], abs=2e-3)
    tanks = [0.95 * math.pi * t["radius"] ** 2 * t["length"] * t["density"] for t in (flight["ox_tank"], flight["fuel_tank"])]
    burn = min(tanks[0] / h["mdot_ox"], tanks[1] / h["mdot_fuel"])          # the tank that runs out first sets it, the other is part filled
    assert m["flight_burn_s"] == pytest.approx(burn, rel=1e-4)
    assert m["liftoff_mass_kg"] == pytest.approx(sum(x["mass"] for x in flight["dry"]) + h["mdot"] * burn, rel=1e-4)


def test_performance_sweeps_by_hand():
    """K05. US Standard Atmosphere 1976 (geometric altitude): 5 km 54 048 Pa, 10 km 26 500 Pa. F(h) = F + (101 325 - p(h)) At eps."""
    cfg = EngineConfig.model_validate(bare())
    h = size()
    a = sweeps.sweep_altitude(cfg, alt=[0, 5000, 10000]).rows
    assert [r["thrust_N"] for r in a] == pytest.approx([3000 + (ATM - p) * h["at"] * 6 for p in (ATM, 54048, 26500)], rel=1e-4)
    v = sweeps.sweep_lstar(cfg, l_star=[0.8, 1.6]).rows
    assert [r["v_chamber_cm3"] for r in v] == pytest.approx([l * h["at"] * 1e6 for l in (0.8, 1.6)], rel=1e-4)
    b = sweeps.sweep_burn(cfg, v_fuel_l=[10.0], v_ox_l=[10.0]).rows[0]
    assert b["t_fuel_s"] == pytest.approx(b["m_fuel_kg"] / h["mdot_fuel"], rel=1e-4) and b["m_fuel_kg"] == pytest.approx(7.86, rel=0.01)          # IPA 786 kg/m3 at 20 degC
    assert b["t_ox_s"] == pytest.approx(0.010 * lox_density(10e5) / h["mdot_ox"], rel=5e-3) and b["burn_s"] == min(b["t_fuel_s"], b["t_ox_s"])
    best = sweeps.sweep_eps(cfg).hand["eps_pe_equals_pa_CEA"]
    assert cea(40e5, eps=round(best, 6))[2] == pytest.approx(ATM, rel=5e-3)


def test_trade_table_of_a_study_file(tmp_path, capsys):
    """K05, O11: `bsep trade` writes a grid whose every row is the hand calculation."""
    from bsep_sim import cli
    s = dict(name="t", base=bare(), variables=[dict(path="operating.pc", low=30, high=50, scale=1e5, levels=3), dict(path="operating.of", low=1.1, high=1.3, levels=2)],
             objectives=[dict(metric="mdot_kg_s")], record=["r_t_mm"])
    (tmp_path / "s.yaml").write_text(yaml.safe_dump(s), encoding="utf-8")
    assert cli.main(["trade", str(tmp_path / "s.yaml"), "-o", str(tmp_path / "out"), "--workers", "1"]) == 0
    rows = [r for r in csv.DictReader((tmp_path / "out/designs.csv").open(encoding="utf-8")) if r["tag"].startswith("grid")]
    assert {(float(r["operating.pc"]), float(r["operating.of"])) for r in rows} | {(40.0, 1.2)} >= set(itertools.product((30.0, 50.0), (1.1, 1.3)))
    for r in rows:
        h = size(pc=float(r["operating.pc"]) * 1e5, of=float(r["operating.of"]))
        assert float(r["mdot_kg_s@base"]) == pytest.approx(h["mdot"], rel=1e-4) and float(r["r_t_mm@base"]) == pytest.approx(500 * h["d_t"], rel=1e-4)
    assert ET.parse(tmp_path / "out/study.svg").getroot().tag.endswith("svg")


# --- O07: robust study -------------------------------------------------------------------------------------------------

def test_robust_study_finds_what_trying_every_design_in_every_case_finds():
    heights, scales = (1.2e-3, 1.4e-3, 1.5e-3, 1.8e-3), (1.0, 1.4)          # 1.4 mm is the design's own, which a study runs first
    path = "cooling.0.height.throat"

    def run(h, k):
        d = light(gas_side=dict(scale=k))
        d["cooling"][0]["height"]["throat"] = h
        s = analysis.analyze(EngineConfig.model_validate(d), ipa_table=True, judge_wall=False).summary
        return s["T_wg_max"], s["c0_IPA_dp"] / 1e5
    every = {h: [run(h, k) for k in scales] for h in heights}          # both cases of every design
    worst = {h: (max(t for t, _ in v), max(p for _, p in v)) for h, v in every.items()}
    limit = sum(sorted(p for _, p in worst.values())[1:3]) / 2          # two designs pass, two do not
    best = min((h for h in heights if worst[h][1] <= limit), key=lambda h: worst[h][0])
    s = StudySpec(name="r", base=light(), variables=[Variable(path=path, low=heights[0], high=heights[-1], levels=3)], objectives=[Objective(metric="T_wg_max_K")],
                  constraints=[Constraint(metric="jacket_dp_bar", op="<=", limit=limit)], cases={f"k{k}": dict(gas_side=dict(scale=k)) for k in scales},
                  method=Method(name="grid"), ipa_table=True)
    r = Study(s, workers=0).run()
    rows = r.designs.set_index(r.designs[path].round(6))
    for h in heights:
        assert rows.loc[h, "obj:T_wg_max_K@worst"] == pytest.approx(worst[h][0], rel=1e-9) and rows.loc[h, "con:jacket_dp_bar@worst"] == pytest.approx(worst[h][1], rel=1e-9)
        assert bool(rows.loc[h, "status"] == "infeasible") == (worst[h][1] > limit)
    assert r.best[path] == pytest.approx(best)


# --- O08, O09, O11: analytic problems ----------------------------------------------------------------------------------

def disc(v):
    return dict(f=v["x"], s=v["x"] ** 2 + v["y"] ** 2)


def test_closest_feasible_point_of_a_disc_and_the_count_of_violations():
    """O08: from (1.5, 1.2) the closest point of x^2 + y^2 <= 1 is the start over its length. The search itself goes to (-1, 0)."""
    s = StudySpec(name="c", variables=[Variable(path="x", low=-2, high=2, start=1.5), Variable(path="y", low=-2, high=2, start=1.2)], objectives=[Objective(metric="f")],
                  constraints=[Constraint(metric="s", op="<=", limit=1.0)], method=Method(name="de", popsize=8, maxiter=10, closest_evals=80, seed=1))
    r = Study(s, evaluator=disc, workers=0).run()
    c = r.info["closest"]
    got = {q["path"]: q["value"] for q in c["changes"]}
    assert (got["x"], got["y"]) == pytest.approx(tuple(np.array([1.5, 1.2]) / math.hypot(1.5, 1.2)), abs=3e-3)
    assert c["limits"][0]["n_violated"] == int((r.designs["x"] ** 2 + r.designs["y"] ** 2 > 1 + 1e-9).sum())


def test_parallel_and_saved_study_against_the_formula(tmp_path):
    """O09, O11: four processes. Every row of the CSV is (x-1)^2 + (y-2)^2, the grid is whole, the best row is the best of every feasible one."""
    s = StudySpec(name="g", variables=[Variable(path="x", low=-1, high=2), Variable(path="y", low=0, high=3)], objectives=[Objective(metric="f")],
                  constraints=[Constraint(metric="s", op="<=", limit=2)], method=Method(name="grid", levels=7))
    r = run_study(s, tmp_path, evaluator=problems.quadratic, workers=4)
    rows = list(csv.DictReader((tmp_path / "designs.csv").open(encoding="utf-8")))
    grid = set(itertools.product(np.linspace(-1, 2, 7), np.linspace(0, 3, 7)))
    have = {(float(q["x"]), float(q["y"])) for q in rows}
    assert grid <= have and len(rows) == len(have)
    for q in rows:
        x, y = float(q["x"]), float(q["y"])
        assert float(q["f@base"]) == pytest.approx((x - 1) ** 2 + (y - 2) ** 2, abs=1e-12) and (q["status"] == "ok") == (x + y <= 2 + 1e-9)
    assert r.best["obj:f@worst"] == pytest.approx(min((x - 1) ** 2 + (y - 2) ** 2 for x, y in grid if x + y <= 2 + 1e-9))
    assert ET.parse(tmp_path / "study.svg").getroot().tag.endswith("svg")


# --- O13: known part of the uncertainty --------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["standard", "limit"])
def test_stated_errors_are_propagated_as_by_hand(kind):
    """mdot = F / (eta c* Cf): JCGM 100 root sum of squares for standard uncertainties, plain sum for limits of error. 1/eta is taken at both ends."""
    from bsep_sim.optimise.uncertainty import uncertainty
    errs = [dict(input="thrust", plus_minus=60.0, kind=kind, source="made-up certificate"), dict(input="eta_cstar", plus_minus=0.02, kind=kind, source="made-up certificate")]
    cfg = EngineConfig.model_validate({**bare(), "stated_errors": errs})
    d = uncertainty(cfg, outputs=["mdot_kg_s"], workers=1)[0]["outputs"]["mdot_kg_s"]
    m = size()["mdot"]
    up_f, up_e, dn_e = m * 60 / 3000, m * (ETA / (ETA - 0.02) - 1), m * (1 - ETA / (ETA + 0.02))
    if kind == "standard":
        assert d["standard"] == pytest.approx(math.hypot(up_f, up_e), rel=1e-4) and d["interval"] is None
    else:
        assert d["interval"] == pytest.approx([m - up_f - dn_e, m + up_f + up_e], rel=1e-3) and d["standard"] is None


# --- O14: surrogate ----------------------------------------------------------------------------------------------------

def test_surrogate_surface_is_the_cubic_spline_solved_here():
    """O14: cubic radial basis r^3 with a linear tail through the fitted points, solved with numpy, and the stated errors from it."""
    from bsep_sim.optimise import surrogate as su
    s = su.build(EngineConfig.model_validate(light()), dict(of=(1.0, 1.4)), n=6, holdout=5, stations=30, workers=1)
    x = (np.array(s["x"])[:, 0] - 1.0) / 0.4
    y = np.array(s["y"], float)
    fit = ~np.array(s["held_out"])
    P = np.c_[np.ones(fit.sum()), x[fit]]
    A = np.block([[np.abs(x[fit, None] - x[fit]) ** 3, P], [P.T, np.zeros((2, 2))]])
    w = np.linalg.solve(A, np.vstack([y[fit], np.zeros((2, y.shape[1]))]))
    spline = lambda t: np.c_[np.abs(t[:, None] - x[fit]) ** 3, np.ones(len(t)), t] @ w
    err = spline(x[~fit]) - y[~fit]
    for j, o in enumerate(s["outputs"]):
        assert s["error"][o]["largest"] == pytest.approx(np.abs(err[:, j]).max(), rel=1e-6, abs=1e-9), o
        assert s["error"][o]["rms"] == pytest.approx(math.sqrt((err[:, j] ** 2).mean()), rel=1e-6, abs=1e-9), o
        assert su.ask(s, dict(of=1.13))["values"][o]["value"] == pytest.approx(spline(np.array([0.325]))[0, j], rel=1e-7), o


# --- K06: test plan ----------------------------------------------------------------------------------------------------

def test_plan_settings_by_hand(hardware):
    """mdot = pc At / (eta c*), oxidiser supply = pc + (mdot_ox / CdA)^2 / (2 rho) in bar gauge (the hardware holds no oxidiser line loss)."""
    from bsep_sim.engine.offdesign import FireSetting, plan_fires
    assert hardware.k_lines_ox == 0
    plan = plan_fires(hardware, [FireSetting(pc=pc, of=1.25, eta_cstar=ETA) for pc in (25e5, 35e5)], spread={"1x": 1.0}, workers=1)
    for row, pc in zip(plan.rows(), (25e5, 35e5)):
        mdot = pc * math.pi * hardware.r_t ** 2 / (ETA * cea(pc, 1.25)[0])
        mo = mdot * 1.25 / 2.25
        assert row["mdot_ox"] == pytest.approx(mo, rel=3e-3) and row["mdot_fuel"] == pytest.approx(mdot / 2.25, rel=3e-3)
        assert row["p_ox_set_barg"] == pytest.approx((pc + (mo / design_cda_ox()) ** 2 / (2 * lox_density(1.2 * pc)) - ATM) / 1e5, rel=5e-3)


# --- X17: live recalculation -------------------------------------------------------------------------------------------

def test_recalculation_follows_the_thrust_and_the_station_count():
    """X17: the throat follows F / (Cf pc) whatever the station count, and the heat into the coolant converges as stations are doubled."""
    q = []
    for n in (30, 60, 120):
        d = light(n)
        d["chamber"]["thrust"] = 2200.0
        res = analysis.analyze(EngineConfig.model_validate(d), ipa_table=True, judge_wall=False)
        assert 2e-3 * res.summary["r_t_mm"] == pytest.approx(size(2200)["d_t"], rel=1e-4) and res.summary["coolant_stations"] == n
        q.append(res.summary["Q_jacket"])
    assert abs(q[2] - q[1]) < abs(q[1] - q[0]) and q[2] == pytest.approx(q[1], rel=1e-2)
