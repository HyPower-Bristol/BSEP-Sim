# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One-page datasheet (bsep_sim/report/datasheet.py) and the PDF of the design report (bsep_sim/report/pdf.py)."""
import csv
import importlib.util
import re
import tomllib
from pathlib import Path

import pytest

from bsep_sim import cli, ranks
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.report import datasheet as D

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
EX = ROOT / "tests/data/designs-before-alpha-2/example_1kN_50bar.yaml"


def pages(path):
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", Path(path).read_bytes()))


@pytest.fixture(scope="module")
def demo_ds():
    cfg = io.load(DEMO)
    cfg = cfg.model_copy(update=dict(limits={**cfg.limits, "rib_min": dict(min=0.8e-3, unit="m", label="Rib between channels", source="typical LPBF printable floor")}))
    res = analyze(cfg, ipa_table=True)
    bare = analyze(cfg.model_copy(update=dict(deposit=None)), ipa_table=True)
    return D.build(cfg, res=res, bare=bare, config_path="tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")


def by(ds, text):
    return next(r for r in ds.rows if text in r.quantity)


def test_every_row_has_a_status_a_limit_and_a_source(demo_ds):
    assert len(demo_ds.rows) >= 25
    for r in demo_ds.rows:
        assert r.status in D.STATUS_CLASS and r.limit and r.source and r.check
    assert demo_ds.rows[0].quantity == "Design checks" and {r.status for r in demo_ds.rows[1:]} == {"input", "cross-checked", "UNVALIDATED"}      # nothing here is validated, and none is claimed so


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
    assert ch.limit.startswith(">= 1 mm") and float(ch.value.split()[0]) == pytest.approx(1.20, abs=5e-3)          # 1.21 configured, and drawn at that width at every depth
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
    d = ReportData(cfg, analyze(cfg, ipa_table=True), "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", band_note="skipped", transient_note="skipped")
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
    """The words of ranks.py, which the report prints too. The sheet had a table of its own, and gave no rank to the wall temperature that the report ranked 4."""
    assert set(D.TOPIC.values()) - {""} <= set(ranks.TOPIC)
    for r in demo_ds.rows:
        assert r.rank == "-" or re.fullmatch(r"[2-5] (Validated|Verified|Works, unchecked|Partial)", r.rank), r.quantity
    assert {r.quantity.split(" (")[0].split(",")[0] for r in demo_ds.rows if r.rank == "-"} == {"Design checks", "Thrust", "Chamber pressure Pc", "O/F", "Characteristic length L*"}      # values of the design file
    html = D.to_html(demo_ds)
    assert html.index("<th>This engine</th>") < html.index("<th>Evidence for the model (1 to 5)</th>") and html.count('<td class="r">') == len(demo_ds.rows)


@pytest.mark.parametrize("quantity, key", [("WITH the assumed 25 um silica", "T_wg_max"), ("Peak hot-wall heat flux", "q_max"), ("Coolant outlet", "c0_T_out"), ("Jacket pressure drop", "c0_dp"), ("Coolant Reynolds", "coolant_Re_min"),
                                           ("Total propellant flow", "mdot"), ("Throat diameter", "d_t_mm"), ("Isp, sea level, delivered", "isp_sl_delivered"), ("Fuel pressure margin", "fuel_p_margin"), ("Min yield", "min_sf_yield")])
def test_the_sheet_and_the_report_give_one_rank(demo_ds, quantity, key):
    assert by(demo_ds, quantity).rank == ranks.text(ranks.topic_of_key(key))


def test_the_pressure_part_checks_are_counted_once(demo_ds):
    """11 in the verdict and 12 under Structures: fatigue has a row of its own and was in the second count."""
    assert int(re.search(r"(\d+) pressure-part check", demo_ds.rows[0].source)[1]) == int(re.search(r"(\d+) not checked", by(demo_ds, "Pressure-part checks").value)[1])


