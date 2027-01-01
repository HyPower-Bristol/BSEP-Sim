"""Faults found in the review of the element types, with the cases that showed them."""
import json
import math
import time
from pathlib import Path

import pytest
from pydantic import ValidationError

from bsep_sim import cli
from bsep_sim.engine import analysis, io
from bsep_sim.injector import cold_flow as cf, design, drawing, external, wall_mixture
from bsep_sim.server import tier3
from test_injector_geometry import _config as coax
from test_injector_types import CASES, _config

ROOT = Path(__file__).resolve().parents[1]
SRC = dict(source="made up")


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(_config("pintle").model_copy(update=dict(losses=None, structures=None, transient=None)))


def _pintle(res, element=None, drop=(), **ext):
    el = {k: v for k, v in {**CASES["pintle"]["element"], **(element or {})}.items() if k not in drop}
    cfg = _config("pintle").model_dump(mode="json")
    cfg["injector"] = dict(type="pintle", n_elements=1, element=el, external=dict(SRC, **ext) if ext else None)
    return design.size(res, type(res.config).model_validate(cfg).injector)


# ---------- 1: counts and drawings ----------
@pytest.mark.parametrize("n", [401, 100_000, 1_000_000])
def test_port_count_is_bounded_with_a_message(n):
    with pytest.raises(ValidationError, match="hole_count[\\s\\S]*less than or equal to 400"):
        external.External(**SRC, ox=dict(hole_count=n))


def test_other_counts_are_bounded():
    with pytest.raises(ValidationError, match="less than or equal to 60"):
        external.External(**SRC, ox=dict(inlet_count=61))
    for block in (dict(n_inlets_ox=61), dict(n_inlets_fuel=10**6)):
        with pytest.raises(ValidationError, match="less than or equal to 60"):
            coax(**block)


def test_the_largest_allowed_injectors_draw_small_and_fast(res):
    """1000 pintles of 400 ports, the most that the limits allow."""
    cfg = _config("pintle", n_elements=4, element=dict(n_ports=400, blockage=0.4))
    g = design.size(res, cfg.injector)["geometry"]
    many = dict(g, elements=[dict(g["elements"][0], x_mm=0.1 * i) for i in range(1000)])
    t = time.time()
    v = drawing.views(many)
    assert sum(len(q) for q in (*v["section"], v["element"], v["face"])) < 600_000 and time.time() - t < 5
    assert any("401000 openings" in n and "too many to draw" in n for n in v["notes"])
    few = drawing.views(g)
    assert not any("too many" in n for n in few["notes"])


# ---------- 2: measured pintle ports ----------
def test_hole_count_alone_is_refused(res):
    with pytest.raises(ValidationError, match="external.ox.hole_count: also give the port size"):
        _pintle(res, drop=("n_ports", "blockage"), ox=dict(hole_count=8))
    with pytest.raises(ValidationError, match="external.ox.hole_count: also give the port size"):
        _pintle(res, drop=("n_ports", "blockage"), ox=dict(hole_count=8, slot_height=1e-3))


def test_measured_slots_replace_sized_holes(res):
    d = _pintle(res, element=dict(port="hole"), drop=("blockage",), ox=dict(slot_width=2e-3, slot_height=1.5e-3))
    p = d["geometry"]["element"]["ox"]
    assert (p["port"], p["port_count"], p["port_width_mm"], p["port_height_mm"]) == ("slot", 12, pytest.approx(2.0), pytest.approx(1.5))
    assert p["area_mm2"] == pytest.approx(12 * 2.0 * 1.5)
    with pytest.raises(ValidationError, match="slot_height: element.port is hole"):
        _pintle(res, element=dict(port="hole"), drop=("blockage",), ox=dict(slot_height=1.5e-3))


def test_measured_ports_without_a_sized_count(res):
    d = _pintle(res, drop=("n_ports", "blockage"), ox=dict(hole_count=8, hole_diameter=2e-3))["geometry"]["element"]["ox"]
    assert (d["port"], d["port_count"], d["port_d_mm"]) == ("hole", 8, pytest.approx(2.0)) and d["area_mm2"] == pytest.approx(8 * math.pi)
    d = _pintle(res, drop=("n_ports", "blockage"), ox=dict(hole_count=8, slot_width=2e-3, slot_height=2e-3))["geometry"]["element"]["ox"]
    assert (d["port"], d["port_count"], d["area_mm2"]) == ("slot", 8, pytest.approx(32.0))
    d = _pintle(res, element=dict(port="hole"), drop=("n_ports", "blockage"), ox=dict(hole_count=8))["geometry"]["element"]["ox"]
    assert (d["port"], d["port_count"]) == ("hole", 8)
    for bad in (dict(hole_diameter=2e-3), dict(slot_width=2e-3)):
        with pytest.raises(ValidationError, match="needs the number of"):
            _pintle(res, drop=("n_ports", "blockage"), ox=bad)
    with pytest.raises(ValidationError, match="hole_diameter for round ports, or slot_width and slot_height"):
        _pintle(res, ox=dict(hole_diameter=2e-3, slot_width=2e-3))


