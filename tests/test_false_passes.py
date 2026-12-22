"""A verdict that did not run, rests on a blank input or is out of its data range must not read as a pass.

One test for each fault found by changing one input at a time, and a slow sweep that changes every input of two example engines and
compares every verdict with the numbers behind it."""
import copy
import json
import math

import numpy as np
import pytest

from bsep_sim.engine import analysis, io
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.hardware import default_limits, freeze
from bsep_sim.engine.wall_limit import wall_limit
from bsep_sim.report import document as D
from bsep_sim.report.collect import ReportData
from bsep_sim.server import compute

DEMO, SMALL = "configs/demo_3kN_40bar.yaml", "configs/example_1kN_50bar.yaml"
ALSI = "AlSi10Mg_LPBF_asbuilt_0deg"             # no strength limit and no melting temperature held
UNCOOLED = dict(cooling=None, structures=None, deposit=None, gas_side=None, transient=None, losses=None, limits=None)


def raw(path=DEMO, n_stations=24):
    d = json.loads(io.load(path).model_dump_json())
    for k in d["cooling"]:
        k["n_stations"] = n_stations
    return d


def make(path=DEMO, **change):
    d = raw(path)
    for k, v in change.items():
        *pre, last = k.split("__")
        t = d
        for q in pre:
            t = t[q]
        t[last] = v
    return EngineConfig.model_validate(d)


def table(cfg):
    res = analysis.analyze(cfg, ipa_table=True)
    return res, {r[0]: r for r in D.checks(ReportData(cfg, res))}


# ---------- the hot-wall limit ----------
def limit(**entry):
    return {"T_wg_max": dict(unit="K", label="Peak hot wall", source="my tests", **entry)}


def test_a_stricter_design_limit_applies_in_every_tool():
    c = make(limits=limit(max=900.0))
    res, rows = table(c)
    assert res.summary["T_wg_max"] > 900
    assert rows["Hot-wall temperature"][3] == "FAIL" and "900 K" in rows["Hot-wall temperature"][2]
    assert default_limits(c).T_wg_limit == 900.0 and "design's own limit" in default_limits(c).source["T_wg_limit"]
    assert compute.merged_limits(None, c)["T_wg_max"]["max"] == 900.0
    from bsep_sim.report import datasheet
    from bsep_sim.ui.options import wall_limits
    assert datasheet._limits(c)[0].T_wg_limit == 900.0
    assert wall_limits(res)[0][1] == 900.0


def test_the_demo_wall_fails_a_700_K_limit_everywhere():
    from bsep_sim.report import datasheet
    c = make(limits=limit(max=700.0))
    res, rows = table(c)
    assert rows["Hot-wall temperature"][3] == "FAIL"
    sheet = [r for r in datasheet.build(c, res=res).rows if "hot-wall T" in r.quantity]
    assert sheet and all(r.check.startswith("OUTSIDE") and "700" in r.limit for r in sheet)
    hw = freeze(res)
    p = od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2), fast=True)
    row = next(x for x in p.checks if x.name == od.HOT_WALL)
    assert (p.status, row.status, row.limit) == ("fail", "fail", 700.0)
    m = od.envelope_map(od.envelope_grid(hw, pc=[36e5, 40e5], of=[1.1, 1.3], workers=1, cache=False), hw, 4, 4)
    assert set(m.status.ravel()) == {"fail"} and set(m.limiting.ravel()) == {od.HOT_WALL}
    plan = od.plan_fires(hw, [od.FireSetting(pc=40e5, of=1.2)], spread={"as published": 1.0}, workers=1, fast=True)
    assert [r["status"] for r in plan.fires] == ["fail"]


def test_a_looser_design_limit_leaves_the_material_value_and_says_so():
    c = make(limits=limit(max=1400.0))
    res, rows = table(c)
    said = "the design file's 1400 K is above the 1255 K held for IN718_wrought_Haynes and was not used"
    assert default_limits(c).T_wg_limit == 1255.0 and said in default_limits(c).source["T_wg_limit"]
    from bsep_sim.report import datasheet
    assert any(said in n for n in datasheet._limits(c)[2])
    assert "1255 K" in rows["Hot-wall temperature"][2] and "was not used" in rows["Hot-wall temperature"][2]
    assert any(f.startswith("HOT-WALL LIMIT") and D.severity(f) == "warn" for f in res.flags)


