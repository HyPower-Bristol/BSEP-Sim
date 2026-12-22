"""High-frequency stability screen (stability/high_frequency.py, docs/models/stability-high-frequency.md)."""
import csv
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from bsep_sim.engine import analysis
from bsep_sim.injector import design
from bsep_sim.stability import acoustics, high_frequency as hf
from test_injector_geometry import _config
from test_injector_types import _config as typed

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("validate_high_frequency", ROOT / "tools/validate_high_frequency.py")
val = importlib.util.module_from_spec(spec)
spec.loader.exec_module(val)
G, S1T = 1.2, 1.8411838


def _run(cfg):
    res = analysis.analyze(cfg.model_copy(update=dict(losses=None, structures=None, transient=None)))
    d = hf.screen(res, design.size(res, cfg.injector), cfg.injector)
    json.dumps(d, allow_nan=False)
    return d


@pytest.fixture(scope="module")
def coax():
    return _run(_config())


def _integrated(w, s, length, mach, y, g, burn):
    """The needed response from the full linear equations of a cylinder whose combustion is spread evenly over 0 < x < burn.

    Mean and oscillating mass, axial and transverse momentum and energy are integrated, scaled with the stagnation sound speed,
    the density at rest and the face pressure. The new gas brings the mean stagnation temperature and no momentum."""
    u_e = mach / math.sqrt(1 + (g - 1) / 2 * mach ** 2)
    total = u_e / (1 - (g - 1) / 2 * u_e ** 2 + g * u_e ** 2)

    def mean(flow):
        u = brentq(lambda q: flow / q * (1 - (g - 1) / 2 * q * q) + g * flow * q - 1, 1e-12, 0.9)
        t = 1 - (g - 1) / 2 * u * u
        return flow / u, u, flow / u * t, t

    def split(q, m):                                    # (u', rho', p', transverse velocity, T0') from the four fluxes
        r, u, _, t = m
        t0 = q[3] / (r * u)
        a = np.array([[r, u, 0], [2 * r * u, u * u, 1 / g], [r * (g - 1) * u, -t, 1]], complex)
        return (*np.linalg.solve(a, [q[0], q[1], r * t0]), q[2] / (r * u), t0)

    def miss(need):
        def slope(x, q):
            m = mean(total * min(x / burn, 1))
            r, u, p, _ = m
            _, dr, dp, v, t0 = split(q, m)
            gas = total / burn * need * dp / p if x <= burn else 0
            return [gas - 1j * w * dr + s * s * r * v, -1j * w * q[0] + s * s * r * u * v, -1j * w * r * v - dp / g,
                    -1j * w * (r * t0 - (g - 1) / g * dp)]
        x0, src = 1e-3 * burn, total / burn
        v, t0 = -1 / g / (1j * w + src), (g - 1) / g * 1j * w / (1j * w + src)
        q = np.array([x0 * (src * need - 1j * w * (1 - t0) + s * s * v), 1 / g, src * x0 * v, src * x0 * t0], complex)
        for a, b in ((x0, burn), (burn * (1 + 1e-12), length)):
            q = solve_ivp(slope, (a, b), q, rtol=1e-7, atol=1e-10, method="DOP853").y[:, -1]
        r, u, p, t = m = mean(total)
        du, _, dp, v, _ = split(q, m)
        a = math.sqrt(t)
        mm, ww = u / a, w / a
        root = np.sqrt(ww * ww - (1 - mm * mm) * s * s + 0j)
        k = [(mm * ww - z * root) / (1 - mm * mm) for z in (1, -1)]           # sound waves and shear wave at the end
        wave_u, wave_v = [-z / (ww + mm * z) for z in k], [1j / (ww + mm * z) for z in k]
        a1, a2, _ = np.linalg.solve(np.array([[1, 1, 0], [*wave_u, 1j * s * s * mm / ww], [*wave_v, 1]]), [dp / (g * p), du / a, v / a])
        return a1 * wave_u[0] + a2 * wave_u[1] - y * (a1 + a2)
    a, b = 1.0 + 0j, 1.3 + 0j                             # the condition is close to linear in the source
    fa, fb = miss(a), miss(b)
    for _ in range(8):
        a, b = b, b - fb * (b - a) / (fb - fa)
        fa, fb = fb, miss(b)
        if abs(b - a) < 1e-6:
            break
    return b


@pytest.mark.parametrize("w, s, length, mach, y", [(1.03, 0.0, 3.0, 0.1, 0.02 - 0.03j), (1.84, S1T, 2.7, 0.1, -0.07 - 0.11j),
                                                   (1.85, S1T, 2.0, 0.1, -0.06 - 0.10j)])
def test_needed_response_against_the_full_equations(w, s, length, mach, y):
    exact = _integrated(w, s, length, mach, y, G, 0.004)
    a0 = 1 / math.sqrt(1 + (G - 1) / 2 * mach ** 2)
    assert abs(hf.required(w / a0, s, length, mach, y, G) - exact) < 0.015 * abs(exact)


