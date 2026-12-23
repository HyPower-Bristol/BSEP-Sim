# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measurements of the finished part from an inspection table, a text file or a sheet of a workbook, to the as-built record of fixed hardware
(docs/models/as-built.md).

One reading in each row: quantity, value, unit, and x for a place along the engine. Readings of the same thing are averaged and their spread is kept. Each is set
against the design. A value more than three times off the design is refused, because a wrong unit is far more likely than such a part.
"""
from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from bsep_sim.data import sheet

INCH = 0.0254
LENGTH = {"m": 1.0, "cm": 1e-2, "mm": 1e-3, "um": 1e-6, "µm": 1e-6, "μm": 1e-6, "in": INCH, "inch": INCH, "mil": 1e-3 * INCH, "thou": 1e-3 * INCH}
AREA = {"m2": 1.0, "cm2": 1e-4, "mm2": 1e-6, "in2": INCH ** 2}
# quantity -> (label, units, what the header or the first column may call it)
QUANTITIES = dict(throat_diameter=("Throat diameter", LENGTH, r"throat (diameter|dia|d)|d ?t|throat"), wall_thickness=("Liner wall", LENGTH, r"(liner |hot )?wall( thickness)?|liner thickness"),
                  channel_width=("Channel width", LENGTH, r"channel width( round)?|w ?ch"), channel_height=("Channel height", LENGTH, r"channel (height|depth)|h ?ch"),
                  roughness_ra=("Channel roughness Ra", LENGTH, r"(channel |surface )?(roughness|finish)( ra)?|ra"),
                  cda_fuel=("Fuel injector CdA", AREA, r"(fuel|ipa)( injector)? cda|cda (fuel|ipa)"), cda_ox=("Oxidiser injector CdA", AREA, r"(ox\w*|lox|n2o)( injector)? cda|cda (ox\w*|lox|n2o)"))
ACROSS = r"channel width (across|normal)|normal channel width"          # square to a channel that runs at an angle. The design holds the width round the engine
STATIONS = ("wall_thickness", "channel_width", "channel_height", "roughness_ra")
REFUSE = 3.0                 # a reading this many times off the design is taken for a wrong unit. Conventions of this code
ODD = 1.25                   # and this far off it is applied and reported as not checked
APART = 1.25                 # a reading this far from the middle of the others of its place is refused: a wrong digit is far more likely than such a part
SPREAD = dict(throat_diameter=0.01, wall_thickness=0.15, channel_width=0.10, channel_height=0.10, cda_fuel=0.05, cda_ox=0.05)          # range over mean above which repeats are reported
SAME = 1e-6                  # m, readings this close along the engine are of one place


@dataclass
class Readings:
    file: str
    sha256: str
    rows: list                                      # dict(row, key, value SI, x m or None, fluid)
    flags: list = field(default_factory=list)


def _words(s):
    return re.sub(r"\s+", " ", re.sub(r"[_\-,.*:]+", " ", str(s))).strip().lower()


def quantity(name):
    """The quantity a name means, or None."""
    n = _words(name)
    if re.fullmatch(ACROSS, n):
        return "channel_width"
    return next((k for k, (_, _, rx) in QUANTITIES.items() if n == _words(k) or re.fullmatch(rx, n)), None)


def _unit(s, table):
    u = str(s).strip().strip("[]()").replace("²", "2").replace("^2", "2")
    return table.get(u) if u in table else table.get(u.lower())


def _number(s):
    s = str(s).strip()
    if re.fullmatch(r"[+-]?\d+,\d+", s):                              # a decimal comma
        s = s.replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return v if np.isfinite(v) else None


def _table(path, tab):
    p = Path(path)
    if sheet.is_workbook(p):
        return sheet.rows(p, tab)
    try:
        text = p.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = p.read_text(encoding="cp1252")
    best = max((list(csv.reader(io.StringIO(text), delimiter=d)) for d in (",", ";", "\t")), key=lambda t: sum(len(r) for r in t))
    return best


def read(path, tab=None) -> Readings:
    """The readings of an inspection table. Columns by their headers: quantity, value, unit, x (with its unit in the header, mm when it has none), fluid."""
    p = Path(path)
    rows = _table(p, tab)
    head, at = None, None
    for i, r in enumerate(rows):
        h = [_words(re.sub(r"[\[(].*?[\])]", "", c)) for c in r]
        if "value" in h or "measured" in h:
            head, at = h, i
            break
    if head is None or not any(c in head for c in ("quantity", "feature", "name", "what")):
        raise ValueError(f"{p.name}: no line of headers with quantity and value is found. `bsep asbuilt --template FILE` writes a table to fill in")
    col = lambda *names: next((head.index(n) for n in names if n in head), None)                                  # noqa: E731
    cq, cv, cu, cx, cf = col("quantity", "feature", "name", "what"), col("value", "measured"), col("unit", "units"), col("x", "position", "station"), col("fluid")
    if cu is None:
        raise ValueError(f"{p.name}: the table has no column for the unit")
    fx = 1e-3
    if cx is not None:
        m = re.search(r"[\[(]\s*([^\])]+?)\s*[\])]", rows[at][cx])
        fx = _unit(m.group(1), LENGTH) if m else 1e-3
        if fx is None:
            raise ValueError(f"{p.name}: the unit of x, {m.group(1)!r}, is not a length")
    out, flags = [], []
    get = lambda r, c: r[c].strip() if c is not None and c < len(r) else ""                                        # noqa: E731
    for i, r in enumerate(rows[at + 1:], at + 2):
        name, raw = get(r, cq), get(r, cv)
        if not raw or name.startswith("#"):
            continue
        k = quantity(name)
        if k is None:
            flags.append(f"NOT USED: row {i}, {name!r} is not a quantity of the record. Known: {', '.join(QUANTITIES)}")
            continue
        v, f = _number(raw), _unit(get(r, cu), QUANTITIES[k][1])
        if v is None or not v > 0:
            raise ValueError(f"row {i}: the value of {name} is {raw!r}, and a number above 0 is needed")
        if f is None:
            raise ValueError(f"row {i}: {get(r, cu)!r} is no unit for {name}. Known: {', '.join(QUANTITIES[k][1])}")
        x = None
        if get(r, cx):
            x = _number(get(r, cx))
            if x is None:
                raise ValueError(f"row {i}: x is {get(r, cx)!r}, and a number is needed")
            if k not in STATIONS:
                raise ValueError(f"row {i}: {QUANTITIES[k][0].lower()} has no place along the engine. Leave x blank")
            x *= fx
        out.append(dict(row=i, key=k, value=v * f, x=x, across=re.fullmatch(ACROSS, _words(name)) is not None, fluid=get(r, cf).upper() if k.startswith("cda_") else ""))
    if not out:
        raise ValueError(f"{p.name}: the table holds no reading. A row without a value is left out")
    return Readings(p.name, hashlib.sha256(p.read_bytes()).hexdigest(), out, flags)


def design_values(hw, circuit=0):
    """{quantity: function of x (or None)} of the frozen design: what each reading is set against. None where the design holds no number."""
    from bsep_sim.engine.analysis import _Station3, build_contour
    out = dict(throat_diameter=lambda x: 2.0 * hw.r_t, cda_fuel=lambda x: hw.cda_fuel.value if hw.cda_fuel else None, cda_ox=lambda x: hw.cda_ox.value if hw.cda_ox else None)
    k = (hw.config.cooling or [None])[circuit] if hw.config.cooling and circuit < len(hw.config.cooling) else None
    if k is not None:
        con = build_contour(hw.config, hw.r_t)
        for key, s in (("wall_thickness", k.wall), ("channel_width", k.width), ("channel_height", k.height)):
            out[key] = _Station3(s, con)
        out["roughness_ra"] = lambda x: k.ra
    return out


def build(r: Readings, hw):
    """dict(as_built, rows, flags): the as-built fields for `Hardware.with_as_built`, one row for each quantity and place with its spread and its deviation from the
    design. hw: engine.hardware.Hardware."""
    from bsep_sim.engine.hardware import CdAValue
    want, out, table, flags = design_values(hw), {}, [], list(r.flags)
    helix, rows = _helix(hw), [dict(q) for q in r.rows]
    for q in rows:
        if q["across"]:
            q["value"] /= math.cos(helix(0.0 if q["x"] is None else q["x"]))
    if helix(0.0) and any(q["key"] == "channel_width" and not q["across"] for q in rows):
        flags.append(f"Channel width is taken as measured round the engine. The channels run at {math.degrees(helix(0.0)):.0f} degrees, and square to them it is {100 * (1 - math.cos(helix(0.0))):.0f} % less. "
                     "Call it channel width across in the table if it was measured that way")
    src = f"{r.file}, SHA-256 {r.sha256[:12]}"
    for k, (label, _, _) in QUANTITIES.items():
        mine = [q for q in rows if q["key"] == k]
        if not mine:
            continue
        if k in STATIONS and k not in want:
            raise ValueError(f"{label.lower()} is measured, and this hardware has no cooling circuit")
        placed = [q for q in mine if q["x"] is not None]
        if placed and len(placed) < len(mine):
            raise ValueError(f"{label.lower()}: some rows give a place along the engine and some do not. Give x in all of them or in none")
        spots = []
        for q in sorted(mine, key=lambda q: q["x"] if placed else 0.0):
            if spots and (not placed or q["x"] - spots[-1][0]["x"] <= SAME):
                spots[-1].append(q)
            else:
                spots.append([q])
        if placed and len(spots) == 1:
            raise ValueError(f"{label.lower()}: one place does not give the course along the engine. Measure a second one, or leave x blank to use the value everywhere")
        points = []
        for g in spots:
            v, x = np.array([q["value"] for q in g]), g[0]["x"]
            m, d = float(v.mean()), want[k](0.0 if x is None else x)
            for q in g:
                if d is not None and not d / REFUSE < q["value"] < d * REFUSE:
                    raise ValueError(f"row {q['row']}: {label.lower()} is {q['value'] / d:.3g} times the design. Check its unit")
            place = "" if x is None else f" at x = {1e3 * x:.4g} mm"
            if len(g) > 2 and k != "roughness_ra":
                for i, q in enumerate(g):
                    rest = float(np.median(np.delete(v, i)))
                    if not rest / APART < q["value"] < rest * APART:
                        raise ValueError(f"row {q['row']}: {label.lower()}{place} is {100 * (q['value'] / rest - 1):+.0f} % off the other readings of it. Measure it again, correct it or take the row out")
            if k in SPREAD and (v.max() - v.min()) / m > SPREAD[k]:
                far = g[int(np.argmax(np.abs(v - np.median(v))))]["row"]
                flags.append(f"NOT CHECKED: the readings of {label.lower()}{place} differ by {100 * (v.max() - v.min()) / m:.1f} % of their mean, more than the {100 * SPREAD[k]:g} % expected of repeats. Look at row {far}")
            if d is not None and not 1 / ODD <= m / d <= ODD:
                flags.append(f"NOT CHECKED: {label.lower()}{'' if x is None else f' at x = {1e3 * x:.4g} mm'} is {100 * (m / d - 1):+.0f} % off the design. It is used as measured")
            points.append((x, m))
            table.append(dict(key=k, label=label, x=x, n=len(v), mean=m, sd=float(v.std(ddof=1)) if len(v) > 1 else None, least=float(v.min()), most=float(v.max()), design=d, deviation=None if d is None else m / d - 1))
        if k in STATIONS:
            out[k] = [(x, m) for x, m in points] if placed else points[0][1]
            out["channel_source"] = src
            if not placed:
                a, b = _ends(hw)
                along = [want[k](x) for x in (*np.linspace(a, b, 21), min(max(0.0, a), b))]
                if max(along) > 1.05 * min(along):
                    flags.append(f"NOT CHECKED: {label.lower()} has no place along the engine, so {1e3 * points[0][1]:.4g} mm is used everywhere, and the design runs from {1e3 * min(along):.4g} to {1e3 * max(along):.4g} mm. Give x")
            else:
                a, b = _ends(hw)
                if points[0][0] > a + 0.05 * (b - a) or points[-1][0] < b - 0.05 * (b - a):
                    flags.append(f"NOT CHECKED: {label.lower()} is measured from x = {1e3 * points[0][0]:.4g} to {1e3 * points[-1][0]:.4g} mm and the jacket runs from {1e3 * a:.4g} to {1e3 * b:.4g} mm. The end values are held beyond")
                if points[0][0] < a - 1e-3 - (b - a) * 0.5 or points[-1][0] > b + 1e-3 + (b - a) * 0.5:
                    raise ValueError(f"{label.lower()}: x runs from {1e3 * points[0][0]:.4g} to {1e3 * points[-1][0]:.4g} mm, far outside the engine. x is counted from the throat, positive downstream")
        elif k == "throat_diameter":
            out[k], out["throat_source"] = points[0][1], src
        else:
            f = {q["fluid"] for q in mine if q["fluid"]}
            if len(f) > 1:
                raise ValueError(f"{label.lower()}: the rows name different fluids, {', '.join(sorted(f))}")
            out[k] = CdAValue(value=points[0][1], kind="measured", fluid=next(iter(f), "WATER"), source=src)
            if not f:
                flags.append(f"{label}: no fluid is given, water is taken")
    return dict(as_built=out, rows=table, flags=flags)


def _helix(hw):
    """Angle of the channels to the axis at x, rad."""
    from bsep_sim.engine.analysis import build_channels, build_contour
    if not hw.config.cooling:
        return lambda x: 0.0
    h = build_channels(hw.config.cooling[0], build_contour(hw.config, hw.r_t)).helix
    return (lambda x: float(h(x))) if h else (lambda x: 0.0)


def _ends(hw):
    from bsep_sim.engine.analysis import _where, build_contour
    k, con = hw.config.cooling[0], build_contour(hw.config, hw.r_t)
    return tuple(sorted((float(_where(k.x_from, con)), float(_where(k.x_to, con)))))


def template(hw) -> str:
    """A table to fill in: one row for each quantity of this hardware, with the design value beside it, and three places along the jacket for the wall and the channels."""
    from bsep_sim.textio import csv_cell
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["quantity", "x [mm]", "value", "unit", "fluid", "design"])
    for k, d in design_values(hw).items():
        unit, scale = ("mm2", 1e6) if QUANTITIES[k][1] is AREA else ("um", 1e6) if k == "roughness_ra" else ("mm", 1e3)
        if k in STATIONS and k != "roughness_ra":
            a, b = _ends(hw)
            places = [a, 0.0, b] if a < 0 < b else [a, b]
        else:
            places = [None]
        for x in places:
            v = d(0.0 if x is None else x)
            w.writerow([csv_cell(c) for c in (k, "" if x is None else f"{1e3 * x:.2f}", "", unit, "WATER" if k.startswith("cda_") else "", "" if v is None else f"{v * scale:.4g}")])
    return f.getvalue()
