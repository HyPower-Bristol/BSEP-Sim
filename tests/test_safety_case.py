# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Safety case page (bsep_sim/report/safety_case.py, docs/models/safety-case.md)."""
import re
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.report import collect, document
from bsep_sim.report import safety_case as sc

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
EXAMPLES = [p.stem for p in sorted((ROOT / "configs").glob("*.yaml")) if "flight" not in p.stem]


def _tables(md):
    """Rows of every table of a Markdown file as {heading of the table: [cells]}, read with no code of the package."""
    out, head = [], None
    for line in md.splitlines():
        if not line.startswith("|"):
            head = None
            continue
        cells = [re.sub(r"^\*\*(.*)\*\*$", r"\1", c.strip()).replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if head is None:
            head = cells
        elif not set("".join(cells)) <= set("-:"):
            out.append((tuple(head), cells))
    return out


def _with(**kw):
    return EngineConfig.model_validate({**io.load(DEMO).model_dump(mode="json"), **kw})


@pytest.fixture(scope="module")
def demo():
    return collect.build(io.load(DEMO), config_path="tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", band=False, transient=False)


@pytest.mark.parametrize("name", EXAMPLES)
def test_every_check_of_the_written_report_is_on_the_written_page(name, tmp_path):
    d = collect.build(io.load(ROOT / f"configs/{name}.yaml"), band=False, transient=False)
    document.write(d, tmp_path / "r", formats=("md",))
    sc.write(sc.from_report(d), tmp_path / "s", formats=("md",))
    report = [c for h, c in _tables((tmp_path / "r/report.md").read_text(encoding="utf-8")) if h[:5] == ("check", "result", "criterion", "status", "section")]
    page = [c for h, c in _tables((tmp_path / "s/safety_case.md").read_text(encoding="utf-8")) if h[:2] == ("subject", "check")]
    assert len(report) >= 5
    for check, result, criterion, status, section, *_ in report:
        got = [c for c in page if c[1] == check and c[2] == criterion and c[3] == result]
        assert len(got) == 1 and got[0][5] == f"{status} ({section})", check
        assert got[0][4] == {"FAIL": "FAILED", "PASS": "INSIDE LIMIT IN THE MODEL", "NOT CHECKED": "NOT CHECKED", "NOT RUN": "NOT CHECKED", "NO DATA": "NOT CHECKED", "REVIEW": "REVIEW",
                             "INFO": "NO LIMIT"}.get(status, "ASSUMED"), check
    extra = [c for c in page if c[5].startswith(("NOT CHECKED", "NOT RUN")) or c[1] == "Hand calculations"]
    assert len(page) == len(report) + len([c for c in extra if not any(c[1] == r[0] for r in report)])


def test_open_rows_come_first_and_nothing_reads_as_an_approval(demo, tmp_path):
    s = sc.from_report(demo)
    states = [list(sc.STATES).index(r["state"]) for r in s.rows]
    assert states == sorted(states) and list(sc.STATES)[:2] == [sc.FAILED, sc.OPEN]
    paths = sc.write(s, tmp_path)
    html, md = paths["html"].read_text(encoding="utf-8"), paths["md"].read_text(encoding="utf-8")
    for t in (html, md):
        assert t.index("gives no approval") < t.index("Failed (") < t.index("Not checked (") < t.index("Inside their limit in the model (")
        assert not re.search(r"\b(approved|is safe|safe to|cleared|go for|signed|signature)\b", t, re.I)
    assert 'class="st ok"' not in html                                                          # no pass colour
    assert sc.layout(s).blocks[0] == ("p", sc.STATEMENT) and paths["pdf"].stat().st_size > 20_000                # the PDF is drawn from the same blocks
    assert "design report" not in html


def test_a_requirement_does_not_read_as_a_result(demo, tmp_path):
    """The chug row of the demo engine is over its limit. Its requirement used to say "unconditionally stable" beside it."""
    r = next(r for r in sc.from_report(demo).rows if r["check"].startswith("Chug"))
    assert r["state"] == sc.REVIEW and float(r["result"].split()[-1]) > 1 and r["criterion"].startswith("< 1")
    assert "| subject | check | required, or why it is open | result |" in sc.write(sc.from_report(demo), tmp_path, formats=("md",))["md"].read_text(encoding="utf-8")


def test_the_subjects_without_a_check_are_always_there(demo, tmp_path):
    md = sc.write(sc.from_report(demo), tmp_path, formats=("md",))["md"].read_text(encoding="utf-8")
    assert any(a == "A wall without a cooling jacket" for a, _ in sc.OUTSIDE)
    words = {11: "Eleven", 12: "Twelve"}[len(sc.OUTSIDE)]
    assert f"- {words} subjects without" in (ROOT / "docs/models/safety-case.md").read_text(encoding="utf-8")
    assert len(sc.OUTSIDE) >= 11 and all(f"| {a} | {why} | **NOT CHECKED** |" in md for a, why in sc.OUTSIDE)
    assert "is not complete" in md


def test_a_status_the_page_does_not_know_is_not_checked(demo, monkeypatch):
    monkeypatch.setattr(document, "checks", lambda d: [["New check", "1", "x", "LOOKS FINE", "Cooling"], ["Nozzle flow", "1", "x", "PASS", "Performance"]])
    rows = {r["check"]: r["state"] for r in sc.from_report(demo).rows}
    assert rows["New check"] == sc.OPEN and rows["Nozzle flow"] == sc.INSIDE


def test_a_check_that_the_report_leaves_out_gets_a_row(demo):
    names = {r[0] for r in document.checks(demo)}
    rows = {r["check"]: r for r in sc.from_report(demo).rows}
    for n, why in (("Cooling relies on the model's over-prediction", "not run"), ("Fuel flow limit", "feed.mdot_fuel_max is not given")):
        assert (n in names) == n.startswith("Cooling") and rows[n]["state"] == sc.OPEN and why in rows[n]["criterion"]
    bare = sc.build(io.load(ROOT / "configs/example_2kN_30bar_n2o_ethanol90.yaml"), quick=True)
    got = {r["check"] for r in bare.of(sc.OPEN)}
    assert {"No check: the combustion oscillates", "No check: the part is outside a limit of its design file", "Hot-wall temperature", "Wall strength"} <= got


def test_the_stricter_hot_wall_limit_applies_and_the_row_says_which(demo):
    """The demo wall is at 1163 K and the strength data of its liner end at 1255 K."""
    def row(limit):
        d = collect.build(_with(limits={"T_wg_max": dict(max=limit, unit="K", source="made-up")}), band=False, transient=False)
        return next(r for r in sc.from_report(d).rows if r["check"] == "Hot-wall temperature")
    own, high = row(1100.0), row(1400.0)
    assert own["state"] == sc.FAILED and "the design's own limit" in own["criterion"] and "1100 K" in own["criterion"]
    assert high["state"] == sc.ASSUMED and "1255 K" in high["criterion"] and "1400 K is above the 1255 K" in high["criterion"] and "was not used" in high["criterion"]


def test_failed_and_pending_checks_of_the_program_are_named(demo):
    s = sc.from_report(demo)
    want = [r["id"] for r in demo.registry if r["status"] in ("FAILED", "PENDING", "BLOCKED")]
    assert want and [r["id"] for r in s.registry] == want
    assert "This run left out 3 checks that the program can do: Cooling relies on the model's over-prediction; Transient: coolant bulk boiling; Start-up wall yield." in s.headline()
    n = sum(r["status"] == "PENDING" for r in s.registry)
    assert f"{n} pending" in s.headline()
    demo2 = collect.ReportData(demo.cfg, demo.res, registry=[], registry_note="registry not available: made up")
    t = sc.from_report(demo2)
    assert next(r for r in t.rows if r["check"] == "Verification registry")["state"] == sc.OPEN
    assert any(b[0] == "p" and "nothing is known about its entries" in b[1] for b in sc.layout(t).blocks)


def test_command_and_exit_codes(tmp_path, capsys, monkeypatch):
    assert cli.main(["safety-case", str(DEMO), "--quick", "-o", str(tmp_path / "a")]) == 3                        # its wall yields at every fire
    out = capsys.readouterr().out
    assert "gives no approval" in out and "Not checked (" in out and "No check in the program" in out and {p.name for p in (tmp_path / "a").iterdir()} == {"safety_case.html", "safety_case.md", "safety_case.pdf"}
    assert cli.main(["safety-case", str(DEMO), "--quick", "--strict", "-o", str(tmp_path / "a")]) == 3
    capsys.readouterr()
    from types import SimpleNamespace
    for status, section, code in (("PASS", "Cooling", 0), ("REVIEW", "Verification", 0), ("REVIEW", "Cooling", 3), ("RELIES ON RESIDUAL", "Residual band", 3), ("NOT RUN", "Residual band", 0)):
        rows = [sc._row("Hot-wall temperature", "-", "-", status, section)]
        with monkeypatch.context() as m:
            m.setattr(sc, "write", lambda s, *a, **k: {})
            m.setattr(sc, "build", lambda *a, **k: sc.SafetyCase(SimpleNamespace(name="x"), None, rows))
            assert cli.main(["safety-case", str(DEMO), "--strict"]) == code, (status, section)
            assert cli.main(["safety-case", str(DEMO)]) == 0
        capsys.readouterr()
    assert cli.main(["safety-case", str(ROOT / "tests/data/designs-before-alpha-2/example_1kN_50bar.yaml"), "--quick", "-o", str(tmp_path / "b")]) == 3
    assert "FAILED: " in capsys.readouterr().out


def test_the_app_task_and_page(tmp_path, monkeypatch):
    import json
    from bsep_sim.server import inputs, tier3, wiring
    monkeypatch.setattr(inputs, "RUNS", tmp_path)
    d = wiring.safety_case(io.load(DEMO), {}, tier3.Ctx())
    json.dumps(d)
    assert d["statement"] == sc.STATEMENT and sum(d["counts"].values()) == len(d["rows"]) and len(d["outside"]) == len(sc.OUTSIDE)
    assert (tmp_path / d["files"]["html"]).is_file() and wiring.TASKS["safety_case"] is wiring.safety_case
    js = (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    page = js[js.index("const pgSafety"):js.index("const wireSafety")]
    assert "d.statement" in page and "d.outside" in page and "GL.pass" not in page and "'ok'" not in page and "'r:safety': pgSafety" in js


def test_every_note_of_the_analysis_is_on_the_page(tmp_path):
    """Notes that the report counts as information were left out, among them the closed jacket that needs relief and the liner that buckles without its ribs."""
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.report.collect import ReportData
    from bsep_sim.report.document import severity
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    r = analyze(cfg, ipa_table=True)
    s = sc.from_report(ReportData(cfg, r))
    md = sc.write(s, tmp_path, formats=("md",))["md"].read_text(encoding="utf-8")
    assert "needs relief or an open outlet" in md and "liner with no rib/closeout support would buckle" in md
    got = sc.to_dict(s)["notes"]
    assert sorted(got) == sorted(r.flags) and [severity(f) for f in got] == sorted((severity(f) for f in got), key=("bad", "warn", "info").index)


def test_a_required_factor_below_one_needs_a_decision():
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.report.collect import ReportData
    d = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_dump(mode="json")
    d["structures"]["required_sf_yield"] = 0.05
    cfg = EngineConfig.model_validate(d)
    row = next(x for x in sc.from_report(ReportData(cfg, analyze(cfg, ipa_table=True))).rows if x["check"] == "Wall yield, steady")
    assert row["status"] == "PASS" and row["state"] == sc.REVIEW and "accepts that the wall yields" in row["criterion"]
