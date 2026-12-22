# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import math
import sys
from pathlib import Path

import pytest

from bsep_sim.structures import life as L

PSI, INCH = 6894.757, 0.0254
ROOT = Path(__file__).resolve().parents[1]
GEO = dict(ell=0.0664 * INCH, two_H=0.035 * INCH, w=0.05 * INCH, dp=547 * PSI, alpha=9.5e-6 * 1.8,
           dT_lig=200 / 1.8, nu=0.3, eps_mismatch=9.5e-6 * 780, always_plastic=True)
NARLOY = L.LogLogCurve([10, 100, 4000, 5e5], [0.18, 0.059, 0.01, 0.001])


def test_mus_constants_hand_calc():
    Su, E, RA = 1304e6, 204.1e9, 100 * (1 - math.exp(-0.5))
    N = 1000.0
    D = 0.5
    expect = 3.5 * Su / E * N ** -0.12 + D ** 0.6 * N ** -0.6
    assert L.mus_strain_range(N, Su, E, RA) == pytest.approx(expect, rel=1e-12)
    assert L.mus_life(expect, Su, E, RA) == pytest.approx(N, rel=1e-6)


def test_mus_guards():
    with pytest.raises(ValueError):
        L.mus_strain_range(100, 1e9, 2e11, 100.0)
    with pytest.raises(ValueError):
        L.mus_life(1e-5, 1e9, 2e11, 30.0)


@pytest.mark.needs_data
def test_mus_in718_300K_heldout_band(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "tools"))
    import validate_structures_mus_in718 as v
    monkeypatch.setattr(v, "OUT", tmp_path / "residuals.csv")         # leave the committed table alone
    rows = v.main()
    r = [x["log10_ratio"] for x in rows if x["T_K"] == 300]
    assert len(r) == 12
    assert max(abs(x) for x in r) < 0.40          # observed -0.30 .. +0.35 (factor 2.2 either way)


def test_example_I_OFHC_appendix_A():
    Sy, E, Su = 9000 * PSI, 17e6 * PSI, 46000 * PSI
    n = L.strain_hardening_exponent(Su, Sy)
    assert n == pytest.approx(0.467, abs=1e-3)
    r = L.ligament_life(Sy_max=Sy, Sy_min=Sy, E=E, n=0.467, fatigue_curve=NARLOY, **GEO)
    assert r.d_eps_p1_prime == pytest.approx(0.00635, abs=2e-5)       # eq 21
    assert r.d_eps_p1_dprime == pytest.approx(0.00116, abs=1e-5)      # eq 29
    assert r.delta / INCH == pytest.approx(0.000294, rel=0.01)
    assert r.thinning_per_cycle / INCH == pytest.approx(0.0001263, rel=0.01)    # eq 18
    assert r.t_cr / INCH == pytest.approx(0.02194, rel=0.002)          # eq 46
    assert r.N_instability == pytest.approx(103, abs=1.0)
    assert r.N_T == pytest.approx(289, abs=1.0)                        # eq 57
    assert r.mode == "tensile_instability" and r.life_cycles == pytest.approx(103, abs=1.0)


def test_example_II_NARloy_appendix_A_and_program_listing():
    Sy, E = 30000 * PSI, 18e6 * PSI
    r = L.ligament_life(Sy_max=Sy, Sy_min=Sy, E=E, n=0.18, fatigue_curve=NARLOY, **GEO)
    assert r.d_eps_p1_prime == pytest.approx(0.004077, abs=1e-5)
    assert r.d_eps_p1_dprime == pytest.approx(0.000368, abs=5e-6)
    assert r.delta / INCH == pytest.approx(0.00015, rel=0.01)
    assert r.N_instability == pytest.approx(90, abs=1.0)
    assert r.N_T == pytest.approx(88, abs=0.5)
    assert r.mode == "fatigue"
    assert r.life_cycles == pytest.approx(835, abs=3.0)                # 88 + 747 printed
    assert r.N_fatigue_continued == pytest.approx(272, abs=2.0)        # printed "272 cycles"


def test_appendix_C_listing_rows():
    eps = 9.5e-6 * 780
    d = 0.00015 * INCH
    # (N, EEQVT %, NF, USEAGE) from the printed Appendix C output, PDF pp59-62
    printed = {1: (1.4880, 1751.3), 88: (2.2416, 747.28), 128: (2.7895, 474.39), 194: (4.1032, 212.72),
               260: (6.1902, 90.563)}
    for N, (e_pct, nf) in printed.items():
        tmin, tmax = L.ligament_thickness(N, GEO["two_H"], GEO["ell"], GEO["w"], d)
        e = L.effective_strain_min_section(eps, eps, 0.18, tmin, tmax)
        assert e * 100 == pytest.approx(e_pct, abs=2e-4 * 100 + 1e-3)
        assert NARLOY.life(e) == pytest.approx(nf, rel=2e-4)


def test_elastic_shakedown_branch_and_guards():
    Sy, E = 1.0e9, 170e9
    mism = 0.004                                    # below 2Sy/E = 0.0118
    r = L.ligament_life(ell=2e-3, two_H=0.8e-3, w=1.3e-3, dp=15e5, Sy_max=Sy, Sy_min=Sy, E=E, alpha=14e-6,
                        dT_lig=300.0, nu=0.3, n=0.07, eps_mismatch=mism, fatigue_curve=L.MUSCurve(1.1e9, E, 30.0))
    assert r.mode == "elastic_shakedown" and r.thinning_per_cycle == 0.0
    with pytest.raises(ValueError):
        NARLOY.life(1e-5)                            # below the curve span
    with pytest.raises(ValueError):
        L.strain_hardening_exponent(1e9, 1.1e9)


def test_ratcheting_pressure_monotone():
    Sy, E = 9000 * PSI, 17e6 * PSI
    lo = dict(GEO); lo["dp"] = 100 * PSI
    hi = dict(GEO); hi["dp"] = 1000 * PSI
    rl = L.ligament_life(Sy_max=Sy, Sy_min=Sy, E=E, n=0.467, fatigue_curve=NARLOY, **lo)
    rh = L.ligament_life(Sy_max=Sy, Sy_min=Sy, E=E, n=0.467, fatigue_curve=NARLOY, **hi)
    assert rh.delta > rl.delta and rh.N_instability < rl.N_instability


@pytest.mark.needs_data
def test_quentmeyer_comparison_runs_and_records_residuals(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "tools"))
    import validate_structures_porowski_cu as v
    monkeypatch.setattr(v, "OUT", tmp_path / "residuals.csv")         # leave the committed table alone
    rows, pred = v.main()
    assert len(rows) == 14                          # 11 OFHC + 3 NARloy-Z cylinders that failed
    assert pred["OFHC"].life_cycles == pytest.approx(103, abs=1.0)
    assert len(v.OUT.read_text(encoding="utf-8").splitlines()) > 14