def test_no_setting_names_bare_codes_or_dashes_for_units(demo_ds):
    text = " ".join(" ".join((r.value, r.rank, r.limit, r.check, r.source)) for r in demo_ds.rows) + D.LEGEND + " ".join(D.caveats(demo_ds))
    assert not re.search(r"\bconfig [a-z]|[a-z]+_[a-z]|\b[A-Z]\d\d\b|\bbsep\b", text)
    assert by(demo_ds, "O/F").value == "1.2" and not any(r.value.endswith(" -") for r in demo_ds.rows)


def test_the_wall_margin_is_that_of_the_hotter_value(demo_ds):
    r = by(demo_ds, "WITH the assumed 25 um silica")
    assert r.check.startswith("inside by 63.") and "in the 2-D section" in r.check and "2-D section 1191 K" in r.source          # 1255 - 1191, not 1255 - 1164


def test_the_drawings_keep_one_scale_and_the_legend_is_off_the_curves(demo_ds):
    import matplotlib.pyplot as plt
    w = {k: float(re.search(r'width="([\d.]+)pt"', v)[1]) for k, v in D.svg_figures(demo_ds).items()}
    assert max(w.values()) / min(w.values()) < 1.05, w                                           # the section was cut to a third of the width, and its text grew when it was spread out again
    fig, ax = plt.subplots(figsize=(5.4, 2.6))
    D.draw_wall(ax, demo_ds)
    fig.tight_layout()
    fig.canvas.draw()
    assert ax.get_legend().get_window_extent().y1 < ax.get_window_extent().y0
    plt.close(fig)


def test_a_high_model_rank_does_not_read_as_a_pass_for_this_engine(demo_ds, monkeypatch, tmp_path):
    """The heat flux: its model is checked, and this engine has not been fired."""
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
    monkeypatch.setattr(ranks, "features", lambda: {"H01": dict(rank=2, name=ranks.NAMES[2], feature="", evidence="", notes="")})
    assert D._rank("Peak hot-wall heat flux") == "2 Partial" and D._rank("Chamber pressure Pc") == "-"
    monkeypatch.setattr(ranks, "features", dict)
    assert D._rank("Peak hot-wall heat flux") == ranks.NOT_SHOWN and D._rank("Something new") == "?"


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
    """The march is validated for heat flux. The wall temperature of no engine was compared, so it does not read 5 Validated."""
    for q in ("bare wall, NO silica", "WITH the assumed 25 um silica"):
        r = by(demo_ds, q)
        assert _table()["H01"]["rank"] == "5" and r.rank == "4 Verified" and "no wall temperature was measured on a compared engine" in r.source and r.engine == "not compared with a test"


def test_with_a_given_throat_the_thrust_is_the_result():
    """The same engine with the throat radius in the file: the throat is the input and the thrust is calculated, with evidence of its own."""
    from bsep_sim.engine.config import EngineConfig
    c = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    d = c.model_dump(mode="json")
    d["chamber"].update(thrust=None, r_t=0.0126)
    d.update(cooling=None, structures=None, transient=None, injector=None, deposit=None, losses=None)
    ds = D.build(EngineConfig.model_validate(d))
    f, t = by(ds, "Thrust, sea level, 1-D, from the throat"), by(ds, "Throat diameter")
    hand = 3000.0 * (0.0126 / 0.0126054) ** 2                                                     # thrust goes with the throat area
    assert float(f.value.split()[0]) == pytest.approx(hand, rel=1e-3) and f.status == "cross-checked" and f.rank == ranks.text("perf") and "set in the design" not in f.source
    assert t.value == "25.2 mm" and t.status == "input" and t.rank == "-" and "throat radius" in t.source
    assert not any("design target" in r.quantity for r in ds.rows)
    d["chamber"].update(thrust=3000.0, r_t=None)
    ds = D.build(EngineConfig.model_validate(d))
    assert by(ds, "Thrust, sea level, ideal 1-D (design target)").status == "input" and by(ds, "Throat diameter").status == "cross-checked"


