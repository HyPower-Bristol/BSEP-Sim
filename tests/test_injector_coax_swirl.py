"""Coaxial swirl element: sheets against recess, tolerance, chugging margin, face layout, structured geometry and an
external injector (docs/models/injector-coax-swirl.md)."""
import csv
import math
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.injector import coax_swirl as cx
from bsep_sim.injector import design, layout
from bsep_sim.injector import swirl as sw

ROOT = Path(__file__).resolve().parents[1]

# Yoon and Ahn 2018, injector no. 1 (water): inner and outer swirl nozzles
INNER = sw.SwirlGeometry(R_n=1.75e-3, R_in=2.45e-3, r_in=0.74e-3, n=8)
OUTER = sw.SwirlGeometry(R_n=3.75e-3, R_in=3.25e-3, r_in=0.43e-3, n=4)


def _config(**injector):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d["injector"].update(injector)
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(_config())


def _size(res, **injector):
    return design.size(res, _config(**injector).injector)


def _published(swirler):
    with open(ROOT / "data" / "extracted" / "injector" / "yoon_ahn2018_reference_model_lines.csv", encoding="utf-8") as f:
        return sorted(float(r["level_deg"]) for r in csv.DictReader(f) if r["fig"] == "Fig7a" and r["swirler"] == swirler)


def test_sheets_reproduce_the_published_model_lines():
    i = cx.nozzle_state(INNER, 998.0, 5e5, model="inviscid")
    o = cx.nozzle_state(OUTER, 998.0, 5e5, model="inviscid")
    s = cx.sheets(i, o, recess=4.5e-3)
    a = s["angles_full_deg"]
    inner_alone, inner_exit = _published("inner")
    assert a["inner_exit"] == pytest.approx(inner_exit, abs=0.05)
    assert a["outer_exit"] == pytest.approx(_published("outer")[0], abs=0.05)
    assert a["inner_through_outer_nozzle"] == pytest.approx(inner_alone, abs=0.05)
    # the paper's recess numbers: 3.6 mm of recess is RN 1.00 and 4.5 mm is RN 1.25
    assert s["collision_length_mm"] == pytest.approx(3.6, abs=0.03)
    assert s["recess_number"] == pytest.approx(1.25, abs=0.01)
    assert s["mixing"] == "inside the outer nozzle"
    assert cx.sheets(i, o, recess=1.9e-3)["mixing"] == "outside the injector"


def test_combined_sheet_is_a_momentum_balance():
    i = cx.nozzle_state(INNER, 998.0, 5e5, model="inviscid")
    o = cx.nozzle_state(OUTER, 998.0, 5e5, model="inviscid")
    axial = i["mdot"] * i["U"] + o["mdot"] * o["U"]
    radial = i["mdot"] * i["V"] + o["mdot"] * o["V"]
    a = cx.sheets(i, o)["angles_full_deg"]["combined_outside"]
    assert a == pytest.approx(2 * math.degrees(math.atan(radial / axial)))


@pytest.mark.parametrize("g", [INNER, OUTER])
def test_flow_sensitivity_matches_the_inviscid_derivative(g):
    phi = sw.phi_from_A(g.A)
    dmu_dA = (1.5 + phi / (2 * (2 - phi))) / (-1.5 - phi / (1 - phi))        # dln mu / dln A
    s = cx.flow_sensitivity(g, 998.0, 5e5, model="inviscid")
    assert s["nozzle bore diameter"] == pytest.approx((2 + dmu_dA) / (2 * g.R_n), rel=1e-3)
    assert s["inlet hole diameter"] == pytest.approx(-2 * dmu_dA / (2 * g.r_in), rel=1e-3)
    assert s["inlet arm radius"] == pytest.approx(dmu_dA / g.R_in, rel=1e-3)


def test_tolerance_gives_the_worst_case_flow_and_mixture_ratio(res):
    out = _size(res, layout=dict(tolerance=2e-5))
    t = out["coax"]["tolerance"]
    e = {k: sum(abs(r["flow_pct_per_0p01mm"]) * 2 for r in t["sensitivity"] if r["circuit"].startswith(k))
         for k in ("LOx", "fuel")}
    assert t["worst_case"]["ox"]["flow_pct"] == pytest.approx(e["LOx"])
    assert t["of_high"] == pytest.approx(1.2 * (1 + e["LOx"] / 100) / (1 - e["fuel"] / 100))
    dp = out["coax"]["dp"][0]["design_bar"]
    assert t["worst_case"]["ox"]["dp_low_bar"] == pytest.approx(dp / (1 + e["LOx"] / 100) ** 2)


