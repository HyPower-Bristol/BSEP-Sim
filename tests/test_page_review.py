# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The faults that a review of every page of the app found: pages that disagreed with each other, ticks over open checks, and pictures of a broken or another engine."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.server import tier3

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"


def design(**more):
    return EngineConfig.model_validate(dict(io.load(DEMO).model_dump(mode="json"), losses=None, transient=None, **more))


@pytest.fixture(scope="module")
def res():
    return analyze(design())


def page(script, *steps, ids=(), tasks=None, cfg=None):
    """Runs the scripts of the app up to `script` in node, then the steps (tests/cae_cards.js)."""
    if not shutil.which("node"):
        pytest.skip("needs node")
    job = dict(script=script, cfg=cfg or design().model_dump(mode="json"), tasks=tasks or {}, ids=list(ids), steps=list(steps))
    p = subprocess.run([shutil.which("node"), str(ROOT / "tests/cae_cards.js")], input=json.dumps(job), capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr[-800:]
    return json.loads(p.stdout)


def value(script, *expressions, **k):
    return page(script, *[dict(eval=e) for e in expressions], **k)["evals"]


# ---------- the finished engine ----------
def _engine(**body):
    from bsep_sim.cad import params
    pytest.importorskip("build123d")
    from bsep_sim.cad import solid
    return solid, solid.Engine(params.build_params(design(body=body)))


@pytest.mark.parametrize("bolts", [12, 15, 16, 24, 36])
def test_the_flange_outline_does_not_fold_over_itself(bolts):
    """The hollows between the lobes of many bolts had a negative radius, which gave a flange that the kernel lost later."""
    solid, E = _engine(bolts=bolts)
    f = solid.flange(E)
    V, _, F = solid.merge([t[1:] for t in solid.triangles(f, 0.3, 0.5)])
    around = [solid._polar(E.pcd + 0.45 * E.hole + 0.5 * E.lobe, E.phase + 2 * np.pi * k / bolts, 0.5 * E.t) for k in range(bolts)]
    assert solid._within(around, V, F) == pytest.approx(np.ones(bolts), abs=1e-3)      # metal outside every bolt, wrapped once
    assert f.is_valid and f.volume == pytest.approx(np.einsum("ij,ij->i", V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6, rel=0.01)


def test_a_body_that_has_lost_a_part_is_found():
    import types
    solid, E = _engine(bolts=8)
    wall, disc = solid.outer_wall(E), solid.flange(E) - solid._cylinder((0, 0, -1), (0, 0, E.t + 1), float(E.rg[0]))
    fin, angles = solid.fins(E)
    import build123d as b
    import math
    tools = [("fin root", fin.rotate(b.Axis.Z, math.degrees(a)), ()) for a in angles[:2]]
    M = types.SimpleNamespace(E=E, tools=tools, holes=[])
    M.metal = solid._metal(M)
    assert set(M.metal) == {"flange", "outer wall", "inner wall", "fin"}
    everything = [wall, disc, solid.inner_wall(E), *(t[1] for t in tools)]
    assert solid.missing(M, b.Compound(everything)) == []
    assert solid.missing(M, b.Compound([wall, *everything[2:]])) == ["flange"]
    assert solid.missing(M, b.Compound(everything[:4])) == ["fin"]
    assert "bore" in solid.missing(M, b.Compound([*everything, solid._cylinder((0, 0, 0), (0, 0, -E.L), 5.0)]))


def test_a_finished_engine_with_everything_on_is_whole():
    """36 bolts, side lugs, the isogrid and the built-in manifold: the flange was gone and the fins stood bare."""
    from bsep_sim.cad import hero
    pytest.importorskip("build123d")
    cfg = design(body=dict(bolts=36), isogrid={}, mount=dict(type="lugs"), collector=dict(route="manifold"))
    P, _ = hero.look_params(cfg)
    G, meshes = hero.view_mesh(P, cfg.model_dump(mode="json"))
    names = {m["name"].removesuffix("-faced") for m in meshes}
    assert {"body-flange", "body-wall", "body-lugs0", "body-lugs1", "body-fins0", "isogrid"} <= names and not any("could not be built" in n for n in G["notes"])
    flange = np.concatenate([m["positions"] for m in meshes if m["name"].startswith("body-flange")])
    assert flange[:, 0].min() == pytest.approx(-P["flange"]["t"], abs=0.01)


def test_a_render_passes_on_what_it_leaves_out(monkeypatch, tmp_path):
    from bsep_sim.server import render_tasks as rt

    def call(self, args, watch=None):
        if "bsep_sim.cad.hero" in args:
            watch("not in the render: the detailed engine (RuntimeError: parts are missing from the finished body: flange)\n")
        else:
            Path(next(a for a in args if "part_" in a)).write_bytes(b"png")
    monkeypatch.setattr(rt, "OUT", tmp_path), monkeypatch.setattr(rt.Job, "call", call)
    job = rt.Job(rt.check(design().model_dump(mode="json")), "still", "blender")
    job.run()
    assert job.view()["state"] == "done" and "flange" in job.view()["notes"][0]


# ---------- two pages, one number ----------
def test_both_stability_pages_give_the_same_frequencies(res):
    from bsep_sim.stability import high_frequency as hf
    a = tier3.run_task("stability", design(), {})["acoustics"]
    screen = tier3.run_task("injector", design(), {})["high_frequency"]["modes"]
    b = hf.chamber_modes(res)
    assert a["modes"] == pytest.approx(b["modes"]) and a["c"] == pytest.approx(a["c_ideal"] * design().operating.eta_cstar, rel=1e-3)
    assert len(screen) >= 5
    for m in screen:
        assert a["modes"][m["mode"]] == pytest.approx(m["f_hz"], rel=1e-3), m["mode"]


def test_the_plate_does_not_pass_colder_or_thicker_than_its_face_check():
    face = dict(radius=0.031, thickness=0.0077, T=600.0, material="IN718_wrought_Haynes")

    def row(T, t, held=0.0077):
        d = design().model_dump(mode="json")
        d["structures"]["injector_plate"] = dict(face, T=T, thickness=t)
        d["injector_face"] = dict(thickness=held, gallery_height=3e-3)
        return next(r for r in tier3.run_task("injector_plate", EngineConfig.model_validate(d), {})["rows"] if r["name"].startswith("Injector plate"))
    r, other = row(600.0, 0.0077), row(600.0, 0.0077, 0.003)
    assert r["status"] == "NOT CHECKED" and "hot face at up to" in r["why"] and "mm in the face plate check" not in r["why"]
    assert other["status"] == "NOT CHECKED" and "7.7 mm here and 3 mm in the face plate check" in other["why"]


def test_the_creep_page_shows_the_highest_life_of_its_own_curve(res):
    from bsep_sim.structures import survival as sv
    c = analyze(design(structures=dict(design().model_dump(mode="json")["structures"], n_fires=3, burn_time=5.0))).survival["creep"]
    top = max(r["liner"]["fraction"] for r in c["rows"] if r["liner"]["fraction"] is not None)
    s = c["liner_screen"]
    assert s["fraction"] == pytest.approx(top) and s["inside"] is False and "highest life used is at x" in s["why"] and sv


def test_the_gas_along_the_engine_ends_where_the_products_do():
    """Downstream of the throat every point is a CEA solution. Upstream the law between CEA's two ends is held against CEA's own subsonic points."""
    from bsep_sim.thermochem import expansion as ex
    from bsep_sim.thermochem import cea
    for more in ({}, dict(freeze_eps=1.5), dict(frozen=True)):
        cfg = design()
        cfg = cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=more)))
        a, st = ex.along(cfg, [-5.0, 1.0, cfg.chamber.eps]), ex.products(cfg)["stations"]
        for k in ("T_K", "p_Pa", "mach"):
            assert (a[k][1], a[k][2]) == pytest.approx((st[1][k], st[2][k]), rel=2e-3), (more, k)
    cfg = design()
    o = cfg.operating
    text = ex._obj(o.ipa_dfh_source, o.fuel_T, o.prop, o.pc).get_full_cea_output(Pc=o.pc * cea.PSIA_PER_PA, MR=o.of, eps=2.0, subar=[5.0, 2.0, 1.05], short_output=1, pc_units="psia", output="siunits")
    row = lambda k: [float(v) for v in re.search(rf"^ {k}\s+(.+)$", text, re.M).group(1).split()][2:5]          # noqa: E731
    a = ex.along(cfg, [-5.0, -2.0, -1.05])
    assert a["T_K"] == pytest.approx(row("T, K"), abs=3.0) and a["mach"] == pytest.approx(row("MACH NUMBER"), abs=0.004)
    assert [p / 1e5 for p in a["p_Pa"]] == pytest.approx(row("P, BAR"), rel=0.005)


