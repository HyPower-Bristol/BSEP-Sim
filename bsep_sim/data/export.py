# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Reduced results with where they came from, as CSV and as a workbook (docs/models/test-data.md#export).

Every export names the file by its SHA-256, the channel map, the ambient pressure, the window and how it was chosen, and the version of the code, which is enough to
work the result out again. The file is named without its folder. Names from the file or the user never start a cell as a formula.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
import zipfile
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from bsep_sim.textio import csv_cell

RESULT_COLUMNS = ("quantity", "mean", "unit", "scatter_95", "standard_deviation", "drift_over_window", "samples", "independent_samples", "column")


WORD = {",": "comma", ";": "semicolon", "\t": "tab", "|": "bar", ".": "point"}


def _map_json(m):
    """The channel map as JSON. Inside its texts a sign that could start a formula after a separator is written as \\uXXXX, which JSON reads back as the sign."""
    text = json.dumps(m.model_dump(mode="json", exclude_none=True), ensure_ascii=False)
    sign = lambda q: re.sub(r"([,;\t|]\s*|\\t\s*)([=+\-@])", lambda g: g.group(1) + f"\\u{ord(g.group(2)):04x}", q.group(0))               # noqa: E731
    return re.sub(r'"(?:[^"\\]|\\.)*"', sign, text)


def _plain(v):
    """Text for a line that starts with #. A spreadsheet cuts the line at each separator, so every piece is made safe as a cell of its own."""
    parts = re.split(r"([,;\t|])", str(v).replace("\r", " ").replace("\n", " "))
    for i in range(0, len(parts), 2):
        bare = parts[i].lstrip(' "')
        if csv_cell(bare) != bare:
            parts[i] = parts[i][:len(parts[i]) - len(bare)] + "'" + bare
    return "".join(parts)


def provenance(rec, res):
    """[(name, value)] in the order they are written."""
    from bsep_sim.data import reduce as rd
    from bsep_sim.engine.provenance import code_version
    v = code_version()
    w = res["window"]
    tol = f"moving mean {rd.MOVING_MEAN_S:g} s, band {100 * rd.BAND:g} %, at least {rd.MIN_WINDOW_S:g} s"
    return [("file", rec.file), ("sha256", rec.sha256), ("bytes", rec.bytes), ("rows", rec.rows), ("ambient_pressure_Pa", "not given" if rec.p_amb is None else rec.p_amb),
            ("throat_diameter_m", "not given" if res.get("throat_d") is None else res["throat_d"]), ("window_start_s", "none" if w is None else w[0]), ("window_end_s", "none" if w is None else w[1]),
            ("window_chosen", (res["how"] or "none") + (f" ({tol})" if res["how"].startswith("found") else "")), ("channel_map", rec.map.name or "unnamed"),
            *_reading(rec.map),
            ("software", f"BSEP-Sim {v['version']}, revision {v['git']}" + (" with local changes" if v["changed"] else "")), ("written_utc", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))]


def _reading(m):
    """How the file is read: what the channels themselves do not say."""
    tare = m.tare_window or ("none", "none")
    return [("time_column", m.time if m.time is not None else "none"), ("time_unit", m.time_unit), ("samples_per_second", "from the time column" if m.rate is None else m.rate), *([("sheet", m.sheet)] if m.sheet else []), ("delimiter", WORD[m.delimiter]),
            ("decimal_mark", WORD[m.decimal]), ("header_line", "none" if m.header is None else m.header), ("first_data_line", m.first or (m.header or 0) + 1), ("tare_start_s", tare[0]), ("tare_end_s", tare[1])]


def _name(v):
    """A column name as one cell. It is made safe at every separator, because a spreadsheet set to another one would cut it there."""
    return csv_cell(_plain(v)) if isinstance(v, str) else v


def _head(rec, res):
    """The lines above the table of a CSV file: provenance, the whole channel map, events and notes."""
    out = [f"{k}: {v}" for k, v in provenance(rec, res)]
    out += [f"event: {e['t']:.4f} s, {e['name']}, from {'the record' if e['found'] else 'the user'}" for e in res["events"]] + [f"note: {f}" for f in res["flags"]]
    return "".join(f"# {_plain(q)}\n" for q in out) + f"# channel_map_json: {_map_json(rec.map)}\n"