def test_every_row_that_the_sheet_can_have_names_its_feature():
    """Read from the code, so that a new row without a feature is found although no example shows it."""
    code = (ROOT / "bsep_sim/report/datasheet.py").read_text(encoding="utf-8")
    names = re.findall(r'(?:add\("[A-Z][a-z]+", |wall_row\()f?"([^"]+)"', code) + ["Fuel flow", "Oxidiser flow", "Smallest channel dimension", "Minimum rib between channels", "Liner thickness, minimum"]
    assert len(names) > 28 and [n for n in names if n != "{nm} flow" and D._rank(n) == "?" ] == []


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
    ds = D.build(io.load(ROOT / "tests/data/release-0.1.0-alpha.1/example_2kN_30bar_n2o_ipa.yaml"))      # as first released, with a wall over its limit
    r = by(ds, "Peak hot-wall T")
    assert r.limit.startswith("<= 1089 K") and r.value == "1158 K" and r.check == "OUTSIDE by 69.4 K in the 2-D section" and "the 1-D march gives 1155 K" in r.source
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


# --- the verdict in the first row, the limits of the design and what stands out (review of the sheet) ---------------------------------------------------------------------

def _run_names(capsys, cfg, res):
    """The names after FAILED in the output of `bsep run` for this result."""
    from bsep_sim.report.collect import ReportData
    capsys.readouterr()
    cli.table_code(ReportData(cfg, res))
    out = capsys.readouterr().out
    return out.split("FAILED: ")[1].splitlines()[0].split("; ") if "FAILED: " in out else []


def _design(path=DEMO, **change):
    d = io.load(path).model_dump(mode="json")
    for k, v in change.items():
        d[k] = v
    from bsep_sim.engine.config import EngineConfig
    return EngineConfig.model_validate(d)


def _sheet(cfg):
    res = analyze(cfg, ipa_table=True)
    return D.build(cfg, res=res, bare=res)


@pytest.mark.parametrize("path, change, failed", [
    (DEMO, dict(coating=dict(thickness=3e-4, conductivity=1.0, bond_T_limit=600.0)), "Coating bond line temperature"),
    (ROOT / "tests/data/release-0.1.0-alpha.1/example_2kN_30bar_n2o_ipa.yaml", {}, "Coolant CHF margin")])
def test_a_failed_check_without_a_row_of_its_own_heads_the_sheet(tmp_path, capsys, path, change, failed):
    """The coated demo read `inside by 487 K` and nothing on the sheet named the coating, which failed in bsep run."""
    ds = _sheet(_design(path, **change))
    r, names = ds.rows[0], _run_names(capsys, ds.cfg, ds.res)
    assert r.quantity == "Design checks" and r.status == "failed" and failed in names
    assert r.check == "FAILED: " + "; ".join(names) and r.value.startswith(f"{len(names)} failed")
    html = D.to_html(ds)
    assert re.search(r'<span class="st ck bad">FAILED: [^<]*' + failed, html) and '<td class="st bad">failed</td>' in html
    assert ("coating of the design" in by(ds, "Peak hot-wall").source) == bool(change)
    D.to_pdf(ds, tmp_path / "s.pdf")
    assert pages(tmp_path / "s.pdf") == 1


def test_open_checks_and_a_bare_stretch_of_wall_are_named_in_the_first_row():
    d = io.load(DEMO).model_dump(mode="json")
    d["cooling"][0]["x_from"] = -0.05
    r = _sheet(_design(cooling=d["cooling"])).rows[0]
    assert "Wall outside the cooling jacket (151 mm of the wall, x = -201 to -50 mm)" in r.source and "Not checked: Coolant side" in r.source
    assert "Needs a decision: Hot-wall temperature (relies on layer)" in r.source and "pressure-part checks" in r.source
    ds = _sheet(_design(cooling=None, structures=None, deposit=None, gas_side=None, transient=None, losses=None, limits=None))
    r = ds.rows[0]
    assert r.status == "open" and "Hot-wall temperature; Wall strength" in r.source and r.value.startswith("0 failed, 4 open")
    assert not any("1-D march" in n for n in D.caveats(ds))                                    # nothing of a march that did not run