def test_the_task_of_the_gas_along_the_engine():
    out = tier3.run_task("gas_products", design(), dict(along=[-5.0, 1.0, 6.0]))
    assert len(out["along"]["T_K"]) == 3 and "along" not in tier3.run_task("gas_products", design(), {})
    for bad in ([0.5], ["a"], [True], [1.0] * 201, [float("nan")]):
        with pytest.raises(Exception, match="(?i)area ratios|along"):
            tier3.run_task("gas_products", design(), dict(along=bad))


# ---------- words on the pages ----------
def test_start_up_hands_boiling_after_cut_off_to_shutdown():
    late = dict(before_cutoff="PASS", after_cutoff="FAIL", status="FAIL", t_boil_s=5.1)
    d = dict(boiling_check=late, flags=["BOILING CHECK: FAIL. The coolant boils", "BULK BOILING: coolant", "other"])
    up, down, early, clear = value("br_cooling.js", *[f"CAE.trWords({json.dumps(x)}, '{k}')" for x, k in
                                                      ((d, "up"), (d, "down"), (dict(d, boiling_check=dict(late, before_cutoff="FAIL")), "up"), (dict(d, boiling_check=dict(late, status="PASS"), flags=["other"]), "up"))])
    assert "does not boil before cut-off" in up and "reads fail, from 5.1" in up and "The coolant boils" not in up and "4.6/down" in up and "other" in up
    assert "The coolant boils" in down and "The coolant boils" in early and "before cut-off" not in early and "cut-off" not in clear


