"""Strength checks of the mount and the scalloped flange against hand calculations."""
import math
from pathlib import Path

import pytest
import yaml

from bsep_sim.cad import params
from bsep_sim.engine.config import Body, EngineConfig, Mount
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
            if "Chamber wall" in r[0] or "Frame bolts" in r[0]:
                assert r[1] == mc.NOT


def test_temperature_outside_the_data_is_not_checked(engine):
    assert rows(engine, "lugs", temperature=1490)["Lug eye, bearing"][1] == mc.NOT


def test_scalloped_flange(engine):
    P = engine[1]
    body = Body(scallop=0.005, temperature=400).model_dump()
    assert mc.check_body(P, body, engine[0])[0][1] == mc.NOT       # no structures.flange
    d = engine[0].model_dump()
    d["structures"] = dict(flange=dict(seal_diameter=0.06, n_bolts=6, bolt_stress_area=2e-5, bolt_proof_strength=600e6, bolt_uts=800e6, gasket_load=0), meop_g=50e5)
    cfg = EngineConfig.model_validate(d)
    got = mc.check_body(P, body, cfg)[0]
    r, pcd, t = 0.03, P["flange"]["pcd"] / 1e3, P["flange"]["t"] / 1e3
    sigma = 6 * (50e5 * math.pi * r ** 2 / 6) * (pcd - r) / (2 * math.pi * r / 6 * t ** 2)
    Sy, Su = mc.printed_material(cfg, 400)
    assert got[1] in (mc.PASS, mc.FAIL)
    assert margin(got) == pytest.approx(min(Sy / (1.5 * 1.15 * sigma), Su / (2.5 * 1.15 * sigma)) - 1, abs=0.01)
    d["structures"]["flange"]["seal_diameter"] = 0.115
    assert mc.check_body(P, body, EngineConfig.model_validate(d))[0][1] == mc.FAIL
