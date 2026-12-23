# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Nozzle and chamber branches of BSEP-Sim/CAE (issue #9): the task behind their charts (st_nozzle, server/cae_studies.py) and the parts of the page
that keep a nozzle shape complete."""

import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bsep_sim.server import cae_studies, compute, inputs, store, tier3

JS = Path(__file__).resolve().parents[1] / "bsep_sim" / "web" / "cae" / "js"


def demo(**chamber):
    cfg = store.get_preset("demo_3kN_40bar")
    cfg["chamber"].update(chamber)
    c, errs = inputs.validate(cfg)
    assert c is not None, errs
    return c


def run(cfg, items, **p):
    return tier3.run_task("st_nozzle", cfg, dict(items=items, **p))["rows"]


def test_a_row_is_the_number_the_pages_show():
    cfg = demo()
    r, t1 = run(cfg, [dict(x=6.0, patch={"chamber.eps": 6.0})])[0], compute.tier1(cfg)
    assert r["cf"] == pytest.approx(t1["perf"]["cf_amb"]) and r["pe"] == pytest.approx(t1["perf"]["pe"]) and r["sep"] == pytest.approx(t1["perf"]["pe_over_psep"])
    assert r["d_e"] == pytest.approx(t1["geometry"]["d_e"]) and r["length"] == pytest.approx(t1["geometry"]["length"])
    assert r["l_chamber"] + r["l_div"] == pytest.approx(r["length"])


def test_area_ratio_by_hand():
    """Exit area over throat area is the area ratio, and the thrust coefficient at ambient is the vacuum one less eps p_a / p_c while the flow is attached."""
    cfg = demo()
    for r in run(cfg, [dict(x=e, patch={"chamber.eps": e}) for e in (3.0, 6.0, 10.0)]):
        assert (r["d_e"] / r["d_t"]) ** 2 == pytest.approx(r["x"], rel=1e-6) and not r["separated"]
        assert r["cf"] == pytest.approx(r["cf_vac"] - r["x"] * cfg.operating.p_amb / cfg.operating.pc, rel=2e-3)


def test_altitude_keeps_the_throat():
    lo, hi = run(demo(), [dict(x=0, alt=0), dict(x=2e4, alt=2e4)])
    assert hi["d_t"] == pytest.approx(lo["d_t"]) and hi["length"] == pytest.approx(lo["length"]) and hi["thrust"] > lo["thrust"] and hi["pe"] == pytest.approx(lo["pe"])


def test_shapes_side_by_side():
    cone, bell, tic, toc = run(demo(), [dict(x=s, patch={"chamber.divergent": s}) for s in ("cone", "parabola", "tic", "toc")], contour=True)
    assert cone["lam"] == pytest.approx(0.5 * (1 + math.cos(math.radians(15)))) and cone["lam_basis"] == "cone formula" and bell["lam_basis"] == "model"
    assert cone["l_div"] > bell["l_div"] and cone["isp_div"] < cone["isp"]
    for r in (cone, bell, tic, toc):
        c = r["contour"]
        assert len(c["x_mm"]) == len(c["r_mm"]) < 400 and min(c["r_mm"]) == pytest.approx(r["d_t"] * 500, rel=1e-6) and c["r_mm"][-1] == pytest.approx(r["d_e"] * 500, rel=1e-4)


def test_no_divergence_isp_where_the_flow_separates():
    r = run(demo(), [dict(x=40.0, patch={"chamber.eps": 40.0})])[0]
    assert r["separated"] and r["sep"] < 1 and r["isp_div"] is None


def test_a_bad_point_leaves_the_others_and_other_inputs_are_refused():
    a, b = run(demo(), [dict(x=0.0, patch={"chamber.r1_over_rt": 0.0}), dict(x=1.5, patch={"chamber.r1_over_rt": 1.5})])
    assert a["error"] and "error" not in b
    for bad in ([], [dict(x=1, patch={"cooling.0.n_channels": 3})], "x"):
        with pytest.raises(inputs.InputError):
            tier3.run_task("st_nozzle", demo(), dict(items=bad))


def test_a_shape_brings_what_it_needs():
    """Cone without its angle was refused. The page and the server fill the same gaps."""
    cases = [({}, "cone"), (dict(divergent="cone", alpha_deg=12.0, l_frac=None, theta_n_deg=30.0, theta_e_deg=None), "parabola"), (dict(divergent="cone", alpha_deg=12.0, l_frac=None, r1_over_rt=0.4, r2_over_rt=0.0), "tic"), ({}, "toc")]
    for ch, shape in cases:
        cfg = demo(**ch)
        patch = cae_studies.shape_patch(cfg, shape)
        c2, err = cae_studies._variant(cfg, patch)
        assert c2 is not None and c2.chamber.divergent == shape, err
        if shutil.which("node"):
            src = (JS / "br_nozzle.js").read_text(encoding="utf-8")
            fn = re.search(r"  C\.shapePatch = .*?\n  \};", src, re.S)[0]
            out = subprocess.run(["node", "-e", f"const C = {{}};{fn}console.log(JSON.stringify(C.shapePatch({json.dumps(cfg.chamber.model_dump(mode='json'))}, {json.dumps(shape)})[0]))"], capture_output=True, text=True, encoding="utf-8", check=True)
            assert json.loads(out.stdout) == patch


def test_range_over_the_shapes_works_every_shape():
    out = tier3.run_task("st_range", demo(), dict(paths=["chamber.divergent"], values=["parabola", "cone", "tic", "toc"], stage="nozzle"))
    assert not [r for r in out["rows"] if "error" in r], out["rows"]


def test_the_characteristic_net_closes_its_group():
    """One closing tag too many put the lower half, the axis and the dimensions of a characteristics bell outside the group that is moved and enlarged."""
    src = (JS / "view.js").read_text(encoding="utf-8")
    net = next(x for x in src.splitlines() if 'class="moc-net"' in x)
    assert net.count("<g ") == net.count("</g>") == 1


def test_the_flow_field_is_drawn_on_its_own_branch():
    src = (JS / "br_nozzle.js").read_text(encoding="utf-8")
    assert "C.resKit.heat(" in src and "C.resKit = { heat," in (JS / "results.js").read_text(encoding="utf-8")
    assert "data-open-emb" not in (JS / "stages.js").read_text(encoding="utf-8").split("ST.nozzle = {")[1].split("/* ---- size limits")[0]


def test_hand_checks_of_a_wall_from_a_file():
    """A wall from a file has no named pieces. The hand checks stopped with an empty message that the app then showed on every page."""
    t = compute.tier1(demo())["geometry"]
    x, r = t["contour_x_mm"][::4], t["contour_r_mm"][::4]
    cfg = demo(contour_xr=[[float(a) * 1e-3, float(b) * 1e-3] for a, b in zip(x, r)], thrust=None, r_t=float(min(r)) * 1e-3, eps=float((r[-1] / min(r)) ** 2))
    assert compute.hand_checks(compute.analyse_cooled(cfg)[0], cfg)
