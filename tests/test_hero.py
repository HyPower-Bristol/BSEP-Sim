# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The sizes of the presentation body: a short, wide chamber must not put one feature on top of another."""
import json
import sys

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


def test_the_scene_renders(tmp_path, monkeypatch):
    """Runs only where Blender's Python module is installed."""
    pytest.importorskip("bpy")
    z = np.array([0.0, 90.0, 150.0, 260.0])
    G = hero.layout(dict(wall=dict(z=z, ro=np.array([35.0, 35.0, 16.0, 35.0]), L=260.0), flange=dict(t=8.0, R=59.0)))
    (tmp_path / "layout.json").write_text(json.dumps({k: v for k, v in G.items() if k not in ("u", "ro", "flange")}), encoding="utf-8")
    hero.write_stl(tmp_path / "body.stl", np.array([[0, 0, 0], [40, 0, -260], [-40, 0, -260]]), np.array([[0, 1, 2]]))
    monkeypatch.setattr(sys, "argv", ["blender", "--", str(tmp_path), str(tmp_path / "out.png"), "1"])
    import bsep_sim.cad.hero_scene  # noqa: F401  renders on import
    assert (tmp_path / "out.png").stat().st_size > 1000
