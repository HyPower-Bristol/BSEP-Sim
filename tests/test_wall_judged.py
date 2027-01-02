# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The hot wall over wide ribs against its limit (heat.wall_section.judge, docs/models/heat-wall-section.md): no design passes on the 1-D wall alone."""
import copy
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import wall_section as ws
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def design(n_channels=24, pc=40e5, of=1.2, **cooling):
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(transient=None, losses=None, injector=None)
    d["operating"].update(pc=pc, of=of)
    d["cooling"][0].update(n_channels=n_channels, n_stations=60, **cooling)
    d["feed"].update(p_fuel_delivery=1.2e7, p_ox_delivery=1.2e7)
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def wide():
    """The demo engine with 16 channels at 30 bar and O/F 1.2: 1123 K in the run, 1272 K in the section, limit 1255 K."""
    c = design(16, 30e5, 1.2)
    return c, analysis.analyze(c)


@pytest.fixture(scope="module")
def demo():
    c = design()
    return c, analysis.analyze(c)


def test_the_gap_at_the_injector_end_by_hand():
    """Demo engine at the injector end, rounded inputs, every resistance written out per metre of channel. Channel strip 0.87 mm, rib strip 2.72 mm wide."""
    q, h, Tb, k, kc = 4.42e6, 22700.0, 404.0, 19.6, 18.2
    ring = 30.88 / 31.68                                                                  # hot face to channel floor
    Qa, Qb = q * ring * 0.87e-3, q * ring * 2.72e-3                                       # 3748 and 11719 W/m
    Ga = 1 / (0.8e-3 / (k * 0.87e-3) + 1 / (h * 0.87e-3))                                 # 10.25 W/(m K)
    side = 1 / h + 2.72e-3 / (3 * kc)                                                     # 4.41e-5 film and 4.98e-5 across the half rib
    g0, th = math.sqrt(kc * 2.72e-3 / side), math.tanh(2.0e-3 / math.sqrt(kc * 2.72e-3 * side))
    lid = math.sqrt(h * kc * 1.5e-3) * math.tanh(0.87e-3 * math.sqrt(h / (kc * 1.5e-3)))
    Gb = 1 / (0.8e-3 / (k * 2.72e-3) + 1 / (g0 * (lid + g0 * th) / (g0 + lid * th)))      # 16.4
    Gs = k * 0.8e-3 / (3.59e-3 / 3)                                                       # 13.1
    det = (Ga + Gs) * (Gb + Gs) - Gs ** 2
    rib, chan = ((Ga + Gs) * Qb + Gs * Qa) / det, ((Gb + Gs) * Qa + Gs * Qb) / det
    over = Gs * (rib - chan)
    top = Tb + rib + over * 2.72e-3 / (6 * k * 0.8e-3) + (Qb - over) * 2.72e-3 / (6 * kc * 2.8e-3)
    assert (Ga, Gb, Gs) == pytest.approx((10.25, 16.43, 13.10), abs=0.01) and Tb + rib == pytest.approx(1027.0, abs=1.0) and top == pytest.approx(1161.0, abs=1.0)
    got = ws.strip_gap(1.74e-3, 5.44e-3, 0.8e-3, 2.0e-3, 1.5e-3, 30.88e-3, h, Tb, 899.0, 720.0, q, k, kc)
    assert got == pytest.approx(top - 899.0, abs=1e-9)
    assert h * 2.72e-3 / kc > 3.0                                                         # a thin fin needs this well below 1


def test_the_estimate_is_never_below_the_solved_gap_where_it_decides():
    import check_wide_ribs as cw
    rows = cw.random_sections(60, seed=7)                                                 # other sections than the 400 of the tool
    big = [r for r in rows if r["gap"] > ws.ONE_D_LOW]
    assert len(big) > 15 and all(r["estimate"] > r["gap"] for r in big)


def test_the_held_table_is_the_one_the_page_quotes():
    import csv
    with open(ROOT / "data/verification/wide_rib_gap.csv", encoding="utf-8") as f:
        rows = [{k: v if k == "case" or not v else float(v) for k, v in r.items()} for r in csv.DictReader(f)]
    big = [r["estimate"] / r["gap"] for r in rows if r["gap"] > ws.ONE_D_LOW]
    assert len(rows) == 577 and len(big) == 267 and min(big) > 1.3 and max(r["gap"] for r in rows) == pytest.approx(414, abs=1)


