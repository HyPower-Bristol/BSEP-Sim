# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shape of the bell inside a length (bsep_sim/optimise/nozzle.py, docs/models/nozzle-optimise.md)."""
import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.geometry.contour import cone_length
from bsep_sim.optimise import nozzle as N

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
KEPT = ROOT / "data/verification/nozzle_optimise"


@pytest.fixture(scope="module")
def cfg():
    return io.load(DEMO)


@pytest.fixture(scope="module")
def res(cfg):
    return analyze(cfg.model_copy(update=dict(structures=None, transient=None, injector=None)))


def ideal(eps, gamma):
    """(exit pressure over chamber pressure, vacuum momentum part of the thrust coefficient) of a one-dimensional isentropic nozzle."""
    g = gamma
    m = brentq(lambda m: (1 / m) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * m * m)) ** ((g + 1) / (2 * (g - 1))) - eps, 1.0001, 50)
    p = (1 + (g - 1) / 2 * m * m) ** (-g / (g - 1))
    return p, math.sqrt(2 * g * g / (g - 1) * (2 / (g + 1)) ** ((g + 1) / (g - 1)) * (1 - p ** ((g - 1) / g)))


# ------------------------------------------------------------ the search, on a model that costs nothing

class Plain(N._Rater):
    """One-dimensional thrust with a made-up divergence loss and friction, so that every bell can be tried."""
    count = 0

    def __init__(self, cfg, res):
        self.cfg, self.o, self.r_t, self.gamma, self.wall_note, self.seen, self.expansion = cfg, cfg.operating, float(res.contour.r_t), 1.236, "made up", {}, {}

    def one(self, eps, length):
        o, c = self.o, self.cfg.chamber
        frac = length / cone_length(self.r_t, eps, c.r2_over_rt * self.r_t, math.radians(15.0))
        if not 0.5994 <= frac <= 1.2:
            return dict(eps=eps, length=length, l_frac=frac, why="shape")
        p, mom = ideal(eps, self.gamma)
        lam, drag = 1 - 0.012 / frac ** 2.5, 0.2 * length
        cf = lam * mom + (p - o.p_amb / o.pc) * eps - drag
        return dict(eps=eps, length=length, l_frac=frac, exit_diameter=2 * self.r_t * math.sqrt(eps), total_length=length + 0.2, lambda_div=lam, cf_inviscid=cf + drag, d_cf_friction=drag, cf=cf,
                    isp=0.0, thrust=0.0, margin=p * o.pc / (0.36 * o.p_amb), theta_n=4.5 * math.sqrt(eps) / frac + 5, theta_e=0.0, why=None)

    def bell(self, eps, length):
        Plain.count += 1
        key = (round(eps, 5), round(length, 7))
        return self.seen.setdefault(key, self.one(eps, length))

    def start(self):
        return self.one(6.0, 0.0591)


@pytest.mark.parametrize("limits", [dict(max_length=0.2598), dict(max_length=0.23), dict(max_length=0.29), dict(max_length=0.4), dict(max_length=3.0), dict(max_length=0.4, max_exit=0.045),
                                    dict(max_length=0.4, max_exit=0.036), dict(max_length=0.4, max_angle=14.0), dict(max_length=0.4, max_angle=12.0), dict(max_length=0.4, margin=5.0), dict(max_length=0.24, margin=5.0)])
def test_the_search_finds_what_trying_everything_finds(cfg, res, monkeypatch, limits):
    monkeypatch.setattr(N, "_Rater", Plain)
    out = N.optimise(cfg, res=res, **limits)
    lim, model = out["limits"], Plain(cfg, res)
    tried = [model.one(e, x) for x in np.linspace(0.005, min(limits["max_length"] - 0.2, 0.15), 160) for e in np.geomspace(1.6, 12, 160)]
    good = [d for d in tried if not N._refuse(d, lim)]
    top = max(good, key=lambda d: d["cf"])
    b = out["best"]
    assert N._refuse(b, lim) is None and b["total_length"] <= limits["max_length"] + 1e-9
    assert b["cf"] > top["cf"] - 4e-4 * top["cf"]                       # within 0.04 % of the best of 25 600 bells


