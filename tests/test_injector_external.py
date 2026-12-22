"""A finished injector (config injector.external): every result must use the same measured values
(docs/models/injector-geometry.md). Made-up numbers on the demo engine."""
import math
import re
import time

import pytest

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.injector import coax_swirl, cstar_model, design, drawing, external, layout, types
from test_injector_geometry import _config
from test_injector_types import CASES, _config as typed_config

OX = dict(cd=0.12, cone_deg=90.0, nozzle_diameter=7.0e-3, nozzle_length=8.0e-3, chamber_diameter=11.0e-3, inlet_count=4,
          inlet_diameter=1.8e-3, arm_radius=4.2e-3, inlet_length=3.0e-3)
FUEL = dict(cd=0.06, cone_deg=70.0, nozzle_diameter=10.0e-3, nozzle_length=7.0e-3, chamber_diameter=14.0e-3, inlet_count=5,
            inlet_diameter=1.4e-3, arm_radius=5.9e-3, inlet_length=3.5e-3)
EVERY = dict(source="made-up bench report 12", measured_fluid="water", recess=2.0e-3, post_wall=0.6e-3, ox=OX, fuel=FUEL)


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(_config())


def _size(res, ext=None, **kw):
    return design.size(res, _config(**(dict(external=ext) if ext else {}), **kw).injector)


# the other element types: every field a passage shape takes, and every top-level field
SHAPE = dict(swirl=(OX, FUEL),
             round=(dict(cd=0.8, hole_diameter=2.1e-3, hole_length=11e-3), dict(cd=0.65, hole_diameter=1.9e-3, hole_length=9e-3)),
             annulus=(dict(cd=0.8, annulus_inner_diameter=19e-3, annulus_outer_diameter=21e-3),
                      dict(cd=0.65, annulus_inner_diameter=19e-3, annulus_outer_diameter=21e-3)),
             port=(dict(cd=0.8, slot_width=1.5e-3, slot_height=1.2e-3, hole_count=14), None))
TOPS = dict(recess=1.5e-3, post_wall=0.6e-3, impingement_distance=12e-3, pintle_diameter=18e-3, skip_distance=15e-3)


def _every(kind):
    return dict(source="made-up bench report 12", measured_fluid="water",
                **{k: TOPS[k] for k in types.EXTERNAL_TOP[kind]},
                **{key: SHAPE[types.shape(kind, key)][i] for i, key in enumerate(("ox", "fuel"))})


def test_the_test_sets_every_field():
    assert set(OX) == set(FUEL) == types.SWIRL_FIELDS | {"cd"}
    assert {"recess", "post_wall"} == types.EXTERNAL_TOP["coax_swirl"] == set(EVERY) - {"source", "measured_fluid", "ox", "fuel"}
    given = set().union(*(set(v) for pair in SHAPE.values() for v in pair if v))
    assert given == set(external.ExternalCircuit.model_fields)
    assert set(TOPS) == set(external.External.model_fields) - {"source", "measured_fluid", "ox", "fuel"}


NAMES = dict(hole_diameter="hole_d_mm", hole_length="hole_length_mm", annulus_inner_diameter="inner_d_mm",
             annulus_outer_diameter="outer_d_mm", slot_width="port_width_mm", slot_height="port_height_mm",
             nozzle_diameter="nozzle_bore_d_mm", nozzle_length="nozzle_length_mm", chamber_diameter="swirl_chamber_d_mm",
             inlet_diameter="inlet_hole_d_mm", arm_radius="inlet_arm_radius_mm", inlet_length="inlet_length_mm")
COUNTS = dict(hole_count="port_count", inlet_count="inlet_count")
TOP_NAMES = dict(recess="recess_mm", post_wall="post_wall_mm", impingement_distance="impingement_distance_mm",
                 pintle_diameter="pintle_d_mm", skip_distance="skip_distance_mm")