def tables(rec, res):
    """{sheet: rows}, the first row of each the headers."""
    m = rec.map
    chan = [("quantity", "column", "unit", "scale", "offset", "density_kg_m3", "position_m", "tared", "taken_off_SI")]
    for g in ("channels", "thermocouples", "other"):
        chan += [(k, c.column, c.unit, c.scale, c.offset, c.density, c.x, "yes" if c.tare else "no", rec.tare.get(k)) for k, c in getattr(m, g).items()]
    return {"Results": [RESULT_COLUMNS] + [(r["label"], r["mean"], r["unit"], r["scatter"], r["sd"], r["drift"], r["n"], round(r["n_eff"], 1), r["source"]) for r in res["rows"]],
            "Provenance": [("name", "value")] + provenance(rec, res) + [("channel_map_json" + (f"_{i + 1}" if i else ""), q) for i, q in enumerate(_pieces(_map_json(m)))], "Channel map": chan,
            "Events": [("time_s", "event", "from")] + [(e["t"], e["name"], "the record" if e["found"] else "the user") for e in res["events"]],
            "Notes": [("note",)] + [(f,) for f in res["flags"]]}


def _pieces(text, n=32000):
    """A cell of a workbook holds 32767 signs."""
    return [text[i:i + n] for i in range(0, len(text), n)]


def to_csv(rec, res) -> str:
    """One file: provenance, channel map, events and notes in lines that start with #, then the table of results."""
    out = io.StringIO()
    t = tables(rec, res)
    out.write(_head(rec, res))
    w = csv.writer(out, lineterminator="\n")
    for r in t["Results"]:
        w.writerow([_name("" if v is None else repr(float(v)) if isinstance(v, float) else v) for v in r])
    return out.getvalue()


def series_csv(rec, res) -> str:
    """Every sample in SI units with absolute pressures, on the grid used for the results, under the same lines as `to_csv`."""
    from bsep_sim.data.daq import QUANTITIES, SI
    cols = [(f"{k} [{SI[QUANTITIES[k][1]]}]", v) for k, v in rec.si.items()] + [(f"{k} [K]", v) for k, (v, _) in rec.tcs.items()] + [(f"{k} [{u}]", v) for k, (v, u) in rec.other.items()]
    out = io.StringIO()
    out.write(_head(rec, res))
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["t [s]"] + [_name(n) for n, _ in cols])
    for i, t in enumerate(rec.t):
        w.writerow([f"{t:.6g}" if abs(t) < 1e3 else f"{t:.6f}"] + ["" if not math.isfinite(v[i]) else f"{v[i]:.7g}" for _, v in cols])
    return out.getvalue()


# --- workbook: the few parts of the Office Open XML format a table needs, written by hand so nothing has to be installed --------------

_NS = "http://schemas.openxmlformats.org/"
_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _ref(i, j):
    s = ""
    j += 1
    while j:
        j, r = divmod(j - 1, 26)
        s = chr(65 + r) + s
    return f"{s}{i + 1}"


def _cell(v, i, j):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return ""
    style = ' s="1"' if i == 0 else ""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return f'<c r="{_ref(i, j)}"{style}><v>{float(v)!r}</v></c>' if isinstance(v, float) else f'<c r="{_ref(i, j)}"{style}><v>{v}</v></c>'
    return f'<c r="{_ref(i, j)}"{style} t="inlineStr"><is><t xml:space="preserve">{escape(_BAD.sub(" ", str(v)))}</t></is></c>'         # text, never a formula


def workbook(sheets) -> bytes:
    """An .xlsx file of {name: rows}. Header rows are bold and stay in view."""
    names = list(sheets)
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    parts = {
        "[Content_Types].xml": f'<Types xmlns="{_NS}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(len(names))) + "</Types>",
        "_rels/.rels": f'<Relationships xmlns="{_NS}package/2006/relationships"><Relationship Id="rId1" Type="{_NS}officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook xmlns="{_NS}spreadsheetml/2006/main" xmlns:r="{_NS}officeDocument/2006/relationships"><sheets>' + "".join(f'<sheet name="{escape(n)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, n in enumerate(names)) + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{_NS}package/2006/relationships">' + "".join(f'<Relationship Id="rId{i + 1}" Type="{_NS}officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>' for i in range(len(names)))
        + f'<Relationship Id="rId{len(names) + 1}" Type="{_NS}officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": f'<styleSheet xmlns="{_NS}spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs></styleSheet>'}
    for n, name in enumerate(names):
        rows = sheets[name]
        wide = [min(70, max([8] + [len(str(r[j])) + 2 for r in rows if j < len(r) and r[j] is not None])) for j in range(max(len(r) for r in rows))]
        parts[f"xl/worksheets/sheet{n + 1}.xml"] = (
            f'<worksheet xmlns="{_NS}spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>'
            + "".join(f'<col min="{j + 1}" max="{j + 1}" width="{w}" customWidth="1"/>' for j, w in enumerate(wide)) + "</cols><sheetData>"
            + "".join(f'<row r="{i + 1}">' + "".join(_cell(v, i, j) for j, v in enumerate(r)) + "</row>" for i, r in enumerate(rows)) + "</sheetData></worksheet>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in parts.items():
            z.writestr(k, head + v)
    return buf.getvalue()


def to_xlsx(rec, res) -> bytes:
    return workbook(tables(rec, res))