def test_a_wider_limit_never_gives_a_worse_nozzle(cfg, res, monkeypatch):
    """The lengths tried once started at half of the limit, so a limit of 400 mm missed the best length and gave less thrust than 290 mm."""
    monkeypatch.setattr(N, "_Rater", Plain)
    cf = [N.optimise(cfg, max_length=v, res=res)["best"]["cf"] for v in (0.23, 0.245, 0.26, 0.275, 0.29, 0.35, 0.4, 0.8, 3.0)]
    assert all(b > a - 1e-4 for a, b in zip(cf, cf[1:])) and cf[-1] == pytest.approx(cf[4], abs=3e-4)


def test_the_answer_names_what_decides(cfg, res, monkeypatch):
    monkeypatch.setattr(N, "_Rater", Plain)
    a = lambda **k: N.optimise(cfg, res=res, **k)  # noqa: E731
    o = a(max_length=0.24)
    assert o["at_length_limit"] and "length limit decides" in o["answer"] and "not allowed (longer than the limit)" in o["answer"]
    o = a(max_length=0.4)
    assert not o["at_length_limit"] and "shorter than the limit" in o["answer"]
    assert "exit diameter limit decides" in a(max_length=0.4, max_exit=0.045)["answer"] and "wall angle limit decides" in a(max_length=0.4, max_angle=12.0)["answer"]
    assert "separation limit decides" in a(max_length=0.4, margin=5.0)["answer"]


def test_what_was_not_checked_does_not_pass(cfg, res, monkeypatch):
    monkeypatch.setattr(N, "_Rater", Plain)
    out = N.optimise(cfg, max_length=0.2598, res=res)
    s = {c["name"]: c["status"] for c in out["checks"]}
    assert s == {"length": "pass", "exit diameter": "NOT CHECKED", "steepest wall": "pass", N.PRINT: "NOT CHECKED", "separation at sea level": "pass", N.FLOW: "NOT CHECKED"}
    monkeypatch.setattr(Plain, "one", lambda self, e, x, f=Plain.one: dict(f(self, e, x), **({} if f(self, e, x)["why"] else dict(margin=None))))
    out = N.optimise(cfg, max_length=0.2598, res=res)
    assert out["best"] is None and out["changes"] == {} and out["checks"][0]["status"] == "NOT CHECKED"
    assert "separation cannot be checked for" in out["answer"] and "Good bells may be among them" in out["answer"] and "meets the limits" not in out["answer"]


def test_no_bell_is_said_only_when_all_were_judged(cfg, res, monkeypatch):
    monkeypatch.setattr(N, "_Rater", Plain)
    out = N.optimise(cfg, max_length=0.2598, max_angle=2.0, res=res)
    assert out["best"] is None and out["answer"] == "no bell meets the limits" and out["checks"][0]["status"] == "FAIL" and out["not_checkable"] == 0


def test_the_wall_angle_is_the_steepest_of_the_finished_wall(cfg, res):
    """The bell gets steeper behind the arc of the throat. A limit between the two angles refuses it. By hand from the points of the wall."""
    rate = N._Rater(cfg, res)
    d = rate.bell(3.6, 0.052)
    con = rate.analyse(divergent="toc", eps=d["eps"], l_frac=d["l_frac"], theta_n_deg=None, theta_e_deg=None, alpha_deg=None).contour
    i = int(np.argmin(con.r))
    hand = max(math.degrees(math.atan2(con.r[k + 1] - con.r[k], con.x[k + 1] - con.x[k])) for k in range(i, len(con.x) - 1))
    assert d["theta_n"] == pytest.approx(hand, abs=1e-9) and d["theta_n"] > d["theta_arc"] + 0.2
    lim = dict(length=0.3, exit_diameter=None, margin=0.1, angle=0.5 * (d["theta_n"] + d["theta_arc"]))
    assert N._refuse(d, lim) == "wall steeper than the limit" and N._refuse(d, dict(lim, angle=d["theta_n"] + 0.01)) is None


