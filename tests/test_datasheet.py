# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One-page datasheet (bsep_sim/report/datasheet.py) and the PDF of the design report (bsep_sim/report/pdf.py)."""
import csv
import importlib.util
import re
import tomllib
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.report import datasheet as D

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
EX = ROOT / "configs/example_1kN_50bar.yaml"


def pages(path):
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", Path(path).read_bytes()))


@pytest.fixture(scope="module")
def demo_ds():
    cfg = io.load(DEMO)
    cfg = cfg.model_copy(update=dict(limits={**cfg.limits, "rib_min": dict(min=0.8e-3, unit="m", label="Rib between channels", source="typical LPBF printable floor")}))
    res = analyze(cfg, ipa_table=True)
    bare = analyze(cfg.model_copy(update=dict(deposit=None)), ipa_table=True)
    return D.build(cfg, res=res, bare=bare, config_path="configs/demo_3kN_40bar.yaml")


def by(ds, text):
    return next(r for r in ds.rows if text in r.quantity)


def test_every_row_has_a_status_a_limit_and_a_source(demo_ds):
    assert len(demo_ds.rows) >= 25
    for r in demo_ds.rows:
        assert r.status in D.STATUS_CLASS and r.limit and r.source and r.check
    assert {r.status for r in demo_ds.rows} == {"input", "cross-checked", "UNVALIDATED"}      # nothing here is validated, and none is claimed so


def test_wall_temperature_with_and_without_the_silica_layer(demo_ds):
    w, b = by(demo_ds, "WITH the assumed 25 um silica"), by(demo_ds, "bare wall, NO silica")
    assert w.status == b.status == "UNVALIDATED"
    tw, tb = float(w.value.split()[0]), float(b.value.split()[0])
    assert tb > tw + 100                                                   # the layer is worth well over 100 K on this design
    assert "1255" in w.limit and "caution 1033" in w.limit and "OUTSIDE" in b.check
    assert "silica" in " ".join(D.caveats(demo_ds)).lower() and "UNVALIDATED" in " ".join(D.caveats(demo_ds))


def test_c_star_efficiency_is_stated_and_marked_an_input(demo_ds):
    assert "c* eff. 0.93" in by(demo_ds, "Isp, sea level, delivered").quantity
    assert by(demo_ds, "Isp, sea level, ideal").status == "cross-checked" and "hand/sim" in by(demo_ds, "Isp, sea level, ideal").source
    assert by(demo_ds, "Chamber pressure").status == "input"


def test_printability_minimums_and_feed_margin_come_with_their_limits(demo_ds):
    ch, rib = by(demo_ds, "Smallest channel"), by(demo_ds, "Minimum rib")
    assert ch.limit.startswith(">= 1 mm") and float(ch.value.split()[0]) == pytest.approx(1.16, abs=5e-3)          # 1.21 configured, drawn narrower behind the throat
    assert rib.limit.startswith(">= 0.8 mm") and rib.check.startswith("inside")
    fm = by(demo_ds, "Fuel pressure margin")
    assert fm.limit.startswith(">= 0 bar") and float(fm.value.split()[0]) == pytest.approx(demo_ds.res.summary["fuel_p_margin"] / 1e5, rel=1e-3)


def test_html_is_self_contained_and_pdf_is_one_page(demo_ds, tmp_path):
    paths = D.write(demo_ds, tmp_path / "demo.pdf")
    html = paths["html"].read_text(encoding="utf-8")
    assert html.count("<svg") == 3 and not re.search(r"(src|href)=\"https?:", html) and "<link" not in html
    assert "UNVALIDATED" in html and "NO silica" in html and "WITH the assumed" in html
    assert pages(paths["pdf"]) == 1
    assert b"/FontFile2" in paths["pdf"].read_bytes()                       # text is embedded, not outlines


