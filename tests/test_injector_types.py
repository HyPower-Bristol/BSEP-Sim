"""Injector element types other than the bi-swirl coaxial one (injector/types.py, injector/elements.py): published
relations against numbers worked by hand, the sizing of every type against its own geometry block, the face layout
checks, an external injector for every type, and the CLI. docs/models/injector-types.md shows the hand calculations."""
import json
import math
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.injector import design, elements as el, layout, types
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
LB, FT, IN, PSI = 0.45359237, 0.3048, 0.0254, 6894.757293168

CD = dict(cd_ox=0.75, cd_fuel=0.75)
LD = dict(l_over_d_ox=6.0, l_over_d_fuel=6.0)
CASES = dict(
    like_doublet=dict(n_elements=4, element=dict(**CD, **LD)),
    like_triplet=dict(n_elements=6, element=dict(**CD)),
    unlike_doublet=dict(n_elements=4, element=dict(**CD, **LD)),
    unlike_triplet=dict(n_elements=6, element=dict(**CD, outer="ox")),
    unlike_pentad=dict(n_elements=4, element=dict(**CD, outer="ox")),
    showerhead=dict(n_elements=6, element=dict(**CD, n_holes_ox=4, n_holes_fuel=2)),
    shear_coax=dict(n_elements=6, element=dict(**CD, annulus_length=10e-3), layout=dict(post_wall=0.5e-3, recess=2e-3)),
    single_swirl=dict(n_elements=6, element=dict(cd_fuel=0.7), layout=dict(post_wall=0.5e-3)),
    simplex_swirl=dict(n_elements=3, element=dict(cone_fuel_deg=90.0)),
    pintle=dict(n_elements=1, element=dict(cd_ox=0.7, cd_fuel=0.7, pintle_diameter=16e-3, n_ports=12, blockage=0.4,
                                           pintle_wall=2e-3, skip_distance=16e-3)))

TOP = {"schema", "type", "source", "units", "operating", "circuits", "element", "elements", "face", "seals", "ports",
       "checks", "buildable", "incomplete"}
CIRCUIT = {"fluid", "T_K", "rho_kg_m3", "mdot_kg_s", "dp_bar", "dp_with_cd_error_bar", "manifold_pressure_bar", "cd",
           "cone_full_deg"}
PASSAGE = dict(
    round={"shape", "hole_count", "hole_d_mm", "hole_length_mm", "area_mm2", "holes"},
    annulus={"shape", "inner_d_mm", "outer_d_mm", "gap_mm", "area_mm2", "length_mm"},
    port={"shape", "port", "port_count", "port_d_mm", "port_width_mm", "port_height_mm", "port_angle_deg", "area_mm2"},
    swirl={"shape", "x_mm", "y_mm", "area_mm2", "nozzle_bore_d_mm", "nozzle_length_mm", "swirl_chamber_d_mm", "inlet_count",
           "inlet_hole_d_mm", "inlet_arm_radius_mm", "inlet_length_mm"})
IMPINGING = {"ox", "fuel", "included_angle_deg", "impingement_distance_mm", "impingement_points", "free_length_over_d",
             "resultant_angle_deg"}
COAXIAL = {"ox", "fuel", "center", "post_outer_d_mm", "post_wall_mm", "recess_mm"}
ELEMENT = dict(
    like_doublet=IMPINGING | {"spacing_mm", "cant_deg"}, like_triplet=IMPINGING | {"spacing_mm", "cant_deg"},
    unlike_doublet=IMPINGING, unlike_triplet=IMPINGING, unlike_pentad=IMPINGING, showerhead={"ox", "fuel", "spacing_mm"},
    simplex_swirl={"ox", "fuel", "spacing_mm"}, shear_coax=COAXIAL, single_swirl=COAXIAL | {"combined_half_angle_deg"},
    pintle={"ox", "fuel", "center", "pintle_d_mm", "pintle_wall_mm", "pintle_bore_d_mm", "skip_distance_mm",
            "combined_half_angle_deg"})


