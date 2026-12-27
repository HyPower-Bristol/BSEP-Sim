# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rows of a sheet in an Excel workbook (.xlsx) as text, read from the few parts of Office Open XML a table needs (docs/models/test-data.md).

Numbers come out as the workbook stores them. A cell shown as a date or a time becomes one, with fractions of a second. A formula gives the result saved with it, or words that say none was saved, which a reader of numbers reports.
Old .xls files are refused.
"""
from __future__ import annotations

import csv
import functools
import io
import re
import struct
import zipfile
import zlib
from datetime import datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

ROWS, COLUMNS = 1_048_576, 16_384     # the largest sheet that Excel holds
CELLS = 20_000_000                    # cells of the table with the blanks between them, which take the memory
LARGEST = 1_500_000_000               # bytes of one part when unpacked: a zip can hide far more than its own size
_N = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
NOT_SAVED = "formula without a saved result"
_DATES = {*range(14, 23), *range(45, 48)}                 # built-in number formats that show a date or a time


class SheetError(ValueError):
    """A workbook that cannot be read, in words for the user."""


def _guard(fn):
    """A damaged workbook fails in many ways, by the part that is hit. All of them come out as one message."""
    @functools.wraps(fn)
    def read(path, *a, **k):
        try:
            return fn(path, *a, **k)
        except SheetError:
            raise
        except RuntimeError as e:
            what = "is locked with a password. Save it without one" if "password" in str(e) else f"is damaged: {e}"
        except ET.ParseError as e:
            what = f"is damaged: one of its parts is no complete XML ({e}). Save it again, or as CSV"
        except (zipfile.BadZipFile, zlib.error, EOFError, struct.error, NotImplementedError):
            what = "is damaged: one of its parts cannot be unpacked. Copy it again from where it came, or save it as CSV"
        except (KeyError, IndexError, ValueError, TypeError, OverflowError, AttributeError):
            what = "is damaged: a part or a text that it refers to is missing. Save it again, or as CSV"
        raise SheetError(f"{Path(path).name} {what}")
    return read


def is_workbook(path) -> bool:
    return Path(path).suffix.lower() in (".xlsx", ".xlsm")


def _open(path):
    try:
        z = zipfile.ZipFile(path)
        z.getinfo("xl/workbook.xml")
        return z
    except (zipfile.BadZipFile, KeyError):
        with open(path, "rb") as f:
            old = f.read(8) == bytes.fromhex("D0CF11E0A1B11AE1")
        raise SheetError(f"{Path(path).name} is locked with a password, or is an old .xls file. Save it as .xlsx without a password, or as CSV" if old else
                         f"{Path(path).name} is no .xlsx workbook, or only a part of one. Save an old .xls file as .xlsx, or as CSV") from None


def _part(z, name):
    """An open part of the workbook. A document type is refused: it is the way to make a small file unpack without end."""
    i = z.getinfo(name)
    if i.file_size > LARGEST:
        raise SheetError(f"the workbook unpacks to {i.file_size / 1e9:.1f} GB. Save the sheet as CSV")
    with z.open(name) as f:
        if b"<!DOCTYPE" in f.read(2000):
            raise SheetError("the workbook holds a document type, which no spreadsheet program writes")
    return z.open(name)


def _parts(z):
    """[(sheet name, part)] in the order of the tabs, and whether days count from 1904."""
    rel = {r.get("Id"): r.get("Target") for r in ET.parse(_part(z, "xl/_rels/workbook.xml.rels")).getroot()}
    top = ET.parse(_part(z, "xl/workbook.xml")).getroot()
    pr = top.find(f"{_N}workbookPr")
    path = lambda t: t.lstrip("/") if t.startswith("/") else "xl/" + t                         # noqa: E731
    out = [(s.get("name"), path(rel[s.get(_R)])) for s in top.iter(f"{_N}sheet") if s.get(_R) in rel]
    return [(n, p) for n, p in out if "worksheets/" in p], pr is not None and pr.get("date1904") in ("1", "true")


@_guard
def sheets(path) -> list[str]:
    with _open(path) as z:
        return [n for n, _ in _parts(z)[0]]


def _shared(z):
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    out = []
    for _, e in ET.iterparse(_part(z, "xl/sharedStrings.xml")):
        if e.tag == f"{_N}si":
            out.append("".join(t.text or "" for t in e.iter(f"{_N}t") if t is not None))
            e.clear()
    return out


def _dated(z):
    """For each cell style: is it a date or a time?"""
    if "xl/styles.xml" not in z.namelist():
        return []
    top = ET.parse(_part(z, "xl/styles.xml")).getroot()
    own = {}
    for f in top.iter(f"{_N}numFmt"):
        code = re.sub(r'"[^"]*"|\\.|\[(?![hms]+\])[^\]]*\]', "", f.get("formatCode", ""), flags=re.I)          # without quoted text, colours and conditions
        own[int(f.get("numFmtId"))] = re.search(r"[ymdhs]", code, re.I) is not None and not re.search(r"[0#?].*E[+-]", code)
    xfs = top.find(f"{_N}cellXfs")
    ids = [int(x.get("numFmtId", 0)) for x in xfs] if xfs is not None else []
    return [own.get(i, i in _DATES) for i in ids]


def _when(v, d1904):
    """A day count of the workbook as text: a time of day below 1, a date and time from there on."""
    s = round(v * 86400, 5)                               # a day count holds no more than about a microsecond
    if 0 <= v < 1:
        return (datetime(2000, 1, 1) + timedelta(seconds=s)).strftime("%H:%M:%S.%f")
    zero = datetime(1904, 1, 1) if d1904 else datetime(1899, 12, 30)          # Excel counts a 29 February 1900 that never was: right from March 1900 on
    return (zero + timedelta(seconds=s)).strftime("%Y-%m-%d %H:%M:%S.%f")


def _index(v):
    i = int(v)
    if i < 0:
        raise IndexError(i)
    return i


def _column(ref):
    k = 0
    for c in ref[:4]:
        if not "A" <= c.upper() <= "Z":
            break
        k = 26 * k + ord(c.upper()) - 64
    if not 1 <= k <= COLUMNS:
        raise SheetError(f"cell {ref[:12]} lies outside the {COLUMNS:,} columns of a sheet")
    return k - 1


@_guard
def rows(path, sheet=None, limit=None):
    """Rows of a sheet (the first one when None) as lists of text. Empty rows in between are kept, so the place in the list is the row number less one."""
    with _open(path) as z:
        parts, d1904 = _parts(z)
        if not parts:
            raise SheetError(f"{Path(path).name} holds no sheet with cells")
        part = parts[0][1] if sheet is None else dict(parts).get(sheet)
        if part is None:
            raise SheetError(f"the workbook has no sheet {sheet!r}. It has {', '.join(n for n, _ in parts)}")
        words, dated, out, cells = _shared(z), _dated(z), [], 0
        for _, e in ET.iterparse(_part(z, part)):
            if e.tag != f"{_N}row":
                continue
            at = int(e.get("r", len(out) + 1))
            if at < len(out) + 1 or at > ROWS:
                raise SheetError(f"row {at} of the sheet is out of order")
            if limit is not None and at > limit:
                break
            out += [[] for _ in range(at - 1 - len(out))]
            line = []
            for c in e.iter(f"{_N}c"):
                k = _column(c.get("r")) if c.get("r") else len(line)
                if k < len(line):
                    if line[k] != "":
                        raise SheetError(f"cell {c.get('r')} is there twice")
                else:
                    cells += k + 1 - len(line)
                    if cells > CELLS:
                        raise SheetError(f"the sheet is too large: its table has more than {CELLS // 1_000_000} million cells with the blanks between them. Save it as CSV")
                    line += [""] * (k + 1 - len(line))
                kind, v = c.get("t", "n"), c.findtext(f"{_N}v")
                if kind == "inlineStr":
                    v = "".join(t.text or "" for t in c.iter(f"{_N}t"))
                elif v is None:
                    v = "" if c.find(f"{_N}f") is None else NOT_SAVED
                elif kind == "s":
                    v = words[_index(v)]
                elif kind == "b":
                    v = "1" if v == "1" else "0"
                elif kind == "n":
                    s = int(c.get("s", 0))
                    if s < len(dated) and dated[s]:
                        v = _when(float(v), d1904)
                elif kind == "d":
                    v = v.replace("T", " ")
                line[k] = v
            out.append(line)
            e.clear()
    return out


def text(path, sheet=None, limit=None) -> str:
    """The sheet as comma-separated text, one line for each row, for the readers of delimited files."""
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    table = rows(path, sheet, limit)
    wide = max(map(len, table), default=0)
    if wide * sum(len(r) > 1 for r in table) > CELLS:
        raise SheetError(f"the sheet is too large: a cell far to the right makes its table {wide:,} columns wide. Clear it, or save the sheet as CSV")
    for r in table:
        full = sum(c.strip() != "" for c in r)
        if full:                                                       # a workbook leaves out blank cells at the end of a row, a title stays alone in its line
            w.writerow([re.sub(r"[\r\n]+", " ", c) for c in r] + [""] * (wide - len(r) if full > 1 else 0))
        else:
            f.write("\n")
    return f.getvalue()