def test_the_16_channel_engine_does_not_pass(wide):
    c, r = wide
    s = r.summary
    assert s["T_wg_max"] == pytest.approx(1123, abs=3) and s["T_wg_max"] < 1255 - 125      # far under the limit for the run, so the fixed 80 K saw nothing
    assert s["wall_judged_ok"] == 0.0 and s["wall_judged_T_max"] == pytest.approx(1272, abs=3) and s["wall_judged_limit"] == 1255.0
    j = r.wall_judged
    assert j.state == "above in the section" and j.due == j.solved == 60 and not j.coarse and "above the limit" in j.text()
    assert any(f.startswith("HOT WALL:") and "2-D wall section" in f for f in r.flags) and ws.ONE_D_FLAG not in r.flags
    assert ws.judge(r, 1533.0).state == "clear" and ws.judge(r, 1100.0).state == "above"


def test_the_app_the_datasheet_and_the_report_do_not_pass_it(wide):
    from types import SimpleNamespace
    from bsep_sim.report import datasheet, document
    from bsep_sim.server import compute
    c, r = wide
    t2 = compute.tier2(c, dict(hand_checks=False))
    row = next(v for v in t2["limits"] if v["name"] == "T_wg_max")
    assert not row["ok"] and row["run"] < row["max"] < row["value"] and row["judged"]["state"] == "above in the section" and len(row["judged"]["x_solved_mm"]) == row["judged"]["due"] == 60
    assert t2["summary"]["wall_judged_T_max"] == row["value"] == pytest.approx(r.summary["wall_judged_T_max"], abs=1.0)
    assert next(v for v in t2["limits"] if v["name"] == "T_wg_melt")["ok"]
    bare = c.model_copy(update=dict(deposit=None))
    sheet = {v.quantity: v for v in datasheet.build(c, res=r, bare=analysis.analyze(bare)).rows}
    assert all(v.check.startswith("OUTSIDE") for q, v in sheet.items() if q.startswith("Peak hot-wall T"))
    d = SimpleNamespace(res=r, cfg=c, injector=None, registry=None, stress=None, band=None, run=None)
    assert next(v for v in document.checks(d) if v[0] == "Hot-wall temperature")[3] == "FAIL"


def test_a_study_and_the_maps_do_not_pass_it():
    from bsep_sim.optimise import Study, StudySpec
    from bsep_sim.server import cae_studies
    c = design(16, 30e5, 1.2)
    base = c.model_dump(mode="json")
    base["structures"] = dict(base["structures"])
    spec = dict(name="t", base=base, variables=[dict(path="operating.of", low=1.2, high=1.21)], objectives=[dict(metric="isp_ideal_s", sense="max")],
                constraints=[dict(metric="T_wg_max_K", op="<=", limit=1255.0)], method=dict(name="grid", levels=2), verify=None)
    r = Study(StudySpec.model_validate(spec), workers=1).run()
    assert r.info["n_ok"] == 0 and r.info["n_infeasible"] == r.info["n_designs"] and "2-D hot wall" in r.designs["reason"].iloc[0]

    class Ctx:
        def __getattr__(self, n):
            return lambda *a, **k: None
    m = cae_studies.st_opmap(c, dict(pc_bar=[30], of=[1.2]), Ctx())
    p = m["points"][0]
    assert p["T_wg_max_K"] < 1255 < p["wall_T_K"] and p["wall_ok"] is False and "in the section only" in m["wall_1d_note"]
    row = cae_studies.st_materials(c, dict(liners=["IN718"]), Ctx())["rows"][0]
    assert row["feasible"] is False and row["wall_margin_K"] < 0
    x = cae_studies.st_range(c, dict(paths=["operating.of"], values=[1.0, 1.2], stage="cooling"), Ctx())["rows"]
    assert [v["wall"] for v in x] == [None, "limit"]


def test_a_study_never_reuses_a_wall_that_was_judged_against_another_limit():
    from bsep_sim.optimise import StudySpec
    from bsep_sim.optimise.evaluate import Problem
    base = design(16, 30e5, 1.2).model_dump(mode="json")

    def key(limit):
        s = dict(name="t", base=base, variables=[dict(path="operating.of", low=1.2, high=1.21)], objectives=[dict(metric="isp_ideal_s", sense="max")],
                 constraints=[dict(metric="T_wg_max_K", op="<=", limit=limit)], verify=None)
        return Problem(StudySpec.model_validate(s)).key({"operating.of": 1.2})
    assert key(1255.0) != key(1300.0) and key(1255.0) == key(1255.0)