def test_chug_margin_and_largest_lag(res):
    ch = _size(res)["coax"]["chug"]
    # equal dP/Pc = 0.2 on both circuits: the gains sum to 1 / (2 x 0.2), and 0.5 makes the sum 1
    assert ch["cases"][0]["gain_sum"] == pytest.approx(2.5, rel=1e-4)
    assert ch["margin"] == pytest.approx(-1.5, rel=1e-4)
    assert ch["dp_over_pc_ox_needed"] == pytest.approx(0.5, rel=1e-4)
    w = math.sqrt(2.5 ** 2 - 1)
    assert ch["max_total_lag_ms"] == pytest.approx((math.pi - math.atan(w)) / w * ch["theta_g_ms"], rel=1e-4)
    assert [c["case"] for c in ch["cases"][1:]] == ["Cd low by " + r["residual"] for r in _size(res)["residuals"]]


def test_pressure_drop_is_shown_with_the_held_cd_error(res):
    out = _size(res)
    for row, r in zip(out["coax"]["dp"], ("dp_ox_bar", "dp_fuel_bar")):
        want = [x[r] for x in out["residuals"]]
        assert row["with_error_high_bar"] == pytest.approx(max(want), rel=1e-4)
        assert row["design_bar"] < row["with_error_low_bar"] < row["with_error_high_bar"]
    assert any("6 to 63 %" in f for f in out["coax"]["flags"])


def test_one_ring_has_equal_wall_and_element_gaps():
    rings = layout.auto_rings(6, 4.7, 30.9, steps=400)
    assert [r[0] for r in rings] == [6]
    assert rings[0][1] == pytest.approx((30.9 + 4.7) / (2 * math.sin(math.pi / 6) + 1), abs=0.1)


def test_default_layout_reports_what_is_missing_and_what_fails(res):
    assert _size(res)["face"]["buildable"] is True
    face = _size(res, rbar_in_fuel=1.0)["face"]
    assert len(face["elements"]) == 6
    assert "igniter position and size" in face["incomplete"] and "seal grooves" in face["incomplete"]
    bad = [c for c in face["checks"] if not c["ok"]]
    # 3 fuel inlets on an arm radius equal to the nozzle radius break into the 0.5 mm post allowance
    assert [c["name"] for c in bad] == ["fuel inlets clear of the LOx post"]
    assert face["buildable"] is False and "rbar_in_fuel" in bad[0]["fix"]


FULL = dict(rbar_in_fuel=1.1, layout=dict(
    recess=1.0e-3, post_wall=0.4e-3, tolerance=2e-5, plate_thickness=12e-3, plate_outer_diameter=110e-3,
    igniter=dict(radius=0.0, diameter=8e-3), pressure_port=dict(radius=24e-3, angle_deg=30.0, diameter=3e-3),
    seals=[dict(name="chamber", mean_diameter=80e-3, width=3e-3, depth=2e-3)]))


def test_complete_layout_can_be_built(res):
    face = _size(res, **FULL)["face"]
    assert face["incomplete"] == []
    assert [c["name"] for c in face["checks"] if not c["ok"]] == []
    assert face["buildable"] is True
    assert face["post_outer_d_mm"] is not None and face["ports"][0]["name"] == "igniter"


@pytest.mark.parametrize("change,failing", [
    (dict(seals=[dict(name="chamber", mean_diameter=63e-3, width=3e-3, depth=2e-3)]), "groove outside the chamber bore"),
    (dict(seals=[dict(name="chamber", mean_diameter=80e-3, width=3e-3, depth=11.5e-3)]), "web under the groove"),
    (dict(pressure_port=dict(radius=18e-3, diameter=3e-3), rings=[dict(n=6, radius=18e-3)]), "pressure port to element"),
    (dict(rings=[dict(n=5, radius=18e-3)]), "rings hold the element count"),
    (dict(rings=[dict(n=6, radius=28e-3)]), "element body inside the chamber bore"),
    (dict(min_hole=1.6e-3), "inlet hole diameter"),
    (dict(min_post_wall=0.5e-3), "LOx post wall"),
    (dict(recess=9e-3), "recess within the fuel nozzle length"),
])
def test_layout_that_cannot_be_built_is_flagged(res, change, failing):
    face = _size(res, rbar_in_fuel=1.1, layout={**FULL["layout"], **change})["face"]
    assert face["buildable"] is False
    assert any(failing in c["name"] for c in face["checks"] if not c["ok"])


def test_injector_block_rejects_unknown_layout_fields():
    with pytest.raises(ValueError):
        _config(layout=dict(recesss=1e-3))
