# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bolted joints (bsep_sim/structures/joints.py, docs/models/structures-joints.md) against the tables of NASA TM-106943, hand values and a finite-element solution."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import yaml
from pydantic import ValidationError

from bsep_sim import cli
from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig, Joint
from bsep_sim.structures import joints as J

ROOT = Path(__file__).resolve().parents[1]
LBF, KSI, IN = 4.4482216, 6.894757e6, 0.0254
# Tables I and II of TM-106943: diameter in, threads per inch, tensile area in2, T/KD, smallest and largest preload in lb for A-286 (85 ksi yield) and 300 series steel (26 ksi)
TABLE = ((0.086, 56, 0.00370, 204, 146, 256, 63, 45, 78), (0.112, 40, 0.00604, 334, 239, 417, 102, 73, 128), (0.138, 32, 0.00909, 502, 359, 628, 154, 110, 192), (0.164, 32, 0.0140, 774, 553, 967, 237, 169, 296),
         (0.190, 32, 0.0200, 1105, 789, 1381, 338, 241, 423), (0.25, 28, 0.0364, 2011, 1436, 2514, 615, 439, 769), (0.3125, 24, 0.0580, 3205, 2289, 4006, 980, 700, 1225), (0.375, 24, 0.0878, 4851, 3465, 6064, 1484, 1060, 1855),
         (0.4375, 20, 0.1187, 6558, 4684, 8198, 2006, 1433, 2508), (0.5, 20, 0.1599, 8835, 6311, 11043, 2702, 1930, 3378), (0.5625, 18, 0.203, 11216, 8011, 14020, 3431, 2451, 4288), (0.625, 18, 0.256, 14144, 10103, 17680, 4326, 3090, 5408),
         (0.75, 16, 0.373, 20608, 14720, 25760, 6304, 4503, 7880))
BASE = dict(label="injector to chamber", bore=0.062, seal_diameter=0.070, bolt_circle=0.090, outer_diameter=0.114, thickness=0.012, bolt="M8", n_bolts=12, bolt_yield=640e6, bolt_uts=800e6, gasket_load=0.0,
            o_ring=dict(section=2.62e-3, groove_depth=2.0e-3, groove_width=3.6e-3, T_max=470.0), T_flange=400.0, T_bolt=380.0)

THICK = dict(BASE, thickness=0.013)          # the flange that holds on the demo engine, 12 mm is 3 % short


def joint(**k):
    return Joint.model_validate({**BASE, **k})


def run(j, **k):
    return J.check(j, **{**dict(p=60e5, Sy=1.0e9, Eb=200e9, Ej=200e9, dstrain=0.0), **k})


def row(r, id):
    return next(x for x in r["rows"] if x["id"] == id)


@pytest.mark.parametrize("d,tpi,at,t1,lo1,hi1,t2,lo2,hi2", TABLE)
def test_preload_and_area_against_the_printed_tables(d, tpi, at, t1, lo1, hi1, t2, lo2, hi2):
    a = J.tensile_area(d, 1.0 / tpi, 0.9743)
    assert a == pytest.approx(at, rel=0.006)
    for fy, nom, lo, hi in ((85e3, t1, lo1, hi1), (26e3, t2, lo2, hi2)):
        n = 0.65 * fy * a
        assert (n, *J.preload(n)) == pytest.approx((nom, lo, hi), rel=0.008, abs=0.6)


def test_metric_stress_areas():
    """M4 8.78, M5 14.2, M6 20.1, M8 36.6, M10 58.0 mm2 in a public table (not a source of the code). The factor for inch threads gives 1 to 2.5 % less, the safe side."""
    for b, a in dict(M4=8.78, M5=14.2, M6=20.1, M8=36.6, M10=58.0).items():
        assert 0.975 < J.tensile_area(float(b[1:]), 1e3 * J.PITCH[b]) / a < 0.995, b


def test_cones_against_the_frustum_formula_of_the_nasa_report():
    """NASA/TM-20250005284 Eq F.27 for one cone from a head of 1.5 d over half the grip, two in series."""
    E, d, L = 7e10, 8e-3, 24e-3
    for angle in (21.8, 30.0, 45.0):
        a, t, D = math.tan(math.radians(angle)), L / 2, 1.5 * d
        one = math.pi * E * d * a / math.log((2 * t * a + D - d) * (D + d) / ((2 * t * a + D + d) * (D - d)))
        assert J.joint_stiffness(E, d, L, angle) == pytest.approx(one / 2, rel=1e-12)


