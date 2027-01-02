# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Optimiser, trade-study engine and standard sweeps: analytic problems with known answers, the engine hand calculation (ideal area
ratio for sea-level thrust), spec validation, caching, cancellation, pool, save/load, macros, sweeps."""
import csv
import math
import runpy
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.optimise import Constraint, Method, Objective, Study, StudySpec, Variable, list_metrics, list_macros, run_study, sweeps
from bsep_sim.optimise import problems as P
from bsep_sim.optimise.evaluate import Problem
from bsep_sim.optimise.study import read_designs

ROOT = Path(__file__).resolve().parents[1]
DEMO = "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"


def spec(study, variables, objectives, constraints=(), **method):
    return StudySpec(name=study, variables=variables, objectives=objectives, constraints=list(constraints), method=Method(**method))


def test_constrained_quadratic_known_optimum():
    s = spec("q", [Variable(path="x", low=-3, high=3), Variable(path="y", low=-3, high=4)], [Objective(metric="f")], [Constraint(metric="s", op="<=", limit=2)],
             name="de", popsize=15, maxiter=60, seed=3, refine="coordinate")
    r = Study(s, evaluator=P.quadratic, workers=0).run()
    b = r.best
    assert b["x"] == pytest.approx(0.5, abs=5e-3) and b["y"] == pytest.approx(1.5, abs=5e-3)
    assert b["obj:f@worst"] == pytest.approx(0.5, abs=1e-3)
    assert r.info["n_infeasible"] > 0 and (r.designs["status"] == "infeasible").sum() == r.info["n_infeasible"]
    assert (r.designs.loc[r.designs["status"] == "infeasible", "reason"].str.len() > 0).all()


def test_zdt1_pareto_front_and_hypervolume():
    s = spec("z", [Variable(path=f"x{i}", low=0, high=1) for i in range(4)], [Objective(metric="f1"), Objective(metric="f2")], name="nsga2", popsize=12, generations=40, seed=2)
    r = Study(s, evaluator=P.zdt1, workers=0).run()
    p = r.pareto[["obj:f1@worst", "obj:f2@worst"]].to_numpy()
    assert np.abs(p[:, 1] - (1 - np.sqrt(p[:, 0]))).max() < 0.03     # seeded, but x86 and ARM floats take different GA paths
    p = p[np.argsort(p[:, 0])]
    nd = np.minimum.accumulate(p[:, 1])
    hv = np.sum((np.append(p[1:, 0], 1.0) - p[:, 0]) * (1.0 - nd))
    assert hv > 0.97 * 2 / 3 and p[:, 0].max() > 0.7 and p[:, 0].min() < 0.05


def test_mixed_kinds_grid_exact_and_crash_recorded():
    s = spec("m", [Variable(path="n", low=1, high=5, kind="int"), Variable(path="kind", kind="choice", choices=["a", "b", "c"]), Variable(path="t", low=0.0, high=1.0)],
             [Objective(metric="f")], name="grid", levels=5)
    r = Study(s, evaluator=P.mixed, workers=0).run()
    b = r.best
    assert (b["n"], b["kind"], b["t"]) == (3, "b", 0.25) and b["obj:f@worst"] == 0.0
    assert len(r.designs) == 5 * 3 * 5 + 0  # start design is on the grid and cached

    def bad(v):
        if v["x"] < 0:
            raise ValueError("negative x not allowed")
        return dict(f=v["x"])
    s = spec("c", [Variable(path="x", low=-1, high=1)], [Objective(metric="f")], name="grid", levels=5)
    r = Study(s, evaluator=bad, workers=0).run()
    f = r.designs[r.designs["status"] == "failed"]
    assert len(f) == 2 and f["reason"].str.contains("negative x").all() and len(r.designs) == 5


def test_seed_repeatable_cache_cancel_and_pool(tmp_path):
    s = spec("r", [Variable(path="x", low=-3, high=3), Variable(path="y", low=-3, high=4)], [Objective(metric="f")], name="de", popsize=6, maxiter=5, seed=7)
    a = Study(s, evaluator=P.quadratic, workers=0).run()
    b = Study(s, evaluator=P.quadratic, workers=0).run()
    assert np.allclose(a.designs[["x", "y"]], b.designs[["x", "y"]])
    c = Study(s, evaluator=P.quadratic, workers=0, warm=a.designs).run()
    assert c.info["n_cache_hits"] > 0 and np.allclose(a.designs["obj:f@worst"].to_numpy(), c.designs["obj:f@worst"].to_numpy())
    ev = threading.Event()
    seen = []

    def prog(p):
        seen.append(p)
        if p["done"] >= 5:
            ev.set()
    d = Study(s, evaluator=P.quadratic, workers=0, progress=prog, cancel=ev).run()
    assert d.info["status"] == "cancelled" and len(d.designs) == 5 and seen[-1]["done"] == 5
    e = Study(s, evaluator=P.quadratic, workers=2).run()
    assert np.allclose(np.sort(a.designs["x"]), np.sort(e.designs["x"]))


def test_save_load_roundtrip(tmp_path):
    s = spec("sl", [Variable(path="x", low=-3, high=3), Variable(path="y", low=-3, high=4)], [Objective(metric="f")], name="lhs", samples=20, seed=1)
    r = Study(s, evaluator=P.quadratic, workers=0).run()
    r.save(tmp_path)
    q = type(r).load(tmp_path)
    assert q.best_id == r.best_id and len(q.designs) == len(r.designs) and q.spec.name == "sl"
    assert StudySpec.model_validate(yaml.safe_load((tmp_path / "spec.yaml").read_text(encoding="utf-8"))).method.seed == 1


@pytest.mark.parametrize("patch,msg", [
    ({"variables": [{"path": "cooling.0.helix_degg", "low": 1, "high": 2}]}, "unknown config path"),
    ({"variables": [{"path": "operating.of", "low": 2, "high": 1}]}, "must be below high"),
    ({"variables": [{"path": "operating.eta_cstar", "low": 0.9, "high": 1}]}, "not allowed"),
    ({"variables": [{"path": "gas_side.scale", "low": 0.5, "high": 1}]}, "not allowed"),
    ({"variables": [{"path": "@helix.nope", "low": 1, "high": 2}]}, "no parameter"),
    ({"objectives": [{"metric": "warp_factor"}]}, "not available"),
    ({"objectives": [{"metric": "isp_delivered_s", "sense": "max"}]}, "no losses block"),
    ({"objectives": [{"metric": "pressure_margin_stacked_bar"}]}, "metric_params"),
])
def test_spec_validation_messages(patch, msg):
    d = dict(name="v", base=DEMO, set={"losses": None}, variables=[dict(path="operating.of", low=1.2, high=1.8)], objectives=[dict(metric="T_wg_max_K")])
    d.update(patch)
    with pytest.raises(ValueError) as e:
        Problem(StudySpec.model_validate(d))
    assert msg in str(e.value)


def test_metric_and_macro_listing():
    ms = {m["name"]: m for m in list_metrics(yaml.safe_load((ROOT / DEMO).read_text(encoding="utf-8")))}
    assert ms["T_wg_max_K"]["available"] and ms["T_wg_max_K"]["unit"] == "K" and ms["pressure_margin_stacked_bar"]["why"]
    assert {m["name"] for m in list_macros()} >= {"helix", "height_profile", "split", "finish_ra"}


def _no_cooling_base():
    d = yaml.safe_load((ROOT / DEMO).read_text(encoding="utf-8"))
    d.update(cooling=None, structures=None, losses=None, transient=None, injector=None)
    d["chamber"].update(thrust=None, r_t=0.0126)
    return d


def test_engine_hand_calc_ideal_area_ratio_for_sea_level_thrust():
    """Maximum sea-level thrust at fixed throat and Pc is where exit pressure = ambient (dF/dA_e = 0 at p_e = p_a)."""
    from bsep_sim.nozzle import performance
    s = StudySpec(name="eps", base=_no_cooling_base(), variables=[Variable(path="chamber.eps", low=4, high=16)], objectives=[Objective(metric="thrust_N", sense="max")],
                  method=Method(name="de", popsize=10, maxiter=30, seed=1, refine="coordinate", refine_evals=80, tol=1e-8))
    r = Study(s, workers=0).run()
    eps_opt = r.best["chamber.eps"]
    d = _no_cooling_base()
    from bsep_sim.engine.config import EngineConfig
    o = EngineConfig.model_validate(d).operating
    from scipy.optimize import brentq
    root = brentq(lambda e: o.pc / performance.cea_pc_over_pe(o.pc, o.of, e, o.ipa_dfh_source, o.frozen) - o.p_amb, 4, 16)
    assert eps_opt == pytest.approx(root, rel=5e-3)
    from bsep_sim.optimise.sweeps import eps_for_exit_pressure_hand
    from bsep_sim.thermochem import cea
    g = cea.performance(o.pc, o.of, root, o.ipa_dfh_source).gamma_chamber
    assert eps_for_exit_pressure_hand(g, o.p_amb / o.pc) == pytest.approx(root, rel=0.12)       # perfect gas at the chamber gamma: 8 % high, gamma falls in the nozzle


def test_hand_eps_formula_perfect_gas():
    assert sweeps.eps_for_exit_pressure_hand(1.4, 0.5283) == pytest.approx(1.0, abs=2e-3)         # pe/pc critical -> sonic throat
    assert sweeps.eps_for_exit_pressure_hand(1.4, 0.12780) == pytest.approx(1.6875, rel=1e-3)     # isentropic table, gamma 1.4: M 2 gives p/p0 0.1278, A/A* 1.6875


def test_sweep_of_cstar_hand_check_and_speed():
    import time
    from bsep_sim.engine import io
    cfg = io.load(ROOT / DEMO)
    t = time.time()
    r = sweeps.sweep_of(cfg, of=list(np.linspace(0.9, 2.1, 21)))      # the default grid reaches O/F 0.78, where the 1-D hand c* is 0.6 % low
    assert time.time() - t < 10 and len(r.rows) == 21 * 4 * 2
    ratio = np.array([x["cstar_hand_ratio"] for x in r.rows])
    assert 0.995 < ratio.min() and ratio.max() < 1.03
    assert r.current["of"] == cfg.operating.of and any(o["column"] == "isp_amb_eff" for o in r.optimum)
    o = next(o for o in r.optimum if o["column"] == "cstar_eff" and o["group"] == {"pc": 40.0, "frozen": 0})
    assert 1.6 < o["x_refined"] < 1.9


def test_sweeps_common_format():
    from bsep_sim.engine import io
    cfg = io.load(ROOT / DEMO)
    e = sweeps.sweep_eps(cfg)
    assert e.hand["eps_pe_equals_pa_CEA"] == pytest.approx(e.optimum[0]["x_refined"], rel=2e-3)
    a = sweeps.sweep_altitude(cfg, alt=[0, 5000, 10000])
    assert [r["alt"] for r in a.rows] == [0, 5000, 10000] and a.rows[0]["thrust_N"] == pytest.approx(3000.0, rel=1e-3) and a.rows[2]["thrust_N"] > a.rows[0]["thrust_N"]
    ls = sweeps.sweep_lstar(cfg, l_star=[0.8, 1.2, 1.6])
    assert ls.rows[1]["v_chamber_cm3"] == pytest.approx(1.2 * ls.rows[1]["at_cm2"] * 100, rel=1e-9)
    t = sweeps.sweep_throat(cfg, thrust=[1000, 2000])
    assert t.rows[1]["mdot"] == pytest.approx(2 * t.rows[0]["mdot"], rel=1e-9)
    b = sweeps.sweep_burn(cfg, v_fuel_l=[10.0])
    assert b.rows[0]["t_fuel_s"] == pytest.approx(b.rows[0]["m_fuel_kg"] / sweeps.point(cfg)["mdot_fuel"], rel=1e-9) and b.rows[0]["m_fuel_kg"] > 7.0
    n = sweeps.sweep(cfg, {"of": [1.3, 1.5], "pc": [50, 60], "eps": [6, 9], "frozen": [False, True]})
    assert len(n.rows) == 16
    with pytest.raises(ValueError):
        sweeps.sweep(cfg, {k: [1.0] for k in ("of", "pc", "eps", "alt", "thrust")})


def test_ipa_table_option_off_by_default_and_close():
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load((ROOT / DEMO).read_text(encoding="utf-8"))
    d.update(structures=None, losses=None, transient=None, injector=None)
    d["cooling"][0]["n_stations"] = 40
    cfg = EngineConfig.model_validate(d)
    a, b = analyze(cfg), analyze(cfg, ipa_table=True)
    assert b.summary["T_wg_max"] == pytest.approx(a.summary["T_wg_max"], abs=1.0)
    assert b.summary["c0_IPA_dp"] == pytest.approx(a.summary["c0_IPA_dp"], rel=5e-3)


# --- fixed / solved / range / target / limit (docs/plan/suite-capabilities.md 2.7 worked cases) --------------------------------------------

EPS = 6.0


def _prob(q, **kw):
    from bsep_sim.optimise.problem import Problem
    return Problem(str(ROOT / DEMO), q, **kw)


def test_case1_new_design_sizes_the_throat():
    r = _prob({"thrust": 3000, "pc": 4e6, "of": 1.2, "eps": EPS, "eta_cstar": 0.93}).solve()
    v = r["values"]
    assert v["d_t"] / 2 * 1e3 == pytest.approx(12.605, abs=0.001) and v["mdot"] == pytest.approx(1.3234, abs=1e-4) and v["isp"] == pytest.approx(231.15, abs=0.05)
    assert 3000 / (4e6 * v["cf"]) == pytest.approx(math.pi * (v["d_t"] / 2) ** 2, rel=1e-9)             # hand: At = F / (Pc Cf)


def test_case2_inverse_gives_the_thrust():
    r = _prob({"d_t": 0.02521079985677113, "thrust": {"state": "solve"}}).solve()
    assert r["values"]["thrust"] == pytest.approx(3000.0, rel=1e-3) and r["mode"] == "evaluate"


def test_case3_same_thrust_on_a_16_mm_throat_solves_pc():
    r = _prob({"thrust": 3000, "d_t": 0.016, "pc": {"state": "solve"}}).solve()
    pc = r["values"]["pc"]
    assert pc / 1e5 == pytest.approx(93.86, rel=0.01) and r["values"]["mdot"] == pytest.approx(1.2507, abs=0.01)
    assert pc == pytest.approx(3000 / (math.pi * 0.008 ** 2 * r["values"]["cf"]), rel=1e-9)             # hand at the solved Cf


def test_case4_thrust_out_of_reach_says_so():
    from bsep_sim.optimise.problem import StateError
    with pytest.raises(StateError) as e:
        _prob({"thrust": 3000, "d_t": 0.024, "pc": 4e6, "eps": {"state": "solve"}}).solve()
    m = str(e.value)
    assert "cannot be reached" in m and "Cf 1.658" in m and "highest Cf" in m                      # hand: 3000 / (40e5 x 4.5239e-4) = 1.658


def test_case5_of_sweep_maximum_isp_matches_a_direct_cea_scan():
    r = _prob({"pc": 4e6, "eps": EPS, "eta_cstar": 1.0, "d_t": 0.02521, "of": {"state": "range", "min": 1.0, "max": 2.6}}, objective={"metric": "isp", "sense": "max"}).solve()
    from scipy.optimize import minimize_scalar
    from bsep_sim.thermochem import cea
    isp = lambda of: cea.performance(4e6, of, EPS, "chao_rossini_1965", p_amb_pa=101325.0, fuel_T=293.15).isp_amb
    hand = minimize_scalar(lambda of: -isp(of), bounds=(1.0, 2.6), method="bounded", options=dict(xatol=1e-6))
    assert r["values"]["of"] == pytest.approx(hand.x, abs=0.005) and r["values"]["isp"] == pytest.approx(-hand.fun, abs=0.01)


def test_case6_optimum_expansion_is_pe_equals_pa():
    from bsep_sim.optimise.problem import Problem
    r = _prob({"pc": 4e6, "of": 1.2, "eta_cstar": 1.0, "d_t": 0.02521, "eps": {"state": "range", "min": 3, "max": 20}}, objective={"metric": "isp", "sense": "max"}, method=dict(tol=1e-10)).solve()
    assert r["values"]["eps"] == pytest.approx(5.52, abs=0.05) and r["values"]["pe"] == pytest.approx(101325, rel=2e-3)
    back = Problem(str(ROOT / DEMO), {"pc": 4e6, "of": 1.2, "pe": 101325, "eps": {"state": "solve"}, "d_t": 0.02521}).solve()
    assert back["values"]["eps"] == pytest.approx(r["values"]["eps"], rel=2e-3)


def test_case26_under_determined_names_the_missing_size():
    from bsep_sim.optimise.problem import StateError
    with pytest.raises(StateError) as e:
        _prob({"pc": 4e6, "of": 1.2}, strict=True).solve()
    assert "under-determined" in str(e.value) and "engine size" in str(e.value) and "area ratio" in str(e.value)


def test_case27_over_determined_names_the_two_isp():
    from bsep_sim.optimise.problem import StateError
    with pytest.raises(StateError) as e:
        _prob({"thrust": 3000, "mdot": 1.45, "pc": 4e6, "of": 1.2, "eta_cstar": 0.93, "eps": EPS}).solve()
    m = str(e.value)
    assert "211.0 s" in m and "231.2 s" in m and "0.849" in m                                        # hand: 3000 / (1.45 x 9.80665) = 211.0 s


def test_case29_channel_count_must_divide_by_passes():
    from bsep_sim.optimise.problem import StateError
    with pytest.raises(StateError) as e:
        _prob({"cooling.0.layout": "up_and_back", "cooling.0.n_channels": 25}).solve()
    assert "divide by 2" in str(e.value) and "24 or 26" in str(e.value)


def test_core_chain_agrees_with_the_server_quantities_module():
    sq = pytest.importorskip("bsep_sim.server.quantities")
    from bsep_sim.engine import io
    cfg = io.load(ROOT / DEMO)
    for q in ({"thrust": 3000, "pc": 4e6, "of": 1.2, "eps": EPS}, {"thrust": 3000, "d_t": 0.016, "pc": {"state": "solve"}}, {"pe": 101325, "eps": {"state": "solve"}}):
        a, b = sq.solve(cfg, q)["values"], _prob(q).solve()["values"]
        for k in ("pc", "of", "eps", "d_t", "mdot", "thrust"):
            assert b[k] == pytest.approx(a[k], rel=2e-3)


@pytest.mark.slow
def test_case23_feed_limited_pc():
    r = _prob({"pc": {"state": "solve", "min": 3e6, "max": 6e6}, "pressure_margin_bar": {"state": "target", "value": 0.0}, "feed.p_fuel_delivery": 6.2e6}).solve()
    pc = r["solved"]["pc"]
    assert r["values"]["pressure_margin_bar"] == pytest.approx(0.0, abs=1e-6) and 4.0e6 < pc < 5.0e6   # hand: (62 bar - 1.5 bar lines - jacket drop 7 bar) / 1.2 = 44.6 bar


@pytest.mark.slow
def test_case28_limit_that_cannot_be_met_reports_lowest_found():
    from bsep_sim.optimise.problem import Problem, StateError
    q = {"@helix.angle": {"state": "range", "min": 60, "max": 70}, "@height_profile.h_throat": {"state": "range", "min": 1.5e-3, "max": 2.5e-3},
         "T_wg_max_K": {"state": "limit", "max": 1255.0}}
    x = dict(set={"deposit": None}, macros={"helix": {"min_rib": 1.05e-3, "true_width": 1.5e-3},
                  "height_profile": {"h_far": 3e-3, "a": -1.5, "b": 0.4}})
    p = Problem(str(ROOT / DEMO), q, objective={"metric": "T_wg_max_K", "sense": "min"}, extra=x, method=dict(popsize=4, maxiter=2))
    with pytest.raises(StateError) as e:
        p.solve(workers=4)
    assert "no point inside the bounds meets every limit" in str(e.value) and "T_wg_max_K" in str(e.value)


def test_editing_the_bell_drops_its_stored_shape_loss():
    from bsep_sim.optimise.spec import set_path
    d = {"chamber": {"eps": 7.5, "lambda_div": 0.9964}}
    set_path(d, "chamber.eps", 7.5)
    assert d["chamber"]["lambda_div"] == 0.9964
    set_path(d, "chamber.eps", 8.0)
    assert d["chamber"]["lambda_div"] is None


# --- stop, resume and the closest feasible design (#82) ---------------------------------------------------------------------------------------------------------------

def _xy(study="s", x=(-2, 2), y=(-1, 3), start=(2, 3), **method):
    return spec(study, [Variable(path="x", low=x[0], high=x[1], start=start[0]), Variable(path="y", low=y[0], high=y[1], start=start[1])],
                [Objective(metric="f")], [Constraint(metric="s", op="<=", limit=2.0)], **{**dict(name="de", popsize=5, maxiter=4, seed=3), **method})


SAME = ["id", "hash", "tag", "x", "y", "status", "obj:f@worst", "con:s@worst"]


@pytest.mark.parametrize("method", [dict(refine="coordinate", refine_evals=20, closest_evals=20), dict(name="grid", levels=5), dict(name="lhs", samples=20)])
@pytest.mark.parametrize("stop", [1, 7, 23])
def test_a_stopped_study_ends_with_the_table_of_an_unbroken_one(tmp_path, method, stop):
    s, calls = _xy(**method), []

    def count(v):
        calls.append(v)
        return P.quadratic(v)
    whole = Study(s, evaluator=P.quadratic, workers=0).run().designs
    part = Study(s, evaluator=count, workers=0, cancel=lambda: len(calls) >= stop, checkpoint=tmp_path / "d.csv").run()
    assert part.info["status"] == ("cancelled" if stop < len(whole) else "done") and len(part.designs) == min(stop, len(whole))
    saved = read_designs(tmp_path / "d.csv")
    peek = Study(s, evaluator=count, workers=0, cancel=lambda: True, warm=saved).run()        # what there is, with nothing run
    assert len(peek.designs) == len(saved) and len(calls) == len(saved)
    rest = Study(s, evaluator=count, workers=0, warm=saved).run()
    assert rest.info["status"] == "done" and len(calls) == len(whole)
    assert rest.designs[SAME].equals(whole[SAME])


def test_ctrl_c_keeps_the_designs_done(tmp_path):
    n = []

    def f(v):
        n.append(1)
        if len(n) == 6:
            raise KeyboardInterrupt
        return P.quadratic(v)
    r = Study(_xy(), evaluator=f, workers=0, checkpoint=tmp_path / "d.csv").run()
    assert r.info["status"] == "cancelled" and len(r.designs) == len(read_designs(tmp_path / "d.csv")) == 5


@pytest.mark.parametrize("name,kw", [("de", dict(popsize=5, maxiter=4)), ("nsga2", dict(popsize=8, generations=3)), ("lhs", dict(samples=9)), ("grid", dict(levels=4)), ("refine", dict(refine_evals=30))])
def test_the_total_is_never_passed(name, kw):
    seen = []
    Study(_xy(name=name, closest_evals=12, tol=0.0, **kw), evaluator=P.quadratic, workers=0, progress=seen.append).run()
    assert all(p["done"] <= p["total"] and 0 < p["frac"] < 1 for p in seen) and [p["frac"] for p in seen] == sorted(p["frac"] for p in seen)
    assert seen[-1]["done"] > 0.4 * seen[-1]["total"]


@pytest.mark.parametrize("x,y,want", [((-2, 2), (-1, 3), (0.5, 1.5)), ((-1, 3), (-2, 6), (1.4, 0.6))])
def test_the_closest_feasible_design_is_the_projection_by_hand(x, y, want):
    """Least change to x + y = 2 in the unit cube: the changes are in the ratio of the squared ranges."""
    r = Study(_xy(x=x, y=y, closest_evals=40), evaluator=P.quadratic, workers=0).run()
    c = r.info["closest"]
    got = {q["path"]: q["value"] for q in c["changes"]}
    assert c["state"] == "found" and (got["x"], got["y"]) == pytest.approx(want, abs=2e-3)
    assert c["distance"] == pytest.approx(np.hypot((2 - want[0]) / (x[1] - x[0]), (3 - want[1]) / (y[1] - y[0])), abs=1e-4)
    row = r.designs.set_index("id").loc[c["id"]]
    assert row["feasible"] and row["s@base"] <= 2.0
    none = Study(_xy(x=x, y=y), evaluator=P.quadratic, workers=0).run().info["closest"]
    assert none["distance"] > c["distance"]                                                  # the search alone did not find it


def test_a_search_goes_on_while_nothing_is_feasible_yet():
    """The feasible corner is 0.1 % of the range. A population outside it differs by its violation and must not count as converged."""
    s = spec("corner", [Variable(path="x", low=0, high=1, start=0.1), Variable(path="y", low=0, high=1, start=0.1)], [Objective(metric="f")],
             [Constraint(metric="s", op=">=", limit=1.955)], name="de", popsize=6, maxiter=25, seed=1)
    r = Study(s, evaluator=lambda v: dict(f=v["x"], s=v["x"] + v["y"]), workers=0).run()
    assert r.info["n_ok"] > 0 and r.best["x"] == pytest.approx(0.955, abs=0.02)


def test_a_limit_nothing_meets_is_named():
    s = _xy(name="lhs", samples=10)
    s = s.model_copy(update=dict(constraints=[Constraint(metric="s", op="<=", limit=-50.0, label="sum")]))
    r = Study(s, evaluator=P.quadratic, workers=0).run()
    c = r.info["closest"]
    assert c["state"] == "none" and c["limits"][0]["n_violated"] == c["limits"][0]["n"] == len(r.designs) and r.best is None
    assert "No design tried meets it" in r.summary() and "needs <= -50" in r.summary()
    assert Study(_xy(start=(0, 0)), evaluator=P.quadratic, workers=0).run().info["closest"]["state"] == "feasible"


def test_the_app_goes_on_from_a_stopped_study(tmp_path, monkeypatch):
    from bsep_sim.engine import io
    from bsep_sim.server import inputs, tier3
    monkeypatch.setattr(inputs, "RUNS", tmp_path)
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    sp = dict(variables=[dict(path="operating.of", low=1.2, high=1.8)], objectives=[dict(metric="isp_ideal_s", sense="max")], constraints=[dict(metric="mdot_kg_s", op="<=", limit=100.0)],
              method=dict(name="lhs", samples=3, seed=1), ipa_table=True, set={"cooling.0.n_stations": 20, "structures": None, "transient": None, "injector": None})

    class Stop(Exception):
        pass

    class Ctx(tier3.Ctx):
        n, stop, seen = 0, True, []

        def check(self):
            self.n += 1
            if self.stop and self.n == 2:
                raise Stop

        def progress(self, frac=None, msg=""):
            self.seen.append((frac, msg))
    c = Ctx()
    with pytest.raises(Stop):
        tier3.optimise(cfg, dict(spec=sp), c)
    assert c.seen[0][0] > 0 and "of at most" in c.seen[0][1]
    part = tier3.optimise(cfg, dict(spec=sp, saved_only=True), tier3.Ctx())
    assert part["info"]["status"] == "cancelled" and len(part["designs"]) == 2
    c = Ctx()
    c.stop = False
    r = tier3.optimise(cfg, dict(spec=sp), c)
    assert r["info"]["status"] == "done" and c.n == len(r["designs"]) - 2 and not list(tmp_path.rglob("*.csv"))


# --- independent checks (#225): tools/validate_optimiser.py writes the table, these tests read it and repeat the quick ones ------------------------------------------------

CHECKS = ROOT / "data/validation/optimiser_checks.csv"
KNOWN_FAILS = {"metric pressure_margin_bar", "metric pressure_margin_stacked_bar", "helix angle of that design", "coolest wall on the pressure limit", "helix angle on the pressure limit"}


def _checks():
    return list(csv.DictReader(x for x in CHECKS.read_text(encoding="utf-8").splitlines() if x[0] != "#"))


def test_the_table_of_checks_keeps_its_failures():
    rows = _checks()
    assert {r["feature"] for r in rows} == {"O06", "O07", "O09", "O10", "O11", "O12", "O14"}
    failed = {r["check"] for r in rows if r["status"] == "FAIL"}
    assert failed == KNOWN_FAILS and all(r["note"] for r in rows if r["status"] == "FAIL")
    doc = (ROOT / "docs/models/optimise.md").read_text(encoding="utf-8")
    assert f"{len(rows)} rows, {len(failed)} failed, {sum(r['status'] == 'NOT CHECKED' for r in rows)} not checked" in doc


def test_every_metric_of_the_library_is_in_the_table():
    from bsep_sim.optimise import metrics as mt
    named = {r["check"].split()[1] for r in _checks() if r["check"].startswith("metric ")}
    assert named == {m.name for m in mt.M}


def test_a_failed_comparison_is_written_as_failed():
    ns = runpy.run_path(str(ROOT / "tools/validate_optimiser.py"))
    ns["add"]("O06", "x", "K", 100.0, 100.2, 1e-3, "hand")
    ns["add"]("O06", "x", "K", 100.0, 100.05, 1e-3, "hand")
    ns["add"]("O06", "x", "K", 100.0, math.nan, 1e-3, "hand")
    ns["below"]("O10", "x", "ms", 50, 51.0, "clock")
    assert [r["status"] for r in ns["ROWS"]] == ["FAIL", "PASS", "FAIL", "FAIL"]


@pytest.fixture(scope="module")
def light_demo():
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load((ROOT / DEMO).read_text(encoding="utf-8"))
    d.update(losses=None, structures=None, transient=None, injector=None)
    d["cooling"][0]["n_stations"] = 40
    return EngineConfig.model_validate(d)


def test_over_prediction_cases_divide_the_coolant_rise(light_demo):
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.band import over_prediction_cases, scale_for
    from bsep_sim.engine.config import EngineConfig
    cases = over_prediction_cases(light_demo, [1.3, 3.1])
    rise = [analyze(EngineConfig.model_validate({**light_demo.model_dump(mode="json"), **c}), ipa_table=True).circuits[0]["T_out"] - 293.15 for c in cases.values()]
    assert list(cases) == ["over_1x", "over_1.3x", "over_3.1x"] and rise[0] / rise[1] == pytest.approx(1.3, rel=5e-3) and rise[0] / rise[2] == pytest.approx(3.1, rel=5e-3)
    assert cases["over_1x"]["gas_side"]["scale"] == 1.0 and cases["over_1x"]["gas_side"]["radiation"] is True
    with pytest.raises(ValueError, match="1 or more"):
        scale_for(light_demo, 0.8)


def test_a_robust_study_takes_the_worst_case_of_each_limit(light_demo, tmp_path, capsys):
    """The wall limit is set by the published heat load and the coolant floor by the lowest one, both read again with plain analyses."""
    from bsep_sim import cli
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    s = dict(name="r", base=light_demo.model_dump(mode="json"), variables=[dict(path="operating.of", low=1.1, high=1.3)], objectives=[dict(metric="isp_ideal_s", sense="max")],
             constraints=[dict(metric="T_wg_max_K", op="<=", limit=1300.0), dict(metric="T_coolant_out_K", op=">=", limit=300.0)], method=dict(name="grid", levels=2), ipa_table=True)
    (tmp_path / "s.yaml").write_text(yaml.safe_dump(s), encoding="utf-8")
    assert cli.main(["optimise", str(tmp_path / "s.yaml"), "-o", str(tmp_path / "o"), "--over", "1.3", "3.1", "--workers", "1"]) == 0
    r = read_designs(tmp_path / "o/designs.csv")
    cases = yaml.safe_load((tmp_path / "o/spec.yaml").read_text(encoding="utf-8"))["cases"]
    d = light_demo.model_dump(mode="json")
    d["operating"]["of"] = 1.3
    got = [analyze(EngineConfig.model_validate({**d, **c}), ipa_table=True) for c in cases.values()]
    row = r[r["operating.of"] == 1.3].iloc[0]
    assert len(got) == 3 and row["con:T_wg_max_K@worst"] == max(q.summary["T_wg_max"] for q in got) == got[0].summary["T_wg_max"]
    assert row["con:T_coolant_out_K@worst"] == min(q.circuits[0]["T_out"] for q in got) == got[2].circuits[0]["T_out"]


def test_the_study_runner_writes_its_plot(tmp_path):
    one = Study(_xy(name="lhs", samples=15), evaluator=P.quadratic, workers=0).run()
    f = one.save(tmp_path / "one") / "study.svg"
    assert f.read_text(encoding="utf-8").count("<use ") >= 16 and "design number" in f.read_text(encoding="utf-8")
    two = Study(spec("z", [Variable(path=f"x{i}", low=0, high=1) for i in range(4)], [Objective(metric="f1"), Objective(metric="f2")], name="lhs", samples=20), evaluator=P.zdt1, workers=0).run()
    assert "front" in (two.save(tmp_path / "two") / "study.svg").read_text(encoding="utf-8")


def test_the_example_study_loads_and_holds_only_the_demo_engine():
    s = StudySpec.from_yaml(ROOT / "configs/studies/demo_channels.yaml")
    assert Path(s.base).name == "demo_3kN_40bar.yaml" and Problem(s).start()["cooling.0.helix_deg"] == 30.0


# --- what a study folder refuses and keeps ----------------------------------------------------------------------------------------------------------------------------

@pytest.fixture
def quick():
    """run_study on the analytic problem, with nothing replaced."""
    return lambda s, folder, **kw: run_study(s, folder, **{**dict(evaluator=P.quadratic, workers=0), **kw})


def _stop_after(n):
    seen = []
    return lambda: len(seen) >= n or bool(seen.append(1))


def test_designs_of_another_code_version_are_refused(tmp_path, quick, monkeypatch, capsys):
    from bsep_sim.optimise import study
    assert quick(_xy(), tmp_path, cancel=_stop_after(6)).info["status"] == "cancelled"
    before = (tmp_path / "designs.csv").read_text(encoding="utf-8")
    monkeypatch.setattr(study, "results_version", lambda: "0.9 other")
    with pytest.raises(ValueError, match=r"another version of the code .*now 0.9 other.*--fresh"):
        quick(_xy(), tmp_path)
    assert (tmp_path / "designs.csv").read_text(encoding="utf-8") == before
    r = quick(_xy(), tmp_path, fresh=True)
    assert r.info["status"] == "done" and set(r.designs["code"]) == {"0.9 other"} and not r.designs["cached"].any()
    assert (tmp_path / "before_1/designs.csv").read_text(encoding="utf-8") == before and "before_1" in capsys.readouterr().err


def test_the_code_version_follows_the_code_and_not_the_pages(tmp_path, monkeypatch):
    from bsep_sim.engine import provenance as pv
    for n, t in (("optimise/a.py", "x = 1"), ("server/b.py", "y = 1")):
        (tmp_path / "bsep_sim" / n).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "bsep_sim" / n).write_text(t, encoding="utf-8")
    monkeypatch.setattr(pv, "ROOT", tmp_path)

    def now():
        pv.results_version.cache_clear()
        pv.data_version.cache_clear()
        return pv.results_version()
    try:
        a = now()
        (tmp_path / "bsep_sim/server/b.py").write_text("y = 2", encoding="utf-8")
        assert now() == a
        (tmp_path / "bsep_sim/optimise/a.py").write_text("x = 2", encoding="utf-8")
        assert now() != a
    finally:
        monkeypatch.undo()
        now()


@pytest.mark.parametrize("damage,msg", [(lambda t: "", "the file is empty"), (lambda t: "a,b\n1,2\n", "not a table of study designs"), (lambda t: t[:-40], "row 7 is cut off"),
                                        (lambda t: t.rstrip("\n"), "is cut off"), (lambda t: t.replace(",code,", ",kode,"), "do not say which version"),
                                        (lambda t: t.replace("f@base", "g@base"), "has no value for f@base"), (lambda t: _swap_last(t), "holds text where a number belongs")])
def test_a_damaged_store_gives_a_message(tmp_path, quick, damage, msg):
    quick(_xy(), tmp_path, cancel=_stop_after(6))
    f = tmp_path / "designs.csv"
    bad = damage(f.read_text(encoding="utf-8"))
    f.write_text(bad, encoding="utf-8")
    with pytest.raises(ValueError, match=msg) as e:
        quick(_xy(), tmp_path)
    assert "--fresh" in str(e.value) and f.read_text(encoding="utf-8") == bad


def _swap_last(t):
    rows = t.splitlines()
    k = rows[0].split(",").index("f@base")
    c = rows[-1].split(",")
    c[k] = "abc"
    return "\n".join([*rows[:-1], ",".join(c)]) + "\n"


def test_another_study_in_the_folder_loses_nothing(tmp_path, quick, capsys):
    """The case of the review: a finished study, then another method in the same folder that is stopped."""
    whole = quick(_xy(), tmp_path).designs
    old = {f.name: f.read_bytes() for f in tmp_path.iterdir() if f.is_file()}
    r = quick(_xy(name="lhs", samples=30), tmp_path, cancel=_stop_after(2))
    assert r.info["status"] == "cancelled" and "another study was in this folder" in capsys.readouterr().err
    assert {f.name: f.read_bytes() for f in (tmp_path / "before_1").iterdir()} == old and len(read_designs(tmp_path / "before_1/designs.csv")) == len(whole)
    assert r.designs["cached"].iloc[0]                                                        # the start design is used again
    quick(_xy(name="grid", levels=3), tmp_path)
    assert (tmp_path / "before_2/designs.csv").is_file() and len(read_designs(tmp_path / "before_1/designs.csv")) == len(whole)


def test_a_stop_while_stored_designs_are_read_back_keeps_them(tmp_path, quick, monkeypatch):
    n = len(quick(_xy(), tmp_path).designs)
    record, seen = Study._record, []

    def stop(self, *a):
        seen.append(1)
        if len(seen) == 4:
            raise KeyboardInterrupt
        return record(self, *a)
    monkeypatch.setattr(Study, "_record", stop)
    assert quick(_xy(), tmp_path).info["status"] == "cancelled"
    assert len(read_designs(tmp_path / "designs.csv")) == n


def test_a_design_that_is_not_checked_stays_so_when_it_is_used_again(tmp_path):
    """The verdict of the demo wall rests on its 2-D section and on the Reynolds number of the coolant, which are no metrics. Read back from the file they must still count."""
    s = StudySpec.model_validate(dict(name="w", base=str(ROOT / DEMO), variables=[dict(path="cooling.0.helix_deg", low=28, high=32)], objectives=[dict(metric="jacket_dp_bar")],
                                      constraints=[dict(metric="T_wg_max_K", op="<=", limit=1230.0)], method=dict(name="grid", levels=2), ipa_table=True,
                                      set={"cooling.0.n_stations": 40, "losses": None, "structures": None, "transient": None, "injector": None}))
    a = run_study(s, tmp_path, workers=1)
    b = run_study(s, tmp_path, workers=1)
    assert set(a.designs["status"]) == {"not checked"} and b.designs["cached"].all()
    assert b.designs[["status", "reason"]].equals(a.designs[["status", "reason"]]) and b.info["n_ok"] == 0 and b.info["n_not_checked"] == a.info["n_not_checked"]


def test_the_same_study_resumes_with_a_function_as_the_engine(tmp_path, quick, capsys):
    whole = Study(_xy(), evaluator=P.quadratic, workers=0).run().designs
    assert quick(_xy(), tmp_path, cancel=_stop_after(9)).info["status"] == "cancelled"
    r = quick(_xy(), tmp_path)
    assert r.designs[SAME].equals(whole[SAME]) and r.designs["cached"].sum() == 9
    assert "another study" not in capsys.readouterr().err and not (tmp_path / "before_1").exists()


def _no_life(v):
    """The analytic problem with a life that the screen gives only on one side."""
    return dict(P.quadratic(v), life=v["x"] if v["x"] > 0 else math.nan)


@pytest.mark.parametrize("goal", [False, True])
def test_a_metric_that_is_not_a_number_survives_a_resume(tmp_path, quick, goal):
    """life_fires is NaN where the wall screen gives no life. Recorded it is kept, as a goal the design counts as failed. Both resume."""
    s = _xy()
    s = s.model_copy(update=dict(record=["life"]) if not goal else dict(objectives=[Objective(metric="life", sense="max")], constraints=[]))
    whole = Study(s, evaluator=_no_life, workers=0).run().designs
    gone = whole["life@base"].isna()
    assert 3 < gone.sum() < len(whole) - 3 and set(whole["status"][gone]) == ({"failed"} if goal else {"ok", "infeasible"})
    n = int(np.flatnonzero(gone)[2]) + 2
    assert quick(s, tmp_path, evaluator=_no_life, cancel=_stop_after(n)).info["status"] == "cancelled"
    r = quick(s, tmp_path, evaluator=_no_life)
    cols = [c for c in whole.columns if c not in ("cached", "elapsed_s")]
    assert r.info["status"] == "done" and r.designs["cached"].sum() == n and r.designs[cols].equals(whole[cols])


def test_a_caution_of_the_models_survives_a_resume(tmp_path, monkeypatch):
    """A soot layer and a jacket drop that reads low leave a design not checked. A stored design keeps both, and the limits that rest on them are named."""
    from bsep_sim.optimise import study
    s = spec("caution", [Variable(path="x", low=0, high=1, start=0.5)], [Objective(metric="cost")], [Constraint(metric="T_wg_max_K", op="<=", limit=1300.0), Constraint(metric="pressure_margin_bar", op=">=", limit=0.0)],
             name="grid", levels=3)
    old = Problem.evaluate
    monkeypatch.setattr(Problem, "evaluate", lambda self, v, *a, **k: dict(old(self, v, *a, **k), soot="soot text", dp_add={"fuel": 2.0}, jacket_dp_low=["jacket drop reads low"]))
    f = lambda v: dict(cost=v["x"], T_wg_max_K=900.0, pressure_margin_bar=1.0)          # noqa: E731
    whole = Study(s, evaluator=f, workers=0, checkpoint=tmp_path / "d.csv").run()
    assert set(whole.designs["status"]) == {"not checked"} and "soot text" in whole.designs["reason"][0] and "2.0 bar low" in whole.designs["reason"][0]
    assert set(study.BASIS) >= {"soot", "dp_add", "jacket_dp_low"}
    monkeypatch.setattr(Problem, "evaluate", None)          # nothing runs again
    again = Study(s, evaluator=f, workers=0, warm=read_designs(tmp_path / "d.csv")).run()
    assert list(again.designs["status"]) == list(whole.designs["status"]) and list(again.designs["reason"]) == list(whole.designs["reason"])
    assert again.info["jacket_dp_note"] == whole.info["jacket_dp_note"]
    rec = dict(status="ok", metrics={"cost@base": 0.0, "T_wg_max_K@base": 900.0, "pressure_margin_bar@base": 1.0})
    p = Problem(s, evaluator=f)
    assert p.unchecked(dict(rec, soot="x")) == ["T_wg_max_K"] and p.unchecked(dict(rec, dp_add={"fuel": 2.0})) == ["pressure_margin_bar"] and p.unchecked(rec) == ["cost"][:0]


def _demo_study(**kw):
    return dict(variables=[dict(path="cooling.0.helix_deg", low=20, high=35)], objectives=[dict(metric="T_wg_max_K")], record=["life_fires"], method=dict(name="lhs", samples=3, seed=1), ipa_table=True,
                set={"cooling.0.n_stations": 20, "losses": None, "transient": None, "injector": None}, **kw)


def test_the_page_resumes_a_study_with_no_life(tmp_path, monkeypatch):
    """The demo engine has no life, so life_fires is NaN in every design."""
    from bsep_sim.engine import io
    from bsep_sim.server import inputs, tier3
    monkeypatch.setattr(inputs, "RUNS", tmp_path)
    cfg = io.load(ROOT / DEMO)

    class Two(tier3.Ctx):
        n = 0

        def cancelled(self):
            self.n += 1
            return self.n > 2
    part = tier3.optimise(cfg, dict(spec=_demo_study()), Two())
    assert part["info"]["status"] == "cancelled" and len(part["designs"]) == 2 and all(d["life_fires@base"] in (None, "") or math.isnan(d["life_fires@base"]) for d in part["designs"]) and {d["status"] for d in part["designs"]} <= {"ok", "infeasible", "not checked"}
    seen = tier3.optimise(cfg, dict(spec=_demo_study(), saved_only=True), tier3.Ctx())
    assert len(seen["designs"]) == 2 and not seen["info"]["note"]
    r = tier3.optimise(cfg, dict(spec=_demo_study()), tier3.Ctx())
    assert r["info"]["status"] == "done" and not r["info"]["note"] and [d["cached"] for d in r["designs"]][:3] == [True, True, False]


@pytest.mark.parametrize("damage", [lambda t: "", lambda t: t.replace("T_wg_max_K@base", "T_x@base")])
def test_the_page_begins_again_when_its_store_is_damaged(tmp_path, monkeypatch, damage):
    from bsep_sim.engine import io
    from bsep_sim.server import inputs, tier3
    monkeypatch.setattr(inputs, "RUNS", tmp_path)
    cfg = io.load(ROOT / DEMO)
    stop = _stop_after(1)

    class One(tier3.Ctx):
        def cancelled(self):
            return stop()
    tier3.optimise(cfg, dict(spec=_demo_study()), One())
    f = next(tmp_path.rglob("*.csv"))
    f.write_text(damage(f.read_text(encoding="utf-8")), encoding="utf-8")
    empty = tier3.optimise(cfg, dict(spec=_demo_study(), saved_only=True), tier3.Ctx())
    assert empty["designs"] == [] and f.is_file()
    r = tier3.optimise(cfg, dict(spec=_demo_study()), tier3.Ctx())
    assert r["info"]["status"] == "done" and "began again" in r["info"]["note"] and str(tmp_path) not in r["info"]["note"] and not any(d["cached"] for d in r["designs"])


def test_the_present_memory_is_read():
    """In a process of its own: one that ran other tests can hold free memory, and a new block that lands there adds nothing."""
    code = """if True:
        import numpy as np
        from bsep_sim.server.tier3 import _memory_mb
        m = _memory_mb()
        if m is None:
            print("none")
        else:
            block = np.ones(40_000_000)      # 320 MB, given back below
            more = _memory_mb() - m
            del block
            print(more, _memory_mb() - m)"""
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", check=True, cwd=ROOT).stdout.split()
    if out == ["none"]:
        pytest.skip("this system does not give the memory of a process")
    more, left = map(float, out)
    assert more > 250 and left < 100


# --- limits of a study started from the page ------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("method,msg", [(dict(maxiter=10**9), "maxiter 1000000000, the limit is 200"), (dict(popsize=10**12), "popsize"), (dict(name="lhs", samples=10**9), "samples"),
                                        (dict(closest_evals=10**9), "closest evals"), (dict(name="nsga2", generations=10**6), "generations"), (dict(name="grid", levels=10**9), "levels"),
                                        (dict(refine="coordinate", refine_evals=10**7), "refine evals"), (dict(popsize=50, maxiter=200), "designs, the limit is 3,000")])
def test_the_page_refuses_a_study_past_its_limits(method, msg):
    from bsep_sim.engine import io
    from bsep_sim.server import inputs, tier3
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    sp = dict(variables=[dict(path="operating.of", low=1.2, high=1.8)], objectives=[dict(metric="isp_ideal_s", sense="max")], method=method)
    with pytest.raises(inputs.InputError) as e:
        tier3.optimise(cfg, dict(spec=sp), tier3.Ctx())
    text = e.value.errors[0]["message"]
    assert msg in text and "too large for the page" in text
    with pytest.raises(inputs.InputError) as e:
        tier3.sweep(cfg, dict(axes={"of": [1.0 + 1e-4 * i for i in range(200)], "pc": list(range(20, 60))}), tier3.Ctx())
    assert "8,000 points, the limit is 5,000" in e.value.errors[0]["message"]


def test_time_and_memory_end_a_run_with_their_name():
    from bsep_sim.server import tier3
    t = [0.0]
    s = tier3.Stopper(tier3.Ctx(), clock=lambda: t[0], memory=lambda: 100.0)
    assert not s()
    t[0] = 3601.0
    r = Study(_xy(), evaluator=P.quadratic, workers=0, cancel=s).run()
    assert r.info["status"] == "cancelled" and s.why == "the time limit of 60 minutes"
    mb = iter([100.0, 1550.0, 1650.0])
    m = tier3.Stopper(tier3.Ctx(), memory=lambda: next(mb))
    assert not m()
    assert m() and m.why == "the memory limit of 1.5 GB"
    assert not tier3.Stopper(tier3.Ctx(), memory=lambda: None)()
    after_a_heavy_task = tier3.Stopper(tier3.Ctx(), memory=lambda: 4000.0)
    assert not after_a_heavy_task()                                                            # only what this run adds counts
    doc = (ROOT / "docs/models/optimise.md").read_text(encoding="utf-8")
    part = doc[doc.index('<a id="study-limits">'):doc.index('<a id="study-closest">')]
    assert all(f"| {v} " in part for k, v in tier3.STUDY_LIMITS.items() if k not in ("minutes", "memory_mb")) and "60 min" in part and "1.5 GB" in part


def test_an_old_study_that_may_have_stopped_early_is_marked():
    from bsep_sim.server import tier3
    s = spec("corner", [Variable(path="x", low=0, high=1, start=0.1), Variable(path="y", low=0, high=1, start=0.1)], [Objective(metric="f")],
             [Constraint(metric="s", op=">=", limit=1.955)], name="de", popsize=6, maxiter=1, seed=1)
    r = Study(s, evaluator=lambda v: dict(f=v["x"], s=v["x"] + v["y"]), workers=0).run()
    assert not tier3.stopped_early(r)                                                          # a run of this version stores its code version
    del r.info["code"]
    assert tier3.stopped_early(r)
    ok = Study(_xy(start=(0, 0)), evaluator=P.quadratic, workers=0).run()
    del ok.info["code"]
    assert not tier3.stopped_early(ok)


def _table_study(csv, **kw):
    from bsep_sim.engine import io
    d = io.load(ROOT / DEMO).model_dump(mode="json")
    d.update(losses=None, structures=None, transient=None, injector=None, deposit=None, gas_side=dict(ratio_table=str(csv)))
    d["cooling"][0]["n_stations"] = 40
    return StudySpec.model_validate({**dict(name="t", base=d, ipa_table=True, variables=[dict(path="cooling.0.helix_deg", low=28, high=32)],
                                            objectives=[dict(metric="T_wg_max_K")], method=dict(name="grid", levels=2)), **kw})


def _ratio(path, f):
    path.write_text("# label: made up\nx_over_rt,h_ratio\n" + "".join(f"{x},{f * h}\n" for x, h in ((-40, 0.8), (0, 1.0), (10, 0.9))), encoding="utf-8")


@pytest.mark.parametrize("where", ["base", "case"])
def test_a_changed_file_is_not_taken_for_the_stored_one(tmp_path, where):
    """The content of a heat-flux table counts in the hash of each design and in the id of the study, also when a case names it."""
    from bsep_sim.optimise.study import run_study
    csv = tmp_path / "r.csv"
    _ratio(csv, 1.0)
    s = _table_study(csv)
    if where == "case":
        s = _table_study(csv, cases=dict(a=dict(gas_side=dict(ratio_table=str(csv))), b=dict(gas_side=dict(scale=0.9))))
    a = run_study(s, tmp_path / "s", workers=1)
    _ratio(csv, 0.7)
    b, new = run_study(s, tmp_path / "s", workers=1), run_study(s, tmp_path / "new", workers=1)
    col = "obj:T_wg_max_K@worst"
    assert list(b.designs[col]) == list(new.designs[col]) and b.designs[col].max() < a.designs[col].max() - 20
    assert (tmp_path / "s/before_1/designs.csv").is_file() and set(b.designs["study"]) == set(new.designs["study"]) != set(a.designs["study"])
    again = run_study(s, tmp_path / "s", workers=1)
    assert again.designs["cached"].all() and list(again.designs[col]) == list(b.designs[col])


def test_a_hash_that_looks_like_a_number_stays_text(tmp_path, monkeypatch):
    from bsep_sim.optimise import study as sd
    monkeypatch.setattr(sd, "study_id", lambda spec, base: "1234567e8901")
    monkeypatch.setattr(Problem, "key", lambda self, v, extra="": "0" + format(int(1e6 * (3 + v["x"])), "010d") + format(int(1e3 * (3 + v["y"])), "05d"))
    a = sd.run_study(_xy(name="lhs", samples=6), tmp_path / "s", workers=0, evaluator=P.quadratic)
    d = sd.read_designs(tmp_path / "s/designs.csv")
    assert set(d["study"]) == {"1234567e8901"} and list(d["hash"]) == list(a.designs["hash"]) and all(isinstance(h, str) and h[0] == "0" for h in d["hash"])
    b = sd.run_study(_xy(name="lhs", samples=6), tmp_path / "s", workers=0, evaluator=P.quadratic)
    assert not (tmp_path / "s/before_1").exists() and b.designs["cached"].all()
    assert list(sd.StudyResult.load(tmp_path / "s").designs["hash"]) == list(a.designs["hash"])


def test_an_unchecked_start_does_not_meet_every_limit(tmp_path):
    """The coolant of the demo engine is below the range of its correlation at some stations."""
    s = StudySpec.model_validate(dict(name="w", base=str(ROOT / DEMO), variables=[dict(path="cooling.0.helix_deg", low=28, high=32)], objectives=[dict(metric="jacket_dp_bar")],
                                      constraints=[dict(metric="T_wg_max_K", op="<=", limit=1300, label="hot wall"), dict(metric="r_t_mm", op=">=", limit=1, label="throat")],
                                      method=dict(name="grid", levels=2), ipa_table=True, set={"cooling.0.n_stations": 40, "losses": None, "structures": None, "transient": None, "injector": None}))
    r = Study(s, workers=1).run()
    c, text = r.info["closest"], r.summary()
    assert c["state"] == "feasible" and c["unchecked"] == ["hot wall"] and "Reynolds" in c["open"]
    assert "meets every limit" not in text and "inside every limit, but NOT CHECKED: hot wall" in text
    from bsep_sim.report import figures as fg
    svg = fg.study(r)
    assert "inside the limits, NOT CHECKED" in svg
    ok = Study(_xy(start=(0, 0)), evaluator=P.quadratic, workers=0).run()
    assert ok.info["closest"]["unchecked"] == [] and "the starting design meets every limit" in ok.summary() and "NOT CHECKED" not in fg.study(ok)


@pytest.mark.parametrize("wall", [{}, dict(printed="lpbf_AB_Li2024"), dict(RA_pct=None)])
def test_a_life_that_cannot_be_assessed_does_not_meet_its_limit(tmp_path, wall):
    """With a reduction of area the formula gives a life at any temperature. No data stand behind it above 1033 K or for a printed wall, and the analysis says so."""
    from test_false_passes import sound
    d = sound(**{f"structures__{k}": v for k, v in wall.items()}).model_dump(mode="json")
    s = StudySpec.model_validate(dict(name="l", base=d, ipa_table=True, set={"cooling.0.n_stations": 40, "losses": None, "transient": None, "injector": None},
                                      variables=[dict(path="operating.of", low=0.94, high=0.96)], objectives=[dict(metric="isp_ideal_s", sense="max")],
                                      constraints=[dict(metric="life_fires", op=">=", limit=100, label="wall life")], method=dict(name="grid", levels=2)))
    r = run_study(s, tmp_path / "s", workers=1)
    assert r.info["n_ok"] == 0 and r.info["n_not_checked"] == r.info["n_designs"] >= 2 and "wall life" in r.info["closest"]["unchecked"]
    assert "NOT CHECKED: wall life" in r.summary() and "meets every limit" not in r.summary() and "wall life NOT CHECKED" in r.best["reason"]
    again = run_study(s, tmp_path / "s", workers=1)
    assert again.designs["cached"].all() and set(again.designs["status"]) == {"not checked"}


def test_a_life_inside_the_data_is_checked():
    """A cool wall with a reduction of area: the limit counts as before."""
    from bsep_sim.engine import analysis as an, io
    from bsep_sim.engine.config import EngineConfig
    d = io.load(ROOT / DEMO).model_dump(mode="json")
    d["structures"].update(RA_pct=30.0)
    d.update(gas_side=dict(scale=0.35), losses=None, transient=None, injector=None)
    r = an.analyze(EngineConfig.model_validate(d), ipa_table=True)
    assert r.summary["T_wg_max"] < 1033 and r.summary["min_life"] > 0 and r.life_not_assessed == ""
    s = StudySpec(name="l", base=d, variables=[Variable(path="operating.of", low=1.1, high=1.3)], objectives=[Objective(metric="isp_ideal_s", sense="max")], constraints=[Constraint(metric="life_fires", op=">=", limit=100)])
    p = Problem(s)
    m = {"isp_ideal_s@base": 230.0, "life_fires@base": 500.0}
    assert p.score(dict(status="ok", reason="", metrics=m))["status"] == "ok" and p.score(dict(status="ok", reason="", metrics={**m, "life_fires@base": 50.0}))["status"] == "infeasible"
    assert p.score(dict(status="ok", reason="", metrics=m, life="hot"))["status"] == "not checked"


def _limited(metric, op, limit, value, params=None, **rec):
    """The score of a design with one limit, and what is open in it."""
    s = StudySpec(name="o", variables=[Variable(path="x", low=0, high=1)], objectives=[Objective(metric="cost")], constraints=[Constraint(metric=metric, op=op, limit=limit)], metric_params=params or {}, method=Method(name="lhs"))
    p, r = Problem(s, evaluator=lambda v: {}), dict(status="ok", reason="", metrics={"cost@base": 0.0, f"{metric}@base": value}, **rec)
    return p.score(r)["status"], p.unchecked(r)


@pytest.mark.parametrize("metric, op, limit, value, params", [
    ("jacket_dp_bar", "<=", 10.0, 9.0, None), ("pressure_margin_bar", ">=", 0.0, 1.0, None), ("summary:fuel_p_required", "<=", 60e5, 59e5, None),
    ("summary:c0_IPA_dp", "<=", 10e5, 9e5, None), ("pressure_margin_stacked_bar", ">=", 0.0, 2.5, {"pressure_margin_stacked_bar": dict(dp_factor=1.3, manifold_bar=0.0, injector_cd_bar=0.0)})])
def test_a_pressure_limit_met_by_less_than_the_drop_can_read_low_is_not_checked(metric, op, limit, value, params):
    assert _limited(metric, op, limit, value, params, dp_add={"fuel": 2.0}) == ("not checked", [metric])
    assert _limited(metric, op, limit, value, params) == ("ok", [])
    far = limit + (value - limit) * 3                                  # further inside than the drop can read low
    assert _limited(metric, op, limit, far, params, dp_add={"fuel": 2.0})[0] == "ok"


@pytest.mark.parametrize("metric, limit, value", [("life_fires", 100.0, 500.0), ("min_sf_yield", 1.0, 2.0), ("summary:min_sf_yield_tube", 1.0, 2.0)])
def test_a_wall_limit_under_a_soot_layer_is_not_checked(metric, limit, value):
    assert _limited(metric, ">=", limit, value, soot="soot text") == ("not checked", [metric])


@pytest.mark.parametrize("metric", ["summary:T_wg_max", "summary:min_life", "summary:min_sf_yield", "summary:fuel_p_margin"])
def test_a_limit_on_a_summary_value_with_a_metric_of_its_own_is_refused(metric):
    with pytest.raises(ValueError, match="leaves out the checks"):
        Constraint(metric=metric, op="<=", limit=1.0)


def test_a_wall_temperature_and_a_life_that_are_open_are_not_checked():
    """A wall that could not be solved in 2-D, one that is clear, and a life with no number."""
    judged = lambda state: {"base": {"T_wg_max_K 1200": dict(state=state, T=1195.0, note="close")}}          # noqa: E731
    assert _limited("T_wg_max_K", "<=", 1200.0, 1190.0, wall=judged("check")) == ("not checked", ["T_wg_max_K"])
    assert _limited("T_wg_max_K", "<=", 1200.0, 1190.0, wall=judged("clear")) == ("ok", [])
    assert _limited("life_fires", ">=", 100.0, math.nan, life="no data") == ("not checked", ["life_fires"])


def test_every_summary_value_with_a_twin_equals_the_metric():
    """The factors of `metrics.SAME` against the metrics themselves."""
    from bsep_sim.engine import analysis, io
    from bsep_sim.optimise import metrics as mt
    res = analysis.analyze(io.load(ROOT / DEMO), ipa_table=True)
    twins = {k: mt.same(f"summary:{k}") for k in res.summary if k.startswith(("T_w", "q_max", "Q_jacket", "u_max", "c0_", "fuel_p_margin", "ox_p_margin", "max_", "min_sf_yield"))}
    seen = {n: res.summary[k] * f for k, (n, f) in twins.items() if n in mt.METRICS and k != "min_sf_yield_tube"}
    assert len(seen) >= 11 and all(mt.compute([n], res, {})[n] == pytest.approx(v) for n, v in seen.items())


@pytest.mark.parametrize("damage", ["", "nonsense", "[]"])
def test_a_stored_design_without_the_ground_of_its_verdict_is_refused(tmp_path, damage):
    from bsep_sim.optimise.study import StoredDesigns
    s = spec("b", [Variable(path="x", low=-3, high=3), Variable(path="y", low=-3, high=4)], [Objective(metric="f")], name="lhs", samples=4)
    run_study(s, tmp_path, workers=0, evaluator=P.quadratic)
    rows = list(csv.reader((tmp_path / "designs.csv").open(newline="", encoding="utf-8")))
    rows[2][rows[0].index("basis")] = damage
    with (tmp_path / "designs.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    with pytest.raises(StoredDesigns, match="row 3"):
        run_study(s, tmp_path, workers=0, evaluator=P.quadratic)


def test_a_run_that_is_not_saved_refuses_designs_of_another_version_and_moves_nothing(tmp_path, monkeypatch):
    from bsep_sim.optimise import study
    a, b = (spec("n", [Variable(path="x", low=-3, high=3), Variable(path="y", low=-3, high=4)], [Objective(metric="f")], name="lhs", samples=n) for n in (4, 5))
    run_study(a, tmp_path, workers=0, evaluator=P.quadratic)
    before = (tmp_path / "designs.csv").read_bytes()
    assert run_study(a, tmp_path, save=False, workers=0, evaluator=P.quadratic).designs["cached"].all()
    run_study(b, tmp_path, save=False, workers=0, evaluator=P.quadratic)
    assert not run_study(a, tmp_path, save=False, fresh=True, workers=0, evaluator=P.quadratic).designs["cached"].any()
    monkeypatch.setattr(study, "results_version", lambda: "other")
    with pytest.raises(study.StoredDesigns, match="another version"):
        run_study(a, tmp_path, save=False, workers=0, evaluator=P.quadratic)
    assert (tmp_path / "designs.csv").read_bytes() == before and not (tmp_path / "before_1").exists()


def test_a_start_with_losses_left_out_does_not_meet_every_limit():
    from bsep_sim.optimise.study import explain
    c = dict(state="feasible", unchecked=[], open="")
    assert explain(c) == ["the starting design meets every limit"] and "left out" in explain(c, ["NOT CHECKED: x"])[0]


def test_a_caution_of_any_run_is_noted_once():
    """Only a corner of the ranges leaves the range of the coolant correlation: the note says so, and nothing is said for a result that does not use the march."""
    from bsep_sim.optimise.sensitivity import cautions
    runs = lambda: [dict(_soot=[], _jacket_dp=[], _coolant=[]), dict(_soot=["soot"], _jacket_dp=["drop low"], _coolant=[(5, 40, 3000.0)]), dict(_soot=["soot"], _jacket_dp=[], _coolant=[(9, 40, 2000.0)]), None]  # noqa: E731
    soot, cool = cautions(runs(), ["T_wg_max_K"])
    assert soot == "soot. This holds for 2 of 3 runs." and "up to 9 of 40 stations" in cool and "down to 2000" in cool and "2 of 3 runs" in cool
    assert len(cautions(runs(), ["jacket_dp_bar"])) == 2 and cautions(runs(), ["isp_ideal_s"]) == []
    r = runs()
    cautions(r, ["isp_ideal_s"])
    assert all(q is None or not q for q in r)                          # the values are left as results alone
