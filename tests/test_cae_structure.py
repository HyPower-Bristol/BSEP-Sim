# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CAE Structure stage and Case selector (web/cae/js/st_structure.js, cases.js, server/st_tasks.py)."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
CAE = ROOT / "bsep_sim" / "web" / "cae"
NODE = shutil.which("node")
MINE = [CAE / "js" / "st_structure.js", CAE / "js" / "cases.js"]


def test_files_are_linked_in_index_after_the_stage_pages():
    html = (CAE / "index.html").read_text(encoding="utf-8")
    assert "/cae/css/st_structure.css" in html
    assert html.index("stages3.js") < html.index("st_structure.js") < html.index("cases.js") < html.index("main.js")


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_js_parses():
    for p in MINE:
        r = subprocess.run([NODE, "--check", str(p)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr[:300]


def test_wiki_ids_used_exist():
    ids = set(re.findall(r"^\s*'([a-z0-9-]+)': \[", (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8"), re.M))
    used = set()
    for p in MINE:
        t = p.read_text(encoding="utf-8")
        used |= set(re.findall(r"\bwk: '([a-z0-9-]+)'", t)) | set(re.findall(r"\bwk\('([a-z0-9-]+)'", t))
        used |= set(re.findall(r"(?:chartCard|card)\('[\w-]+', '([a-z0-9-]+)'", t))
    assert used and not sorted(u for u in used if u not in ids)


def test_page_has_no_stage_colour_outside_the_page_content():
    css = (CAE / "css" / "st_structure.css").read_text(encoding="utf-8")
    for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        if "--mod" in body or "--a-" in body:
            assert any(k in sel for k in (".casebar", ".cs-note", ".verdict", ".xyt", "table.prn")), sel


def test_every_structure_input_is_a_row_with_a_schema_path():
    t = (CAE / "js" / "st_structure.js").read_text(encoding="utf-8")
    for k in ("meop_g", "proof_factor", "burst_factor", "printed", "n_fires", "burn_time", "closeout_thickness"):
        assert "structures." + k in t


def test_survival_task_returns_every_check():
    from bsep_sim.server import inputs, jsonio, tier3
    cfg, errs = inputs.validate(yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8")))
    assert cfg is not None, errs
    d = jsonio.clean(tier3.run_task("survival", cfg, {}))
    assert d["assessed"] and d["proof_bar"] == pytest.approx(d["meop_bar"] * d["proof_factor"])
    assert {m["member"] for m in d["members"]} >= {"closeout_hoop", "liner_ligament", "rib"}
    for sc in ("startup", "steady", "shutdown"):
        assert {"ligament", "ring_on_ties", "unsupported_liner"} <= set(d["buckling"][sc])
    assert d["creep"]["worst"]["fraction_hotface"] >= 0 and "heating_to_reach" in d["trapped"]
    assert d["flags"] and "surv_proof_Pa_g" in d["summary"]
    # hand check: recommended proof pressure is factor x MEOP, and the summary key agrees
    assert d["summary"]["surv_proof_Pa_g"] * 1e-5 == pytest.approx(d["proof_bar"])


def test_three_fire_rows_are_empty_when_no_run_exists():
    from bsep_sim.server import inputs, tier3
    cfg, _ = inputs.validate(yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8")))
    d = tier3.run_task("three_fires_cycles", cfg, {"case": "JPLhigh+PDMS"})
    assert d["rows"] == [] or d["found"]