@pytest.mark.parametrize("kind", CASES)
def test_every_type_uses_the_measured_values_everywhere(res, kind):
    x = _every(kind)
    if kind == "single_swirl":                              # the annulus goes round the given nozzle and post
        x["fuel"] = dict(x["fuel"], annulus_inner_diameter=8.4e-3, annulus_outer_diameter=10e-3)
    out = design.size(res, typed_config(kind, external=x).injector)
    g, pc, n = out["geometry"], res.config.operating.pc, out["n_elements"]
    el, dps = g["element"], []
    for i, key in enumerate(("ox", "fuel")):
        c, p, row, jet, given = g["circuits"][key], el[key], out["elements"][i], out["jets"]["circuits"][i], x[key]
        for f, v in given.items():
            if f in NAMES:
                assert p[NAMES[f]] == pytest.approx(v * 1e3), f
            elif f in COUNTS:
                assert p[COUNTS[f]] == v
        want = (c["mdot_kg_s"] / (n * given["cd"] * p["area_mm2"] * 1e-6)) ** 2 / (2 * row["rho"]) / 1e5
        dps.append(row["dp_bar"])
        assert row["dp_bar"] == pytest.approx(want, rel=2e-2)            # the density follows the inlet pressure
        assert c["cd"] == row["Cd"] == given["cd"] and c["dp_bar"] == row["dp_bar"] and c["dp_with_cd_error_bar"] is None
        assert jet["mdot"] * n == pytest.approx(row["mdot"]) == pytest.approx(c["mdot_kg_s"])
        assert jet["momentum_rate_N"] == pytest.approx(jet["mdot"] * jet["velocity"])
        if "cone_deg" in given:
            assert [jet["full_cone_deg"], jet["full_cone_surface_deg"], c["cone_full_deg"]] == pytest.approx([given["cone_deg"]] * 3)
        else:
            assert jet["velocity"] == pytest.approx(row["mdot"] / n / (row["rho"] * p["area_mm2"] * 1e-6), rel=1e-6)
    for f in types.EXTERNAL_TOP[kind]:
        assert el[TOP_NAMES[f]] == pytest.approx(x[f] * 1e3)
    if kind in ("shear_coax", "single_swirl"):
        middle = el["ox"].get("hole_d_mm") or el["ox"].get("nozzle_bore_d_mm")
        assert el["post_outer_d_mm"] == pytest.approx(middle + 1.2)
    assert [out["chug"]["dp_ox_over_pc"], out["chug"]["dp_fuel_over_pc"]] == pytest.approx([d * 1e5 / pc for d in dps])
    assert out["fuel_margin_bar"] == pytest.approx(res.summary["fuel_p_margin"] / 1e5 - (dps[1] - out["fluids"]["dp_fuel"] / 1e5))
    assert out["residuals"] == [] and out["source"] == g["source"] == x["source"]
    sized = design.size(res, typed_config(kind, external={k: v for k, v in dict(
        x, ox={k: v for k, v in x["ox"].items() if k != "cd"}, fuel={k: v for k, v in x["fuel"].items() if k != "cd"}).items()}).injector)
    assert sized["jets"]["momentum_ratio_ox_fuel"] == pytest.approx(out["jets"]["momentum_ratio_ox_fuel"], rel=2e-2)
    shown = drawing.views(g)
    assert shown["element"] and shown["face"]
    if kind in ("shear_coax", "pintle"):                   # an annulus given wider than the post inside it
        assert re.search(r'annulus inner <tspan data-mm="19"', drawing.sheet(g))


@pytest.mark.parametrize("kind", CASES)
def test_a_measured_cd_alone_keeps_the_sized_passages(res, kind):
    """What is left out of the block keeps its sized value, so only the pressure drop moves."""
    a = design.size(res, typed_config(kind).injector)
    cd = {k: 0.8 * r["Cd"] for k, r in zip(("ox", "fuel"), a["elements"])}
    b = design.size(res, typed_config(kind, external=dict(source="x", **{k: dict(cd=v) for k, v in cd.items()})).injector)
    for k, r, q in zip(("ox", "fuel"), a["elements"], b["elements"]):
        assert b["geometry"]["element"][k] == pytest.approx(a["geometry"]["element"][k]) if "holes" not in a["geometry"][
            "element"][k] else b["geometry"]["element"][k]["hole_d_mm"] == pytest.approx(a["geometry"]["element"][k]["hole_d_mm"])
        assert q["Cd"] == cd[k] and q["dp_bar"] == pytest.approx(r["dp_bar"] / 0.64, rel=2e-2)
    assert b["jets"]["momentum_ratio_ox_fuel"] == pytest.approx(a["jets"]["momentum_ratio_ox_fuel"], rel=1e-2)


