# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Workbooks as test data (bsep_sim/data/sheet.py, docs/models/test-data.md). tests/data/made_up_workbook.xlsx was written by LibreOffice from made-up numbers, so the
reader is checked against the file of another program."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.data import daq as D, export as E, sheet as S
from bsep_sim.data.daq_cli import proposed

BOOK = Path(__file__).resolve().parent / "data/made_up_workbook.xlsx"


def _map(**k):
    return D.ChannelMap(**dict(proposed(D.peek(BOOK)), **k))


def test_the_sheets_and_cells_of_another_program():
    assert S.sheets(BOOK) == ["Notes", "Log 1", "Clock", "Of day"]
    r = S.rows(BOOK, "Log 1")
    assert len(r) == 4 + 121 and r[1] == [] and r[2][:2] == ["Time", "PT-01 chamber"]                # an empty row keeps its place
    assert r[24] == ["1", "39", "0.72", "0.6", "2880", "1.44", 'ignition, "first light"']            # row 25: t = 20 x 0.05 s, and the saved result of =2*C25


def test_a_workbook_gives_what_was_put_into_it():
    look = D.peek(BOOK)
    assert (look["sheet"], look["header"], look["first"]) == ("Log 1", 3, 5)                          # the first sheet that holds a table
    assert {c["guess"]: c["unit"] for c in look["columns"] if c["guess"]} == dict(time="s", pc="bar(a)", mdot_ox="kg/s", mdot_fuel="kg/s", thrust="N")
    rec, res = D.analyse(BOOK, _map(other=dict(twice=dict(column="Twice the flow", unit="kg/s"))))
    i = np.arange(121)
    on = (i >= 20) & (i < 100)
    assert rec.t == pytest.approx(0.05 * i) and rec.si["pc"] == pytest.approx(np.where(on, 39e5, 1e5)) and rec.other["twice"][0] == pytest.approx(np.where(on, 1.44, 0))
    mean = {r["key"]: r["mean"] for r in res["rows"]}
    assert (mean["pc"], mean["mdot_ox"], mean["thrust"]) == pytest.approx((39e5, 0.72, 2880.0)) and 1.0 <= res["window"][0] < res["window"][1] <= 5.0
    assert ("sheet", "Log 1") in E.provenance(rec, res) and '"sheet": "Log 1"' in E.to_csv(rec, res)


def test_a_workbook_and_the_same_table_as_text_agree(tmp_path):
    f = tmp_path / "same.csv"
    f.write_text(S.text(BOOK, "Log 1"), encoding="utf-8")
    m = proposed(D.peek(f))
    a, b = D.load(BOOK, _map()), D.load(f, D.ChannelMap(**m))
    assert "sheet" not in m and all(np.array_equal(a.si[k], b.si[k]) for k in a.si)


def test_dates_and_times_of_day():
    pc = dict(pc=dict(column="P [bar(a)]", unit="bar(a)"))
    a = D.load(BOOK, D.ChannelMap(sheet="Clock", time="When", time_unit="clock", channels=pc))
    assert a.t == pytest.approx(0.25 * np.arange(8)) and S.rows(BOOK, "Clock")[3][0].startswith("2026-03-05 00:00:00")      # through midnight
    b = D.load(BOOK, D.ChannelMap(sheet="Of day", time="Time of day", time_unit="clock", channels=pc))
    assert b.t == pytest.approx(np.arange(5))
    # 1 March 1900 is day 61 and 1 January 2000 day 36526 in every spreadsheet, 24 h less four years and a day later when days count from 1904
    assert S._when(61.0, False)[:10] == "1900-03-01" and S._when(36526.5, False)[:19] == "2000-01-01 12:00:00" and S._when(36526 - 1462, True)[:10] == "2000-01-01"


