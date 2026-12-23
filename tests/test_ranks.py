# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every result of the app and the report has a validation rank or an input label (issue #5)."""
import ast
import re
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
    assert ranks.of_topic("wall-temp")["rank"] == f["H01"]["rank"] and ranks.of_topic("perf")["rank"] == f["L01"]["rank"]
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
    assert sorted(bare) == ["['id', 'title', 'kind', 'status', 'headline']", "['item', 'value']"]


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