def _config(kind, name="demo_3kN_40bar", **extra):
    d = yaml.safe_load(design_path(name).read_text(encoding="utf-8"))
    d.pop("orifice_injector", None)
    block = json.loads(json.dumps(CASES[kind]))
    for k, v in extra.items():
        block[k] = {**block.get(k, {}), **v} if isinstance(v, dict) else v
    d["injector"] = dict(type=kind, **block)
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def res():
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    return analysis.analyze(EngineConfig.model_validate(d))


@pytest.fixture(scope="module")
def sized(res):
    return {k: design.size(res, _config(k).injector) for k in CASES}


def test_every_type_is_covered_here():
    assert set(CASES) == set(types.NAMES) - {"coax_swirl"}


# ---------- published relations ----------
def test_elverum_morey_constants_agree_with_each_other():
    """The report gives the triplet twice: k' = 0.66 on (2 A1/A2)^0.25, and 0.66 on (A2/2A1)^1.75 in the flow form."""
    w1, w2, rho1, rho2, a1 = 0.4, 0.3, 1000.0, 800.0, 1.0e-6
    best = el.optimum_area_ratio(2, 0.66, w1, w2, rho1, rho2)
    assert (w1 / w2) ** 2 * (rho2 / rho1) * best ** 1.75 == pytest.approx(0.66)                     # Eq 6
    a2 = best * 2 * a1
    v1, v2 = w1 / (rho1 * 2 * a1), w2 / (rho2 * a2)
    assert el.mixing_value(2, rho1, v1, a1, rho2, v2, a2) == pytest.approx(0.66)                    # Eq 7
    best = el.optimum_area_ratio(4, 2.75, w1, w2, rho1, rho2)
    assert (w1 / w2) ** 2 * (rho2 / rho1) * best ** 1.25 == pytest.approx(2.75)                     # Eq 9


def test_doublet_criterion_by_hand():
    """Eq 4, r^2 (rho_f/rho_o) (Df/Do)^3 = 1. r = 1.5, rho_f/rho_o = 0.75: (Df/Do)^3 = 1/1.6875, Df/Do = 0.8399."""
    ratio = el.optimum_area_ratio(1, 1.0, 1.5, 1.0, 1200.0, 900.0)
    assert math.sqrt(ratio) == pytest.approx(0.8399, abs=1e-4)


def test_sp8089_and_elverum_morey_give_close_doublets():
    """Two separate correlations of the same tests: diameter ratio within 5 % over the density and flow range."""
    for r in (1.0, 1.5, 2.5):
        for rho in (0.6, 1.0, 1.6):
            em = math.sqrt(el.optimum_area_ratio(1, 1.0, r, 1.0, 1000.0, 1000.0 * rho))
            sp = el.sp8089_diameter_ratio(1, 1.0, r, 1000.0 * rho, 1000.0)
            assert sp == pytest.approx(em, rel=0.05)


def test_like_doublet_drop_size_by_hand():
    """SP-8089 Eq 4 for the wax of the tests (property factor 1), V 100 ft/s, d 0.050 in, 60 deg:
    1.6e5/100 x 0.050^0.57 = 1600 x 0.18131 = 290.1 um, times 1.44 - 0.4404 = 0.9996 gives 290 um."""
    mu, sigma, rho = 2.69e-3 * LB / FT, 17e-3, 47.7 * LB / FT ** 3
    assert el.property_factor(rho, mu, sigma) == pytest.approx(1.0)
    assert el.drop_like(100 * FT, 0.05 * IN, rho, mu, sigma) * 1e6 == pytest.approx(290.0, rel=2e-3)


def test_unlike_doublet_fuel_drop_size_by_hand():
    """SP-8089 Eq 2, wax, V_f 100 ft/s, d_f 0.05 in, equal densities, V_o 80 ft/s, d_o/d_f 1.22:
    2.9e4 x 100^-0.766 (0.029376) x 0.05^0.293 (0.41573) x 1.5625^0.165 (1.07643) x 1.22^0.023 (1.00458) = 383.0 um."""
    mu, sigma, rho = 2.69e-3 * LB / FT, 17e-3, 47.7 * LB / FT ** 3
    d = el.drop_unlike_fuel(100 * FT, 0.05 * IN, 0.061 * IN, rho, rho, 80 * FT, mu, sigma)
    assert d * 1e6 == pytest.approx(383.0, rel=2e-3)