def test_a_delivery_with_losses_left_out_is_not_called_the_least_that_works():
    left = "CAE.supplyBudget = s => s; CAE.supplyLeft = s => s === 'fuel' ? 'Not included: turn.' : ''; [CAE.openLoss(['fuel']), CAE.openLoss(['ox']), CAE.openLoss(['ox', 'fuel'])]"
    assert value("st_feed.js", left)[0][0] == "Not included: turn." == value("st_feed.js", left)[0][2] and value("st_feed.js", left)[0][1] == ""


def test_the_fire_time_is_undone():
    got = value("st_feed.js", "engine.s.undo.length = 0; 0", "CAE.A.feedBurn = 5; engine.mark('feedBurn'); CAE.A.feedBurn = 12; engine.undo(); CAE.A.feedBurn", "engine.redo(); CAE.A.feedBurn")
    assert got[1:] == [5, 12]


def test_the_sheet_names_what_the_flow_meters_cannot_read():
    stand = dict(mdot_fuel_max=1.4, mdot_ox_max=3.0)
    f = lambda sn, pf: f"CAE.TM.flowWords({json.dumps(stand)}, {json.dumps(sn)}, {json.dumps(pf)})"          # noqa: E731
    small, high, fine = value("test_plan.js", f(dict(fmF=1, fmO=2), dict(mdot_fuel=0.6, mdot_ox=0.7)), f(dict(fmF=1, fmO=5), dict(mdot_fuel=1.2, mdot_ox=3.5)), f(dict(fmF=1.4, fmO=3), None))
    assert small["use"] == [1, 2] and len(small["notes"]) == 2 and "not measured" in small["notes"][0]
    assert high["use"] == [1, 3] and any("NOT CHECKED by the meter" in n for n in high["notes"]) and any("above the limit of the stand" in n for n in high["notes"])
    assert fine == dict(use=[1.4, 3], notes=[])


# the page's task calls answer at once, and the signature of the stages is not needed
TASKS = "{ const f = CAE.task; CAE.sigs = () => 0; CAE.pageRefresh = () => {}; CAE.task = (i, n, p, o) => { const r = f(i, n, p); if (o && o.done) o.done(); return r; }; } 0"


def test_a_blank_bolt_offset_is_not_sent():
    """An offset that was never typed went out as [null, null], which the check of the flange refused."""
    p = page("st_extension.js", dict(eval=TASKS), dict(eval="Object.assign(CAE.A.ext.v, { flange: 'yes', sealD: 66, boltD: 76, outerD: 90, on: true, emis: .85 }); CAE.A.ext.name = engine.cfg.name; 0"),
             dict(eval="CAE.STAGE.extension.run(); CAE.A.ext.v.boltOffsetX = 2; CAE.STAGE.extension.run(); CAE.A.ext.v.boltOffsetX = undefined; CAE.STAGE.extension.run(); 0"))
    joints = [c["params"]["change"]["structure"]["joint"] for c in p["calls"] if c["id"] == "ext"]
    assert ["bolt_offset" in j for j in joints] == [False, True, False] and joints[1]["bolt_offset"] == [0.002, 0]


