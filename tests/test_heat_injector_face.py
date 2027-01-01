# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Injector face heat flux and plate temperature (bsep_sim/heat/injector_face.py, docs/models/heat-injector-face.md)."""
import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from pydantic import ValidationError

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig, InjectorFace
from bsep_sim.heat import injector_face as jf

ROOT = Path(__file__).resolve().parents[1]
K = 20.0


def test_fraction_of_the_barrel_flux_from_the_oms_data():
    """FRACTION derived from Figure 106: Bartz 1957 by hand on the 6000 lbf thruster (125 psia class, contraction 2.05), CEA for N2O4/MMH."""
    from rocketcea.cea_obj import CEA_Obj
    from bsep_sim.validation import handcalc as H
    c = CEA_Obj(oxName="N2O4", fuelName="MMH")
    D, Tw, eps, pc = math.sqrt(4 * 27.8 / math.pi) * 0.0254, 616.0, 2.05, 117.0
    out = []
    for of in jf.OMS_OF:
        T0, cs = c.get_Tcomb(Pc=pc, MR=of) / 1.8, c.get_Cstar(Pc=pc, MR=of) * 0.3048
        cp, mu, _, pr = c.get_Chamber_Transport(Pc=pc, MR=of, eps=20, frozen=1)
        g = c.get_Chamber_MolWt_gamma(Pc=pc, MR=of, eps=20)[1]
        h = H.bartz_h(D, D / 2, mu * 1e-4, cp * 4186.8, pr, pc * jf.PSIA / cs, eps, H.mach_from_eps(eps, g, False), g, Tw / T0)
        out.append(jf.oms_face_flux(pc * jf.PSIA, of) / (h * (T0 - Tw)))
    assert 0.5 * sum(out) == pytest.approx(jf.FRACTION["mid"], abs=0.01)
    assert min(out) * (1 - jf.OMS_SCATTER) == pytest.approx(jf.FRACTION["low"], abs=0.01)
    assert max(out) * (1 + jf.OMS_SCATTER) == pytest.approx(jf.FRACTION["high"], abs=0.01)


def test_oms_law_value():
    # O/F 1.65 at 117 psia: 0.013925 x 117 = 1.63 Btu/(in2 s), inside the 1.5 to 2.0 the report calls typical
    assert jf.oms_face_flux(117 * jf.PSIA, 1.65) / jf.BTU_IN2_S == pytest.approx(1.629, abs=0.001)


def test_plate_without_passage_is_a_slab():
    c = jf.solve_cell(0.0, 5e-3, 3e-3, lambda T: 2e6, 8000.0, 0.0, 400.0, lambda T: K)
    assert c.T_face.max() == pytest.approx(400.0 + 2e6 * (1 / 8000.0 + 3e-3 / K), rel=1e-4)
    assert c.T_back.max() == pytest.approx(400.0 + 2e6 / 8000.0, rel=1e-4)
    assert c.Q == pytest.approx(2e6 * math.pi * 25e-6, rel=1e-6)


def test_conductive_plate_is_one_temperature():
    a, b = 1e-3, 5e-3
    c = jf.solve_cell(a, b, 3e-3, lambda T: 1e6, 5000.0, 20000.0, 400.0, lambda T: 1e6)
    A = math.pi * (b * b - a * a)
    T = 400.0 + 1e6 * A / (5000.0 * A + 20000.0 * 2 * math.pi * a * 3e-3)
    assert np.ptp(c.T) < 0.05 and c.T_face.max() == pytest.approx(T, abs=0.1)
    assert c.Q_bore + c.Q_back == pytest.approx(c.Q)


def test_heat_balance_with_a_flux_that_depends_on_the_wall():
    h, T0 = 1500.0, 3000.0
    c = jf.solve_cell(2e-3, 8e-3, 3e-3, lambda T: h * (T0 - T), 4000.0, 15000.0, 400.0, lambda T: 11.0 + 0.012 * (T - 273.0))
    r = c.r
    dA = math.pi * ((r + 0.5 * (r[1] - r[0])) ** 2 - (r - 0.5 * (r[1] - r[0])) ** 2)
    assert float(np.sum(h * (T0 - c.T_face) * dA)) == pytest.approx(c.Q, rel=1e-4)
    assert np.all(np.diff(c.T_face) > 0)                                            # hottest at the edge of the cell


def test_grid():
    f = lambda nr, nz: jf.solve_cell(2e-3, 10e-3, 3e-3, lambda T: 2e6, 3000.0, 25000.0, 400.0, lambda T: K, nr, nz).T_face.max()          # noqa: E731
    assert abs(f(28, 16) / f(56, 32) - 1.0) < 0.005