def test_the_limit_typed_for_another_liner_does_not_loosen_the_new_one():
    c = make(liner="CuCrZr_wrought_SAA")                            # the design file still holds the 1255 K of IN718
    assert default_limits(c).T_wg_limit < 700 and "belongs to IN718, not to CuCrZr_wrought_SAA" in default_limits(c).source["T_wg_limit"]
    assert table(c)[1]["Hot-wall temperature"][3] == "FAIL"


def test_a_liner_without_a_strength_limit_never_passes():
    for lim in (None, limit(max=1255.0)):
        w = wall_limit(make(liner=ALSI, limits=lim))
        assert w.limit is None and w.judge(500.0) == w.judge(math.nan) == w.judge(None) == "NOT CHECKED"
    assert w.judge(1300.0) == "FAIL"                                # above the design's own number
    own = wall_limit(make(liner=ALSI, limits=limit(max=500.0, material=ALSI)))
    assert (own.judge(499.0), own.judge(501.0)) == ("PASS", "FAIL")
    copper = wall_limit(make(liner="GRCop42_LPBF_HIP", limits=None))
    assert copper.limit is None and (copper.judge(1000.0), copper.judge(1400.0)) == ("NOT CHECKED", "FAIL")          # melting is held


@pytest.mark.parametrize("entry", [{}, {"maximum": 300}, {"max": None}, {"max": math.nan}, {"max": 0}, {"max": -5}, {"max": "900"}, 900])
def test_a_design_limit_without_a_usable_number_is_not_a_pass(entry):
    d = make()
    c = d.model_copy(update=dict(limits={"T_wg_max": entry}))
    w = wall_limit(c)
    assert w.judge(1000.0) == "NOT CHECKED" and w.judge(1300.0) == "FAIL" and default_limits(c).T_wg_limit is None


def test_wall_above_melting_fails_without_a_structures_block():
    res, rows = table(make(SMALL, structures=None))
    assert res.summary["T_wg_max"] > 1533 and rows["Hot-wall temperature"][3] == "FAIL" and "1533 K" in rows["Hot-wall temperature"][2]


# ---------- test-day tools ----------
@pytest.fixture(scope="module")
def hardware():
    d = make(liner=ALSI, structures=None, limits=None, transient=None)
    return freeze(d), freeze(make(structures=None, transient=None))


def test_a_fire_without_a_hot_wall_limit_is_not_ok(hardware):
    p = od.predict_fire(hardware[0], od.FireSetting(pc=40e5, of=1.2), fast=True)
    assert p.status == "unvalidated" and od.HOT_WALL in od.not_shown(p.checks)
    assert od.predict_fire(hardware[1], od.FireSetting(pc=40e5, of=1.2), fast=True).status == "caution"


def test_an_envelope_without_a_hot_wall_limit_allows_nothing(hardware):
    for hw, want in zip(hardware, ("unvalidated", "caution")):
        m = od.envelope_map(od.envelope_grid(hw, pc=[36e5, 40e5], of=[1.1, 1.3], workers=1, cache=False), hw, 4, 4)
        assert set(m.status.ravel()) == {want} and bool(m.allowed.all()) == (want == "caution")
    m = od.envelope_map(od.envelope_grid(hardware[0], pc=[36e5, 40e5], of=[1.1, 1.3], workers=1, cache=False), hardware[0], 4, 4)
    assert set(m.limiting.ravel()) == {od.HOT_WALL_OPEN} and "no hard limit held" in m.sources[od.HOT_WALL_OPEN]


def test_a_missing_number_is_not_a_pass(hardware):
    hw = hardware[1]
    q = dict(od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2), fast=True).quantities)
    assert od.verdict([]) == "unvalidated"
    for k in ("T_wg_max", "p_fuel_req", "p_ox_req", "thrust"):
        for v in (math.nan, None):
            assert od.verdict(od.limit_checks(hw, {**q, k: v})) == "unvalidated", (k, v)


