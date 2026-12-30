import numpy as np

from bsep_sim.cad import hero, params


def test_the_body_is_closed_and_follows_the_design():
    P = params.params_json("configs/demo_3kN_40bar.yaml")
    V, F = hero.surface(P, h=2.5)
    edges = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    assert np.all(np.unique(edges, axis=0, return_counts=True)[1] == 2)
    assert V[:, 2].min() < -0.95 * P["wall"]["L"] and V[:, 2].max() > 0
