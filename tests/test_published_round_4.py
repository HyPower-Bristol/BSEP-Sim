# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Second copper chamber, roughness by print angle and the second equilibrium solver (docs/verification/copper-chamber-tests.md, roughness-by-angle.md, equilibrium-second-opinion.md)."""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bsep_sim.validation import registry as rg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_aerojet_nozzle as A  # noqa: E402
import check_equilibrium as E  # noqa: E402
import check_roughness_angle as R  # noqa: E402


def _check(name):
    return next(c for c in rg.REGISTRY if c.id == name).compute()


# --- Aerojet nozzle ---------------------------------------------------------------------------------------------------
def test_the_drawn_wall_has_the_printed_radii():
    c = A.analysis.analyze(A.io.load(A.CONFIG)).contour
    for r in A._rows("19920008277_calorimeter_axial_design_and_test112.csv"):
        x, want = float(r["dist_to_throat_in"]) * A.IN, float(r["wall_radius_in"]) * A.IN
        assert float(c.radius(x)) == pytest.approx(want, rel=0.035), r["circuit"]
    assert len(A.tests()) == 10 and A.tests()[0][3] == pytest.approx(0.5 * (40.6 + 45.7) * 1.6353e6, rel=1e-3)


def test_residuals_on_record():
    rows = A.compare()
    e = A.residuals(rows)
    kept = pd.read_csv(A.OUT, comment="#")
    assert kept[["test", "measured", "predicted"]].to_numpy(float) == pytest.approx(np.array([(t, q, p) for t, _, _, q, p in rows]), rel=1e-4)
    assert np.mean(e) == pytest.approx(-0.074, abs=0.003) and sum(v < 0 for v in e) == 8
    s, h, _ = _check("aerojet_nozzle")
    assert s == "VALIDATED-WITH-RESIDUAL" and "-7 % in the mean" in h and "unsafe" in h
    low = A.residuals(A.compare(eta=0.95))
    assert np.mean(low) < A.LIMIT[0]                                                                # said on the page: the assumption decides


def test_throat_flux_of_test_112_by_hand():
    """The numbers of the page: Bartz 1957 written out, D = 12.95 mm, G = 5930 kg/(m2 s), wall at 910 K, throat curvature 0.76 radii."""
    G = 0.7815 / (math.pi * 0.006477 ** 2)
    w, m = 910.0 / 3764.0, (1.1321 - 1.0) / 2.0
    sigma = 1.0 / ((0.5 * w * (1 + m) + 0.5) ** 0.68 * (1 + m) ** 0.12)
    h = 0.026 / 0.012954 ** 0.2 * 1.173e-4 ** 0.2 * 1941.0 / 0.670 ** 0.6 * G ** 0.8 * (2 / 0.76) ** 0.1 * sigma
    assert G == pytest.approx(5930, abs=5) and sigma == pytest.approx(1.360, abs=0.001) and h == pytest.approx(39170, rel=0.002)
    assert A.flux(1505 * A.PSI, 3.2) == pytest.approx(h * (3764.0 - 910.0), rel=0.003)
    assert A.gas(1505 * A.PSI, 3.2)[0].mdot / 0.45359237 == pytest.approx(1.7, abs=0.05)                    # the flow that the report states for 1500 psia


# --- roughness by angle -----------------------------------------------------------------------------------------------
def test_the_curves_fail_for_the_other_process_and_that_stays_on_record():
    rows = R.compare()
    q = [r["ratio"] for r in rows]
    assert len(rows) == 20 and R.verdict(rows) == (False, False) and (min(q), max(q)) == (pytest.approx(0.22, abs=0.01), pytest.approx(0.83, abs=0.01))
    assert pd.read_csv(R.OUT, comment="#").ratio.to_numpy() == pytest.approx(np.array(q), rel=1e-4)
    s, h, _ = _check("roughness_by_angle")
    assert s == "FAILED" and "powder bed IN718" in h


# --- second equilibrium solver ----------------------------------------------------------------------------------------
def test_thermodynamic_data_of_the_second_solver():
    """Heats of formation and entropies at 298.15 K, kJ/mol and J/(mol K), from the usual tables."""
    h, s = E.props(298.15)
    want = dict(H2O=(-241.8, 188.8), CO2=(-393.5, 213.8), CO=(-110.5, 197.7), O2=(0.0, 205.1), H2=(0.0, 130.7), N2=(0.0, 191.6))
    for k, (a, b) in want.items():
        i = E.NAMES.index(k)
        assert h[i] * E.R * 0.29815 == pytest.approx(a, abs=0.2) and s[i] * E.R == pytest.approx(b, abs=0.2), k


def test_second_solver_by_hand():
    """Hydrogen and oxygen atoms at 3000 K and 1 bar: the constant of H2 = 2 H from the Gibbs energies, and the balance of the elements."""
    m = E.Mix(dict(H=2.0))
    n, *_ = m.at(3000.0, 1e5)
    x = dict(zip([E.NAMES[i] for i in m.use], n / n.sum()))
    h, s = E.props(3000.0)
    g = h - s
    K = math.exp(-(2 * g[E.NAMES.index("H")] - g[E.NAMES.index("H2")]))
    assert x["H"] ** 2 / x["H2"] * 1e5 / E.P0 == pytest.approx(K, rel=1e-8) and n @ m.A[:, 0] == pytest.approx(2.0)
    b, h0 = E.reactants("LOX", "IPA", 1.5)
    mix, T, ent, _ = E.chamber(b, h0, 40e5)
    n, h1, s1, _ = mix.at(T, 40e5)
    assert h1 == pytest.approx(h0, abs=1.0) and mix.A.T @ n == pytest.approx(mix.b, rel=1e-9) and sum(b[e] * E.MASS[e] for e in b) == pytest.approx(1.0)


def test_cea_agrees_with_the_second_solver():
    a, b = E.pairs(), E.water()
    assert len(a) == 6 and len(b) == 10 and all(r["inside"] for r in a + b)
    assert max(abs(r["cstar_error"]) for r in a + b) < 5e-4 and max(abs(r["T_error"]) for r in a + b) < 1.3e-3
    for rows, f in ((a, "equilibrium_pairs.csv"), (b, "equilibrium_water.csv")):
        assert pd.read_csv(E.OUT / f, comment="#").cstar_second.to_numpy() == pytest.approx(np.array([r["cstar_second"] for r in rows]), rel=1e-6)
    s, h, _ = _check("equilibrium")
    assert s == "CROSS-CHECKED" and "limit 0.5 %" in h


def test_water_heats_a_fuel_rich_gas_at_a_fixed_mixture_ratio():
    """The sentence on the propellant page, both ways."""
    r = {(q["fuel"], q["water"]): q for q in E.water()}
    assert r["IPA", 0.3]["T"] > r["IPA", 0.0]["T"] + 300 and r["ETHANOL", 0.3]["T"] > r["ETHANOL", 0.0]["T"]
    f = lambda w: E.cstar(*E.reactants("LOX", "IPA", E.best(lambda x: E.cstar(*E.reactants("LOX", "IPA", x, water=w), 40e5)[0], 0.8, 2.5), water=w), 40e5)[1]          # noqa: E731
    assert f(0.0) == pytest.approx(3341, abs=8) and f(0.3) == pytest.approx(3146, abs=8)