def test_an_answer_at_the_edge_of_the_range_says_so(cfg, res, monkeypatch):
    """At 4.5 bar the smallest area ratio of the search is the best one it can find, and a short length leaves only the shortest shape."""
    monkeypatch.setattr(N, "_Rater", Plain)
    low = cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=dict(pc=4.5e5))))
    o = N.optimise(low, max_length=0.4, margin=0.1, res=res)
    row = next(c for c in o["checks"] if c["name"] == N.EDGE)
    assert o["best"]["eps"] == pytest.approx(1.6, abs=0.02) and "smallest area ratio, 1.6" in o["answer"] and row["status"] == "NOT CHECKED"
    assert N.optimise(cfg, max_length=0.4, res=res)["range_edges"] == []
    monkeypatch.setattr(N, "L_FRAC_MIN", 1.19)
    assert any("shortest shape" in e for e in N.optimise(cfg, max_length=0.4, res=res)["range_edges"])
    monkeypatch.setattr(N, "L_FRAC_MIN", 0.6)
    monkeypatch.setattr(N, "EPS_HIGH", 4.0)
    assert any("largest area ratio, 4" in e for e in N.optimise(cfg, max_length=0.4, res=res)["range_edges"])


def test_a_bell_that_fails_a_check_is_used_only_after_a_question():
    import shutil
    import subprocess
    js = ROOT / "bsep_sim/web/cae/js/st_bell.js"
    text = js.read_text(encoding="utf-8")
    use = text[text.index("closest('#blUse')"):]
    assert use.index("if (!bad.length) { use(); return; }") < use.index("C.dialog('Use this bell'") and "[['Cancel', 'cancel', 1], ['Use it', 'ok']]" in use and use.count("engine.edit(") == 1
    if shutil.which("node"):
        code = f"const P = require({json.dumps(str(js))}); const c = s => ({{ checks: [{{ name: 'print check', status: s }}] }}); console.log(['pass', 'FAIL', 'NOT CHECKED'].map(s => P.failed(c(s)).length).join() + P.failed(null).length)"
        assert subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip() == "0,1,00"


@pytest.mark.parametrize("k, why", [(dict(), "largest length"), (dict(max_length=0), "finite number"), (dict(max_length=math.nan), "finite number"), (dict(max_length=True), "finite number"), (dict(max_length=0.3, max_exit=0.0), "finite number"),
                                    (dict(max_length=0.3, max_angle=-1), "finite number"), (dict(max_length=0.3, margin=None), "finite number"), (dict(max_length=0.1), "chamber and the convergent"), (dict(max_length=0.3, max_exit=0.026), "fits the exit")])
def test_limits_that_make_no_sense_are_refused(cfg, res, k, why):
    with pytest.raises(ValueError, match=why):
        N.optimise(cfg, res=res, **k)


def test_the_limits_of_the_design_are_used(cfg, res, monkeypatch):
    monkeypatch.setattr(N, "_Rater", Plain)
    c = cfg.model_copy(update=dict(limits=dict(length=dict(max=0.25), exit_diameter=dict(max=0.05))))
    assert N.optimise(c, res=res)["limits"] == dict(length=0.25, exit_diameter=0.05, angle=45.0, margin=N.MARGIN)
    assert N.optimise(c, max_length=0.24, res=res)["limits"]["length"] == 0.24


# ------------------------------------------------------------ the real rating

