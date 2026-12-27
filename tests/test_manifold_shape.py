# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shape of the jacket ring manifold (bsep_sim/feed/manifold.py, docs/models/manifold-shape.md)."""
import csv
import json
import math
import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.engine import io
from bsep_sim.feed import manifold as M
from bsep_sim.feed.spec import ManifoldShape
from bsep_sim.heat import manifold as mf

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs" / "demo_3kN_40bar.yaml"
C9 = M.Circuit(n=9, mdot=0.315, dp_ch=4e5, exponent=2.0, area=4.5e-6, rho=780.0, mu=2e-3, r_wall=0.025, K=1.5)
C24 = replace(C9, n=24, mdot=0.6, dp_ch=7e5, exponent=1.8)


@pytest.mark.parametrize("side,gamma", [(6.3e-3, 0.0), (6.3e-3, 1.0), (4.0e-3, 0.0), (4.0e-3, 1.0)])
def test_constant_ring_is_the_existing_model(side, gamma):
    r = 0.025 + side / 2

    def ring(a):
        return mf.Ring(area=a, dh=math.sqrt(a), radius=r, rho=780.0, mu=2e-3, n_ports=1, gamma=gamma, port_offset=0.3)
    old = mf.distribute(9, 0.315, ring(side ** 2), ring(1.0), lambda m: 4e5 * (m / 0.035) * abs(m / 0.035), 4.5e-6, 780.0, 0.5, 1.0)
    m, _ = M.flows(M.Shape(side, side, 1, 0.025, 0.3), C9, gamma)
    assert np.allclose(m, old.m, rtol=1e-8) and m.sum() == pytest.approx(0.315)


def test_outlet_ring_mirrors_the_existing_model():
    s, g = 5e-3, 0.5
    r = 0.025 + s / 2

    def ring(a):
        return mf.Ring(area=a, dh=math.sqrt(a), radius=r, rho=780.0, mu=2e-3, n_ports=2, gamma=g, port_offset=0.3)
    old = mf.distribute(9, 0.315, ring(1.0), ring(s ** 2), lambda m: 4e5 * (m / 0.035) * abs(m / 0.035), 4.5e-6, 780.0, 0.5, 1.0)
    m, _ = M.flows(M.Shape(s, s, 2, 0.025, 0.3), replace(C9, inlet=False), g)
    assert np.allclose(m, old.m, rtol=1e-6)


@pytest.mark.parametrize("ports", [1, 2, 3])
@pytest.mark.parametrize("gamma", [0.0, 1.0])
def test_spread_against_the_momentum_rise(ports, gamma):
    c = replace(C24, mu=1e-12)
    s = M.Shape(9e-3, 9e-3, ports, 0.03, M.port_offset(24, ports))
    assert M.spread(s, c, (gamma,)) == pytest.approx(M.hand_spread(s, c, gamma), rel=0.01)


