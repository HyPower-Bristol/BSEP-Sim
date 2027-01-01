# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The simple, shape-tuned and topology-optimised versions of the built-in fuel manifold."""
import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.cad import collector
from bsep_sim.cfd import cases
from bsep_sim.cfd import collector_case as cc
from bsep_sim.server import cfd_jobs

pytest.importorskip("manifold3d")
ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("collector_topology", ROOT / "tools/collector_topology.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def test_opening_passage_by_hand():
    s = collector.sizes(200.0, 60, bore=5.0, angle=7.0, side=8.0)
    assert s["d"] == 5.0 and s["d_exit"] == pytest.approx(5.0 + 2 * collector.FLANGE_T * math.tan(math.radians(7)))
    V, _ = collector.passage_mesh(5.0, 10.0, 0.0, angle=7.0, x_cone=2.0)
    assert np.hypot(V[:, 1], V[:, 2]).max() == pytest.approx(2.5 + 8.0 * math.tan(math.radians(7)))


def test_tuned_is_the_screened_demo_shape():
    c = cc.from_config(cases.demo_cfg())
    t = collector.tuned(c.n, c.n * c.area * 1e6)
    assert t["passages"] == 4 and t["bore"] == pytest.approx(6e-3, abs=2e-5) and t["side"] == pytest.approx(8e-3, abs=2e-5)


def test_printable_leaves_no_metal_without_metal_below():
    solid = np.ones((12, 8, 10), bool)
    solid[3:6, 2:7, :] = False                        # a cavity with a flat roof, 5 cells wide
    out = tool.printable(solid)
    for i in range(1, len(out)):
        below = np.pad(out[i - 1], 1, mode="edge")
        below[0] = True
        for j, k in zip(*np.nonzero(out[i])):
            assert below[j:j + 3, k:k + 3].any()
    assert (~out[6]).any()                            # the flat roof became a gable


def test_stored_topology_belongs_to_the_demo_jacket_only():
    c = cc.from_config(cases.demo_cfg(), version="topology")
    V, F, made, volume = collector.topology_at(c.r_in * 1e3, 0.0, c.n)
    assert made["passages"] == c.passages == 6 and volume > 0
    assert V[:, 0].min() == pytest.approx(-collector.FLANGE_T, abs=1e-3)
    assert np.hypot(V[:, 1], V[:, 2]).min() > c.r_in * 1e3 - 0.5
    with pytest.raises(ValueError):
        collector.topology_at(c.r_in * 1e3 + 5, 0.0, c.n)
    _, _, names = cc.solid(c)
    assert len(set(names)) == 1 + c.n + c.passages


def test_versions_side_by_side():
    import yaml
    got = cfd_jobs.collector_versions(yaml.safe_load(Path(cases.DEMO).read_text(encoding="utf-8")))
    v = {x["key"]: x for x in got["versions"]}
    assert list(v) == ["simple", "tuned", "topology"] and all("error" not in x for x in v.values())
    assert v["simple"]["flow"]["agree"] and v["simple"]["flow"]["settled"] and v["topology"]["passages"] == 6
    assert v["topology"]["flow"]["dp_total"] < v["tuned"]["flow"]["dp_total"] < v["simple"]["flow"]["dp_total"]
    assert v["topology"]["roof"] < v["simple"]["roof"]


def test_case_names():
    assert cases.build("demo_collector_c400_p6_d60_a7").meta["ring"]["angle"] == 7
    assert cases.build("demo_collector_topology_c400").meta["ring"]["version"] == "topology"
