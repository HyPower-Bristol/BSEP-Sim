# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Gas boundary layer drawn on the wall (bsep_sim/heat/layer.py, docs/models/heat-layer.md)."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim import cli
from bsep_sim.engine import analysis, io
from bsep_sim.heat import bartz, layer as L

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"


def config(pc=40e5):
    c = io.load(DEMO).model_copy(update=dict(losses=None, structures=None, transient=None, injector=None))
    c.cooling[0].n_stations = 40
    return c.model_copy(update=dict(operating=c.operating.model_copy(update=dict(pc=pc))))


@pytest.fixture(scope="module")
def demo():
    res = analysis.analyze(config())
    return res, L.along(res)


def test_growth_along_the_barrel_against_a_flat_plate(demo):
    """delta = 0.37 x Re_x^(-1/5) for constant speed, started where it has the size of the model at a tenth of the barrel."""
    res, d = demo
    x0, x1 = res.contour.segments[0][1], res.contour.segments[0][2]
    on = (d["x"] > x0 + 0.1 * (x1 - x0)) & (d["x"] < x1)
    x, dl = d["x"][on], d["delta"][on]
    re_m = d["re_theta"][on][0] / d["theta"][on][0]                                 # rho u / mu in the barrel
    start = (dl[0] / 0.37 * re_m ** 0.2) ** 1.25
    s = start + x - x[0]
    assert dl == pytest.approx(0.37 * s * (re_m * s) ** -0.2, rel=0.20)


def test_acceleration_from_the_area_alone(demo):
    res, d = demo
    k = int(np.argmax(np.where(d["x"] < 0, d["K"], 0)))
    x, g, p = d["x"][k], res.perf.gamma_chamber, res.perf
    T0, Rg = p.tc * res.config.operating.eta_cstar ** 2, 8314.462618 / p.mw_chamber

    def u(v):
        m = bartz.mach_from_area_ratio(float(res.contour.area_ratio(v)), g, supersonic=False)
        T = T0 / (1 + 0.5 * (g - 1) * m * m)
        return m * math.sqrt(g * Rg * T), T
    h = 2e-4
    du = (u(x + h)[0] - u(x - h)[0]) / (2 * h)
    from bsep_sim.thermochem import cea
    o = res.config.operating
    mu = cea.chamber_transport(o.pc, o.of, res.config.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop).mu * (u(x)[1] / T0) ** 0.6
    r = lambda v: float(res.contour.radius(v))          # noqa: E731
    G, slope = res.mdot / (math.pi * r(x) ** 2), (r(x + h) - r(x - h)) / (2 * h)
    byhand = mu / G * (du / u(x)[0] + 0.4 * slope / r(x)) / math.hypot(1.0, slope)                # SP-8124 equation 4, distance along the contour
    assert d["K"][k] == pytest.approx(byhand, rel=0.03) and d["K"][k] == pytest.approx(5.16e-6, rel=0.03)


def test_shape_of_the_layer_and_the_bands(demo):
    res, d = demo
    s = L.summary(d)
    assert s["delta_throat"] < 0.3 * s["delta_max"] and s["delta_exit"] > s["delta_throat"] and np.all(d["delta"] > 0) and np.all(d["delta"] < d["r"])
    assert np.all(np.diff(d["K_upstream"]) >= 0) and set(d["band"][d["x"] > 0]) == {3}
    assert set(d["band"][(d["x"] <= 0) & (d["K_upstream"] >= L.K_DATA[0])]) == {0, 1, 2} and set(d["band"][d["K_upstream"] < L.K_DATA[0]]) == {3}
    assert s["x_above"][0] < s["x_above"][1] < s["x_K_max"] < 0 and not s["not_cooled"] and d["cooled"].all() and "re_theta_min" not in s


def test_the_measured_ratios_are_those_of_the_held_comparison():
    import pandas as pd
    q = pd.read_csv(ROOT / "data/validation/laminarisation_jpl_TR32-415.csv")
    m = q.groupby(np.digitize(q.K_max, (L.K_LOW, L.K_HIGH))).meas_over_turb.median()
    assert list(m) == pytest.approx(L.MEASURED, abs=0.005) and (q.K_max.min(), q.K_max.max()) == pytest.approx(L.K_DATA, rel=0.01)


