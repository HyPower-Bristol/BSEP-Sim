"""The structured injector block a CAD generator draws from (docs/models/injector-geometry.md). The field names here
are a contract: change them only with the schema name. Also the external injector that replaces the sized one."""
import math
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.injector import design
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]

TOP = {"schema", "type", "source", "units", "operating", "circuits", "element", "elements", "face", "seals", "ports",
       "checks", "buildable", "incomplete"}
OPERATING = {"pc_bar", "of", "mdot_ox_kg_s", "mdot_fuel_kg_s", "n_elements"}
CIRCUIT = {"fluid", "T_K", "rho_kg_m3", "mdot_kg_s", "dp_bar", "dp_with_cd_error_bar", "manifold_pressure_bar", "cd",
           "cone_full_deg"}
STAGE = {"nozzle_bore_d_mm", "nozzle_length_mm", "swirl_chamber_d_mm", "inlet_count", "inlet_hole_d_mm",
         "inlet_arm_radius_mm", "inlet_length_mm"}
SWIRL_ELEMENT = {"ox", "fuel", "post_outer_d_mm", "post_wall_mm", "post_clearance_mm", "recess_mm"}
HOLES = {"hole_count", "hole_d_mm", "hole_length_mm"}
FACE = {"chamber_bore_d_mm", "plate_outer_d_mm", "plate_thickness_mm"}


def _config(name="demo_3kN_40bar", **injector):
    d = yaml.safe_load(design_path(name).read_text(encoding="utf-8"))
    if injector:
        d["injector"].update(injector)
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(_config())


def test_swirl_fields_are_fixed(res):
    g = design.size(res)["geometry"]
    assert set(g) == TOP and g["schema"] == "bsep-injector-1" and g["type"] == "coax_swirl"
    assert g["source"] == "sized by BSEP-Sim"
    assert set(g["operating"]) == OPERATING
    assert set(g["circuits"]) == {"ox", "fuel"}
    assert all(set(c) == CIRCUIT for c in g["circuits"].values())
    assert set(g["element"]) == SWIRL_ELEMENT
    assert set(g["element"]["ox"]) == STAGE and set(g["element"]["fuel"]) == STAGE
    assert set(g["face"]) == FACE
    assert set(g["elements"][0]) == {"id", "x_mm", "y_mm"}
    assert len(g["elements"]) == g["operating"]["n_elements"]


def test_swirl_block_agrees_with_the_flows(res):
    g = design.size(res)["geometry"]
    assert g["circuits"]["ox"]["mdot_kg_s"] == pytest.approx(res.mdot_ox)
    assert g["circuits"]["fuel"]["mdot_kg_s"] == pytest.approx(res.mdot_fuel)
    for key in ("ox", "fuel"):                       # mdot = Cd A sqrt(2 rho dP) through the drawn bores
        c, e = g["circuits"][key], g["element"][key]
        area = math.pi * (e["nozzle_bore_d_mm"] / 2e3) ** 2
        flow = g["operating"]["n_elements"] * c["cd"] * area * math.sqrt(2 * c["rho_kg_m3"] * c["dp_bar"] * 1e5)
        assert flow == pytest.approx(c["mdot_kg_s"], rel=1e-3)
        assert c["manifold_pressure_bar"] == pytest.approx(g["operating"]["pc_bar"] + c["dp_bar"])


def test_orifice_injector_has_the_same_top_level():
    r = analysis.analyze(_config("example_2kN_30bar_n2o_ipa"))
    g = design.size(r)["geometry"]
    assert set(g) == TOP and g["type"] == "orifice" and g["buildable"] is None
    assert all(set(c) == CIRCUIT for c in g["circuits"].values())
    assert set(g["element"]["ox"]) == HOLES and set(g["face"]) == FACE
    assert g["elements"] == [] and "element positions" in g["incomplete"]


def test_external_injector_replaces_the_sized_one(res):
    sized = design.size(res)
    ext = dict(source="bench report 7, tester A", measured_fluid="water", recess=1.5e-3,
               ox=dict(cd=0.15, cone_deg=80.0, nozzle_diameter=5.0e-3), fuel=dict(cd=0.07))
    out = design.size(res, _config(external=ext).injector)
    g = out["geometry"]
    assert g["source"] == "bench report 7, tester A" and out["source"] == g["source"]
    assert g["element"]["ox"]["nozzle_bore_d_mm"] == pytest.approx(5.0)
    assert g["element"]["recess_mm"] == pytest.approx(1.5)
    assert g["circuits"]["ox"]["cd"] == 0.15 and g["circuits"]["ox"]["cone_full_deg"] == pytest.approx(80.0)
    assert g["circuits"]["ox"]["dp_with_cd_error_bar"] is None and out["residuals"] == []
    c = g["circuits"]["ox"]
    area = 0.15 * math.pi * 2.5e-3 ** 2
    dp = (res.mdot_ox / 6 / area) ** 2 / (2 * c["rho_kg_m3"]) / 1e5
    assert c["dp_bar"] == pytest.approx(dp)
    assert out["sized"][0]["R_n_mm"] == pytest.approx(sized["resized"][0]["R_n_mm"])
    assert any("measured with water" in f for f in out["flags"])


def test_external_dimensions_alone_keep_the_model_error(res):
    out = design.size(res, _config(external=dict(source="drawing B", fuel=dict(inlet_diameter=1.6e-3))).injector)
    fuel = out["geometry"]["circuits"]["fuel"]
    assert out["geometry"]["element"]["fuel"]["inlet_hole_d_mm"] == pytest.approx(1.6)
    assert fuel["dp_with_cd_error_bar"] is not None and out["residuals"]
    assert fuel["dp_bar"] < design.size(res)["geometry"]["circuits"]["fuel"]["dp_bar"]      # bigger holes, lower drop


def test_external_block_needs_a_source_and_a_value():
    with pytest.raises(ValueError):
        _config(external=dict(ox=dict(cd=0.2)))
    with pytest.raises(ValueError):
        _config(external=dict(source="x"))
