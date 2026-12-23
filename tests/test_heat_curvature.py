# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant curvature factor (Taylor after Ito) and the supercritical regime groups: hand numbers, the curved-channel data of
Meyer 1997, the transient against the march, and the demo engine with the options off and on."""
import csv
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.engine.config import EngineConfig
from bsep_sim.geometry.contour import Contour
from bsep_sim.heat import curvature as cv, regen, transient as tr

ROOT = Path(__file__).resolve().parents[1]


def test_factor_hand_numbers():
    # Re 1e6, Dh 4 mm, R 66 mm: X = 1e6 (2/66)^2 = 918.27, X^0.05 = exp(0.05 ln 918.27) = 1.4066
    re, dh, k = 1.0e6, 4e-3, 1.0 / 0.066
    assert cv.group(re, dh, k) == pytest.approx(918.27, rel=1e-4)
    assert cv.face_factor(re, dh, -k) == pytest.approx(1.4066, abs=2e-4)                    # concave liner face gains
    assert cv.face_factor(re, dh, k) == pytest.approx(1.0 / 1.4066, abs=2e-4)               # convex loses
    assert cv.friction_factor_ratio(re, dh, k) == cv.friction_factor_ratio(re, dh, -k) == pytest.approx(1.4066, abs=2e-4)
    assert cv.face_factor(re, dh, 0.0) == cv.face_factor(100.0, dh, k) == cv.friction_factor_ratio(100.0, dh, k) == 1.0


@pytest.mark.parametrize("angle", [0.0, 30.0, 65.0])
@pytest.mark.parametrize("x", [-0.012, 0.0, 0.01])
def test_path_curvature_against_a_path_in_space(angle, x):
    """k_n from the closed form against second differences of the channel's own 3-D path, projected on the wall normal."""
    R, r_t = 0.03, 0.012
    prof = lambda v: r_t + R - math.sqrt(R * R - v * v)                                     # noqa: E731  (throat arc)
    xs = np.linspace(-0.02, 0.02, 4001)
    con = Contour(x=xs, r=np.array([prof(v) for v in xs]), r_t=r_t, x_injector=-0.02, x_exit=0.02, segments=())
    b = math.radians(angle)
    k = cv.PathCurvature(con, lambda v: 0.0, lambda v: 0.0, lambda v: b)(x)
    ds, pts, th = 2e-5, [], 0.0
    v = x - 3 * ds
    for _ in range(3000):                                                                   # step along the path from before x
        slope = v / math.sqrt(R * R - v * v)
        pts.append((v, prof(v) * math.cos(th), prof(v) * math.sin(th), th))
        v += ds * math.cos(b) / math.hypot(1.0, slope) if angle < 89 else 0.0
        th += ds * math.sin(b) / prof(v)
        if v > x + 3 * ds:
            break
    p = np.array(pts)
    i = int(np.argmin(np.abs(p[:, 0] - x)))
    d2 = (p[i + 1, :3] - 2 * p[i, :3] + p[i - 1, :3]) / ds ** 2
    s, t = p[i, 0] / math.sqrt(R * R - p[i, 0] ** 2), p[i, 3]
    inward = np.array([s, -math.cos(t), -math.sin(t)]) / math.hypot(1.0, s)                 # wall normal toward the gas
    assert k == pytest.approx(float(d2 @ inward), rel=0.03, abs=0.3)


def test_against_meyer_curved_channels():
    """Meyer 1997 Fig 4a and 4b, nitrogen in 45 deg bends, aspect ratios 1 and 10. Taylor's stated scatter is 20 %. The data are
    not used by the model. The factor is for a developed bend: over-prediction at bend entry is the source's own finding."""
    rows = list(csv.DictReader(ln for ln in open(ROOT / "data/extracted/coolant/19970012643_fig4_curvature.csv", encoding="utf-8") if ln[0] != "#"))
    ratio = {}
    for r in rows:
        k = (2.0 if r["face"] == "convex" else -2.0) / float(r["two_Rc_over_dh"])
        pred = 0.5 * sum(cv.face_factor(float(r[c]), 1.0, k) for c in ("Re_min", "Re_max"))
        ratio.setdefault((r["face"], float(r["bend_fraction"]) > 0.4), []).append(pred / (0.5 * (float(r["ratio_low"]) + float(r["ratio_high"]))))
    assert len(rows) == 16
    dev = ratio["concave", True] + ratio["convex", True]
    assert len(dev) == 12 and all(0.8 < v < 1.2 for v in dev)
    assert max(abs(v - 1.0) for v in ratio["concave", True]) < 0.10                         # 0.94 to 1.08
    assert all(v < 1.0 for v in ratio["convex", True])                                      # the loss is over-stated: hot-wall side
    assert min(ratio["concave", False]) > 1.15                                              # entry: gain over-stated by about 20 %


