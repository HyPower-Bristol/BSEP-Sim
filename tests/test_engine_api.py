# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import math

import pytest
from pydantic import ValidationError

from bsep_sim.engine import io
from bsep_sim.engine.analysis import G0, analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.thermochem import cea


def _cfg(**chamber):
    d = io.load("tests/data/designs-before-alpha-2/e4_like.yaml").model_dump()
    d["cooling"] = None
    d["chamber"].update(chamber)
    return EngineConfig.model_validate(d)


def test_schema_rejects_bad_input():
    d = io.load("tests/data/designs-before-alpha-2/e4_like.yaml").model_dump()
    d["chamber"]["r_t"] = 0.02                       # both thrust and r_t
    with pytest.raises(ValidationError):
        EngineConfig.model_validate(d)
    d = io.load("tests/data/designs-before-alpha-2/e4_like.yaml").model_dump()
    d["operating"]["typo"] = 1.0
    with pytest.raises(ValidationError):
        EngineConfig.model_validate(d)


def test_sizing_bookkeeping_matches_cea():
    cfg = _cfg()
    r = analyze(cfg)
    o = cfg.operating
    p = cea.performance(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, p_amb_pa=o.p_amb, fuel_T=o.fuel_T)
    cstar = o.eta_cstar * p.cstar
    assert r.isp_sl == pytest.approx(cstar * p.cf_amb / G0, rel=1e-12)
    assert r.thrust == pytest.approx(5000.0, rel=1e-12)
    assert math.pi * r.contour.r_t ** 2 * o.pc == pytest.approx(r.mdot * cstar, rel=1e-12)
    assert r.contour.l_star() == pytest.approx(cfg.chamber.l_star, rel=1e-6)
    # r_t route reproduces the thrust route
    r2 = analyze(_cfg(thrust=None, r_t=r.contour.r_t))
    assert r2.thrust == pytest.approx(5000.0, rel=1e-9)


def test_cli_run_writes_folder(tmp_path):
    from bsep_sim import cli
    p = tmp_path / "c.json"
    p.write_text(_cfg().model_dump_json(), encoding="utf-8")
    assert cli.main(["run", str(p), "-o", str(tmp_path / "run"), "--no-regen"]) == 0
    s = json.loads((tmp_path / "run" / "summary.json").read_text(encoding="utf-8"))
    assert s["thrust_sl"] == pytest.approx(5000.0)
    assert json.loads((tmp_path / "run" / "manifest.json").read_text(encoding="utf-8"))["config"]["name"] == "e4_like"


def test_up_and_back_auto_inlet_and_budget():
    d = io.load("tests/data/designs-before-alpha-2/e4_like.yaml").model_dump()
    d["cooling"][0].update(layout="up_and_back", direction="co", p_in=None, n_stations=30)
    d["feed"] = dict(p_fuel_delivery=81.325e5, p_ox_delivery=96.325e5, dp_inj_over_pc_fuel=0.2,
                     dp_inj_over_pc_ox=0.2, mdot_fuel_max=1.3, mdot_ox_max=7.0)
    r = analyze(EngineConfig.model_validate(d))
    c = r.circuits[0]
    need = 1.2 * d["operating"]["pc"]
    assert abs(c["p_out"] - need) < 1e3                       # jacket outlet meets the injector requirement
    assert len(c["legs"]) == 2 and c["legs"][1].x[0] == pytest.approx(c["legs"][0].x[-1])
    assert c["Q"] == pytest.approx(sum(l.Q_total for l in c["legs"]), rel=1e-12)
    assert r.summary["fuel_p_required"] == pytest.approx(c["p_in"], abs=1e3)
    assert r.summary["ox_p_required"] == pytest.approx(need)
    assert r.summary["fuel_p_margin"] == pytest.approx(81.325e5 - r.summary["fuel_p_required"])


def test_film_block_schema_and_direction():
    import copy
    d = io.load("tests/data/designs-before-alpha-2/e4_like.yaml").model_dump()
    d["cooling"][0]["n_stations"] = 30
    bad = copy.deepcopy(d)
    bad["film"] = dict(fraction=0.1)                  # gas film without injector geometry
    with pytest.raises(ValidationError):
        EngineConfig.model_validate(bad)
    base = analyze(EngineConfig.model_validate(d))
    d["film"] = dict(fraction=0.1, slot_height=0.3e-3, u_c=20.0)
    f = analyze(EngineConfig.model_validate(d))
    assert f.summary["of_core"] == pytest.approx(1.6 / 0.9)
    assert f.summary["isp_sl"] < base.summary["isp_sl"]          # two-stream penalty is a loss
    assert f.summary["T_wg_max"] < base.summary["T_wg_max"]      # film lowers the driving temperature
    assert any(fl.startswith("FILM credit UNVALIDATED") for fl in f.flags)


def test_multi_pass_three_legs_series_flow():
    d = io.load("tests/data/designs-before-alpha-2/e4_like.yaml").model_dump()
    d["cooling"][0].update(layout="multi_pass", passes=3, n_channels=48, n_stations=20, p_in=None)
    d["feed"] = dict(p_fuel_delivery=81e5, p_ox_delivery=96e5, dp_inj_over_pc_fuel=0.2, dp_inj_over_pc_ox=0.2)
    bad = dict(d, cooling=[dict(d["cooling"][0], n_channels=47)])
    with pytest.raises(ValidationError):
        EngineConfig.model_validate(bad)
    r = analyze(EngineConfig.model_validate(d))
    c = r.circuits[0]
    assert len(c["legs"]) == 3 and c["channels"].n == 16 and c["channels"].n_wall == 48
    assert c["Q"] == pytest.approx(sum(leg.Q_total for leg in c["legs"]))
    assert c["p_out"] == pytest.approx(2e6 * 1.2, abs=2e3)        # jacket outlet meets Pc (1 + dP_inj/Pc)
