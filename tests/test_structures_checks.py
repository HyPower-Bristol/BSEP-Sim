"""Rupture relations, load split, wall sizing and the check list (structures/rupture.py, checks.py; docs/models/creep.md,
docs/models/structures-checks.md)."""
import json
import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from scipy.optimize import brentq

from bsep_sim import cli
from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.server import st_tasks, tier3
from bsep_sim.structures import checks as ck, creep as cr, rupture as ru, survival as sv

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"


def _config(**changes):
    d = io.load(DEMO).model_dump(mode="json")
    d.update(losses=None, transient=None)
    for k, v in changes.items():
        d[k] = {**d[k], **v} if isinstance(v, dict) and isinstance(d.get(k), dict) else v
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(_config())


@pytest.fixture(scope="module")
def copper():
    return analysis.analyze(_config(liner="OFHC_annealed"))


def _status(o):
    return {r["name"]: r["status"] for r in o["checklist"]["rows"]}


CREEP = "Creep rupture of the hot face"


# ---------- rupture relations ----------
def test_printed_parameters_match_their_rows():
    """The IN718 report prints (T_F + 460)(20 + log t) / 1000 beside every test. One row of table 7 disagrees in the report itself."""
    off = []
    for r in ru._rows("19720024270_IN718_sheet_creep_rupture.csv"):
        p = (r["T_F"] + 460) * (20 + math.log10(r["rupture_h"])) / 1e3
        if abs(p - r["LMP_printed_1000R"]) > 0.02:
            off.append((r["table"], r["T_F"], r["stress_ksi"]))
    assert off == [(7.0, 1100.0, 120.0)]


def test_in718_relation_against_ruptures_not_used_in_it():
    """Chen et al. 2021. Every life comes out short, none by more than the factor stated in the docs."""
    ratios = [ru.life("IN718", T, s)["hours"] / (t / 3600) for T, s, t in [a[:3] for a in cr.ANCHORS] + [(1073.15, 100e6, 172.5 * 3600)]]
    assert ratios == pytest.approx([0.69, 0.22, 0.083, 0.28], abs=0.01) and max(ratios) < 1
    f = ru._fit("IN718")
    assert f["n"] == 31 and f["stress"] == pytest.approx((137.9, 999.7), abs=0.1) and ru.spread("IN718") == pytest.approx(12.25, abs=0.05)


def test_grcop84_lines_go_through_the_printed_figures():
    """Read as base 10 the equations give the ends of the lines in Figs 3.4.5 and 3.4.6. As printed they are 1e9 too short."""
    for liner, T, s, h in (("GRCop84_HIP_powder", 773.15, 80, 25), ("GRCop84_HIP_powder", 923.15, 38, 10), ("GRCop84_HIP_powder", 1073.15, 15.8, 7.7),
                           ("GRCop84_wrought", 773.15, 148, 1.5), ("GRCop84_wrought", 923.15, 63, 1.8), ("GRCop84_wrought", 1073.15, 17.5, 31)):
        assert ru.life(liner, T, s * 1e6)["hours"] == pytest.approx(h, rel=0.2)
    assert math.exp(18.47 - 8.431 * math.log(100)) < 1e-8
    assert ru.life("GRCop84_HIP_powder", 773.15, 80e6)["hours"] == pytest.approx(10 ** (21.34 - 10.49 * math.log10(80)), rel=1e-6)


def test_narloy_relation_covers_its_tests():
    for r in ru._rows("19980201213_NARloyZ_creep_rupture.csv"):
        if not r["coated"]:
            h = ru.life("NARloyZ_wrought_STA", r["T_K"], r["stress_MPa"] * 1e6)["hours"]
            assert 1 / ru.SPREAD_NARLOY < h / r["rupture_h"] < ru.SPREAD_NARLOY


def test_outside_the_tests_is_never_inside():
    assert not ru.life("IN718", 1300.0, 200e6)["inside"] and not ru.life("IN718", 1000.0, 1100e6)["inside"]
    assert ru.life("GRCop84_wrought", 1200.0, 20e6)["hours"] is None and not ru.life("GRCop84_wrought", 900.0, 150e6)["inside"]
    for n in ("OFHC_annealed", "GRCop42_wrought_extruded", "Haynes230_wrought_solutionannealed", "CuCrZr_wrought_SAA"):
        r = ru.screen(n, 800.0, 50e6, 15.0)
        assert r["hours"] is None and r["fraction"] is None and n in r["why"]
    # below the lowest test the life there is used, which is too short
    assert ru.life("IN718", 1100.0, 1e6)["hours"] == ru.life("IN718", 1100.0, 137.9e6)["hours"]
    a = [ru.life("GRCop84_wrought", T, 60e6)["hours"] for T in (700, 773.15, 850, 923.15, 1000)]
    assert a[0] == pytest.approx(a[1]) and a[1] > a[2] > a[3] > a[4]


# ---------- primary limit ----------
def _collapse_factor(pm, pb, sy, n=20001):
    """Load factor at which a fully plastic section carries both loads, by integrating +-sy over the thickness."""
    z = (np.arange(n) + 0.5) / n - 0.5

    def carried(k):
        c = brentq(lambda q: np.where(z > q, sy, -sy).mean() - k * pm, -0.5, 0.5)             # neutral axis that balances the membrane load
        return (np.where(z > c, sy, -sy) * z).mean() - k * pb / 6                            # moment per t^2, elastic surface stress pb = 6 M / t^2
    return brentq(carried, 1e-6, 0.999 * sy / max(pm, 1e-9))


@pytest.mark.parametrize("pm, pb", [(100.0, 150.0), (150.0, 30.0), (20.0, 250.0)])
def test_reference_stress_against_a_section_integrated_through_its_thickness(pm, pb):
    k = 200.0 / ck.reference_stress(pm, pb, 200.0)
    assert k == pytest.approx(_collapse_factor(pm, pb, 200.0), rel=2e-3)


