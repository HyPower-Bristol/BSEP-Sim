"""Rupture relations, load split, wall sizing and the check list (structures/rupture.py, checks.py; docs/models/creep.md,
docs/models/structures-checks.md)."""
import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq

from bsep_sim import cli
from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.server import st_tasks, tier3
from bsep_sim.structures import checks as ck, creep as cr, rupture as ru, survival as sv

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"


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
    assert hoop["needed"] == pytest.approx(o["burst_pressure"] * (s.r + s.t + s.h) / (P.Su(s.Tb) - o["burst_pressure"] / 2)) == pytest.approx(0.382e-3, abs=1e-6)
    for q in secs:
        q.t_co = max(r["needed"] for r in o["sizing"])
    pb = sv.proof_burst(secs, P, meop=o["meop"], proof_f=o["proof_factor"], burst_f=o["burst_factor"], p_amb=res.config.operating.p_amb, T_start=293.15)
    worst = min(pb[k][w]["MS"] for k in ("closeout_hoop", "closeout_panel") for w in ("proof", "burst"))
    assert worst == pytest.approx(0.0, abs=2e-3)
    assert all(r["ok"] for r in o["sizing"])


# ---------- the check list ----------
def test_what_did_not_run_is_named(res):
    o = res.survival
    st = _status(o)
    for n in ("Inlet manifold at proof and burst", "Outlet manifold at proof and burst", "Low-cycle fatigue", "Flange bolts", "Injector plate",
              "Pressure surge when a valve closes"):
        assert st[n] == ck.NOT and n in o["checklist"]["not_checked"]
    assert st["Jacket and closeout at proof pressure"] == st["Jacket and closeout at burst pressure"] == st[CREEP] == ck.PASS
    assert st["Shakedown, thermal and pressure stress"] == ck.FAIL and o["checklist"]["verdict"] == ck.FAIL
    assert all(r["why"] for r in o["checklist"]["rows"] if r["status"] == ck.NOT)
    assert any(f.startswith("SURVIVAL: NOT CHECKED: inlet manifold") for f in res.flags)


def test_optional_parts_are_checked_when_given():
    # 12 bolts of 20.1 mm2 stress area at 640 MPa proof: 60 bar on an 80 mm seal gives 30.2 kN and a margin of 4.1
    cfg = _config(structures=dict(flange=dict(seal_diameter=0.08, n_bolts=12, bolt_stress_area=20.1e-6, bolt_proof_strength=640e6, bolt_uts=800e6),
                                  injector_plate=dict(radius=0.035, thickness=2e-3)))
    st = _status(analysis.analyze(cfg).survival)
    assert st["Flange bolts"] == ck.PASS and st["Injector plate"] == ck.FAIL                  # 3 p a^2 / (4 t^2) = 1378 MPa against 1157 yield


def test_copper_does_not_pass_on_in718_data(copper):
    """Annealed copper has no rupture test here, and its wall is hotter than its strength data."""
    o = copper.survival
    st, row = _status(o), next(r for r in o["checklist"]["rows"] if r["name"] == CREEP)
    assert st[CREEP] == ck.NOT and row["value"] is None and "OFHC_annealed" in row["why"]
    assert st["Jacket and closeout at burst pressure"] in (ck.NOT, ck.FAIL)
    assert o["checklist"]["verdict"] != ck.PASS
    assert all(r["liner"]["fraction"] is None for r in o["creep"]["rows"])


def test_creep_verdicts():
    base = dict(fraction=0.01, inside=True, why="", spread=12.0)
    row = lambda **k: ck.creep_row(dict(liner_screen=dict(base, **k)))["status"]                                  # noqa: E731
    assert row() == ck.PASS and row(fraction=0.1) == ck.FAIL and row(fraction=1.2) == ck.FAIL
    assert row(inside=False, why="hot") == ck.NOT and row(fraction=None, inside=False, why="none") == ck.NOT
    assert ck._margin("x", 2.0, "g", ["uts"])["status"] == ck.NOT and ck._margin("x", -0.1, "g", ["uts"])["status"] == ck.FAIL


def test_a_complete_list_can_pass(res):
    """Verdict PASS needs every row to pass. One row that did not run gives INCOMPLETE."""
    o = dict(res.survival, load_split=dict(rows=[], ratchets=[], worst_primary=0.1, worst_range=0.5))
    assert ck.checklist(o, res)["verdict"] == "INCOMPLETE"


def test_server_and_command_line(tmp_path, capsys):
    d = st_tasks.TASKS["survival"](_config(liner="OFHC_annealed"), {}, tier3.Ctx())
    row = next(r for r in d["checklist"]["rows"] if r["name"] == CREEP)
    assert d["assessed"] and row["status"] == ck.NOT and len(d["load_split"]["rows"]) == 6 and d["sizing"]
    assert set(d["creep"]["fraction_liner"]) == {None}
    out = tmp_path / "checks.json"
    assert cli.main(["checks", str(DEMO), "-o", str(out)]) == 0
    text = capsys.readouterr().out
    assert "pressure parts: FAIL" in text and "NOT CHECKED Injector plate" in text
    assert json.loads(out.read_text(encoding="utf-8"))["checklist"]["verdict"] == ck.FAIL


def test_page_shows_the_three_results():
    s = (ROOT / "bsep_sim/web/cae/js/st_structure.js").read_text(encoding="utf-8")
    assert "sv.checklist.rows" in s and "'NOT CHECKED': 'idle'" in s and "sv.load_split.rows" in s and "sv.sizing.map" in s