def test_axial_split_balances_the_side_momentum():
    a = el.axial_split(60.0, 3.0, 2.0)
    assert 3.0 * math.sin(math.radians(a)) == pytest.approx(2.0 * math.sin(math.radians(60.0 - a)))


def test_sp125_impinging_injector_worked_example():
    """SP-125 Sample Calculation 4-8, A-1 stage: 1941 lb/s LOx (71.38 lb/ft3) and 827 lb/s fuel (50.45), 200 psi, Cd 0.75,
    1400 holes each. Printed: 32.4 and 16.4 in2, 0.172 and 0.122 in, 121 and 144 ft/s, momentum ratio 1.97."""
    from bsep_sim.injector import spray
    out = []
    for w, rho in ((1941.0, 71.38), (827.0, 50.45)):
        rho = rho * LB / FT ** 3
        area = w * LB / (0.75 * math.sqrt(2 * rho * 200 * PSI))
        out.append((area / IN ** 2, math.sqrt(4 * area / 1400 / math.pi) / IN, w * LB / (rho * area) / FT))
    (ao, do, vo), (af, df, vf) = out
    assert ao == pytest.approx(32.4, rel=0.01) and af == pytest.approx(16.4, rel=0.01)
    assert do == pytest.approx(0.172, abs=1e-3) and df == pytest.approx(0.122, abs=1e-3)
    assert vo == pytest.approx(121, rel=0.01) and vf == pytest.approx(144, rel=0.01)
    assert spray.momentum_ratio(1941, vo, 827, vf) == pytest.approx(1.97, rel=0.01)


def test_burick_group_in_its_own_units():
    """10 lbm/(ft2 s)... rho_g 1 lbm/ft3, V_g 500 ft/s, O/F 5, V_L 50 ft/s: 500^2/(5 x 50) = 1000 lbm2/(ft5 s)."""
    assert el.burick_parameter(LB / FT ** 3, 500 * FT, 5.0, 50 * FT) == pytest.approx(1000.0)


# ---------- each type against its own geometry block ----------
def _area(kind, e, key):
    p = e[key]
    if p["shape"] == "round":
        return p["hole_count"] * math.pi * p["hole_d_mm"] ** 2 / 4
    if p["shape"] == "annulus":
        return math.pi * (p["outer_d_mm"] ** 2 - p["inner_d_mm"] ** 2) / 4
    if p["shape"] == "swirl":
        return math.pi * p["nozzle_bore_d_mm"] ** 2 / 4
    return p["port_count"] * p["port_width_mm"] * p["port_height_mm"]


@pytest.mark.parametrize("kind", CASES)
def test_geometry_block_fields_and_flow(sized, res, kind):
    g = sized[kind]["geometry"]
    json.dumps(sized[kind], allow_nan=False)                        # plain finite numbers only
    assert set(g) == TOP and g["schema"] == "bsep-injector-1" and g["type"] == kind
    assert set(g["element"]) == ELEMENT[kind]
    assert set(g["elements"][0]) == {"id", "x_mm", "y_mm", "angle_deg"} and len(g["elements"]) == CASES[kind]["n_elements"]
    for key, mdot in (("ox", res.mdot_ox), ("fuel", res.mdot_fuel)):
        c, p = g["circuits"][key], g["element"][key]
        assert set(c) == CIRCUIT and set(p) == PASSAGE[p["shape"]]
        assert p["area_mm2"] == pytest.approx(_area(kind, g["element"], key))
        flow = g["operating"]["n_elements"] * c["cd"] * p["area_mm2"] * 1e-6 * math.sqrt(2 * c["rho_kg_m3"] * c["dp_bar"] * 1e5)
        assert flow == pytest.approx(mdot, rel=1e-3) and c["mdot_kg_s"] == pytest.approx(mdot)


