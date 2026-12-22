# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One-page datasheet (bsep_sim/report/datasheet.py) and the PDF of the design report (bsep_sim/report/pdf.py)."""
import re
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
    assert ch.limit.startswith(">= 1 mm") and float(ch.value.split()[0]) == pytest.approx(1.21, abs=5e-3)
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
