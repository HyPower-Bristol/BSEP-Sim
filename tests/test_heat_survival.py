# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hot-gas roughness, channel fault (manifold per-branch), axial conduction screen, IPA decomposition, TBC: unit checks against
hand numbers and a small demo engine run with the options on; defaults must change nothing."""
import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from pydantic import ValidationError

from bsep_sim.engine.config import EngineConfig, GasRoughness
from bsep_sim.heat import axial, decomposition, manifold as mf, roughness as rg

ROOT = Path(__file__).resolve().parents[1]


def test_flack_schultz_eq27_and_ra():
    assert rg.ks_from_flack_schultz(10e-6) == pytest.approx(44.3e-6)
    assert rg.ks_from_flack_schultz(10e-6, 1.0) == pytest.approx(4.43 * 10e-6 * 2 ** 1.37)
    assert rg.k_rms_from_ra(1.0) == pytest.approx(1.2533, abs=1e-4)
    with pytest.raises(ValueError):
        rg.ks_from_flack_schultz(1e-6, -1.0)


def test_norris_ratio_hand_numbers():
    # Throat case: Re_D 6.5e5, D 16.4 mm, Pr 0.64, ks 25 um. Hand: Haaland f
    re, d, ks, pr = 6.5e5, 0.0164, 25e-6, 0.64
    f = lambda e: (-1.8 * math.log10((e / 3.7) ** 1.11 + 6.9 / re)) ** -2
    hand = (f(ks / d) / f(0.0)) ** (0.68 * pr ** 0.215)
    F, ksp, _ = rg.ratio(re, ks, d, pr)
    assert F == pytest.approx(hand, rel=0.02)
    assert ksp == pytest.approx(ks * math.sqrt(f(ks / d) / 8) * re / d, rel=0.02)


def test_smooth_limits_and_cap():
    assert rg.ratio(6.5e5, 0.0, 0.0164, 0.64)[0] == 1.0
    assert rg.ratio(6.5e5, 1e-6, 0.0164, 0.64)[0] == 1.0                      # ks+ ~ 2 < 5
    assert rg.ratio(6.5e5, 10e-6, 0.0164, 0.64, "boldman_20")[0] == 1.0       # ks+ 17.8 < 20
    assert rg.ratio(6.5e5, 10e-6, 0.0164, 0.64, "nikuradse_5")[0] > 1.2
    big = rg.ratio(1e6, 0.8e-3, 0.0164, 0.64)
    assert big[2] > 4 and big[0] == pytest.approx(4 ** (0.68 * 0.64 ** 0.215))


def test_rough_gas_scales_q_and_finished_region():
    class G:
        mu0, pr0, g = 9.3e-5, 0.64, 3700.0

        class contour:
            r_t = 0.0082
            radius = staticmethod(lambda x: 0.0082 + abs(x))

        def q(self, x, t):
            return 1e6, None

        def t_drive(self, x):
            return 3000.0
    r = rg.RoughGas(G(), 25e-6, finished=(-0.01, 0.0))
    assert r.q(0.0, 1000.0)[0] == 1e6                                         # finished: smooth
    assert rg.RoughGas(G(), 25e-6).q(0.0, 1000.0)[0] > 1.1e6 and r.ks_at(0.02) == 25e-6
    assert r.t_drive(0.0) == 3000.0 and r.mu0 == 9.3e-5
    with pytest.raises(ValueError):
        rg.RoughGas(G(), 1e-6, smooth_below="x")


def test_config_validation():
    assert GasRoughness(ra=1e-5).ks is None
    with pytest.raises(ValidationError):
        GasRoughness()
    with pytest.raises(ValidationError):
        GasRoughness(ks=1e-5, ra=1e-5)
    with pytest.raises(ValidationError):
        GasRoughness(ks=1e-5, finished_from=-0.01)
    d = yaml.safe_load(open(ROOT / "configs/demo_3kN_40bar.yaml", encoding="utf-8"))
    for k in ("coating", "channel_fault", "screens"):
        assert k not in d
    d["gas_side"]["roughness"] = {"ra": 1.0e-5, "finished_from": "injector", "finished_to": 0.02}
    assert EngineConfig.model_validate(d).gas_side.roughness.finished_from == "injector"
    d["gas_side"].pop("roughness")
    cfg = EngineConfig.model_validate(d)
    assert cfg.coating is None and cfg.channel_fault is None and cfg.screens is None and cfg.gas_side.roughness is None
    with pytest.raises(ValidationError):
        EngineConfig.model_validate({**d, "coating": {"thickness": 1e-4, "conductivity": 1.0, "bond_thickness": 1e-5}})
    with pytest.raises(ValidationError):
        EngineConfig.model_validate({**d, "channel_fault": {"flow_loss": [1.0]}})


def test_axial_local_limit_and_sign():
    s = np.linspace(0, 0.04, 401)
    T1 = 1000.0 + 200.0 * np.exp(-((s - 0.02) / 0.004) ** 2)
    kt, B = np.full_like(s, 11 * 0.8e-3), np.full_like(s, 2e4)
    d, lam = axial.solve(s, T1, kt, B)
    assert d.min() < 0 and abs(d[0]) < 1e-6 and abs(d[-1]) < 1e-6
    T2 = np.gradient(np.gradient(T1, s), s)
    local = lam[200] ** 2 * T2[200]                                           # lam^2 T1'' at the peak
    assert local < d[200] < 0                                                 # BVP reduction is smaller than the local limit
    # wide peak: local limit is approached
    T1w = 1000.0 + 200.0 * np.exp(-((s - 0.02) / 0.02) ** 2 * 1.0)
    dw, _ = axial.solve(s, T1w, kt, B)
    Tw2 = np.gradient(np.gradient(T1w, s), s)
    assert dw[200] == pytest.approx(lam[200] ** 2 * Tw2[200], rel=0.15)
    # no curvature, no change
    assert np.allclose(axial.solve(s, np.full_like(s, 900.0), kt, B)[0], 0.0)


def test_decomposition_laws_match_held_table():
    # held: Trenwith 1975 log10 k = 14.0 - 57700/theta; at 745 K k = 1.1933e-3
    assert float(decomposition.k_trenwith_h2(745.0)) == pytest.approx(1.1932738e-3, rel=1e-6)
    assert float(decomposition.k_heyne_dehyd(1000.0)) == pytest.approx(8.52e6 * 1000 ** 2.12 * math.exp(-30.667), rel=1e-12)
    X = decomposition.exposure(np.array([10.0]), np.array([745.0, 745.0]))
    assert X["trenwith_H2_acetone"] == pytest.approx(1 - math.exp(-1.1932738e-3 * 10), rel=1e-6)
    assert decomposition.exposure(np.array([1.0]), np.array([400.0, 400.0]))["heyne_dehydration"] < 1e-15


def _ring():
    return mf.Ring(area=1.0, dh=1.0, radius=0.05, rho=800.0, mu=1e-3, n_ports=1, gamma=0.0)


def test_distribute_per_branch_characteristic_conserves_mass_and_starves_one():
    base = lambda m: 2e5 * (m / 0.03) ** 1.8
    r0 = mf.distribute(9, 0.27, _ring(), _ring(), base, 5e-6, 800.0, 0.0, 0.0)
    assert np.allclose(r0.m, 0.03, rtol=1e-4)
    worse = lambda m: base(m) * 1.5
    r = mf.distribute(9, 0.27, _ring(), _ring(), base, 5e-6, 800.0, 0.0, 0.0, dp_channels=[worse] + [base] * 8)
    assert r.m.sum() == pytest.approx(0.27, rel=1e-8)
    assert r.m[0] < 0.03 < r.m[1:].min() * 1.001
    # common dp: 1.5 (m0/m1)^1.8 = 1  ->  m0/m1 = 1.5^(-1/1.8)
    assert r.m[0] / r.m[1] == pytest.approx(1.5 ** (-1 / 1.8), rel=2e-3)


@pytest.fixture(scope="module")
def demo_options():
    from bsep_sim.engine.analysis import analyze
    d = yaml.safe_load(open(ROOT / "configs/demo_3kN_40bar.yaml", encoding="utf-8"))
    d["cooling"][0]["n_stations"] = 40
    d.pop("transient", None)
    d["gas_side"].pop("roughness", None)                # off = no option at all (the design itself carries a finished wall)
    off = analyze(EngineConfig.model_validate(d), ipa_table=True)
    d["cooling"][0]["n_stations"] = 150                 # the axial screen needs the throat curvature resolved
    d["gas_side"]["roughness"] = {"ks": 25e-6}
    d["coating"] = {"thickness": 50e-6, "conductivity": 0.8, "bond_thickness": 25e-6, "bond_conductivity": 5.0, "bond_T_limit": 900.0}
    d["screens"] = {"axial_conduction": True, "ipa_decomposition": True}
    on = analyze(EngineConfig.model_validate(d), ipa_table=True)
    return off, on


def test_options_default_off_adds_nothing(demo_options):
    off, _ = demo_options
    assert not any(k.startswith(("gas_rough", "axial", "ipa_decomp", "tbc", "fault")) for k in off.summary)
    assert not any(w in f for f in off.flags for w in ("WALL ROUGHNESS", "TBC", "AXIAL", "decomposition exposure"))
    assert off.rough_gas is None and off.coating_gas is None


def test_options_on_report(demo_options):
    off, on = demo_options
    s = on.summary
    assert s["gas_rough_F_throat"] == pytest.approx(on.rough_gas.factor(0.0)[0]) and s["gas_rough_F_throat"] > 1.3
    assert s["axial_throat_peak_drop"] > 0 and s["axial_peak_drop"] >= -1e-6
    assert 0 <= s["ipa_decomp_conv_bulk"] < s["ipa_decomp_conv_wall_film"] < 1
    assert s["tbc_T_bond_max"] > on.summary["T_wg_max"] - 1e-9 and s["tbc_T_surface_max"] > s["tbc_T_bond_max"]
    txt = " | ".join(on.flags)
    for w in ("GAS WALL ROUGHNESS", "UNVALIDATED for combustion gas", "NO coking or decomposition wall limit is held", "TBC bond-line temperature"):
        assert w in txt
    assert "above the user limit 900" in txt


def test_handcalc_rows_line_up(demo_options):
    from bsep_sim.validation import handcalc as H
    rows = [c for c in H.engine_checks(demo_options[1]) if c.sim == "Survival options"]
    assert len(rows) >= 5
    assert all(c.status != "does not line up" for c in rows) and sum(c.status == "lines up" for c in rows) >= 4, [(c.quantity, c.ratio, c.status) for c in rows]


def test_channel_fault_through_analyze_and_function():
    from bsep_sim.engine.analysis import analyze
    d = yaml.safe_load(open(ROOT / "configs/demo_3kN_40bar.yaml", encoding="utf-8"))
    d["cooling"][0]["n_stations"] = 40
    d.pop("transient", None)
    d["channel_fault"] = {"flow_loss": [0.25]}
    n_ch = d["cooling"][0]["n_channels"]
    res = analyze(EngineConfig.model_validate(d), ipa_table=True)
    rows = res.fault_rows
    assert rows[0]["case"] == "healthy" and rows[0]["faulty"]["T_wg_max"] == pytest.approx(res.summary["T_wg_max"], abs=1e-6)
    r = rows[1]
    assert r["m_faulty_over_nom"] / r["m_others_over_nom"] == pytest.approx(0.75, rel=1e-3)      # flow loss definition
    assert (r["m_faulty_over_nom"] + (n_ch - 1) * r["m_others_over_nom"]) / n_ch == pytest.approx(1.0, rel=1e-6)   # mass conserved
    assert r["others"]["T_out"] <= rows[0]["faulty"]["T_out"] + 1e-6 and "fault_worst_T_wg_max" in res.summary
    assert any("CHANNEL FAULT what-if" in f for f in res.flags)