def test_short_nozzle_by_hand():
    for mach in (0.05, 0.2, 0.6):
        n, _ = val.short_nozzle(mach)
        assert n == pytest.approx((3 * G - 1) / (4 * G), rel=0.01)


def test_nozzle_admittance_of_a_compact_nozzle():
    c = val.cone(2.56, 30.0, 1.0)
    y, mach = hf.nozzle_admittance(c["x_nozzle"], c["r_nozzle"], G, 1e-3, 0.0)
    assert y[0].real == pytest.approx((G - 1) / 2 * mach, rel=5e-3) and abs(y[0].imag) < 0.05 * y[0].real


def test_transverse_mode_low_mach_limit():
    """SP-194 Eq 4.2.2-29 close to the mode frequency."""
    mach, length = 1e-3, 2.0
    for dw, y in ((0.0, 0.3 - 0.4j), (0.2 * mach, -0.2 + 0.1j)):
        w = S1T + dw
        want = 1 + 1 / G + y / G + 2j * dw * length / mach / G
        assert hf.required(w, S1T, length, mach, y * mach, G) == pytest.approx(want, rel=5e-3)


def test_limit_curve_solves_the_response():
    need = np.array([1.1 - 0.4j, 0.9 + 0.3j, 2.0 + 0j])
    w = np.array([1.0, 1.5, 2.0])
    tau, n = hf.limit_curve(w, need)
    assert n * (1 - np.exp(-1j * w * tau)) == pytest.approx(need)
    assert w[2] * tau[2] == pytest.approx(math.pi)


def test_a_curve_that_turns_back_keeps_its_lowest_branch():
    w, tau, n = np.array([1.0, 2.0, 3.0, 4.0]), np.array([3.0, 1.0, 2.0, 0.5]), np.array([1.0, 3.0, 1.0, 5.0])
    ws, grid, low = hf._lowest(w, tau, n)
    f = lambda q: np.interp(q, grid, low)                                               # noqa: E731
    assert f(1.5) == pytest.approx(2.0, abs=0.02)                       # 2.0, 2.33 and 2.5 on the three branches
    assert f(1.9) == pytest.approx(1.2, abs=0.02) and f(2.5) == pytest.approx(1.5, abs=0.02)
    assert np.all(np.diff(grid) > 0) and low.min() == 1.0 and set(np.round(ws[[0]])) == {4.0}


def test_published_limit_curves_and_result_files():
    rows = val.limits()
    assert all(0.75 < r["n_ratio"] < 1.35 for r in rows)
    held = val.read(ROOT / "data/validation/high_frequency_limits.csv")
    assert [float(r["n_model"]) for r in held] == pytest.approx([r["n_model"] for r in rows], abs=2e-3)


def test_cavity_firings_are_ranked():
    rows = val.cavities()
    for q in val.LENGTHS:
        assert val.score(rows, f"damping_L{q:g}") > 0.85
    held = val.read(ROOT / "data/validation/high_frequency_cavities.csv")
    assert [float(r["damping_L1.3"]) for r in held] == pytest.approx([r["damping_L1.3"] for r in rows], abs=2e-3)


def test_cavity_solution_and_resonator():
    cav = dict(area_fraction=0.1, depth=0.3, neck=0.05, diameter=0.04, area_ratio=0.25)
    c_c = 0.6
    neck = 0.05 + 0.85 * 0.04 * (1 - 0.7 * 0.5)
    low = c_c * math.sqrt(0.25 / (neck * 0.3))
    assert low * 0.3 / c_c < 1.6
    w = brentq(lambda q: hf.cavity_impedance(q, cav, c_c, 0.0).imag, 0.3, 3.0)      # depth short against the wavelength: Helmholtz
    assert w == pytest.approx(low, rel=0.25)
    small = dict(cav, depth=0.02)
    assert brentq(lambda q: hf.cavity_impedance(q, small, c_c, 0.0).imag, 1.0, 12.0) == pytest.approx(
        c_c * math.sqrt(0.25 / (neck * 0.02)), rel=0.05)
    q = hf.cavity_damping(S1T, S1T, 1, 2.0, dict(cav, area_fraction=1e-6), c_c, 0.1)
    assert q.real == pytest.approx(S1T, rel=1e-3) and 0 < q.imag < 1e-4


def test_injection_response_by_hand():
    assert hf.injection_response(6e4, 0.2) == pytest.approx(2.5)
    assert hf.injection_response(1e4, 0.2, 1000 / 4e6, 40.0, 0.01) == pytest.approx(1 / math.hypot(0.4, 1.0))


