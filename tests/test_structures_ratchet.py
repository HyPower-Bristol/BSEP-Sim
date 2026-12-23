# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Nonlinear kinematic hardening in the wall cell (bsep_sim/structures/cyclic.py, ratchet.py, docs/models/structures-ratcheting.md)."""
import math

import numpy as np
import pytest

from bsep_sim.structures import cyclic as cy, ratchet as R

KSI = R.KSI
MAT = dict(T=[900.0], k=[500e6], a=[200e6], c=[350.0])


def mat(**k):
    return cy.Material(hardening="chab", E=170e9, nu=0.33, eth=lambda T: 0.0 * T, chaboche={**MAT, **k})


def test_constants_give_the_tensile_strengths_printed_in_the_report():
    """Table 4, column n: saturation stress 130.18 and 146.23 ksi at 1.1e-6 and 1.3e-5 per second, from Y + R0 + K rate^(1/n) with recovery. The exponent of Eq 37 is a sum
    of terms up to 540 printed to four digits, which leaves up to 0.3 in it and 10 ksi in R0. The match is closer than that."""
    for rate, s in ((1.1e-6, 130.18), (1.3e-5, 146.23)):
        got = (R.saturated_back_stress(rate) + R.first_limit(rate) + R.K_VISC * rate ** (1 / R.N_VISC)) / KSI
        assert got == pytest.approx(s, abs=3.0), got
    assert 0.9 < R.saturated_back_stress(1e-3) / R.A < 1.0                                       # at the rate of a fire the recovery takes less than a tenth


def test_uniaxial_drift_against_the_closed_form():
    k, a, c = 500e6, 200e6, 350.0
    p = R.uniaxial_run([640e6, -520e6] * 40, k, a, c)
    assert p[-1] - p[-3] == pytest.approx(R.uniaxial_drift(640e6, -520e6, k, a, c), rel=1e-9) and p[-1] > p[-3]
    assert R.uniaxial_drift(600e6, -600e6, k, a, c) == pytest.approx(0.0, abs=1e-15) and R.uniaxial_drift(600e6, -300e6, k, a, c) == 0.0
    assert R.uniaxial_drift(520e6, -640e6, k, a, c) == pytest.approx(-R.uniaxial_drift(640e6, -520e6, k, a, c))
    assert R.uniaxial_drift(710e6, 0.0, k, a, c) == math.inf
    with pytest.raises(ValueError, match="saturated"):
        R.uniaxial_run([710e6], k, a, c)


def drive(m, path, steps=60):
    """Uniaxial stress control of one material point: strains solved so that sigma = (s, 0, 0, 0). -> plastic strain in x after each stress."""
    e, ep, bk, T, s0, out = np.zeros((1, 4)), np.zeros((1, 4)), np.zeros((1, 4)), np.array([900.0]), 0.0, []
    for s in path:
        for v in np.linspace(s0, s, steps + 1)[1:]:
            for _ in range(30):
                sig, D, e1, b1, _ = cy.return_map(e, T, ep, bk, m)
                r = sig[0] - np.array([v, 0, 0, 0])
                if np.abs(r).max() < 1.0:
                    break
                e = e - np.linalg.solve(D[0], r)[None]
            else:
                raise AssertionError("no convergence")
            ep, bk = e1, b1
        s0 = s
        out.append(float(ep[0, 0]))
    return np.array(out)


def test_the_return_map_ratchets_as_the_closed_form():
    m, path = mat(), [640e6, -520e6] * 5
    a, f, b = drive(m, path, 100), drive(m, path, 400), R.uniaxial_run(path, 500e6, 200e6, 350.0)
    assert f == pytest.approx(b, rel=0.03)
    assert 0.15 < abs(f[-1] - b[-1]) / abs(a[-1] - b[-1]) < 0.35                               # a quarter of the step, a quarter of the error
    assert (4 * f - a) / 3 == pytest.approx(b, rel=0.004)                                       # carried on to a step of zero


def test_tangent_against_finite_differences():
    rng, m = np.random.default_rng(0), mat()
    n = 40
    eps, ep, bk = rng.normal(0, 6e-3, (n, 4)), np.zeros((n, 4)), rng.normal(0, 4e7, (n, 4))
    bk[:, :3] -= bk[:, :3].mean(1)[:, None]
    T = np.full(n, 900.0)
    _, D, _, _, dp = cy.return_map(eps, T, ep, bk, m)
    assert (dp > 0).sum() > 30
    for j in range(4):
        d = np.zeros((n, 4))
        d[:, j] = 1e-8
        num = (cy.return_map(eps + d, T, ep, bk, m)[0] - cy.return_map(eps - d, T, ep, bk, m)[0]) / 2e-8
        assert np.abs(num - D[:, :, j]).max() < 2e-4 * 170e9


