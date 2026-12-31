"""Strength checks of the mount and the scalloped flange against hand calculations."""
import math
from pathlib import Path

import pytest
import yaml

from bsep_sim.cad import params
from bsep_sim.engine.config import Body, EngineConfig, Engraving, Mount
from bsep_sim.structures import mount_checks as mc

ROOT = Path(__file__).resolve().parents[1]
KINDS = ("lugs", "struts", "plate", "gimbal", "trunnion")
STEEL = dict(part_yield=400e6, part_uts=600e6, part_E=200e9)


def config(**over):
    d = yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(over)
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def engine():
    cfg = config()
    return cfg, params.build_params(cfg)


def spec(kind, **over):
    return Mount(type=kind, count=dict(struts=4, plate=6).get(kind, 2), **over).model_dump()


def rows(engine, kind, F=3000.0, **over):
    cfg, P = engine
    return {r[0]: r for r in mc.check_mount(P, spec(kind, **over), cfg, F)}


def margin(r):
    return float(r[2].split()[1].rstrip(","))


def test_margin_is_the_smaller_of_yield_and_ultimate():
    # 100 MPa on (yield 400, ultimate 600): min(400/(1.25*1.15*100), 600/(1.4*1.15*100)) - 1 = min(1.783, 2.727)
    assert margin(mc.strength("x", 100e6, (400e6, 600e6))) == pytest.approx(400 / (1.25 * 1.15 * 100) - 1, abs=0.01)
    assert margin(mc.strength("x", 100e6, (400e6, 600e6), mc.SHEAR)) == pytest.approx(0.55 * 400 / (1.25 * 1.15 * 100) - 1, abs=0.01)
    assert mc.strength("x", 500e6, (400e6, 600e6))[1] == mc.FAIL


def test_a_missing_input_never_passes_but_a_failure_shows():
    assert mc.strength("x", 1e6, (400e6, 600e6), missing=("a",))[1] == mc.NOT
    assert mc.strength("x", 900e6, (400e6, 600e6), missing=("a",))[1] == mc.FAIL
    assert mc.strength("x", 1e6, None, missing=("a",))[1] == mc.NOT


def test_column_is_euler_and_johnson():
    E, Fy, r = 200e9, 400e6, 0.003
    for L in (0.6, 0.06):      # slender, stocky
        lam = L / r
        crit = math.pi ** 2 * E / lam ** 2 if lam > math.sqrt(2 * math.pi ** 2 * E / Fy) else Fy - (Fy * lam / (2 * math.pi)) ** 2 / E
        assert mc.column(10e6, E, Fy, L, r) == pytest.approx(crit / (1.4 * 1.15 * 10e6) - 1)


@pytest.mark.parametrize("kind", KINDS)
def test_nothing_passes_on_a_bare_mount(engine, kind):
    got = rows(engine, kind)
    assert got and all(r[1] != mc.PASS for r in got.values())


@pytest.mark.parametrize("kind", KINDS)
def test_a_huge_thrust_fails(engine, kind):
    got = rows(engine, kind, F=5e6, temperature=400, actuator_force=2000, **STEEL)
    assert any(r[1] == mc.FAIL for r in got.values())


def test_pin_shear_is_the_hand_value(engine):
    got = rows(engine, "lugs", F=20000.0, **STEEL)["Pin through the lug, double shear"]
    tau = 10000 / (2 * math.pi * (0.96 * 0.008) ** 2 / 4)
    assert margin(got) == pytest.approx(0.55 * 400e6 / (1.25 * 1.15 * tau) - 1, abs=0.01)


def test_plate_bending_is_the_hand_value(engine):
    cfg, P = engine
    got = rows(engine, "plate", F=6000.0, **STEEL)["Thrust plate, bending out to a frame bolt"]
    arm = (mc.mounts.plate_radius(P, spec("plate")) - 8 - P["flange"]["pcd"]) / 1e3
    sigma = 6 * 1000 * arm / (min(1.8 * 0.008, 2 * math.pi * P["flange"]["pcd"] / 1e3 / 6) * 0.008 ** 2)
    assert margin(got) == pytest.approx(400e6 / (1.25 * 1.15 * sigma) - 1, abs=0.01)


def test_load_factor_scales_the_load(engine):
    one = rows(engine, "lugs", F=3000.0, **STEEL)["Pin through the lug, double shear"]
    three = rows(engine, "lugs", F=1000.0, load_factor=3, **STEEL)["Pin through the lug, double shear"]
    assert one == three


def test_the_wall_and_the_bulkhead_are_never_passed(engine):
    for kind in KINDS:
        for r in rows(engine, kind, temperature=400, actuator_force=500, **STEEL).values():
            if "Chamber wall" in r[0] or "Bulkhead in bending" in r[0] or "Closeout" in r[0] or "Fatigue" in r[0]:
                assert r[1] == mc.NOT


def test_temperature_outside_the_data_is_not_checked(engine):
    assert rows(engine, "lugs", temperature=1490)["Lug eye, bearing"][1] == mc.NOT