def test_cli_datasheet_on_a_plain_design(tmp_path, capsys):
    out = tmp_path / "ex.pdf"
    assert cli.main(["datasheet", str(EX), "-o", str(out)]) == 3               # the hot wall is over its limit, as in `bsep run`
    text = capsys.readouterr().out
    assert "UNVALIDATED" in text and "no silica layer in this design" in text
    assert pages(out) == 1 and out.with_suffix(".html").exists()


def test_report_pdf_keeps_caveats_units_and_figures(tmp_path):
    from bsep_sim.report import document
    from bsep_sim.report.collect import ReportData
    cfg = io.load(DEMO)
    d = ReportData(cfg, analyze(cfg, ipa_table=True), "configs/demo_3kN_40bar.yaml", band_note="skipped", transient_note="skipped")
    d.timings = {"total_s": 1}
    paths = document.write(d, tmp_path / "rep", formats=("html", "pdf"))
    doc = document.layout(d)
    text = " ".join(str(b) for b in doc.blocks)
    assert "RELIES ON LAYER" in text and "silica layer" in text.lower() and "MW/m²" in text    # the blocks the PDF is drawn from
    assert document.fg.KEEP_FIG is False
    data = paths["pdf"].read_bytes()
    assert pages(paths["pdf"]) >= 4 and b"/FontFile2" in data
    assert len(re.findall(rb"/Subtype\s*/Image", data)) >= 4                                   # report figures placed at 300 dpi
    assert b"MediaBox [ 0 0 595" in data or b"/MediaBox [0 0 595" in data                       # A4 portrait


def test_cli_report_accepts_pdf_flag():
    a = cli.parser().parse_args(["report", "x.yaml", "--pdf"])
    assert a.pdf is True


# --- rank of each number, one printed page, and the sheet from bsep report (#53, #54) ---------------------------------------------------------------------------------

def _table():
    return {r["id"]: r for r in csv.DictReader((ROOT / "docs/status/features.csv").read_text(encoding="utf-8").splitlines())}


def test_every_number_has_the_rank_of_its_model(demo_ds):
    t = _table()
    assert set(D.FEATURE.values()) - {""} <= set(t)
    for r in demo_ds.rows:
        assert r.rank == "-" or r.rank.split() == [t[r.rank.split()[1]]["rank"], r.rank.split()[1]], r.quantity
    assert {r.quantity.split(" (")[0].split(",")[0] for r in demo_ds.rows if r.rank == "-"} == {"Thrust", "Chamber pressure Pc", "O/F", "Characteristic length L*",      # values of the design file
                                                                                                "Peak hot-wall T", "Coolant Reynolds number", "Jacket pressure drop"}      # no comparison of their own
    assert by(demo_ds, "Isp, sea level, delivered").rank.endswith("E07") and by(demo_ds, "Fuel pressure margin").rank.endswith("E14")
    html = D.to_html(demo_ds)
    assert html.index("<th>This engine</th>") < html.index("<th>Evidence for the model (1 to 5)</th>") and html.count('<td class="r">') == len(demo_ds.rows) and by(demo_ds, "Peak hot-wall heat flux").rank in html