def test_the_bell_beats_its_neighbours_and_the_design_reproduces_it(cfg, res, monkeypatch):
    """Demo engine at its own length, one length only. The design with the chosen bell gives the same numbers in the ordinary analysis."""
    monkeypatch.setattr(N, "LENGTHS", 1)
    monkeypatch.setattr(N.np, "linspace", lambda a, b, n, f=np.linspace: np.array([b]) if n == 1 else f(a, b, n))
    monkeypatch.setattr(N, "REFINE", 0)
    rater = N._Rater(cfg, res)
    monkeypatch.setattr(N, "_Rater", lambda c, r: rater)
    monkeypatch.setattr(N, "range", lambda n: [], raising=False)
    out = N.optimise(cfg, max_length=0.2598, res=res)
    b, s = out["best"], out["start"]
    assert b["eps"] == pytest.approx(4.64, abs=0.1) and b["cf"] / s["cf"] - 1 == pytest.approx(0.0069, abs=2e-4)
    for f in (0.93, 1.07):
        assert rater.bell(b["eps"] * f, b["length"])["cf"] < b["cf"]
    a = analyze(N._bare(N.apply(cfg, out)), run_regen=False)
    assert a.contour.x_exit == pytest.approx(b["length"], rel=1e-4) and a.contour.r_t == pytest.approx(res.contour.r_t) and a.summary["lambda_div"] == pytest.approx(b["lambda_div"], abs=2e-5)
    assert a.contour.x_exit - a.contour.x_injector <= 0.2598 * (1 + 1e-4)


def test_hand_calculation():
    """Kept result of the demo engine against the one-dimensional thrust coefficient at one gamma. With the divergence factor of the net the hand gain
    is 0.71 %, the optimiser has 0.74 %. The adapted area ratio is 5.58 by hand and 5.52 in the software."""
    o = json.loads((KEPT / "demo_length_259.8.json").read_text(encoding="utf-8"))
    pa = 101325 / 40e5
    cf = {}
    for k in ("start", "best"):
        p, mom = ideal(o[k]["eps"], o["gamma"])
        cf[k] = o[k]["lambda_div"] * mom + (p - pa) * o[k]["eps"]
        assert cf[k] == pytest.approx(o[k]["cf_inviscid"], rel=5e-3)
    hand, tool = cf["best"] / cf["start"] - 1, o["best"]["cf_inviscid"] / o["start"]["cf_inviscid"] - 1
    assert hand == pytest.approx(0.0071, abs=1e-4) and tool == pytest.approx(0.0074, abs=1e-4)
    assert brentq(lambda e: ideal(e, o["gamma"])[0] - pa, 2, 20) == pytest.approx(5.577, abs=2e-3) and o["adapted_eps"] == pytest.approx(5.522, abs=2e-3)


def test_kept_results(cfg):
    a, b = (json.loads((KEPT / f"demo_length_{k}.json").read_text(encoding="utf-8")) for k in ("259.8", "290"))
    assert a["at_length_limit"] and not b["at_length_limit"] and b["at_shape_cap"] and b["best"]["cf"] > a["best"]["cf"]
    for o in (a, b):
        assert {c["name"]: c["status"] for c in o["checks"]}[N.FLOW] == "pass" and o["flow"]["net"] > o["flow"]["mesh"]
        assert o["flow"]["gain_fine"] == pytest.approx(o["flow"]["predicted"], abs=2 * o["flow"]["mesh"])
    assert abs(a["engine"]["T_wg_max"]["best"] / a["engine"]["T_wg_max"]["start"] - 1) < 1e-3


def test_a_gain_below_the_mesh_change_fails(cfg, res, monkeypatch):
    from bsep_sim.cfd import euler2d
    monkeypatch.setattr(N, "_Rater", Plain)

    def solver(gain, coarse=0.0, p_exit=1.4e5):
        n = []

        def f(r, p_amb, quality):
            n.append(1)
            v = 1000.0 * (1 + (gain if len(n) > 2 else 0)) * (1 + (coarse if quality == "fast" else 0))
            return type("F", (), dict(summary=dict(thrust_amb=v, mdot=1.0), wall=dict(x=[0.0, 0.05], p=np.array([22e5, p_exit]), mach=np.array([1.0, 2.7]))))()
        return f
    base = N.optimise(cfg, max_length=0.2598, res=res)
    for gain, coarse, want in ((0.01, 0.001, "pass"), (0.01, 0.02, "FAIL"), (-0.01, 0.001, "FAIL")):
        monkeypatch.setattr(euler2d, "from_engine", solver(gain, coarse))
        out = N.check_flow(cfg, json.loads(json.dumps(base)))
        assert [c["status"] for c in out["checks"] if c["name"] == N.FLOW] == [want]
    monkeypatch.setattr(euler2d, "from_engine", solver(-0.01))
    out = N.check_flow(cfg, N.optimise(cfg, max_length=0.24, res=res))                      # shorter than the start has to be, so a loss is no failure
    assert [c["status"] for c in out["checks"] if c["name"] == N.FLOW] == ["NOT CHECKED"]


