# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import numpy as np
import pytest

from bsep_sim.heat import manifold as mf

RHO, MU = 780.0, 2.0e-3


def ring(area, n_ports=1, gamma=0.0, **kw):
    return mf.Ring(area=area, dh=2 * math.sqrt(area / math.pi), radius=0.025, rho=RHO, mu=MU, n_ports=n_ports,
                   gamma=gamma, **kw)


def dp_lin(m):              # stiff channel: 4 bar at 0.035 kg/s, quadratic
    return 4e5 * (m / 0.035) * abs(m / 0.035)


def test_large_headers_give_uniform_flow():
    r = mf.distribute(9, 0.315, ring(1e-2), ring(1e-2), dp_lin, 4.5e-6, RHO, 0.5, 1.0)
    assert r.nonuniformity < 1e-4 and not r.flags


def test_symmetric_ports_symmetric_flow():
    # 8 channels, 2 inlet and 2 outlet ports on branch positions: the pattern repeats every 4 channels
    r = mf.distribute(8, 0.3, ring(4e-6, 2), ring(4e-6, 2), dp_lin, 4.5e-6, RHO, 0.5, 1.0)
    assert np.allclose(r.m[:4], r.m[4:], rtol=1e-8)
    assert r.m.sum() == pytest.approx(0.3, rel=1e-10)


def test_ring_walk_mirror_symmetry():
    # two branches at 0 and pi, port at pi/2: mirror symmetry -> equal branch-node pressures
    rg = ring(2e-5, 1, 1.0, port_offset=math.pi / 2)
    pb, pp = mf._walk(rg, 2, np.array([0.1, 0.1]), 0.2, True)
    assert pb[0] == pytest.approx(pb[1], rel=1e-9, abs=1e-6)


def test_smaller_header_more_maldistribution():
    nu = [mf.distribute(9, 0.315, ring(a), ring(a), dp_lin, 4.5e-6, RHO, 0.5, 1.0).nonuniformity
          for a in (40e-6, 20e-6, 10e-6)]
    assert nu[0] < nu[1] < nu[2]


def test_ring_input_checks():
    with pytest.raises(ValueError):
        ring(1e-5, gamma=1.5)
    with pytest.raises(ValueError):
        ring(1e-5, n_ports=0)


def test_exit_head_needs_k_out_one_against_a_static_outlet():
    """Large headers, one uniform branch flow: Bernoulli from a header at rest to a branch that ends at a fixed static pressure is
    dp_static = dp_channel + (1 + K_in) rho u^2/2, which the model gives with K_out = 1."""
    A, mt = 4.5e-6, 0.314
    q = (mt / 9 / A) ** 2 / (2 * RHO)
    level = lambda ko: -float(mf.distribute(9, mt, ring(1.0), ring(1.0), dp_lin, A, RHO, 0.5, ko).p_out.mean())   # noqa: E731
    assert level(1.0) == pytest.approx(dp_lin(mt / 9) + 1.5 * q, rel=1e-6)
    assert level(1.0) - level(0.0) == pytest.approx(q, rel=1e-6)


def test_manifold_cfd_hand_checks_are_explained():
    from bsep_sim.validation import handcalc as hc
    cs = hc.manifold_cfd_checks()
    assert len(cs) == 10 and not [c for c in cs if c.status == "does not line up"]
    bare = [c for c in cs if c.status == "explained difference"]
    assert [round(c.ratio, 3) for c in bare] == [0.956, 0.940]
    full = [c for c in cs if c.quantity.startswith("Stub loss with entry")]
    assert [c.ratio for c in full] == pytest.approx([1.003, 1.007], abs=1e-3)
    # by hand: 0.5 rho u^2 = 37.95 kPa at 9.789 m/s, porous 4.187 bar, friction 0.25 bar, entry 0.190 bar
    m = hc.MANIFOLD_CFD
    assert (m["u"], m["q"], m["porous"]) == pytest.approx((9.789, 37948.0, 418723.0), rel=1e-4)
