import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.cad import body, params
from bsep_sim.cad.body_shapes import mesh, polygon_sdf
from bsep_sim.cad.checks import overhang
from bsep_sim.engine.config import Body, EngineConfig

ROOT = Path(__file__).resolve().parents[1]
SPEC = Body(lugs={}, ribs={}, scallop=0.006).model_dump()


def closed_volume(V, F):
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    key = E[:, 0] * 10**8 + E[:, 1]
    assert len(np.unique(key)) == len(key) and np.isin(E[:, 1] * 10**8 + E[:, 0], key).all()
    t = V[F]
    return np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6


def test_sphere_mesh_is_closed_and_has_its_volume():
    g = -12 + 0.5 * np.arange(49)
    x, y, z = np.meshgrid(g, g, g, indexing="ij")
    V, F = mesh(np.sqrt(x * x + y * y + z * z) - 8, (-12, -12, -12), 0.5)
    assert closed_volume(V, F) == pytest.approx(4 / 3 * np.pi * 8**3, rel=0.02)


def test_polygon_distance_of_a_square():
    square = np.array([[0, 0], [2, 0], [2, 2], [0, 2]], float)
    assert np.allclose(polygon_sdf(square, np.array([1.0, 3.0, 3.0]), np.array([1.0, 1.0, 3.0])), [-1, 1, np.sqrt(2)])


@pytest.fixture(scope="module")
def demo():
    return params.build_params(EngineConfig.model_validate(yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))))


def test_off_by_default_leaves_the_cad_parameters_alone(demo, tmp_path):
    assert "body" not in demo
    assert body.cad_files(demo, "assembly", tmp_path, 0.25) == (None, None)


def test_features_are_closed_stay_between_the_rings_and_cut_clear_of_the_ring(demo):
    meshes, _ = body.preview(demo, SPEC, h=1.0)
    names = [m[0] for m in meshes]
    assert names == ["lug1", "lug2", "rib1", "rib2", "rib3", "rib4", "flange"]
    lo, hi = body.limits(demo)
    for name, V, F, N in meshes:
        assert closed_volume(V, F) > 0, name
        assert np.allclose(np.linalg.norm(N, axis=2), 1)
        if name != "flange":
            u = V[:, 2] - demo["frame"]["zc0"]
            assert u.min() >= lo - 1.5 and u.max() <= hi + 1.5, name
    R, ring = demo["flange"]["R"], demo["parts"]["head_ring"]["bbox"][3]
    assert R - body.scallop_depth(demo, dict(SPEC, scallop=0.015)) >= ring + 1.5 - 1e-9


def test_lug_undersides_print(demo):
    _, V, F, _ = body.preview(demo, Body(lugs={}).model_dump(), h=0.35)[0][0]
    assert overhang(V[F], 45.0, z_from=demo["frame"]["zc0"] + 1)["significant_mm2"] < 4      # a round bore leaves about 20 here


def test_cad_files_of_a_part(demo, tmp_path):
    P = dict(demo, body=SPEC)
    add, cut = body.cad_files(P, "assembly", tmp_path, 1.0)
    assert add.stat().st_size > 1000 and cut.stat().st_size > 1000
    assert body.cad_files(P, "flange", tmp_path, 1.0)[0] is None
    assert body.cad_files(P, "head_ring", tmp_path, 1.0) == (None, None)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_card_rows_and_edits():
    js = ROOT / "bsep_sim" / "web" / "cae" / "js" / "body_card.js"
    code = f"global.window = {{CAE: {{}}}}; const m = {{exports: null}}; new Function('module', 'window', require('fs').readFileSync({json.dumps(str(js))}, 'utf8'))(m, window);" \
        "const B = m.exports, on = B.bodyEdit(null, 'lugs.on', true); console.log(JSON.stringify([on, B.bodyEdit(on, 'lugs.bore', '12').lugs.bore, B.bodyEdit(on, 'lugs.on', false), B.bodyHtml(on).includes('value=\"8\"')]))"
    on, bore, off, shown = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert Body.model_validate(on).lugs.count == 2 and bore == 0.012 and off is None and shown