def _book(tmp_path, cells, top="", name="b.xlsx"):
    f = tmp_path / name
    f.write_bytes(E.workbook({"A": [("x", "y"), (1.0, 2.0)]}))
    src = zipfile.ZipFile(io.BytesIO(f.read_bytes()))
    with zipfile.ZipFile(f, "w") as z:
        for n in src.namelist():
            t = src.read(n)
            if n == "xl/worksheets/sheet1.xml" and cells:
                t = top.encode() + f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{cells}</sheetData></worksheet>'.encode()
            z.writestr(n, t)
    return f


def test_our_own_export_reads_back(tmp_path):
    assert S.rows(_book(tmp_path, "")) == [["x", "y"], ["1.0", "2.0"]]


def test_what_cannot_be_read_says_so(tmp_path):
    old = tmp_path / "old.xlsx"
    old.write_bytes(b"\xd0\xcf\x11\xe0 an old .xls file")
    with pytest.raises(ValueError, match="no .xlsx workbook"):
        S.rows(old)
    with pytest.raises(ValueError, match="no sheet 'Log 9'. It has Notes, Log 1"):
        S.rows(BOOK, "Log 9")
    with pytest.raises(ValueError, match="document type"):
        S.rows(_book(tmp_path, '<row r="1"><c r="A1"><v>1</v></c></row>', '<!DOCTYPE x [<!ENTITY a "aaaa">]>'))
    with pytest.raises(ValueError, match="out of order"):
        S.rows(_book(tmp_path, '<row r="5"/><row r="2"/>'))
    with pytest.raises(ValueError, match="no table of numbers"):
        D.peek(BOOK, tab="Notes")


def test_a_formula_without_a_result_is_no_zero(tmp_path):
    head = '<row r="1"><c r="A1" t="inlineStr"><is><t>t</t></is></c><c r="B1" t="inlineStr"><is><t>p</t></is></c></row>'
    row = lambda i, v: f'<row r="{i}"><c r="A{i}"><v>{i}</v></c><c r="B{i}">{v}</c></row>'                                   # noqa: E731
    m = D.ChannelMap(sheet="A", time="t", channels=dict(pc=dict(column="p", unit="bar(a)")))
    f = _book(tmp_path, head + "".join(row(i, "<f>1+1</f>") for i in range(2, 9)))
    with pytest.raises(ValueError, match="holds no numbers"):
        D.load(f, m)
    f = _book(tmp_path, head + "".join(row(i, "<f>1+1</f>" + ("<v>2</v>" if i != 5 else "")) for i in range(2, 200)))
    r = D.load(f, m)
    assert np.isnan(r.si["pc"][3]) and r.si["pc"][0] == 2e5 and any("1 cells of column p are not numbers" in x for x in r.flags)


def test_command_and_task(tmp_path, monkeypatch, capsys):
    from bsep_sim import cli
    from bsep_sim.server import inputs, tier3
    m = tmp_path / "map.yaml"
    assert cli.main(["testdata", str(BOOK), "--propose", str(m)]) == 0 and "sheet Log 1 of Notes, Log 1, Clock, Of day" in capsys.readouterr().out
    assert cli.main(["testdata", str(BOOK), "--map", str(m), "-o", str(tmp_path / "out")]) == 0 and "Chamber pressure" in capsys.readouterr().out
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path / "data"))
    (tmp_path / "data/uploads").mkdir(parents=True)
    (tmp_path / "data/uploads/b.xlsx").write_bytes(BOOK.read_bytes())

    class Ctx:
        def progress(self, *a):
            pass
    look = tier3.TASKS["testdata_peek"](None, dict(path="data/uploads/b.xlsx"), Ctx())
    d = tier3.TASKS["testdata_read"](None, dict(path="data/uploads/b.xlsx", map=look["map"]), Ctx())
    assert look["sheet"] == "Log 1" and d["rows_read"] == 121 and tier3.TASKS["testdata_peek"](None, dict(path="data/uploads/b.xlsx", sheet="Of day"), Ctx())["sheet"] == "Of day"
    assert "data/uploads/b.xlsx" in tier3.TASKS["datafiles"](None, dict(q="uploads/"), Ctx())["files"]