@pytest.mark.parametrize("kind", ["single_swirl", "simplex_swirl"])
def test_an_impossible_cd_gives_no_velocities_for_the_swirl_types(res, kind, capsys):
    from bsep_sim.injector import elements
    out = design.size(res, typed_config(kind, external=dict(source="x", ox=dict(cd=0.9))).injector)
    j = out["jets"]
    assert [j["circuits"][0][k] for k in ("velocity", "momentum_rate_N", "film_mm")] == [None] * 3
    assert j["momentum_ratio_ox_fuel"] is None and j["combined_half_angle_deg"] is None and j["circuits"][1]["velocity"] > 0
    assert any("do not belong together" in f for f in out["flags"])
    elements.print_cli(out)
    assert "V - m/s" in capsys.readouterr().out and "<svg" in drawing.sheet(out["geometry"])


def test_a_wide_swirl_chamber_widens_the_body_of_the_other_types(res):
    out = design.size(res, typed_config("single_swirl", external=dict(source="x", ox=dict(chamber_diameter=40e-3))).injector)
    assert out["face"]["body_radius_mm"] == pytest.approx(20.0) and out["geometry"]["buildable"] is False


def test_an_annulus_inside_the_post_fails(res):
    out = design.size(res, typed_config("shear_coax", external=dict(source="x", fuel=dict(annulus_inner_diameter=1e-3,
                                                                                         annulus_outer_diameter=6e-3))).injector)
    assert "annulus clear of the post" in {k["name"] for k in out["geometry"]["checks"] if not k["ok"]}


def test_a_given_hole_length_sets_the_correlated_cd(res):
    ld = dict(cd_ox=None, cd_fuel=None, l_over_d_ox=4.0, l_over_d_fuel=4.0)
    a = design.size(res, typed_config("showerhead", element=ld).injector)
    d = a["geometry"]["element"]["ox"]["hole_d_mm"] * 1e-3
    b = design.size(res, typed_config("showerhead", element=ld, external=dict(source="x", ox=dict(
        hole_diameter=d, hole_length=8 * d))).injector)
    assert a["elements"][0]["Cd"] - b["elements"][0]["Cd"] == pytest.approx(0.0085 * 4, abs=0.01)


