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
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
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
    """The wall of the 1 kN example is at 1798 K, above melting, and the table of results alone does not say so."""
    ex = ROOT / "tests/data/designs-before-alpha-2/example_1kN_50bar.yaml"
    assert cli.main(["diff", str(DEMO), str(ex), "-o", str(tmp_path)]) == 0
    out, md = capsys.readouterr().out, (tmp_path / "design_diff.md").read_text(encoding="utf-8")
    assert re.search(r"A, demo_3kN_40bar: 1 failed, \d+ not checked, [1-9]\d* need a decision, [1-9]\d* rest on an assumption", out)
    assert "B, example_1kN_50bar: 1 failed" in out and re.search(r"FAILED\s+Hot-wall temperature\s+T_wg max 1798 K", out)
    part = md[md.index("Checks that failed, are open or need a decision"):md.index("Inputs that differ")]
    a, b = part.split("B, example_1kN_50bar")
    assert "| Coolant side |" in a and "NOT CHECKED" in a and a.count("FAILED") == 1 and "| Shakedown, thermal and pressure stress |" in a and re.search(r"\| Hot-wall temperature \| T_wg max 1798 K.*FAILED", b)
    js = (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    assert "openHTML(ok) : '') + diffHTML()" in js and "'Failed', l.label" in js


def _solved(cfg):
    from bsep_sim.engine.analysis import analyze
    return analyze(cfg, ipa_table=True)


def test_the_comparison_shows_the_rows_of_the_safety_case(demo):
    """Rows that need a decision or rest on an assumption were left out: the demo engine read 0 failed and 5 not checked."""
    from bsep_sim.report import safety_case as sc
    r = _solved(demo)
    rows, case = diff.open_checks(r), sc.from_report(collect.ReportData(demo, r))
    n = case.counts()
    assert len(rows) == n[sc.FAILED] + n[sc.OPEN] + n[sc.REVIEW] + n[sc.ASSUMED] and n[sc.REVIEW] and n[sc.ASSUMED]
    assert f"{n[sc.OPEN]} not checked, {n[sc.REVIEW]} need a decision, {n[sc.ASSUMED]} rest on an assumption" in diff.headline("A", rows)
    assert {"Hot-wall temperature", "Silica layer", "Heat load", "Wall yield, steady"} <= {x["check"] for x in rows}


def test_a_bare_throat_is_not_a_cooler_design(demo):
    """With the jacket from 20 mm on, the chamber and the throat are bare. The comparison read 1049 K against 1163 K and nothing failed."""
    from bsep_sim.report import safety_case as sc
    k = json.loads(demo.model_dump_json())["cooling"][0]
    bare = _with(demo, cooling=[dict(k, x_from=0.02)])
    r = _solved(bare)
    assert r.summary["T_wg_max"] < 1100
    rows = {x["check"]: x for x in diff.open_checks(r)}
    w = rows["Wall outside the cooling jacket"]
    assert w["state"] == sc.OPEN and w["result"].startswith("221 mm of the wall") and w["subject"] == sc.SUBJECTS[0][0]
    hot = next(x for x in sc.from_report(collect.ReportData(bare, r)).rows if x["check"] == "Hot-wall temperature")
    assert "under the jacket, the wall outside it has no result" in hot["result"]
    assert "Wall outside the cooling jacket" not in {x["check"] for x in diff.open_checks(_solved(demo))}


def test_a_ceramic_coating_is_an_assumption_like_the_silica_layer(demo):
    """0.3 mm of ceramic took the wall from 1373 K to 752 K, inside its limit."""
    from bsep_sim.report import safety_case as sc
    c = _with(demo, deposit=None, coating=dict(thickness=3e-4, conductivity=1.0))
    rows = {x["check"]: x for x in sc.from_report(collect.ReportData(c, _solved(c))).rows}
    assert rows["Hot-wall temperature"]["status"] == "RELIES ON LAYER" and rows["Hot-wall temperature"]["state"] == sc.ASSUMED
    assert rows["Coating"]["state"] == sc.ASSUMED and rows["Coating"]["subject"] == sc.SUBJECTS[0][0]


MEOP, FACTORS, PROOF = "Maximum expected pressure covers the running jacket", "Proof and burst factors", "Jacket and closeout at proof pressure"


@pytest.mark.parametrize("change, row", [(dict(meop_g=30e5), MEOP), (dict(proof_factor=0.01), FACTORS), (dict(proof_factor=0.9), FACTORS), (dict(meop_g=20e5, proof_factor=3.0), MEOP)])
def test_a_test_pressure_that_shows_nothing_is_not_a_pass(demo, change, row):
    """The jacket runs at 54 bar(g). The row of the pressure or of the factors carries the failure, and the proof row keeps the margin it was worked out with."""
    c = _with(demo, structures={**json.loads(demo.model_dump_json())["structures"], **change})
    rows = {x[0]: x for x in document.checks(collect.ReportData(c, _solved(c)))}
    assert rows[row][3] == "FAIL", rows[row]
    assert rows[PROOF][3] == "PASS"
    good = {x[0]: x for x in document.checks(collect.ReportData(demo, _solved(demo)))}
    assert {good[k][3] for k in (MEOP, FACTORS, PROOF)} == {"PASS"}


def test_a_shutdown_that_was_not_followed_long_enough_is_not_a_pass(demo):
    """With t_after 0.02 s and 20 bar held the row read "none", although the coolant boils later. The run ends 5 ms after the last of the chamber pressure."""
    from bsep_sim.engine import analysis
    c = _with(demo, transient=dict(profile="ramp", burn=2.0, t_after=0.02, p_hold=20e5, n_stations=12))
    r = _solved(c)
    row = {x[0]: x for x in document.checks(collect.ReportData(c, r, run=analysis.transient(r, c.transient)))}["Transient: coolant bulk boiling"]
    assert row[3] == "NOT CHECKED" and row[1] == "not decided" and "ends 0.005 s after cut-off" in row[2], row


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