def test_a_high_model_rank_does_not_read_as_a_pass_for_this_engine(demo_ds, monkeypatch, tmp_path):
    """The heat flux: its model has rank 5, and this engine has not been fired."""
    from bsep_sim.report import pdf
    w = by(demo_ds, "Peak hot-wall heat flux")
    assert w.rank.startswith("5") and w.status == "UNVALIDATED" and w.engine == "not compared with a test"
    html = D.to_html(demo_ds)
    row = next(r for r in html.split("<tr>") if "Peak hot-wall heat flux" in r)
    cells = re.findall(r'<td class="([^"]*)">([^<]*)</td>', row)
    assert ("st warn", "not compared with a test") in cells and ("r", w.rank) in cells                      # the rank has no colour class
    assert not re.search(r"\.r\b[^{]*\{[^}]*color", D.CSS)
    seen = []
    table = pdf.Pages.table
    monkeypatch.setattr(pdf.Pages, "table", lambda self, cols, rows, **kw: (seen.append((cols, rows, kw)), table(self, cols, rows, **kw))[1])
    D.to_pdf(demo_ds, tmp_path / "s.pdf")
    cols, rows, kw = seen[-1]
    assert cols[2:4] == ["This engine", "Evidence for the model (1 to 5)"] and kw["status_col"] == 2
    assert pdf.status_color("not compared with a test", kw["status_map"]) == pdf.COLOR["warn"]
    js = (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    assert "['This engine'], ['Evidence for the model (1 to 5)']" in js


def test_the_rank_follows_the_table(tmp_path, monkeypatch):
    f = tmp_path / "features.csv"
    f.write_text("id,rank\nH01,2\n", encoding="utf-8")
    monkeypatch.setattr(D, "FEATURES", f)
    assert D._rank("Peak hot-wall heat flux", D._ranks()) == "2 H01" and D._rank("Chamber pressure Pc", D._ranks()) == "-"
    monkeypatch.setattr(D, "FEATURES", tmp_path / "none.csv")
    assert D._rank("Peak hot-wall heat flux", D._ranks()) == "? H01"
    assert D._rank("Something new", {}) == "?"


def test_a_long_check_wraps_and_bold_text_stays_in_its_column():
    """"NOT A CLEAR PASS" with its reason made its column so wide that the sheet took two pages, and the bold status was wrapped with the width of thin text."""
    from bsep_sim.report import pdf
    assert ".st.ck{white-space:normal}" in D.CSS
    pg = pdf.Pages("t", "f", landscape=True)
    pg.W = 3.0
    pg.table(["a", "b", "c"], [["x" * 5, "not compared with a test", "y " * 60]], status_col=1, size=5.3, pad=0.016)
    shown = [t for t in pg.ax.texts if t.get_text().startswith("not compared")][0]
    room = [t for t in pg.ax.texts if t.get_text().startswith("y ")][0].get_position()[0] - shown.get_position()[0]
    assert max(pg.meas.width(x, 5.3, "bold") for x in shown.get_text().split("\n")) <= room


def test_a_result_does_not_borrow_the_evidence_of_another(demo_ds):
    """H01 is validated for heat flux and coolant temperature rise. The wall temperature and the jacket pressure drop of no engine were compared."""
    for q in ("bare wall, NO silica", "WITH the assumed 25 um silica", "Jacket pressure drop"):
        r = by(demo_ds, q)
        assert r.rank == "-" and "No rank: no " in r.source and "measured on a compared engine" in r.source and r.engine == "not compared with a test"
    assert by(demo_ds, "Coolant outlet temperature").rank.split()[1] == "H01" and "No rank" not in by(demo_ds, "Coolant outlet temperature").source


def test_with_a_given_throat_the_thrust_is_the_result():
    """The same engine with the throat radius in the file: the throat is the input and the thrust is calculated, with evidence of its own."""
    from bsep_sim.engine.config import EngineConfig
    c = io.load(ROOT / "configs/demo_3kN_40bar.yaml")
    d = c.model_dump(mode="json")
    d["chamber"].update(thrust=None, r_t=0.0126)
    d.update(cooling=None, structures=None, transient=None, injector=None, deposit=None, losses=None)
    ds = D.build(EngineConfig.model_validate(d))
    f, t = by(ds, "Thrust, sea level, 1-D, from the throat"), by(ds, "Throat diameter")
    hand = 3000.0 * (0.0126 / 0.0126054) ** 2                                                     # thrust goes with the throat area
    assert float(f.value.split()[0]) == pytest.approx(hand, rel=1e-3) and f.status == "cross-checked" and f.rank.split()[1] == "E02" and "chamber.thrust" not in f.source
    assert t.value == "25.2 mm" and t.status == "input" and t.rank == "-" and "chamber.r_t" in t.source
    assert not any("design target" in r.quantity for r in ds.rows)
    d["chamber"].update(thrust=3000.0, r_t=None)
    ds = D.build(EngineConfig.model_validate(d))
    assert by(ds, "Thrust, sea level, ideal 1-D (design target)").status == "input" and by(ds, "Throat diameter").status == "cross-checked"


def test_every_row_that_the_sheet_can_have_names_its_feature():
    """Read from the code, so that a new row without a feature is found although no example shows it."""
    code = (ROOT / "bsep_sim/report/datasheet.py").read_text(encoding="utf-8")
    names = re.findall(r'(?:add\("[A-Z][a-z]+", |wall_row\()f?"([^"]+)"', code) + ["Fuel flow", "Oxidiser flow", "Smallest channel dimension", "Minimum rib between channels", "Liner thickness, minimum"]
    assert len(names) > 28 and [n for n in names if n != "{nm} flow" and D._rank(n, {}) == "?" ] == []


@pytest.mark.parametrize("name", [p.stem for p in sorted((ROOT / "configs").glob("*.yaml")) if "flight" not in p.stem])
def test_every_example_gives_a_sheet(name, tmp_path):
    """Also the one without cooling, whose drawings stopped on a missing list of circuits."""
    ds = D.build(io.load(ROOT / f"configs/{name}.yaml"))
    paths = D.write(ds, tmp_path / "s")
    assert pages(paths["pdf"]) == 1 and all(r.rank for r in ds.rows)
    if ds.cfg.cooling is not None:          # the same limit and the same answer as the design checks of `bsep run`: the end of the yield table, 1089 K, for the N2O examples
        from bsep_sim.engine.wall_limit import wall_limit
        w, r, T = wall_limit(ds.cfg, tensile_table=True), next(r for r in ds.rows if r.quantity.startswith("Peak hot-wall T")), ds.res.summary["T_wg_max"]
        assert r.limit.startswith(f"<= {w.limit:.4g} K") and r.check.startswith("OUTSIDE") == (w.judge(T) == "FAIL"), (r.limit, r.check)


def test_the_wall_limit_is_the_end_of_the_yield_table():
    ds = D.build(io.load(ROOT / "configs/example_2kN_30bar_n2o_ipa.yaml"))
    r = by(ds, "Peak hot-wall T")
    assert r.limit.startswith("<= 1089 K") and r.check.startswith("OUTSIDE by 66")
    assert D._limits(ds.cfg)[0].T_wg_limit == pytest.approx(1088.7, abs=0.1)          # the line in the figure


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="playwright not installed")
def test_the_html_prints_on_one_page(demo_ds):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.set_content(D.to_html(demo_ds))
        pdf = page.pdf(prefer_css_page_size=True)
        b.close()
    assert len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf)) == 1


