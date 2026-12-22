# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Aerodynamics: Barrowman/Niskanen analytic limits and the held-out wind-tunnel CP regression lock."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from bsep_sim.flight import aero  # noqa: E402

D, R = 0.1, 0.05


def test_cone_normal_force_slope_and_cp():
    # Barrowman 1967 Eq 3-1/3-2 for a cone: CNa = 2, xcp = 2/3 L
    veh = aero.Vehicle([aero.make_nose(0.0, 0.3, R, "cone")], [])
    sa = aero.static_aero(veh, 0.2, 0.0)
    assert sa.cn_alpha == pytest.approx(2.0, rel=1e-9)
    assert sa.x_cp == pytest.approx(0.2, rel=1e-6)


def test_ogive_cp_and_volume():
    # tangent ogive volume vs closed form: V = pi (L^3 rho^2 ... ) numerically via the profile
    ln = 0.4
    nose = aero.make_nose(0.0, ln, R, "tangent_ogive")
    rho = (R ** 2 + ln ** 2) / (2 * R)
    x = np.linspace(0, ln, 20001)
    r = np.sqrt(rho ** 2 - (ln - x) ** 2) + R - rho
    assert nose.volume() == pytest.approx(np.trapezoid(math.pi * r ** 2, x), rel=1e-6)
    sa = aero.static_aero(aero.Vehicle([nose], []), 0.2, 0.0)
    assert sa.cn_alpha == pytest.approx(2.0, rel=1e-9)
    assert 0.40 * ln < sa.x_cp < 0.55 * ln                      # ogive CP at about 0.466 L


def test_fin_slope_matches_barrowman_eq_3_12_with_niskanen_interference():
    cr, ct, s, sweep_x = 0.2, 0.08, 0.1, 0.1
    nose = aero.make_nose(0.0, 0.4, R, "cone")
    cyl = aero.Cylinder(0.4, 1.6, R)
    fins = aero.FinSet(4, cr, ct, s, sweep_x, 1.8, 0.004, "rounded")
    veh = aero.Vehicle([nose, cyl], [fins])
    sa = aero.static_aero(veh, 0.0, 0.0)
    ell = math.hypot(s, sweep_x + 0.5 * (ct - cr))               # mid-chord line length
    Kt = 1.0 + R / (s + R)                                       # Niskanen Eq 3.56
    expected = Kt * 4 * 4 * (s / D) ** 2 / (1 + math.sqrt(1 + (2 * ell / (cr + ct)) ** 2))
    assert sa.fin_cna == pytest.approx(expected, rel=1e-9)
    assert sa.body_cna == pytest.approx(2.0, rel=1e-9)


def test_stability_ordering_and_guards():
    veh = aero.Vehicle([aero.make_nose(0.0, 0.3, R, "cone"), aero.Cylinder(0.3, 1.0, R)],
                       [aero.FinSet(3, 0.15, 0.05, 0.08, 0.1, 1.15, 0.003, "rounded")])
    assert aero.static_aero(veh, 0.3, 0.0).x_cp > 0.9           # fins pull CP aft
    with pytest.raises(aero.ValidityError):
        aero.static_aero(veh, 1.0, 0.0)                          # transonic gap refused by default
    sa = aero.static_aero(veh, 1.0, 0.0, allow_transonic=True)
    assert sa.transonic_interpolated


def test_supersonic_fin_slope_approaches_ackeret():
    # high-aspect-ratio, thin: Busemann first order 4/sqrt(M^2-1) per unit planform for a rectangular wing
    k1 = aero.busemann_K(2.0)[0]
    assert k1 == pytest.approx(2.0 / math.sqrt(3.0), rel=1e-12)    # K1 = 2/sqrt(M^2-1): Ackeret lift slope 4/sqrt(M^2-1)


def test_skin_friction_and_drag_breakdown():
    # smooth turbulent, incompressible [N13 3.78]: Cf = 1/(1.5 ln Re - 5.6)^2
    assert aero.cf_flat_plate(1e7, 0.0, 0.0, "niskanen") == pytest.approx(1.0 / (1.5 * math.log(1e7) - 5.6) ** 2, rel=1e-12)
    veh = aero.Vehicle([aero.make_nose(0.0, 0.4, R, "tangent_ogive"), aero.Cylinder(0.4, 1.6, R)], [])
    db = aero.drag_coefficient(veh, 0.3, 3e6, powered=False)
    dp = aero.drag_coefficient(veh, 0.3, 3e6, powered=True)
    assert db.base > 0 and dp.base == pytest.approx(db.base)    # no exit area given: base unchanged
    assert db.total == pytest.approx(db.total_without_base + db.base)


@pytest.mark.needs_data
def test_arcas_heldout_regression_lock():
    # statistics of the held-out wind-tunnel comparison (docs/models/flight.md); locks the implementation, not a claim
    import validate_flight_aero as v
    rows = v.run(write=False)
    s = {(q, r): (n, bias, mx) for q, r, n, bias, mx, *_ in v.summarize(rows)}
    n, bias, mx = s[("xcp_pct", "supersonic")]
    assert n == 12 and mx < 5.0                                  # percent of body length
    n, bias, mx = s[("xcp_pct", "subsonic_valid")]
    assert n == 8 and mx < 8.0