def test_hot_wall_ceiling_fails_a_fire():
    hw = freeze(make(liner="GRCop42_LPBF_HIP", structures=None, limits=limit(max=600.0), transient=None))
    p = od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2), fast=True)
    assert p.status == "fail" and [c.name for c in p.checks if c.status == "fail"] == [od.HOT_WALL_CEILING]


# ---------- proof, burst and buckling ----------
def test_failed_proof_and_buckling_margins_fail_the_report():
    for change, row in ((dict(structures__proof_factor=50.0), "Proof pressure"), (dict(structures__closeout_thickness=5e-5), "Proof pressure")):
        res, rows = table(make(**change))
        assert res.summary["surv_min_MS_proof"] < 0 and rows[row][3] == "FAIL"
        assert all(D.severity(f) == "bad" for f in res.flags if "NEGATIVE" in f)
    rows = table(make())[1]
    assert [rows[k][3] for k in ("Proof pressure", "Burst pressure", "Liner buckling")] == ["PASS"] * 3


def test_a_negative_buckling_margin_fails_the_report():
    res, _ = table(make())
    res.survival = copy.deepcopy(res.survival)
    d = res.survival["buckling"]["steady"]
    d["ligament_primary"] = (-0.2,) + tuple(d["ligament_primary"][1:])
    row = D.survival_rows(res, res.config)[2]
    assert row[0] == "Liner buckling" and row[3] == "FAIL" and "steady" in row[1]
    d["ligament_primary"] = (math.nan,) + tuple(d["ligament_primary"][1:])
    res.survival["buckling"] = {"steady": d}
    assert D.survival_rows(res, res.config)[2][3] == "NOT CHECKED"


def test_survival_checks_that_did_not_run_read_not_checked():
    for change in (dict(structures__closeout_thickness=None), dict(structures__tensile_condition="nonsense")):
        row = table(make(**change))[1]["Proof, burst and buckling"]
        assert row[3] == "NOT CHECKED" and len(row[2]) > 10


# ---------- the design's other limits, and the feed budget ----------
def test_the_design_print_limits_are_in_the_report():
    rows = table(make(limits=dict(liner_min=dict(min=2e-3, unit="m", source="my printer"), channel_min=dict(min=1e-3, unit="m", source="x"),
                                  rib_mn=dict(min=1e-3), rib_min=dict(minimum=1e-3))))[1]
    assert rows["liner_min"][3] == "FAIL" and "2 mm" in rows["liner_min"][2] and rows["channel_min"][3] == "PASS"
    assert rows["Design limit rib_mn"][3] == rows["Design limit rib_min"][3] == "NOT CHECKED"


def test_the_app_stress_result_carries_the_pressure_checks():
    from types import SimpleNamespace

    from bsep_sim.server import tier3
    ctx = SimpleNamespace(progress=lambda *a: None, check=lambda: None)
    out = tier3.stress(make(structures__proof_factor=50.0), {}, ctx)
    assert {r["check"]: r["status"] for r in out["pressure"]}["Proof pressure"] == "FAIL" and not [f for f in out["flags"] if f.startswith("SURVIVAL")]
    out = tier3.stress(make(structures__closeout_thickness=None), {}, ctx)
    assert [r["status"] for r in out["pressure"]] == ["NOT CHECKED"]


def test_feed_pressure_is_checked_without_cooling():
    res, rows = table(make(**UNCOOLED, feed__p_fuel_delivery=10e5, feed__p_ox_delivery=10e5))
    assert rows["Fuel feed pressure"][3] == rows["Oxidiser feed pressure"][3] == "FAIL"
    assert sum(f.startswith("FEED") for f in res.flags) == 2
    rows = table(make(**UNCOOLED))[1]
    assert rows["Fuel feed pressure"][3] == rows["Oxidiser feed pressure"][3] == "PASS"


def test_the_fast_app_pass_leaves_the_budget_of_a_cooled_design_to_the_march():
    short = dict(feed__p_fuel_delivery=10e5)
    assert not [f for f in compute.tier1(make(**short))["flags"] if f.startswith("FEED")]
    assert [f for f in compute.tier1(make(**UNCOOLED, **short))["flags"] if f.startswith("FEED: fuel needs")]