def test_reference_stress_by_hand():
    assert ck.reference_stress(100.0, 150.0, 200.0) == pytest.approx(200 / 1.23607, rel=1e-5)
    assert ck.reference_stress(120.0, 0.0, 200.0) == pytest.approx(120.0) and ck.reference_stress(0.0, 300.0, 200.0) == pytest.approx(200.0)
    assert ck.reference_stress(0.0, 0.0, 200.0) == 0.0


def test_load_split_of_the_demo(res):
    o = res.survival
    rows = {(r["member"], r["governs"]): r for r in o["load_split"]["rows"]}
    liner = rows["liner", "temperature"]
    s = min(sv.sections(res), key=lambda q: abs(q.x - liner["x"]))
    assert liner["pb"] == pytest.approx((s.pc - s.pg) * s.l ** 2 / (2 * s.t ** 2))
    A = s.t_co + s.h * s.land / (s.l + s.land)
    p_amb = res.config.operating.p_amb
    assert liner["pm"] == pytest.approx(((s.pc - s.pg) * s.l / (s.l + s.land) * s.h + (s.pg - p_amb) * s.r) / A)
    # thermal stress dwarfs the pressure stress, and the range agrees with the hot-face Melan ratio of the yield screen
    assert liner["secondary"] > 50 * liner["reference"] and liner["region"] == "P"
    assert liner["range_use"] == pytest.approx(res.summary["max_melan_hot"], rel=0.03)
    # the closeout pulls where the liner is pushed: the restraint forces of the three members add up to nothing
    P = sv.Props(res.config)
    q = min(sv.sections(res), key=lambda w: abs(w.x - rows["closeout", "pressure"]["x"]))
    assert rows["closeout", "pressure"]["restraint"] > 0 > liner["restraint"] and P.Sy(q.Tb) == pytest.approx(rows["closeout", "pressure"]["sy"])


# ---------- sizing ----------
def test_sized_closeout_just_passes(res):
    """A closeout of the thickness that sizing() asks for has a margin of zero in the survival check."""
    o = res.survival
    need = {r["criterion"]: r for r in o["sizing"]}
    hoop = need["hoop at burst"]
    P, secs = sv.Props(res.config), sv.sections(res)
    s = min(secs, key=lambda q: abs(q.x - hoop["x"]))
    assert hoop["needed"] == pytest.approx(o["burst_pressure"] * (s.r + s.t + s.h) / (P.Su(s.Tb) - o["burst_pressure"] / 2)) == pytest.approx(0.459e-3, abs=1e-6)
    for q in secs:
        q.t_co = max(r["needed"] for r in o["sizing"])
    pb = sv.proof_burst(secs, P, meop=o["meop"], proof_f=o["proof_factor"], burst_f=o["burst_factor"], p_amb=res.config.operating.p_amb, T_start=293.15)
    worst = min(pb[k][w]["MS"] for k in ("closeout_hoop", "closeout_panel") for w in ("proof", "burst"))
    assert worst == pytest.approx(0.0, abs=2e-3)
    assert all(r["ok"] for r in o["sizing"])


# ---------- the check list ----------
JACKET = ["Maximum expected pressure covers the running jacket", "Jacket and closeout at proof pressure", "Jacket and closeout at burst pressure"]
BUCKLING = ["Liner buckling between the ribs", "Liner buckling as a ring held by the ribs"]
WALL = ["Collapse of the wall while firing, pressure stress", "Shakedown, thermal and pressure stress", "Ratcheting, Bree diagram"]
MANIFOLD = ["Inlet manifold at proof and burst", "Outlet manifold at proof and burst"]
JOINTS = ["Flange bolts at proof and burst", "Flange stays closed at proof pressure", "Injector plate at proof pressure", "Injector plate at burst pressure", "Propellant dome at proof pressure",
          "Propellant dome at burst pressure"]
FACTORS = "Proof and burst factors"
SUPPLY = "Maximum expected pressure covers the supply"
LCF, SURGE = "Low-cycle fatigue", "Pressure surge when a valve closes"
FLANGE = dict(seal_diameter=0.08, n_bolts=12, bolt_stress_area=20.1e-6, bolt_proof_strength=640e6, bolt_uts=800e6)
FIRES = dict(n_fires=3, burn_time=5.0)


def _run(**structures):
    return analysis.analyze(_config(structures=structures))


def _why(o, name):
    return next(r for r in o["checklist"]["rows"] if r["name"] == name)["why"]


def test_what_did_not_run_is_named(res):
    o = res.survival
    st = _status(o)
    assert set(st) == {FACTORS, SUPPLY, *JACKET, *BUCKLING, *WALL, *MANIFOLD, *JOINTS, CREEP, LCF, SURGE}
    for n in (*MANIFOLD, *JOINTS, CREEP, LCF, SURGE):
        assert st[n] == ck.NOT and n in o["checklist"]["not_checked"] and _why(o, n)
    assert all(st[n] == ck.PASS for n in (FACTORS, SUPPLY, *JACKET, *BUCKLING, WALL[0]))
    assert st[WALL[2]] == ck.NOT and "restraint of the closeout" in _why(o, WALL[2])                         # with the wall of the run alone it passed
    assert st[WALL[1]] == ck.FAIL and o["checklist"]["verdict"] == ck.FAIL
    assert any(f.startswith("SURVIVAL: NOT CHECKED: inlet manifold") for f in res.flags)


