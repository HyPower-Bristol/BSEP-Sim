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
