# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Throat Cd: series verification against the independent symbolic derivation CSV, Tang-Fenn deficit against the
extractor's computed values, guards, and a regression lock on the scoring (docs/models/nozzle-discharge.md)."""
import csv
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from bsep_sim.nozzle import discharge as d  # noqa: E402

NOZ = ROOT / "data" / "extracted" / "nozzle"


def _rows(name):
    return list(csv.DictReader(l for l in open(NOZ / name, encoding="utf-8") if not l.startswith("#")))


@pytest.mark.needs_data
def test_series_match_symbolic_derivation_table():
    # cd_series_derivation_check.csv: sympy-derived coefficients and the printed forms, 6 printed digits
    for r in _rows("cd_series_derivation_check.csv"):
        g, R = float(r["gamma"]), float(r["R"])
        assert d.cd_hall1962_eq92(R, g) == pytest.approx(float(r["hall92"]), abs=2e-6)
        assert d.cd_kl1969_eq13(R, g) == pytest.approx(float(r["kl13"]), abs=2e-6)
        assert d.cd_kl1969_eq14(R, g) == pytest.approx(float(r["kl14"]), abs=2e-6)
        assert d.cd_derived_1overR(R, g) == pytest.approx(float(r["derived_R"]), abs=2e-6)
        if R >= d.R_MIN:
            assert d.cd_inviscid_toroidal(R, g) == pytest.approx(float(r["derived_toroidal"]), abs=2e-6)


def test_toroidal_is_reexpansion_of_1overR_series():
    # (1/R) and 1/(1+R) forms are the same function to O(R^-4): their difference falls as R^-5
    g = 1.4
    d1 = abs(d.cd_derived_1overR(20.0, g) - d.cd_inviscid_toroidal(20.0, g))
    d2 = abs(d.cd_derived_1overR(40.0, g) - d.cd_inviscid_toroidal(40.0, g))
    assert d1 / d2 == pytest.approx(32.0, rel=0.15)
    assert d.cd_inviscid_toroidal(1e4, 1.4) == pytest.approx(1.0, abs=1e-8)
    # leading term: 1 - Cd -> (g+1)/(96 R^2)
    R = 200.0
    assert (1 - d.cd_inviscid_toroidal(R, 1.4)) * R * R == pytest.approx(2.4 / 96.0, rel=0.02)


def test_declared_anchors_reproduced():
    # Kliegel-Levine Table 1: theory C_D 0.982 at R = 0.625 (gamma 1.4); Cuffel measured 0.985
    assert d.cd_kl1969_eq14(0.625, 1.4) == pytest.approx(0.982, abs=5e-4)
    assert d.cd_inviscid_toroidal(0.625, 1.4) == pytest.approx(0.9826, abs=5e-4)
    # Hall Table: gamma 1.35, R = 2, JPL form 0.9943 quoted in the survey
    assert d.cd_hall1962_eq92(2.0, 1.35) == pytest.approx(0.9943, abs=5e-4)


@pytest.mark.needs_data
def test_tang_fenn_deficit_against_extractor_values_and_leading_coefficient():
    # The extractor column adds the Re^-1 term where the printed Eq 1 (page image, PDF p1) subtracts it from the deficit
    # (Cd = 1 - A Re^-1/2 + B Re^-1): the two differ by 2B/Re. This module follows the printed sign.
    for r in _rows("cd_model_comparison_unscored_viscous_regime.csv"):
        g, re = float(r["gamma"]), float(r["Re_star_D"])
        if re < d.RE_STAR_MIN:
            continue
        got = d.viscous_deficit_tang_fenn(re, g)
        theirs = float(r["tang_fenn_eq1_viscous_deficit_computed"])
        a = ((g + 1) / 2) ** 0.75 * (8 * (9 - 4 * math.sqrt(6)) / (3 * (g + 1)) + 4 * math.sqrt(6) / 3)
        b = 2 * math.sqrt(2) / 3 * (g - 1) * (g + 2) / math.sqrt(g + 1)
        assert theirs == pytest.approx(a / math.sqrt(re) + b / re, abs=6e-5)     # extractor used +B/Re
        assert got == pytest.approx(a / math.sqrt(re) - b / re, rel=1e-12)       # printed sign
        assert theirs - got == pytest.approx(2 * b / re, abs=1e-4)
    # leading coefficient of Re*^-1/2: 2.727 (gamma 1.4), 3.062 (gamma 1.67) (Tang-Fenn survey, Emanuel Table 1)
    for g, a in ((1.4, 2.727), (5 / 3, 3.062)):
        assert d.viscous_deficit_tang_fenn(3.4e4, g, True) * math.sqrt(3.4e4) == pytest.approx(a, rel=0.02)
        assert d.viscous_deficit_tang_fenn(1e12, g, True) * 1e6 == pytest.approx(a, rel=5e-4)


