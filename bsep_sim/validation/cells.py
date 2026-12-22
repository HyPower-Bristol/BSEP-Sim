# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Free text on its way into a table: one line, and no formula when a spreadsheet opens the file."""
from __future__ import annotations


def one_line(text, most=2000):
    """Text on one line without control characters, cut to `most` characters."""
    s = " ".join("".join(c if c.isprintable() else " " for c in str(text)).split())
    return s if len(s) <= most else s[:most - 1] + "…"


def csv_cell(v):
    """A cell for a CSV file. Text that a spreadsheet would take for a formula gets an apostrophe in front."""
    if not isinstance(v, str):
        return v
    s = one_line(v, 10_000)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def markdown_cell(v):
    return one_line(v).replace("|", "/")