# ---------- the sweep ----------
def leaves(d, pre=()):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from leaves(v, pre + (k,))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            yield from leaves(v, pre + (i,))
    else:
        yield pre, d


def variants(v):
    if isinstance(v, bool):
        return [not v]
    if v is None:
        return [0.0, -1.0, math.nan, math.inf, 1e6, 1e-9]
    return [None, 0.0, -abs(v), math.nan, math.inf, v * 1e3, v * 1e-3]


def cases(path):
    """(name, design file) with one block left out, or one number blank, zero, negative, not a number, infinite or far out of range."""
    full = raw(path)
    full.setdefault("limits", None)
    for k, v in full.items():
        if isinstance(v, (dict, list)) and v:
            yield k, "blank", {**copy.deepcopy(full), k: None}
    for p, v in leaves(full):
        if p[0] in ("name", "schema_version", "transient") or isinstance(v, str):
            continue
        for x in variants(v):
            if p[-1] == "n_stations" and x and x > 1e3:
                continue                                        # a thousand times the grid only costs time
            d = copy.deepcopy(full)
            t = d
            for k in p[:-1]:
                t = t[k]
            t[p[-1]] = x
            yield ".".join(map(str, p)), repr(x), d


def false_passes(cfg, res):
    """Every verdict of the report and the app that the numbers behind it do not support."""
    s, bad = res.summary, []
    rows = {r[0]: r for r in D.checks(ReportData(cfg, res))}
    status = {k: r[3] for k, r in rows.items()}
    known = lambda v: v is not None and math.isfinite(v)                                         # noqa: E731

    def need(row, holds, what):
        """`row` must be there. It must fail when `holds` is False, and must not pass when it is None (no number)."""
        got = status.get(row)
        if got is None or (holds is False and got != "FAIL") or (holds is None and got in ("PASS", "RELIES ON LAYER")):
            bad.append(f"{row} reads {got}: {what}")

    for prop, row in (("fuel", "Fuel feed pressure"), ("ox", "Oxidiser feed pressure")):
        if cfg.feed is not None:
            m = s.get(f"{prop}_p_margin")
            need(row, m >= 0 if known(m) else None, f"margin {m}")
    if res.regen is not None:
        T, w = s["T_wg_max"], wall_limit(cfg, tensile_table=True)
        bounds = [b for b in (w.limit, w.ceiling) if b is not None]
        need("Hot-wall temperature", None if not known(T) else False if any(T > b for b in bounds) else None if w.limit is None else True, f"{T} K, limits {bounds}")
        app = {x["name"]: x for x in compute.evaluate_limits(dict(s), compute.merged_limits(None, cfg))}
        for name in ("T_wg_max", "T_wg_melt"):
            if name in app and not app[name]["ok"] and status.get("Hot-wall temperature") not in ("FAIL", "NOT CHECKED"):
                bad.append(f"the app fails {name} and the report reads {status.get('Hot-wall temperature')}")
        if cfg.structures is not None:
            for key, row in (("surv_min_MS_proof", "Proof pressure"), ("surv_min_MS_burst", "Burst pressure")):
                if key in s:
                    need(row, s[key] >= 0 if known(s[key]) else None, f"margin {s[key]}")
                else:
                    need("Proof, burst and buckling", None, "the check has no result")
    bad += [f"{k} passes with no number ({r[1]})" for k, r in rows.items() if r[3] == "PASS" and (r[1] in ("-", "") or "nan" in str(r[1]).split() or "margin -" in str(r[1]))]
    return bad


GROUPS = 8


@pytest.mark.slow
@pytest.mark.parametrize("path", [DEMO, SMALL])
@pytest.mark.parametrize("group", range(GROUPS))
def test_no_single_input_gives_a_false_pass(path, group):
    ran, found = 0, []
    for i, (name, value, d) in enumerate(cases(path)):
        if i % GROUPS != group:
            continue
        try:
            cfg = EngineConfig.model_validate(d)
            res = analysis.analyze(cfg, ipa_table=True)
        except Exception:                                       # refused by the schema or by the model: a stop is not a pass
            continue
        ran += 1
        found += [f"{name} = {value}: {b}" for b in false_passes(cfg, res)]
    assert not found, "\n".join(found)
    assert ran > 3
