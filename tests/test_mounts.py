import importlib.util
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.cad import body, mounts, params
from bsep_sim.cad.checks import overhang
from bsep_sim.engine.config import EngineConfig, Mount

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js" / "mounts.js"
KINDS = ("lugs", "struts", "plate", "gimbal", "trunnion")


@pytest.fixture(scope="module")
def demo():
    return params.build_params(EngineConfig.model_validate(yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))))


def spec(kind, **over):
    return Mount(type=kind, count=dict(struts=4, plate=6).get(kind, 2), **over).model_dump()


def closed_volume(V, F):
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    key = E[:, 0] * 10**8 + E[:, 1]
    assert len(np.unique(key)) == len(key) and np.isin(E[:, 1] * 10**8 + E[:, 0], key).all()
    t = V[F]
    return np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6


def test_a_bar_has_the_volume_of_its_polygon():
    V, F, N = mounts._rod((1, 2, 3), (1, 2, 13), 2.0, n=20)
    assert closed_volume(V, F) == pytest.approx(10 * 0.5 * 20 * 4 * math.sin(2 * math.pi / 20), rel=1e-9)
    assert np.allclose(np.linalg.norm(N, axis=2), 1)


@pytest.mark.parametrize("kind", KINDS)
def test_every_kind_draws_closed_solids(demo, kind):
    meshes, _ = mounts.preview(demo, spec(kind), h=1.0)
    assert meshes
    for name, V, F, _ in meshes:
        assert closed_volume(V, F) > 0, name
    assert (mounts.bracket(demo, spec(kind), 1.0) is not None) == (kind in ("plate", "gimbal"))


def joined(demo, s, *solids):
    """The solids of a mount as the part builder leaves them: in one piece, with the bores cut."""
    m3 = pytest.importorskip("manifold3d")
    solid = lambda V, F: m3.Manifold(m3.Mesh64(np.asarray(V, float), np.asarray(F, np.uint64)))
    m = m3.Manifold()
    for V, F in solids:
        m += solid(V, F)
    for hole in mounts.bores(demo, s):
        assert solid(*hole).volume() > 0
        m -= solid(*hole)
    m = m.to_mesh64()
    return np.asarray(m.vert_properties)[:, :3][np.asarray(m.tri_verts).astype(int)].astype("float32")


@pytest.mark.parametrize("kind", ("lugs", "gimbal", "trunnion", "struts"))
def test_every_mount_prints_without_support(demo, kind):
    """The bore roofs, the eyes, the pins of the trunnion and the lugs near the flange (GitHub #350). They were 17 to 285 mm2."""
    s = spec(kind)
    oh = overhang(joined(demo, s, *[(V, F) for _, V, F, _ in mounts.printed(demo, s, 0.3)[0]]), 45.0, z_from=demo["frame"]["zc0"] + 1)
    assert oh["significant_mm2"] == 0, oh["patches"]


def test_loads_are_the_hand_values(demo):
    """Hand calculation: thrust 3000 N shared by two lugs is 1500 N. At 5 deg the pivot carries 3000 cos 5 = 2988.6 N along the axis and 3000 sin 5 = 261.5 N
    across. A strut leaning at angle t carries F / (n cos t)."""
    assert dict(mounts.report(demo, spec("lugs"), 3000.0))["Thrust per lug, shared equally (assumed)"] == "1500 N"
    rows = dict(mounts.report(demo, spec("gimbal", swing=5), 3000.0))
    assert rows["Pivot load along the vehicle axis"].startswith("2989 N") and rows["Side force on the vehicle"].startswith("261 N")
    g = mounts.layout(demo, spec("struts"))
    lean = math.atan2(90.0 - g["eye"], g["uc"] - (-demo["flange"]["t"] - 50.0))
    assert dict(mounts.report(demo, spec("struts"), 3000.0))["Force along each strut, shared equally (assumed)"].startswith(f"{750 / math.cos(lean):.0f} N")


@pytest.mark.parametrize("kind", ("gimbal", "trunnion"))
def test_actuators_left_to_themselves_clear_the_flange_and_rings_at_full_swing(demo, kind):
    for swing in (0.0, 5.0, 15.0):
        s = spec(kind, swing=swing)
        assert mounts.clearance(demo, s, *mounts.obstacles(demo, False, {}))[0][0] >= mounts.CLEAR


def test_an_actuator_through_the_flange_or_a_fitting_is_reported(demo):
    s = spec("gimbal", anchor_radius=0.04, angle=45)
    assert "HITS" in dict(mounts.report(demo, s, 3000.0))["Actuators at full swing"]
    s = spec("gimbal", angle=0)      # actuator 1 runs straight over the fittings at angle 0
    text = dict(mounts.report(demo, s, 3000.0, fitting={"outlet": (60.0, 14.0)}))["Actuators at full swing"]
    assert "outlet" in text and "HITS" in text


