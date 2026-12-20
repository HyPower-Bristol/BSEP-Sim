# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Optimiser, trade-study engine and standard sweeps: analytic problems with known answers, the engine hand calculation (ideal area
ratio for sea-level thrust), spec validation, caching, cancellation, pool, save/load, macros, sweeps."""
import math
import threading
import warnings
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.optimise import Constraint, Method, Objective, Study, StudySpec, Variable, list_metrics, list_macros, sweeps
from bsep_sim.optimise import problems as P
from bsep_sim.optimise.evaluate import Problem

ROOT = Path(__file__).resolve().parents[1]
E5 = "configs/e5_60bar_2kN_65split_90bar.yaml"
warnings.filterwarnings("ignore")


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
    assert StudySpec.model_validate(yaml.safe_load((tmp_path / "spec.yaml").read_text())).method.seed == 1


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
    d = dict(name="v", base=E5, set={"losses": None}, variables=[dict(path="operating.of", low=1.2, high=1.8)], objectives=[dict(metric="T_wg_max_K")])
    d.update(patch)
    with pytest.raises(ValueError) as e:
        Problem(StudySpec.model_validate(d))
    assert msg in str(e.value)


def test_metric_and_macro_listing():
    ms = {m["name"]: m for m in list_metrics(yaml.safe_load((ROOT / E5).read_text()))}
    assert ms["T_wg_max_K"]["available"] and ms["T_wg_max_K"]["unit"] == "K" and ms["pressure_margin_stacked_bar"]["why"]
    assert {m["name"] for m in list_macros()} >= {"helix", "height_profile", "split", "finish_ra"}


def test_macros_reproduce_the_recommended_layout():
    s = StudySpec.from_yaml(ROOT / "configs/studies/e5_channel_layout_60bar.yaml")
    pb = Problem(s)
    ref = {**pb.start(), **s.reference}
    k = pb.design(ref)["cooling"][0]
    rec = yaml.safe_load((ROOT / E5).read_text())["cooling"][0]
    assert k["n_channels"] == rec["n_channels"] == 9 and k["helix_deg"] == 65.0
    assert k["roof_gable_deg"] == pytest.approx(rec["roof_gable_deg"], abs=1e-9)
    assert k["width"]["throat"] == pytest.approx(rec["width"]["throat"], rel=1e-12)
    assert k["height"]["points"] == [list(map(float, p)) for p in rec["height"]["points"]] or np.allclose(k["height"]["points"], rec["height"]["points"])
    assert np.allclose(k["split_outside"], rec["split_outside"], atol=0.1)


def _no_cooling_base():
    d = yaml.safe_load((ROOT / E5).read_text())
    d.update(cooling=None, structures=None, losses=None, transient=None, injector=None)
    d["chamber"].update(thrust=None, r_t=0.0082)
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
    cfg = io.load(ROOT / E5)
    t = time.time()
    r = sweeps.sweep_of(cfg)
    assert time.time() - t < 10 and len(r.rows) == 21 * 4 * 2
    ratio = np.array([x["cstar_hand_ratio"] for x in r.rows])
    assert 0.995 < ratio.min() and ratio.max() < 1.03
    assert r.current["of"] == cfg.operating.of and any(o["column"] == "isp_amb_eff" for o in r.optimum)
    o = next(o for o in r.optimum if o["column"] == "cstar_eff" and o["group"] == {"pc": 60.0, "frozen": 0})
    assert 1.6 < o["x_refined"] < 1.9


def test_sweeps_common_format():
    from bsep_sim.engine import io
    cfg = io.load(ROOT / E5)
    e = sweeps.sweep_eps(cfg)
    assert e.hand["eps_pe_equals_pa_CEA"] == pytest.approx(e.optimum[0]["x_refined"], rel=2e-3)
    a = sweeps.sweep_altitude(cfg, alt=[0, 5000, 10000])
    assert [r["alt"] for r in a.rows] == [0, 5000, 10000] and a.rows[0]["thrust_N"] == pytest.approx(2000.0, rel=1e-3) and a.rows[2]["thrust_N"] > a.rows[0]["thrust_N"]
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
    d = yaml.safe_load((ROOT / E5).read_text())
    d.update(structures=None, losses=None, transient=None, injector=None)
    d["cooling"][0]["n_stations"] = 40
    cfg = EngineConfig.model_validate(d)
    a, b = analyze(cfg), analyze(cfg, ipa_table=True)
    assert b.summary["T_wg_max"] == pytest.approx(a.summary["T_wg_max"], abs=1.0)
    assert b.summary["c0_IPA_dp"] == pytest.approx(a.summary["c0_IPA_dp"], rel=5e-3)


# --- fixed / solved / range / target / limit (docs/plan/suite-capabilities.md 2.7 worked cases) --------------------------------------------

E5B = "configs/e5_60bar_2kN.yaml"
EPS = 9.069250827225751


def _prob(q, **kw):
    from bsep_sim.optimise.problem import Problem
    return Problem(str(ROOT / E5B), q, **kw)


def test_case1_new_design_sizes_the_throat():
    r = _prob({"thrust": 2000, "pc": 6e6, "of": 1.5, "eps": EPS, "eta_cstar": 0.94}).solve()
    v = r["values"]
    assert v["d_t"] / 2 * 1e3 == pytest.approx(8.214, abs=0.001) and v["mdot"] == pytest.approx(0.7844, abs=1e-4) and v["isp"] == pytest.approx(260.0, abs=0.05)
    assert 2000 / (6e6 * v["cf"]) == pytest.approx(math.pi * (v["d_t"] / 2) ** 2, rel=1e-9)             # hand: At = F / (Pc Cf)


def test_case2_inverse_gives_the_thrust():
    r = _prob({"d_t": 0.016428047982182477, "thrust": {"state": "solve"}}).solve()
    assert r["values"]["thrust"] == pytest.approx(2000.0, rel=1e-3) and r["mode"] == "evaluate"


def test_case3_same_thrust_on_a_16_mm_throat_solves_pc():
    r = _prob({"thrust": 2000, "d_t": 0.016, "pc": {"state": "solve"}}).solve()
    pc = r["values"]["pc"]
    assert pc / 1e5 == pytest.approx(63.2, rel=0.01) and r["values"]["mdot"] == pytest.approx(0.78, abs=0.01)
    assert pc == pytest.approx(2000 / (math.pi * 0.008 ** 2 * r["values"]["cf"]), rel=1e-9)             # hand at the solved Cf


def test_case4_thrust_out_of_reach_says_so():
    from bsep_sim.optimise.problem import StateError
    with pytest.raises(StateError) as e:
        _prob({"thrust": 2000, "d_t": 0.016, "pc": 6e6, "eps": {"state": "solve"}}).solve()
    m = str(e.value)
    assert "cannot be reached" in m and "Cf 1.658" in m and "highest Cf" in m                      # hand: 2000 / (60e5 x 2.0106e-4) = 1.658


def test_case5_of_sweep_maximum_isp_matches_stage_a_table():
    r = _prob({"pc": 6e6, "eps": EPS, "eta_cstar": 1.0, "d_t": 0.016428, "of": {"state": "range", "min": 1.0, "max": 2.6}}, objective={"metric": "isp", "sense": "max"}).solve()
    import pandas as pd
    row = pd.read_csv(ROOT / "data/e5/stage_a_performance.csv").query("pc_bar == 60 and dfh == 'chao_rossini_1965'").iloc[0]
    assert r["values"]["of"] == pytest.approx(row.of_opt, abs=0.005) and r["values"]["isp"] == pytest.approx(row.isp_sl_ideal, abs=0.01)


def test_case6_optimum_expansion_is_pe_equals_pa():
    from bsep_sim.optimise.problem import Problem
    r = _prob({"pc": 6e6, "of": 1.96, "eta_cstar": 1.0, "d_t": 0.016428, "eps": {"state": "range", "min": 3, "max": 20}}, objective={"metric": "isp", "sense": "max"}).solve()
    assert r["values"]["eps"] == pytest.approx(9.07, abs=0.05) and r["values"]["pe"] == pytest.approx(101325, rel=2e-3)
    back = Problem(str(ROOT / E5B), {"pc": 6e6, "of": 1.96, "pe": 101325, "eps": {"state": "solve"}, "d_t": 0.016428}).solve()
    assert back["values"]["eps"] == pytest.approx(r["values"]["eps"], rel=2e-3)


def test_case26_under_determined_names_the_missing_size():
    from bsep_sim.optimise.problem import StateError
    with pytest.raises(StateError) as e:
        _prob({"pc": 6e6, "of": 1.5}, strict=True).solve()
    assert "under-determined" in str(e.value) and "engine size" in str(e.value) and "area ratio" in str(e.value)


def test_case27_over_determined_names_the_two_isp():
    from bsep_sim.optimise.problem import StateError
    with pytest.raises(StateError) as e:
        _prob({"thrust": 2000, "mdot": 0.80, "pc": 6e6, "of": 1.5, "eta_cstar": 0.94, "eps": EPS}).solve()
    m = str(e.value)
    assert "254.9 s" in m and "260.0 s" in m and "0.922" in m                                        # hand: 2000 / (0.80 x 9.80665) = 254.9 s


def test_case29_channel_count_must_divide_by_passes():
    from bsep_sim.optimise.problem import StateError
    with pytest.raises(StateError) as e:
        _prob({"cooling.0.layout": "up_and_back", "cooling.0.n_channels": 9}).solve()
    assert "divide by 2" in str(e.value) and "8 or 10" in str(e.value)


def test_core_chain_agrees_with_the_server_quantities_module():
    sq = pytest.importorskip("bsep_sim.server.quantities")
    from bsep_sim.engine import io
    cfg = io.load(ROOT / E5B)
    for q in ({"thrust": 2000, "pc": 6e6, "of": 1.5, "eps": EPS}, {"thrust": 2000, "d_t": 0.016, "pc": {"state": "solve"}}, {"pe": 101325, "eps": {"state": "solve"}}):
        a, b = sq.solve(cfg, q)["values"], _prob(q).solve()["values"]
        for k in ("pc", "of", "eps", "d_t", "mdot", "thrust"):
            assert b[k] == pytest.approx(a[k], rel=2e-3)


@pytest.mark.slow
def test_case23_feed_limited_pc():
    r = _prob({"pc": {"state": "solve", "min": 5e6, "max": 8e6}, "pressure_margin_bar": {"state": "target", "value": 0.0}, "feed.p_fuel_delivery": 9101325.0}).solve()
    pc = r["solved"]["pc"]
    assert r["values"]["pressure_margin_bar"] == pytest.approx(0.0, abs=1e-6) and 6.5e6 < pc < 7.5e6   # hand 69.2 bar assumes a jacket drop of 8 bar; the model's own drop is smaller at this layout


@pytest.mark.slow
def test_case28_limit_that_cannot_be_met_reports_lowest_found():
    from bsep_sim.optimise.problem import Problem, StateError
    q = {"@helix.angle": {"state": "range", "min": 60, "max": 70}, "@height_profile.h_throat": {"state": "range", "min": 1.5e-3, "max": 2.5e-3},
         "T_wg_max_K": {"state": "limit", "max": 1255.0}}
    x = dict(set={"deposit": None}, macros={"helix": {"min_rib": 1.05e-3, "true_width": 1.5e-3}, "split": {"min_rib": 1.05e-3},
                  "height_profile": {"h_far": 3e-3, "a": -1.5, "b": 0.4}})
    p = Problem(str(ROOT / E5), q, objective={"metric": "T_wg_max_K", "sense": "min"}, extra=x, method=dict(popsize=4, maxiter=2))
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