def test_blank_fires_or_burn_time_leave_creep_unchecked(res):
    """The value is still shown, for the 3 fires of 5 s that it assumes."""
    row = next(r for r in res.survival["checklist"]["rows"] if r["name"] == CREEP)
    assert row["value"] > 0 and "structures.n_fires, structures.burn_time" in row["why"] and "3 fires of 5 s" in row["why"]
    for one in (dict(n_fires=3), dict(burn_time=5.0)):
        assert _status(_run(**one).survival)[CREEP] == ck.NOT
    o = _run(**FIRES).survival                                                                              # the run gives 1163 K, inside the tests, and the wall section 1191 K
    assert _status(o)[CREEP] == ck.NOT and "above the hottest rupture tests, 1173 K" in _why(o, CREEP)
    o = analysis.analyze(_config(structures=FIRES, operating=dict(of=1.16))).survival
    assert _status(o)[CREEP] == ck.PASS


def test_flange_needs_its_seal_load_and_preload():
    """72 bar on an 80 mm seal: 36.19 kN. Per bolt at proof 225.1 MPa and at burst 375.1 MPa, so the least margin is 800 / 375.1 - 1 = 1.13."""
    o = _run(flange=FLANGE).survival
    st = _status(o)
    assert st[JOINTS[0]] == st[JOINTS[1]] == ck.NOT and "gasket_load" in _why(o, JOINTS[0]) and "preload_stress" in _why(o, JOINTS[1])
    o = _run(flange=dict(FLANGE, gasket_load=0.0, preload_stress=400e6)).survival
    rows = {r["name"]: r for r in o["checklist"]["rows"]}
    assert rows[JOINTS[0]]["status"] == ck.PASS and rows[JOINTS[0]]["value"] == pytest.approx(800e6 / (2.5 * 72e5 * math.pi / 4 * 0.08 ** 2 / 12 / 20.1e-6) - 1)
    assert rows[JOINTS[1]]["status"] == ck.PASS and rows[JOINTS[1]]["value"] == pytest.approx(400e6 / (1.5 * 72e5 * math.pi / 4 * 0.08 ** 2 / 12 / 20.1e-6) - 1)
    weak = _status(_run(flange=dict(FLANGE, n_bolts=3)).survival)
    assert weak[JOINTS[0]] == ck.FAIL                                                                   # a seal load could only make it worse


def test_injector_plate_needs_its_temperature_and_material():
    plate = dict(radius=0.035, thickness=4e-3, edge="clamped", ligament_efficiency=1.0)
    for given in ({}, dict(T=600.0), dict(material="IN718")):
        o = _run(injector_plate=dict(plate, **given)).survival
        assert _status(o)[JOINTS[2]] == ck.NOT and "not given" in _why(o, JOINTS[2])
    full = lambda **k: _status(_run(injector_plate=dict(plate, **k)).survival)[JOINTS[2]]                     # noqa: E731
    # 3 p a^2 / (4 t^2) at 90 bar: 517 MPa. IN718 yields at 1157 cold, annealed copper at 53
    assert full(T=293.15, material="IN718_wrought_Haynes") == ck.PASS and full(T=293.15, material="OFHC_annealed") == ck.FAIL
    assert full(T=1400.0, material="IN718_wrought_Haynes") in (ck.NOT, ck.FAIL)
    o = _run(injector_plate=dict(plate, T=600.0, material="GRCop42_LPBF_HIP")).survival
    assert _status(o)[JOINTS[2]] == ck.NOT and "no data" in _why(o, JOINTS[2]) and _status(o)[JACKET[1]] == ck.PASS


def test_expected_pressure_below_the_running_pressure_fails(res):
    assert res.survival["running_pressure"] == pytest.approx(54.4e5, rel=0.01)
    assert _status(_run(meop_g=50e5).survival)[JACKET[0]] == ck.FAIL


def test_manifold_of_one_circuit_does_not_pass_for_two(res):
    ok = dict(proof=dict(MS=2.0), burst=dict(MS=2.0))
    o = dict(res.survival, proof_burst={**res.survival["proof_burst"], "c0_inlet_header": ok, "c0_outlet_header": ok})
    assert all(_status(dict(checklist=ck.checklist(o, res)))[n] == ck.PASS for n in MANIFOLD)

    class Two:
        config, summary, circuits, contour = res.config, res.summary, res.circuits * 2, res.contour
    assert all(_status(dict(checklist=ck.checklist(o, Two)))[n] == ck.NOT for n in MANIFOLD)


@pytest.mark.parametrize("group, names", [("proof", [JACKET[1]]), ("burst", [JACKET[2]]), ("buckling", BUCKLING), ("wall", [WALL[0]])])
def test_a_property_outside_its_data_never_gives_a_pass(res, group, names):
    o = dict(res.survival, beyond=dict(res.survival["beyond"], **{group: ["yield strength"]}))
    c = ck.checklist(o, res)
    st = _status(dict(checklist=c))
    for n in names:
        assert _status(res.survival)[n] == ck.PASS and st[n] == ck.NOT and "yield strength used outside the data" in _why(dict(checklist=c), n)
    assert st[WALL[1]] == ck.FAIL                                                                        # a failure stays one


def test_no_number_is_not_a_pass(res):
    nan = float("nan")
    s = res.survival
    pb = {k: dict(proof=dict(v["proof"], MS=nan), burst=dict(v["burst"], MS=nan)) for k, v in list(s["proof_burst"].items())[:1]}
    b = {k: dict(v, ring_on_ties=(nan, 0.0, {})) for k, v in list(s["buckling"].items())[:1]}
    o = dict(s, proof_burst={**s["proof_burst"], **pb}, buckling={**s["buckling"], **b}, load_split=dict(s["load_split"], worst_primary=nan, worst_range=nan),
             creep=dict(s["creep"], blank=[], liner_screen=dict(s["creep"]["liner_screen"], fraction=nan)))
    st = _status(dict(checklist=ck.checklist(o, res)))
    assert all(st[n] == ck.NOT for n in (JACKET[1], JACKET[2], BUCKLING[1], *WALL, CREEP)) and st[BUCKLING[0]] == ck.PASS