def test_the_swing_envelope_grows_with_swing(demo):
    radius = lambda swing: float(dict(mounts.report(demo, spec("gimbal", swing=swing), 3000.0))["Room needed round the axis at the exit"].split()[1])
    assert radius(0) == pytest.approx(demo["wall"]["ro"][-1], abs=0.5) and radius(10) > radius(5) > radius(0)


def test_mount_parts_go_into_the_cad_parts(demo, tmp_path):
    P = dict(demo, mount=spec("lugs"))
    add, cut = body.cad_files(P, "assembly", tmp_path, 1.0)
    assert add.stat().st_size > 1000 and cut.stat().st_size > 1000      # the bores are cut
    assert body.cad_files(dict(demo, mount=spec("plate")), "assembly", tmp_path, 1.0) == (None, None)      # the plate is a separate part


def test_api(demo):
    from fastapi.testclient import TestClient

    from bsep_sim.server.app import create_app
    cfg = yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    cfg["mount"] = dict(type="gimbal")
    cfg["fittings"] = dict(inlet=dict(size="1/2"), outlet=dict(size="1/2"))
    with TestClient(create_app(workers=1, warm=False), base_url="http://127.0.0.1") as c:
        d = c.post("/api/body", json=dict(config=cfg)).json()
        assert {"mount-gimbal", "flange", "ref-bar1"} <= {m["name"] for m in d["meshes"]} and d["rows"]
        r = c.post("/api/body", json=dict(config=cfg, stl=True))
        assert r.status_code == 200 and len(r.content) > 1000
        cfg["mount"] = dict(type="lugs")
        assert c.post("/api/body", json=dict(config=cfg, stl=True)).status_code == 400
        assert importlib.util.find_spec("manifold3d") is None or {"inlet", "outlet"} == set(d["ports"]) and {"inlet-boss", "outlet-boss"} <= {m["name"] for m in d["meshes"]}
        d = c.post("/api/body", json=dict(config=dict(cfg, collector=dict(route="manifold")))).json()
        assert set(d["ports"]) == {"inlet"} and "outlet-boss" not in {m["name"] for m in d["meshes"]}


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_card_rows_and_edits():
    code = f"const M = require({json.dumps(str(JS))}); const g = M.mountEdit(null, 'type', 'gimbal'), s = M.mountEdit(g, 'type', 'struts');" \
        "console.log(JSON.stringify([g, s.count, M.mountEdit(g, 'swing', '40').swing, M.mountEdit(g, 'station', '30').station, M.mountEdit(g, 'bore', '12').bore," \
        "M.mountEdit(g, 'anchor_radius', '').anchor_radius, M.mountEdit(g, 'type', ''), M.mountEdit(g, 'bore', 'x').bore, M.TYPES.every(t => !t[0] || Boolean(M.mountHtml(M.mountEdit(null, 'type', t[0]))))]))"
    g, count, swing, station, bore, anchor, off, kept, drawn = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert Mount.model_validate(g).type == "gimbal" and count == 4 and swing == 15 and station == 0.3 and bore == 0.012 and anchor is None and off is None and kept == 0.008 and drawn
    assert Mount.model_validate(g).model_dump() == Mount(type="gimbal").model_dump()      # the page starts from the defaults of the config


def test_the_mount_is_on_the_full_render_body(demo):
    from bsep_sim.cad import hero
    bare, mounted = hero.layout(demo), hero.layout(dict(demo, mount=spec("lugs")))
    g = mounts.layout(demo, spec("lugs"))
    x = np.array([g["eye"] - 5.5, ]) / math.sqrt(2)      # beside the bore, in the eye of the lug at 45 degrees
    y = -x                                               # the body's y is the CAD parts' -y
    z = np.array([-g["uc"]])
    assert hero.distance(mounted, x, y, z)[0] < 0 < hero.distance(bare, x, y, z)[0]
    assert len(mounted["eyes"]) == 2


def test_lug_faces_are_closed(demo):
    faces = [(V, F) for n, V, F, _ in mounts.printed(demo, spec("lugs"), 0.3)[0] if n.startswith("mount-face")]
    assert len(faces) == 4
    for V, F in faces:
        assert closed_volume(V, F) > 0