def test_correlations_by_hand():
    c = hf.correlation("shear_coax", 0.1, 4e6, 4.764e6)
    assert c["n"] == 0.5 and c["tau"] == pytest.approx(0.076e-3 * 0.9 * 10 ** (1 / 7) / (4 / 4.764) ** (1 / 3))
    c = hf.correlation("unlike_doublet", 0.125, 6e6, 4.764e6, 0.04 * 0.0254)
    assert c["tau"] == pytest.approx(0.165e-3 * 0.2 * 2) and 0.96 < c["n"] < 1.29
    c = hf.correlation("showerhead", 0.125, 6e6, 4.764e6, 0.0787 * 0.0254)
    assert c["tau"] == pytest.approx(0.0634e-3 * 2)
    assert hf.correlation("pintle", 0.1, 4e6, 4e6, 1e-3) is None
    assert any("hole diameter" in f for f in hf.correlation("showerhead", 0.1, 4e6, 4e6, 1e-4)["flags"])
    assert any("Mach" in f for f in hf.correlation("shear_coax", 0.5, 4e6, 4e6)["flags"])


def test_the_fuel_is_less_volatile_except_methane_with_n2o():
    for ox in ("LOX", "N2O"):
        for fuel in ("IPA", "ETHANOL", "METHANE", "RP1"):
            want = "ox" if (ox, fuel) == ("N2O", "METHANE") else "fuel"
            assert hf.controlling(ox, fuel) == want


def test_screen_of_the_demo_engine(coax):
    modes = {m["mode"]: m for m in coax["modes"]}
    assert list(modes) == ["1L", "2L", "1T", "2T", "3T", "1R"]
    c, r = coax["chamber"]["sound_speed"], coax["chamber"]["diameter_mm"] / 2e3
    assert modes["1T"]["f_hz"] == pytest.approx(acoustics.alpha(1, 1) * c / (2 * math.pi * r), rel=0.03)
    assert modes["1L"]["f_hz"] < c / (2 * coax["chamber"]["cylinder_mm"] * 1e-3)            # the nozzle lengthens the chamber
    assert {m["result"] for m in coax["modes"]} <= {"grows", "may grow", "decays"}
    assert "UNVALIDATED" in coax["flags"][0] and any("no swirl" in f for f in coax["flags"])
    assert modes["1T"]["injector_response"]["total"] == pytest.approx(
        modes["1T"]["injector_response"]["ox"] + modes["1T"]["injector_response"]["fuel"])


def test_given_values_drive_the_result():
    grow = _run(_config(high_frequency=dict(n=2.0, tau=4.5e-5)))
    m = {q["mode"]: q for q in grow["modes"]}
    assert m["1T"]["result"] == "grows" and grow["combustion"]["source"] == "given"
    assert any(f.startswith("HIGH FREQUENCY") for f in grow["flags"])
    calm = _run(_config(high_frequency=dict(n=0.05, tau=4.5e-5)))
    assert {q["result"] for q in calm["modes"]} == {"decays"}


def test_a_lag_longer_than_a_period_is_not_called_stable(coax):
    """n (1 - cos w tau) is the same one period later, so 1T can grow there as well."""
    f = {q["mode"]: q for q in coax["modes"]}["1T"]["f_hz"]
    d = _run(_config(high_frequency=dict(n=1.0, tau=2.5 / f)))
    one = {q["mode"]: q for q in d["modes"]}["1T"]
    assert one["result"] == "may grow" and one["n_limit"] is None
    assert one["injector_response"]["share_to_grow"] == 0


def test_cavity_and_baffle_of_a_design():
    d = _run(_config(high_frequency=dict(cavity=dict(area_fraction=0.15, depth=0.013), baffle=dict(blades=3, length=0.015))))
    m = {q["mode"]: q["cavity"] for q in d["modes"]}
    assert m["1T"]["damping_per_s"] == max(q["damping_per_s"] for q in m.values())
    t = {q["mode"]: q for q in d["modes"]}["1T"]
    assert t["cavity"]["n_min"] > t["n_min"]
    assert t["cavity"]["tuned_depth_mm"] == pytest.approx(0.5 * d["chamber"]["sound_speed"] / (4 * t["f_hz"]) * 1e3)
    ok = {r["check"]: r["ok"] for r in d["baffle"]["checks"]}
    assert ok["blade length over chamber diameter"] and not ok["3T: mode order over blade count is not a whole number"]
    assert not ok["1R: a ring at the velocity antinode"]
    assert any("cavity damping: UNVALIDATED" in f for f in d["flags"])


@pytest.mark.parametrize("kind", ["pintle", "simplex_swirl"])
def test_types_without_a_correlation_show_the_curves_only(kind):
    d = _run(typed(kind))
    assert d["combustion"]["n"] is None and d["modes"] and all("result" not in m for m in d["modes"])
    assert any("no published n and tau" in f for f in d["flags"])


def test_impinging_type_uses_its_fuel_hole():
    d = _run(typed("unlike_doublet"))
    assert d["combustion"]["controlling"] == "fuel" and "unlike impinging" in d["combustion"]["source"]


def test_extracted_points_are_complete():
    with open(val.FIRINGS, encoding="utf-8") as f:
        assert len(list(csv.reader(q for q in f if not q.startswith("#")))) == 28