def test_command_and_server_task(cfg, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(N, "_Rater", Plain)
    out, new = tmp_path / "o.json", tmp_path / "new.yaml"
    assert cli.main(["nozzle", str(DEMO), "--max-length", "259.8", "-o", str(out), "--save", str(new)]) == 0
    text, o = capsys.readouterr().out, json.loads(out.read_text(encoding="utf-8"))
    assert "Best at each length" in text and o["limits"]["length"] == pytest.approx(0.2598) and io.load(new).chamber.eps == pytest.approx(o["best"]["eps"], abs=1e-4)
    assert cli.main(["nozzle", str(DEMO)]) != 0 and "largest length" in capsys.readouterr().err
    from bsep_sim.server import inputs, tier3
    seen = []

    class Ctx:
        def progress(self, f, m=""): seen.append(f)
        def check(self): pass
    r = tier3.TASKS["nozzle_optimise"](cfg, dict(max_length=0.2598), Ctx())
    json.dumps(r)
    assert r["best"]["eps"] == pytest.approx(o["best"]["eps"]) and seen == sorted(seen) and seen[-1] <= 1 and "nozzle_optimise" in tier3.DESCRIPTIONS
    for bad in ({}, dict(max_length="a"), dict(max_length=0.2598, flow="yes"), dict(length=1)):
        with pytest.raises(inputs.InputError):
            tier3.TASKS["nozzle_optimise"](cfg, bad, Ctx())


@pytest.mark.parametrize("option", [dict(), dict(finite_area=True), dict(freeze_eps=2.0), dict(frozen=True)])
def test_the_rating_has_the_expansion_of_the_design(cfg, option):
    """Finite-area chamber, freeze point and frozen flow change the exit pressure. The thrust coefficient before friction is that of the ordinary analysis."""
    c = cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=option), cooling=None, structures=None, transient=None, injector=None, losses=None))
    res = analyze(c, run_regen=False)
    rater = N._Rater(c, res)
    d = rater.bell(4.6, 0.0591)
    a = analyze(N._bare(c, r_t=rater.r_t, divergent="toc", eps=4.6, l_frac=d["l_frac"], theta_n_deg=None, theta_e_deg=None, alpha_deg=None), run_regen=False)
    assert d["cf_inviscid"] == pytest.approx(a.summary["cf_sl_div"], rel=1e-6)
    e = rater.adapted()
    b = analyze(N._bare(c, r_t=rater.r_t, divergent="toc", eps=e, l_frac=1.0, theta_n_deg=None, theta_e_deg=None, alpha_deg=None), run_regen=False)
    from bsep_sim.engine.analysis import exit_pressure
    assert exit_pressure(b) == pytest.approx(c.operating.p_amb, rel=2e-3)