def test_every_result_uses_the_measured_values(res):
    out = _size(res, EVERY)
    g, rows, coax, fl, pc = out["geometry"], coax_swirl.design_rows(out), out["coax"], out["fluids"], res.config.operating.pc
    n = out["n_elements"]
    dps = []
    for key, given, row, jet, angle, dp in zip(("ox", "fuel"), (OX, FUEL), rows, out["jets"]["circuits"],
                                               ("inner_exit", "outer_exit"), coax["dp"]):
        mdot = (res.mdot_ox if key == "ox" else res.mdot_fuel) / n
        want = (mdot / (given["cd"] * math.pi * given["nozzle_diameter"] ** 2 / 4)) ** 2 / (2 * fl["rho_" + key]) / 1e5
        dps.append(want)
        c, e = g["circuits"][key], g["element"][key]
        assert c["cd"] == row["Cd_friction"] == given["cd"]
        assert [c["dp_bar"], row["dp_friction_bar"], dp["design_bar"]] == pytest.approx([want] * 3)
        assert c["manifold_pressure_bar"] == pytest.approx(pc / 1e5 + want) and c["dp_with_cd_error_bar"] is None
        assert [jet["mdot"], c["mdot_kg_s"] / n] == pytest.approx([mdot] * 2)
        assert jet["velocity_ideal"] == pytest.approx(math.sqrt(2 * want * 1e5 / fl["rho_" + key]))
        assert [jet["full_cone_deg"], jet["full_cone_surface_deg"], c["cone_full_deg"], row["full_cone_deg"],
                coax["sheets"]["angles_full_deg"][angle]] == pytest.approx([given["cone_deg"]] * 5)
        assert math.degrees(math.atan2(jet["velocity_tangential"], jet["velocity_axial"])) == pytest.approx(given["cone_deg"] / 2)
        assert e == dict(nozzle_bore_d_mm=pytest.approx(given["nozzle_diameter"] * 1e3),
                         nozzle_length_mm=pytest.approx(given["nozzle_length"] * 1e3),
                         swirl_chamber_d_mm=pytest.approx(given["chamber_diameter"] * 1e3), inlet_count=given["inlet_count"],
                         inlet_hole_d_mm=pytest.approx(given["inlet_diameter"] * 1e3),
                         inlet_arm_radius_mm=pytest.approx(given["arm_radius"] * 1e3),
                         inlet_length_mm=pytest.approx(given["inlet_length"] * 1e3))
    assert 2 * out["jets"]["combined_half_angle_deg"] == pytest.approx(coax["sheets"]["angles_full_deg"]["combined_outside"])
    assert g["element"]["recess_mm"] == coax["sheets"]["recess_mm"] == pytest.approx(2.0)
    assert g["element"]["post_wall_mm"] == pytest.approx(0.6) and g["element"]["post_outer_d_mm"] == pytest.approx(8.2)
    assert out["face"]["body_radius_mm"] == pytest.approx(math.hypot(5.9 + 0.7, 3.5))
    case = coax["chug"]["cases"][0]
    assert [out["chug"]["dp_ox_over_pc"], out["chug"]["dp_fuel_over_pc"]] == pytest.approx([d * 1e5 / pc for d in dps])
    assert [case["dp_ox_bar"], case["dp_fuel_bar"]] == pytest.approx(dps)
    assert out["chug"]["gain_sum"] == pytest.approx(case["gain_sum"])
    assert out["chug"]["unconditionally_stable"] == (case["margin"] > 0) == (not any("CHUG" in f for f in out["flags"]))
    assert out["residuals"] == [] and out["source"] == g["source"] == EVERY["source"]
    assert out["fuel_margin_bar"] == pytest.approx(res.summary["fuel_p_margin"] / 1e5 - (dps[1] - fl["dp_fuel"] / 1e5))
    assert any("feed.dp_inj_over_pc_ox" in f for f in out["flags"])


def test_a_measured_cd_leaves_the_flow_and_the_momentum_ratio(res):
    a, b = _size(res)["jets"], _size(res, dict(source="x", ox=dict(cd=0.12), fuel=dict(cd=0.08)))["jets"]
    assert [c["mdot"] for c in b["circuits"]] == pytest.approx([c["mdot"] for c in a["circuits"]], rel=1e-5)
    for k in ("momentum_ratio_ox_fuel", "momentum_ratio_axial_ox_fuel", "combined_half_angle_deg"):
        assert b[k] == pytest.approx(a[k], rel=1e-4)


@pytest.mark.parametrize("cd,left_out", [(0.9, True), (0.08, False)])
def test_a_measured_cd_that_no_sheet_can_have_gives_no_velocities(res, cd, left_out, capsys):
    from bsep_sim.injector import geometry, spray
    out = _size(res, dict(source="x", fuel=dict(cd=cd)))
    j, a = out["jets"], out["coax"]["sheets"]["angles_full_deg"]
    ox, fuel = j["circuits"]
    gone = [fuel[k] for k in ("velocity", "velocity_axial", "velocity_tangential", "momentum_rate_N", "film_mm")] + [
        j[k] for k in ("momentum_ratio_ox_fuel", "momentum_ratio_axial_ox_fuel", "momentum_flux_ratio_fuel_ox",
                       "velocity_ratio_fuel_ox", "combined_half_angle_deg")] + [a["combined_outside"], a["mixed_inside"]]
    assert all((v is None) == left_out for v in gone) and ox["velocity"] is not None
    for flags in (j["flags"], out["coax"]["flags"]):
        assert any("do not belong together" in f for f in flags) == left_out
    assert out["geometry"]["circuits"]["fuel"]["cd"] == cd and fuel["mdot"] == pytest.approx(res.mdot_fuel / 6)
    spray.print_cli(out)
    geometry.print_cli(out)
    assert ("V - m/s" in capsys.readouterr().out) == left_out


