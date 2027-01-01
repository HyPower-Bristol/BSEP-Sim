# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every result of the app and the report has a validation rank or an input label (issue #5)."""
import ast
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bsep_sim import ranks

ROOT = Path(__file__).resolve().parents[1]
WIKIMAP = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")


def test_every_topic_of_the_app_has_a_rank():
    """A row, a card and a chart in the app link to a topic of the wiki map, and take their rank from it."""
    topics = re.findall(r"^  '?([\w-]+)'?: \[", WIKIMAP, re.M)
    assert len(topics) > 150
    assert [t for t in topics if ranks.of_topic(t) is None] == [] and set(ranks.TOPIC) == set(topics)


def test_ranks_are_those_of_the_status_table():
    f = ranks.features()
    assert ranks.of_topic("injector")["rank"] == f["I01"]["rank"] and ranks.of_topic("perf")["rank"] == f["L01"]["rank"]
    assert all(r["rank"] == ranks.INPUT or 2 <= r["rank"] <= 5 for r in map(ranks.of_topic, ranks.TOPIC))      # a result on the screen is built
    assert ranks.text("perf") == f"{f['L01']['rank']} {ranks.NAMES[f['L01']['rank']]}" and ranks.text("limit-defs") == "input"
    with pytest.raises(KeyError, match="no validation rank"):
        ranks.text("no-such-topic")


def written_keys():
    """Every key the engine writes to a result summary, read from its source, so that a new one is found before a design uses it."""
    keys = set()
    for n in ast.walk(ast.parse((ROOT / "bsep_sim/engine/analysis.py").read_text(encoding="utf-8"))):
        if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Attribute) and n.value.attr == "summary" and isinstance(n.slice, ast.Constant):
            keys.add(n.slice.value)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "update" and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "summary":
            keys |= {k.arg for k in n.keywords if k.arg}
            for d in (a for a in n.args if isinstance(a, ast.Dict)):
                keys |= {"".join(v.value if isinstance(v, ast.Constant) else "0" if i else "c0" for i, v in enumerate(k.values)) if isinstance(k, ast.JoinedStr) else k.value
                         for k in d.keys if isinstance(k, (ast.Constant, ast.JoinedStr))}
    return keys


def test_every_result_key_has_a_rank():
    from bsep_sim.engine import analysis, io
    from bsep_sim.server import compute
    cfg = io.load(ROOT / "configs" / "demo_3kN_40bar.yaml")
    keys = written_keys()
    assert len(keys) > 40
    keys |= set(analysis.analyze(cfg).summary) | set(compute.tier1(cfg)["perf"])
    assert sorted(k for k in keys if ranks.of_key(k) is None) == []


def test_no_table_or_figure_of_the_report_goes_without_a_rank():
    """Each table names its topic, apart from the ones that hold no result: the registry and the provenance."""
    src = (ROOT / "bsep_sim/report/document.py").read_text(encoding="utf-8")
    calls = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "table"]
    bare = [ast.unparse(n.args[0]) for n in calls if not any(k.arg == "topic" for k in n.keywords)]
    assert sorted(bare) == ["['id', 'title', 'kind', 'status', 'headline', 'page']", "['item', 'value']"]


def test_no_result_ranks_above_its_feature():
    f = ranks.features()
    for t, feature in ranks.TOPIC.items():
        r = ranks.of_topic(t)["rank"]
        if feature in f:
            assert r <= max(2, f[feature]["rank"]), t
    for t, (rank, evidence, why) in ranks.BELOW.items():
        assert rank < f[ranks.TOPIC[t]]["rank"] and why, f"{t}: BELOW is for results under the rank of their feature"
        kind, ref = evidence.split(":", 1)
        path, name = re.split("::|#", ref)
        text = (ROOT / path).read_text(encoding="utf-8")
        assert (f"def {name}(" if kind == "test" else f"## {name}\n") in text, evidence


def test_only_a_compared_result_shows_validated():
    """The measurements in the repository are of heat flux (H01) and of the flow and cone angle of swirl elements (I01). No wall temperature was compared."""
    assert sorted(t for t in ranks.TOPIC if ranks.of_topic(t)["rank"] == 5) == ["heat-flux", "injector", "injector-valid"]
    for key in ("T_wg_max", "T_wc_max", "c0_T_out"):
        assert ranks.of_key(key)["rank"] < 5
    assert ranks.features()["H01"]["rank"] == 5 and ranks.text("wall-temp") == "4 Verified" and "heat flux" in ranks.of_topic("wall-temp")["notes"]
    assert "No fired engine has given a wall temperature" in (ROOT / "docs/models/regen-cooling.md").read_text(encoding="utf-8")


def test_the_heat_flux_has_the_rank_of_its_feature_in_the_app_and_the_report():
    """The measurements of H01 are of heat flux. The coolant outlet was not held to them and stays below."""
    from bsep_sim.report import datasheet
    five = f"5 {ranks.NAMES[5]}"
    assert ranks.text(ranks.topic_of_key("q_max")) == datasheet._rank("Peak hot-wall heat flux") == ranks.text("heat-flux") == five
    assert datasheet._rank("Peak hot-wall T") == datasheet._rank("Coolant outlet temperature") == ranks.text("wall-temp") != five
    assert "'MW/m²', 'heat-flux'], [SY.dp" in (ROOT / "bsep_sim/web/cae/js/stages2.js").read_text(encoding="utf-8")


