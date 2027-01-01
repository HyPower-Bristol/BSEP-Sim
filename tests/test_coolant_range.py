# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The coolant side reads NOT CHECKED below the Reynolds number range of its correlation (docs/models/regen-cooling.md)."""
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.engine import analysis, hardware
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.config import EngineConfig

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5


def config(name="demo_3kN_40bar", **cooling):
    d = yaml.safe_load(next(p for p in (ROOT / f"tests/data/designs-before-alpha-2/{name}.yaml", ROOT / f"configs/{name}.yaml") if p.is_file()).read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector=None, orifice_injector=None)
    d["cooling"][0].update(n_stations=40, **cooling)
    return d


def run(d):
    return analysis.analyze(EngineConfig.model_validate(d))


@pytest.fixture(scope="module")
def demo():
    return run(config())


@pytest.fixture(scope="module")
def methane():
    return run(config("example_2kN_30bar_lox_methane"))


def test_reynolds_number_by_hand(demo):
    c = demo.circuits[0]
    a, ch = c["legs"][0].arrays(), c["channels"]
    i = int(np.argmin(a["Re"]))
    x = float(a["x"][i])
    w, h, *_ = ch.section(x, float(demo.contour.radius(x)))
    mu = c["cool"].state_Tp(float(a["T_b"][i]), float(a["p"][i])).mu
    re = c["mdot"] / ch.n / ch.branches(x) / (w * h) * (2 * w * h / (w + h)) / mu          # rectangular channel, 4 A / wetted perimeter
    assert demo.summary["coolant_Re_min"] == pytest.approx(re, rel=1e-3) and demo.summary["coolant_Re_min_x_mm"] == pytest.approx(x * 1e3)
    assert demo.summary["coolant_not_checked_stations"] == (a["Re"] < 1e4).sum() > 0


def test_flag_and_a_turbulent_jacket_has_none(demo, methane):
    f = [x for x in demo.flags if x.startswith("COOLANT SIDE")]
    assert len(f) == 1 and "NOT CHECKED" in f[0] and f"{demo.summary['coolant_Re_min']:.0f}" in f[0] and "laminar" not in f[0]
    assert methane.summary["coolant_Re_min"] > 1e4 and methane.summary["coolant_not_checked_stations"] == 0
    assert not any("COOLANT SIDE" in x for x in methane.flags)


def test_laminar_inlet():
    """IPA at 281 K in wide, slow channels: the flow at the inlet is laminar."""
    d = config(T_in=281.0)
    for k in ("width", "height"):
        d["cooling"][0][k] = {s: v * 1.35 for s, v in d["cooling"][0][k].items()}
    d["cooling"][0].update(n_channels=int(d["cooling"][0]["n_channels"]), flow_fraction=0.45)
    d["feed"] = None
    d["cooling"][0]["p_in"] = 80 * BAR
    r = run(d)
    assert r.summary["coolant_Re_min"] < 2300
    f = next(x for x in r.flags if x.startswith("COOLANT SIDE"))
    assert "NOT CHECKED" in f and "laminar" in f


def test_the_oxygen_correlation_has_its_own_range():
    import pandas as pd
    d = pd.read_csv(ROOT / "data/validation/sc_oxygen_spencer_residuals.csv", comment="#")
    assert analysis.RE_RANGE["spencer_rousar"] == d.Re.min() and analysis.RE_RANGE["dittus_boelter"] == 1e4
    from bsep_sim.heat import transient
    assert transient.RE_TURB == analysis.RE_RANGE["dittus_boelter"]


@pytest.fixture(scope="module")
def hw():
    return hardware.freeze(EngineConfig.model_validate(config()))


def test_a_fire_does_not_pass_on_it(hw, capsys):
    p = od.predict_fire(hw, od.FireSetting(pc=40 * BAR, of=1.2), fast=True, suggest_backpressure=False)
    row = next(c for c in p.checks if c.name == od.COOLANT_RE)
    assert row.status == "n/a" and row.value < row.limit == 1e4 and "stations" in row.note
    assert p.status == "not checked"                                                        # the supply losses of this engine are blank
    only = [c for c in p.checks if c.name != od.CHUG and c.status != "not checked"]          # with those and chugging out of the way it still is no pass
    assert od.verdict(only) == "unvalidated" and od.verdict([c for c in only if c.name != od.COOLANT_RE]) in ("ok", "caution")
    od._print_prediction(p)
    assert "NOT CHECKED coolant side" in capsys.readouterr().out


def test_the_envelope_does_not_allow_it(hw):
    g = od.envelope_grid(hw, [38 * BAR, 40 * BAR], [1.1, 1.2], {}, workers=1, cache=False)
    f = {k: v.copy() for k, v in g.fields.items()}
    f["chug_state"][:], f["chf_margin_min"][:], f["T_wg_max"][:] = 0, np.inf, 900.0
    m = od.envelope_map(od.EnvelopeGrid(g.hw_name, g.fingerprint, g.pc, g.of, g.base, f, g.ok, g.reason), hw, n_pc=3, n_of=3)
    assert (m.status == "unvalidated").all() and (m.limiting == od.COOLANT_OPEN).all() and not m.allowed.any()
    f["coolant_re_min"][:] = 2e4
    assert od.envelope_map(od.EnvelopeGrid(g.hw_name, g.fingerprint, g.pc, g.of, g.base, f, g.ok, g.reason), hw, n_pc=3, n_of=3).allowed.all()


def _study(name, **kw):
    from bsep_sim.optimise import Study, StudySpec
    d = config(name)
    spec = dict(name="t", base=d, variables=[dict(path="operating.of", low=d["operating"]["of"] * 0.98, high=d["operating"]["of"] * 1.02)],
                objectives=[dict(metric="isp_ideal_s", sense="max")], method=dict(name="grid", levels=2), ipa_table=True, verify=None, **kw)
    return Study(StudySpec.model_validate(spec), workers=1).run()


def test_a_study_counts_it_apart():
    wall = dict(constraints=[dict(metric="T_wg_max_K", op="<=", limit=3000.0)])
    r = _study("demo_3kN_40bar", **wall)
    assert r.info["n_ok"] == 0 and r.info["n_not_checked"] == r.info["n_designs"] >= 2 and r.info["n_infeasible"] == 0
    assert set(r.designs["status"]) == {"not checked"} and "Reynolds" in r.best["reason"] and "NOT CHECKED" in r.summary()
    m = _study("example_2kN_30bar_lox_methane", **wall)
    assert m.info["n_ok"] == m.info["n_designs"] and m.info["n_not_checked"] == 0
    p = _study("demo_3kN_40bar")                                                            # nothing of the cooling is asked for
    assert p.info["n_ok"] == p.info["n_designs"]


def test_server_payloads():
    from bsep_sim.server import compute, tier3

    class Ctx:
        def __getattr__(self, k):
            return lambda *a, **kw: False
    c = EngineConfig.model_validate(config())
    s = compute.tier2(c, dict(hand_checks=False))["summary"]
    assert s["coolant_Re_min"] < 1e4 and s["coolant_not_checked_stations"] > 0
    d = tier3.TASKS["st_opmap"](c, dict(pc_bar=[40.0], of=[1.2]), Ctx())
    assert d["points"][0]["coolant_not_checked"] and "NOT CHECKED" in d["coolant_note"]