def test_limits_of_the_law():
    """Yield surface met, back stress never beyond a, and c -> 0 at fixed c a gives the linear law."""
    m, T = mat(), np.array([900.0])
    e = np.array([[0.05, -0.02, -0.02, 0.01]])
    sig, _, ep, bk, dp = cy.return_map(e, T, np.zeros((1, 4)), np.zeros((1, 4)), m)
    s = sig[0].copy()
    s[:3] -= s[:3].mean()
    assert math.sqrt(1.5) * cy._norm((s - bk[0])[None])[0] == pytest.approx(500e6, rel=1e-9) and math.sqrt(1.5) * cy._norm(bk)[0] < 200e6
    lin = cy.Material(hardening="kin", E=170e9, nu=0.33, eth=lambda T: 0.0 * T, sy=500e6, H=5e9)
    af = mat(a=[5e9 / 1e-6], c=[1e-6])
    x, y = cy.return_map(e, T, np.zeros((1, 4)), np.zeros((1, 4)), lin), cy.return_map(e, T, np.zeros((1, 4)), np.zeros((1, 4)), af)
    assert x[0] == pytest.approx(y[0], rel=1e-6) and x[1] == pytest.approx(y[1], rel=1e-5, abs=1e4) and x[4] == pytest.approx(y[4], rel=1e-6)


def test_input_checks_and_the_span_of_the_constants():
    for bad in (dict(hardening="chab"), dict(hardening="kin", chaboche=MAT), dict(hardening="chab", chaboche=dict(MAT, c=[0.0])), dict(hardening="chab", chaboche=dict(MAT, T=[900.0, 800.0]))):
        with pytest.raises(ValueError):
            cy.Material(**bad)
    m = cy.Material(hardening="chab", chaboche=R.in718())
    assert m.covers(910.0, 930.0) and not m.covers(293.0, 1160.0) and not cy.Material().covers(900.0, 930.0)
    assert R.in718(1e-3)["k"][0] / KSI == pytest.approx(50 + 155 * 1e-3 ** (1 / 5.1))


@pytest.mark.parametrize("X,Y,ratchets", [(0.3, 1.2, False), (0.3, 3.0, None), (0.6, 2.4, True)])
def test_plate_with_a_thermal_cycle(X, Y, ratchets):
    """Hardening lowers the ratchet of the perfectly plastic plate and does not stop it at once, as linear hardening does."""
    epp, af = cy.bree_run(X, Y, ncyc=8, ny=16), cy.bree_run(X, Y, ncyc=8, ny=16, chaboche=(60e6, 350.0))
    assert af["cls"] != "fail"
    if ratchets is False:
        assert epp["cls"] == "S" and af["ratchet"] < 1e-3
    elif ratchets:
        assert epp["cls"] == "R" and 0.0 < af["ratchet"] < epp["ratchet"]


@pytest.mark.slow
def test_a_blank_fire_length_is_shown_for_five_seconds():
    from bsep_sim.engine import analysis, io
    c = io.load("configs/demo_3kN_40bar.yaml").model_copy(update=dict(losses=None, transient=None))
    c.cooling[0].n_stations = 40
    assert c.structures.burn_time is None
    res = analysis.analyze(c)
    o = R.assess(res, 2)
    assert o["status"] == "NOT CHECKED" and "Shown for 5 s" in o["why"]
    assert "Shown for" not in R.assess(res, 2, burn=5.0)["why"]


@pytest.mark.slow
def test_wall_of_the_demo_engine(tmp_path, capsys):
    import json

    from bsep_sim import cli
    from bsep_sim.engine import io
    from bsep_sim.server import st_tasks

    class Ctx:
        def progress(self, *a):
            pass
    c = io.load("configs/demo_3kN_40bar.yaml")
    c.cooling[0].n_stations = 40
    o = json.loads(json.dumps(st_tasks.ratchet(c, dict(fires=2), Ctx())))
    assert o["status"] == "NOT CHECKED" and "922 K" in o["why"] and set(o["laws"]) == {"kin", "epp", "chab"} and all(r["ok"] for r in o["laws"].values())
    assert o["laws"]["chab"]["covered"] is False and 0.2 < o["laws"]["chab"]["per_fire"][0]["range"] / o["laws"]["kin"]["per_fire"][0]["range"] < 1.5
    assert abs(o["laws"]["kin"]["T_peak"] - o["T_wg"]) < 120                                     # the section with its own fins against the march
    with pytest.raises(ValueError, match="fires"):
        st_tasks.ratchet(c, dict(fires=1), Ctx())
    assert cli.main(["ratchet", "configs/demo_3kN_40bar.yaml", "--fires", "2", "--burn", "1"]) == 0
    t = capsys.readouterr().out
    assert "nonlinear kinematic" in t and "NOT CHECKED" in t and "UNVALIDATED" in t