def test_the_first_row_of_a_report_counts_its_start_and_stop(demo_ds):
    from types import SimpleNamespace
    from bsep_sim.report.collect import ReportData
    without = D.verdict_row(ReportData(demo_ds.cfg, demo_ds.res))
    run = SimpleNamespace(boiling_check=dict(status="FAIL", t_boil_s=5.1, text="set by the test", hold=""), summary=dict(superheat_time_s=0.0), flags=[])
    with_ = D.verdict_row(ReportData(demo_ds.cfg, demo_ds.res, run=run))
    assert "bulk boiling" in without.source and "bulk boiling" not in without.check and "Transient: coolant bulk boiling" in with_.check


def test_limits_of_the_design_stand_in_their_rows_and_in_bsep_run(capsys):
    """Throat and length read `none held` beside limits that bsep run failed, and 15.1 bar of spare pressure was held against 0 where the design asks for 20."""
    lim = dict(throat_diameter=dict(min=0.030, unit="m"), exit_diameter=dict(max=0.08, unit="m", source="my mould"), length=dict(max=0.2, unit="m", source="my rocket"),
               l_star=dict(min=1.5, unit="m"), fuel_p_margin=dict(min=20e5, unit="Pa", source="my spare"), ox_p_margin=dict(min=30e5, unit="Pa"))
    ds = _sheet(_design(limits=lim))
    got = {q: (by(ds, q).limit, by(ds, q).check) for q in ("Throat diameter", "Exit diameter", "Engine length", "Characteristic length", "Fuel pressure", "Oxidiser pressure")}
    assert got["Throat diameter"] == (">= 30 mm", "OUTSIDE by 4.79 mm") and got["Exit diameter"] == ("<= 80 mm", "inside by 18.2 mm")          # 30 - 25.21 and 80 - 61.75
    assert got["Engine length"] == ("<= 200 mm", "OUTSIDE by 59.8 mm") and got["Characteristic length"][1] == "OUTSIDE by 0.4 m"
    assert got["Fuel pressure"] == (">= 20 bar", "OUTSIDE by 4.87 bar") and got["Oxidiser pressure"] == (">= 30 bar", "OUTSIDE by 6 bar")          # 20 - 15.13, and 30 - (72 - 1.2 * 40)
    assert "limit: my rocket" in by(ds, "Engine length").source and "limit: the design file" in by(ds, "Throat").source
    names = _run_names(capsys, ds.cfg, ds.res)
    assert {"Fuel feed pressure", "Oxidiser feed pressure"} <= set(names) and all(n in ds.rows[0].check for n in names)


def test_a_value_outside_its_limit_is_bold_and_red_in_the_pdf_and_the_table_ends_above_the_legend(tmp_path, monkeypatch):
    from bsep_sim.report import pdf
    seen, text, save = [], pdf.Pages.text, pdf.Pages.save
    monkeypatch.setattr(pdf.Pages, "text", lambda self, x, y, s, size=7, weight="normal", color=pdf.INK, **kw: (seen.append((y, s, weight, color)), text(self, x, y, s, size, weight, color, **kw))[1])
    ends = []
    monkeypatch.setattr(pdf.Pages, "save", lambda self, *a: (ends.append(self.y - 0.12), save(self, *a))[1])
    ds = _sheet(_design(coating=dict(thickness=3e-4, conductivity=1.0, bond_T_limit=600.0), limits=dict(length=dict(max=0.2, unit="m"))))
    D.to_pdf(ds, tmp_path / "s.pdf")
    red = [s for _, s, w, c in seen if w == "bold" and c == pdf.COLOR["bad"]]
    assert any("OUTSIDE by 59.8 mm" in s.replace("\n", " ") for s in red) and any("FAILED:" in s for s in red) and not any("inside by" in s for s in red)
    legend = next(y for y, s, *_ in reversed(seen) if s.startswith("Design checks: the same table"))
    assert ends[-1] <= legend