@pytest.mark.parametrize("kind", CASES)
def test_unknown_dimensions_are_null_and_named(sized, kind):
    g = sized[kind]["geometry"]
    e, miss = g["element"], " ".join(g["incomplete"])
    for key, name in (("ox", "oxidiser"), ("fuel", "fuel")):
        if e[key]["shape"] == "round":
            assert (e[key]["hole_length_mm"] is None) == (f"{name} hole length" in miss)
        if e[key]["shape"] == "annulus":
            assert (e[key]["length_mm"] is None) == ("annulus length" in miss)
    for field, name in (("recess_mm", "recess"), ("skip_distance_mm", "skip distance"), ("pintle_wall_mm", "pintle wall")):
        if field in e:
            assert (e[field] is None) == (name in miss)
    assert "plate thickness" in miss and "seal grooves" in miss


@pytest.mark.parametrize("kind", ["like_doublet", "like_triplet", "unlike_doublet", "unlike_triplet", "unlike_pentad"])
def test_jets_meet_at_the_impingement_point(sized, kind):
    e = sized[kind]["geometry"]["element"]
    for key in ("ox", "fuel"):
        point = next(p for p in e["impingement_points"] if p["circuit"] in (None, key))
        for h in e[key]["holes"]:
            t, a = math.tan(math.radians(h["angle_deg"])), math.radians(h["azimuth_deg"])
            assert h["x_mm"] + point["z_mm"] * t * math.cos(a) == pytest.approx(point["x_mm"], abs=1e-6)
            assert h["y_mm"] + point["z_mm"] * t * math.sin(a) == pytest.approx(point["y_mm"], abs=1e-6)


def test_unlike_doublet_hand_calculation(res):
    """Worked in docs/models/injector-types.md from the config's flows, densities and pressure drops alone."""
    out = design.size(res, _config("unlike_doublet").injector)
    fl, n, cd, dp = out["fluids"], 4, 0.75, 8.0e5
    mo, mf = res.mdot_ox / n, res.mdot_fuel / n
    do, df = (math.sqrt(4 * m / (math.pi * cd * math.sqrt(2 * r * dp))) for m, r in ((mo, fl["rho_ox"]), (mf, fl["rho_fuel"])))
    vo, vf = (cd * math.sqrt(2 * dp / r) for r in (fl["rho_ox"], fl["rho_fuel"]))
    g = out["geometry"]["element"]
    assert g["ox"]["hole_d_mm"] == pytest.approx(do * 1e3, rel=1e-3) and g["fuel"]["hole_d_mm"] == pytest.approx(df * 1e3, rel=1e-3)
    j = out["jets"]
    assert [c["velocity"] for c in j["circuits"]] == pytest.approx([vo, vf], rel=1e-3)
    assert j["momentum_ratio_ox_fuel"] == pytest.approx(mo * vo / (mf * vf), rel=1e-3)
    m = j["mixing"]["elverum_morey"]                                   # rho v^2 is the same on both sides, so only do/df is left
    assert m["value"] == pytest.approx(do / df, rel=1e-3) and m["target"] == 1.0
    assert m["best_of"] == pytest.approx(mo / mf * math.sqrt(df / do), rel=1e-3)
    assert j["resultant_angle_deg"] == pytest.approx(0.0, abs=1e-6)
    a = g["ox"]["holes"][0]["angle_deg"], g["fuel"]["holes"][0]["angle_deg"]
    assert sum(a) == pytest.approx(60.0) and mo * vo * math.sin(math.radians(a[0])) == pytest.approx(
        mf * vf * math.sin(math.radians(a[1])), rel=1e-3)


