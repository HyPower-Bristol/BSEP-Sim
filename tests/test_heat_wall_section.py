# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""2-D conduction in the wall section (bsep_sim/heat/wall_section.py, docs/models/heat-wall-section.md)."""
import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from scipy.optimize import brentq

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import wall_section as ws
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
CELL = dict(h_c=20000.0, T_b=320.0, w=1.2e-3, p=3.0e-3, t=0.8e-3, h=1.4e-3)


def gas(T, h_g=6000.0, T0=2700.0):
    return h_g * (T0 - T)


@pytest.mark.parametrize("r,planar", [(0.0127, False), (0.0127, True), (0.004, False)])
def test_a_channel_as_wide_as_the_pitch_is_the_exact_ring(r, planar):
    """Channel over the whole pitch: hot-face area to cooled area as r to r + t, log resistance. The rib that is left is 1/3000 of the pitch."""
    c = dict(CELL, w=2.999e-3, h=1e-6)
    a = r / (r + c["t"]) if not planar else 1.0
    res = c["t"] / 20.0 if planar else (r + c["t"]) * math.log((r + c["t"]) / r) / 20.0
    T = brentq(lambda T: gas(T) * a * (res + 1 / c["h_c"]) - (T - c["T_b"]), 320, 2700)
    s = ws.solve(gas, lambda T: 20.0, c["h_c"], c["T_b"], c["w"], c["p"], c["t"], c["h"], 0.0, r, 1000.0, planar)
    assert s["T_mean"] == pytest.approx(T, rel=2e-3) and s["T_max"] - s["T_channel"] < 1.0
    assert abs(s["balance"]) < 1e-9


