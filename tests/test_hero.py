import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np

from bsep_sim.cad import hero, params


def test_the_body_is_closed_and_follows_the_design():
    P = params.params_json("configs/demo_3kN_40bar.yaml")
    V, F = hero.surface(P, h=2.5)
    edges = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    assert np.all(np.unique(edges, axis=0, return_counts=True)[1] == 2)
    assert V[:, 2].min() < -0.95 * P["wall"]["L"] and V[:, 2].max() > 0


def test_the_scene_script_runs_against_a_stand_in_for_blender(tmp_path, monkeypatch):
    """Blender is not a dependency: a stand-in checks that the script reads the folder hero.py writes, lettering included."""
    bpy = MagicMock()
    monkeypatch.setitem(sys.modules, "bpy", bpy)
    monkeypatch.setitem(sys.modules, "mathutils", MagicMock())
    monkeypatch.delitem(sys.modules, "bsep_sim.cad.hero_scene", raising=False)
    G = hero.layout(params.params_json("configs/demo_3kN_40bar.yaml"))
    (tmp_path / "layout.json").write_text(json.dumps({k: v for k, v in G.items() if k not in ("u", "ro", "flange")}), encoding="utf-8")
    (tmp_path / "engraving_cut.stl").write_bytes(b"")
    monkeypatch.setattr(sys, "argv", ["blender", "--", str(tmp_path), str(tmp_path / "p.png")])
    from bsep_sim.cad import hero_scene  # noqa: F401  (the script runs on import)

    read = [c.kwargs["filepath"] for c in bpy.ops.wm.stl_import.call_args_list]
    assert [Path(p).name for p in read] == ["body.stl", "engraving_cut.stl"]
    bpy.ops.render.render.assert_called_once()
    monkeypatch.delitem(sys.modules, "bsep_sim.cad.hero_scene")
