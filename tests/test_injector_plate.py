# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Injector face plate and propellant dome under feed pressure (injector/plate.py, docs/models/injector-plate.md)."""
import csv
import math
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.injector import design, plate
from bsep_sim.server import tier3
from bsep_sim.structures import checks as ck, survival as sv

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
FACE = dict(radius=0.031, thickness=0.012, T=600.0, material="IN718_wrought_Haynes")
DOME = dict(radius=0.031, thickness=0.003, height=0.031, T=293.15, material="IN718_wrought_Haynes", behind="ox")


def _config(**structures):
    d = io.load(DEMO).model_dump(mode="json")
    d.update(losses=None, transient=None)
    d["structures"].update(structures)
    return EngineConfig.model_validate(d)


def _task(**structures):
    return tier3.TASKS["injector_plate"](_config(**structures), {}, tier3.Ctx())


def _status(out):
    return {r["name"]: r["status"] for r in out["rows"]}


# ---------- formulas ----------
def test_plate_stress_and_deflection_by_hand():
    """10 MPa on a steel plate of 40 mm radius and 4 mm: a / t = 10, D = 200e9 x 0.004^3 / (12 x 0.91) = 1172.2 N m."""
    c, s = (plate.flat_plate(10e6, 0.04, 0.004, 200e9, 0.3, k) for k in plate.EDGES)
    assert c["stress"] == pytest.approx(0.75 * 10e6 * 100) and s["stress"] == pytest.approx(1.2375 * 10e6 * 100)
    assert c["deflection"] == pytest.approx(10e6 * 0.04 ** 4 / (64 * 1172.16), rel=1e-4) and s["deflection"] / c["deflection"] == pytest.approx(5.3 / 1.3)
    old = sv.clamped_plate(10e6, 0.04, 0.004, 200e9, 0.3, 1e9)                          # written before and apart from this one
    assert (old["sigma_edge"], old["deflection"]) == pytest.approx((c["stress"], c["deflection"]))


def test_hemisphere_against_the_exact_thick_sphere():
    """Lame: the intensity on the inside of a sphere is 3 p ro^3 / (2 (ro^3 - ri^3))."""
    for t in (0.0008, 0.002, 0.004):
        ro = 0.04 + t
        assert plate.shell_dome(10e6, 0.04, 0.04, t)["stress"] == pytest.approx(1.5 * 10e6 * ro ** 3 / (ro ** 3 - 0.04 ** 3), rel=0.006)


def test_ellipsoid_membrane_forces_balance_the_pressure():
    """At the rim the meridian carries p pi a^2 over 2 pi a t. The crown is a sphere of radius a^2 / b. A 2:1 rim is squeezed by p a / t."""
    q = plate.shell_dome(1e6, 0.1, 0.05, 0.002)
    assert q["meridian"] * 2 * math.pi * 0.1 * 0.002 == pytest.approx(1e6 * math.pi * 0.01)
    assert q["crown"] == pytest.approx(1e6 * 0.2 / (2 * 0.002)) and q["hoop"] == pytest.approx(-1e6 * 0.1 / 0.002)
    assert q["where"] == "rim" and q["stress"] == pytest.approx(75e6 * plate.COVER)


def test_formulas_against_calculix():
    """data/verification/injector_plate_calculix.csv, written by tools/validate_injector_plate.py. No stress reads more than 3 % low."""
    rows = list(csv.DictReader((ROOT / "data/verification/injector_plate_calculix.csv").open(encoding="utf-8")))
    assert len(rows) == 34
    for r in rows:
        t, fe = float(r["t_over_a"]) * 0.04, float(r["stress_calculix_MPa"]) * 1e6
        if r["part"] == "dome":
            if float(r["t_over_a"]) <= plate.THIN_SHELL:
                assert 0.97 < plate.shell_dome(10e6, 0.04, float(r["height_over_radius"]) * 0.04, t)["stress"] / fe < 1.09
        else:
            q = plate.flat_plate(10e6, 0.04, t, 200e9, 0.3, r["part"].split()[-1])
            assert q["stress"] / fe == pytest.approx(1, abs=0.03) and float(r["t_over_a"]) <= plate.THIN_PLATE
            if float(r["t_over_a"]) <= 0.1:
                assert q["deflection"] / (float(r["deflection_calculix_mm"]) * 1e-3) == pytest.approx(1, abs=0.04)