def test_every_strength_beyond_its_data_is_tracked():
    """Expansion and modulus of the named IN718 tables count too, not only yield and tensile strength."""
    P = sv.Props(_config())
    P.Sy(293.15), P.Su(1200.0), P.E(1100.0), P.strain(1100.0)
    assert P.take() == []
    P.Sy(1300.0), P.Su(1300.0), P.E(1400.0), P.strain(1200.0)
    assert P.take() == ["Young's modulus", "tensile strength", "thermal expansion", "yield strength"] and P.take() == []


def test_printed_metal_is_not_passed_on_wrought_data():
    o = _run(printed="lpbf_AB_Li2024", **FIRES).survival
    st = _status(o)
    assert st[CREEP] == ck.NOT and "printed" in _why(o, CREEP) and "printed strength ratio" in o["beyond"]["wall"] and st[WALL[0]] == ck.NOT


class _Life:
    """An engine result with a given fatigue life, for the verdict alone."""
    def __init__(self, life, T, liner="IN718", beyond=0.0, **structures):
        self.config = _config(liner=liner, structures=structures)
        self.summary = dict(min_life=life, T_wg_max=T, structures_beyond_data=beyond)


@pytest.mark.parametrize("want, kw", [
    (ck.PASS, dict(life=500.0, T=900.0, required_cycles=10)), (ck.FAIL, dict(life=5.0, T=900.0, required_cycles=10)), (ck.FAIL, dict(life=5.0, T=1163.0, required_cycles=10)),
    (ck.NOT, dict(life=500.0, T=1163.0, required_cycles=10)), (ck.NOT, dict(life=500.0, T=900.0)), (ck.NOT, dict(life=float("nan"), T=900.0, required_cycles=10)),
    (ck.NOT, dict(life=500.0, T=900.0, required_cycles=10, printed="lpbf_STDA_Li2024")), (ck.NOT, dict(life=500.0, T=900.0, required_cycles=10, liner="GRCop84_wrought")),
    (ck.NOT, dict(life=500.0, T=900.0, required_cycles=10, beyond=1.0)), (ck.NOT, dict(life=500.0, T=None, required_cycles=10))])
def test_fatigue_verdict(want, kw):
    row = ck.fatigue_row(_Life(**kw))
    assert row["status"] == want and (want != ck.NOT or row["why"])


def test_the_larger_number_of_fires_counts():
    """The case of the review: 1 required cycle and 100000 fires against a life of 90886."""
    assert ck.fatigue_row(_Life(90886.0, 900.0, required_cycles=1, n_fires=100_000))["status"] == ck.FAIL
    assert ck.fatigue_row(_Life(90886.0, 900.0, required_cycles=100_000, n_fires=1))["status"] == ck.FAIL
    assert ck.fatigue_row(_Life(90886.0, 900.0, required_cycles=1, n_fires=90_000))["status"] == ck.PASS
    creep = _run(required_cycles=50, n_fires=3, burn_time=5.0).survival["creep"]
    assert creep["n_fires"] == 50 and creep["blank"] == []


@pytest.mark.parametrize("scale, printed", [(0.5, "lpbf_STDA_Li2024"), (1.0, "wrought")])
def test_report_and_datasheet_repeat_the_fatigue_verdict(scale, printed):
    """The two cases of the review: printed metal on a wall below 1033 K, and wrought metal at 1163 K, with a life above the 5 fires needed."""
    from bsep_sim.report import datasheet
    cfg = _config(structures=dict(RA_pct=30.0, required_cycles=5, printed=printed), gas_side=dict(scale=scale))
    r = analysis.analyze(cfg)
    T = r.summary["T_wg_max"]
    assert (T < 1033 if scale < 1 else T > 1033) and r.summary["min_life"] > 5
    row = next(q for q in r.survival["checklist"]["rows"] if q["name"] == LCF)
    assert row["status"] == ck.NOT and row["value"] > 5
    assert _report(r)["Wall LCF life"][3] == "NOT CHECKED"
    sheet = next(q for q in datasheet.build(cfg, res=r, bare=r).rows if q.quantity == "Wall LCF life, minimum")
    assert sheet.check == "NOT CHECKED"
    assert tier3.TASKS["stress"](cfg, {}, tier3.Ctx())["fatigue"]["status"] == ck.NOT


def test_pages_read_the_fatigue_verdict_of_the_server():
    """No page compares a life with a requirement by itself."""
    for f in ("cae/js/st_structure.js", "cae/js/br_structure.js", "cae/js/results.js", "cae/js/fix5.js", "js/shell.js", "js/p_design.js"):
        s = (ROOT / "bsep_sim/web" / f).read_text(encoding="utf-8")
        assert "fatigue" in s and "min_life >= " not in s and "min_life < " not in s, f


def test_creep_below_the_coolest_test_is_not_inside():
    for liner, T in (("IN718", 700.0), ("NARloyZ_wrought_STA", 600.0), ("GRCop84_wrought", 600.0)):
        r = ru.life(liner, T, 50e6)
        assert not r["inside"] and "below the coolest rupture tests" in r["why"]
    assert ru.life("IN718", 900.0, 500e6)["inside"]


@pytest.mark.parametrize("change", [dict(proof_factor=0.5), dict(burst_factor=0.9)])
def test_factors_below_one_fail(change):
    o = _run(**change).survival
    assert _status(o)[FACTORS] == ck.FAIL and "below the" in _why(o, FACTORS)


def test_factors_below_the_standard_are_said(res):
    o = _run(proof_factor=1.25).survival
    assert _status(o)[FACTORS] == ck.PASS and "proof 1.25 is below the 1.5" in _why(o, FACTORS) and _why(res.survival, FACTORS) == ""


