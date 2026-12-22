# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Find and read the files that users and configs name."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_user_text(path) -> str:
    """The text of a UTF-8 file, with or without the byte order mark Excel's "CSV UTF-8" puts first. Line ends become \\n."""
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as e:
        raise ValueError(f"{path}: not UTF-8 text (byte {e.start}); save it as UTF-8, in Excel as 'CSV UTF-8'") from e


def csv_cell(v):
    """A cell for a CSV file. Text that a spreadsheet would run as a formula (it starts with =, +, -, @, tab or return) gets an
    apostrophe in front. Numbers, also those held as text, stay as they are."""
    if not isinstance(v, str) or v[:1] not in ("=", "+", "-", "@", "\t", "\r"):
        return v
    try:
        float(v)
        return v
    except ValueError:
        return "'" + v


def csv_row(row) -> dict:
    return {k: csv_cell(v) for k, v in row.items()}


def input_file(path, working_dir=True) -> Path:
    """Where a file named in a config is read from: an absolute path as it is, then the working directory when the file is
    there, then the repository root. working_dir False leaves the middle step out. The file itself may be missing."""
    p = Path(path)
    return p if p.is_absolute() or (working_dir and p.exists()) else ROOT / p