@pytest.mark.parametrize("bore, lug_t", [(0.008, 0.012), (0.003, 0.016), (0.004, 0.02), (0.03, 0.003)])
def test_lug_faces_ring_the_pin_on_thick_lugs_and_small_bores(demo, bore, lug_t):
    s = spec("lugs", bore=bore, lug_t=lug_t)
    uc = mounts.layout(demo, s)["uc"] + demo["frame"]["zc0"]
    faces = [(V, F) for n, V, F, _ in mounts.printed(demo, s, 0.3)[0] if n.startswith("mount-face")]
    assert len(faces) == 4
    for V, F in faces:
        assert len(F) and closed_volume(V, F) > 0
        assert V[:, 2].min() < uc - bore * 500 - 0.3      # metal below the pin


def test_full_render_lugs_sit_where_the_pins_do(demo):
    from bsep_sim.cad import hero
    one = dict(spec("lugs"), angle=30.0, count=1)
    g = mounts.layout(demo, one)
    bare, mounted = hero.layout(demo), hero.layout(dict(demo, mount=one))
    r, c, s = g["eye"] + one["bore"] * 500 + 1.0, math.cos(math.radians(30.0)), math.sin(math.radians(30.0))
    x, y, z = np.array([r * c]), np.array([-r * s]), np.array([-g["uc"]])      # just outside the bore, at the CAD angle in the body's frame
    assert hero.distance(mounted, x, y, z)[0] < 0 < hero.distance(bare, x, y, z)[0]
    assert hero.distance(mounted, x, -y, z)[0] > 0
    eye = mounts.eyes(demo, one)[0][0]
    assert math.isclose(eye[0], g["eye"] * c) and math.isclose(eye[1], -g["eye"] * s)


def test_the_view_cut_open_has_the_rings_and_the_flange():
    """The bosses stand on the manifold rings: the view that shows the engine's own parts is sent them, and the flange once."""
    pytest.importorskip("manifold3d")
    from fastapi.testclient import TestClient

    from bsep_sim.server.app import create_app
    cfg = yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    with TestClient(create_app(workers=1, warm=False), base_url="http://127.0.0.1") as c:
        got = lambda **over: {m["name"]: m for m in c.post("/api/body", json=dict(config=dict(cfg, **over))).json()["meshes"]}
        plain = got()
        assert {"cut-flange", "cut-head-ring", "cut-exit-ring"} <= set(plain) and "flange" not in plain
        # the page fetches these at every change, so they stay coarse (144 bytes of base64 a triangle, positions and normals)
        assert sum(len(m["positions"]) + len(m["normals"]) for m in plain.values()) < 12e6
        scalloped = got(body=dict(scallop=0.004))
        assert "flange" in scalloped and "cut-flange" not in scalloped      # the scalloped one is the flange


def test_a_ring_is_a_hollow_ring(demo):
    pytest.importorskip("manifold3d")
    from bsep_sim.cad import outlet
    for ring in ("head_ring", "exit_ring"):
        V, F = outlet.ring_mesh(demo, ring)
        shell = np.asarray(demo["parts"][ring]["shell"])
        r, z = np.hypot(V[:, 0], V[:, 1]), V[:, 2] - demo["frame"]["zc0"]
        assert r.max() == pytest.approx(shell[:, 0].max(), abs=0.01) and z.min() == pytest.approx(shell[:, 1].min(), abs=0.01)
        volume = np.einsum("ij,ij->i", V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6
        full = lambda q: abs(np.sum((q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]) * (q[:, 0] + np.roll(q[:, 0], -1)))) * np.pi / 3
        assert volume == pytest.approx(full(shell) - full(np.asarray(demo["parts"][ring]["cavity"])), rel=0.01)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_pivot_drawing_says_trunnion_pins_are_turned():
    js = JS.with_name("vx_make.js")
    code = f"""const add = []; global.fmt = String;
        const C = {{ views: {{ add: (k, l) => add.push(...l) }}, mmT: String, model: {{ cfg: {{}}, xmin: 0 }} }}; global.CAE = C;
        require({json.dumps(str(js))});
        console.log(JSON.stringify(['trunnion', 'gimbal'].map(type => {{ C.model.cfg.mount = {{ type, angle: 0, pivot_d: 0.01, plate_t: 0.008 }};
            C.BODY = {{ state: () => null, meshes: () => ({{ sketch: {{ mount: {{ pivot: 100, wall: 30 }}, flange: {{ t: 12, R: 60 }} }} }}) }};
            const said = [], d = {{ W: 400, H: 300, at: () => [0, 0], note: () => 0, textPx: (x, y, t) => said.push(t) }};
            add.find(v => v.id === 'pivot').draw(d, C.model); return said.join(' '); }})));"""
    trunnion, gimbal = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert "turn them to size" in trunnion and gimbal == ""
