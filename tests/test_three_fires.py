# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The three-fire check: its limits against the published numbers, its verdicts, and a run on the demo engine."""
from pathlib import Path
from types import SimpleNamespace as N

import pandas as pd
import pytest
import yaml

from bsep_sim.engine.config import EngineConfig
from bsep_sim.structures import cyclic as cy
from bsep_sim.structures import three_fires as tf
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]


def demo(**change):
    d = yaml.safe_load(design_path("demo_3kN_40bar").read_text(encoding="utf-8"))
    d.update(change)
    return EngineConfig.model_validate(d)


def test_rupture_bound_is_the_published_test():
    assert tf.rupture_time(1173.15, 25e6) == pytest.approx(117.4 * 3600)
    assert tf.rupture_time(1000.0, 1e6) == pytest.approx(117.4 * 3600)               # no credit below the tested stress and temperature
    assert tf.rupture_time(1173.15, 50e6) == pytest.approx(117.4 * 3600 / 2 ** 2.3)
    assert tf.rupture_time(1273.15, 25e6) < 0.1 * 117.4 * 3600


def test_fatigue_curve_passes_through_the_nasa_tests():
    assert tf.cycles_nasa(0.0853) == pytest.approx(61, rel=1e-6)                     # TN D-7532 table IV, 300 K
    assert tf.cycles_nasa(0.12) < 61 < tf.cycles_nasa(0.03)


def test_what_the_check_does_not_cover_is_named():
    assert tf.why_not(demo()) is None
    assert "no cooling" in tf.why_not(demo(cooling=None))
    assert "no structures" in tf.why_not(demo(structures=None))
    assert "GRCop84_wrought" in tf.why_not(demo(liner="GRCop84_wrought"))
    with pytest.raises(ValueError, match="NOT CHECKED"):
        tf.run(demo(structures=None))


def test_cases_change_the_heat_load_only():
    c = demo()
    a, b = tf.case_config(c, "asis"), tf.case_config(c, "JPLhigh+PDMS")
    assert a.gas_side == c.gas_side and a.deposit == c.deposit and a.cooling == b.cooling
    assert b.gas_side.ratio_table.endswith("jpl_matched_highest_2026-12-16.csv") and b.deposit.thickness == 30e-6
    assert a.transient.closeout_thickness == c.structures.closeout_thickness


def _rows(T_peak=1100.0, load=5.0, dEps=0.005, exhaustion=0.1, ok=True, probe="hc"):
    df = pd.DataFrame([dict(probe=probe, cycle=c, ok=ok, Tmax_K=T_peak, dEps_p_eq=dEps, dSigma_eq_MPa=500.0, exhaustion=exhaustion, drift_eq=0.0) for c in (1, 2, 3)])
    runs = {(b, h): (df, dict(fires=[dict(cycle=c, ok=ok) for c in (1, 2, 3)])) for b in tf.BRACKETS for h in tf.HARDENINGS}
    bc = N(t=[0.0, 5.0], pc=[5e6, 5e6], pg=[2e6, 2e6], Fx=[0.0, 0.0])
    st = dict(r=0.0126, geom=dict(w=1e-3, b=1e-3, t=1e-3, h=1.5e-3, clo=1.5e-3), bc=bc)
    info = dict(t=pd.Series([0.0, 5.0]).to_numpy(), hot=pd.Series([T_peak, T_peak]).to_numpy(), T_steady=T_peak, t_steady=5.0, T_peak=T_peak)
    return tf.evaluate(st, runs, dict(hold=load, pess=load), info)[0]


def test_verdicts():
    assert {r["overall_asbuilt"] for r in _rows()} == {"yes"}
    assert _rows(load=0.9)[0]["a_verdict"] == "no" and _rows(load=0.9)[0]["overall_homog"] == "no"
    assert _rows(T_peak=1400.0)[0]["e_verdict_asbuilt"] == "cannot say" and _rows(T_peak=1450.0)[0]["e_verdict_asbuilt"] == "no"
    assert _rows(T_peak=cy.T_SOLIDUS)[0]["e_verdict_homog"] == "no"
    assert _rows(exhaustion=0.6)[0]["d_verdict"] == "cannot say" and _rows(exhaustion=1.2)[0]["d_verdict"] == "no"
    assert _rows(exhaustion=float("nan"))[0]["d_verdict"] != "yes"
    assert _rows(dEps=0.3)[0]["c_verdict"] == "no"
    assert _rows(dEps=0.3, exhaustion=9.0, probe=tf.CORNER)[0]["overall_asbuilt"] == "yes"       # the singular corner is not judged


def test_a_slice_without_a_solution_never_survives():
    r = _rows(ok=False)[0]
    assert not r["solved"] and r["c_verdict"] == r["d_verdict"] == r["overall_asbuilt"] == "cannot say"


@pytest.mark.slow
def test_the_demo_engine_through_the_server(tmp_path, monkeypatch):
    from bsep_sim.server import inputs, tier3
    monkeypatch.setattr(inputs, "RUNS", tmp_path)
    c = demo()
    d = tier3.run_task("three_fires", c, {})
    assert {r["station"] for r in d["rows"]} == {"throat", "hottest"} and {r["overall_asbuilt"] for r in d["rows"]} == {"yes"}
    assert "UNVALIDATED" in d["limits"][0]
    first, later = (next(r for r in tier3.run_task("three_fires_cycles", c, {})["perfire"] if r["fire"] == f and r["probe"] == "hc") for f in (1, 3))
    assert first["dEps_p_eq_pct"] == pytest.approx(2.11, abs=0.1) and later["dEps_p_eq_pct"] == pytest.approx(1.17, abs=0.1)
    assert not tier3.run_task("three_fires_cycles", c, {"case": "JPLmed"})["found"]