def test_total_pressure_is_kept_with_full_carry_over_and_no_friction(monkeypatch):
    """gamma = 1 without friction: tee and taper both keep p + rho u^2 / 2, so the ring pressure is known at every channel for any shape."""
    monkeypatch.setattr(M.Ring, "_friction", lambda self, Q: np.zeros_like(Q))
    n = 720
    c = replace(C24, n=n)
    v = 0.6 / 2 / 780.0 / 81e-6
    x = (np.arange(n // 2) + 0.5) / (n / 2)                      # share of the way from the port to the far side
    span = []
    for end in (9e-3, 5e-3, 1.5e-3):
        s = M.Shape(9e-3, end, 1, 0.03, -math.pi / n)
        p = M.Ring(s, c).pressures(np.full(n, c.mdot / n), 1.0)[:n // 2]
        u = v * (1.0 - x) / (s.area(2 * math.pi * np.arange(n // 2) / n) / 81e-6)
        hand = -0.5 * 780.0 * u ** 2
        assert np.allclose(p - p[0], hand - hand[0], atol=0.004 * 780.0 * v * v)
        span.append(np.ptp(p[:n // 3]))
    assert span[2] < 0.15 * span[0]                              # near constant speed: the pressure is almost flat


def test_volume_of_a_constant_ring():
    s = M.Shape(6e-3, 6e-3, 2, 0.03)
    assert s.volume() == pytest.approx(36e-6 * 2 * math.pi * 0.033, rel=1e-12)
    t = replace(s, side_end=2e-3)
    assert t.side(0.0) == pytest.approx(6e-3) and t.side(math.pi / 2) == pytest.approx(2e-3) and t.side(math.pi) == pytest.approx(6e-3)
    assert t.volume() < s.volume()


def test_smallest_ring_meets_the_target_and_no_smaller_one_does():
    rows, best = M.size(C9, 0.03, 15e-3, 1.5e-3, ports=(1,))
    r = rows[0]
    assert best is r and M.spread(r["shape"], C9, (0.0, 1.0)) == pytest.approx(0.03, rel=2e-3)
    assert M.spread(r["constant"], C9, (0.0, 1.0)) == pytest.approx(0.03, rel=2e-3)
    assert r["shape"].volume() < 0.8 * r["constant"].volume()
    V = r["shape"].volume()
    for a in np.linspace(3e-3, 9e-3, 25):                        # brute force over both sides
        for b in np.linspace(1.5e-3, a, 9):
            s = replace(r["shape"], side_port=a, side_end=b)
            if s.volume() < 0.985 * V:
                assert max(M.first_order(s, C9, g) for g in (0.0, 1.0)) > 0.03


def test_no_ring_fits_and_bad_inputs():
    rows, best = M.size(C24, 0.02, 3e-3, 1.5e-3, ports=(1, 2))
    assert best is None and all(r["shape"] is None and r["constant"] is None and r["spread_at_max"] > 0.02 for r in rows)
    with pytest.raises(ValueError, match="far too small"):
        M.flows(M.Shape(1e-3, 1e-3, 1, 0.03, 0.1), C24, 0.0)
    for bad in (dict(side_min=0.02), dict(gammas=[2.0]), dict(side_end=1e-3), dict(side_port=3e-3, side_end=4e-3), dict(target=0)):
        with pytest.raises(ValueError):
            ManifoldShape(**bad)


def test_registered_and_linked():
    from bsep_sim.server import compute, tier3
    assert "manifold_shape" in tier3.TASKS and "manifold_shape" in tier3.DESCRIPTIONS
    cfg = io.load(DEMO)
    assert compute._march_key(cfg) == compute._march_key(type(cfg)(**{**cfg.model_dump(), "manifold_shape": dict(target=0.03)}))
    wm = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    doc = (ROOT / "docs/models/manifold-shape.md").read_text(encoding="utf-8")
    anchors = re.findall(r"models/manifold-shape/#([\w-]+)", wm)
    assert len(anchors) == 2 and all(f'id="{a}"' in doc for a in anchors)
    js = ROOT / "bsep_sim/web/cae/js/st_manifold.js"
    assert "'sec-manifold'" in js.read_text(encoding="utf-8") and "sec-manifold" in (ROOT / "bsep_sim/web/cae/js/st_feed.js").read_text(encoding="utf-8")
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(js)], check=True)


def test_cli_and_task_on_the_demo(tmp_path, capsys):
    from bsep_sim.cli import main
    from bsep_sim.server import tier3
    assert main(["manifold", str(DEMO), "--target", "3", "--ports-max", "1", "-o", str(tmp_path)]) == 0
    o = json.loads((tmp_path / "manifold.json").read_text(encoding="utf-8"))["result"]
    assert o["shape"]["spread"] == pytest.approx(0.03, rel=2e-3) and all(c["ratio"] == pytest.approx(1.0, abs=0.01) for c in o["checks"])
    with open(tmp_path / "ring_section.csv", encoding="utf-8") as f:
        side = [float(r["side_mm"]) for r in csv.DictReader(f)]
    assert max(side) == pytest.approx(o["shape"]["side_port"] * 1e3, abs=1e-3) and min(side) == pytest.approx(o["shape"]["side_end"] * 1e3, abs=1e-3)
    assert "UNVALIDATED" in capsys.readouterr().out

    class Ctx:
        def progress(self, *a): pass
    cfg = io.load(DEMO)
    s = o["shape"]
    cfg = type(cfg)(**{**cfg.model_dump(), "manifold_shape": dict(target=0.03, side_port=s["side_port"], side_end=s["side_end"], ports=1)})
    d = tier3.TASKS["manifold_shape"](cfg, {}, Ctx())
    assert d["shape"]["spread"] == pytest.approx(0.03, rel=2e-3) and d["options"] == []
    assert any("ring roughness" in f and f.startswith("NOT CHECKED") for f in d["flags"]) and not any("spread target" in f for f in d["flags"])
    assert not any("The bounds are 0 and 1" in f for f in d["flags"]) and d["verdict"] == "not checked"
    d = tier3.TASKS["manifold_shape"](type(cfg)(**{**cfg.model_dump(), "manifold_shape": dict(target=0.03, side_port=s["side_port"], gammas=[1.0])}), {}, Ctx())
    assert any(f.startswith("NOT CHECKED: the share of ring speed") for f in d["flags"])
    cfg = type(cfg)(**{**cfg.model_dump(), "manifold_shape": dict(side_port=s["side_port"], side_end=s["side_end"], roughness=1e-5)})
    d = tier3.TASKS["manifold_shape"](cfg, {}, Ctx())
    assert any("spread target" in f and "ring roughness" not in f for f in d["flags"]) and any("above the 2 % target" in f for f in d["flags"])


def test_gap_to_the_cfd_of_two_rings():
    from bsep_sim.feed import manifold as F
    d, gap = ROOT / "data/verification/manifold_ring", []
    for ring, cfd, model in (("square", 0.027, 0.014), ("demo", 0.020, 0.006)):
        flow = json.loads((d / f"cfd/{ring}_ring_medium_time.json").read_text(encoding="utf-8"))["flow_over_mean"]
        case = next(c for c in json.loads((d / f"{ring}_ring_prediction.json").read_text(encoding="utf-8"))["cases"] if c["gamma"] == 0)["flow"]
        a, b = max(flow) - min(flow), max(case) - min(case)
        assert a == pytest.approx(cfd, abs=5e-4) and b == pytest.approx(model, abs=5e-4)
        gap.append(a - b)
    assert max(gap) == pytest.approx(F.CFD_GAP, abs=5e-4) and min(gap) > 0.01


def test_a_target_the_cfd_gap_would_break_is_not_checked():
    from bsep_sim.feed import manifold as F
    from bsep_sim.feed.spec import ManifoldShape
    from bsep_sim.server.compute import analyse_cooled
    res = analyse_cooled(io.load(DEMO))[0]
    tight = F.design(res, ManifoldShape(target=0.02, ports_max=1))
    assert any(f.startswith("NOT CHECKED: the 2 % spread is met in this model only") for f in tight["flags"])
    s = tight["shape"]
    loose = F.design(res, ManifoldShape(target=0.04, side_port=s["side_port"], side_end=s["side_end"], ports=1))
    assert not any("met in this model only" in f or f.startswith("MANIFOLD") for f in loose["flags"])


def test_a_missed_pressure_limit_stays_in_sight():
    """The shares shown by the card are those of the stored 3-D runs, and the square ring reads FAILED."""
    folder = ROOT / "data/verification/manifold_ring/cfd"
    want = {}
    for ring, name in (("Square test ring", "square_ring_slip_medium_time"), ("Ring of the demo engine", "demo_ring_medium_time")):
        want[ring] = min(json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))["checks"]["port_total_over_1d"]["value"])
    got = {r["ring"]: r for r in M.PRESSURE_3D}
    assert set(got) == set(want) and all(r["over"] == pytest.approx(want[k], abs=5e-4) for k, r in got.items())
    assert {k: r["status"] for k, r in got.items()} == {"Square test ring": "FAILED", "Ring of the demo engine": "pass"} and all((r["over"] > r["limit"]) == (r["status"] == "FAILED") for r in got.values())
    js = (ROOT / "bsep_sim/web/cae/js/st_manifold.js").read_text(encoding="utf-8")
    assert "this.against(d.pressure_3d" in js and "'Failed'" in js
