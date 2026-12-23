# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The written report, its verification table, its figures and the comparison of two designs (#101). tools/validate_report.py compares them with
answers from elsewhere and writes data/validation/report_checks.csv. These tests read the table and repeat the quick parts."""
import csv
import json
import re
import runpy
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.report import collect, diff, document
from bsep_sim.validation import registry

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
KNOWN_FAILS = set()


@pytest.fixture(scope="module")
def demo():
    return io.load(DEMO)


@pytest.fixture(scope="module")
def written(demo, tmp_path_factory):
    out = tmp_path_factory.mktemp("r")
    document.write(collect.build(demo, band=False, transient=False), out)
    return out


def _with(cfg, **kw):
    return EngineConfig.model_validate({**cfg.model_dump(mode="json"), **kw})


def test_the_table_of_checks_keeps_its_failures():
    rows = list(csv.DictReader(x for x in (ROOT / "data/validation/report_checks.csv").read_text(encoding="utf-8").splitlines() if x[0] != "#"))
    failed = {r["check"] for r in rows if r["status"] == "FAIL"}
    assert {r["feature"] for r in rows} == {"V01", "V04", "V05", "V06"} and failed == KNOWN_FAILS
    assert f"{len(rows)} rows, {len(failed)} failed" in (ROOT / "docs/models/design-report.md").read_text(encoding="utf-8")


def test_a_failed_comparison_is_written_as_failed():
    ns = runpy.run_path(str(ROOT / "tools/validate_report.py"))
    ns["add"]("V01", "x", 100.0, 100.2, 1e-3, "hand")
    ns["add"]("V01", "x", 100.0, 100.05, 1e-3, "hand")
    ns["add"]("V01", "x", 0, 1, 0, "hand")
    ns["add"]("V01", "x", "a", "b", 0, "hand")
    ns["add"]("V01", "x", 1.0, float("nan"), 1e-3, "hand")
    assert [r["status"] for r in ns["ROWS"]] == ["FAIL", "PASS", "FAIL", "FAIL", "FAIL"]


def test_every_check_of_the_registry_has_a_wiki_page(written):
    assert set(registry.PAGES) == {c.id for c in registry.REGISTRY}
    for c in registry.REGISTRY:
        page = ROOT / registry.PAGES[c.id]
        assert page.is_file(), c.id
    md = (written / "report.md").read_text(encoding="utf-8")
    assert "| id | title | kind | status | headline | page |" in md and all(p in md for p in registry.PAGES.values())


def test_a_change_made_on_purpose_is_found(demo):
    d = demo.model_dump(mode="json")
    other = _with(demo, name="b", operating={**d["operating"], "of": 1.3}, deposit=None, feed={**d["feed"], "mdot_fuel_max": 0.9})
    got = {r["path"]: (r["a"], r["b"]) for r in diff.changed(demo, other)}
    gone = {f"deposit.{k}": (v, diff.NOT_SET) for k, v in d["deposit"].items() if v is not None}
    assert got == {"operating.of": (1.2, 1.3), "feed.mdot_fuel_max": (diff.NOT_SET, 0.9), **gone}
    assert diff.changed(demo, _with(demo, name="only the name")) == []
    assert sum(r["changed"] for r in diff.inputs(demo, other)) == len(got) < len(diff.inputs(demo, other))


def test_the_comparison_is_written_with_its_marks(tmp_path, capsys):
    import yaml
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    d["operating"]["of"], d["name"] = 1.3, "b"
    (tmp_path / "b.yaml").write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["diff", str(DEMO), str(tmp_path / "b.yaml"), "-o", str(tmp_path / "o")]) == 0
    out = capsys.readouterr().out
    assert "1 inputs differ" in out and re.search(r"operating\.of\s+1\.2\s+1\.3", out)
    html = (tmp_path / "o/design_diff.html").read_text(encoding="utf-8")
    assert html.count('<span class="st warn">CHANGED</span>') == 2 and "BSEP-Sim design comparison" in html and "A is demo_3kN_40bar. B is b." in html
    assert "design_diff.md" in out


def test_the_comparison_marks_what_failed_and_what_is_open(tmp_path, capsys):
    """The wall of the 1 kN example is at 1791 K, above melting, and the table of results alone does not say so."""
    ex = ROOT / "configs/example_1kN_50bar.yaml"
    assert cli.main(["diff", str(DEMO), str(ex), "-o", str(tmp_path)]) == 0
    out, md = capsys.readouterr().out, (tmp_path / "design_diff.md").read_text(encoding="utf-8")
    assert "A, demo_3kN_40bar: 0 checks failed" in out and "B, example_1kN_50bar: 1 check failed" in out and re.search(r"FAIL\s+Hot-wall temperature\s+T_wg max 1791 K", out)
    part = md[md.index("Checks that failed or are open"):md.index("Inputs that differ")]
    a, b = part.split("B, example_1kN_50bar")
    assert "| Coolant side |" in a and "NOT CHECKED" in a and "FAIL" not in a and re.search(r"\| Hot-wall temperature \| T_wg max 1791 K.*FAIL", b)
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    r = analyze(io.load(ex), ipa_table=True)
    want = [x for x in document.checks(collect.ReportData(r.config, r)) if x[3] in ("FAIL", "NOT CHECKED", "NOT RUN", "NO DATA")]
    assert sorted(x[0] for x in diff.open_checks(r)) == sorted(x[0] for x in want) and diff.open_checks(r)[0][3] == "FAIL"
    js = (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    assert "openHTML(ok) : '') + diffHTML()" in js and "'Failed', l.label" in js


def test_each_plot_has_a_picture_and_its_numbers(written, demo):
    figs = {p.stem for p in (written / "figures").glob("*.svg")}
    plots = {f for f in figs if "matplotlib" in (written / f"figures/{f}.svg").read_text(encoding="utf-8")}
    assert {"contour", "wall_temperatures", "flux_pressure"} <= plots
    for f in plots:
        assert (written / f"figures/{f}.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and (written / f"figures/{f}.csv").stat().st_size > 200
    st = {round(1e3 * float(r["x"]), 6): float(r["T_wg"]) for r in csv.DictReader((written / "data/stations.csv").open(encoding="utf-8"))}
    line = {round(float(r["x from throat (mm)"]), 6): float(r["y"]) for r in csv.DictReader((written / "figures/wall_temperatures.csv").open(encoding="utf-8")) if r["line"].startswith("T_wg")}
    assert line == st
    document.write(collect.ReportData(demo, collect.build(demo, band=False, transient=False).res), written, formats=("md",))
    assert document.fg.KEEP_FIG is False


def test_the_app_gets_the_changed_inputs(demo):
    from fastapi.testclient import TestClient
    from bsep_sim.server.app import create_app
    a = demo.model_dump(mode="json")
    b = {**a, "operating": {**a["operating"], "of": 1.3}}
    with TestClient(create_app(workers=1, warm=False), base_url="http://127.0.0.1") as c:
        r = c.post("/api/design-diff", content=json.dumps(dict(a=a, b=b)), headers={"content-type": "application/json"})
        assert r.status_code == 200 and r.json()["rows"] == [dict(path="operating.of", a=1.2, b=1.3)] and r.json()["n"] > 80
        assert c.post("/api/design-diff", content=json.dumps(dict(a=a, b=dict(name="x"))), headers={"content-type": "application/json"}).status_code in (400, 422)
    js = (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    assert "diffHTML()" in js and "cls: 'chg'" in js and "/api/design-diff" in js