# ---------- 3: a size that is not corrected for friction ----------
def test_unsized_friction_is_flagged(res):
    for kind, need in (("simplex_swirl", dict(ox=11.38, fuel=8.73)), ("single_swirl", dict(ox=11.38))):
        element = dict(cone_fuel_deg=80.0) if kind == "simplex_swirl" else {}
        # the figures of the review were for the usual inlet length, before the wall round the swirl chamber was kept
        d = design.size(res, _config(kind, resize_to_friction=False, element=element, layout=dict(min_web=1e-6)).injector)
        for row in d["elements"]:
            said = [f for f in d["flags"] if f.startswith(f"{row['circuit']}: this injector needs")]
            if row["key"] in need:
                assert row["dp_bar"] == pytest.approx(need[row["key"]], abs=0.01)
                assert len(said) == 1 and f"{row['dp_bar']:.2f} bar" in said[0] and "8.00 bar" in said[0]
            else:
                assert not said
        assert not any("this injector needs" in f for f in design.size(res, _config(kind).injector)["flags"])


# ---------- 4: swirl chamber inside the annulus ----------
def test_swirl_chamber_inside_the_annulus_cannot_be_built(res):
    name = "swirl chamber and inlets inside the annulus round the post"
    g = design.size(res, _config("single_swirl", element=dict(annulus_length=0.03)).injector)["geometry"]
    row = next(c for c in g["checks"] if c["name"] == name)
    assert not row["ok"] and not g["buildable"] and "annulus_length of at most" in row["fix"]
    longest = g["element"]["ox"]["nozzle_length_mm"]
    ok = design.size(res, _config("single_swirl", element=dict(annulus_length=0.99e-3 * longest)).injector)["geometry"]
    assert not any(c["name"] == name for c in ok["checks"])


# ---------- 5: gas at the wall with a fuel film ----------
def test_wall_gas_with_a_fuel_film_uses_what_the_elements_run_at():
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/example_1kN_50bar.yaml")
    d = cfg.model_dump(mode="json")
    d["film"] = dict(fraction=0.05, state="gas", slot_height=0.3e-3, u_c=30.0)
    d["injector"] = d.get("injector") or dict(n_elements=6, t_post=0.5e-3)
    d["injector"]["layout"] = dict(rings=[dict(n=1, radius=0.0), dict(n=d["injector"]["n_elements"] - 1, radius=9e-3, fuel_scale=1.2)])
    for k in ("losses", "structures", "transient"):
        d[k] = None
    cfg = type(cfg).model_validate(d)
    r = analysis.analyze(cfg)
    out = design.size(r)
    w = wall_mixture.analyse(r, out, cfg.injector)
    of = cfg.operating.of / 0.95
    assert w["of"] == pytest.approx(of) == pytest.approx(1.474, abs=1e-3) and cfg.operating.of == 1.4
    # mass balance: the rings together burn all the oxidiser and the fuel that is not film
    m_ox = sum(q["ox_share"] for q in w["rings"]) * r.mdot_ox
    m_fuel = sum(q["ox_share"] * r.mdot_ox / q["of"] for q in w["rings"])
    assert m_ox == pytest.approx(r.mdot_ox) and m_fuel + 0.05 * r.mdot_fuel == pytest.approx(r.mdot_fuel)
    assert m_fuel == pytest.approx(out["elements"][1]["mdot_element"] * out["n_elements"])
    assert any("1.474" in f and "1.400" in f for f in w["flags"])


# ---------- 6: cold-flow values that do not fit the design ----------
def _table(*rows):
    return "circuit,kind,p_up_bar,mdot_kg_s\n" + "\n".join(rows)


PSI_AS_BAR = _table("fuel,test,61,0.5")


@pytest.fixture(scope="module")
def demo():
    return coax()


def _swapped(out):
    """Perfect readings of both circuits at 8 bar in water, labelled the wrong way round."""
    fl, rows = out["fluids"], []
    for key, i, wrong in (("ox", 0, "fuel"), ("fuel", 1, "ox")):
        cda = out["elements"][i]["mdot_element"] * out["n_elements"] / math.sqrt(2 * fl["rho_" + key] * fl["dp_" + key])
        rows.append(f"{wrong},test,8,{cda * math.sqrt(2 * 998.4 * 8e5):.6f}")
    return _table(*rows)


def test_psi_typed_as_bar_is_refused(demo):
    d = cf.run(demo, PSI_AS_BAR)
    assert d["external"]["fuel"]["cd"] == pytest.approx(0.021, abs=5e-4) and len(d["refused"]) == 1 and "0.5 to 2" in d["refused"][0]
    with pytest.raises(ValueError, match="were not put into the design"):
        cf.with_measured(demo, d)
    new = cf.with_measured(demo, d, "plugged on purpose").injector.external
    assert new.fuel.cd == d["external"]["fuel"]["cd"] and "accepted against the check: plugged on purpose" in new.source


