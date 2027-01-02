# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Limits that passed when they should not: a hot-wall limit typed for another liner, chugging on a borrowed combustion lag, and boiling between the grid fires
of an envelope."""
import copy
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.engine import offdesign as od
from bsep_sim.engine.config import EngineConfig
from bsep_sim.server import compute
from bsep_sim.stability import chug
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5


def demo(**top):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(top)
    return d


def cfg(**top):
    return EngineConfig.model_validate(demo(**top))


# --- hot-wall limit and the liner -------------------------------------------------------------------------------

def wall(c):
    return (compute.merged_limits(None, c).get("T_wg_max") or {}).get("max")


def test_the_limit_follows_the_liner():
    assert wall(cfg()) == 1255.0                                                       # the demo's own limit, typed for IN718
    c = cfg(liner="CuCrZr_wrought_SAA")
    lim = compute.merged_limits(None, c)
    assert lim["T_wg_max"]["max"] == pytest.approx(673.15) and "belongs to IN718" in lim["T_wg_max"]["source"]
    assert not next(r for r in compute.evaluate_limits(dict(T_wg_max=900.0), lim) if r["name"] == "T_wg_max")["ok"]
    study = compute.study_limit_defaults(c, lim)["limits"][0]
    assert study["limit"] == pytest.approx(673.15) and "own limit" not in study["source"]


def test_a_liner_without_a_limit_reads_not_checked():
    c = cfg(liner="GRCop42_LPBF_HIP")
    lim = compute.merged_limits(None, c)
    assert "T_wg_max" not in lim
    assert "NOT CHECKED" in compute.wall_limit_flag(c, lim) and "GRCop42" in compute.wall_limit_flag(c, lim)
    t1 = compute.tier1(c)
    assert sum("NOT CHECKED" in f and "FEED" not in f for f in t1["flags"]) == 1
    assert compute.wall_limit_flag(cfg(), compute.merged_limits(None, cfg())) is None


@pytest.mark.parametrize("liner,entry,want", [
    ("IN718_wrought_Haynes", dict(max=1300.0, source="set for this design"), 1255.0),                 # the material's value holds
    ("IN718_wrought_Haynes", dict(max=1100.0, source="set for this design"), 1100.0),                 # the stricter one of the design holds
    ("CuCrZr_wrought_SAA", dict(max=1300.0, source="set for this design"), 673.15),
    ("CuCrZr_wrought_SAA", dict(max=600.0, source="set for this design"), 600.0),                     # the stricter one stays
    ("CuCrZr_wrought_SAA", dict(max=800.0, source="own tests", material="CuCrZr_wrought_SAA"), 673.15),
    ("IN718_wrought_Haynes", dict(max=673.0, source="own tests", material="CuCrZr_wrought_SAA"), 673.0),                 # stricter, wherever it came from
    ("GRCop42_LPBF_HIP", dict(max=900.0, source="set for this design"), None),
    ("GRCop42_LPBF_HIP", dict(max=900.0, source="own tests", material="GRCop42_LPBF_HIP"), 900.0)])
def test_whose_limit_it_is(liner, entry, want):
    got = wall(cfg(liner=liner, limits=dict(T_wg_max=entry)))
    assert got == (pytest.approx(want) if want else want)


@pytest.mark.parametrize("name", ["example_2kN_30bar_lox_rp1", "example_1kN_50bar"])
def test_in718_with_no_typed_limit_is_held_to_its_material(name):
    """Both designs type no hot-wall limit. Their walls are far above the 1255 K held for IN718, and bsep fire fails them against it."""
    d = yaml.safe_load(design_path(name).read_text(encoding="utf-8"))
    assert "T_wg_max" not in (d.get("limits") or {})
    d.update(structures=None, transient=None, losses=None)
    d["cooling"][0]["n_stations"] = 40
    c = EngineConfig.model_validate(d)
    t1, t2 = compute.tier1(c), compute.tier2(c, dict(hand_checks=False))
    row = next(r for r in t2["limits"] if r["name"] == "T_wg_max")
    assert row["max"] == 1255.0 and row["value"] > 1500 and row["ok"] is False and "tensile data" in row["source"]
    assert t1["limit_defs"]["T_wg_max"]["max"] == 1255.0                                 # the app's cooling page reads this one
    assert not any("none is held" in f for f in t1["flags"] + t2["flags"])


def test_no_entry_and_no_request_takes_the_material_limit_away():
    for own in (None, dict(T_wg_max=None), dict(T_wg_max=dict(label="Hot wall"))):
        assert wall(cfg(limits=own)) == 1255.0
    lim = lambda v: compute.merged_limits(dict(T_wg_max=v), cfg(limits=None))["T_wg_max"]["max"]          # noqa: E731  a limit sent with the request
    assert lim(None) == 1255.0 and lim(dict(max=1500.0)) == 1255.0 and lim(dict(max=1100.0)) == 1100.0


def test_a_design_made_in_the_app_follows_its_liner_too():
    """The app writes the IN718 value into a new design with its own source text."""
    e = dict(max=1255.0, unit="K", source=compute.STRENGTH_END["IN718"][1] + "; the starting value for a new design")
    assert wall(cfg(limits=dict(T_wg_max=e))) == 1255.0
    assert wall(cfg(liner="CuCrZr_wrought_SAA", limits=dict(T_wg_max=e))) == pytest.approx(673.15)


def test_studies_and_fixes_say_when_the_limit_is_above_the_materials():
    note = compute.study_wall_note(dict(liner="CuCrZr_wrought_SAA"), 1255.0)
    assert "673" in note and "1255" in note
    assert compute.study_wall_note(dict(liner="CuCrZr_wrought_SAA"), 673.0) is None and compute.study_wall_note(dict(liner="IN718"), 1255.0) is None


def test_the_report_uses_the_liners_limit():
    from bsep_sim.engine import analysis
    from bsep_sim.report import document
    c = cfg(liner="CuCrZr_wrought_SAA", losses=None, transient=None)
    c.cooling[0].n_stations = 40
    res = analysis.analyze(c.model_copy(update=dict(structures=None)))
    from types import SimpleNamespace
    row = next(r for r in document.checks(SimpleNamespace(res=res, cfg=c, injector=None, registry=None, transient=None, stress=None, band=None, run=None, injector_design=None, losses=None, struct=None)) if r[0] == "Hot-wall temperature")
    assert row[3] == "FAIL" and "673 K" in row[2]


# --- chugging -----------------------------------------------------------------------------------------------------

def test_which_engine_the_held_lag_belongs_to():
    assert chug.lag_match("LOX", "ETHANOL", 0.0, "unlike_doublet")[0]
    for a in (("LOX", "IPA", 0.0, "unlike_doublet"), ("LOX", "ETHANOL", 0.0, "coax_swirl"), ("LOX", "ETHANOL", 0.1, "unlike_doublet"), ("N2O", "ETHANOL", 0.0, "unlike_doublet"),
              ("LOX", "ETHANOL", 0.0, None)):
        ok, text = chug.lag_match(*a)
        assert not ok and "LOX/ethanol, unlike doublet" in text and "This engine: " in text


@pytest.mark.parametrize("state,status,overall", [(0, "ok", "ok"), (1, "unvalidated", "unvalidated"), (2, "fail", "fail"), (3, "unvalidated", "unvalidated"),
                                                  (4, "n/a", "unvalidated"), (5, "ok", "ok")])
def test_row_and_verdict_of_each_chug_state(hw, state, status, overall):
    # a complete fire with a cool wall, in which only the chugging row differs
    q = dict(fire(hw, 40, 1.2).quantities, T_wg_max=900.0, T_wall_known=900.0, wall_open=0.0, coolant_re_min=2e4, supply_missing={})
    checks = od.limit_checks(hw, dict(q, chug_state=state, chug_sum=0.8 if state == 0 else 2.5, chug_note="total lag 0.12 ms, lag measured on X"))
    row = next(c for c in checks if c.name == od.CHUG)
    assert row.status == status and od.verdict(checks) == overall
    assert "lag measured on X" in row.note


@pytest.fixture(scope="module")
def hw():
    d = demo(losses=None, structures=None, transient=None)
    d["cooling"][0]["n_stations"] = 40
    from bsep_sim.engine import hardware
    return hardware.freeze(EngineConfig.model_validate(d))


def fire(h, pc, of, **kw):
    return od.predict_fire(h, od.FireSetting(pc=pc * BAR, of=of, **kw), fast=True, suggest_backpressure=False)


def test_a_fire_on_a_borrowed_lag_is_not_a_pass(hw, capsys):
    p = fire(hw, 40, 1.2)
    row = next(c for c in p.checks if c.name == od.CHUG)
    assert row.value > 1 and row.status == "unvalidated"
    assert p.status == "not checked" and od.verdict([c for c in p.checks if c.status != "not checked"]) == "unvalidated"        # the supply losses of this engine are blank
    for word in ("LOX/ethanol", "unlike doublet", "LOX/IPA", "coax swirl"):
        assert word in row.note
    od._print_prediction(p)
    out = capsys.readouterr().out
    assert "UNVALIDATED chug" in out and "OK          chug" not in out and "unlike doublet" in out


def test_a_lag_of_the_same_propellant_and_injector_can_pass(hw):
    """The held lag is LOX/ethanol through unlike doublets: the same hardware with those two passes on it."""
    ctx = od._Ctx(hw, od.FireSetting(pc=30 * BAR, of=1.4))
    c = hw.config
    inj = c.injector.model_copy(update=dict(type="unlike_doublet"))
    ctx.hw = hw.model_copy(update=dict(config=c.model_copy(update=dict(injector=inj, operating=c.operating.model_copy(update=dict(fuel="ETHANOL"))))))
    res = fire(hw, 30, 1.4).result
    st, s = od._chug(ctx, 30 * BAR, 1.4, 6 * BAR, 6 * BAR, res)
    assert s > 1 and st["state"] == 5 and od.CHUG_STATUS[5] == "ok" and "this engine" not in st["note"]
    st, s = od._chug(ctx, 30 * BAR, 1.4, 30 * BAR, 30 * BAR, res)
    assert s <= 1 and st["state"] == 0
    st, s = od._chug(ctx, 60 * BAR, 1.4, 6 * BAR, 6 * BAR, res)
    assert st["state"] == 3 and "outside" in st["note"]


def test_server_screen_says_whether_the_lag_applies():
    from bsep_sim.server import tier3

    class Ctx:
        def progress(self, *a):
            pass
    lag = tier3.TASKS["stability"](cfg(), {}, Ctx())["lag"]
    assert lag["stable"] and lag["applies"] is False and "LOX/IPA" in lag["source"]


# --- envelope -------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def grid(hw):
    return od.envelope_grid(hw, [30 * BAR, 38 * BAR, 42 * BAR], [1.2, 1.4], {}, workers=2, cache=False)


def test_the_map_agrees_with_the_fire_at_every_grid_node(hw, grid):
    m = od.envelope_map(grid, hw, n_pc=7, n_of=3)                                       # 30, 32, ... 42 bar: the nodes are map points
    rank = {"ok": 0, "caution": 1, "unvalidated": 2, "fail": 3, "infeasible": 4}
    for pc, i in ((30, 0), (38, 4), (42, 6)):
        for of, j in ((1.2, 0), (1.4, 2)):
            p = fire(hw, pc, of)
            want = {c.name for c in p.checks if c.status == "fail"}
            assert rank[m.status[i, j]] >= rank[p.status], (pc, of, m.status[i, j], p.status)
            if want:
                assert m.status[i, j] == "fail" and not m.allowed[i, j], want


def test_boiling_between_two_grid_fires_is_not_missed(hw, grid):
    """O/F 1.2: the fire at 38 bar burns out (margin 0.60) and the one at 42 bar is above the critical pressure (margin infinite)."""
    assert np.isfinite(grid.fields["chf_margin_min"][1, 0]) and math.isinf(grid.fields["chf_margin_min"][2, 0])
    m = od.envelope_map(grid, hw, n_pc=25, n_of=3)
    low = m.fields["chf_margin_min"][:, 0]
    assert (low[m.x < 42 - 1e-6] < 1).all() and not m.allowed[m.x < 42 - 1e-6, 0].any()
    coarse = od.EnvelopeGrid(grid.hw_name, grid.fingerprint, grid.pc[[0, 2]], grid.of, grid.base, {k: v[[0, 2]] for k, v in grid.fields.items()}, grid.ok[[0, 2]], grid.reason[[0, 2]])
    c = od.envelope_map(coarse, hw, n_pc=13, n_of=2)
    i = int(np.argmin(abs(c.x - 38)))
    assert c.status[i, 0] == "fail" and not c.allowed[i, 0]


def test_a_passing_margin_beside_an_infinite_one_is_not_resolved(hw, grid):
    f = {k: v.copy() for k, v in grid.fields.items()}
    f["chf_margin_min"][:2] = 1.5
    f["chug_state"][:] = 0
    g = od.EnvelopeGrid(grid.hw_name, grid.fingerprint, grid.pc, grid.of, grid.base, f, grid.ok, grid.reason)
    m = od.envelope_map(g, hw, n_pc=13, n_of=2)
    i = int(np.argmin(abs(m.x - 40)))
    assert m.status[i, 0] == "unvalidated" and m.limiting[i, 0] == od.BOIL_OPEN and not m.allowed[i, 0]


def test_the_design_point_on_the_map_is_a_solved_fire(hw):
    """40 bar lies between a fire that burns out (38 bar) and one above the critical pressure (44 bar). A line of the grid is moved onto the design point."""
    pc, of = od.grid_line(20 * BAR, 50 * BAR, 6, 40 * BAR), od.grid_line(0.9, 1.62, 5, 1.2)
    assert pc / BAR == pytest.approx([20, 26, 32, 40, 44, 50]) and of == pytest.approx([0.9, 1.08, 1.2, 1.44, 1.62])
    assert od.grid_line(1, 3, 2, 2) == pytest.approx([1, 3]) and od.grid_line(1, 3, 3, 5) == pytest.approx([1, 2, 3])
    m = od.envelope_map(od.envelope_grid(hw, pc[2:5], of[1:4], {}, workers=2, cache=False), hw, n_pc=50, n_of=40)
    i, j = int(np.argmin(abs(m.x - 40))), int(np.argmin(abs(m.of - 1.2)))
    p = fire(hw, 40, 1.2)
    assert (m.x[i], m.of[j]) == pytest.approx((40, 1.2)) and (np.diff(m.x) > 0).all() and (np.diff(m.of) > 0).all()
    assert m.status[i, j] == od.verdict([c for c in p.checks if c.status != "not checked"]) == "unvalidated" and not [c.name for c in p.checks if c.status == "fail"]
    assert p.status == "not checked" and any("supply pressure" in x for x in m.not_checked)               # the blank supply losses: the map lists them beside it
    assert m.status[i - 1, j] == "fail" and m.limiting[i - 1, j] == "critical heat flux margin"          # below it the boiling fire still counts


def test_chug_open_cells_are_not_allowed(hw, grid):
    f = {k: v.copy() for k, v in grid.fields.items()}
    f["chf_margin_min"][:], f["T_wg_max"][:], f["coolant_re_min"][:] = np.inf, 900.0, 2e4                             # nothing else limits below the rated pressure
    f["T_wall_known"][:], f["T_wall_judged"][:], f["wall_open"][:] = 900.0, 980.0, 0.0
    g = od.EnvelopeGrid(grid.hw_name, grid.fingerprint, grid.pc, grid.of, grid.base, f, grid.ok, grid.reason)
    m = od.envelope_map(g, hw, n_pc=7, n_of=3)
    f["chug_state"][:] = 0
    assert od.envelope_map(g, hw, n_pc=7, n_of=3).allowed[m.x < 40.1].all()
    assert not m.allowed.any() and (m.status[m.limiting == od.CHUG_OPEN] == "unvalidated").all() and (m.limiting == od.CHUG_OPEN).any()


def test_the_jacket_orifice_reaches_the_grid(monkeypatch, capsys):
    from bsep_sim import cli
    seen = {}

    def stop(hw_, pc, of, base, **kw):
        seen.update(base)
        raise ValueError("stop here")
    monkeypatch.setattr(od, "envelope_grid", stop)
    cli.main(["envelope", str(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"), "--pc", "30,40", "--of", "1.2,1.4", "--jacket-orifice-mm2", "6.3"])
    assert seen["jacket_orifice_cda"] == pytest.approx(6.3e-6)


def test_the_jacket_orifice_changes_the_fire(hw):
    a, b = fire(hw, 30, 1.2), fire(hw, 30, 1.2, jacket_orifice_cda=2.0e-5)
    assert b.coolant["p_out"] > a.coolant["p_out"] * 1.02


# --- references ------------------------------------------------------------------------------------------------------

def test_no_reference_key_appears_twice():
    import collections
    import re
    keys = re.findall(r"^@\w+\s*\{\s*([^,\s]+)\s*,", (ROOT / "docs/references.bib").read_text(encoding="utf-8"), re.M)
    assert len(keys) > 500 and [k for k, n in collections.Counter(k.lower() for k in keys).items() if n > 1] == []


# --- the 1-D wall value and its margin ----------------------------------------------------------------------------------

def _t2(limit, **screens):
    d = demo(screens=screens or None)
    d["cooling"][0]["n_stations"] = 40
    d["limits"]["T_wg_max"]["max"] = limit
    t = compute.tier2(EngineConfig.model_validate(d), dict(hand_checks=False))
    return t, {r["name"]: r for r in t["limits"]}


def test_a_small_margin_of_the_1d_wall_is_judged_in_2d():
    """The run gives 1164 K and the section 1191 K. Under 80 K of margin the section decides, and no result rests on the run alone (tests/test_wall_judged.py)."""
    t, r = _t2(1200.0)
    w = r["T_wg_max"]
    assert w["ok"] and not w["close"] and w["run"] < 1170 < 1185 < w["value"] < 1200 and "2-D wall section" in w["note"] and w["judged"]["solved"] > 0
    assert any(f.startswith("HOT WALL:") and "2-D wall section" in f for f in t["flags"])
    _, r = _t2(1250.0)
    assert r["T_wg_max"]["judged"]["solved"] == r["T_wg_max"]["judged"]["due"] > 0 and r["T_wg_max"]["ok"]
    _, r = _t2(1180.0)
    assert not r["T_wg_max"]["ok"] and r["T_wg_max"]["run"] < 1180 < r["T_wg_max"]["value"]
    t, r = _t2(1200.0, wall_section=True)
    assert r["wall2d_T_wg_max"]["ok"] and r["T_wg_max"]["ok"]


def test_a_fire_with_a_small_margin_is_in_caution(hw, capsys):
    lim = hw.limits.model_copy(update=dict(T_wg_caution=None, T_wg_limit=1255.0))
    h = hw.model_copy(update=dict(limits=lim))
    row = lambda T, x=h: next(c for c in od.limit_checks(x, dict(T_wg_max=T, T_wc_max=800.0, T_out=400.0)) if c.name == "hot wall temperature")          # noqa: E731
    assert row(1160.0).status == "ok" and row(1180.0).status == "caution" and row(1260.0).status == "fail"
    assert "one-dimensional" in row(1160.0).note
    off = h.model_copy(update=dict(limits=lim.model_copy(update=dict(wall_2d_offset=28.0))))
    assert row(1180.0, off).status == "ok" and "one-dimensional" not in row(1180.0, off).note          # the hardware carries its own 2-D correction
    od._print_prediction(fire(hw, 40, 1.2))
    out = capsys.readouterr().out
    assert "for the run alone. " in out and "The 2-D wall section, solved at" in out, out


def test_a_study_does_not_count_a_small_margin_as_ok():
    from bsep_sim.optimise import Study, StudySpec
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/example_2kN_30bar_lox_methane.yaml").read_text(encoding="utf-8"))          # turbulent coolant, so only the wall is open
    d.update(structures=None, transient=None, losses=None)
    d["cooling"][0]["n_stations"] = 30

    def run(limit, **top):
        spec = dict(name="t", base=dict(d, **top), variables=[dict(path="operating.of", low=2.6, high=2.61)], objectives=[dict(metric="isp_ideal_s", sense="max")],
                    constraints=[dict(metric="T_wg_max_K", op="<=", limit=limit)], method=dict(name="grid", levels=2), verify=None)
        return Study(StudySpec.model_validate(spec), workers=1).run()
    top = run(5000.0)
    assert top.info["n_ok"] == top.info["n_designs"]
    T = float(top.designs["T_wg_max_K@base"].max())
    near = run(T + 50.0)                                                                # the 2-D wall of this design is about 80 K hotter: above the limit
    assert near.info["n_ok"] == 0 and near.info["n_infeasible"] == near.info["n_designs"] and "2-D hot wall" in near.designs["reason"].iloc[0]
    assert run(T + 110.0).info["n_ok"] == near.info["n_designs"]                        # under the limit in the section
    c = copy.deepcopy(d["cooling"])
    c[0]["corner_fillet"] = 5e-5
    fil = run(5000.0, cooling=c)
    low = run(float(fil.designs["T_wg_max_K@base"].max()) + 50.0, cooling=c)            # rounded corners, which the section cannot solve
    assert low.info["n_ok"] == 0 and low.info["n_not_checked"] == low.info["n_designs"] and "Not checked in 2-D" in low.best["reason"]


def test_the_report_does_not_pass_a_small_margin():
    from types import SimpleNamespace
    from bsep_sim.report import document
    from bsep_sim.engine import analysis
    c = cfg(losses=None, transient=None, deposit=None, injector=None)
    c.cooling[0].n_stations = 40

    def row(of, **k):
        cf = c.model_copy(deep=True)
        cf.operating.of = of
        for n, v in k.items():
            setattr(cf.cooling[0], n, v)
        res = analysis.analyze(cf)
        d = SimpleNamespace(res=res, cfg=cf, injector=None, registry=None, stress=None, band=None, run=None)
        return res, next(r for r in document.checks(d) if r[0] == "Hot-wall temperature")
    r, v = row(0.8)
    assert v[3] == "PASS" and "2-D section" in v[1] and r.summary["T_wg_max"] < 1175
    r, v = row(1.07)
    assert r.summary["T_wg_max"] < 1255 < r.summary["wall_judged_T_max"] and v[3] == "FAIL" and "2-D section" in v[1]          # the run alone is inside
    r, v = row(1.07, corner_fillet=1e-4)
    assert v[3] == "REVIEW" and "NOT CHECKED in 2-D" in v[1]


def _sheet(res, c):
    from bsep_sim.report import datasheet
    return {r.quantity: r for r in datasheet.build(c, res=res).rows}


@pytest.fixture(scope="module")
def plain():
    """The demo without its silica layer, and its result."""
    from bsep_sim.engine import analysis
    c = cfg(losses=None, transient=None, deposit=None, injector=None, structures=None)
    c.cooling[0].n_stations = 40
    return c, analysis.analyze(c)


def test_the_datasheet_does_not_pass_a_small_margin(plain):
    from bsep_sim.engine import analysis
    name = "Peak hot-wall T (no silica layer in this design)"

    def row(of, **k):
        cf = plain[0].model_copy(deep=True)
        cf.operating.of = of
        for n, v in k.items():
            setattr(cf.cooling[0], n, v)
        r = analysis.analyze(cf)
        return r.summary["T_wg_max"], _sheet(r, cf)[name]
    T, ok = row(0.8)
    assert ok.check.startswith("inside")
    T, over = row(1.07)
    assert T < 1255 and over.check.startswith("OUTSIDE by") and over.check.endswith("in the 2-D section") and "2-D section" in over.source
    T, far = row(1.4)
    assert T > 1255 and far.check.startswith("OUTSIDE by") and far.check.endswith("in the 2-D section") and float(far.value.split()[0]) > T + 1 and f"the 1-D march gives {T:.4g} K" in far.source
    T, open_ = row(1.07, corner_fillet=1e-4)
    assert open_.check.startswith("NOT A CLEAR PASS: inside by") and "fillets" in open_.check


def test_datasheet_and_report_have_a_coolant_row(plain):
    from types import SimpleNamespace
    from bsep_sim.report import datasheet, document
    c, res = plain
    n = int(res.summary["coolant_not_checked_stations"])
    assert n > 0

    def rows(r):
        d = SimpleNamespace(res=r, cfg=c, band=None, run=None, stress=None, injector=None, registry=None)
        return _sheet(r, c)["Coolant Reynolds number, lowest"], next(x for x in document.checks(d) if x[0] == "Coolant side")
    sheet, rep = rows(res)
    assert sheet.check.startswith(f"NOT CHECKED at {n} of 40 stations") and "10000 (Dittus-Boelter)" in sheet.limit and "NACA Report 1020" in sheet.source
    assert datasheet.CHECK_CLASS[sheet.check.split()[0]] == "warn"
    assert rep[3] == "NOT CHECKED" and f"{n} of 40" in rep[1] and document.STATUS_CLASS[rep[3]] == "warn"
    ok = copy.copy(res)
    ok.summary = dict(res.summary, coolant_Re_min=2e4, coolant_not_checked_stations=0.0)
    sheet, rep = rows(ok)
    assert sheet.check == "inside at every station" and rep[3] == "INFO"


def test_the_message_does_not_give_80_K_as_a_bound():
    from bsep_sim.heat import wall_section as ws
    assert "at least 80 K" in ws.ONE_D_NOTE and "2-D section where that would pass the limit" in ws.ONE_D_NOTE and ws.ONE_D_NOTE in ws.ONE_D_FLAG
    assert "No fixed allowance covers that" in (ROOT / "docs/models/heat-wall-section.md").read_text(encoding="utf-8")


def test_the_reynolds_limit_has_a_source():
    page = (ROOT / "docs/models/regen-cooling.md").read_text(encoding="utf-8")
    assert "NACA Report 1020" in page and "humble1951measurements" in (ROOT / "docs/references.bib").read_text(encoding="utf-8")


# --- faults found while the wiki was checked against the code (#44) -----------------------------------------------------

def _bare(**kw):
    c = cfg()
    return c.model_copy(update=dict(cooling=None, structures=None, transient=None, injector=None, losses=None, **kw))


def test_a_cone_has_its_divergence_loss():
    from bsep_sim.engine.analysis import analyze, exit_pressure
    c = _bare()
    c = c.model_copy(update=dict(chamber=c.chamber.model_copy(update=dict(divergent="cone", alpha_deg=15.0))))
    r = analyze(c)
    lam = (1 + math.cos(math.radians(15))) / 2                                      # 0.98296: the textbook value of a 15 degree cone
    assert r.summary["lambda_div"] == pytest.approx(lam) == pytest.approx(0.98296, abs=1e-5)
    pe, pc, eps = exit_pressure(r), c.operating.pc, c.chamber.eps                   # the momentum part of the thrust is what the angle costs
    assert r.summary["cf_sl_div"] == pytest.approx(lam * (r.perf.cf_vac - pe / pc * eps) + (pe - c.operating.p_amb) / pc * eps, rel=1e-6)


def test_lox_temperature_without_a_pressure_takes_that_ahead_of_the_injector():
    from bsep_sim.engine.config import Operating
    d = cfg().operating.model_dump()
    assert Operating(**{**d, "ox_T": 95.0}).prop["ox_p"] == pytest.approx(1.2 * d["pc"])
    assert Operating(**{**d, "ox_T": 95.0, "ox_p": 50e5}).prop["ox_p"] == 50e5


def test_a_result_says_that_the_oxygen_pressure_is_assumed():
    from bsep_sim.engine import analysis
    from bsep_sim.validation import handcalc
    d = cfg().model_dump(mode="json")

    def with_(**op):
        return EngineConfig.model_validate({**d, "operating": {**d["operating"], **op}})
    said = lambda flags: [f for f in flags if f.startswith("ASSUMED: oxygen pressure")]                   # noqa: E731
    pc = d["operating"]["pc"]
    res = analysis.analyze(with_(ox_T=95.0, ox_p=None), run_regen=False)
    assert f"{1.2 * pc / 1e5:.1f} bar abs" in said(res.flags)[0] and said(compute.tier1(with_(ox_T=95.0, ox_p=None))["flags"])
    assert handcalc.engine_checks(res)
    for op in (dict(ox_T=95.0, ox_p=50e5), dict(ox_T=None, ox_p=None)):
        assert not said(analysis.analyze(with_(**op), run_regen=False).flags)


def test_the_grid_sweep_has_the_options_of_the_engine():
    from bsep_sim.engine.analysis import analyze, performance_sweep
    c = _bare()
    c = c.model_copy(update=dict(operating=c.operating.model_copy(update=dict(finite_area=True, freeze_eps=1.5))))
    row, p = performance_sweep(c)[0], analyze(c).perf
    assert (row["cstar_ideal"], row["isp_vac_ideal"]) == pytest.approx((p.cstar, p.isp_vac), rel=1e-9)
    assert abs(row["cstar_ideal"] / performance_sweep(_bare())[0]["cstar_ideal"] - 1) > 3e-3


def test_a_roof_away_from_the_throat_reads_not_checked():
    from bsep_sim.engine import analysis
    from bsep_sim.heat import wall_section
    c = cfg()
    k = c.cooling[0].model_copy(update=dict(helix_points=[(-16.0, 55.0), (-2.4, 5.0), (0.0, 0.0), (4.6, 55.0)], roof_overhang_deg=45.0))
    r = analysis.analyze(c.model_copy(update=dict(cooling=[k], n_stations=30, structures=None, transient=None, injector=None, losses=None)))
    ch = r.circuits[0]["channels"]
    assert not any(ch.roof_facets(0.0)[:2]) and any(any(ch.roof_facets(x)[:2]) for x in (-0.15, 0.055))
    assert "roof angle" in wall_section.why_not(r.circuits[0])