def test_the_view_draws_the_extension_once_it_is_worked_out():
    m = "({ cx: [-200, 0, 60], xmax: 60, wallAt: () => .8, hAt: () => 1, shellT: 1, gxs: [-200, 0, 60], rAt: () => 30 })"
    d = dict(geometry=dict(contour_xr=[[-0.2, 0.03], [0.0, 0.0126], [0.059, 0.031], [0.172, 0.049]], joint_x=0.059))
    _, before, after, drawn, changed = value("st_extension.js", TASKS, "Object.assign(CAE.A.ext.v, { on: true, emis: .85 }); CAE.A.ext.name = engine.cfg.name; CAE.extGeom(" + m + ")",
                                             "CAE.STAGE.extension.run(); CAE.extGeom(" + m + ")", "{ const l = CAE.extModel(" + m + "); [l.xmax, l.rAt(172), l.wallAt(0), l.gxs.length]; }",
                                             "CAE.A.ext.v.thick = 3; CAE.extGeom(" + m + ")", tasks=dict(ext=d))
    assert before is None and changed is None and after["x_mm"][-1] == pytest.approx(172) and after["r_mm"][-1] == pytest.approx(49)
    assert drawn == [pytest.approx(172), pytest.approx(49), pytest.approx(0.8), 4]


def test_a_tank_outside_the_body_is_named_before_a_flight():
    import yaml
    c = yaml.safe_load((ROOT / "configs/flight_example.yaml").read_text(encoding="utf-8"))
    short = json.loads(json.dumps(c))
    short["body"]["body_length"] = 2.0
    fine, bad = value("st_vehicle.js", *[f"CAE.vehicleOutside({json.dumps(x)})" for x in (c, short)])
    assert fine == [] and any("fuel tank reaches outside the body" in x for x in bad)


def test_a_refused_number_of_flights_holds_the_button():
    script = "CAE.A.fl = { cfg: { body: {}, dry: [] }, name: 'x' }; CAE.branchBar = () => {}; CAE.A.flSpr.sd = { thrust: 2 }; 0"
    p = page("st_vehicle.js", dict(eval=script), dict(input="n", set=dict(fs="n"), value="3"), dict(eval="[CAE.A.flSpr.n, CAE.A.flSpr.bad.n, document.querySelector('#vehSpr').disabled, document.querySelector('#sprMsg').textContent]"),
             dict(input="n", set=dict(fs="n"), value="20"), dict(eval="[CAE.A.flSpr.n, document.querySelector('#vehSpr').disabled]"), ids=("sprMsg", "vehSpr"))
    assert p["evals"][1:] == [[50, "3", True, "From 10 to 1000 flights."], [20, False]]


def test_growth_data_end_where_the_page_says():
    from bsep_sim.structures import crack
    js = (ROOT / "bsep_sim/web/cae/js/r15_joints.js").read_text(encoding="utf-8")
    assert float(re.search(r"T_END = ([\d.]+)", js).group(1)) == crack.T_END


def test_a_comparison_of_two_codes_is_not_called_a_measurement():
    words = value("results.js", *[f"CAE.vfWord({{ status: 'FAILED', kind: '{k}' }})" for k in ("validation", "cross-code", "verification")], "CAE.vfWord({ status: 'PENDING', kind: 'validation' })")
    assert words == ["Failed against measurement", "Does not agree with the other code", "Failed against its reference", "Pending"]


def test_the_view_says_frozen_only_with_a_frozen_copy():
    for f in ("view.js", "view3d.js"):
        js = (ROOT / "bsep_sim/web/cae/js" / f).read_text(encoding="utf-8")
        assert js.count("Frozen copy, geometry locked") == js.count("A.frozen ? 'Frozen copy, geometry locked' : 'The open design, not frozen'") == 1


def test_the_table_of_elements_names_both_cone_angles():
    """The table held the angle of the free surface, the drawing under it the full angle at the exit, and both were called cone."""
    d = tier3.run_task("injector", design(), {})
    drawn, sized = [e["full_cone_deg"] for e in d["jets"]["circuits"]], [e["full_cone_deg"] for e in d.get("resized") or d["elements"]]
    assert all(b > a + 10 for a, b in zip(drawn, sized, strict=True))
    js = (ROOT / "bsep_sim/web/cae/js/st_inj.js").read_text(encoding="utf-8")
    assert "'Cone at exit, °', 'Free surface, °'" in js and "exitCone(d, i), fmt(e.full_cone_deg, 1)" in js