def test_metal_between_the_holes_by_hand():
    square = [(x, y, 0.004) for x in (0.0, 0.02) for y in (0.0, 0.02)]
    assert plate.ligament(square, 0.03) == pytest.approx(1 - 8 / 20) and plate.ligament([(0, 0, 0.006)], 0.03) == pytest.approx(0.8)
    assert plate.ligament([(0, 0, 0.006), (0.01, 0, 0.006)], 0.03) < 0 and plate.ligament([(0, 0, 0.001), (0, 0, 0.002)], 0.03) < 0
    assert plate.ligament([(0, 0, 0.012), (0.02, 0, 0.005)], 0.03) == pytest.approx(1 - 17 / 20)          # a port of its own size


def test_the_igniter_port_counts_as_a_hole():
    """A port of 24 mm on the axis leaves far less metal than two elements do. The plate passed on the distance between the elements alone."""
    d = _config(injector_plate=dict(FACE, thickness=0.006)).model_dump(mode="json")
    d["injector"]["layout"] = dict(igniter=dict(radius=0.0, diameter=0.024))
    cfg = EngineConfig.model_validate(d)
    out = tier3.TASKS["injector_plate"](cfg, {}, tier3.Ctx())
    g = design.size(analysis.analyze(cfg.model_copy(update=dict(structures=None))))["geometry"]
    e = g["element"]["fuel"]
    body = math.hypot(e["inlet_arm_radius_mm"] + e["inlet_hole_d_mm"] / 2, e["inlet_length_mm"])
    ring = math.hypot(g["elements"][0]["x_mm"], g["elements"][0]["y_mm"])
    assert out["parts"]["injector_plate"]["ligament"] == pytest.approx(1 - (12 + body) / ring, rel=1e-3) and out["rows"][0]["status"] == ck.FAIL


# ---------- in a design ----------
def test_demo_plate_by_hand():
    """72 bar absolute behind the plate, 1.5 for proof: 106.5 bar. Simple edge 1.2375 x 10.65 MPa x (31 / 12)^2, over the metal between six
    elements on the ring the layout gives them."""
    out = _task(injector_plate=FACE, meop_g=None)
    r = out["parts"]["injector_plate"]
    cfg = _config(injector_plate=FACE)
    d = design.size(analysis.analyze(cfg.model_copy(update=dict(structures=None))))["geometry"]
    ring = math.hypot(d["elements"][0]["x_mm"], d["elements"][0]["y_mm"])
    e = d["element"]["fuel"]
    body = math.hypot(e["inlet_arm_radius_mm"] + e["inlet_hole_d_mm"] / 2, e["inlet_length_mm"])
    share = 1 - 2 * body / ring                                                          # six on a ring stand one radius apart
    p = 1.5 * (72e5 - 101325)
    nu = sv.Props(cfg.model_copy(update=dict(liner="IN718_wrought_Haynes"))).nu(600.0)
    assert r["ligament"] == pytest.approx(share, rel=1e-3)
    assert r["proof"]["stress"] == pytest.approx(3 * (3 + nu) / 8 * p * (31 / 12) ** 2 / share, rel=1e-3) and r["proof"]["edge"] == "simple"
    assert r["MS"] == pytest.approx(r["Sy"] / r["proof"]["stress"] - 1) and r["MS_burst"] == pytest.approx(r["Su"] / r["burst"]["stress"] - 1)
    assert r["running"]["pressure"] == pytest.approx(8e5) and r["running"]["stress"] < 0.1 * r["proof"]["stress"]