@pytest.mark.parametrize("kind", ["unlike_doublet", "unlike_triplet", "unlike_pentad"])
def test_the_suggested_fuel_pressure_drop_meets_the_mixing_criterion(res, kind):
    m = design.size(res, _config(kind).injector)["jets"]["mixing"]["elverum_morey"]
    cfg = _config(kind)
    r2 = analysis.analyze(cfg.model_copy(update=dict(feed=cfg.feed.model_copy(update=dict(dp_inj_over_pc_fuel=m["best_dp_fuel_over_pc"])))))
    assert design.size(r2)["jets"]["mixing"]["elverum_morey"]["ratio"] == pytest.approx(1.0, rel=0.02)


def test_fixed_jet_angle_tilts_the_spray(res):
    even = design.size(res, _config("unlike_doublet", element=dict(angle_ox_deg=45.0)).injector)["jets"]["resultant_angle_deg"]
    other = design.size(res, _config("unlike_doublet", element=dict(angle_ox_deg=10.0)).injector)["jets"]["resultant_angle_deg"]
    assert even > 0 > other                                            # a steeper oxidiser jet pushes the spray to the fuel side


def test_pintle_momentum_ratio_blockage_and_angle_by_hand(sized, res):
    out = sized["pintle"]
    e, m = out["geometry"]["element"], out["jets"]["mixing"]["pintle"]
    fl = out["fluids"]
    tmr = res.mdot_ox * math.sqrt(1 / fl["rho_ox"]) / (res.mdot_fuel * math.sqrt(1 / fl["rho_fuel"]))   # same Cd and dP
    assert m["total_momentum_ratio"] == pytest.approx(tmr, rel=1e-3)
    assert m["spray_half_angle_deg"] == pytest.approx(math.degrees(math.atan(tmr)), rel=1e-3)           # radial ports
    assert e["ox"]["port_count"] * e["ox"]["port_width_mm"] / (math.pi * 16.0) == pytest.approx(0.4)
    assert e["pintle_bore_d_mm"] == pytest.approx(12.0) and m["skip_over_diameter"] == pytest.approx(1.0)
    gap, h, w = e["fuel"]["gap_mm"], e["ox"]["port_height_mm"], e["ox"]["port_width_mm"]
    C = m["cross_influence_mm"]                                        # SP-8089 Eq 5 with that C is met
    assert out["jets"]["momentum_flux_ratio_fuel_ox"] * (gap * w + 2 * h * C) / (w * h) == pytest.approx(1.0)


def test_pintle_ports_as_a_gap_and_as_holes(res):
    gap = design.size(res, _config("pintle", element=dict(n_ports=None, blockage=None)).injector)["geometry"]["element"]["ox"]
    assert gap["port"] == "gap" and gap["port_height_mm"] * math.pi * 16.0 == pytest.approx(gap["area_mm2"])
    hole = design.size(res, _config("pintle", element=dict(port="hole", blockage=None)).injector)["geometry"]["element"]["ox"]
    assert hole["port"] == "hole" and 12 * math.pi * hole["port_d_mm"] ** 2 / 4 == pytest.approx(hole["area_mm2"])


def test_single_swirl_cone_is_the_momentum_balance(sized):
    out = sized["single_swirl"]
    o, f = out["jets"]["circuits"]
    tan = o["mdot"] * o["velocity_tangential"] / (o["mdot"] * o["velocity_axial"] + f["mdot"] * f["velocity"])
    assert out["jets"]["combined_half_angle_deg"] == pytest.approx(math.degrees(math.atan(tan)))
    assert out["jets"]["combined_half_angle_deg"] < o["full_cone_deg"] / 2                # the axial fuel narrows the cone
    band = out["geometry"]["circuits"]["ox"]["dp_with_cd_error_bar"]
    assert band and band[1] > out["geometry"]["circuits"]["ox"]["dp_bar"] and out["geometry"]["circuits"]["fuel"]["dp_with_cd_error_bar"] is None


