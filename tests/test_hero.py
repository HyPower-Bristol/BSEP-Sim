# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The sizes of the presentation body: a short, wide chamber must not put one feature on top of another."""
import numpy as np
import pytest

from bsep_sim.cad import hero


@pytest.mark.parametrize("L, Rc", [(260.0, 35.0), (185.0, 48.0)])
def test_the_inlet_and_lugs_stand_clear_of_the_flange(L, Rc):
    z = np.array([0.0, 0.35 * L, 0.6 * L, L])
    P = dict(wall=dict(z=z, ro=np.array([Rc, Rc, 0.45 * Rc, Rc]), L=L), flange=dict(t=8.0, R=Rc + 24.0))
    G = hero.layout(P)
    assert G["head"]["u"] - 1.34 * G["boss"]["r"] > G["tf"]                    # the boss starts under the flange
    assert G["lug"]["u"] >= G["head"]["u"] + G["head"]["a"]
