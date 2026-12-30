"""The mesh check: the grid convergence index on values with a known answer, and on ones made not to settle."""
import math

import numpy as np
import pytest
import yaml

from bsep_sim.server import inputs, meshcheck, tier3


def series(f, h=(1.0, 2.0, 4.0), tol=1.0):
    return meshcheck.gci(h, [f(v) for v in h], tol)


def test_known_order_and_limit():
    r = series(lambda h: 100 + 0.3 * h ** 2)
    assert r["verdict"] == "settled" and r["order"] == pytest.approx(2) and r["extrapolated"] == pytest.approx(100)
    assert r["band"] == pytest.approx(1.25 * 0.3)          # 1.25 x the true error 0.3
    u = series(lambda h: 5 - 2 * h ** 1.5, h=(1.0, 1.6, 3.0), tol=10)      # unequal refinement ratios
    assert u["order"] == pytest.approx(1.5) and u["extrapolated"] == pytest.approx(5)


def test_trapezoid_integral_settles_on_the_known_value():
    h = [math.pi / n for n in (64, 32, 16)]
    phi = [np.trapezoid(np.sin(x), x) for x in (np.linspace(0, math.pi, n + 1) for n in (64, 32, 16))]
    r = meshcheck.gci(h, phi, 0.01)
    assert r["verdict"] == "settled" and r["order"] == pytest.approx(2, abs=0.01) and r["extrapolated"] == pytest.approx(2, abs=1e-5)


@pytest.mark.parametrize("phi, tol, verdict", [
    ([10.0, 7.0, 4.0], 1.0, "not_settling"),            # a log singularity: the same step at every refinement
    ([20.0, 10.0, 8.0], 1.0, "not_settling"),           # the step grows
    ([10.0, 10.2, 10.3], 1.0, "unclear"),               # grows, though small: never a pass
    ([10.0, 14.0, 6.0], 100.0, "unclear"),              # up and down
    ([10.0, 11.0, 2000.0], 100.0, "unclear"),           # order far outside the range
    ([10.0, 11.0, 12.1], 100.0, "unclear"),             # order too low to extrapolate
    ([10.0, 14.0, 30.0], 1.0, "not_yet"),
    ([float("nan"), 1.0, 2.0], 1.0, "unclear"),
    ([7.0, 7.0, 7.0], 1.0, "settled"),
])
def test_does_not_pass_quietly(phi, tol, verdict):
    assert meshcheck.gci((1.0, 2.0, 4.0), phi, tol)["verdict"] == verdict


def test_task_on_the_demo_engine():
    cfg, errs = inputs.validate(yaml.safe_load((inputs.CONFIGS / "demo_3kN_40bar.yaml").read_text(encoding="utf-8")))
    assert not errs
    d = tier3.run_task("mesh_check", cfg, dict(what="wall"))
    assert [lv["shown"] for lv in d["levels"]] == [False, True, False] and len(d["quantities"]) == 3
    assert d["quantities"][0]["verdict"] == "settled"
    m = tier3.run_task("mesh_check", cfg, dict(what="march"))
    assert [lv["label"] for lv in m["levels"]] == ["60 stations", "120 stations", "240 stations"]
    with pytest.raises(ValueError):
        tier3.run_task("mesh_check", cfg, dict(what="cfd"))


def test_peak_between_the_stations():
    """A parabola has its top where it is, whatever the spacing. At the end of the profile the end value stands."""
    for n in (7, 12, 31):
        x = np.linspace(-1.0, 2.0, n)
        assert meshcheck.peak(1163.0 - 40 * (x - 0.137) ** 2) == pytest.approx(1163.0, abs=1e-9)
    assert meshcheck.peak([1.0, 2.0, 3.0]) == 3.0 and meshcheck.peak([3.0, 1.0, 1.0]) == 3.0 and meshcheck.peak([1.0, 1.0, 1.0]) == 1.0


def test_no_band_still_says_how_far_apart_the_meshes_are():
    r = meshcheck.gci((1.0, 2.0, 4.0), [10.0, 14.0, 6.0], 100.0)
    assert r["verdict"] == "unclear" and "0.08 times" in r["message"]
