# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sea-level performance with separation (Kalt-Badal Eq 6) and Schmucker side-load screening."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from bsep_sim.geometry import contour as C  # noqa: E402
from bsep_sim.nozzle import performance as perf  # noqa: E402
from bsep_sim.nozzle import separation as sep  # noqa: E402
from bsep_sim.nozzle import sideload as sl  # noqa: E402


def _bell(eps=12.0, r_t=0.0125):
    return C.build(r_t=r_t, r_c=0.045, l_cyl=0.1, theta_conv=math.radians(30), r_cu=0.03, r1=1.5 * r_t, r2=0.382 * r_t,
                   eps=eps, divergent="parabola", theta_n=math.radians(30), theta_e=math.radians(8), l_frac=0.8)


def test_kalt_badal_eq6_hand_value():
    # Eq 6 / (pc At): CF = cf_i + [0.55 (p_i + 0.95 p_a)(e95 - e_i) - p_a (0.975 e95 + 0.025 e_e)] / pc
    pc, pa, pi, ei, ee, cfi = 20e5, 1.01325e5, 0.35 * 1.01325e5, 7.0, 12.0, 1.62
    cf, case, e95 = perf.kalt_badal_thrust_coefficient(pc, pa, pi, ei, ee, cfi)
    assert case == "A" and e95 == pytest.approx(7.0 + 6.0 / 2.4)          # Eq 1
    expect = cfi + (0.55 * (pi + 0.95 * pa) * (e95 - ei) - pa * (0.975 * e95 + 0.025 * ee)) / pc
    assert cf == pytest.approx(expect, rel=1e-14)


def test_kalt_badal_continuity_at_exit_and_case_boundary():
    pc, pa, ee, cfe = 30e5, 1.01325e5, 10.0, 1.7
    cf, case, e95 = perf.kalt_badal_thrust_coefficient(pc, pa, 0.3 * pa, ee, ee, cfe)
    assert case == "B" and e95 == ee
    assert cf == pytest.approx(cfe - pa * ee / pc, rel=1e-14)             # separation at the exit = full flow
    # Eq 5 is Eq 1 = Eq 4 solved: both give the same eps_0.95 at eps_i = eps_e/1.6 + 0.38 (printed constants, 1 %)
    ei = ee / 1.6 + 0.38
    assert (ei - 1) / 2.4 == pytest.approx((ee - ei) / 1.45, rel=0.01)


def test_kalt_badal_rejects_bad_area_ratios():
    with pytest.raises(ValueError):
        perf.kalt_badal_thrust_coefficient(1e6, 1e5, 3e4, 0.9, 10.0, 1.5)
    with pytest.raises(ValueError):
        perf.kalt_badal_thrust_coefficient(1e6, 1e5, 3e4, 11.0, 10.0, 1.5)


def test_sea_level_performance_full_flow_equals_cea_ambient():
    c = _bell()
    r = perf.sea_level_performance(c, 80e5, 1.3, 101325.0, "schmucker")
    assert not r.separated and r.case is None
    assert r.isp == pytest.approx(r.isp_cea_ambient, rel=2e-3)     # CEA ambient estimate is the same full-flow thrust
    assert r.isp == r.isp_full_flow and r.thrust_over_pcat == r.cf


def test_sea_level_performance_separated_branch():
    c = _bell()
    r = perf.sea_level_performance(c, 20e5, 1.3, 101325.0, "schmucker")
    assert r.separated and 1 < r.eps_sep < r.eps_exit and 0 < r.x_sep < c.x_exit
    assert r.isp > r.isp_full_flow                  # separation protects against negative-pressure thrust
    assert "UNVALIDATED" in r.status
    # fed with a pc/pa where Schmucker says full flow, a more permissive criterion (lower p_sep) cannot separate more
    r2 = perf.sea_level_performance(c, 20e5, 1.3, 101325.0, "stark")
    assert r2.eps_sep >= r.eps_sep