def test_buoyancy_group_linear_density():
    # rho = 1000 - (T - 300): mean over 300-400 K is 950; Gr = g 1000 50 D^3 / mu^2
    st = lambda T, p: regen.SimpleState(T=T, p=p, rho=1300.0 - T, h=0.0, cp=1.0, mu=1e-3, k=1.0)      # noqa: E731
    assert cv.buoyancy_group(st, 300.0, 400.0, 6e6, 1e4, 2e-3) == pytest.approx(9.80665 * 1000 * 50 * 8e-9 / 1e-6 / 1e4 ** 2.7, rel=1e-9)
    assert cv.buoyancy_group(st, 300.0, 300.0, 6e6, 1e4, 2e-3) == 0.0


def test_critical_pressures():
    assert cv.critical_pressure("IPA") == pytest.approx(47.64e5, rel=2e-3)
    assert cv.critical_pressure("LOX") == pytest.approx(50.43e5, rel=1e-3)
    assert cv.critical_pressure("ETHANOL") > 60e5 and cv.critical_pressure("WATER") == pytest.approx(220.64e5, rel=1e-3)


def test_transient_steady_limit_matches_march_with_curvature():
    from test_transient import ConeContour, ConstCoolant, LinearGas
    con, cool, gas = ConeContour(), ConstCoolant(), LinearGas()
    base = dict(n=40, width=lambda x: 1.5e-3, height=lambda x: 1.5e-3, wall=lambda x: 0.8e-3, helix=lambda x: math.radians(40.0))
    ch = regen.Channels(**base, curvature=lambda x: 60.0)
    k = lambda T: 10.0 + 0.01 * T                                                           # noqa: E731
    m, T_in, p_in = 0.3, 300.0, 6e6
    args = (m, cool, p_in, T_in, gas, regen.h_dittus_boelter, k)
    st, st0 = (regen.march(con, c, *args, n_stations=25).arrays() for c in (ch, regen.Channels(**base)))
    psi = st["psi_floor"]
    assert np.all(psi < 0.95) and np.all(st0["psi_floor"] == 1.0) and st["T_wg"].max() > st0["T_wg"].max() + 5.0
    assert (st["p"][0] - st["p"][-1]) / (st0["p"][0] - st0["p"][-1]) == pytest.approx(1.0 / psi.mean(), rel=0.01)   # friction only
    c = tr.TransientCircuit(con, ch, lambda T, p: {**vars(cool.state_Tp(T, p)), "boil": False}, regen.h_dittus_boelter,
                            k, lambda T: 450.0, 8200.0, t_closeout=1e-3, n_stations=25, n_liner=8, re_turb=2300.0)
    inp = tr.Inputs(mdot=lambda t: m, p_out=lambda t: float(st["p"][-1]), T_in=lambda t: T_in, gas_q=lambda x, T, t: gas.q(x, T)[0])
    r = c.run(inp, (0, 20.0), c.initial(T_in), np.array([20.0]), rtol=1e-7, atol=1e-5)
    assert np.max(np.abs(r.T_wg[-1] - st["T_wg"])) < 3.0


def test_wall_cell_takes_the_floor_factor():
    pytest.importorskip("skfem")
    sys.path.insert(0, str(ROOT / "tools"))
    import verify_wall2d as w2

    class Gas:
        t0 = 2800.0

        def q(self, x, T):
            return (5000.0 * (self.t0 - T),)
    strip = lambda hc, psi: w2.solve_cell(Gas(), 0.0, lambda T: 15.0, 3e-3, 0.0, 0.8e-3, 1e-3, hc, 300.0, 0.0, psi=psi)[0]["T_wg_mean"]   # noqa: E731
    assert strip(2.0e4, 0.8) == pytest.approx(strip(1.6e4, 1.0), abs=1e-6)                  # floor-only cell: the factor scales h
    cell = lambda psi: w2.solve_cell(Gas(), 0.0, lambda T: 15.0, 1.4e-3, 1.4e-3, 0.8e-3, 1.4e-3, 2e4, 300.0, 1e-3, psi=psi)[0]["T_wg_mean"]   # noqa: E731
    assert cell(0.8) > cell(1.0) > cell(1.25)


