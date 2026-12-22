# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Separation criteria: equation verification against hand/analytic values and independent computations, validity
guards, and a regression lock on the hot-fire scoring (docs/models/nozzle-separation.md)."""
import csv
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from bsep_sim.geometry import contour as C  # noqa: E402
from bsep_sim.nozzle import separation as sep  # noqa: E402


def _bell(eps=12.0, r_t=0.0125):
    return C.build(r_t=r_t, r_c=0.045, l_cyl=0.1, theta_conv=math.radians(30), r_cu=0.03, r1=1.5 * r_t, r2=0.382 * r_t,
                   eps=eps, divergent="parabola", theta_n=math.radians(30), theta_e=math.radians(8), l_frac=0.8)


@pytest.mark.parametrize("g", [1.2, 1.26, 1.4])
@pytest.mark.parametrize("x", [5.0, 40.0, 300.0])
def test_mach_pressure_roundtrip(x, g):
    m = sep.mach_from_pressure_ratio(x, g)
    assert sep.pressure_ratio_from_mach(m, g) == pytest.approx(1.0 / x, rel=1e-12)


def test_wall_pressure_critical_ratio():
    g = 1.4
    assert sep.wall_pressure_ratio(1.0, g) == pytest.approx((2 / (g + 1)) ** (g / (g - 1)), rel=1e-9)   # 0.5283
    # standard isentropic table, gamma 1.4, M 3: A/A* = 4.2346, p/p0 = 0.02722
    assert sep.wall_pressure_ratio(4.23457, g) == pytest.approx(0.027224, rel=2e-4)


def test_criteria_hand_values():
    assert sep.schmucker(3.0) == pytest.approx(math.exp(-0.64 * math.log(1.88 * 3 - 1)), rel=1e-12)
    assert sep.schmucker(3.0) == pytest.approx(0.3745, abs=1e-3)
    assert sep.kalt_badal(100.0) == pytest.approx(0.265, abs=1e-3)           # kalt-badal1965.md numeric check
    assert sep.stark_turbulent(4.0) == 0.25
    assert sep.stark_relaminarised(2.0) == pytest.approx(2.0 / 2.0 ** 1.8)
    assert sep.morrisette_contoured(3.0) == pytest.approx(1.082 - 0.363 * 3 + 0.0386 * 9)
    assert sep.schilling(100.0) == pytest.approx(0.583 * 100 ** -0.195)
    assert sep.zukoski(3.0) == pytest.approx(0.4)


@pytest.mark.needs_data
def test_stark_fig52_crosscheck_independent_computation():
    # data/extracted/nozzle/stark2010_fig5.2_computed_crosscheck.csv: independent bisection by the extractor
    rows = [r for r in csv.DictReader(l for l in open(ROOT / "data/extracted/nozzle/stark2010_fig5.2_computed_crosscheck.csv", encoding="utf-8")
                                      if not l.startswith("#"))]
    for r in rows:
        m, p, _ = sep.separation_state("stark", float(r["pc_over_pa"]), float(r["gamma"]))
        assert m == pytest.approx(float(r["Ma_sep_max"]), abs=2e-3)
        assert p == pytest.approx(float(r["psep_over_pa_stark_1_over_Ma"]), abs=2e-4)
        assert sep.schmucker(m) == pytest.approx(float(r["psep_over_pa_schmucker_same_Ma"]), abs=2e-4) if m <= 5 else True
    # Stark Fig 5.2 printed readings (+-0.05 Ma, +-0.005): gamma 1.4 pc/pa 300 -> Ma 6.2, 0.16; gamma 1.2 -> 4.9, 0.205
    m, p, _ = sep.separation_state("stark", 300.0, 1.4)
    assert (m, p) == pytest.approx((6.2, 0.16), abs=0.06)
    m, p, _ = sep.separation_state("stark", 300.0, 1.2)
    assert (m, p) == pytest.approx((4.9, 0.205), abs=0.06)


def test_separation_state_satisfies_both_conditions():
    for crit in ("schmucker", "stark", "morrisette"):
        for q in (30.0, 60.0):
            m, p, eps = sep.separation_state(crit, q, 1.25)
            assert q * sep.pressure_ratio_from_mach(m, 1.25) == pytest.approx(p, rel=1e-9)       # wall pressure = p_sep
            assert p == pytest.approx(sep.psep_over_pa(crit, mach=m), rel=1e-12)                 # criterion met
            assert eps == pytest.approx(sep.area_ratio(m, 1.25), rel=1e-12)


def test_oblique_shock_eq24_corrected_is_exact():
    g = 1.4
    for m1, sig in [(3.0, 30.0), (2.0, 40.0), (4.0, 20.0), (2.5, 35.0)]:
        s = math.radians(sig)
        mn1 = m1 * math.sin(s)
        p = 1 + 2 * g / (g + 1) * (mn1 ** 2 - 1)
        mn2sq = (1 + (g - 1) / 2 * mn1 ** 2) / (g * mn1 ** 2 - (g - 1) / 2)
        th = math.atan(2 / math.tan(s) * (mn1 ** 2 - 1) / (m1 ** 2 * (g + math.cos(2 * s)) + 2))
        m2 = math.sqrt(mn2sq) / math.sin(s - th)
        assert sep.oblique_shock_p_ratio_eq24(m1, g, m2 / m1) == pytest.approx(p, rel=1e-9)


def test_validity_guards_raise():
    with pytest.raises(ValueError):
        sep.psep_over_pa("schmucker", mach=5.5)
    with pytest.raises(ValueError):
        sep.psep_over_pa("stark", mach=2.0)
    with pytest.raises(ValueError):
        sep.psep_over_pa("stark", mach=3.0, cone_half_angle_deg=15.0)
    with pytest.raises(ValueError):
        sep.psep_over_pa("stark_relaminarised", mach=2.0, hot_gas=True)
    with pytest.raises(ValueError):
        sep.psep_over_pa("kalt_badal", pc_over_pa=400.0)
    with pytest.raises(ValueError):
        sep.psep_over_pa("morrisette", mach=4.6)
    with pytest.raises(ValueError):
        sep.separation_state("schmucker", 5000.0, 1.25)       # root above M 5
    with pytest.raises(ValueError):
        sep.psep_over_pplateau("frey", 5.0, 1.4)


def test_separation_location_and_user_profile_agree():
    c = _bell()
    g, pa = 1.23, 101325.0
    a = sep.separation_location(c, 20e5, pa, g, "schmucker")
    assert a.separated and 0 < a.x_sep < c.x_exit
    assert float(c.area_ratio(a.x_sep)) == pytest.approx(a.eps_sep, rel=2e-3)        # location is on the wall at eps_sep
    pw = lambda x: sep.wall_pressure_ratio(max(float(c.area_ratio(x)), 1.0000001), g)  # noqa: E731
    b = sep.separation_location(c, 20e5, pa, g, "schmucker", wall_pressure=pw)
    assert b.eps_sep == pytest.approx(a.eps_sep, rel=2e-3) and b.x_sep == pytest.approx(a.x_sep, rel=2e-3)
    full = sep.separation_location(c, 80e5, pa, g, "schmucker")
    assert not full.separated and full.x_sep is None and full.pe_over_pa_full > full.psep_over_pa


def test_gamma_equivalent_reproduces_exit_pressure():
    g0, eps = 1.23, 12.0
    pr = 1.0 / sep.wall_pressure_ratio(eps, g0)
    assert sep.gamma_equivalent(pr, eps) == pytest.approx(g0, abs=1e-9)
    with pytest.raises(ValueError):
        sep.gamma_equivalent(1.0001, 100.0)


@pytest.mark.needs_data
def test_hotfire_scores_locked():
    # regression lock of data/validation/nozzle_separation_hotfire_scores.csv (values quoted in the wiki)
    import validate_nozzle_separation as v
    A, _, scores = v.run(write=False)
    assert len(A) == 124
    get = {(s["criterion"], s["mode"], s["stratum"]): s for s in scores}
    s = get[("schmucker", "direct", "all")]
    assert (s["n"], round(s["aad_pct"], 1), round(s["bias_pct"], 1)) == (124, 9.8, 6.7)
    s = get[("schmucker", "full", "test")]
    assert (s["n"], round(s["aad_pct"], 1), round(s["bias_pct"], 1)) == (24, 26.1, 22.8)
    s = get[("stark", "full", "test")]
    assert (s["n"], round(s["aad_pct"], 1), round(s["bias_pct"], 1)) == (24, 23.3, 2.7)
    best, cand = v.adoption(scores)
    assert best["criterion"] == "schmucker" and round(best["aad_pct"], 1) == 19.4
    assert len(cand) == 4            # summerfield and morrisette have fewer than 15 selection rows inside validity
    lw, _ = v.run_lawrence(write=False)
    frey = [x for x in lw if x["criterion"] == "frey"][0]
    assert (frey["n"], round(frey["aad_pct"], 1)) == (19, 5.9)


@pytest.mark.needs_data
def test_atmospheric_tests_are_not_predicted_to_separate():
    import validate_nozzle_separation as v
    for row in v.run_negative(write=False):
        for crit in v.CRIT:
            assert row[crit] != "SEPARATES", (row["reading"], crit)


@pytest.mark.needs_data
def test_wallpressure_check_locked():
    # held-out GH2/LOX Rao-nozzle wall pressures: the 1-D profiles are biased low (docs/models/nozzle-separation.md)
    import validate_nozzle_wallpressure as w
    out = w.run(write=False)
    assert len(out) == 68
    assert w.summary(out, "cea_shifting")[2] == pytest.approx(-60.1, abs=0.1)
    assert w.summary(out, "gamma_eq")[2] == pytest.approx(-62.5, abs=0.1)
    assert w.summary(out, "gamma_chamber")[2] == pytest.approx(-32.1, abs=0.1)
