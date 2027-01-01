"""Cold-flow test reduction (injector/cold_flow.py, docs/models/injector-cold-flow.md)."""
import csv
import json
import math
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import analysis, io
from bsep_sim.injector import cold_flow as cf, design
from bsep_sim.server import inputs, tier3
from test_injector_geometry import _config
from test_injector_types import _config as typed

ROOT = Path(__file__).resolve().parents[1]
WATER = 998.2067
HEAD = "circuit,kind,p_up_bar,p_down_bar,mdot_kg_s,T_C\n"


def _res(cfg):
    return analysis.analyze(cfg.model_copy(update=dict(losses=None, structures=None, transient=None)))


@pytest.fixture(scope="module")
def coax():
    cfg = _config()
    return cfg, design.size(_res(cfg))


def _made(cda, circuit="fuel", zero=0.12, k=1000.0, flows=(0.4, 0.6, 0.8), back=0.0):
    """Readings of a made-up test with a known CdA, zero offset and line loss."""
    rows = [f"{circuit},zero,{zero},0,,20", f"{circuit},line,{zero + k * 0.25 / WATER:.9f},0,0.5,20"]
    for m in flows:
        dp = m * m / WATER * (k + 0.5 / cda ** 2 * 1e-5)
        rows.append(f"{circuit},test,{zero + dp + back:.9f},{back},{m},20")
    return HEAD + "\n".join(rows)


def test_hand_check():
    text = "circuit,kind,p_up_bar,mdot_kg_s\nfuel,zero,0.12,\nfuel,line,0.37,0.5\nfuel,test,4.23,0.5"
    r = cf.reduce_circuit(cf.read_points(text), lambda T: 998.2)
    assert r["points"][0]["dp_bar"] == pytest.approx(3.86) and r["points"][0]["dp_line_bar"] == pytest.approx(0.25)
    assert r["cda_mm2"] == pytest.approx(0.5 / math.sqrt(2 * 998.2 * 3.86e5) * 1e6) == pytest.approx(18.01, abs=0.01)


def test_both_tares_are_needed_to_get_the_known_area_back():
    pts = cf.read_points(_made(18e-6))
    r = cf.reduce_circuit(pts, lambda T: WATER)
    assert r["cda_mm2"] == pytest.approx(18.0, rel=1e-6) and r["scatter_pct"] < 1e-4 and abs(r["offset_bar"]) < 1e-5
    assert not r["flags"]
    no_zero = cf.reduce_circuit([p for p in pts if p["kind"] != "zero"], lambda T: WATER)
    no_line = cf.reduce_circuit([p for p in pts if p["kind"] != "line"], lambda T: WATER)
    assert any("no zero row" in f for f in no_zero["flags"]) and any("no line row" in f for f in no_line["flags"])
    assert no_line["cda_mm2"] < 17.6


def test_a_zero_that_drifts_is_found():
    rows = _made(18e-6, k=1.0, flows=(0.2, 0.3, 0.45)).replace("fuel,zero,0.12", "fuel,zero,0.0").replace("fuel,line", "#")
    r = cf.reduce_circuit(cf.read_points(rows), lambda T: WATER)
    assert r["offset_bar"] == pytest.approx(0.12, abs=1e-3)
    assert any("pressure offset of +0.120 bar" in f for f in r["flags"])


def test_weighed_catch_and_instrument_part():
    text = ("circuit,kind,p_up_bar,mass_kg,tare_kg,time_s,u_mass_kg,u_time_s,u_p_bar,thrust_N\n"
            "ox,zero,0.0,,,,,,,3.0\nox,test,4.0,12.0,2.0,20.0,0.05,0.1,0.04,-1.5\n")
    p = cf.reduce_circuit(cf.read_points(text), lambda T: 1000.0)["points"][0]
    assert p["mdot"] == pytest.approx(0.5) and p["thrust_change_N"] == pytest.approx(-4.5)
    um = math.hypot(0.05 * math.sqrt(2) / 10, 0.1 / 20)
    assert p["instrument_pct"] == pytest.approx(100 * math.hypot(um, 0.5 * 0.04 / 4.0))


