"""The single-passage injector case: what it runs and refuses, the files it writes, how a run is read, and one run where OpenFOAM is found."""

import json
import math

import pytest

from bsep_sim.cfd import openfoam as of
from bsep_sim.cfd import orifice_case as oc
from bsep_sim.engine import io
from bsep_sim.injector.plain_orifice import cd_ultimate
from bsep_sim.textio import EXAMPLES
from bsep_sim.validation import outside

DEMO = EXAMPLES.parent / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"


def variant(**injector):
    cfg = io.load(DEMO)
    d = cfg.model_dump(mode="json", exclude_defaults=True)
    d.pop("injector")
    return type(cfg).model_validate(dict(d, **injector))


ORIFICE = dict(orifice_injector=dict(n_holes_ox=12, n_holes_fuel=12, cd_ox=0.75, cd_fuel=0.75))
SHEAR = dict(injector=dict(type="shear_coax", n_elements=6, element=dict(cd_ox=0.75, cd_fuel=0.75), layout=dict(post_wall=0.5e-3)))


@pytest.fixture(scope="module")
def hole():
    return oc.passage(variant(**ORIFICE), "ox")


@pytest.fixture(scope="module")
def annulus():
    return oc.passage(variant(**SHEAR), "fuel")


def test_swirl_and_bad_input_are_refused():
    with pytest.raises(of.OpenFOAMError, match="two-phase"):
        oc.passage(DEMO, "fuel")
    with pytest.raises(of.OpenFOAMError, match="unknown circuit"):
        oc.passage(DEMO, "water")
    with pytest.raises(of.OpenFOAMError, match="no injector"):
        oc.passage(EXAMPLES / "e4_like.yaml")
    with pytest.raises(of.OpenFOAMError, match="N2O"):
        oc.passage(EXAMPLES / "example_2kN_30bar_n2o_ipa.yaml", "ox")
    with pytest.raises(of.OpenFOAMError, match="pintle port"):
        oc.passage(variant(injector=dict(type="pintle", n_elements=6, element=dict(cd_ox=0.75, cd_fuel=0.75, pintle_diameter=0.012))), "ox")


def test_passage_matches_the_sizing(hole, annulus):
    # 12 holes share the oxidiser flow, and mdot = Cd A sqrt(2 rho dp) gives the input Cd back
    assert hole["mdot"] == pytest.approx(0.721878 / 12, rel=1e-4) and hole["ri"] == 0
    for p in (hole, annulus):
        area = math.pi * (p["ro"] ** 2 - p["ri"] ** 2)
        assert p["mdot"] / (area * math.sqrt(2 * p["rho"] * p["sizing"]["dp_pa"])) == pytest.approx(0.75, rel=1e-6)
    assert annulus["ri"] > 0 and annulus["shape"] == "annulus"
    assert any("annulus length" in f for f in annulus["flags"])


@pytest.mark.parametrize("which", ["hole", "annulus"])
def test_case_files(which, request, tmp_path):
    case = oc.build(request.getfixturevalue(which), 8)
    assert case.meta["kind"] == "injector" and 500 < case.cells < 20_000
    mesh = case.files["system/blockMeshDict"]
    assert all(f"{n} {{ type {t};" in mesh for n, t in oc.KINDS.items())
    assert "planeType pointAndNormal" in case.files["system/controlDict"]
    of.write_case(case, tmp_path / "c")
    assert oc.predict(case)["dp_pa"] == 800000.0


def fake_run(folder, case, dp, swing=0.0):
    """A finished job with histories that hold the pressure drop dp."""
    of.write_case(case, folder)
    p = case.meta["passage"]
    q = p["mdot"] / p["rho"] * math.sin(oc.WEDGE) / (2 * math.pi)
    for name, value in (("feed", lambda i: dp / p["rho"] * (1 + swing * (i % 2))), ("exit", lambda i: 0.0), ("flow", lambda i: q)):
        d = folder / "postProcessing" / name / "0"
        d.mkdir(parents=True)
        (d / "surfaceFieldValue.dat").write_text("".join(f"{10 * i}\t{value(i):.12g}\n" for i in range(1, 101)), encoding="utf-8")
    job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    job.update(state="finished", time=1000.0, nprocs=1, solver_seconds=1.0)
    (folder / "job.json").write_text(json.dumps(job), encoding="utf-8")


def test_read_monitor_and_outside_result(hole, tmp_path):
    case = oc.build(hole, 8)
    fake_run(tmp_path / "run", case, 7.2e5)
    fake_run(tmp_path / "coarse", oc.build(hole, 8), 7.3e5)
    r = oc.read(tmp_path / "run")
    assert r["settled"] and r["not_checked"] is None and r["dp_pa"] == pytest.approx(7.2e5)
    assert r["cd"] == pytest.approx(0.75 * math.sqrt(8 / 7.2))          # hand calculation: cd goes with dp^-0.5
    assert all(c["status"] == "NOT CHECKED" for c in r["checks"].values())
    assert oc.monitor(tmp_path / "run", 20)["series"][0]["values"][-1] == pytest.approx(7.2)
    doc, tables = oc.outside_result(tmp_path / "run", tmp_path / "coarse")
    got = outside.parse(doc, tables)
    assert {v["quantity"]: v["value"] for v in got["values"]}["dp_inner"] == pytest.approx(7.2e5)
    assert outside.compare(got, variant(**ORIFICE))["status"] == outside.OPEN


def test_an_unsettled_run_is_not_judged(hole, tmp_path):
    fake_run(tmp_path / "run", oc.build(hole, 8), 7.2e5, swing=0.02)
    r = oc.read(tmp_path / "run")
    assert not r["settled"] and "swings" in r["not_checked"]


@pytest.mark.slow
@pytest.mark.skipif(of.find_install() is None, reason="OpenFOAM is not installed")
def test_run_of_a_sharp_edged_hole(hole, tmp_path):
    of.write_case(oc.build(hole, 12), tmp_path / "c")
    of.run(tmp_path / "c")
    r = oc.read(tmp_path / "c")
    assert r["settled"]
    assert r["cd"] == pytest.approx(cd_ultimate(oc.L_OVER_D), rel=0.05)   # Lichtarowicz et al. 1965, not fitted to