def test_scalloped_flange(engine):
    P = engine[1]
    body = Body(scallop=0.005, temperature=400).model_dump()
    assert mc.check_body(P, body, engine[0])[1][1] == mc.NOT       # no structures.flange
    d = engine[0].model_dump()
    d["structures"] = dict(flange=dict(seal_diameter=0.06, n_bolts=6, bolt_stress_area=2e-5, bolt_proof_strength=600e6, bolt_uts=800e6, gasket_load=0), meop_g=50e5)
    cfg = EngineConfig.model_validate(d)
    got = mc.check_body(P, body, cfg)[1]
    r, pcd, t = 0.03, P["flange"]["pcd"] / 1e3, P["flange"]["t"] / 1e3
    sigma = 6 * (50e5 * math.pi * r ** 2 / 6) * (pcd - r) / (2 * math.pi * r / 6 * t ** 2)
    Sy, Su = mc.printed_material(cfg, 400)
    assert got[1] in (mc.PASS, mc.FAIL)
    assert margin(got) == pytest.approx(min(Sy / (1.5 * 1.15 * sigma), Su / (2.5 * 1.15 * sigma)) - 1, abs=0.01)
    d["structures"]["flange"]["seal_diameter"] = 2 * (P["flange"]["R"] - 2.0) / 1e3      # the 5 mm scallops reach inside it
    assert mc.check_body(P, body, EngineConfig.model_validate(d))[1][1] == mc.FAIL


def test_scallops_keep_the_bolt_holes_from_the_edge():
    """A plain rim at 1.5 hole diameters passes at 1.50. A shallow scallop between far bolts leaves the nearest metal on the bolt's own radius, a deep one between close bolts does not."""
    f = dict(R=60.0, pcd=50.25, bolt_d=6.5, n=6)
    assert mc.bolt_edge(f, 0.0)[1:] == [mc.PASS, "1.50 hole diameters, at least 1.5 (NASA-STD-5020)"]
    assert mc.bolt_edge(dict(f, R=56.7), 0.0)[1] == mc.FAIL                       # the old rim, 0.99 hole diameters
    assert mc.bolt_edge(f, 1.0)[1] == mc.PASS and mc.bolt_edge(dict(f, n=16), 8.0)[1] == mc.FAIL


VEHICLE = dict(vehicle_t=0.003, vehicle_yield=250e6, vehicle_uts=350e6)


def test_load_share_multiplies_each_lugs_load(engine):
    one = rows(engine, "lugs", F=3000.0, **STEEL)["Pin through the lug, double shear"]
    assert rows(engine, "lugs", F=2000.0, load_share=1.5, **STEEL)["Pin through the lug, double shear"] == one


def test_miles_equation_and_a_missing_mass(engine):
    s = spec("lugs", vibration_asd=0.1, natural_frequency=200.0, engine_mass=5.0)
    assert mc.vibration(s)[0] == pytest.approx(3 * math.sqrt(math.pi / 2 * 200 * 10 * 0.1) * 5 * 9.80665)
    got = rows(engine, "lugs", vibration_asd=0.1, natural_frequency=200.0, temperature=400, **STEEL)
    assert all(r[1] != mc.PASS for r in got.values())
    assert "engine_mass" in got["Lug eye, bearing"][2]


def test_closeout_under_a_lug_is_a_clamped_strip_and_never_passes(engine):
    P = engine[1]
    w = max(P["wall"]["w"]) / 1e3
    assert mc.closeout_under(P, "lugs", 5e6, 0.0, P["wall"]["L"]) == pytest.approx(5e6 * w ** 2 / (2 * (P["wall"]["clo"] / 1e3) ** 2))
    got = rows(engine, "lugs", temperature=400)
    assert got["Closeout over the channels under the lugs"][1] == mc.NOT
    assert got["Chamber wall as a shell under the lugs"][1] == mc.NOT
    assert rows(engine, "lugs", F=5e7, temperature=400)["Closeout over the channels under the lugs"][1] == mc.FAIL


def test_seating_face_area_and_bearing(engine):
    P = engine[1]
    s = spec("lugs")
    boss = s["bore"] * 1e3
    A = mc.mounts.face_area(P, s)
    assert 0.3 * math.pi * (0.82 * boss / 1e3) ** 2 < A < math.pi * ((0.82 * boss) ** 2 - (boss / 2) ** 2) / 1e6      # trimmed ring round the pin
    got = rows(engine, "lugs", temperature=400, pin_clamp=5000.0)["Lug seating face, bearing"]
    Sy, Su = mc.printed_material(engine[0], 400)
    sigma = 5000.0 / A
    assert margin(got) == pytest.approx(min(Sy / (1.25 * 1.15 * sigma), Su / (1.4 * 1.15 * sigma)) - 1, abs=0.01)


