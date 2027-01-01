# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent checks of the survival screens: channel fault, coating, axial conduction, IPA decomposition (docs/models/heat-survival-screens.md)."""
import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from scipy.integrate import quad

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import axial, decomposition
from bsep_sim.validation import handcalc as H

ROOT = Path(__file__).resolve().parents[1]


def rows(**top):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector=None, **top)
    d["cooling"][0]["n_stations"] = 60
    res = analysis.analyze(EngineConfig.model_validate(d), ipa_table=True)          # tabulated IPA: the fault what-if runs about fifteen marches
    assert not getattr(res, "handcalc_skipped", [])
    return res, [r for r in H.engine_checks(res) if r.sim == "Survival options"]


@pytest.mark.parametrize("loss", [0.2, 0.4])
def test_starved_channel_by_hand(loss):
    res, r = rows(channel_fault=dict(flow_loss=[loss]))
    got = {c.quantity.split(" (")[0]: c for c in r}
    assert set(got) == {"Flow of the starved channel over the mean", "Hottest wall of the starved channel", "Coolant temperature rise of the starved channel"}
    assert got["Flow of the starved channel over the mean"].hand == pytest.approx(24 * (1 - loss) / (24 - loss), rel=2e-3)
    assert all(c.status != "does not line up" for c in r) and got["Hottest wall of the starved channel"].status == "lines up", [(c.quantity, c.ratio) for c in r]
    assert res.fault_rows[1]["faulty"]["T_wg_max"] > res.summary["T_wg_max"] + 20.0


@pytest.mark.parametrize("t,k", [(50e-6, 0.9), (200e-6, 1.5)])
def test_coated_wall_by_hand(t, k):
    res, r = rows(coating=dict(thickness=t, conductivity=k))
    got = {c.quantity.split(",")[0]: c for c in r}
    for n in ("Metal hot face under the coating", "Coating surface temperature from the same series"):
        assert got[n].status == "lines up", (n, got[n].ratio)


def test_axial_conduction_against_the_exact_cosine():
    """T1 = T0 + a cos(w s) between two nodes of the cosine's zero: d = -a (w lam)^2/(1 + (w lam)^2) cos(w s)."""
    lam, w, a = 1.2e-3, 2 * math.pi / 0.016, 150.0
    s = np.linspace(-0.004, 0.004, 801)                       # quarter waves either side, so d = 0 at both ends
    kt = np.full_like(s, 0.012)
    d, l_ = axial.solve(s, 900.0 + a * np.cos(w * s), kt, kt / lam ** 2)
    m = (w * lam) ** 2
    assert l_[0] == pytest.approx(lam) and d[1:-1] == pytest.approx((-a * m / (1 + m) * np.cos(w * s))[1:-1], rel=1e-3, abs=1e-6)


def test_decomposition_against_quadrature():
    """A stream that warms from 600 K to 800 K in 20 ms: adaptive quadrature of the rate law against the station sum."""
    T = lambda t: 600.0 + 1e4 * t          # noqa: E731
    want = 1 - math.exp(-quad(lambda t: 10 ** (14.0 - 57700.0 / (2.303 * 1.9872 * T(t))), 0.0, 0.02, epsabs=0, epsrel=1e-10)[0])
    t = np.linspace(0.0, 0.02, 121)
    assert decomposition.exposure(np.diff(t), T(t))["trenwith_H2_acetone"] == pytest.approx(want, rel=2e-3)