def test_guards():
    with pytest.raises(ValueError):
        d.cd_inviscid_toroidal(0.5, 1.4)
    with pytest.raises(ValueError):
        d.cd_inviscid_toroidal(2.0, 1.0)
    with pytest.raises(ValueError):
        d.viscous_deficit_tang_fenn(150.0, 1.4)
    with pytest.raises(ValueError):
        d.viscous_deficit_tang_fenn(1e6, 1.4)
    with pytest.raises(ValueError):
        d.cd_throat(2.0, 1.4, re_d_sonic=1e7)
    with pytest.raises(ValueError):
        d.reynolds_star(-1.0, 1.0)


def test_status_bands_follow_master_plan():
    assert d.cd_throat(2.0, 1.4).status == "MEASURED-BAND"
    assert d.cd_throat(3.0, 1.4).status == "MEASURED-BAND"
    assert d.cd_throat(0.625, 1.4).status == "ANCHOR"
    c = d.cd_throat(1.2, 1.4)
    assert c.status == "UNVALIDATED"
    lo, hi = c.printed_forms_range
    assert hi - lo > 0.01 and c.cd_inviscid == pytest.approx(d.cd_inviscid_toroidal(1.2, 1.4))
    # spread of the three printed forms: 0.002 at R = 2 (MASTER_PLAN), ~0.025 at R = 1
    lo2, hi2 = d.cd_throat(2.0, 1.4).printed_forms_range
    assert hi2 - lo2 == pytest.approx(0.002, abs=0.0006)
    lo1, hi1 = d.cd_throat(1.0, 1.4).printed_forms_range
    assert hi1 - lo1 == pytest.approx(0.042, abs=0.005)


def test_cd_throat_combines_deficits_and_flags_extrapolation():
    c = d.cd_throat(2.0, 1.4, re_d_sonic=2e4 * math.sqrt(2.0))        # Re* = 2e4, inside the tested range
    assert c.re_star == pytest.approx(2e4)
    assert c.cd == pytest.approx(c.cd_inviscid - d.viscous_deficit_tang_fenn(2e4, 1.4))
    e = d.cd_throat(2.0, 1.4, re_d_sonic=1e7, allow_extrapolation=True)
    assert "extrapolated" in e.note and e.cd < e.cd_inviscid


def test_sonic_reynolds_identity():
    p0, t0, g, rg, dd, mu = 70e5, 3500.0, 1.2, 380.0, 0.02, 9e-5
    rho0 = p0 / (rg * t0)
    rho_star = rho0 * (2 / (g + 1)) ** (1 / (g - 1))
    u_star = math.sqrt(2 * g * rg * t0 / (g + 1))
    assert d.sonic_reynolds(p0, t0, g, rg, dd, mu) == pytest.approx(rho_star * u_star * dd / mu, rel=1e-12)


@pytest.mark.needs_data
def test_scores_locked():
    import validate_nozzle_discharge as v
    rows = v.run(write=False)
    assert v.run.excluded_below_re200 == 3 and len(rows) == 62
    dec = v.stats([r for r in rows if r["set"] == "declared"], "cd_combined")
    assert (round(dec["aad"], 4), round(dec["bias"], 4)) == (0.0039, 0.0014)
    assert round(dec["lo"], 4) == -0.0038 and round(dec["hi"], 4) == 0.0073
    sup = v.stats([r for r in rows if r["set"] == "supplementary"], "cd_combined")
    assert (round(sup["lo"], 4), round(sup["hi"], 4)) == (0.0040, 0.0062)
    tf = [r for r in rows if r["set"] == "tang_fenn"]
    assert round(v.stats(tf, "cd_combined")["bias"], 4) == -0.0160
    assert round(v.stats(tf, "cd_viscous_only")["aad"], 4) == 0.0090