def test_infinity_is_not_a_result():
    for v in (float("inf"), float("-inf"), float("nan"), None):
        assert ck.status(True, value=v)[0] == ck.NOT and ck._margin("x", v, "g")["status"] == ck.NOT and ck._margin("x", v, "g")["value"] is None


def test_copper_does_not_pass_on_in718_data(copper):
    """Annealed copper has no rupture test here, and its wall is hotter than its strength data."""
    o = copper.survival
    st, row = _status(o), next(r for r in o["checklist"]["rows"] if r["name"] == CREEP)
    assert st[CREEP] == ck.NOT and row["value"] is None and "OFHC_annealed" in row["why"]
    assert not {JACKET[2], *BUCKLING, *WALL} & {n for n, v in st.items() if v == ck.PASS} and o["checklist"]["verdict"] != ck.PASS
    assert all(r["liner"]["fraction"] is None for r in o["creep"]["rows"])


def test_creep_verdicts():
    base = dict(fraction=0.01, inside=True, why="", spread=12.0)
    row = lambda **k: ck.creep_row(dict(liner_screen=dict(base, **k)))["status"]                                  # noqa: E731
    assert row() == ck.PASS and row(fraction=0.1) == ck.FAIL and row(fraction=1.2) == ck.FAIL
    assert row(inside=False, why="hot") == ck.NOT and row(fraction=None, inside=False, why="none") == ck.NOT


def test_sizing_is_not_passed_on_missing_strength(res, copper):
    assert all(r["ok"] is True and r["why"] == "" for r in res.survival["sizing"])
    P, secs = sv.Props(copper.config), sv.sections(copper)
    for s in secs:
        s.meop, s.Tb, s.t_co = 60e5, 900.0, 20e-3                                       # thick enough, and hotter than the strength data of annealed copper
    rows = {r["criterion"]: r for r in ck.sizing(secs, P, copper, meop=60e5, factors=(1.5, 2.5, 4.0), T_start=293.15)}
    assert rows["hoop at burst"]["ok"] is None and "tensile strength" in rows["hoop at burst"]["why"] and rows["hoop at proof, first yield"]["ok"] is True
    for s in secs:
        s.t_co = 1e-4
    assert all(r["ok"] is False for r in ck.sizing(secs, P, copper, meop=60e5, factors=(1.5, 2.5, 4.0), T_start=293.15) if "hoop" in r["criterion"])


def test_verdicts():
    row = lambda s: ck._row("x", s)                                                                              # noqa: E731
    assert ck.summarise([row(ck.PASS)])["verdict"] == ck.PASS and ck.summarise([row(ck.PASS), row(ck.NOT)])["verdict"] == "INCOMPLETE"
    assert ck.summarise([row(ck.NOT), row(ck.FAIL)])["verdict"] == ck.FAIL and ck.not_run("why")["verdict"] == ck.NOT


# ---------- server, command line, page ----------
def test_server_gives_a_status_with_every_margin():
    d = st_tasks.TASKS["survival"](_config(liner="OFHC_annealed"), {}, tier3.Ctx())
    row = next(r for r in d["checklist"]["rows"] if r["name"] == CREEP)
    assert d["assessed"] and row["status"] == ck.NOT and len(d["load_split"]["rows"]) == 6 and d["sizing"]
    assert set(d["creep"]["fraction_liner"]) == {None}
    hot = [m["burst"] for m in d["members"]] + [c for b in d["buckling"].values() for c in b.values()]
    assert d["beyond"]["burst"] and d["beyond"]["buckling"] and all(c["status"] in (ck.NOT, ck.FAIL) for c in hot)
    assert all((c["status"] == ck.FAIL) == (c["MS"] < 0) for c in hot)


def test_checks_that_cannot_run_read_not_checked_everywhere(tmp_path, capsys):
    cfg = _config(liner="GRCop42_LPBF_HIP")                                                                     # no strength is held
    d = st_tasks.TASKS["survival"](cfg, {}, tier3.Ctx())
    assert not d["assessed"] and d["checklist"]["verdict"] == ck.NOT and d["checklist"]["not_checked"]
    f, out = tmp_path / "c.yaml", tmp_path / "o.json"
    f.write_text(json.dumps(cfg.model_dump(mode="json")), encoding="utf-8")
    assert cli.main(["checks", str(f), "-o", str(out)]) == 1 and "NOT CHECKED" in capsys.readouterr().out
    assert json.loads(out.read_text(encoding="utf-8"))["checklist"]["verdict"] == ck.NOT


def test_command_line(tmp_path, capsys):
    out = tmp_path / "checks.json"
    assert cli.main(["checks", str(DEMO), "-o", str(out)]) == 3                                          # a failed check, as in the other commands
    text = capsys.readouterr().out
    assert "pressure parts: FAIL" in text and "NOT CHECKED Injector plate" in text and "NOT CHECKED Creep" in text
    assert json.loads(out.read_text(encoding="utf-8"))["checklist"]["verdict"] == ck.FAIL


def test_yield_screen_on_properties_outside_their_data_is_marked(res, copper):
    assert res.summary.get("structures_beyond_data", 0.0) == 0.0 and copper.summary["structures_beyond_data"] > 0


def test_page_takes_every_result_from_the_check_list():
    s = (ROOT / "bsep_sim/web/cae/js/st_structure.js").read_text(encoding="utf-8")
    assert "sv.checklist.rows" in s and "'NOT CHECKED': 'idle'" in s and "sv.load_split.rows" in s and "sv.sizing.map" in s
    for raw in ("min_MS_proof >= 0", "min_MS_burst >= 0", ".MS < 0 ?", "MS) >= 0"):
        assert raw not in s, raw