def _p2(gas_q, k, h_c, T_b, w, p, t, h, closeout, r, planar, n=16):
    """The same section drawn curved in space, with quadratic triangles of scikit-fem: another geometry, element, assembly and iteration."""
    from skfem import Basis, BilinearForm, ElementTriP2, FacetBasis, LinearForm, MeshQuad, MeshTri, asm, solve
    from skfem.helpers import dot, grad
    xs = np.unique(np.r_[np.linspace(0, w / 2, n + 1), np.linspace(w / 2, p / 2, n + 1)])
    ys = np.unique(np.r_[np.linspace(0, t, n + 1), np.linspace(t, t + h, 2 * n + 1)] if not closeout else
                   np.r_[np.linspace(0, t, n + 1), np.linspace(t, t + h, 2 * n + 1), np.linspace(t + h, t + h + closeout, n // 2 + 1)])
    m = MeshQuad.init_tensor(xs, ys)
    c = m.p[:, m.t].mean(1)
    m = m.remove_elements(np.nonzero((c[0] < w / 2) & (c[1] > t) & (c[1] < t + h))[0]).to_meshtri()
    e = 1e-10
    hot = m.facets_satisfying(lambda X: X[1] < e, True)
    cool = m.facets_satisfying(lambda X: ((abs(X[1] - t) < e) & (X[0] < w / 2 + e)) | ((abs(X[0] - w / 2) < e) & (X[1] > t - e) & (X[1] < t + h + e))
                               | (bool(closeout) & (abs(X[1] - t - h) < e) & (X[0] < w / 2 + e)), True)
    X, Y = m.p
    if not planar:
        rho, a1 = r + Y, p / 2 / (r + t)                                     # curved in space: radius and angle, channel walls parallel
        a0 = np.arcsin(np.minimum(math.sin(w / 2 / (r + t)) * (r + t) / rho, 1.0))
        ang = np.where(Y <= t + 1e-12, X / (r + t), np.where(X <= w / 2 + 1e-12, a0 * X / (w / 2), a0 + (X - w / 2) * (a1 - a0) / (p / 2 - w / 2)))
        X, Y = rho * np.sin(ang), rho * np.cos(ang)
    m = MeshTri(np.vstack([X, Y]), m.t)
    b, fh, fc = Basis(m, ElementTriP2()), FacetBasis(m, ElementTriP2(), facets=hot), FacetBasis(m, ElementTriP2(), facets=cool)
    A = BilinearForm(lambda u, v, z: z["k"] * dot(grad(u), grad(v)))
    R = BilinearForm(lambda u, v, z: z["hh"] * u * v)
    F = LinearForm(lambda v, z: z["g"] * v)
    T = np.full(b.N, T_b + 400.0)
    for _ in range(40):
        kq = np.vectorize(k)(np.asarray(b.interpolate(T)))
        Th = np.asarray(fh.interpolate(T))
        q = np.vectorize(gas_q)(Th)
        dq = np.vectorize(gas_q)(Th + 1.0) - q
        Tn = solve(asm(A, b, k=kq) + asm(R, fh, hh=-dq) + asm(R, fc, hh=h_c), asm(F, fh, g=q - dq * Th) + asm(F, fc, g=h_c * T_b + 0 * np.asarray(fc.interpolate(T))))
        d, T = abs(Tn - T).max(), Tn
        if d < 1e-5:
            break
    return float(T[b.get_dofs(hot).all()].max())


@pytest.mark.parametrize("planar,closeout", [(False, 1.5e-3), (False, 0.0), (True, 1.5e-3)])
@pytest.mark.parametrize("w,p,h_c", [(1.2e-3, 3.0e-3, 20000.0), (1.0e-3, 6.0e-3, 15000.0), (1.0e-3, 2.5e-3, 49000.0)])
@pytest.mark.parametrize("r", [0.0127, 0.03])
def test_against_an_independent_finite_element_solution(planar, closeout, w, p, h_c, r):
    def k(T):
        return 11.0 + 0.016 * (T - 300.0)
    a = (gas, k, h_c, 320.0, w, p, 0.8e-3, 1.4e-3, closeout, r)
    assert ws.solve(*a, 1100.0, planar)["T_max"] == pytest.approx(_p2(*a, planar), abs=1.0)


def test_mesh_and_inputs():
    a = (gas, lambda T: 20.0, 20000.0, 320.0, 1.2e-3, 3.0e-3, 0.8e-3, 1.4e-3, 1.5e-3, 0.0127, 1100.0)
    assert ws.solve(*a)["T_max"] == pytest.approx(ws.solve(*a, nx=30, nl=30, nr=50, nc=15)["T_max"], abs=0.5)
    with pytest.raises(ValueError):
        ws.mesh(3e-3, 3e-3, 1e-3, 1e-3, 0.0, 0.01)


def _run(**k):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(transient=None, losses=None, injector=None, screens=k.pop("screens", None))
    d["cooling"][0].update(k)
    return analysis.analyze(EngineConfig.model_validate(d))


@pytest.fixture(scope="module")
def runs():
    return _run(), _run(screens=dict(wall_section=True))


def test_off_by_default_and_changes_nothing_else(runs):
    off, on = runs
    assert not any(k.startswith("wall2d_") for k in off.summary)
    assert {k: repr(v) for k, v in on.summary.items() if not k.startswith("wall2d_")} == {k: repr(v) for k, v in off.summary.items()}
    assert [f for f in on.flags if not f.startswith("WALL SECTION")] == off.flags
    assert any(f.startswith("HOT WALL:") for f in off.flags) and ws.ONE_D_FLAG not in off.flags          # judged against the limit of its liner either way
    no_limit = analysis.analyze(off.config.model_copy(update=dict(structures=None)), judge_wall=False)
    assert ws.ONE_D_FLAG in no_limit.flags and not any(k.startswith("wall_judged") for k in no_limit.summary)


def test_where_the_gap_of_the_flat_section_comes_from(runs):
    """Demo engine at the hottest point: the flat section reads 47 K above the march. 19 K of that is the hot face of the flat section, (r + t)/r = 6.3 % wider
    than the chamber wall. 28 K is conduction that the 1-D wall leaves out. By hand, the same flat hot face in the 1-D wall adds 19 K."""
    r = runs[1]
    c = r.circuits[0]
    a = c["legs"][0].arrays()
    o = np.argsort(a["x"])
    st = {k: a[k][o] for k in ("x", "T_wg", "h_c", "T_b")}
    x = float(st["x"][int(np.argmax(st["T_wg"]))])
    march = float(st["T_wg"].max())
    flat, ring = (ws.station(r, c, x, st, 1.5e-3, planar)["T_max"] - march for planar in (True, False))
    assert flat == pytest.approx(47.2, abs=1.0) and ring == pytest.approx(27.8, abs=1.0)
    w, h, t, _, b, _, _ = c["channels"].section(x, float(r.contour.radius(x)))
    at = {k: float(np.interp(x, st["x"], st[k])) for k in ("h_c", "T_b")}
    ro, k = float(r.contour.radius(x)) + t, r.liner.conductivity

    def one_d(is_flat):
        width, geo = (w + b, t) if is_flat else ((w + b) * (ro - t) / ro, ro * math.log(ro / (ro - t)))

        def left(T):
            Q, Tc = r.gas.q(x, T)[0] * width, T
            for _ in range(20):
                Tc = T - Q * geo / (w + b) / k(0.5 * (T + Tc))
            if Tc <= at["T_b"]:
                return Q
            m = math.sqrt(2 * at["h_c"] / (k(Tc) * b)) * h
            return Q - at["h_c"] * (Tc - at["T_b"]) * (w + 2 * h * math.tanh(m) / m)
        return brentq(left, at["T_b"], r.gas.t_drive(x) - 1.0)
    assert one_d(False) == pytest.approx(march, abs=0.5)
    assert one_d(True) - one_d(False) == pytest.approx(flat - ring, abs=2.0)
    assert r.summary["wall2d_over_march_at_hottest"] == pytest.approx(ring, abs=0.3)
    assert r.summary["wall2d_over_march_max"] == pytest.approx(149, abs=3) and r.summary["wall2d_over_march_max_x_mm"] < -190        # under the wide ribs of the chamber


def test_the_server_puts_it_beside_the_limit():
    from bsep_sim.server import compute
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d["screens"] = dict(wall_section=True)
    d["cooling"][0]["n_stations"] = 40
    d["limits"]["T_wg_max"].update(max=1170.0)
    t2 = compute.tier2(EngineConfig.model_validate(d), dict(hand_checks=False))
    rows = {r["name"]: r for r in t2["limits"]}
    assert rows["wall2d_T_wg_max"]["max"] == rows["T_wg_max"]["max"] == 1170.0 and rows["wall2d_T_wg_max"]["value"] > rows["T_wg_max"]["run"]
    assert not rows["wall2d_T_wg_max"]["ok"] and not rows["T_wg_max"]["ok"]
    d.update(transient=None, losses=None)
    r = analysis.analyze(EngineConfig.model_validate(d))                               # the same number as the command line, closeout included
    assert t2["summary"]["wall2d_T_wg_max"] == pytest.approx(r.summary["wall2d_T_wg_max"], abs=0.5)


def _cell(r, *a, **k):
    from bsep_sim.server import prep
    return prep._tools()[0].solve_cell(*a, r, **k)


@pytest.mark.parametrize("r,t", [(0.0127, 0.8e-3), (0.004, 1.0e-3)])
def test_the_apps_cell_is_the_exact_cylinder_without_channels(r, t):
    """Tube wall cooled all round: q = (T0 - Tb) / (1/h_g + r/(r + t) ((r + t) ln((r + t)/r)/k + 1/h_c)) at the hot face."""
    class G:
        t0 = 2700.0

        def q(self, x, T):
            return gas(T), None
    fe, _, _ = _cell(r, G(), 0.0, lambda T: 20.0, 2e-3, 0.0, t, 1e-3, 2e4, 320.0, 0.0)
    ro = r + t
    q = (2700.0 - 320.0) / (1 / 6000.0 + r / ro * (ro * math.log(ro / r) / 20.0 + 1 / 2e4))
    assert fe["T_wg_max"] == pytest.approx(2700.0 - q / 6000.0, abs=0.02) and fe["q_mean"] == pytest.approx(q, rel=1e-4)


@pytest.mark.parametrize("w,p,h_c,closeout", [(1.2e-3, 3.0e-3, 20000.0, 1.5e-3), (1.0e-3, 6.0e-3, 15000.0, 1.0e-3), (1.0e-3, 2.5e-3, 49000.0, 0.0)])
def test_the_apps_cell_against_the_curved_solution(w, p, h_c, closeout):
    class G:
        t0 = 2700.0

        def q(self, x, T):
            return gas(T), None
    k = lambda T: 11.0 + 0.016 * (T - 300.0)          # noqa: E731
    fe, T, m = _cell(0.0127, G(), 0.0, k, w, p - w, 0.8e-3, 1.4e-3, h_c, 320.0, closeout)
    assert fe["T_wg_max"] == pytest.approx(_p2(gas, k, h_c, 320.0, w, p, 0.8e-3, 1.4e-3, closeout, 0.0127, False), abs=0.5)
    assert m.p[0].max() == pytest.approx(p / 2) and len(T) == m.p.shape[1]               # drawn unrolled: x is the arc at the channel floor


# flat cell before (channels 1.00 mm wide on the 1 and 2 kN engines), ring cell now (1.05 mm), at the march's hottest point
CELLS = {"demo_3kN_40bar": (1210.8, 1191.4), "example_1kN_50bar": (1829.5, 1791.3), "example_2kN_30bar_lox_methane": (1418.5, 1396.3), "example_2kN_30bar_lox_rp1": (1662.4, 1646.0),
         "example_2kN_30bar_n2o_ethanol": (None, 1058.1), "example_2kN_30bar_n2o_ipa": (None, 971.3)}      # these two were changed after the flat cell was dropped


@pytest.mark.parametrize("psi", [0.8, 1.25])
def test_the_curvature_factor_reaches_the_section(psi):
    """The factor of heat.curvature acts on the channel floor and its reciprocal on the closeout, in this section as in the app's cell."""
    class G:
        t0 = 2700.0

        def q(self, x, T):
            return gas(T), None
    w, p, t, h, r, h_c, clo = 1.2e-3, 3.0e-3, 0.8e-3, 1.4e-3, 0.0127, 20000.0, 1.5e-3
    k = lambda T: 11.0 + 0.012 * (T - 273.0)          # noqa: E731
    here = lambda f: ws.solve(gas, k, h_c, 320.0, w, p, t, h, clo, r, 1100.0, psi=f)["T_max"]          # noqa: E731
    fe = _cell(r, G(), 0.0, k, w, p - w, t, h, h_c, 320.0, clo, psi=psi)[0]
    assert here(psi) == pytest.approx(fe["T_wg_max"], abs=1.0) and abs(here(psi) - here(1.0)) > 5.0


@pytest.mark.slow
def test_public_designs_and_the_stated_shortfall_of_the_1d_wall():
    from bsep_sim.engine import io
    from bsep_sim.server import tier3
    gap = {}

    class Ctx:
        def progress(self, *a):
            pass
    for name, (_, ring) in CELLS.items():
        c = io.load(design_path(name))
        s = tier3.TASKS["wall2d"](c, {}, Ctx())["stations"][0]
        assert s["fe"]["T_wg_max"] == pytest.approx(ring, abs=1.5), name
        gap[name] = s["fe"]["T_wg_max"] - s["march"]["T_wg"]
    assert max(gap.values()) == gap["example_2kN_30bar_lox_methane"] == pytest.approx(74.0, abs=1.5) and ws.ONE_D_LOW >= 74.0      # 80 with channels 1.00 mm wide, kept as the safe side
    assert min(gap.values()) == gap["example_2kN_30bar_lox_rp1"] == pytest.approx(-ws.ONE_D_HIGH, abs=1.5)
    assert gap["demo_3kN_40bar"] == pytest.approx(ws.ONE_D_LOW_DEMO, abs=1.5)


def test_channels_the_section_does_not_represent_read_not_checked():
    r = _run(screens=dict(wall_section=True), n_stations=40, corner_fillet=1e-4)
    assert any(f.startswith("WALL SECTION: NOT CHECKED") for f in r.flags) and not any(k.startswith("wall2d_") for k in r.summary)