def test_a_fire_and_the_envelope_do_not_pass_it():
    from bsep_sim.engine import offdesign as od
    from bsep_sim.engine.hardware import Hardware
    raw = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.hardware.yaml").read_text(encoding="utf-8"))
    hw = Hardware.model_validate(raw)
    lim = hw.limits.model_copy(update=dict(T_wg_caution=None, T_wg_limit=1175.0))
    h = hw.model_copy(update=dict(limits=lim))
    p = od.predict_fire(h, od.FireSetting(pc=40e5, of=1.2), fast=True, suggest_backpressure=False)
    ck = next(v for v in p.checks if v.name == "hot wall temperature")
    assert p.quantities["T_wg_max"] < 1175.0 < ck.value and ck.status == "fail" and "2-D wall section" in ck.note
    off = h.model_copy(update=dict(limits=lim.model_copy(update=dict(wall_2d_offset=5.0))))          # an own offset that is too small does not hide it
    assert next(v for v in od.limit_checks(off, p.quantities) if v.name == "hot wall temperature").status == "fail"
    q = dict(p.quantities, T_wall_known=1150.0, wall_open=1.0, T_wg_max=1150.0)
    assert next(v for v in od.limit_checks(h, q) if v.name == "hot wall temperature").status == "not checked"
    n = len(od.NODE_KEYS)
    f = {k: np.full((2, 2), np.nan) for k in od.NODE_KEYS}
    f.update({k: np.ones((2, 2)) for k in ("mdot_fuel", "mdot_ox", "thrust", "burn_available")}, pe_over_psep=np.full((2, 2), 2.0), chug_state=np.zeros((2, 2)), chf_margin_min=np.full((2, 2), np.inf),
             tsat_margin_min=np.full((2, 2), np.inf), T_wc_max=np.full((2, 2), 700.0), T_out=np.full((2, 2), 400.0), coolant_re_min=np.full((2, 2), 2e4), coolant_re_limit=np.full((2, 2), 1e4))
    f.update(T_wg_max=np.full((2, 2), 1000.0), T_wall_known=np.array([[1000.0, 1000.0], [1000.0, 1200.0]]), T_wall_judged=np.array([[1100.0, 1100.0], [1100.0, 1200.0]]),
             wall_open=np.array([[0.0, 1.0], [0.0, 0.0]]))
    g = od.EnvelopeGrid("x", h.fingerprint(), np.array([30e5, 40e5]), np.array([1.0, 1.2]), {}, f, np.ones((2, 2), bool), np.full((2, 2), "", dtype=object))
    m = od.envelope_map(g, h, n_pc=2, n_of=2)
    assert n == len(f) and m.status[1, 1] == "fail" and m.status[0, 1] == "unvalidated" and m.status[0, 0] == "ok"


def test_the_demo_is_clear_and_the_section_decides_when_the_limit_comes_close(demo):
    _, r = demo
    j = r.wall_judged
    assert j.state == "clear" and j.solved == j.due > 0 and j.reach == pytest.approx(j.T_run + ws.ONE_D_LOW, abs=0.1) and 1185 < j.T_section < 1195
    far = ws.judge(r, 1500.0)                                                             # even far from the limit the section is solved where the estimate is highest
    assert (far.state, far.due, far.solved, far.coarse) == ("clear", 0, 1, False) and 1185 < far.T_section < 1195 and "100 K under the limit" in far.text()
    near, over = ws.judge(r, 1205.0), ws.judge(r, 1180.0)
    assert near.state == "clear" and near.solved > 0 and 1185 < near.T_section < 1195 and near.T_wall == near.T_section
    assert over.state == "above in the section" and over.T_run < 1180 < over.T_wall and over.due > near.due


@pytest.fixture(scope="module")
def hot():
    """The demo engine at O/F 1.4: 1298 K in the run, 1327 K in the section, limit 1255 K."""
    c = design(of=1.4)
    return c, analysis.analyze(c, judge_wall=False)