def test_frame_bolts_and_bulkhead(engine):
    assert mc.frame_bolt(0.008)[0] == "M6" and mc.frame_bolt(0.0084)[0] == "M8" and mc.frame_bolt(0.003) is None
    got = rows(engine, "plate", F=60000.0, bolt_proof=580e6, bolt_uts=800e6, **STEEL, **VEHICLE)
    sigma = 10000 / (math.pi / 4 * (0.006 - 0.9743 * 0.001) ** 2)      # M6 stress area as structures/joints.py
    assert margin(got["Frame bolts (M6), tension"]) == pytest.approx(580 / (1.25 * 1.15 * sigma / 1e6) - 1, abs=0.01)
    tau = 10000 / (math.pi * 1.6 * 0.006 * 0.003)
    assert margin(got["Bulkhead, bolt head pulling through"]) == pytest.approx(0.55 * 250e6 / (1.25 * 1.15 * tau) - 1, abs=0.01)
    assert rows(engine, "plate", **STEEL)["Frame bolts (M6), tension"][1] == mc.NOT
    assert rows(engine, "plate", **STEEL)["Bulkhead, bolt head pulling through"][1] == mc.NOT


@pytest.mark.parametrize("kind,name", [("lugs", "Vehicle bracket at each lug"), ("gimbal", "Vehicle yoke at the pivot, each cheek"),
                                       ("trunnion", "Vehicle bearing at each trunnion pin")])
def test_vehicle_side_needs_its_sizes(engine, kind, name):
    assert rows(engine, kind, actuator_force=500)[name][1] == mc.NOT
    assert rows(engine, kind, actuator_force=500, **VEHICLE)[name][1] == mc.PASS


def test_vehicle_bracket_shear_out(engine):
    got = rows(engine, "lugs", F=20000.0, **VEHICLE)["Vehicle bracket at each lug"]
    tau = 10000 / (2 * 0.96 * 0.008 * 0.003)
    assert margin(got) == pytest.approx(0.55 * 250e6 / (1.25 * 1.15 * tau) - 1, abs=0.01)


def test_ribs_direct_stress(engine):
    cfg, P = engine
    body = Body(ribs={}, temperature=400, rib_load=9000.0).model_dump()
    ribs = body["ribs"]
    got = mc.check_body(P, body, cfg, 3000.0)
    sigma = 9000.0 / (ribs["count"] * ribs["height"] * ribs["width"])
    Sy, Su = mc.printed_material(cfg, 400)
    assert margin(got[0]) == pytest.approx(min(Sy / (1.25 * 1.15 * sigma), Su / (1.4 * 1.15 * sigma)) - 1, abs=0.01)
    assert got[1][1] == mc.NOT
    assert "3000 N" in mc.check_body(P, Body(ribs={}).model_dump(), cfg, 3000.0)[0][2]


def test_cut_marks(engine):
    cfg, P = engine
    d = cfg.model_dump()
    d["structures"] = dict(meop_g=60e5)
    cfg = EngineConfig.model_validate(d)
    eng = lambda **m: Engraving(temperature=500, marks=[dict(text="A", mode="cut", **m)]).model_dump()
    left = P["wall"]["clo"] - 0.8
    w, r = P["wall"]["w"], P["wall"]["ro"]
    sigma = max(60e5 * a ** 2 / (2 * left ** 2) + 60e5 * b / left for a, b in zip(w, r))
    Sy, Su = mc.printed_material(cfg, 500)
    got = mc.check_engraving(P, eng(depth=0.0008), cfg)
    assert margin(got[0]) == pytest.approx(min(Sy / (1.5 * 1.15 * sigma), Su / (2.5 * 1.15 * sigma)) - 1, abs=0.01)
    assert got[1][1] == mc.NOT
    assert mc.check_engraving(P, eng(depth=0.002), cfg)[0][1] == mc.FAIL
    assert mc.check_engraving(P, eng(place="flange"), cfg)[0][1] == mc.NOT
    assert mc.check_engraving(P, Engraving(marks=[dict(text="A")]).model_dump(), cfg) == []


def test_manifold_shell(engine):
    d = engine[0].model_dump()
    d["structures"] = dict(d["structures"] or {}, meop_g=60e5)
    d["collector"] = dict(route="manifold", temperature=400)
    cfg = EngineConfig.model_validate(d)
    P = params.build_params(cfg)
    got = mc.check_manifold(P, cfg.collector.model_dump(), cfg)
    m = P["manifold"]
    s, t = max(m["side"], m["side_end"]), m["wall"]
    sigma = 0.75 * 60e5 * (s / math.cos(math.radians(50)) / t) ** 2 + 60e5 * s * (1 + math.tan(math.radians(50)) / 2) / (2 * t)
    Sy, Su = mc.printed_material(cfg, 400)
    f_proof, f_burst = cfg.structures.proof_factor or 1.5, cfg.structures.burst_factor or 2.5
    assert margin(got[0]) == pytest.approx(min(Sy / (f_proof * 1.15 * sigma), Su / (f_burst * 1.15 * sigma)) - 1, abs=0.01)
    assert got[1][1] == mc.NOT
    assert mc.check_manifold(None, dict(version="topology"), cfg)[0][1] == mc.NOT
