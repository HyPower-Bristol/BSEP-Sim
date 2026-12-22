# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Figure tasks (bsep_sim/server/figures.py) and the front-end figure files (docs/models/figures.md)."""
import math
import re
from pathlib import Path

import pytest
import yaml

from bsep_sim.server import inputs, tier3

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "bsep_sim" / "web"


@pytest.fixture(scope="module")
def cfg():
    c, errs = inputs.validate(yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8")))
    assert c is not None, errs
    return c


def test_fig_cooling_columns_and_energy_sum(cfg):
    d = tier3.run_task("fig_cooling", cfg, {})
    L = d["legs"][0]
    n = len(L["x_mm"])
    for k in ("T_aw", "T_wg", "h_g", "q_total", "q_rad", "q_conv", "mach", "Re", "Nu", "dp_cum_bar", "Q_cum_kW", "T_pc", "T_sat", "chf_margin"):
        assert len(L[k]) == n, k
    assert L["x_mm"] == sorted(L["x_mm"])
    for i in range(0, n, 20):
        assert math.isclose(L["q_total"][i], L["q_conv"][i] + L["q_rad"][i], rel_tol=1e-3, abs_tol=2e-4)
    assert max(L["Q_cum_kW"]) == pytest.approx(d["Q_total_kW"], rel=0.02)


def test_fig_stress_columns(cfg):
    d = tier3.run_task("fig_stress", cfg, {})
    st = d["stations"]
    assert len(st["bree_X"]) == len(st["x_mm"]) > 50
    assert all(b is None or b >= 0 for b in st["bree_X"])


def test_fig_sweep_two_points_and_input_check(cfg):
    d = tier3.run_task("fig_sweep", cfg, {"var": "wall", "values": [0.8, 1.0]})
    p = d["points"]
    assert p[0]["T_wg_max"] < p[1]["T_wg_max"] and len(p[0]["T_wg_x"]) == len(p[0]["x_mm"])
    with pytest.raises(inputs.InputError):
        tier3.run_task("fig_sweep", cfg, {"var": "nope", "values": [1, 2]})


def test_figure_files_are_loaded_and_every_figure_wiki_id_resolves():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert "p_figs.js" in html and "p_anim.js" in html
    map_ids = set(re.findall(r"'([\w-]+)':\s*\['models/figures/", (WEB / "js" / "wikimap.js").read_text(encoding="utf-8")))
    used = set(re.findall(r"wiki: '(fig-[\w-]+)'", (WEB / "js" / "p_figs.js").read_text(encoding="utf-8") + (WEB / "js" / "p_anim.js").read_text(encoding="utf-8")))
    assert used and used <= map_ids, used - map_ids
    doc = (ROOT / "docs" / "models" / "figures.md").read_text(encoding="utf-8")
    for i in map_ids:
        assert f'<a id="{i}"></a>' in doc, i
