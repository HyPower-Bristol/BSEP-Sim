import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import trimesh
from fastapi.testclient import TestClient
from pydantic import ValidationError

from bsep_sim.cad import collector
from bsep_sim.cad.params import load_config
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import Collector, EngineConfig
from bsep_sim.server.app import create_app

ROOT = Path(__file__).parents[1]
AREA, N, R_IN = 200.0, 60, 40.0


def closed(V, F):
    return trimesh.Trimesh(V, F).is_watertight and trimesh.Trimesh(V, F).is_winding_consistent


def test_sizes_by_hand():
    s = collector.sizes(AREA, N)
    d = math.sqrt(4 * AREA / (math.pi * 4))      # four passages share the channel area
    assert s["passages"] == 4
    assert s["d"] == pytest.approx(d)
    assert s["side"] == pytest.approx(1.25 * d)
    assert s["side_end"] == pytest.approx(0.6 * 1.25 * d)
    assert s["blend"] == pytest.approx((1.25 * d - d) / 2)
    assert collector.sizes(AREA, N, side=2.0)["d"] == 2.0      # never wider than the ring
    with pytest.raises(ValueError):
        collector.sizes(0.0, N)


@pytest.mark.parametrize("passages", [1, 4, 6])
def test_fluid_volume_is_one_closed_body(passages):
    pytest.importorskip("manifold3d")
    V, F, s, volume = collector.fluid(R_IN, 5.0, AREA, N, passages=passages)
    assert closed(V, F)
    assert len(trimesh.Trimesh(V, F).split()) == 1
    assert trimesh.Trimesh(V, F).volume == pytest.approx(volume, rel=1e-6)
    assert V[:, 0].min() == pytest.approx(5.0 - collector.FLANGE_T)      # the passages reach through the flange
    assert V[:, 0].max() <= 5.0 + s["side"] + 1e-6
    assert np.hypot(V[:, 1], V[:, 2]).min() == pytest.approx(R_IN, abs=0.05)
    data = collector.stl(V, F)
    assert len(data) == 84 + 50 * len(F)


def test_line_is_closed_pipe():
    V, F = collector.line(10.0, 60.0, -40.0, 0.0, 3.0)
    assert V[:, 0].max() == pytest.approx(13.0, abs=0.05)
    assert V[:, 0].min() == pytest.approx(-43.0, abs=0.05)
    m = trimesh.Trimesh(V, F, process=False)
    assert m.area == pytest.approx(2 * math.pi * 3.0 * (2 * 7.5 * math.pi / 2 + (50 - 15) + 60), rel=0.01)


def test_config_and_no_result_change():
    cfg = load_config(ROOT / "configs" / "demo_3kN_40bar.yaml")[0]
    assert cfg.collector is None      # today's result by default
    on = EngineConfig.model_validate(cfg.model_dump(exclude_unset=True) | dict(collector=dict(route="manifold", side=0.006, passages=3)))
    assert analyze(on, run_regen=False).perf == analyze(cfg, run_regen=False).perf
    with pytest.raises(ValidationError):
        Collector(side=0.004, side_end=0.005)
    with pytest.raises(ValidationError):
        Collector(passages=9)


def test_endpoints():
    pytest.importorskip("manifold3d")
    c = TestClient(create_app(), base_url="http://127.0.0.1")
    q = dict(r_in=R_IN, x_head=0, area=AREA, n_channels=N)
    d = c.get("/api/collector", params=q).json()
    assert len(d["positions"]) == len(d["normals"]) and d["volume_mm3"] > 0 and d["sizes"]["passages"] == 4
    assert c.get("/api/collector", params=q | dict(stl=True)).content[:4] == b"BSEP"
    assert c.get("/api/collector", params=q | dict(passages=40)).status_code == 400
    assert c.get("/api/outlet-line", params=dict(x0=10, r0=60, x1=-40, r1=0, radius=3)).json()["positions"]
    assert c.get("/api/outlet-line", params=dict(x0=0, r0=1, x1=1, r1=0, radius=3)).status_code == 400


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_page_part():
    js = """const vm=require('vm'),fs=require('fs'),C={};vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),{CAE:C});
const k=C.collector, m=k.collectorEdit(null,'route','manifold'), s=k.collectorEdit(m,'side','6');
console.log(JSON.stringify([m,s,k.collectorEdit(s,'side','-1'),k.collectorEdit(m,'route','port'),k.collectorHtml(s,null),k.collectorHtml(null,null),
k.collectorEdit(s,'version','topology'),k.collectorEdit(s,'version','simple'),k.versionOf(s,null)]));"""
    out = subprocess.run(["node", "-e", js, str(ROOT / "bsep_sim/web/cae/js/collector.js")], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    m, s, bad, back, shown, plain, topo, simple, own = json.loads(out)
    assert topo == {"route": "manifold", "version": "topology"} and simple == m and own == "own"
    assert m == {"route": "manifold"} and s == {"route": "manifold", "side": 0.006} and bad == s and back is None
    assert 'value="6.00"' in shown and "NOT CHECKED" in shown
    assert "<input" not in plain


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_page_lengths_with_the_unit_switch():
    """KIND.Lmm of the app converts from metres: the card must show 6.00 for 0.006 m, and the edit must be given mm."""
    js = """const vm=require('vm'),fs=require('fs'),C={};
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),{CAE:C,KIND:{Lmm:{to:v=>v*1000,u:()=>'mm'}}});
console.log(C.collector.collectorHtml({route:'manifold',side:0.006},null));"""
    out = subprocess.run(["node", "-e", js, str(ROOT / "bsep_sim/web/cae/js/collector.js")], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert 'value="6.00"' in out
    assert "KIND.Lmm.from(+value) * 1000" in (ROOT / "bsep_sim/web/cae/js/fittings.js").read_text(encoding="utf-8")