def test_gas_annulus_uses_gas_flow_and_the_burick_group():
    cfg = _config("shear_coax", "example_2kN_30bar_lox_methane")
    out = design.size(analysis.analyze(cfg))
    c, e = out["geometry"]["circuits"]["fuel"], out["geometry"]["element"]["fuel"]
    liquid = c["cd"] * 6 * e["area_mm2"] * 1e-6 * math.sqrt(2 * c["rho_kg_m3"] * c["dp_bar"] * 1e5)
    assert liquid > c["mdot_kg_s"] * 1.02                                # expansion of the gas: less flow than a liquid
    assert out["jets"]["mixing"]["coaxial"]["burick"] > 0 and any("Burick" in f for f in out["flags"])


def test_n2o_uses_the_two_phase_flux():
    cfg = _config("unlike_triplet", "example_2kN_30bar_n2o_ipa")
    r = analysis.analyze(cfg)
    a = {m: design.size(r, _config("unlike_triplet", "example_2kN_30bar_n2o_ipa", element=dict(n2o_model=m)).injector)["elements"][0]["A_total_mm2"]
         for m in ("spi", "nhne", "hem")}
    assert a["spi"] < a["nhne"] < a["hem"]


# ---------- limits of validity ----------
@pytest.mark.parametrize("kind,change,text", [
    ("unlike_doublet", dict(free_length_over_d=9.0), "free jet length"),
    ("unlike_doublet", dict(included_angle_deg=100.0), "above 90 deg"),
    ("unlike_triplet", dict(included_angle_deg=75.0), "nearest tested included angle"),
    ("like_doublet", dict(cant_deg=50.0), "41 deg cant"),
    ("showerhead", {}, "no relation between hole layout and mixing"),
    ("pintle", {}, "UNVALIDATED"),
    ("shear_coax", {}, "liquid in the annulus")])
def test_limits_are_stated(res, kind, change, text):
    flags = design.size(res, _config(kind, element=change).injector)["flags"]
    assert any(text in f for f in flags), flags


# ---------- face layout ----------
def _failed(res, kind, **extra):
    g = design.size(res, _config(kind, **extra).injector)["geometry"]
    assert g["buildable"] is all(c["ok"] for c in g["checks"])
    return {c["name"] for c in g["checks"] if not c["ok"]}


def test_layout_failures_are_found(res):
    assert "web between the holes of an element" in _failed(res, "showerhead", element=dict(spacing=1.7e-3))
    assert "web between the pintle ports" in _failed(res, "pintle", element=dict(n_ports=40, blockage=0.8))
    assert "pintle bore area over port area" in _failed(res, "pintle", element=dict(pintle_wall=6.5e-3))
    assert "recess within the annulus length" in _failed(res, "shear_coax", element=dict(annulus_length=1e-3))
    assert "post wall" in _failed(res, "shear_coax", layout=dict(min_post_wall=1e-3))
    assert "fuel: hole diameter" in _failed(res, "like_doublet", layout=dict(min_hole=5e-3))
    assert "web between the two nozzles" in _failed(res, "simplex_swirl", element=dict(spacing=5e-3))
    assert "element body inside the chamber bore" in _failed(res, "unlike_pentad", element=dict(free_length_over_d=20.0))


def test_angled_hole_reach_and_web_by_hand():
    """Hole 2 mm at x = 5 mm, 30 deg towards the axis, 10 mm long: the back end is 10 sin 30 = 5 mm further out, its rim
    1 mm more: 11 mm. A straight 2 mm hole at the centre leaves 5 - 1 - 1/cos 30 = 2.845 mm at the face."""
    a = dict(x_mm=5.0, y_mm=0.0, angle_deg=30.0, azimuth_deg=180.0, d_mm=2.0, length_mm=10.0)
    b = dict(x_mm=0.0, y_mm=0.0, angle_deg=0.0, azimuth_deg=0.0, d_mm=2.0, length_mm=10.0)
    assert layout.hole_reach(a) == pytest.approx(11.0)
    assert layout.hole_web([a, b]) == pytest.approx(5 - 1 - 1 / math.cos(math.radians(30)))
    crossing = dict(a, azimuth_deg=0.0)                                # drilled the other way it runs into the centre hole
    assert layout.hole_web([crossing, b]) < 0