def test_separation_is_checked_with_the_wall_pressure_of_the_solver(cfg, res, monkeypatch):
    """Schmucker at Mach 2.7: (1.88 x 2.7 - 1)^-0.64 = 0.4068, so 41.2 kPa in air at sea level. An exit wall at 140 kPa is 3.40 times that, one at 45 kPa 1.09 times."""
    from bsep_sim.cfd import euler2d
    monkeypatch.setattr(N, "_Rater", Plain)
    assert (1.88 * 2.7 - 1) ** -0.64 == pytest.approx(0.4068, abs=1e-4)
    base = N.optimise(cfg, max_length=0.2598, res=res)
    for p_exit, margin, want in ((1.4e5, 3.397, "pass"), (4.5e4, 1.092, "FAIL")):
        n = []

        def f(r, p_amb, quality):
            n.append(1)
            return type("F", (), dict(summary=dict(thrust_amb=1000.0 + 20 * (len(n) > 2), mdot=1.0), wall=dict(x=[0.0, 0.05], p=np.array([22e5, p_exit]), mach=np.array([1.0, 2.7]))))()
        monkeypatch.setattr(euler2d, "from_engine", f)
        out = N.check_flow(cfg, json.loads(json.dumps(base)))
        assert out["flow"]["wall"]["best"]["margin"] == pytest.approx(margin, abs=2e-3) and out["flow"]["wall"]["best"]["p_over_pc"][0] == pytest.approx(0.55)
        assert [c["status"] for c in out["checks"] if c["name"] == N.SEP2] == [want]


def test_the_named_cfd_case_is_the_kept_bell():
    from bsep_sim.cfd import cases
    ch = json.loads((KEPT / "demo_length_290.json").read_text(encoding="utf-8"))["changes"]
    assert {k.split(".")[1]: v for k, v in ch.items()} == cases.BELL


def test_print_limits_are_kept(cfg, res, monkeypatch):
    """The demo engine is sized by its thrust, so the throat of the picture has to come from the result. The print check of the channels runs on the chosen wall."""
    from bsep_sim.geometry import printcheck
    monkeypatch.setattr(N, "_Rater", Plain)
    out = N.check_print(cfg, N.optimise(cfg, max_length=0.2598, res=res))
    s = {c["name"]: c for c in out["checks"]}
    assert out["limits"]["angle"] == 90 - printcheck.LIMITS["overhang_deg"] and s["steepest wall"]["status"] == "pass"
    assert s[N.PRINT]["status"] == "pass" and out["print"]["best"]["min_overhang_deg"] >= 45
    assert min(out["contours"]["start"]["r"]) == pytest.approx(res.contour.r_t, rel=1e-6) == pytest.approx(min(out["contours"]["best"]["r"]), rel=1e-6)
    assert out["contours"]["best"]["r"][-1] == pytest.approx(out["best"]["exit_diameter"] / 2, rel=1e-3)
    bad = dict(violations=["rib 0.10 mm is below 0.8 mm"], min_overhang_deg=50.0, liner_min_mm=0.8, rib_min_mm=0.1, closeout_min_mm=1.5)
    monkeypatch.setattr(printcheck, "print_check", lambda c: bad)
    out = N.check_print(cfg, N.optimise(cfg, max_length=0.2598, res=res))
    row = next(c for c in out["checks"] if c["name"] == N.PRINT)
    assert row["status"] == "FAIL" and "rib 0.10 mm" in row["detail"] and "starting design fails" in row["detail"]
    bare = cfg.model_copy(update=dict(cooling=None, structures=None, transient=None))
    row = next(c for c in N.check_print(bare, N.optimise(bare, max_length=0.2598, res=res))["checks"] if c["name"] == N.PRINT)
    assert row["status"] == "NOT CHECKED" and "no cooling" in row["detail"]


def test_the_stored_openfoam_runs_keep_the_limits_of_the_page():
    """Every check is worked out again from the records, and the thrust gain by hand from the four thrusts and mass flows."""
    import sys
    sys.path.insert(0, str(KEPT.parents[2] / "tools"))
    import compare_bell as cb
    ours, runs = cb.load()
    rows = cb.checks(ours, runs)
    assert len(rows) == 15 and {r["status"] for r in rows.values()} == {"pass"}
    gain = {m: runs["best", m]["thrust"] / runs["best", m]["mdot"] / (runs["start", m]["thrust"] / runs["start", m]["mdot"]) - 1 for m in cb.MESHES}
    assert (gain["coarse"], gain["medium"]) == pytest.approx((0.01337, 0.01315), abs=2e-5)