@pytest.mark.parametrize("ri,ro,r1,r2", [(31, 54, 35, 45), (31, 54, 45, 50), (50, 65, 53, 60), (20, 60, 25, 50), (100, 130, 104, 120)])
def test_ring_stress_against_a_numerical_plate(ri, ro, r1, r2):
    """Slope of a free ring: f'' + f'/r - f/r^2 = -W/(2 pi r D) between the two loads, no radial moment at the edges. Shooting with Runge-Kutta steps."""
    ri, ro, r1, r2, W, h, nu = 1e-3 * ri, 1e-3 * ro, 1e-3 * r1, 1e-3 * r2, 1e5, 0.01, 0.3

    def end(f, k):
        """Radial moment at the rim over D for the slope f at the bore, load k = W or 0."""
        y = np.array([f, -nu * f / ri])
        for a, b, on in ((ri, r1, 0.0), (r1, r2, 1.0), (r2, ro, 0.0)):
            r, s = a, (b - a) / 400
            g = lambda r, y: np.array([y[1], y[0] / r ** 2 - y[1] / r - on * k / (2 * math.pi * r)])          # noqa: E731
            for _ in range(400):
                k1 = g(r, y)
                k2 = g(r + s / 2, y + s / 2 * k1)
                k3 = g(r + s / 2, y + s / 2 * k2)
                y = y + s / 6 * (k1 + 2 * k2 + 2 * k3 + g(r + s, y + s * k3))
                r += s
        return y[1] + nu * y[0] / ro
    f = -end(0.0, W) / end(1.0, 0.0)
    hoop = 6.0 / h ** 2 * abs(f / ri * (1.0 - nu ** 2))                          # M_t = f/r + nu f' and f' = -nu f/r at the bore
    assert J.ring_stress(W, 2 * r2, 2 * r1, 2 * ri, 2 * ro, h) == pytest.approx(hoop, rel=1e-6)
    assert J.flange_stress(W, 0.4 * W, 2 * r2, 2 * r1, 2 * ri, 2 * ro, J.ring_thickness(W, 0.4 * W, 2 * r2, 2 * r1, 2 * ri, 2 * ro, 3e8)) == pytest.approx(3e8)


def test_ring_stress_with_loads_at_the_edges_gives_the_loose_flange_constants():
    from bsep_sim.nozzle.extension_structure import flange_ring_stress
    assert J.ring_stress(1e5, 0.108, 0.062, 0.062, 0.108, 0.01) == pytest.approx(flange_ring_stress(1e5, 0.108, 0.062, 0.062, 0.108, 0.01), rel=1e-5)