def test_a_run_over_the_limit_shows_the_hotter_section(hot):
    r = hot[1]
    j = ws.judge(r, 1255.0)
    assert j.state == "above" and not j.ok and not j.open and not j.coarse and 1 <= j.solved <= 2 and j.due == 0
    assert j.T_run == r.summary["T_wg_max"] == pytest.approx(1298, abs=3) and j.T_wall == j.T_section == pytest.approx(1327, abs=3) and j.x_wall_mm == j.x_section_mm
    assert "The value shown is the one of the section" in j.text() and f"{j.T_run:.0f} K" in j.text() and f"{j.T_wall:.0f} K" in j.text()
    leg = r.circuits[0]["legs"][0]
    st = ws._march(r, r.circuits[0], leg, ws.closeout_of(r.config))
    full = max(ws.solved(r, r.circuits[0], 0, float(x), st, ws.closeout_of(r.config))["T_max"] for x in st["x"])
    assert full == pytest.approx(j.T_section, abs=1.0)


def test_every_place_shows_the_hotter_value_of_a_run_over_the_limit(hot):
    from types import SimpleNamespace
    from bsep_sim.engine import offdesign as od
    from bsep_sim.report import datasheet, document
    from bsep_sim.server import cae_studies, compute
    c, r = hot
    j = ws.judge(r, 1255.0)
    t2 = compute.tier2(c, dict(hand_checks=False))
    row = next(v for v in t2["limits"] if v["name"] == "T_wg_max")
    T = t2["summary"]["wall_judged_T_max"]
    assert T == row["value"] == pytest.approx(j.T_wall, abs=1.0) and row["run"] == t2["summary"]["T_wg_max"] < T and not row["ok"] and row["note"] == row["judged"]["note"]
    got = cae_studies._judge(r, c, 1255.0)
    assert got["wall_T_K"] == j.T_wall and got["wall_ok"] is False and not got["wall_only_2d"]
    note = cae_studies._wall_note([dict(got, T_wg_max_K=j.T_run)], c)
    assert "1 of 1 rows" in note and "in the section only" not in note
    line = next(v for v in datasheet.build(c, r).rows if v.quantity.startswith("Peak hot-wall T, WITH"))
    assert float(line.value.split()[0]) == pytest.approx(j.T_wall, abs=0.6) and line.check.startswith(f"OUTSIDE by {j.T_wall - 1255:.3g} K in the 2-D section")
    chk = next(v for v in document.checks(SimpleNamespace(res=r, cfg=c, injector=None, registry=None, stress=None, band=None, run=None)) if v[0] == "Hot-wall temperature")
    assert chk[3] == "FAIL" and f"2-D section {document.num(j.T_wall)} K" in chk[1]
    p = od.predict_fire(od.load_hardware(ROOT / "configs/demo_3kN_40bar.yaml"), od.FireSetting(pc=40e5, of=1.4), fast=True, suggest_backpressure=False)
    ck = next(v for v in p.checks if v.name == "hot wall temperature")
    assert ck.status == "fail" and ck.value == p.quantities["T_wall_known"] > p.quantities["T_wg_max"] + 10 and p.quantities["T_wall_judged"] >= ck.value


def test_a_section_cooler_than_a_run_over_the_limit_keeps_the_run(hot, monkeypatch):
    r = copy.copy(hot[1])
    r._wall_solved = {}
    real = ws.station
    monkeypatch.setattr(ws, "station", lambda *a, **k: (lambda v: dict(v, T_max=v["T_max"] - 60.0))(real(*a, **k)))
    j = ws.judge(r, 1255.0)
    assert j.state == "above" and j.T_section < j.T_run == j.T_wall and "The value shown is the one of the run, the hotter of the two" in j.text()
    low = ws.judge(r, 1290.0)                                                             # the section is under the limit, which does not clear the wall
    assert low.T_section < 1290.0 < low.T_run and not low.ok