def test_bsep_report_writes_the_sheet(tmp_path, capsys):
    assert cli.main(["report", str(EX), "--quick", "--pdf", "--datasheet", "-o", str(tmp_path)]) == cli.EXIT_FAILED          # the hot wall of this example fails
    assert pages(tmp_path / "datasheet.pdf") == 1 and "Evidence for the model" in (tmp_path / "datasheet.html").read_text(encoding="utf-8") and pages(tmp_path / "report.pdf") >= 4
    assert "datasheet.pdf" in capsys.readouterr().out


def test_the_public_copy_does_not_quote_a_missing_comparison(demo_ds):
    s = by(demo_ds, "Coolant outlet").source
    assert "pred/meas files" not in s and ("no measured fire" in s or re.search(r"pred/meas \d", s))


def test_pdf_needs_nothing_beyond_the_package():
    req = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    assert any(r.startswith("matplotlib") for r in req)
    for f in ("pdf.py", "datasheet.py"):
        assert not re.search(r"subprocess|weasyprint|playwright|reportlab|selenium", (ROOT / "bsep_sim/report" / f).read_text(encoding="utf-8"))
    doc = (ROOT / "docs/install.md").read_text(encoding="utf-8")
    assert "## PDF output" in doc and "bsep report CONFIG --pdf" in doc