def test_no_rank_beside_not_checked_in_the_report():
    from bsep_sim.report.document import Doc
    doc = Doc()
    doc.table(["check", "result", "criterion", "status"], [["Coolant side", "Re 4774", "10000", "NOT CHECKED"], ["Start-up", "-", "left out", "NOT RUN"],
              ["Wall yield", "outside", "", "NO DATA"], ["Life", "12 cycles", "", "PASS"], ["Wall", "NOT CHECKED: no data", "", ""]], status_col=3, topic="wall-temp")
    assert [r[-1] for r in doc.blocks[0][2]] == ["-", "-", "-", "4 Verified", "-"]


def test_no_rank_beside_not_checked_in_a_whole_report():
    from bsep_sim.engine import io
    from bsep_sim.report import collect, document
    d = collect.build(io.load(ROOT / "configs" / "demo_3kN_40bar.yaml"), band=False, transient=False)
    f, seen = ranks.features(), 0
    for b in document.layout(d).blocks:
        if b[0] == "table" and b[1][-1] == "rank":
            for r in b[2]:
                if ranks.unchecked(r):
                    seen += 1
                    assert r[-1] == "-", r
                elif r[-1].startswith("5") and r[0] != "q max":      # the heat flux was compared
                    raise AssertionError(f"a table of the demo engine shows a compared result: {r}")
    assert seen >= 2 and f


def test_the_app_shows_a_dash_beside_not_checked():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = """const {open, blank} = require(process.argv[1]);
      console.log(JSON.stringify([['Coolant Reynolds number, lowest4,774not checked at 18 stations', 'Hot wall NOT CHECKED: no limit', 'Life no data', 'Hot wall 1,164 K', 'checked', '', 'Life: Not assessed', 'Margin n/a', 'Ratio 1/2', 'Wall Not run', 'none held'].map(open), ['-', '', 'none', 'calculating', '0', '-3.2', 'yes'].map(blank)]));"""
    out = subprocess.run([node, "-e", js, str(ROOT / "bsep_sim/web/cae/js/ranks.js")], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    texts, blanks = json.loads(out)
    assert blanks == [True, True, True, True, False, False, False]
    assert texts == ["Coolant Reynolds number, lowest4,774not checked at 18 stations", "Hot wall NOT CHECKED: no limit", "Life no data", None, None, None, "Life: Not assessed", "Margin n/a", None, "Wall Not run", None]


def test_a_card_names_the_model_that_made_it():
    """The measurements are of swirl elements, so the card of another injector type may not take their rank."""
    src = (ROOT / "bsep_sim/web/cae/js/st_inj.js").read_text(encoding="utf-8")
    assert "card('sec-els', k === 'orifice' ? 'orifice' : typed() ? 'injector-types' : 'injector'" in src
    fluids = re.search(r"rTable\('Fluids at the injector'.*?\]\]\)", src)[0]
    assert "'injector'" not in fluids and "'sym-dp'" in fluids


def test_server_gives_the_ranks():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from bsep_sim.server.app import create_app
    with TestClient(create_app(workers=1, warm=False), base_url="http://127.0.0.1") as c:
        d = c.get("/api/ranks").json()
    assert d["topics"]["perf"]["rank"] == ranks.of_topic("perf")["rank"] and d["topics"]["perf"]["evidence"] and d["topics"]["liner"]["rank"] == "input"


def test_every_registry_status_has_a_label_in_the_app():
    """FAILED came in with the c* model and was shown as an unknown status."""
    from bsep_sim.validation import registry
    for f in ("cae/js/results.js", "js/p_trust.js"):
        table = re.search(r"const VSTAT = \{.*\};", (ROOT / "bsep_sim/web" / f).read_text(encoding="utf-8"))[0]
        assert [s for s in registry.STATUSES if f"{s}: [" not in table and f"'{s}': [" not in table] == [], f
    assert ranks.of_topic("cstar-model")["rank"] == 2


def test_both_cold_flow_tables_give_the_reason_of_an_unsolved_row():
    for f in ("st_inj.js", "test_plan.js"):
        src = (ROOT / "bsep_sim/web/cae/js" / f).read_text(encoding="utf-8")
        assert "jacket_ok === false" in src and ".reason" in src, f


def test_the_report_is_written_without_the_table_of_the_ranks(tmp_path, monkeypatch):
    """pip installs the package without docs/status/features.csv, and bsep report stopped there with a KeyError."""
    from bsep_sim import cli
    monkeypatch.setattr(ranks, "CSV", tmp_path / "features.csv")
    ranks.features.cache_clear()
    try:
        assert ranks.text("feed") == ranks.NOT_SHOWN
        with pytest.raises(KeyError):
            ranks.text("no such topic")
        assert cli.main(["report", str(ROOT / "configs/example_2kN_30bar_n2o_ethanol90.yaml"), "--quick", "-o", str(tmp_path / "r")]) == 0
        assert ranks.NOT_SHOWN in (tmp_path / "r/report.md").read_text(encoding="utf-8")
    finally:
        ranks.features.cache_clear()
