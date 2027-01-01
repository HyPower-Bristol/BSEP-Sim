# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The numbers quoted beside the two demo-engine figures of docs/models/nozzle-extension.md, worked out again from the model."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_figures_exist_and_the_page_quotes_the_model():
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import plot_nozzle_extension as fig
    finally:
        sys.path.pop(0)
    from bsep_sim.engine import io
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.nozzle import extension as ex
    page = (ROOT / "docs/models/nozzle-extension.md").read_text(encoding="utf-8")
    for f in ("extension-gain.svg", "extension-separation.svg"):
        assert (ROOT / "docs/img/figures" / f).is_file() and f"img/figures/{f}" in page
    n = fig.nozzles(freeze(io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")), 40.0)
    base = n[min(n)]
    assert [ex.crossover(base, n[e])["z"] / 1e3 for e in fig.EPS] == pytest.approx([4.0, 6.2, 8.8], abs=0.06)
    gain = [n[e].at(ex.ambient_pressure(40e3))["isp"] - base.at(ex.ambient_pressure(40e3))["isp"] for e in fig.EPS]
    assert gain == pytest.approx([9.5, 15.9, 22.9], abs=0.06)
    assert [n[e].pc_over_pa_full_flow() * 1.01325 for e in sorted(n)] == pytest.approx([16.8, 30.8, 49.4, 88.7], abs=0.1)