def plates_fe(E, nu, d, L, R, nr=48, nz=40):
    """Axisymmetric finite elements: annulus d/2 to R, half of the grip L, uniform pressure from d/2 to 0.75 d on top, symmetry below. Force over the approach of the two heads."""
    from skfem import Basis, BilinearForm, ElementQuad2, ElementVector, FacetBasis, LinearForm, MeshQuad, condense, solve
    r = np.unique(np.concatenate([np.linspace(d / 2, 0.75 * d, nr // 3), np.geomspace(0.75 * d, R, nr)]))
    z = L / 2 * (1 - np.geomspace(1, 21, nz)[::-1] / 20 + 1 / 20)
    z = np.unique(np.append(np.clip(z, 0, L / 2), [0, L / 2]))
    m = MeshQuad.init_tensor(r, z).with_boundaries(dict(top=lambda x: (abs(x[1] - L / 2) < 1e-12) & (x[0] < 0.75 * d), bottom=lambda x: abs(x[1]) < 1e-12))
    e = ElementVector(ElementQuad2())
    b, ft = Basis(m, e), FacetBasis(m, e, facets="top")
    lam, mu = E * nu / ((1 + nu) * (1 - 2 * nu)), E / (2 * (1 + nu))

    @BilinearForm
    def K(u, v, w):
        def eps(q):
            g = q.grad
            return g[0, 0], g[1, 1], q.value[0] / w.x[0], 0.5 * (g[0, 1] + g[1, 0])
        a, c = eps(u), eps(v)
        return (lam * (a[0] + a[1] + a[2]) * (c[0] + c[1] + c[2]) + 2 * mu * (a[0] * c[0] + a[1] * c[1] + a[2] * c[2] + 2 * a[3] * c[3])) * w.x[0]

    @LinearForm
    def f(v, w):
        return -v.value[1] * w.x[0]
    u = solve(*condense(K.assemble(b), f.assemble(ft), D=b.get_dofs("bottom").all("u^2")))
    F = 2 * math.pi * float(f.assemble(ft) @ np.ones(b.N)) * -1
    mean = float(-(f.assemble(ft) @ u)) / (F / (2 * math.pi)) * -1
    return F / (2 * abs(mean))


@pytest.mark.parametrize("ratio", [1.5, 3.0, 5.0])
def test_plate_stiffness_against_finite_elements(ratio):
    """The limit of 30 % was written before the comparison. A wide plate, so that the cones are not cut by an edge. Eq 33 of the report fails it: it reads 1.6 to 1.7 times
    the solution. The 30 degree cones are inside, and both lie above it."""
    d, E = 8e-3, 200e9
    fe = plates_fe(E, 0.3, d, ratio * d, 6 * d)
    assert plates_fe(E, 0.3, d, ratio * d, 12 * d, 24, 20) == pytest.approx(fe, rel=0.005)
    assert 1.0 < J.joint_stiffness(E, d, ratio * d, 30.0) / fe < 1.3
    assert 1.55 < J.joint_stiffness(E, d, ratio * d) / fe < 1.75


def test_one_joint_by_hand():
    """12 M8, 24 mm grip, 60 bar on 70 mm: 1924 N a bolt. K_b = 50.27 mm2 x 200 GPa / 24 mm = 418.9 kN/mm, K_j = pi 200e9 0.008/(2 ln(5 x 28/44)) = 2171 kN/mm, phi 0.1617.
    With 30 degree cones K_j = 0.5774 pi 200e9 0.008/(2 ln(5 x 17.86/33.86)) = 1496 kN/mm, phi 0.2187."""
    r = run(joint())
    assert r["load_per_bolt"] == pytest.approx(1924.2, rel=1e-3) and r["kb"] == pytest.approx(418.9e6, rel=1e-3) and r["kj"] == pytest.approx(2171e6, rel=2e-3) and r["phi"] == pytest.approx(0.1617, rel=2e-3) and r["phi_bolt"] == pytest.approx(0.2187, rel=2e-3)
    # M8: pi/4 (8 - 0.9743 x 1.25)^2 = 36.126 mm2
    lo, hi = 0.65 * 640 * 36.126 * 0.75 / 1.05, 0.65 * 640 * 36.126 * 1.25
    assert (r["preload_min"], r["preload_max"]) == pytest.approx((lo, hi), rel=2e-3)
    assert row(r, "bolt_yield")["margin"] == pytest.approx(640 * 36.126 / (hi + 1.5 * 0.5 * 0.2187 * 1924.2) - 1, rel=5e-3)
    assert row(r, "bolt_ultimate")["margin"] == pytest.approx(800 * 36.126 / (hi + 2.5 * 0.5 * 0.2187 * 1924.2) - 1, rel=5e-3)
    assert row(r, "separation")["margin"] == pytest.approx(lo / (1.4 * (1 - 0.5 * 0.1617) * 1924.2) - 1, rel=5e-3)


def test_bolt_holes_keep_their_distance_from_the_rim():
    """NASA-STD-5020: hole centre to edge at least 1.5 diameters. M8 on 90 mm needs a rim of 90 + 2 x 12 = 114 mm. 108 mm leaves 9 mm, 1.125 diameters: 9/12 - 1 = -0.25."""
    assert row(run(joint()), "rim")["status"] == "PASS" and row(run(joint(outer_diameter=0.1139)), "rim")["status"] == "FAIL"
    short = run(joint(outer_diameter=0.108))
    assert row(short, "rim")["margin"] == pytest.approx(-0.25) and row(short, "edge")["status"] == "PASS" and J.status(short["rows"]) == "FAIL"
    big = [s for s in J.size(joint(thickness=None, bolt=None, n_bolts=None), p=60e5, Sy=1.0e9, Eb=200e9, Ej=200e9, dstrain=0.0) if s["bolt"] in ("M10", "M12", "M16")]
    assert all(s["n"] is None and s["why"] in ("Bolt holes clear of the rim", "Bolt heads fit between seal and rim") for s in big), big


def test_the_end_load_bends_the_flange_from_the_bore():
    """The end load comes through the wall at the bore, 14 mm from the bolts, and not at the seal, 10 mm from them."""
    r = run(joint())
    W, F = r["clamp_load"], 1.5 * r["end_load"]
    at = lambda q, d: J.ring_stress(q, 0.090, d, 0.062, 0.114, 0.012)          # noqa: E731
    assert r["ring_stress"] == pytest.approx(at(F, 0.062) + at(W - F, 0.070)) and r["ring_stress"] > at(W, 0.070)
    parted = run(joint(n_bolts=4, preload_fraction=0.10), p=300e5)
    assert parted["ring_stress"] == pytest.approx(at(parted["clamp_load"], 0.062))          # nothing is left at the seal


def test_separation_fails_and_the_bolt_then_carries_all():
    r = run(joint(n_bolts=4, preload_fraction=0.10))
    assert row(r, "separation")["status"] == "FAIL"
    r = run(joint(n_bolts=4, preload_fraction=0.10), p=300e5)
    assert row(r, "bolt_ultimate")["value"] == pytest.approx(2.5 * 300e5 * math.pi / 4 * 0.07 ** 2 / 4)          # parted: factor times the whole load


def test_torque_uses_the_worse_nut_factor_at_each_end():
    lo, hi = J.torque_preload(15.0, 8e-3)
    assert lo == pytest.approx(15 / (0.15 * 8e-3) * 0.75 / 1.05) and hi == pytest.approx(15 / (0.11 * 8e-3) * 1.25)
    assert run(joint(torque=15.0))["preload_max"] == pytest.approx(hi)


def test_heat_changes_the_preload_on_the_unsafe_side_of_each_check():
    a, b, c = (run(joint(), dstrain=x) for x in (0.0, 4e-4, -4e-4))
    k = a["kb"] * a["kj"] / (a["kb"] + a["kj"]) * 0.024 * 4e-4
    assert b["preload_max"] - a["preload_max"] == pytest.approx(k) and b["preload_min"] == a["preload_min"]
    assert a["preload_min"] - c["preload_min"] == pytest.approx(k) and c["preload_max"] == a["preload_max"]
    assert row(run(joint(), dstrain=-0.1), "separation")["status"] == "FAIL" and "slack" in row(run(joint(), dstrain=-0.1), "separation")["why"]


def test_what_is_not_given_is_not_a_pass():
    assert row(run(joint(gasket_load=None)), "separation")["status"] == "NOT CHECKED"
    assert row(run(joint(gasket_load=None, preload_fraction=0.02)), "separation")["status"] == "FAIL"
    assert row(run(joint(), dstrain=None), "temperature")["status"] == "NOT CHECKED"
    assert row(run(joint(o_ring=None)), "seal")["status"] == "NOT CHECKED"
    assert row(run(joint(o_ring=dict(BASE["o_ring"], T_max=None))), "seal_T")["status"] == "NOT CHECKED"
    assert J.status(run(joint(thickness=0.013))["rows"]) == "PASS"


@pytest.mark.parametrize("depth,width,squeeze,fill", [(2.0e-3, 3.6e-3, "PASS", "PASS"), (2.5e-3, 3.6e-3, "FAIL", "PASS"), (1.6e-3, 3.6e-3, "FAIL", "PASS"), (2.0e-3, 2.6e-3, "PASS", "FAIL"), (3.0e-3, 3.6e-3, "FAIL", "PASS")])
def test_o_ring(depth, width, squeeze, fill):
    r = run(joint(o_ring=dict(section=2.62e-3, groove_depth=depth, groove_width=width, T_max=470.0)))
    assert (row(r, "squeeze")["status"], row(r, "fill")["status"]) == (squeeze, fill)
    assert row(r, "squeeze")["value"] == pytest.approx(1 - depth / 2.62e-3)


def test_sizes_pass_and_one_bolt_fewer_does_not():
    j = joint(thickness=None, bolt=None, n_bolts=None)
    kw = dict(p=60e5, Sy=1.0e9, Eb=200e9, Ej=200e9, dstrain=0.0)
    S = J.size(j, **kw)
    assert [s["bolt"] for s in S] == list(J.PITCH) and sum(s["n"] is not None for s in S) >= 4 and all(s["why"] for s in S if s["n"] is None)
    for s in S:
        if s["n"] is None:
            continue
        r = J.check(j, n=s["n"], bolt=s["bolt"], t=s["thickness"], **kw)
        assert not [x for x in r["rows"] if x["status"] == "FAIL"], s
        assert row(J.check(j, n=s["n"], bolt=s["bolt"], t=0.97 * s["thickness"], **kw), "flange")["status"] == "FAIL"
        if s["n"] > 4:                    # two bolts fewer fail in the bolts or the clamping, whatever the thickness
            for t in (s["thickness"], 2 * s["thickness"]):
                assert any(x["status"] == "FAIL" and x["id"] in ("bolt_yield", "bolt_ultimate", "separation") for x in J.check(j, n=s["n"] - 2, bolt=s["bolt"], t=t, **kw)["rows"]), s


def test_joint_input_checks():
    for bad in (dict(bolt_circle=0.065), dict(bolt_uts=1e8), dict(bolt_material="cheese"), dict(bolt="M7")):
        with pytest.raises(ValidationError):
            joint(**bad)


@pytest.fixture(scope="module")
def design():
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d["structures"]["joints"] = [THICK, {k: v for k, v in THICK.items() if k not in ("thickness", "bolt", "n_bolts")} | dict(label="chamber to nozzle")]
    d["cooling"][0]["n_stations"] = 40
    d.update(losses=None, transient=None)
    return d


def test_engine_command_line_and_hand_calculation(design, tmp_path, capsys):
    from bsep_sim.validation import handcalc
    cfg = EngineConfig.model_validate(design)
    res = analysis.analyze(cfg)
    a, b = res.joints
    assert a["status"] == "PASS" and b["status"] == "NOT CHECKED" and b["sizes"] and a["pressure"] > 40e5
    assert any(f.startswith("JOINT chamber to nozzle: NOT CHECKED") for f in res.flags) and not any(f.startswith("JOINT injector") for f in res.flags)
    rows = [r for r in handcalc.engine_checks(res) if r.sim == "Joints"]
    assert len(rows) == 3 and all(r.status == "lines up" for r in rows), [(r.quantity, r.ratio) for r in rows]
    f = tmp_path / "d.yaml"
    f.write_text(yaml.safe_dump(design), encoding="utf-8")
    assert cli.main(["joints", str(f), "-o", str(tmp_path / "j.csv")]) == 0 and cli.main(["joints", str(f), "--strict"]) == 3
    out = capsys.readouterr().out
    assert "injector to chamber: PASS" in out and "smallest that passes" in out and "UNVALIDATED" in out and "Flange ring" in (tmp_path / "j.csv").read_text(encoding="utf-8")
    design2 = {**design, "structures": {**design["structures"], "joints": [dict(BASE, thickness=0.003)]}}
    f.write_text(yaml.safe_dump(design2), encoding="utf-8")
    assert cli.main(["joints", str(f)]) == 3 and "FAIL" in capsys.readouterr().out


def test_a_given_maximum_below_the_feed_does_not_count(design):
    """The design gives 60 bar for the jacket and its feed can deliver 72 bar absolute. A joint at 60 bar read a margin of 3.34 against opening, and 2.67 at the pressure it can see."""
    cfg = EngineConfig.model_validate({**design, "structures": dict(design["structures"], meop_g=6e6)})
    feed = cfg.feed.p_fuel_delivery - cfg.operating.p_amb
    assert cfg.structures.meop_g < feed and analysis.analyze(cfg).joints[0]["pressure"] == pytest.approx(feed)
    high = analysis.analyze(EngineConfig.model_validate({**design, "structures": dict(design["structures"], meop_g=9e6)})).joints[0]
    assert high["pressure"] == 9e6 and high["basis"] == "structures.meop_g"
    own = analysis.analyze(EngineConfig.model_validate({**design, "structures": dict(design["structures"], joints=[dict(design["structures"]["joints"][0], pressure=5e6)])})).joints[0]
    assert own["pressure"] == 5e6                                                                 # a joint that sees only the chamber


def one(design, joint=None, **s):
    """The first joint of the design with changes to the joint and to the structures block."""
    top = {k: s.pop(k) for k in ("liner", "feed") if k in s}
    d = {**design, **top, "structures": dict(design["structures"], joints=[dict(THICK, **(joint or {}))], **s)}
    return analysis.analyze(EngineConfig.model_validate(d), run_regen=False)


def test_the_joint_sees_the_oxidiser_pressure(design):
    """The review case: with 500 bar on the oxidiser side the joint was checked at 71 bar and passed."""
    r = one(design, feed=dict(design["feed"], p_ox_delivery=500e5)).joints[0]
    assert r["pressure"] == pytest.approx(500e5 - 101325.0, rel=1e-3) and "oxidiser" in r["basis"] and r["status"] == "FAIL"
    own = one(design, dict(pressure=5e6)).joints[0]
    assert "given for this joint, below the" in own["basis"]


@pytest.mark.parametrize("change,s", [(dict(T_flange=50.0, T_bolt=50.0), {}), (dict(T_flange=1500.0, T_bolt=1500.0, T_seal=400.0), {}), ({}, dict(liner="GRCop42_LPBF_HIP"))])
def test_a_joint_outside_the_data_does_not_stop_the_engine(design, change, s):
    """The review case: a flange at 50 K or 1500 K, or a liner without strength data, ended the whole analysis."""
    res = one(design, change, **s)
    j = res.joints[0]
    assert res.summary["cstar"] > 1000 and j["status"] == "NOT CHECKED" and not j["sizes"]
    assert any(f.startswith("JOINT injector to chamber: NOT CHECKED") and "held for the" in f for f in res.flags)
    assert row(j, "squeeze")["status"] == "PASS"                                                  # the ring is still checked


def test_a_factor_below_one_fails(design):
    j = one(design, proof_factor=0.1, burst_factor=0.1).joints[0]
    assert j["status"] == "FAIL" and "proof factor 0.1, burst factor 0.1" in row(j, "factors")["why"] and not j["sizes"]
    assert one(design, proof_factor=1.2, burst_factor=1.5).joints[0]["status"] == "PASS"


def test_sizes_do_not_pass_what_was_not_checked(design, tmp_path, capsys):
    j = one(design, dict(gasket_load=None)).joints[0]
    assert any(s["n"] for s in j["sizes"]) and j["sizes_open"] == ["Joint stays closed"]
    assert one(design).joints[0]["sizes_open"] == []
    f = tmp_path / "d.yaml"
    f.write_text(yaml.safe_dump({**design, "structures": dict(design["structures"], joints=[dict(BASE, gasket_load=None)])}), encoding="utf-8")
    cli.main(["joints", str(f)])
    out = capsys.readouterr().out
    assert "smallest that passes" not in out and "still open: joint stays closed" in out


def test_other_results_do_not_move(design):
    on = analysis.analyze(EngineConfig.model_validate(design))
    off = analysis.analyze(EngineConfig.model_validate({**design, "structures": {k: v for k, v in design["structures"].items() if k != "joints"}}))
    assert on.summary == pytest.approx(off.summary, nan_ok=True)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_card_in_the_app(design):
    from bsep_sim.server import st_tasks

    class Ctx:
        def progress(self, *a):
            pass

    def show(d, tasks, steps=({"card": "joints"},)):
        job = dict(script="r15_joints.js", cfg=json.loads(d.model_dump_json()), tasks=tasks, ids=["jointsBody"], steps=list(steps))
        r = subprocess.run([shutil.which("node"), str(ROOT / "tests/cae_cards.js")], input=json.dumps(job), capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr[-500:]
        return json.loads(r.stdout)
    cfg = EngineConfig.model_validate(design)
    d = json.loads(json.dumps(st_tasks.joints(cfg, {}, Ctx())))
    o = show(cfg, {"st-joints": d}, ({"card": "joints"}, {"stage": "structure"}))
    h = o["html"]["jointsBody"]
    assert h.count('class="rg pass"') == 12 and 'class="rg fail"' not in h and "Smallest that passes" in h and h.count("Not checked") == 2 and 'id="jointsBody"' in o["stage"]
    d["joints"][0]["rows"][0].update(status="FAIL", margin=-0.2)
    h = show(cfg, {"st-joints": d})["html"]["jointsBody"]
    assert h.count('class="rg fail"') == 1 and "0.20" in h
    none = EngineConfig.model_validate({**design, "structures": {k: v for k, v in design["structures"].items() if k != "joints"}})
    assert "No joint in this design" in show(none, {})["html"]["jointsBody"] and st_tasks.joints(none, {}, Ctx())["joints"] == []
