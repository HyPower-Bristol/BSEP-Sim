# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Find and read the files that users and configs name."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "bsep_sim/tables"           # the published tables the models read, shipped in the wheel
WORK = ROOT if (ROOT / "pyproject.toml").is_file() else Path.cwd()          # runs/ goes in the checkout, or here for a wheel
GAS_SIDE = "data/gas_side/"                 # how configs name the heat-load tables in TABLES / "gas_side"


def read_user_text(path) -> str:
    """The text of a UTF-8 file, with or without the byte order mark Excel's "CSV UTF-8" puts first. Line ends become \\n."""
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as e:
        raise ValueError(f"{path}: not UTF-8 text (byte {e.start}); save it as UTF-8, in Excel as 'CSV UTF-8'") from e


def private_data() -> Path:
    """The folder with the data that is not public, laid out like data/ (r2s_drive/, validation/r2s26_*.csv). Set it with
    the environment variable BSEP_DATA_PRIVATE. Without it, the repository's own data/ folder is used."""
    v = os.environ.get("BSEP_DATA_PRIVATE")
    return Path(v).expanduser() if v else ROOT / "data"


def data_name(path) -> str:
    """How a file in data/ or private_data() is named in the app and in configs: data/..., wherever the private folder is."""
    p = Path(path).resolve()
    for base in (private_data().resolve(), (ROOT / "data").resolve()):
        if base in p.parents:
            return "data/" + p.relative_to(base).as_posix()
    raise ValueError(f"{path} is in neither data/ nor the private data folder")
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
    there, then the repository root. working_dir False leaves the middle step out. The file itself may be missing.
    `data/gas_side/NAME` is a table shipped with the package. A `data/` path that the repository lacks is looked for in
    private_data()."""
    p = Path(path)
    shipped = p.as_posix().removeprefix(GAS_SIDE)
    if shipped != p.as_posix() and not (ROOT / p).exists() and not (working_dir and p.exists()):
        return TABLES / "gas_side" / shipped
    if p.is_absolute() or (working_dir and p.exists()):
        return p
    if p.parts[:1] == ("data",) and not (ROOT / p).exists():
        q = private_data() / Path(*p.parts[1:])
        if q.exists():
            return q
    return ROOT / p
