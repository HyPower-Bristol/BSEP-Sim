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
SPEC = Body(ribs={}, scallop=0.006).model_dump()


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
    assert names == ["rib1", "rib2", "rib3", "rib4", "flange"]
    lo, hi = body.limits(demo)
    for name, V, F, N in meshes:
        assert closed_volume(V, F) > 0, name
        assert np.allclose(np.linalg.norm(N, axis=2), 1)
        if name != "flange":
            u = V[:, 2] - demo["frame"]["zc0"]
            assert u.min() >= lo - 1.5 and u.max() <= hi + 1.5, name
    f = demo["flange"]
    R, ring = f["R"], f["pcd"] - f["bolt_d"] / 2 - 1.5      # the radius the bolt circle was set round. The outlet's boss has its own keep-out
    assert R - body.scallop_depth(demo, dict(SPEC, scallop=0.015)) >= ring + 1.5 - 1e-9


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
        "const B = m.exports, on = B.bodyEdit(null, 'ribs.on', true); console.log(JSON.stringify([on, B.bodyEdit(on, 'ribs.height', '12').ribs.height, B.bodyEdit(on, 'ribs.on', false), B.bodyHtml(on).includes('value=\"4\"')]))"
    on, bore, off, shown = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert Body.model_validate(on).ribs.count == 4 and bore == 0.012 and off is None and shown
    code = code.split("const B = m.exports")[0] + "const B = m.exports, e = B.bodyEdit; let b = e(null, 'flange_t', '50'); b = e(b, 'bolts', '7.6'); b = e(b, 'ring_ribs', '0');" \
        "const kept = e(e(e(b, 'ribs.on', true), 'fillet', 'x'), 'ribs.on', false), some = e(e(b, 'flange_t', ''), 'bolts', ' ');" \
        "console.log(JSON.stringify([b, kept, some, e(some, 'ring_ribs', ''), B.bodyHtml(null).includes('data-body=\\\"flange_t\\\" value=\\\"\\\"')]))"
    b, kept, some, none, blank = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert (b["flange_t"], b["bolts"], b["ring_ribs"]) == (0.03, 8, 0) and kept == b and Body.model_validate(b).bolts == 8
    assert some["ring_ribs"] == 0 and "flange_t" not in some and "bolts" not in some and none is None and blank


def test_corner_normals_of_a_round_bar_by_hand():
    """The side points straight out and the ends straight up or down, however the triangles meet at the edge between them."""
    from bsep_sim.cad.body import corner_normals
    n = 64
    a, k = 2 * np.pi * np.arange(n) / n, np.arange(n)
    ring, j = np.c_[10 * np.cos(a), 10 * np.sin(a)], (k + 1) % n
    V = np.r_[np.c_[ring, np.zeros(n)], np.c_[ring, np.full(n, 30.0)], [[0, 0, 0], [0, 0, 30.0]]]
    F = np.r_[np.c_[k, j, j + n], np.c_[k, j + n, k + n], np.c_[j, k, np.full(n, 2 * n)], np.c_[k + n, j + n, np.full(n, 2 * n + 1)]]
    N, P = corner_normals(V, F), V[F]
    side = np.arange(len(F)) < 2 * n
    assert np.allclose(N[side][..., :2], P[side][..., :2] / 10, atol=1e-6) and np.allclose(N[side][..., 2], 0, atol=1e-6)
    assert np.allclose(N[~side][..., 2], np.where(P[~side][..., 2] > 15, 1, -1), atol=1e-6)