def _demo(**cool):
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.pop("transient", None)
    d["cooling"][0].update(n_stations=60, **cool)
    return d


@pytest.fixture(scope="module")
def runs():
    from bsep_sim.engine.analysis import analyze
    off, on = _demo(), _demo(curvature="taylor")
    on["screens"] = {"supercritical_regime": True}
    return [analyze(EngineConfig.model_validate(d), ipa_table=True) for d in (off, on)]


def test_engine_off_by_default_and_on(runs):
    off, on = runs
    assert off.config.cooling[0].curvature == "none" and np.all(off.regen.arrays()["psi_floor"] == 1.0)
    assert not any(k.startswith(("c0_curv", "sc_")) for k in off.summary)
    s, st = on.summary, on.regen.arrays()
    near = np.abs(st["x"]) < 0.005
    assert np.all(st["psi_floor"][st["x"] < -0.05] <= 1.0) and st["psi_floor"][near].max() > 1.05       # helix on the barrel, throat arc
    assert s["c0_curv_h_factor_min"] < 1.0 < s["c0_curv_h_factor_max"] and s["c0_curv_f_factor_max"] > 1.1
    dp = [r.circuits[0]["p_in"] - r.circuits[0]["p_out"] for r in runs]
    assert 1.02 < dp[1] / dp[0] < 1.10
    assert 0 < s["sc_buoyancy_max"] < cv.BUOYANCY_LIMIT and s["sc_K_heating_max"] < s["sc_K_max"]
    txt = " | ".join(on.flags)
    assert "COOLANT CURVATURE FACTOR" in txt and "SUPERCRITICAL REGIME CHECK" in txt and "UNVALIDATED for this coolant" in txt


def test_regime_group_changes_no_result(runs):
    from bsep_sim.engine.analysis import analyze
    d = _demo()
    d["screens"] = {"supercritical_regime": True}
    r = analyze(EngineConfig.model_validate(d), ipa_table=True)
    for key in ("T_wg", "T_wc", "p", "h_c"):
        assert np.array_equal(r.regen.arrays()[key], runs[0].regen.arrays()[key])


def test_hand_calcs_line_up(runs):
    from bsep_sim.validation import handcalc as H
    rows = [c for c in H.engine_checks(runs[1]) if c.sim == "Cooling"]
    new = [c for c in rows if any(w in c.quantity for w in ("Curvature factor", "Buoyancy group", "acceleration parameter"))]
    assert len(new) == 4
    assert all(c.status == "lines up" for c in new), [(c.quantity, c.ratio) for c in new]
    assert next(c for c in rows if c.quantity.startswith("Jacket pressure drop")).status == "lines up"
    assert not any("curved" in s for s in getattr(runs[1], "handcalc_skipped", []))


def test_no_station_above_the_critical_pressure(runs):
    from types import SimpleNamespace
    c = dict(runs[1].circuits[0], cfg=SimpleNamespace(coolant="WATER"))
    res = SimpleNamespace(circuits=[c], contour=runs[1].contour, flags=[], summary={})
    cv.regime(res)
    assert res.supercritical == [] and not res.summary and "nothing to check" in res.flags[0]


def test_command_line_run(tmp_path):
    from bsep_sim import cli
    d = _demo(curvature="taylor", n_channels=24)
    d["cooling"][0]["n_stations"] = 20
    d["screens"] = {"supercritical_regime": True}
    d["structures"] = None
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["run", str(p), "-o", str(tmp_path / "run")]) == 0
    txt = "\n".join(f.read_text(encoding="utf-8", errors="ignore") for f in (tmp_path / "run").rglob("*") if f.suffix in (".json", ".md", ".yaml", ".txt"))
    assert "c0_curv_h_factor_min" in txt and "sc_buoyancy_max" in txt and "COOLANT CURVATURE FACTOR" in txt
