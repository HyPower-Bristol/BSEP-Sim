# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""IPA transport (Chung et al. 1988 + Scalabrin-Stringari density): implementation verification and a
regression lock on the held-out validation statistics (docs/models/props-ipa-transport.md)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from bsep_sim.props import ipa, ipa_transport as tr  # noqa: E402


def test_chung_reproduces_paper_aad_on_reference_fluids():
    import verify_chung
    # (n, AAD mu, paper AAD mu, n, AAD k, paper AAD k); a transcription error in Tables II/IV gives
    # deviations of tens of percent, far beyond the paper's own AAD + 2 points
    for name, (n, a_mu, p_mu, nk, a_k, p_k) in verify_chung.run().items():
        assert n > 80 and nk > 80, name
        assert a_mu < p_mu + 2.0, (name, a_mu, p_mu)
        assert a_k < p_k + 2.0, (name, a_k, p_k)


@pytest.mark.parametrize("T", [300.0, 450.0, 600.0])
def test_cv_ideal_matches_eos_dilute_limit(T):
    assert tr.cv_ideal(T) == pytest.approx(ipa.state_Trho(T, 1e-3).cv * ipa.M, rel=1e-6)


def test_dilute_limit_reduces_to_eq6():
    T = 450.0
    eta = tr.viscosity_Trho(T, 1e-6)
    assert eta == pytest.approx(0.1 * tr.chung.eta0(tr.FLUID, T), rel=1e-5)


def test_validity_guard():
    with pytest.raises(ValueError):
        tr.viscosity(300.0, 60e6)
    with pytest.raises(ValueError):
        tr.conductivity(650.0, 10e6)


@pytest.mark.needs_data
def test_validation_statistics_locked():
    import validate_ipa_transport as v
    s = {(r["property"], r["source"], r["region"]): r for r in v.summary(v.run(write=False))}
    expect = {  # AAD %, bias % (base inputs)
        ("viscosity", "Moreau2021 T8", "EOS range"): (14.04, -3.86),
        ("viscosity", "Kerscher2024 S3", "EOS range"): (7.96, -7.74),
        ("viscosity", "Kerscher2024 T3", "EOS range"): (22.30, -22.30),
        ("viscosity", "Kerscher2024 T4", "EOS range"): (6.03, -4.89),
        ("conductivity", "Ogiwara1982 T1", "EOS range"): (26.39, 26.39),
    }
    for k, (aad, bias) in expect.items():
        assert s[k]["AAD"] == pytest.approx(aad, abs=0.02), k
        assert s[k]["bias"] == pytest.approx(bias, abs=0.02), k


# --- PC-SAFT entropy-scaling viscosity (Lotgering-Lin et al. 2018) ---

def test_es_record_matches_primary_and_feos_file():
    # LL2018 SI Table S13 (A..D) and the PCP-SAFT parameter table (m, sigma, eps/k, kappa_AB, eps_AB/k, mu)
    import json
    from bsep_sim.props import ipa_transport as t
    rec = json.loads(t.LL2018_RECORD)
    assert rec["viscosity"] == [-0.8470, -1.0735, 0.2102, -0.0624]
    assert (rec["m"], rec["sigma"], rec["epsilon_k"], rec["mu"]) == (4.0249, 2.918, 198.5953, 1.6608)
    site = rec["association_sites"][0]
    assert (site["kappa_ab"], site["epsilon_k_ab"]) == (0.03, 1871.8788)
    path = Path(__file__).resolve().parents[1] / "data/external/feos-parameters/loetgeringlin2018.json"
    if path.exists():
        f = next(c for c in json.load(open(path, encoding="utf-8")) if c["identifier"]["name"] == "2-propanol")
        for k in ("m", "sigma", "epsilon_k", "mu", "viscosity", "molarweight"):
            assert f[k] == rec[k]