def test_element_axis_points_outward(sized):
    for e in sized["unlike_doublet"]["geometry"]["elements"]:
        r = math.hypot(e["x_mm"], e["y_mm"])
        assert r < 1e-6 or math.cos(math.radians(e["angle_deg"])) * r == pytest.approx(e["x_mm"], abs=1e-9)


# ---------- external injector, every type ----------
EXTERNAL = dict(
    like_doublet=dict(ox=dict(hole_diameter=2.0e-3), impingement_distance=12e-3),
    like_triplet=dict(ox=dict(hole_diameter=2.0e-3)), unlike_doublet=dict(ox=dict(hole_diameter=2.5e-3, hole_length=12e-3)),
    unlike_triplet=dict(ox=dict(hole_diameter=1.6e-3)), unlike_pentad=dict(ox=dict(hole_diameter=1.4e-3)),
    showerhead=dict(ox=dict(hole_diameter=1.2e-3)), shear_coax=dict(ox=dict(hole_diameter=2.4e-3), recess=1e-3),
    single_swirl=dict(ox=dict(nozzle_diameter=5e-3), post_wall=0.6e-3), simplex_swirl=dict(ox=dict(nozzle_diameter=7e-3)),
    pintle=dict(ox=dict(slot_width=1.5e-3, slot_height=1.2e-3, hole_count=14), pintle_diameter=18e-3, skip_distance=15e-3))


@pytest.mark.parametrize("kind", CASES)
def test_external_injector_for_every_type(res, sized, kind):
    x = json.loads(json.dumps(EXTERNAL[kind]))
    x["ox"]["cd"], x["fuel"] = 0.2 if kind.endswith("swirl") else 0.8, dict(cd=0.6)
    out = design.size(res, _config(kind, external=dict(source="bench report 7", measured_fluid="water", **x)).injector)
    g = out["geometry"]
    c, p = g["circuits"]["ox"], g["element"]["ox"]
    assert g["source"] == out["source"] == "bench report 7" and c["cd"] == x["ox"]["cd"] and g["circuits"]["fuel"]["cd"] == 0.6
    assert c["dp_with_cd_error_bar"] is None
    d = p.get("hole_d_mm") or p.get("nozzle_bore_d_mm")
    assert d is None or d == pytest.approx(1e3 * (x["ox"].get("hole_diameter") or x["ox"].get("nozzle_diameter")))
    dp = (res.mdot_ox / (g["operating"]["n_elements"] * c["cd"] * p["area_mm2"] * 1e-6)) ** 2 / (2 * c["rho_kg_m3"]) / 1e5
    assert c["dp_bar"] == pytest.approx(dp, rel=1e-2)                  # the density follows the new inlet pressure
    assert any("measured with water" in f for f in out["flags"]) and any("bench report 7" in f for f in out["flags"])
    if kind == "pintle":
        assert (p["port_count"], p["port_width_mm"], g["element"]["pintle_d_mm"]) == (14, pytest.approx(1.5), pytest.approx(18.0))


# ---------- config ----------
@pytest.mark.parametrize("kind,change", [
    ("unlike_doublet", dict(element=dict(pintle_diameter=0.01))), ("shear_coax", dict(layout=dict(post_wall=None))),
    ("pintle", dict(element=dict(pintle_diameter=None))), ("pintle", dict(element=dict(blockage=None))),
    ("simplex_swirl", dict(element=dict(cone_fuel_deg=None))), ("like_doublet", dict(element=dict(cd_ox=None, l_over_d_ox=None))),
    ("showerhead", dict(external=dict(source="x", ox=dict(slot_width=1e-3)))),
    ("showerhead", dict(external=dict(source="x", recess=1e-3)))])
def test_wrong_inputs_are_refused(kind, change):
    with pytest.raises(ValueError):
        _config(kind, **change)


@pytest.mark.parametrize("kind", CASES)
def test_a_saved_config_loads_again(kind):
    cfg = _config(kind, external=dict(source="x", **EXTERNAL[kind]))
    assert EngineConfig.model_validate(json.loads(cfg.model_dump_json())) == cfg


