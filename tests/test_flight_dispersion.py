# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Monte Carlo driver: reproducibility, no-default guard, failure recording, statistics, ellipse."""
import math

import numpy as np
import pytest

from bsep_sim.flight import dispersion as dp
from bsep_sim.flight.aero import ValidityError


def model(p):
    return {"y": 2.0 * p["a"] + p["b"], "x": p["a"], "z": p["b"]}


DIST = {"a": dp.Normal(1.0, 0.1), "b": dp.Uniform(0.0, 2.0)}


def test_no_defaults():
    with pytest.raises(ValueError):
        dp.monte_carlo(model, {}, 10, 1)


@pytest.mark.parametrize("sampling", ["random", "lhs"])
def test_reproducible_and_moments(sampling):
    r1 = dp.monte_carlo(model, DIST, 4000, 7, sampling)
    r2 = dp.monte_carlo(model, DIST, 4000, 7, sampling)
    assert np.array_equal(r1.outputs["y"], r2.outputs["y"])
    s = r1.stats("y")
    assert s["mean"] == pytest.approx(2 * 1.0 + 1.0, abs=4 * s["mean_standard_error"] + 5e-3)
    assert s["std"] == pytest.approx(math.sqrt(4 * 0.01 + 4.0 / 12.0), rel=0.05)
    r3 = dp.monte_carlo(model, DIST, 4000, 8, sampling)
    assert not np.array_equal(r1.outputs["y"], r3.outputs["y"])


def test_lhs_stratification():
    r = dp.monte_carlo(lambda p: {"y": p["a"]}, {"a": dp.Uniform(0, 1)}, 100, 3, "lhs")
    u = np.sort(r.inputs["a"])
    assert np.all(np.floor(u * 100).astype(int) == np.arange(100))


def test_failures_recorded_not_dropped():
    def flaky(p):
        if p["a"] > 1.1:
            raise ValidityError("outside validity")
        return {"y": p["a"]}
    r = dp.monte_carlo(flaky, {"a": dp.Normal(1.0, 0.1)}, 500, 2)
    assert 0 < len(r.failures) < 500 and r.n_ok == 500 - len(r.failures)
    assert np.isnan(r.outputs["y"]).sum() == len(r.failures)


def test_landing_ellipse_known_covariance():
    rng = np.random.default_rng(0)
    cov = np.array([[4.0, 1.5], [1.5, 1.0]])
    pts = rng.multivariate_normal([10.0, -5.0], cov, 20000)
    e = dp.landing_ellipse(pts[:, 0], pts[:, 1], k=2.0)
    assert e["center"] == pytest.approx([10.0, -5.0], abs=0.1)
    assert e["cov"] == pytest.approx(cov, abs=0.1)
    assert e["semi_axes"] == pytest.approx(2 * np.sqrt(np.linalg.eigvalsh(cov)[::-1]), rel=0.03)


def test_flight_model_end_to_end_small():
    import math as m
    from test_flight_trajectory import make_rocket
    from bsep_sim.flight import trajectory as tj, atmosphere as atm

    def run(p):
        rk = make_rocket()
        tr = tj.simulate(rk, tj.Launch(m.radians(85), 0.0, 3.0), wind=atm.Wind.constant(p["w"], 0.0, 0.0), mode="3dof")
        return dp.trajectory_summary(tr)

    r = dp.monte_carlo(run, {"w": dp.Uniform(0.0, 5.0)}, 6, 1)
    assert r.n_ok == 6 and r.stats("apogee_m")["std"] > 0