def test_es_guard_and_value():
    from bsep_sim.props import ipa_transport as t
    with pytest.raises(ValueError):
        t.viscosity_es(450.0, 8e6)
    # Kerscher 2024 S3: 303.28 K, 0.1 MPa, 1.7929 mPa s; LL2018 gives -1.2 % (locked)
    assert t.viscosity_es(303.28, 1e5) / 1.7929e-3 - 1 == pytest.approx(-0.012, abs=0.001)


@pytest.mark.needs_data
def test_es_heldout_statistics_locked():
    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import validate_ipa_viscosity_es as v
    data = v.run(write=False)
    x = np.array([d["dev_LL2018"] for d in data])
    assert x.size == 51
    assert 100 * np.mean(abs(x)) == pytest.approx(6.91, abs=0.01)
    assert (100 * x.min(), 100 * x.max()) == (pytest.approx(-17.54, abs=0.01), pytest.approx(7.89, abs=0.01))


def test_gc_conductivity_record_and_equations():
    t = tr
    import json, math
    import feos, si_units as si
    r = json.loads(t.gc_record())
    assert r["thermal_conductivity"] == pytest.approx([0.123889, -0.046502, 1.729278, 0.0152], abs=1e-6)
    assert r["m"] == pytest.approx(1.76900, abs=1e-5)
    # hand evaluation of Hopp 2019 Eqs 4-5 (Chapman-Enskog constant 0.083235 for sigma in A, M in g/mol)
    m, sig, ek, M = r["m"], r["sigma"], r["epsilon_k"], r["molarweight"]
    A, B, C, D = r["thermal_conductivity"]
    om = lambda x: (1.16145 * x ** -0.14874 + 0.52487 * math.exp(-0.77320 * x) + 2.16178 * math.exp(-2.43787 * x)
                    - 6.435e-4 * x ** 0.14874 * math.sin(18.0323 * x ** -0.76830 - 7.27371))
    T = 450.0
    st = feos.State(t._gc_eos(), temperature=T * si.KELVIN, pressure=8e6 * si.PASCAL)
    ss = st.molar_entropy(feos.Contributions.Residual) / (8.31446261815324 * si.JOULE / si.MOL / si.KELVIN) / m
    ts = T / ek / m
    lref = (0.083235 * math.sqrt(T * m / M) / sig ** 2 / om(T / ek)
            + math.exp(2 * ss) * m * m * sig ** 3 * ek * (-0.0167141 * ts + 0.0470581 * ts ** 2) * 1e-5)
    lam = lref * math.exp(A + B * ss + C * (1 - math.exp(ss)) + D * ss * ss)
    assert t.conductivity_gc(T, 8e6) == pytest.approx(lam, rel=1e-9)


@pytest.mark.needs_data
def test_gc_conductivity_guard_and_locked_scores():
    t = tr
    with pytest.raises(ValueError):
        t.conductivity_gc(300.0, 150e6)
    with pytest.raises(ValueError):
        t.conductivity_gc(510.0, 4.8e6)
    import importlib.util, pathlib
    spec = importlib.util.spec_from_file_location(
        "vgc", pathlib.Path(__file__).resolve().parents[1] / "tools/validate_ipa_conductivity_gc.py")
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    d = [r["dev_pct"] for r in v.run(write=False)]
    assert len(d) == 7 and min(d) == pytest.approx(-0.29, abs=0.01) and max(d) == pytest.approx(4.81, abs=0.01)


@pytest.mark.needs_data
def test_ethanol_cs_conductivity():
    t = tr
    assert t.conductivity_ethanol_cs(293.18, 101325.0) == pytest.approx(0.1336, rel=1e-12)
    with pytest.raises(ValueError):
        t.conductivity_ethanol_cs(400.0, 8e6)
    import importlib.util, pathlib
    spec = importlib.util.spec_from_file_location(
        "vgc2", pathlib.Path(__file__).resolve().parents[1] / "tools/validate_ipa_conductivity_gc.py")
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    d = [r["dev_eth_cs_pct"] for r in v.run(write=False) if not r["anchor"]]
    assert len(d) == 6 and max(map(abs, d)) < 2.0   # within Ogiwara's stated 2 % at every held-out point
    assert max(d) == pytest.approx(1.37, abs=0.01)