def test_a_wall_without_a_jacket_is_not_drawn():
    """The review case: with x_from at -30 mm the whole barrel took the wall temperature of the first cooled station, and the page did not say so."""
    c = config()
    c.cooling[0].x_from = -0.03
    d = L.along(analysis.analyze(c))
    s = L.summary(d)
    assert not d["cooled"][d["x"] < -0.035].any() and d["cooled"][d["x"] > -0.029].all() and len(s["not_cooled"]) == 1 and s["not_cooled"][0][1] == pytest.approx(-0.03, abs=0.004)
    assert s["delta_max"] == d["delta"][d["cooled"] & (d["x"] <= 0)].max()


def test_a_gap_between_two_circuits_is_not_drawn():
    """The review case: circuit 1 ends at -80 mm and circuit 2 starts at -40 mm. The gap was taken as the station spacing, and the layer was drawn across it."""
    c = config()
    one, two = c.cooling[0], c.cooling[0].model_copy(deep=True)
    one.x_to, two.x_from = -0.08, -0.04
    c = c.model_copy(update=dict(cooling=[one, two]))
    d = L.along(analysis.analyze(c))
    s, x = L.summary(d), d["x"]
    inside = (x > -0.08 + 1e-5) & (x < -0.04 - 1e-5)
    assert inside.sum() > 50 and not d["cooled"][inside].any() and d["cooled"][(x < -0.0801) | (x > -0.0399)].all()
    assert len(s["not_cooled"]) == 1 and s["not_cooled"][0] == pytest.approx((-0.08, -0.04), abs=1e-3)
    two.x_from = -0.08                                                                # circuits that meet leave no gap
    assert L.along(analysis.analyze(c))["cooled"].all()


def test_low_pressure_reaches_the_upper_band():
    d = L.along(analysis.analyze(config(10e5)))
    s = L.summary(d)
    assert s["K_max"] > L.K_HIGH and s["x_above"][1] is not None and 2 in d["band"]


def test_what_it_refuses(demo):
    res, _ = demo
    with pytest.raises(ValueError, match="cooling march"):
        L.along(analysis.analyze(config().model_copy(update=dict(cooling=None))))
    from types import SimpleNamespace
    with pytest.raises(ValueError, match="film"):
        L.along(SimpleNamespace(config=SimpleNamespace(film=object(), operating=res.config.operating), contour=res.contour, circuits=res.circuits))


def test_command_line_and_drawing(tmp_path, capsys):
    svg, table = tmp_path / "a.svg", tmp_path / "a.csv"
    assert cli.main(["layer", str(DEMO), "--svg", str(svg), "--csv", str(table)]) == 0
    t = capsys.readouterr().out
    assert "UNVALIDATED" in t and "thick at the throat" in t and "1.13" in t and "at least upstream" not in t
    s = svg.read_text(encoding="utf-8")
    assert "measured 1.13" in s and "measured 0.96" in s and "not compared" in s and "turbulent" not in s
    v = np.genfromtxt(table, encoding="utf-8", delimiter=",", names=True)
    assert len(v) > 500 and v["delta"][np.argmin(np.abs(v["x"]))] == pytest.approx(0.714e-3, rel=0.02)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_card():
    from bsep_sim.server import tier3

    class Ctx:
        def progress(self, *a):
            pass
    cfg = config()
    d = json.loads(json.dumps(tier3.TASKS["layer"](cfg, {}, Ctx())))

    def show(c, ans):
        job = dict(script="r16_layer.js", cfg=json.loads(c.model_dump_json()), tasks={} if ans is None else dict(layer=ans), ids=["layerBody", "layer-key", "layer-r", "layer-K"], steps=[{"card": "layer"}, {"stage": "cooling"}])
        p = subprocess.run([shutil.which("node"), str(ROOT / "tests/cae_cards.js")], input=json.dumps(job), capture_output=True, text=True, encoding="utf-8")
        assert p.returncode == 0, p.stderr[-500:]
        return json.loads(p.stdout)
    o = show(cfg, d)
    h = o["html"]["layerBody"]
    assert "0.71" in h and "1.13" in h and "0.79" in h and "UNVALIDATED" in h and 'id="layerBody"' in o["stage"]
    names = [s["n"] for s in o["charts"][0]["series"]]
    assert names == ["Wall", "Edge, K up to 3.3 millionths", "Edge, 3.3 to 5.0", "Edge, above 5.0", "Edge, not compared"] and len(o["charts"][1]["series"]) == 3
    assert "Needs a cooling circuit" in show(cfg.model_copy(update=dict(cooling=None)), None)["html"]["layerBody"]
    assert "went wrong" in show(cfg, dict(error="went wrong"))["html"]["layerBody"]