# ---------- every failure reaches the stage and the reports ----------
WEAK = dict(flange=dict(seal_diameter=0.12, n_bolts=2, bolt_stress_area=5e-6, bolt_proof_strength=640e6, bolt_uts=800e6, gasket_load=0.0, preload_stress=400e6),
            injector_plate=dict(radius=0.05, thickness=0.5e-3, T=293.15, material="IN718_wrought_Haynes"))


@pytest.fixture(scope="module")
def weak():
    """The case of issue 276: two small bolts and a thin plate, both far too weak."""
    return _run(**WEAK)


def _stage(tasks):
    """(status, text) of the Structure stage in the app, from the results its tasks give."""
    import shutil
    import subprocess
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed")
    js = ROOT / "bsep_sim/web/cae/js"
    code = f"""const S=require({json.dumps(str(js / 'state.js'))}),F=require({json.dumps(str(js / 'fix5.js'))});const t={json.dumps(tasks)};
const cfg={{liner:'IN718',cooling:[{{coolant:'IPA',n_channels:9}}],operating:{{}},chamber:{{eps:9}},injector:{{}},feed:{{}},structures:{{}}}},t1={{within_limits:true,limits:[]}},t2={{summary:{{T_wg_max:1}}}};
const o=S.computeState({{cfg,valid:{{ok:true}},t1,t2,stress:t.stress,ran:{{}},sig:{{}},materials:[],reasons:F.reasons({{t1,t2,stress:t.stress,surv:t.surv}})}}).stages.structure;
console.log(JSON.stringify([o.status,o.why]));"""
    r = subprocess.run([node, "-e", code], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _report(res):
    """{check: row} of the check table in the engine report."""
    from types import SimpleNamespace

    from bsep_sim.report import document
    return {r[0]: r for r in document.checks(SimpleNamespace(cfg=res.config, res=res, band=None, run=None, stress=None, injector=None, registry=[]))}


GOOD = dict(summary=dict(min_sf_yield=1.5, max_melan_hot=0.5, max_shakedown_ratio=0.5, structures_ok=1.0), conditions={})


@pytest.mark.parametrize("name", [*JACKET, *BUCKLING, *WALL, *MANIFOLD, *JOINTS, CREEP, LCF])
def test_any_failed_check_fails_the_stage_and_is_named(name):
    rows = [ck._row(name, ck.FAIL, -0.5, "margin at least 0"), ck._row(SURGE, ck.NOT, why="x")]
    status, why = _stage(dict(stress=GOOD, surv=dict(assessed=True, checklist=ck.summarise(rows))))
    assert status == "fail" and name[1:] in why and "-0.50" in why.replace("\u2212", "-")


def test_many_failures_are_all_named_beside_others():
    names = [*JACKET, *WALL, *JOINTS]
    bad = dict(summary=dict(GOOD["summary"], min_sf_yield=0.5, min_life=1.0), conditions=dict(required_sf_yield=1.0, required_cycles=5))
    status, why = _stage(dict(stress=bad, surv=dict(assessed=True, checklist=ck.summarise([ck._row(n, ck.FAIL) for n in names]))))
    assert status == "fail" and all(n[1:] in why for n in names)


def test_no_survival_result_is_not_a_pass():
    for surv in (None, dict(assessed=False, why="no MEOP", checklist=ck.not_run("no MEOP"))):
        status, why = _stage(dict(stress=GOOD, surv=surv))
        assert status == "warn" and "NOT CHECKED" in why
    every = ck.summarise([ck._row(n, ck.PASS) for n in JACKET])
    assert _stage(dict(stress=GOOD, surv=dict(assessed=True, checklist=every)))[0] == "pass"


def test_weak_bolts_and_plate_are_named_in_flags_report_and_datasheet(weak):
    """Issue 276. At proof and burst the margins are lower than the two of the issue, which were taken at the expected pressure."""
    rows = {r["name"]: r for r in weak.survival["checklist"]["rows"]}
    assert weak.survival["optional"]["flange"]["MS_uts"] < -0.8 and rows[JOINTS[0]]["value"] < -0.9 and rows[JOINTS[2]]["value"] < -0.97
    assert rows[JOINTS[0]]["status"] == rows[JOINTS[2]]["status"] == ck.FAIL
    flag = next(f for f in weak.flags if f.startswith("SURVIVAL: FAIL"))
    assert "flange bolts" in flag and "injector plate" in flag
    table = _report(weak)
    for n in (JOINTS[0], JOINTS[2]):
        assert table[n][3] == "FAIL"
    assert table[SURGE][3] == table[MANIFOLD[0]][3] == "NOT CHECKED"
    from bsep_sim.report import datasheet
    row = next(r for r in datasheet.build(weak.config, res=weak, bare=weak).rows if r.quantity == "Pressure-part checks")
    assert row.check == "OUTSIDE" and all(n in row.source for n in (JOINTS[0], JOINTS[2])) and "not checked" in row.value


# ---------- review of 2026-12-22 ----------
def _two_circuits(ox_first, **feed):
    """IPA round the chamber, LOX round the nozzle."""
    d = _config(liner="Haynes282_wrought_twostepaged", structures=dict(closeout_thickness=1.5e-3, meop_g=None)).model_dump(mode="json")
    ipa = dict(d["cooling"][0], x_to="throat")
    lox = dict(d["cooling"][0], coolant="LOX", x_from="throat", x_to="exit", T_in=95.0, p_in=6.8e6)
    d.update(cooling=[lox, ipa] if ox_first else [ipa, lox], feed=dict(d["feed"], **feed))
    return analysis.analyze(EngineConfig.model_validate(d))


@pytest.mark.parametrize("ox_first", [True, False])
def test_each_circuit_is_held_to_the_pressure_of_its_own_feed(ox_first):
    """An oxidiser jacket behind a 500 bar tank passed proof at 1.5 times the fuel pressure."""
    o = _two_circuits(ox_first, p_ox_delivery=5e7).survival
    st, amb = _status(o), 101325.0
    assert o["meop"] == pytest.approx(5e7 - amb, rel=1e-3) and o["meop_basis"] == "feed.p_ox_delivery - ambient"
    assert st[JACKET[1]] == ck.FAIL and o["proof_burst"]["closeout_hoop"]["proof"]["x"] > 0
    assert o["trapped"]["heating_to_reach"]["MEOP"] > 0                                              # of the fuel circuit alone
    low = _two_circuits(ox_first).survival
    assert _status(low)[JACKET[0]] == ck.PASS and low["min_MS_proof"] > o["min_MS_proof"]


def test_a_circuit_without_a_tank_needs_its_pressure_given():
    d = _config(cooling=[dict(_config().model_dump(mode="json")["cooling"][0], coolant="WATER", p_in=6e6, mdot=0.8)], structures=dict(meop_g=None))
    assert "no propellant tank feeds the WATER circuit" in _why(dict(checklist=ck.of(analysis.analyze(d))), "Pressure-part checks")


def test_bolts_tightened_past_their_proof_strength_fail():
    f = dict(seal_diameter=0.08, n_bolts=12, bolt_stress_area=36.6e-6, bolt_proof_strength=8e8, bolt_uts=1e9, gasket_load=0.0)
    o = _run(flange=dict(f, preload_stress=5e9)).survival
    assert _status(o)["Flange bolts at proof and burst"] == ck.FAIL and "preload" in _why(o, "Flange bolts at proof and burst")
    assert _status(_run(flange=dict(f, preload_stress=5e8)).survival)["Flange bolts at proof and burst"] == ck.PASS


def test_the_missing_input_is_the_reason_given():
    r = analysis.analyze(_config(liner="GRCop84_wrought", structures=dict(closeout_thickness=None)))
    assert _why(dict(checklist=ck.of(r)), "Pressure-part checks") == "not given: structures.closeout_thickness"


def test_a_pressure_no_wall_can_hold_fails():
    o = _run(meop_g=2e9).survival
    assert _status(o)[JACKET[1]] == ck.FAIL
    hoop = next(r for r in o["sizing"] if r["criterion"] == "hoop at proof, first yield")
    assert hoop["ok"] is False and hoop["needed"] is None and "no wall holds" in hoop["why"]


@pytest.mark.parametrize("field, names", [("pg", [JACKET[2], BUCKLING[0], WALL[0], WALL[2]]), ("Twg", [BUCKLING[0], *WALL, CREEP]), ("pc", [JACKET[0], BUCKLING[0], WALL[0]])])
def test_one_station_without_a_number_is_not_passed_over(field, names, monkeypatch):
    """min() and max() skip a value that is no number, so every other station spoke for it."""
    real = sv.sections

    def broken(r):
        secs = real(r)
        setattr(secs[50], field, float("nan"))
        return secs
    monkeypatch.setattr(sv, "sections", broken)
    st = _status(_run(n_fires=3, burn_time=5.0).survival)
    assert {n: st[n] for n in names} == dict.fromkeys(names, ck.NOT)


def test_wall_without_a_jacket_is_named(res):
    assert ck.uncooled(res) == []
    d = _config().model_dump(mode="json")
    d["cooling"][0]["x_to"] = "throat"
    r = analysis.analyze(EngineConfig.model_validate(d))
    assert "no check covers x 0 to 59 mm" in _why(r.survival, "Wall outside the cooling jacket")


def test_printed_conditions_carry_their_verdicts():
    out = st_tasks.TASKS["survival_printed"](_config(structures=dict(n_fires=3, burn_time=5.0)), {}, tier3.Ctx())
    rows = {r["condition"]: {c["name"]: c["status"] for c in r["checklist"]} for r in out["rows"] if "error" not in r}
    assert rows["wrought"][JACKET[2]] == ck.PASS and rows["lpbf_AB_Li2024"][JACKET[2]] == ck.NOT
    held = _run(n_fires=3, burn_time=5.0).survival["creep"]["liner_screen"]["fraction"]
    assert next(r for r in out["rows"] if r["condition"] == "wrought")["creep_hotface"] == pytest.approx(held, rel=0.02)          # the page uses the quick march


def test_engine_flags_name_the_rupture_data_that_are_held(copper):
    assert any(f.startswith("STRUCTURES: creep, rupture and LCF data: none held for OFHC_annealed") for f in copper.flags)
    assert any(f.startswith("STRUCTURES: LCF data: none held for GRCop84_wrought") for f in analysis.analyze(_config(liner="GRCop84_wrought")).flags)


# --- wrong or silent verdicts found in review ---------------------------------------------------------------------------

JOINT = dict(label="injector to chamber", bore=0.062, seal_diameter=0.070, bolt_circle=0.085, outer_diameter=0.100, thickness=0.02, bolt="M8", n_bolts=16, bolt_yield=9e8, bolt_uts=1.1e9, gasket_load=0.0)


def reviewed(structures=None, cooling=None, of=0.9, **top):
    """The demo engine with the IN718 table that has a reduction of area, 3 fires of 5 s, at a mixture ratio where the wall stays in every table."""
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(transient=None, losses=None, injector=None, liner="IN718", **top)
    d["operating"]["of"] = of
    d["cooling"][0].update(n_stations=40, **(cooling or {}))
    d["structures"].update(dict(tensile_condition="wrought_SM_T19", expansion_condition="wrought_SM_T5", modulus_condition="wrought_SM_T4", required_cycles=3, n_fires=3, burn_time=5.0), **(structures or {}))
    return EngineConfig.model_validate(d)


def named(res):
    return {r["name"]: r for r in ck.of(res)["rows"]}


def test_a_station_that_fails_in_creep_is_not_hidden_by_one_that_is_open():
    """At O/F 1.05 the hottest station uses 17 % of its life, twice the whole life with the spread of the tests. A cool station outside the tests stood in the row in its place."""
    r = analysis.analyze(reviewed(of=1.05))
    top = max(r.survival["creep"]["rows"], key=lambda q: q["liner"]["fraction"])["liner"]
    row = named(r)["Creep rupture of the hot face"]
    assert top["inside"] and top["fraction"] < 1 < top["fraction"] * top["spread"]
    assert row["status"] == ck.FAIL and row["value"] == pytest.approx(top["fraction"])


def test_each_leg_keeps_its_own_coolant_in_the_flaw_check():
    """Two legs stand at the same x. The cold leg got the coolant temperature of the warm one, so its strain read up to 18 % low."""
    from bsep_sim.structures import allowables as al, crack
    r = analysis.analyze(reviewed(dict(flaw=dict(depth=1e-4)), dict(layout="up_and_back")))
    legs = [leg for c in r.circuits for leg in c["legs"]]
    x, Tw, Tb = (np.concatenate([np.asarray(getattr(q, k), float) for q in legs]) for k in ("x", "T_wg", "T_b"))
    e = lambda T: al.thermal_strain(float(T), True, "wrought_SM_T5")          # noqa: E731
    rows = crack.assess(r)["rows"]
    assert len(legs) == 2 and len(rows) == len(x) and max(abs(Tb[:40] - Tb[40:][::-1])) > 20
    assert [q["strain"] for q in rows] == pytest.approx([abs(e(a) - e(b)) for a, b in zip(Tw, Tb)])


def test_the_ratchet_run_takes_the_hottest_of_two_circuits():
    from bsep_sim.structures import ratchet
    d = reviewed().model_dump()
    k = d["cooling"][0]
    d["cooling"] = [dict(k, x_from=0.0, x_to="exit"), dict(k, x_from="injector", x_to=0.0)]
    r = analysis.analyze(EngineConfig.model_validate(d))
    top = [max(leg.T_wg) for c in r.circuits for leg in c["legs"]]
    assert top[1] > top[0] + 5 and ratchet.section(r)[0] == pytest.approx(top[1])


def test_a_joint_that_fails_reaches_the_check_list_the_report_and_the_datasheet():
    from types import SimpleNamespace
    from bsep_sim.report import datasheet, document
    c = reviewed(dict(joints=[dict(JOINT, bolt="M3", n_bolts=4, thickness=0.002)]))
    r = analysis.analyze(c)
    row = named(r)["Joint, injector to chamber"]
    assert row["status"] == ck.FAIL and row["value"] < 0 and "bolt, yield" in row["why"] and ck.of(r)["verdict"] == ck.FAIL
    assert next(v for v in datasheet.build(c, res=r).rows if v.quantity == "Pressure-part checks").check == "OUTSIDE"
    d = SimpleNamespace(res=r, cfg=c, injector=None, registry=None, stress=None, band=None, run=None)
    assert next(v for v in document.checks(d) if v[0] == "Joint, injector to chamber")[3] == "FAIL"
    cold = analysis.analyze(c, run_regen=False)                                        # without a jacket result the joint is still named
    assert ck.of(cold)["verdict"] == ck.FAIL and "Joint, injector to chamber" in ck.of(cold)["failed"]


def test_a_flaw_that_grows_through_the_wall_reaches_the_check_list():
    r = analysis.analyze(reviewed(dict(flaw=dict(depth=6e-4), n_fires=100000)))
    row = named(r)["Flaw in the hot wall"]
    assert row["status"] == ck.FAIL and row["value"] < 100000 and any(f.startswith("SURVIVAL: FAIL") and "flaw in the hot wall" in f for f in r.flags)
    r = analysis.analyze(reviewed(dict(print_strain=dict(strain=-0.003, tolerance=1e-4))))
    assert named(r)["Print distortion"]["status"] == ck.NOT and "Flaw in the hot wall" not in named(r)


def test_a_hot_bolt_has_the_strength_of_a_hot_bolt():
    """The bolt strengths are those of a cold bolt. At 1150 K the bolts passed with them."""
    from bsep_sim.materials import registry
    from bsep_sim.structures import joints
    q = {T: {v["id"]: v for v in analysis.analyze(reviewed(dict(joints=[dict(JOINT, T_flange=T, T_bolt=T)])), run_regen=False).joints[0]["rows"]} for T in (None, 900.0, 1150.0, 1400.0)}
    m = registry.get("IN718")
    for T in (900.0, 1150.0):
        assert q[T]["bolt_yield"]["limit"] / q[None]["bolt_yield"]["limit"] == pytest.approx(m.value("yield", T) / m.value("yield", 293.15), rel=1e-6)
    assert q[900.0]["bolt_yield"]["status"] == joints.PASS and q[1150.0]["bolt_yield"]["status"] == q[1150.0]["bolt_ultimate"]["status"] == joints.FAIL
    assert joints._warm(registry, "IN718", 1400.0, 293.15)[2] and joints._warm(registry, "IN718", None, 293.15) == (1.0, 1.0, "")


def test_fatigue_reads_the_hottest_metal_the_wall_screen_used():
    r = analysis.analyze(reviewed())
    assert ck.fatigue_row(r)["status"] == ck.PASS
    r.summary["structures_T_hot_max"] = 1050.0                                         # what the 2-D wall section gives where the run says 931 K
    assert ck.fatigue_row(r)["status"] == ck.NOT and "1050 K, above the hottest fatigue test" in ck.fatigue_row(r)["why"]