def test_one_measured_circuit_keeps_the_model_error_of_the_other(res):
    out = _size(res, dict(source="x", ox=dict(cd=0.12)))
    sized = _size(res)
    dp_ox = out["geometry"]["circuits"]["ox"]["dp_bar"]
    assert [r["dp_ox_bar"] for r in out["residuals"]] == pytest.approx([dp_ox] * len(out["residuals"]))
    assert [r["dp_fuel_bar"] for r in out["residuals"]] == pytest.approx([r["dp_fuel_bar"] for r in sized["residuals"]], rel=1e-5)
    assert [c["dp_ox_bar"] for c in out["coax"]["chug"]["cases"]] == pytest.approx([dp_ox] * len(out["coax"]["chug"]["cases"]))


def test_without_a_friction_resize_the_screens_use_the_drop_the_elements_need(res):
    out = _size(res, resize_to_friction=False)
    dp = [r["dp_friction_bar"] for r in out["elements"]]
    assert out["chug"]["gain_sum"] == pytest.approx(out["coax"]["chug"]["cases"][0]["gain_sum"])
    r = out["residuals"][-1]
    assert r["dp_fuel_bar"] == pytest.approx(dp[1] * (1 + r["cd_over_pct"] / 100) ** 2)


def test_a_wide_swirl_chamber_fails_the_layout(res):
    given = dict(source="x", fuel=dict(chamber_diameter=40e-3))
    out = design.size(res, _config(external=given, layout=dict(rings=[dict(n=6, radius=17.9e-3)])).injector)
    assert out["face"]["body_radius_mm"] == pytest.approx(20.0) and out["geometry"]["buildable"] is False
    assert any(k["name"] == "web between element bodies" and not k["ok"] for k in out["geometry"]["checks"])


def test_dimensions_that_do_not_fit_each_other_fail(res):
    out = _size(res, dict(source="x", fuel=dict(chamber_diameter=5e-3)))
    bad = {k["name"] for k in out["geometry"]["checks"] if not k["ok"]}
    assert "fuel (outer): inlets inside the swirl chamber wall" in bad


def test_cstar_model_uses_the_finished_injector(res):
    inj = _config(external=EVERY).injector
    rows = coax_swirl.design_rows(design.size(res, inj))
    seen = {}

    def spy(**kw):
        seen.update(kw)
        return real(**kw)
    real, cstar_model.predict = cstar_model.predict, spy
    try:
        try:
            cstar_model.predict_engine(res, inj=inj)
        except ValueError:                                 # the demo's hot fuel is outside the drop model
            cold = analysis.analyze(_config().model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None)))
            rows = coax_swirl.design_rows(design.size(cold, inj))
            cstar_model.predict_engine(cold, inj=inj)
    finally:
        cstar_model.predict = real
    assert [seen["dp_ox"], seen["dp_fuel"]] == pytest.approx([r["dp_friction_bar"] * 1e5 for r in rows])
    assert [seen["angle_ox_deg"], seen["angle_fuel_deg"]] == pytest.approx([45.0, 35.0])


def test_report_and_cli_use_it(res, tmp_path, capsys):
    import yaml

    from bsep_sim import cli
    from bsep_sim.report import collect, document
    d = _config().model_dump(mode="json")
    d.update(losses=None, structures=None, transient=None)
    d["injector"]["external"] = EVERY
    cfg = EngineConfig.model_validate(d)
    data = collect.build(cfg, band=False, transient=False)
    md = document.to_markdown(document.layout(data), data)
    out = data.injector
    assert "Finished injector" in md and EVERY["source"] in md and "Fuel margin with the finished injector" in md
    line = next(x for x in md.split("### Finished injector")[1].splitlines() if x.startswith("| fuel (outer)"))
    assert document.num(out["geometry"]["circuits"]["fuel"]["dp_bar"], 3) in line and re.search(r"\b0\.060?\b", line)
    assert "| 70 |" in line and line.count("yes") == 2
    path = tmp_path / "e.yaml"
    path.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert not cli.main(["injector", str(path), "-o", str(tmp_path / "o.json")])
    text = capsys.readouterr().out
    assert "finished injector, source: made-up bench report 12" in text and "re-sized" not in text


def test_automatic_rings_are_quick_for_many_elements():
    t = time.perf_counter()
    rings = layout.auto_rings(200, 3.0, 60.0, [(5.0, 5.0, 2.0)])
    assert time.perf_counter() - t < 2.0 and sum(r[0] for r in rings) == 200
    with pytest.raises(ValueError):
        _config(n_elements=1001)