LOSS = dict(K=0.5, bore=0.02, source="made-up")
STATED = dict(path_fuel=dict(inlet_fitting=LOSS, inlet_manifold=LOSS, turn_in=dict(K=0.5, source="made-up"), turn_out=dict(fitting="exit"), injector_manifold=LOSS),
              path_ox=dict(inlet_fitting=LOSS, injector_manifold=LOSS))


@pytest.mark.parametrize("name, side", [("fuel_p_margin", "fuel"), ("ox_p_margin", "ox")])
def test_a_least_spare_pressure_below_zero_is_refused_and_never_passes_a_short_supply(name, side):
    """With -20 bar in the design and every loss stated, a supply that was 2.2 bar short read PASS, `inside by 17.8 bar`."""
    from bsep_sim.report import document
    from bsep_sim.report.collect import ReportData
    with pytest.raises(ValueError, match=f"{name}.min = -2000000.0 Pa is below 0"):
        _design(limits={name: dict(min=-20e5, unit="Pa")})
    feed = io.load(DEMO).model_dump(mode="json")["feed"]
    cfg = _design(feed={**feed, **STATED, "p_fuel_delivery": 50e5, "p_ox_delivery": 40e5})
    cfg = cfg.model_copy(update=dict(limits={name: dict(min=-20e5, unit="Pa")}))                    # past the refusal, as a caller of the Python functions could
    res = analyze(cfg, ipa_table=True)
    title = "Fuel" if side == "fuel" else "Oxidiser"
    rows = {r[0]: r for r in document.checks(ReportData(cfg, res))}
    assert res.summary[name] < 0 and not res.summary[f"{side}_p_not_included"] and rows[f"{title} feed pressure"][3] == "FAIL"
    assert by(D.build(cfg, res=res, bare=res), f"{title} pressure margin").check.startswith("OUTSIDE by ")


@pytest.mark.parametrize("pc, supply, need, below", [(15.3, 18.054, 0.0, True), (15.8, 18.644, 0.0, True), (21.5, 30.37, 5.0, False)])
def test_a_supply_exactly_at_its_limit_passes_in_spite_of_round_off(pc, supply, need, below):
    """A supply of 1.18 times the chamber pressure, in bar as in the app: the margin of the first two is -2e-10 Pa in the computer, and read FAIL."""
    from bsep_sim.report import document
    from bsep_sim.report.collect import ReportData
    demo = io.load(DEMO).model_dump(mode="json")
    cfg = _design(cooling=None, structures=None, deposit=None, gas_side=None, transient=None, losses=None, injector=None, limits=dict(ox_p_margin=dict(min=need * 1e5, unit="Pa")),
                  operating={**demo["operating"], "pc": pc * 1e5}, feed={**demo["feed"], **STATED, "p_ox_delivery": supply * 1e5, "dp_inj_over_pc_ox": 0.18})
    res = analyze(cfg)
    bare = {r["key"]: r["dp"] for r in res.feed_budget["ox"]["rows"] if r["included"]}
    res.summary.update(ox_p_margin=supply * 1e5 - (pc * 1e5 + 0.18 * pc * 1e5), ox_p_not_included=0)        # without the made-up losses, which the stated case needs only to be judged
    assert bare and (res.summary["ox_p_margin"] < need * 1e5) is below and res.summary["ox_p_margin"] == pytest.approx(need * 1e5, abs=1e-6)
    assert {r[0]: r for r in document.checks(ReportData(cfg, res))}["Oxidiser feed pressure"][3] == "PASS"
    assert by(D.build(cfg, res=res), "Oxidiser pressure margin").check.startswith("inside by 0 bar")
    assert document.is_short(5e5 - 1.0, 5e5, 30e5) and not document.is_short(5e5 - 1e-7, 5e5, 30e5)