def test_cell_input_checks():
    with pytest.raises(ValueError):
        jf.solve_cell(3e-3, 2e-3, 1e-3, lambda T: 1e6, 1e3, 1e3, 300.0, lambda T: K)
    with pytest.raises(ValueError, match="no cooling"):
        jf.solve_cell(1e-3, 2e-3, 1e-3, lambda T: 1e6, 0.0, 0.0, 300.0, lambda T: K)
    for bad in (dict(thickness=3e-3), dict(thickness=3e-3, h_back=1e3, gallery_height=1e-3), dict(thickness=0.0, h_back=1e3)):
        with pytest.raises(ValidationError):
            InjectorFace(**bad)


def _run(face, **top):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector_face=face, **top)
    d["cooling"][0]["n_stations"] = 40
    return analysis.analyze(EngineConfig.model_validate(d))


@pytest.fixture(scope="module")
def demo():
    return _run(dict(thickness=3e-3, gallery_height=3e-3, T_limit=1200.0))


def test_demo(demo):
    from bsep_sim.validation import handcalc as H
    s = demo.summary
    assert s["face_low_T_max"] < s["face_mid_T_max"] < s["face_high_T_max"] == s["face_T_max"]
    assert s["face_T_coolant"] == pytest.approx(demo.circuits[0]["T_out"]) and s["face_time_constant"] > 0.5
    txt = " ".join(demo.flags)
    assert "INJECTOR FACE: hottest steady plate temperature" in txt and "UNVALIDATED" in txt and "above the user limit 1200" in txt
    rows = [r for r in H.engine_checks(demo) if r.sim == "Injector face"]
    assert len(rows) == 2 and all(r.status == "lines up" for r in rows), [(r.quantity, r.ratio) for r in rows]


def test_off_by_default_and_given_flux(demo):
    from bsep_sim.validation import handcalc as H
    off = _run(None)
    assert not any(k.startswith("face_") for k in off.summary)
    assert {k: v for k, v in demo.summary.items() if not k.startswith("face_")} == pytest.approx(off.summary, nan_ok=True)
    res = _run(dict(thickness=2e-3, h_back=8000.0, heat_flux=1.5e6, material="CuCrZr_wrought_SAA"))
    rows = [r for r in H.engine_checks(res) if r.sim == "Injector face"]
    assert len(rows) == 2 and all(r.status == "lines up" for r in rows), [(r.quantity, r.ratio) for r in rows]


def test_orifice_injector():
    res = analysis.analyze(EngineConfig.model_validate({**yaml.safe_load((ROOT / "configs/example_2kN_30bar_n2o_ethanol.yaml").read_text(encoding="utf-8")),
                                                        "injector_face": dict(thickness=4e-3, gallery_height=2e-3)}))
    f = res.injector_face
    assert f["n"] == res.config.orifice_injector.n_holes_fuel and res.summary["face_T_max"] > f["T_cool"]


def test_needs_an_injector_block():
    with pytest.raises(ValueError, match="injector or orifice_injector"):
        _run(dict(thickness=3e-3, h_back=5e3), injector=None)


def test_the_live_server_accepts_a_face_plate():
    """The first pass, the stability task and the geometry export leave the injector out. The face plate needs it and has to go with it, or a design
    with the block never recalculates in the app."""
    from bsep_sim.server import app, compute, tier3

    class Ctx:
        def progress(self, *a):
            pass
    d = yaml.safe_load((Path(__file__).resolve().parents[1] / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d["injector_face"] = dict(thickness=3e-3, gallery_height=3e-3)
    on = EngineConfig.model_validate(d)
    off = on.model_copy(update=dict(injector_face=None))
    assert compute.tier1(on)["perf"] == compute.tier1(off)["perf"]
    assert tier3.TASKS["stability"](on, {}, Ctx()).keys() == tier3.TASKS["stability"](off, {}, Ctx()).keys()
    assert app._export_geometry(on, "json", "contour")


def _demo_with_plate():
    d = yaml.safe_load((Path(__file__).resolve().parents[1] / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d["injector_face"] = dict(thickness=4e-3, gallery_height=4e-3)
    return d


def test_the_fixes_task_evaluates_a_design_with_a_face_plate():
    from bsep_sim.server import tier3

    class Ctx:
        def progress(self, *a):
            pass
        own_progress = check = progress
    r = tier3.TASKS["fixes"](EngineConfig.model_validate(_demo_with_plate()), dict(target=dict(metric="T_wg_max_K", op="<=", limit=900.0)), Ctx())
    assert r["now"] > 900.0 and any("per10" in x for x in r["rows"]), r


@pytest.mark.parametrize("cooled", [True, False])
def test_off_design_runs_a_design_with_a_face_plate(cooled):
    from bsep_sim.engine import hardware
    from bsep_sim.engine.offdesign import FireSetting, predict_fire
    d = _demo_with_plate()
    if cooled:
        d["cooling"][0]["n_stations"] = 40
    else:
        d["cooling"] = None
    p, q = (predict_fire(hardware.freeze(EngineConfig.model_validate(c)), FireSetting(pc=35e5, of=1.3), fast=True, suggest_backpressure=False) for c in (d, dict(d, injector_face=None)))
    assert p.status != "infeasible", p.infeasible
    assert p.status == q.status and p.performance == q.performance