def test_sea_level_performance_validity_and_inputs():
    c = _bell()
    with pytest.raises(ValueError):
        perf.sea_level_performance(c, 2e5, 1.3, 101325.0, "kalt_badal")      # pc/pa = 2: outside Kalt-Badal range
    with pytest.raises(ValueError):
        perf.sea_level_performance(c, 20e5, 1.3, 101325.0, eta_cstar=0.0)
    r1 = perf.sea_level_performance(c, 80e5, 1.3, 101325.0, eta_cstar=1.0)
    r2 = perf.sea_level_performance(c, 80e5, 1.3, 101325.0, eta_cstar=0.9)
    assert r2.isp == pytest.approx(0.9 * r1.isp, rel=1e-12)


def test_side_load_matches_eq22_as_printed():
    c = _bell()
    g, pa, pc = 1.23, 101325.0, 20 * 101325.0
    s = sl.side_load_at(c, pc, pa, g)
    m = s.mach_sep
    pi_pa = sep.schmucker(m)
    # numerical dpw/d(x/rt) at the separation point, independent of the module's interpolation
    h = 1e-6
    pw = lambda x: sep.wall_pressure_ratio(max(float(c.area_ratio(x)), 1.0 + 1e-9), g)  # noqa: E731
    dpw = (pw(s.x_sep + h) - pw(s.x_sep - h)) / (2 * h / c.r_t)
    f = (1 + 0.5 * (g - 1) * m * m) * (1.2 / g) / ((1.88 * m - 1) * m)
    r = float(c.radius(s.x_sep))
    eq22 = 2 * 1.0 * 0.05 * (r / c.r_t) * c.r_t ** 2 * pi_pa * (pa / pc) * pa * (1 - pi_pa) / (-dpw) / (1 - f)
    assert s.force == pytest.approx(eq22, rel=2e-3)
    assert s.force > 0 and "UNVALIDATED" in s.status


def test_side_load_guards_and_scaling():
    c = _bell()
    with pytest.raises(ValueError):
        sl.side_load_at(c, 80 * 101325.0, 101325.0, 1.23)         # full flow
    a = sl.side_load_at(c, 20 * 101325.0, 101325.0, 1.23, k_g=1.0)
    b = sl.side_load_at(c, 20 * 101325.0, 101325.0, 1.23, k_g=0.35)
    assert b.force == pytest.approx(0.35 * a.force, rel=1e-12)       # F is linear in K_g and K_fl (Eq 21)
    assert sl.side_load_at(c, 20 * 101325.0, 101325.0, 1.23, k_fl=0.1).force == pytest.approx(2 * a.force, rel=1e-12)
    sw = sl.side_load_sweep(c, 101325.0, 1.23, [20.0, 80.0])
    assert [round(s.pc_over_pa) for s in sw] == [20]
    with pytest.raises(ValueError):
        sl.peak_side_load(c, 101325.0, 1.23, [80.0])
    qff = sl.full_flow_pc_over_pa(c, 1.23)
    assert sep.max_full_flow_exit_ratio("schmucker", qff, 1.23) == pytest.approx(float(c.area_ratio(c.x_exit)), rel=1e-6)


@pytest.mark.needs_data
def test_shi_table_and_stark_check_locked():
    import validate_nozzle_sideload as v
    r = v.shi()
    assert (len(r), round(r.mean(), 3), r.min(), r.max()) == (5, 1.158, 1.0, 1.29)
    out = {o["case"]: o for o in v.run(write=False)}
    assert out["Stark cold TIC (GN2)"]["ratio_pred_over_meas"] == pytest.approx(1.07, abs=0.02)
    assert out["Stark hot CALO config C (LOX/GH2)"]["ratio_pred_over_meas"] == pytest.approx(0.48, abs=0.02)


def test_divergence_efficiency_nodes_only():
    from bsep_sim.nozzle import performance as pf
    assert pf.divergence_efficiency_sp125(0.85, 8.0) == 0.990
    assert pf.divergence_efficiency_sp125(0.6, 15.0) == pytest.approx(0.9645)
    with pytest.raises(ValueError):
        pf.divergence_efficiency_sp125(0.8, 8.0)
    with pytest.raises(ValueError):
        pf.divergence_efficiency_sp125(0.6, 8.0)
    # lambda = 1 recovers the 1-D ambient thrust coefficient
    assert pf.delivered_cf(1.6, 50e5, 0.9e5, 1.01325e5, 8.0, 1.0) == pytest.approx(1.6 - 1.01325e5 * 8.0 / 50e5)


