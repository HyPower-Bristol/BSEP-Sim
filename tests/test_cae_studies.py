# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE Studies and Results tabs: scripts parse, the wiki ids they use resolve, the two additive tasks run, the chips hooks are in place."""
import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
JS = [ROOT / "bsep_sim" / "web" / "cae" / "js" / n for n in ("studies.js", "results.js")]


def test_studies_results_js_parse():
    for p in JS:
        r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, f"{p.name}: {r.stderr[:300]}"


def test_wiki_ids_resolve():
    ids = set(re.findall(r"^\s*'([a-z0-9-]+)': \[", (ROOT / "bsep_sim" / "web" / "js" / "wikimap.js").read_text(encoding="utf-8"), re.M))
    used = set()
    for p in JS:
        t = p.read_text(encoding="utf-8")
        for pat in (r"\bcap\('([a-z0-9-]+)'", r"\bcard\('[\w-]+', '([a-z0-9-]+)'", r'data-wkgo="([a-z0-9-]+)"', r"HANDWK = \{[^}]*\}"):
            for m in re.findall(pat, t):
                used |= set(re.findall(r"'([a-z0-9-]+)'", m)) if pat.startswith("HANDWK") else {m}
    used = {u for u in used if "-" in u or u in ids}
    assert used
    assert not sorted(u for u in used if u not in ids and u not in ("combustion", "nozzle", "material", "cooling", "structure", "injector", "feed", "make")), "missing wiki id"


def test_index_links_my_files():
    t = (ROOT / "bsep_sim" / "web" / "cae" / "index.html").read_text(encoding="utf-8")
    for f in ("css/studies.css", "js/studies.js", "js/results.js"):
        assert f in t


def test_input_hooks_present():
    t = (ROOT / "bsep_sim" / "web" / "cae" / "js" / "inputs.js").read_text(encoding="utf-8")
    for h in ("C.commitVar", "C.rowAllowed", "C.varCell", "C.chipExtra", "C.rowKind = kindOf"):
        assert h in t


def test_tasks_registered_and_run():
    from bsep_sim.server import tier3
    assert "st_materials" in tier3.TASKS and "st_opmap" in tier3.TASKS
    from bsep_sim.server import store
    cfg_d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    from bsep_sim.server import inputs
    cfg, errs = inputs.validate(cfg_d)
    assert cfg is not None, errs
    out = tier3.run_task("st_materials", cfg, dict(liners=[cfg.liner]))
    row = out["rows"][0]
    assert row["liner"] == cfg.liner and 1000 < row["T_wg_max_K"] < 1500 and row["limit_K"] == 1255.0
    with pytest.raises(Exception):
        tier3.run_task("st_opmap", cfg, dict(pc_bar=[], of=[1.2]))
    out = tier3.run_task("st_opmap", cfg, dict(pc_bar=[40], of=[1.2]))
    p = out["points"][0]
    assert abs(p["T_wg_max_K"] - row["T_wg_max_K"]) < 3.0      # the map point at the design values is the design (same liner, to within the throat re-sizing)