def test_a_part_of_the_needed_thickness_just_passes():
    for key, block in (("injector_plate", dict(FACE, thickness=0.006)), ("injector_dome", dict(DOME, thickness=0.0005)),
                       ("injector_dome", dict(DOME, radius=0.1, height=0.1, thickness=0.001, material="OFHC_annealed"))):          # soft: the pressure itself is a large part of the strength
        need = _task(**{key: block})["parts"][key]["needed"]
        r = _task(**{key: dict(block, thickness=need)})["parts"][key]
        assert min(r["MS"], r["MS_burst"]) == pytest.approx(0, abs=1e-6)


def test_verdicts():
    names = [f"{n} at {w} pressure" for n in ("Injector plate", "Propellant dome") for w in ("proof", "burst")]
    good = _task(injector_plate=dict(FACE, thickness=0.009), injector_dome=DOME)
    assert _status(good) == dict.fromkeys(names, ck.PASS)
    thin = _status(_task(injector_plate=dict(FACE, thickness=0.002), injector_dome=dict(DOME, thickness=0.0001)))
    assert thin == dict.fromkeys(names, ck.FAIL)
    only = _task(injector_dome=DOME)
    assert _status(only)[names[0]] == ck.NOT and "needs structures.injector_plate" in only["rows"][0]["why"]


@pytest.mark.parametrize("change, why", [(dict(T=None), "structures.injector_plate.T"), (dict(material=None), "structures.injector_plate.material"), (dict(thickness=0.012), "above 0.3"),
                                         (dict(material="GRCop42_LPBF_HIP"), "no data"), (dict(T=1300.0, thickness=0.0092, radius=0.0309, ligament_efficiency=1.0), None)])
def test_what_cannot_be_checked_is_not_a_pass(change, why):
    rows = _task(injector_plate=dict(FACE, thickness=0.009) | change)["rows"][:2]
    assert all(r["status"] != ck.PASS for r in rows)
    if why:
        assert all(r["status"] == ck.NOT and why in r["why"] for r in rows)


def test_holes_without_a_layout_are_not_ignored():
    d = _config(injector_plate=dict(FACE, thickness=0.009)).model_dump(mode="json")
    d.update(injector=None)
    out = tier3.TASKS["injector_plate"](EngineConfig.model_validate(d), {}, tier3.Ctx())
    assert out["rows"][0]["status"] == ck.NOT and "ligament_efficiency" in out["rows"][0]["why"]


def test_printed_metal_takes_the_printed_strength_and_is_not_a_pass():
    was, out = (_task(printed=k, injector_dome=DOME) for k in ("wrought", "lpbf_AB_Li2024"))
    assert out["rows"][2]["status"] == ck.NOT and "printed" in out["rows"][2]["why"] and out["parts"]["injector_dome"]["Sy"] < 0.8 * was["parts"]["injector_dome"]["Sy"]
    thin = dict(DOME, thickness=was["parts"]["injector_dome"]["needed"] * 1.02)
    assert _task(injector_dome=thin)["rows"][3]["status"] == ck.PASS and ck.FAIL in _status(_task(printed="lpbf_AB_Li2024", injector_dome=thin)).values()


def test_a_dome_lower_than_those_compared_is_not_a_pass():
    r = _task(injector_dome=dict(DOME, height=0.012))["rows"][2]
    assert r["status"] == ck.NOT and "below 0.5" in r["why"]


def test_the_jacket_pressure_never_lowers_the_feed_pressure():
    """The demo has 72 bar absolute at both inlets. A jacket MEOP of 60 bar stays under that, and the demo's own 72 bar gauge is above it."""
    assert _task(injector_plate=FACE, meop_g=60e5)["parts"]["injector_plate"]["pressure"] == pytest.approx(72e5 - 101325)
    own = _task(injector_plate=FACE)["parts"]["injector_plate"]
    assert (own["pressure"], own["basis"]) == (72e5, "structures.meop_g")
    high = _task(injector_plate=FACE, meop_g=115e5)["parts"]["injector_plate"]
    assert (high["pressure"], high["basis"]) == (115e5, "structures.meop_g")