def test_published_water_flow_of_a_swirl_element():
    """Kenny et al. 2008, Fig 17: 0.09 kg/s, nozzle bore 2.08 mm, pressure drop and discharge coefficient at 15 back pressures."""
    with open(ROOT / "data/extracted/injector/20090001890_fig17_cd_dp_vs_backpressure.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(q for q in f if not q.startswith("#")))
    text = HEAD + "\n".join(f"ox,test,{10 * (float(r['Pc_MPa']) + float(r['injector_dP_MPa']))},{10 * float(r['Pc_MPa'])},0.09,20" for r in rows)
    got = cf.reduce_circuit(cf.read_points(text), lambda T: WATER)
    area = math.pi / 4 * 2.08 ** 2
    assert len(rows) == 15
    for p, r in zip(got["points"], rows):
        assert p["cda_mm2"] / area == pytest.approx(float(r["Cd"]), rel=0.006)


def test_design_values_come_back(coax):
    """A test that measures the design CdA gives ratio 1 and the design pressure drop."""
    cfg, out = coax
    fl = out["fluids"]
    for key, mdot in (("ox", out["elements"][0]["mdot_element"] * 6), ("fuel", out["elements"][1]["mdot_element"] * 6)):
        cda = mdot / math.sqrt(2 * fl["rho_" + key] * fl["dp_" + key])
        d = cf.compare(out, cf.read_points(_made(cda, key)))
        r = d["circuits"][key]
        assert r["ratio"] == pytest.approx(1, abs=2e-4) and r["dp_at_design_flow_bar"] == pytest.approx(8.0, rel=4e-4)
        json.dumps(d, allow_nan=False)


def test_measured_values_enter_the_design(coax):
    cfg, out = coax
    text = _made(15e-6, "ox") + "\n" + _made(20e-6, "fuel").split("\n", 1)[1]
    d = cf.compare(out, cf.read_points(text), source="test 1")
    assert d["of_shift"] == pytest.approx(d["circuits"]["ox"]["ratio"] / d["circuits"]["fuel"]["ratio"])
    new = cf.with_measured(cfg, d)
    assert new.injector.external.source == "test 1" and new.injector.external.measured_fluid == "WATER"
    again = design.size(_res(new))
    for row, key in zip(again["resized"], ("ox", "fuel")):
        assert row["cd_measured"] and row["dp_friction_bar"] == pytest.approx(d["circuits"][key]["dp_at_design_flow_bar"], rel=1e-3)
    assert cf.compare(again, cf.read_points(text))["circuits"]["ox"]["ratio"] == pytest.approx(d["circuits"]["ox"]["ratio"], rel=1e-6)
    assert d["as_built"]["cda_ox"]["value"] == pytest.approx(15e-6, rel=1e-3)
    from bsep_sim.engine.hardware import CdAValue
    CdAValue(**d["as_built"]["cda_ox"])


def test_impinging_type_and_cavitation_flag():
    cfg = typed("unlike_doublet")
    out = design.size(_res(cfg))
    row = out["elements"][0]
    cda = row["Cd"] * row["A_total_mm2"] * 1e-6
    low = cf.compare(out, cf.read_points(_made(cda, "ox")))
    assert low["circuits"]["ox"]["cd"] == pytest.approx(row["Cd"], rel=1e-3)
    assert any("cavitation number" in f for f in low["flags"])
    high = cf.compare(out, cf.read_points(_made(cda, "ox", back=40.0)))
    assert not any("cavitation number" in f for f in high["flags"])
    assert cf.with_measured(cfg, low).injector.external.ox.cd == pytest.approx(row["Cd"], rel=1e-3)


def test_orifice_injector_with_n2o():
    cfg = io.load(ROOT / "configs/example_2kN_30bar_n2o_ipa.yaml")
    text = _made(28e-6, "ox") + "\n" + _made(20e-6, "fuel").split("\n", 1)[1]
    d = cf.run(cfg, text)
    ox = d["circuits"]["ox"]
    assert ox["design_cd"] == pytest.approx(cfg.orifice_injector.cd_ox) and "dp_at_design_flow_bar" not in ox
    assert any("N2O flashes" in f for f in d["flags"]) and d["of_shift"] is None
    with pytest.raises(ValueError, match="no measurement of N2O flow"):
        cf.with_measured(cfg, d)
    new = cf.with_measured(cfg, d, "area check only").orifice_injector
    assert new.cd_ox == pytest.approx(ox["cd"], rel=1e-3) and "area check only" in new.cd_source


@pytest.mark.parametrize("text, why", [
    ("circuit,kind", "at least one row"), ("circuit,flow\nox,1", "unknown column"), ("circuit,kind\nlox,test", "circuit is ox or fuel"),
    ("circuit,kind,p_up_bar\nox,test,a", "not a number"), ("circuit,kind,p_up_bar\nox,test,nan", "finite"),
    ("circuit,kind,p_up_bar\nox,test", "number of cells"), ("circuit,kind,p_up_bar,mdot_kg_s\nox,zero,0,", "no test row"),
    ("circuit,kind,p_up_bar,mdot_kg_s\nox,test,4,", "needs mdot_kg_s"), ("circuit,kind,p_up_bar,mdot_kg_s\nox,test,-1,0.5", "no pressure drop"),
    ("circuit,kind,p_up_bar,mass_kg,tare_kg,time_s\nox,test,4,1,2,10", "caught mass")])
def test_bad_tables_say_what_is_wrong(coax, text, why):
    with pytest.raises(ValueError, match=why):
        cf.compare(coax[1], cf.read_points(text))


def test_server_task_and_cli(tmp_path, capsys):
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    d = tier3.TASKS["cold_flow_reduction"](cfg, dict(points=_made(18e-6), source="water 1"), None)
    assert d["circuits"]["fuel"]["cda_mm2"] == pytest.approx(18, rel=1e-4) and d["external"]["source"] == "water 1"
    with pytest.raises(inputs.InputError):
        tier3.TASKS["cold_flow_reduction"](cfg, dict(points="circuit\nx"), None)
    f = tmp_path / "points.csv"
    f.write_text(_made(18e-6), encoding="utf-8")
    new = tmp_path / "new.yaml"
    assert cli.main(["coldflow", str(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"), str(f), "-o", str(tmp_path / "o.json"), "--write-config", str(new)]) == 0
    assert "design 18.338 mm2" in capsys.readouterr().out
    written = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))
    assert written["circuits"]["fuel"]["cda_mm2"] == pytest.approx(d["circuits"]["fuel"]["cda_mm2"])
    assert io.load(new).injector.external.fuel.cd == pytest.approx(d["external"]["fuel"]["cd"])
