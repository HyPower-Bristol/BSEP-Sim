# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Find and read the files that users and configs name."""
from __future__ import annotations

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


def input_file(path, working_dir=True) -> Path:
    """Where a file named in a config is read from: an absolute path as it is, then the working directory when the file is
    there, then the repository root. working_dir False leaves the middle step out. The file itself may be missing.
    `data/gas_side/NAME` is a table shipped with the package."""
    p = Path(path)
    shipped = p.as_posix().removeprefix(GAS_SIDE)
    if shipped != p.as_posix() and not (ROOT / p).exists() and not (working_dir and p.exists()):
        return TABLES / "gas_side" / shipped
    return p if p.is_absolute() or (working_dir and p.exists()) else ROOT / p