def test_an_engine_without_a_jacket_has_its_plate_judged_in_the_report():
    from bsep_sim.report import document
    from bsep_sim.report.collect import ReportData
    d = _config(injector_plate=dict(FACE, thickness=0.002)).model_dump(mode="json")
    d.update(cooling=None)
    cfg = EngineConfig.model_validate(d)
    res = analysis.analyze(cfg)
    rows = {r[0]: r[3] for r in document.checks(ReportData(cfg, res))}
    assert rows["Injector plate at proof pressure"] == rows["Injector plate at burst pressure"] == "FAIL" and rows["Wall strength"] == "NOT CHECKED"
    assert ck.of(res)["verdict"] == ck.FAIL and not any(n.startswith("Propellant dome") for n in rows)


def test_each_part_takes_the_pressure_of_its_propellant():
    d = _config(injector_plate=dict(FACE, behind="fuel"), injector_dome=DOME, meop_g=None).model_dump(mode="json")
    d["feed"].update(p_ox_delivery=9e6, p_fuel_delivery=7.2e6)
    p = tier3.TASKS["injector_plate"](EngineConfig.model_validate(d), {}, tier3.Ctx())["parts"]
    amb = d["operating"]["p_amb"]
    assert p["injector_plate"]["pressure"] == pytest.approx(7.2e6 - amb) and p["injector_dome"]["pressure"] == pytest.approx(9e6 - amb)
    d["structures"]["injector_plate"]["behind"] = None
    assert tier3.TASKS["injector_plate"](EngineConfig.model_validate(d), {}, tier3.Ctx())["parts"]["injector_plate"]["basis"] == "feed.p_ox_delivery - ambient"


@pytest.mark.parametrize("kind", ["shear_coax", "unlike_doublet", "showerhead", "pintle", "simplex_swirl"])
def test_every_element_type_gives_its_holes(kind):
    e = dict(cd_ox=0.7, cd_fuel=0.7)
    e = {"pintle": dict(e, pintle_diameter=0.015, n_ports=16, port="slot", blockage=0.5), "simplex_swirl": dict(cone_fuel_deg=90.0)}.get(kind, e)
    d = _config(injector_plate=dict(FACE, thickness=0.009)).model_dump(mode="json")
    d["injector"] = dict(type=kind, n_elements=1 if kind == "pintle" else 4, element=e, layout=dict(post_wall=0.0005) if kind == "shear_coax" else None)
    r = tier3.TASKS["injector_plate"](EngineConfig.model_validate(d), {}, tier3.Ctx())["parts"]["injector_plate"]
    assert 0 < r["ligament"] < 1 and r["proof"]["stress"] == pytest.approx(r["proof"]["solid"] / r["ligament"])


def test_structure_page_gets_the_margins_of_both_parts():
    j = tier3.TASKS["survival"](_config(injector_plate=FACE, injector_dome=dict(DOME, material=None)), {}, tier3.Ctx())["joints"]
    assert j["injector_plate"]["MS"] > 0 and j["injector_plate"]["MS_burst"] > 0
    assert j["injector_dome"]["blank"] == ["structures.injector_dome.material"]          # the page reads this as NOT CHECKED


def test_check_list_command_line_and_report_carry_the_rows(tmp_path, capsys):
    import yaml
    cfg = _config(injector_plate=dict(FACE, thickness=0.002), injector_dome=DOME)
    f = tmp_path / "e.yaml"
    f.write_text(yaml.safe_dump(cfg.model_dump(mode="json")), encoding="utf-8")
    assert cli.main(["checks", str(f)]) == 3
    text = capsys.readouterr().out
    assert "FAIL        Injector plate at proof pressure" in text and "PASS        Propellant dome at burst pressure" in text and "metal between the holes" in text
    r = analysis.analyze(cfg)
    assert "Injector plate at burst pressure" in r.survival["checklist"]["failed"]