def test_swapped_circuits_are_refused(demo):
    out = design.size(analysis.analyze(demo))
    d = cf.run(demo, _swapped(out))
    assert d["external"]["ox"]["cd"] == pytest.approx(0.178, abs=0.004)
    assert len(d["refused"]) == 1 and "swapped" in d["refused"][0]
    right = _swapped(out).replace("fuel,test", "X").replace("ox,test", "fuel,test").replace("X", "ox,test")
    assert cf.run(demo, right)["refused"] == []


def test_refusal_reaches_the_server_and_the_command_line(demo, tmp_path, capsys):
    task = tier3.TASKS["cold_flow_reduction"]
    assert task(demo, dict(points=PSI_AS_BAR), None)["injector"] is None
    ok = task(demo, dict(points=PSI_AS_BAR, accept="known"), None)["injector"]
    assert ok["path"] == "injector.external" and "known" in ok["value"]["source"]
    f, new = tmp_path / "p.csv", tmp_path / "new.yaml"
    f.write_text(PSI_AS_BAR, encoding="utf-8")
    args = ["coldflow", str(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"), str(f), "-o", str(tmp_path / "o.json"), "--write-config", str(new)]
    assert cli.main(args) != 0 and not new.exists() and "--accept" in capsys.readouterr().err
    assert cli.main([*args, "--accept", "known"]) == 0 and "known" in io.load(new).injector.external.source


# ---------- issue 249: clearer refusals ----------
@pytest.mark.parametrize("bad", [dict(element=dict(cone_fuel_deg=1e-9)), dict(external=dict(SRC, ox=dict(cd=1e-300)))])
def test_extreme_inputs_are_refused_by_name(bad):
    with pytest.raises(ValidationError, match="greater than or equal to"):
        _config("simplex_swirl", **bad)


def test_extreme_sizes_are_refused(res):
    with pytest.raises(ValidationError, match="less than or equal to 0.5"):
        external.External(**SRC, fuel=dict(annulus_outer_diameter=1e300))
    with pytest.raises(ValidationError, match="depth"):
        coax(high_frequency=dict(cavity=dict(area_fraction=0.1, depth=1e-6)))
    cfg = _config("unlike_doublet", external=dict(SRC, ox=dict(hole_diameter=0.4)))
    with pytest.raises(ValueError, match="far too large"):
        design.size(res, cfg.injector)


@pytest.mark.parametrize("text, why", [
    ("circuit,kind,p_up_bar,p_up_bar,mdot_kg_s\nox,test,4,5,0.5", "is there twice"),
    ("circuit,kind,p_up_bar,mdot_kg_s\nox,zero,-5,\nox,test,4,0.5", "outside -1.02"),
    ("circuit,kind,p_up_bar,mass_kg,tare_kg,time_s\nox,test,4,10,-2,20", "tare_kg -2 is outside"),
    ("circuit,kind,p_up_bar,mdot_kg_s\nox,test,1e308,0.5", "outside"), ("circuit,kind,p_up_bar,mdot_kg_s\nox,test,4,1e-300", "outside"),
    ("circuit,kind,p_up_bar,mdot_kg_s,\nox,test,4,0.5,7", "column without a name")])
def test_cold_flow_tables_with_slips(text, why):
    with pytest.raises(ValueError, match=why):
        cf.read_points(text)


def test_spreadsheet_leftovers_are_read():
    rows = cf.read_points("circuit,kind,p_up_bar,mdot_kg_s,,\nox,zero,0.8,,,\nox,test,4,0.5,,\n,,,,,\n")
    assert [r["kind"] for r in rows] == ["zero", "test"]
    assert any("zero reading is +0.80 bar" in f for f in cf.reduce_circuit(rows, lambda T: 998.0)["flags"])


def test_missing_file_is_a_message(tmp_path, capsys):
    assert cli.main(["coldflow", str(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"), str(tmp_path / "none.csv")]) != 0
    err = capsys.readouterr().err
    assert "cannot read the cold-flow table" in err and "Traceback" not in err


def test_the_other_circuit_keeps_its_source(demo):
    old = dict(source="flow 1", measured_fluid="IPA", ox=dict(cd=0.17, cone_deg=None))
    new = external.merged(old, "flow 2", "WATER", dict(fuel=dict(cd=0.08)))
    assert new == dict(source="fuel: flow 2. ox: flow 1", measured_fluid="WATER (fuel), IPA (ox)", ox=dict(cd=0.17), fuel=dict(cd=0.08))
    assert external.merged(None, "a", "WATER", dict(ox=dict(cd=0.2))) == dict(source="a", measured_fluid="WATER", ox=dict(cd=0.2))


def test_written_config_keeps_assumed_values_assumed(tmp_path):
    cfg = coax(layout=dict(recess=1e-3))
    d = cf.run(cfg, _table("ox,test,8,0.67"))
    assert not d["refused"]
    assert "min_web" not in cf.with_measured(cfg, d).injector.layout.model_fields_set
    json.dumps(d, allow_nan=False)
