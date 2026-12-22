# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Find and read the files that users and configs name."""
from __future__ import annotations

from numbers import Real
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_user_text(path) -> str:
    """The text of a UTF-8 file, with or without the byte order mark Excel's "CSV UTF-8" puts first. Line ends become \\n."""
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as e:
        raise ValueError(f"{path}: not UTF-8 text (byte {e.start}); save it as UTF-8, in Excel as 'CSV UTF-8'") from e


def input_file(path, working_dir=True) -> Path:
    """Where a file named in a config is read from: an absolute path as it is, then the working directory when the file is
    there, then the repository root. working_dir False leaves the middle step out. The file itself may be missing."""
    p = Path(path)
    return p if p.is_absolute() or (working_dir and p.exists()) else ROOT / p


def is_nan(v) -> bool:
    return isinstance(v, Real) and v != v


def blank(rows):
    """Rows (dicts or sequences) for a CSV file, with an empty cell where a value does not exist."""
    for r in rows:
        yield {k: "" if is_nan(v) else v for k, v in r.items()} if isinstance(r, dict) else ["" if is_nan(v) else v for v in r]


def no_nan(o):
    """The same data with None, null in JSON, for every value that does not exist. NaN is not JSON."""
    if isinstance(o, dict):
        return {k: no_nan(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [no_nan(v) for v in o]
    return None if is_nan(o) else o