def test_side_load_ceiling_by_hand(monkeypatch):
    """15 deg cone from 10 to 20 mm radius, separation at the throat and no wall pressure: p_a x 2 x mean radius x length."""
    from types import SimpleNamespace
    x = np.linspace(0, 0.01 / math.tan(math.radians(15)), 400)
    c = SimpleNamespace(x=x, r=0.01 + x * math.tan(math.radians(15)), r_t=0.01, x_exit=float(x[-1]))
    monkeypatch.setattr(sl.sep, "separation_location", lambda *a: SimpleNamespace(separated=True, x_sep=0.0))
    monkeypatch.setattr(sl.sep, "wall_pressure_ratio", lambda a, g: 0.0)
    assert sl.side_load_ceiling(c, 1e6, 101325.0, 1.2) == pytest.approx(101325.0 * 2 * 0.015 * 0.0373205, rel=1e-5)


def test_side_load_against_every_held_reading():
    """The ceiling lies above all eight readings of these three small nozzles. The screen lies below seven of them, which is why it is not the load."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    from validate_nozzle_sideload import readings
    rows = readings(write=False)
    assert len(rows) == 8 and all(float(r["measured_over_ceiling"]) < 0.25 for r in rows)
    assert sum(float(r["measured_over_screen"]) > 1 for r in rows) == 7


def test_the_ceiling_against_a_fourth_nozzle():
    """Thrust-optimised bell of NTRS 20120014182, moments about its strain gauges. Its Eq. (1) scales the printed moments to an ambient pressure of 1 atm. By hand for p_c/p_a = 50:
    602 / (50 / 9.2) = 110.8 N m against a ceiling of 362 to 435 N m at p_a = 932190 / 50 = 18644 Pa. The largest that pressures up to ambient can give, 479 N m, is not reached."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    from validate_nozzle_sideload import moments
    r = {x["pc_over_pa"]: x for x in moments(write=False)}
    assert float(r[50.0]["scale"]) == pytest.approx(5.435, abs=1e-3) and float(r[50.0]["measured_Nm"]) == pytest.approx(110.8, abs=0.1)
    want = {25.0: (0.27, 0.31), 30.0: (0.13, 0.15), 40.0: (0.13, 0.16), 50.0: (0.25, 0.31)}
    assert {q: (float(x["measured_over_ceiling_low"]), float(x["measured_over_ceiling_high"])) for q, x in r.items()} == want
    assert all(float(x["measured_Nm"]) < float(x["half_empty_Nm"]) for x in r.values())
    low = [float(x["measured_Nm"]) / float(x["screen_Nm"]) for x in r.values()]
    assert min(low) == pytest.approx(16, abs=0.6) and max(low) == pytest.approx(57, abs=0.6)
    assert "does not prove" in sl.CEILING_NOTE and "four small nozzles, which does not prove that it is a bound" in (ROOT / "bsep_sim/web/cae/js/stages.js").read_text(encoding="utf-8")


def test_side_load_over_a_start():
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    cfg = io.load(ROOT / "configs/demo_3kN_40bar.yaml")
    res = analyze(cfg, run_regen=False)
    r = sl.start_ramp(res.contour, 40e5, 101325.0, res.perf.gamma_chamber)
    c = [x["ceiling"] for x in r["rows"]]
    assert all(b <= a + 1e-9 for a, b in zip(c, c[1:])) and c[-1] == 0 and r["full_flow_pc"] == pytest.approx(16.2e5, rel=0.01)
    assert all(x["screen"] is None or x["screen"] <= x["ceiling"] + 1e-9 for x in r["rows"] if x["pc"] < 0.95 * r["full_flow_pc"])
