# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep asbuilt`: an inspection table to the as-built record of a hardware file (docs/models/as-built.md)."""
from __future__ import annotations

from pathlib import Path


def add_cli(sub):
    p = sub.add_parser("asbuilt", help="measurements of the finished part, from an inspection table to the as-built record of a hardware file")
    p.add_argument("hardware", help="as-built engine file, or a design that is frozen for it")
    p.add_argument("--measured", default=None, metavar="TABLE", help="inspection table, .csv or .xlsx: quantity, value, unit, and x for a place along the engine")
    p.add_argument("--sheet", default=None, help="sheet of a workbook (default: the first)")
    p.add_argument("--template", default=None, metavar="TABLE.csv", help="write a table to fill in, with the design values beside it")
    p.add_argument("-o", "--out", default=None, help="hardware file to write. An existing file is never overwritten")


def cli_main(a):
    from bsep_sim.cli import _flags, _table
    from bsep_sim.data import asbuilt as ab
    from bsep_sim.engine.offdesign import load_hardware
    if (a.template is None) == (a.measured is None):
        raise ValueError("give the inspection table with --measured, or --template to write one to fill in")
    for f in (a.template, a.out):
        if f and Path(f).exists():
            raise ValueError(f"{f} exists already. Give a new name")
    hw = load_hardware(a.hardware)
    if a.template:
        Path(a.template).write_text(ab.template(hw), encoding="utf-8")
        print(f"written to {a.template}. Fill in value, and delete the rows that were not measured. Several rows for one place are averaged")
        return 0
    r = ab.read(a.measured, a.sheet)
    d = ab.build(r, hw)
    print(f"{r.file}: {len(r.rows)} readings, sha256 {r.sha256[:16]}\n")
    u = lambda k: (1e6, "mm2") if k.startswith("cda_") else (1e6, "um") if k == "roughness_ra" else (1e3, "mm")                        # noqa: E731
    _table([dict(quantity=q["label"], x_mm="" if q["x"] is None else round(1e3 * q["x"], 2), readings=q["n"], measured=q["mean"] * u(q["key"])[0], design=None if q["design"] is None else q["design"] * u(q["key"])[0], unit=u(q["key"])[1],
                 deviation_pct=None if q["deviation"] is None else 100 * q["deviation"], range=(q["most"] - q["least"]) * u(q["key"])[0]) for q in d["rows"]])
    new = hw.with_as_built(**d["as_built"])
    if "throat_diameter" in d["as_built"]:
        print(f"\nthroat area {new.throat_area * 1e6:.2f} mm2, {100 * (new.throat_area / hw.throat_area_design - 1):+.2f} % on the design. At the same flow the chamber pressure changes by {100 * (hw.throat_area_design / new.throat_area - 1):+.2f} %")
    _flags(d["flags"])
    if a.out:
        new.save(a.out)
        print(f"\nwritten to {a.out}. Use it with bsep fire, envelope, plan and compare-fire")
    else:
        print("\nnothing is saved. Give a new hardware file with -o")
    return 0