def test_a_run_over_the_limit_without_a_section_keeps_the_run_and_says_so(hot, monkeypatch):
    from types import SimpleNamespace
    from bsep_sim.report import datasheet, document
    r = copy.copy(hot[1])
    r._wall_solved = {}
    monkeypatch.setattr(ws, "station", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no steady temperature")))
    j = ws.judge(r, 1255.0)
    assert (j.state, j.solved, j.T_section, j.T_wall, j.open, j.ok) == ("above", 0, None, j.T_run, False, False)
    assert "Not checked in 2-D" in j.text() and "no steady temperature" in j.text() and j.text().endswith("The value shown is the one of the run")
    c = design(of=1.4, corner_fillet=1e-4)
    r = analysis.analyze(c)
    j = r.wall_judged
    assert j.state == "above" and j.T_wall == j.T_run and "fillets" in j.text()
    line = next(v for v in datasheet.build(c, r).rows if v.quantity.startswith("Peak hot-wall T, WITH"))
    assert line.check.startswith("OUTSIDE") and "not checked in 2-D" in line.source
    chk = next(v for v in document.checks(SimpleNamespace(res=r, cfg=c, injector=None, registry=None, stress=None, band=None, run=None)) if v[0] == "Hot-wall temperature")
    assert chk[3] == "FAIL" and "NOT CHECKED in 2-D" in chk[1]


def test_a_study_holds_a_run_over_the_limit_to_the_hotter_value(hot):
    from bsep_sim.optimise import StudySpec
    from bsep_sim.optimise.evaluate import Problem
    c, r = hot
    p = Problem(StudySpec.model_validate(dict(name="t", base=c.model_dump(mode="json"), variables=[dict(path="operating.of", low=1.39, high=1.4)], verify=None,
                                              objectives=[dict(metric="isp_ideal_s", sense="max")], constraints=[dict(metric="T_wg_max_K", op="<=", limit=1255.0)])))
    sc = p.score(p.evaluate(dict(p.start(), **{"operating.of": 1.4})))
    assert sc["status"] == "infeasible" and sc["violation"] == pytest.approx((ws.judge(r, 1255.0).T_wall - 1255) / 1255, abs=2e-3) and "the 2-D hot wall" in sc["reason"] and "the run alone gives" in sc["reason"]


def narrow_spot():
    """16 channels at 22 bar whose width falls from 2.2 to 0.9 mm and back over 2 mm: 1281 K at x = -10 mm, and cooler on both sides."""
    d = design(16, 22e5, 1.2).model_dump()
    w, n, rt = 2.2e-3, 0.9e-3, 18e-3
    d["cooling"][0].update(n_stations=120, width=dict(chamber=w, throat=w, exit=w, points=[[-12, w], [-11e-3 / rt, w], [-10e-3 / rt, n], [-9e-3 / rt, w], [8, w]]))
    d["feed"].update(p_fuel_delivery=1.5e7, p_ox_delivery=1.5e7)
    return EngineConfig.model_validate(d)


def test_a_hot_spot_between_the_samples_is_not_skipped():
    """A study solves 41 of the 120 stations that come too close first, and the hottest is not one of them. It passed this wall."""
    r = analysis.analyze(narrow_spot(), judge_wall=False)
    few, all_ = ws.judge(r, 1270.0, n=40), ws.judge(r, 1270.0)
    early = ws.judge(r, 1200.0, n=12)
    assert early.state == "above in the section" and early.coarse and early.solved < early.due and "ESTIMATE" in early.text()
    assert few.state == all_.state and not few.coarse and few.solved == 120 and few.T_section == all_.T_section          # none of the 41 is above the limit, so the others are solved as well
    assert all_.state == "above in the section" and all_.solved == all_.due == 120 and all_.T_section == pytest.approx(1281, abs=3) and -11 < all_.x_section_mm < -9


def test_a_study_does_not_call_a_wall_with_a_narrow_hot_spot_ok():
    from bsep_sim.optimise import StudySpec
    from bsep_sim.optimise.evaluate import Problem
    p = Problem(StudySpec.model_validate(dict(name="t", base=narrow_spot().model_dump(mode="json"), variables=[dict(path="operating.of", low=1.2, high=1.21)], verify=None,
                                              objectives=[dict(metric="isp_ideal_s", sense="max")], constraints=[dict(metric="T_wg_max_K", op="<=", limit=1270.0)])))
    sc = p.score(p.evaluate(p.start()))
    assert sc["status"] == "infeasible" and "2-D hot wall 1281 K is above the limit 1270 K" in sc["reason"]


def test_a_wall_the_estimate_reads_too_low_is_not_cleared_by_it():
    """Channels of 4.0 mm, ribs of 0.8 mm and a liner of 0.3 mm at 15 bar: the middle of the channel is hottest, which the estimate does not know."""
    k = lambda v: dict(chamber=v, throat=v, exit=v)          # noqa: E731
    c = design(29, 15e5, 1.45, wall=k(0.3e-3), width=k(4.0e-3), height=k(2.0e-3))
    r = analysis.analyze(c, judge_wall=False)
    j = ws.judge(r, 1318.0)
    assert j.reach < 1318.0 < j.T_section and j.state == "above in the section" and j.T_run < 1240
    leg = r.circuits[0]["legs"][0]
    s = ws.solved(r, r.circuits[0], 0, j.x_section_mm * 1e-3, ws._march(r, r.circuits[0], leg, 1.5e-3), 1.5e-3)
    assert s["T_channel"] == pytest.approx(s["T_max"], abs=0.1) and ws.ESTIMATE_ERROR > 58.0


def test_a_layout_the_section_cannot_solve_reads_check():
    from bsep_sim.server import compute
    c = design(16, 30e5, 1.2, corner_fillet=1e-4)
    row = next(v for v in compute.tier2(c, dict(hand_checks=False))["limits"] if v["name"] == "T_wg_max")
    assert row["ok"] and row["close"] and row["max"] - row["value"] > ws.ONE_D_LOW and "Not checked in 2-D" in row["note"] and "fillets" in row["note"]


def test_a_section_without_a_steady_temperature_reads_check(demo, monkeypatch):
    r = copy.copy(demo[1])
    monkeypatch.setattr(ws, "station", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no steady temperature")))
    r._wall_solved = {}
    j = ws.judge(r, 1205.0)
    assert j.state == "check" and j.open and j.ok and "no steady temperature" in j.text()


def test_the_hottest_wetted_point_takes_up_to_a_seventh_more_heat_than_the_run():
    """On sections made to differ, the corner of the channel is up to 14 % further above the coolant than the run says. The critical heat flux counts it."""
    import check_wide_ribs as cw
    rng, ratio = np.random.default_rng(3), []
    while len(ratio) < 60:
        w, b, t, h = (float(rng.uniform(*v)) * 1e-3 for v in ((0.8, 3), (0.8, 6), (0.5, 2), (1, 5)))
        r, h_c, h_g = float(rng.uniform(15, 60)) * 1e-3, float(rng.uniform(5e3, 5e4)), float(rng.uniform(1.5e3, 8e3))
        clo = float(rng.choice([0.0, 1.5e-3, 3e-3]))
        T, Tc = cw.march_wall(w, b, t, h, r, h_c, 350.0, h_g, 2800.0, cw.in718)
        if 700 < T < 1400:
            ratio.append((ws.solve(lambda T: h_g * (2800.0 - T), cw.in718, h_c, 350.0, w, w + b, t, h, clo, r, T)["T_wet"] - 350.0) / (Tc - 350.0))
    assert 1.05 < max(ratio) < 1.2 and min(ratio) < 1.0


def test_the_critical_heat_flux_counts_the_hotter_corner(monkeypatch):
    c = design(16, 30e5, 1.0)
    base = analysis.analyze(c.model_copy(update=dict(structures=None)), judge_wall=False).summary["chf_margin_min"]
    monkeypatch.setattr(ws, "wet_flux_ratio", lambda res, circ, i, leg, js, closeout=None: {j: 1.1 for j in js})
    assert analysis.analyze(c.model_copy(update=dict(structures=None)), judge_wall=False).summary["chf_margin_min"] == pytest.approx(base / 1.1, rel=1e-9)
    monkeypatch.setattr(ws, "wet_flux_ratio", lambda *a, **k: None)
    r = analysis.analyze(c.model_copy(update=dict(structures=None)), judge_wall=False)
    assert any("NOT CHECKED for a hotter corner" in f for f in r.flags)


@pytest.mark.parametrize("name", ["demo_3kN_40bar", "example_2kN_30bar_lox_methane", "example_2kN_30bar_n2o_ipa"])
def test_the_wetted_wall_of_the_public_designs_is_not_above_the_run(name):
    from bsep_sim.engine import io
    c = io.load(design_path(name))
    r = analysis.analyze(c.model_copy(update=dict(losses=None, structures=None, transient=None, injector=None)), judge_wall=False)
    circ = r.circuits[0]
    a = circ["legs"][0].arrays()
    o = np.argsort(a["x"])
    st = {k: np.asarray(a[k], float)[o] for k in ("x", "T_wg", "T_wc", "h_c", "T_b", "q", "psi_floor")}
    for x in st["x"][::10]:
        s = ws.station(r, circ, float(x), st, ws.closeout_of(c))
        Tb, Tc = np.interp(x, st["x"], st["T_b"]), np.interp(x, st["x"], st["T_wc"])
        assert (s["T_wet"] - Tb) / (Tc - Tb) < 1.005


def test_strength_and_coating_read_the_hotter_face(demo):
    """The structures screen, the survival checks and the coating use the hottest metal of the section, station by station."""
    from bsep_sim.structures import station as stn, survival as sv
    c, r = demo
    rows = {round(v.x, 9): v for v in r.structures}
    leg = r.circuits[0]["legs"][0].arrays()
    up = np.array([rows[round(float(x), 9)].T_wg - T for x, T in zip(leg["x"], leg["T_wg"])])
    assert up.min() >= 0.0 and up.max() == pytest.approx(149, abs=4) and up[int(np.argmax(leg["T_wg"]))] == pytest.approx(28, abs=1.5)
    assert r.summary["structures_T_hot_max"] == pytest.approx(1191, abs=2)
    assert [s.Twg for s in sv.sections(r)] == pytest.approx([rows[round(float(x), 9)].T_wg for x in leg["x"]])
    s = c.structures
    run = stn.assess_stations(r.circuits[0]["legs"][0], r.circuits[0]["channels"], r.contour, analysis.gas_static_pressure(r), T_start=s.T_start, t_closeout=s.closeout_thickness,
                              tensile_condition=s.tensile_condition, modulus_condition=s.modulus_condition, expansion_condition=s.expansion_condition, skip_life_without_ra=True)
    assert all(a.sf_yield <= b.sf_yield + 1e-12 for a, b in zip(r.structures, run)) and min(v.sf_yield for v in run) > r.summary["min_sf_yield"]
    d = c.model_dump()
    d.update(structures=None, coating=dict(thickness=5e-5, conductivity=1.0, bond_thickness=2e-5, bond_conductivity=15.0, bond_T_limit=1200.0))
    k = analysis.analyze(EngineConfig.model_validate(d))
    p = k.coating_profile
    st = analysis.stations(k)
    assert (p["T_metal"] >= st["T_wg"] - 1e-9).all() and k.summary["tbc_T_bond_max"] > k.summary["T_wg_max"] + 10.0


def test_a_starved_channel_shows_the_wall_with_sideways_heat(demo):
    from bsep_sim.engine import screens
    _, r = demo
    rows = screens.channel_fault(r, (0.3,), (), 0)
    f = rows[1]["faulty"]
    assert f["T_wall_max"] > f["T_wg_max"] + 10.0 and rows[0]["faulty"]["T_wall_max"] == pytest.approx(1191, abs=3)


def test_boiling_and_wide_ribs_together():
    """With boiling at the channel floor the closeout keeps its cold coefficient in the estimate and in the section, and the wall is still judged."""
    c = design(24, 25e5, 1.0, correlation="liu_winterton")
    r = analysis.analyze(c)
    circ = r.circuits[0]
    st = ws._march(r, circ, circ["legs"][0], 1.5e-3)
    assert st["boil"].max() > 1.05 and "wall_judged_T_max" in r.summary
    j = int(np.argmax(st["boil"]))
    x, R = float(st["x"][j]), float(r.contour.radius(float(st["x"][j])))
    w, h, t, _, b, _, _ = circ["channels"].section(x, R)
    a = (w, b, t, h, 1.5e-3, R, st["h_c"][j], st["T_b"][j], st["T_wg"][j], st["T_wc"][j], st["q"][j], 20.0, 18.0, st["psi_floor"][j])
    assert float(ws.strip_gap(*a, lid=1.0)) < float(ws.strip_gap(*a))                                     # dividing the closeout by the boiling factor made it hotter
    assert st["gap"][j] >= ws.solved(r, circ, 0, x, st, 1.5e-3)["T_max"] - st["T_wg"][j]


def test_a_kept_section_belongs_to_a_circuit_that_is_still_there(monkeypatch):
    """Sections are kept by the id of their circuit. A circuit that is gone would leave its id to the next one, with the wrong temperatures."""
    import gc
    import weakref

    class Circuit(dict):
        pass
    res = type("R", (), {})()
    monkeypatch.setattr(ws, "station", lambda *a, **k: dict.fromkeys(("T", "T_max", "T_channel", "T_rib", "T_mean", "q_mean", "T_wet"), 1.0))
    c = Circuit()
    ref = weakref.ref(c)
    ws.solved(res, c, 0, 0.0, None, None)
    del c
    gc.collect()
    assert ref() is not None


def fire_at(limit, of, **limits):
    from bsep_sim.engine import offdesign as od
    from bsep_sim.engine.hardware import Hardware
    hw = Hardware.model_validate(yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.hardware.yaml").read_text(encoding="utf-8")))
    hw = hw.model_copy(update=dict(limits=hw.limits.model_copy(update=dict(T_wg_caution=None, T_wg_limit=limit, **limits))))
    return od.predict_fire(hw, od.FireSetting(pc=40e5, of=of), fast=True, suggest_backpressure=False)


def test_a_refused_fire_does_not_pull_the_map_and_the_go_rule_down():
    """The run of the refused fire read 1164 K, below the 1191 K of its own wall. A map that went through that value passed the fires beside it."""
    p = fire_at(1150.0, 1.2)
    assert p.quantities["T_wg_max"] > 1150 and p.quantities["T_wall_judged"] >= 1191 and p.thermal["T_wall_judged"] == p.quantities["T_wall_judged"]


def test_a_coolant_side_wall_without_a_section_is_not_ok(monkeypatch):
    row = lambda p: next(v for v in p.checks if v.name == "coolant-side wall temperature")          # noqa: E731
    full = row(fire_at(None, 1.2, T_wc_limit=2000.0, T_wg_ceiling=None))          # also without a limit on the hot wall
    assert full.status == "ok" and full.value > 0
    monkeypatch.setattr(ws, "wet_flux_ratio", lambda *a, **k: None)
    p = fire_at(None, 1.2, T_wc_limit=2000.0, T_wg_ceiling=None)
    assert row(p).status == "not checked" and "no solution" in row(p).note and row(p).value <= full.value
    assert row(fire_at(None, 1.2, T_wc_limit=300.0, T_wg_ceiling=None)).status == "fail"


def test_a_study_holds_the_coolant_side_wall_to_the_section(monkeypatch):
    from bsep_sim.optimise import StudySpec
    from bsep_sim.optimise.evaluate import Problem
    base = design(30, 40e5, 1.2, height=dict(chamber=4e-3, throat=4e-3, exit=4e-3), width=dict(chamber=1e-3, throat=1e-3, exit=1e-3), wall=dict(chamber=1.5e-3, throat=1.5e-3, exit=1.5e-3))

    def study(limit, metric="T_wc_max_K"):
        return Problem(StudySpec.model_validate(dict(name="t", base=base.model_dump(mode="json"), variables=[dict(path="operating.of", low=1.2, high=1.21)], verify=None,
                                                     objectives=[dict(metric="isp_ideal_s", sense="max")], constraints=[dict(metric=metric, op="<=", limit=limit)])))
    p = study(5000.0)
    rec = p.evaluate(p.start())
    run, wall = rec["metrics"]["T_wc_max_K@base"], rec["wall"]["base"]["T_wc_max_K 5000"]["T"]
    assert wall > run + 2
    p = study(0.5 * (run + wall))
    sc = p.score(p.evaluate(p.start()))
    assert sc["status"] == "infeasible" and "2-D coolant-side wall" in sc["reason"]
    monkeypatch.setattr(ws, "wet_flux_ratio", lambda *a, **k: None)
    p = study(5000.0)
    rec = p.evaluate(p.start())
    assert p.score(rec)["status"] == "not checked" and "coolant-side wall NOT CHECKED" in p.score(rec)["reason"] and "T_wc_max_K" in p.unchecked(rec)
    for raw in ("summary:T_wg_max", "summary:T_wc_max", "summary:min_life"):
        with pytest.raises(ValueError, match="leaves out the checks"):
            study(1200.0, raw)


def test_a_plan_with_a_fire_that_is_not_checked_does_not_end_with_0(tmp_path, capsys):
    from bsep_sim import cli
    a = ["plan", str(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.hardware.yaml"), "--pc", "40", "--of", "0.95", "-o", str(tmp_path / "p"), "--workers", "1"]
    assert cli.main([*a, "--strict"]) == 3 and "not checked" in (tmp_path / "p.csv").read_text(encoding="utf-8")


def test_the_page_quotes_how_far_another_station_is_hotter_than_the_one_shown(wide):
    """Step 5 of docs/models/heat-wall-section.md: above the limit one or two stations are solved. In these walls the hottest section is elsewhere, by 4 K and 25 K."""
    for r, by in ((wide[1], 4), (analysis.analyze(narrow_spot(), judge_wall=False), 25)):
        leg, clo = r.circuits[0]["legs"][0], ws.closeout_of(r.config)
        st = ws._march(r, r.circuits[0], leg, clo)
        j = ws.judge(r, float(st["T_wg"].max()) - 1.0)
        full = max(ws.solved(r, r.circuits[0], 0, float(x), st, clo)["T_max"] for x in st["x"])
        assert j.state == "above" and full - j.T_section == pytest.approx(by, abs=0.5)
