# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The finite-area combustor and the freeze point of an engine reach the tools that work out its exit state again: the extension study, the exhaust loads
and the flight's full-flow check. Each is compared with the engine calculation, which has its own route to the exit pressure."""
import math
from pathlib import Path

import pytest

from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze, exit_pressure
from bsep_sim.engine.hardware import freeze
from bsep_sim.engine.offdesign import FireSetting, predict_fire
from bsep_sim.flight import engine_history as eh
from bsep_sim.nozzle import exhaust
from bsep_sim.nozzle import extension as ex
from bsep_sim.nozzle import performance

ROOT = Path(__file__).resolve().parents[1]
OPTIONS = {"off": {}, "finite area": dict(finite_area=True), "freeze point": dict(freeze_eps=1.5), "both": dict(finite_area=True, freeze_eps=1.5)}


@pytest.fixture(scope="module", params=list(OPTIONS))
def case(request):
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    cfg = cfg.model_copy(update=dict(cooling=None, structures=None, transient=None, losses=None, deposit=None, injector=None, feed=None,
                                     operating=cfg.operating.model_copy(update=OPTIONS[request.param])))
    return request.param, cfg, analyze(cfg, run_regen=False)


def test_exit_pressure_of_the_shared_function(case):
    name, cfg, res = case
    o = cfg.operating
    pe = o.pc / performance.pc_over_pe(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, o.frozen, o.prop, **performance.expansion_of(cfg), fuel_T=o.fuel_T)
    assert pe == pytest.approx(exit_pressure(res), rel=1e-6)
    plain = o.pc / performance.cea_pc_over_pe(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, o.frozen, o.prop, o.fuel_T)
    assert 1 - pe / plain == pytest.approx({"off": 0.0, "finite area": 0.0059, "freeze point": 0.0396, "both": 0.0453}[name], abs=5e-4)


def test_exhaust_state(case):
    _, cfg, res = case
    g, o = exhaust.exit_gas(cfg, res), cfg.operating
    assert g["p"] == pytest.approx(exit_pressure(res), rel=3e-4)          # this tool takes the fuel at its own temperature, exit_pressure() at 25 C
    Ae = math.pi * float(res.contour.r[-1]) ** 2                   # the flow and the pressure at the exit give the thrust back
    assert g["rho"] * g["V"] ** 2 * Ae + (g["p"] - o.p_amb) * Ae == pytest.approx(res.thrust, rel=5e-3)
    assert g["rho"] * g["V"] * Ae == pytest.approx(res.mdot, rel=5e-3)


def test_flight_uses_the_same_expansion(case):
    _, _, res = case
    q = eh.QuasiSteady(res)
    o = res.config.operating
    assert q._cea(o.pc, o.of) == pytest.approx((res.perf.cf_vac, res.perf.cstar), rel=1e-6)
    from bsep_sim.nozzle import separation, sideload
    g = separation.gamma_equivalent(o.pc / exit_pressure(res), res.config.chamber.eps)
    assert q.pc_full_flow() == pytest.approx(sideload.full_flow_pc_over_pa(res.contour, g) * eh.P_STD, rel=1e-6)


@pytest.mark.parametrize("name", list(OPTIONS))
def test_the_extension_study_starts_from_the_engine(name):
    """Without a change of the nozzle the study gives the thrust of the predicted fire."""
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    hw = freeze(cfg.model_copy(update=dict(cooling=None, structures=None, transient=None, losses=None, deposit=None, injector=None,
                                           operating=cfg.operating.model_copy(update=OPTIONS[name]))))
    pred = predict_fire(hw, FireSetting(pc=40e5, of=1.2), fast=True)
    op = ex.OpPoint.from_prediction(hw, pred)
    gas = ex.Gas(op, hw.config.chamber.eps)
    P = pred.performance
    assert gas.pe(hw.config.chamber.eps) == pytest.approx(exit_pressure(pred.result), rel=1e-6)
    assert gas.cstar == pytest.approx(pred.result.cstar, rel=1e-6)
    m = ex.NozzleModel(pred.result.contour, op, pred.result.summary["lambda_div"], losses=False, tw_over_t0=None, gas=gas, label="existing")
    assert m.at(101325.0)["thrust"] == pytest.approx(P["thrust"], rel=1e-4)


# --- the app: quick result, the exit pressure and its solve for the area ratio, sweeps ------------------------------------------------------------

def test_quick_result_of_the_app(case):
    from bsep_sim.server import compute
    _, cfg, res = case
    p = compute.tier1(cfg)["perf"]
    assert p["pe"] == pytest.approx(exit_pressure(res), rel=1e-9) and p["pe_over_pamb"] == pytest.approx(p["pe"] / cfg.operating.p_amb)


@pytest.mark.parametrize("target", [7e4, 1.2e5])
def test_exit_pressure_solves_for_the_area_ratio(case, target):
    """Both solvers of the app (the quick one and the design problem behind Target and Range) end at the area ratio where the engine has that exit pressure."""
    from bsep_sim.optimise.problem import Problem
    from bsep_sim.server import quantities
    _, cfg, _ = case
    q = dict(pe=dict(state="target", value=target), eps=dict(state="solve"))
    a, b = quantities.solve(cfg, q)["values"], Problem(cfg, q).solve()["values"]
    assert a["eps"] == pytest.approx(b["eps"], rel=1e-4)
    r = analyze(cfg.model_copy(update=dict(chamber=cfg.chamber.model_copy(update=dict(eps=a["eps"], lambda_div=None)))), run_regen=False)
    assert exit_pressure(r) == pytest.approx(target, rel=1e-4)


def test_size_and_sweep_follow_the_engine(case):
    from bsep_sim.optimise import sweeps
    from bsep_sim.server import quantities
    _, cfg, res = case
    v, row = quantities.solve(cfg)["values"], sweeps.point(cfg, alt=0.0)
    assert v["mdot"] == pytest.approx(res.mdot, rel=1e-6) and v["pe"] == pytest.approx(exit_pressure(res), rel=1e-6)
    assert row["mdot"] == pytest.approx(res.mdot, rel=1e-4) and row["pe_bar"] * 1e5 == pytest.approx(exit_pressure(res), rel=1e-4)
    assert row["cstar_ideal"] == pytest.approx(res.perf.cstar, rel=1e-4) and row["pe_over_psep"] == pytest.approx(res.summary["pe_over_psep"], rel=1e-3)


def test_a_frozen_sweep_leaves_the_freeze_point_out():
    from bsep_sim.optimise import sweeps
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    held = cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=dict(freeze_eps=1.5))))
    assert sweeps.point(held, frozen=True)["pe_bar"] == pytest.approx(sweeps.point(cfg, frozen=True)["pe_bar"], rel=1e-6)
