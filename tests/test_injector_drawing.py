"""Injector section and face drawings (injector/drawing.py): every type, from the geometry block and nothing else."""
import copy
import json
import re
import xml.etree.ElementTree as ET

import pytest

from bsep_sim.engine import analysis
from bsep_sim.injector import design, drawing
from test_injector_geometry import _config as swirl_config
from test_injector_types import CASES, _config

LENGTH = re.compile(r"_mm$")


@pytest.fixture(scope="module")
def blocks():
    r = analysis.analyze(swirl_config())
    out = {k: design.size(r, _config(k).injector)["geometry"] for k in CASES}
    out["coax_swirl"] = design.size(r, swirl_config(layout=dict(recess=1.5e-3, post_wall=0.4e-3)).injector)["geometry"]
    out["coax_swirl_open"] = design.size(r)["geometry"]
    out["orifice"] = design.size(analysis.analyze(swirl_config("example_2kN_30bar_n2o_ipa")))["geometry"]
    return json.loads(json.dumps(out))                                 # what a file holds: no Python object reaches the drawing


KINDS = [*CASES, "coax_swirl", "coax_swirl_open", "orifice"]


@pytest.mark.parametrize("kind", KINDS)
def test_every_type_draws_from_the_block_alone(blocks, kind):
    g = blocks[kind]
    before = copy.deepcopy(g)
    v = drawing.views(g)
    assert g == before
    for svg in [*v["section"], v["element"], v["face"], drawing.sheet(g)]:
        assert "nan" not in svg and "None" not in svg and "inf" not in svg
        ET.fromstring(svg)                                             # well formed
    assert len(v["section"]) == (2 if kind.startswith("like_") else 1)


@pytest.mark.parametrize("kind", KINDS)
def test_dimension_text_is_a_value_of_the_block(blocks, kind):
    g, held = blocks[kind], set()

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if LENGTH.search(k) and isinstance(v, (int, float)):
                    held.add(round(v, 3))
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(g)
    shown = [float(v) for v in re.findall(r'data-mm="([^"]+)"', drawing.sheet(g))]
    assert shown and all(any(abs(v - h) < 1.5e-3 + 1e-5 * v for h in held) for v in shown)


def test_a_changed_block_changes_the_drawing(blocks):
    g = copy.deepcopy(blocks["shear_coax"])
    g["element"]["recess_mm"] = 3.21
    assert "3.21 mm" in drawing.sheet(g) and "3.21 mm" not in drawing.sheet(blocks["shear_coax"])


def test_null_dimensions_are_noted_and_dashed(blocks):
    notes = " ".join(drawing.views(blocks["coax_swirl_open"])["notes"])
    assert "recess is not given" in notes and "post wall is not given" in notes
    v = drawing.views(blocks["orifice"])
    assert "positions are not given" in " ".join(v["notes"]) and "element positions are not given" in v["face"]
    assert "hole length is not given" in " ".join(v["notes"])


def test_face_shows_every_element_and_port(blocks):
    g = copy.deepcopy(blocks["showerhead"])
    n = drawing.views(g)["face"].count("<ellipse")
    assert n == 1 + 6 * 6                                              # chamber bore and six holes on each of six elements
    g["ports"] = [dict(name="igniter <1>", x_mm=0.0, y_mm=0.0, d_mm=6.0)]
    face = drawing.views(g)["face"]
    assert face.count("<ellipse") == n + 1 and "igniter &lt;1&gt;" in face


def test_other_schema_is_refused(blocks):
    with pytest.raises(ValueError):
        drawing.sheet(dict(blocks["pintle"], schema="bsep-injector-9"))


@pytest.mark.parametrize("kind", ["pintle", "single_swirl"])
def test_momentum_balance_angles_are_marked_unvalidated(blocks, kind):
    assert "(momentum balance, UNVALIDATED)" in drawing.sheet(blocks[kind])


def test_app_marks_start_values_and_unvalidated_results():
    """The page names the start values that are still in use and marks every unvalidated spray result beside its number."""
    from pathlib import Path
    s = (Path(drawing.__file__).parents[1] / "web/cae/js/st_inj.js").read_text(encoding="utf-8")
    assert "Start values, not design values: " in s and "startNote(); };" in s
    for label in ("Spray half-angle, unvalidated", "Combined sheet half-angle, unvalidated", "Mass median drop, µm, unvalidated"):
        assert label in s