def test_bi_swirl_still_needs_its_post_and_refuses_an_element_block():
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    for block in (dict(n_elements=6), dict(n_elements=6, t_post=5e-4, element=dict(cd_ox=0.7))):
        with pytest.raises(ValueError):
            EngineConfig.model_validate(dict(d, injector=block))


def test_cd_from_length_over_diameter_when_none_is_given(res):
    out = design.size(res, _config("showerhead", element=dict(cd_ox=None, cd_fuel=None, l_over_d_ox=5.0, l_over_d_fuel=5.0)).injector)
    assert 0.6 < out["elements"][0]["Cd"] < 0.9 and out["geometry"]["element"]["ox"]["hole_length_mm"] == pytest.approx(
        5 * out["geometry"]["element"]["ox"]["hole_d_mm"])


def test_cstar_model_and_e4_plates_refuse_other_types(res):
    with pytest.raises(ValueError, match="coax_swirl"):
        design.size(res, _config("pintle").injector, cstar_model=True)


def test_tolerance_flow_error_by_hand(res):
    """0.02 mm on a hole of diameter d changes its area by 2 x 0.02/d."""
    out = design.size(res, _config("showerhead", layout=dict(tolerance=2e-5)).injector)
    d = out["geometry"]["element"]["ox"]["hole_d_mm"]
    assert out["tolerance"]["circuits"][0]["flow_pct"] == pytest.approx(100 * 2 * 0.02 / d)


def test_cli_prints_and_writes_every_type_of_output(tmp_path, capsys):
    from bsep_sim import cli
    cfg = _config("like_doublet")
    path = tmp_path / "engine.yaml"
    path.write_text(yaml.safe_dump(cfg.model_dump(mode="json")), encoding="utf-8")
    assert not cli.main(["injector", str(path), "-o", str(tmp_path / "i.json"), "--svg", str(tmp_path / "i.svg")])
    text = capsys.readouterr().out
    assert "like-impinging doublet pair" in text and "momentum ratio" in text and "layout:" in text
    assert json.loads((tmp_path / "i.json").read_text(encoding="utf-8"))["4"]["geometry"]["type"] == "like_doublet"
    assert (tmp_path / "i.svg").read_text(encoding="utf-8").startswith("<svg")


def test_independent_hand_calculation_of_every_type():
    """tools/injector_types_handcalc.py: the table in docs/models/injector-types.md."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("injector_types_handcalc", ROOT / "tools/injector_types_handcalc.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _, rows = mod.compare()
    assert {r[0] for r in rows} == set(CASES)
    for kind, quantity, hand, sim in rows:
        assert sim == pytest.approx(hand, rel=2e-3), (kind, quantity)


# ---------- where the result goes ----------
def test_server_task_returns_the_block_and_its_drawing():
    pytest.importorskip("fastapi")
    from bsep_sim.injector import drawing
    from bsep_sim.server import tier3
    out = tier3.TASKS["injector"](_config("unlike_triplet"), {}, tier3.Ctx())
    json.dumps(out, allow_nan=False)
    assert out["kind"] == out["geometry"]["type"] == "unlike_triplet"
    assert out["drawing"] == json.loads(json.dumps(drawing.views(out["geometry"])))


@pytest.mark.parametrize("kind", ["pintle", "single_swirl", "showerhead"])
def test_engine_hand_checks_cover_the_drawn_passages(kind):
    from bsep_sim.validation import handcalc
    rows = [c for c in handcalc.engine_checks(analysis.analyze(_config(kind))) if c.sim.startswith("Injector (")]
    assert len(rows) == 2 and all(c.status == "lines up" for c in rows)


def test_design_report_draws_the_element():
    from bsep_sim import report
    from bsep_sim.report import document
    cfg = _config("shear_coax")
    html = document.to_html(document.layout(d := report.build(cfg, band=False, transient=False)), d)
    assert "shear coaxial" in html and "data-mm=" in html and "Face layout:" in html
