# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Worked examples with the answers their sources print (bsep_sim/validation/examples.py, docs/models/worked-examples.md, #161)."""
import csv
import re
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.validation import examples as X

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("e", X.EXAMPLES, ids=lambda e: e.id)
def test_every_example_agrees_with_its_source(e):
    e.run()
    assert e.answers and [(a.name, a.printed, a.value) for a in e.answers if not a.ok] == []
    assert all(0 < a.band <= 0.035 * a.printed for a in e.answers)                  # no band is so wide that any answer would pass


def test_an_answer_outside_its_band_does_not_agree():
    assert X.Answer("x", "2.0", "", 0.01, 2.009).ok and not X.Answer("x", "2.0", "", 0.01, 2.02).ok and not X.Answer("x", "2.0", "", 0.01).ok


def test_the_entries_are_complete():
    bib = (ROOT / "docs/references.bib").read_text(encoding="utf-8")
    assert len({e.id for e in X.EXAMPLES}) == len(X.EXAMPLES) >= 16
    for e in X.EXAMPLES:
        assert f"{{{e.source}," in bib and X.source_text(e.source) and e.topic in X.TOPICS and (ROOT / f"docs/models/{e.model}.md").is_file(), e.id
        mod, name = e.code.rsplit(".", 1)
        assert callable(getattr(__import__(f"bsep_sim.{mod}", fromlist=[name]), name)), e.id


def test_the_wiki_page_is_up_to_date():
    page = (ROOT / "docs/models/worked-examples.md").read_text(encoding="utf-8")
    assert page.split(X.MARK)[1].strip() == X.markdown().strip(), "run python -m bsep_sim.validation.examples docs"


def test_command_line(capsys, tmp_path):
    assert cli.main(["examples"]) == 0
    assert "16 of 16 agree" in capsys.readouterr().out
    assert cli.main(["examples", "venturi", "--csv", str(tmp_path / "v.csv")]) == 0
    assert re.search(r"LOx flow\s+180\.2\s+179\.93", capsys.readouterr().out)
    assert [r["agrees"] for r in csv.DictReader(open(tmp_path / "v.csv", encoding="utf-8"))] == ["True"]
    assert cli.main(["examples", "nothing"]) == 2


def test_server_and_app():
    from fastapi.testclient import TestClient

    from bsep_sim.server.app import create_app
    with TestClient(create_app(workers=1)) as c:
        rows = c.get("/api/examples").json()["rows"]
    assert len(rows) == len(X.EXAMPLES) and all(r["ok"] and r["source_text"] for r in rows)
    js = (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    assert "'r:examples': pgExamples" in js and "/api/examples" in js
