# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Find and read the files that users and configs name."""
from __future__ import annotations

import json
import math
import os
from numbers import Real
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "bsep_sim/tables"           # the published tables the models read, shipped in the wheel
CHECKOUT = (ROOT / "pyproject.toml").is_file()                             # False when installed from a wheel
WORK = ROOT if CHECKOUT else Path.cwd()     # holds runs/, designs/ and data/: the clone, or the folder a wheel is started in
EXAMPLES = ROOT / "configs" if CHECKOUT else ROOT / "bsep_sim/examples"     # the example engines (setup.py copies them into the wheel)
GAS_SIDE = "data/gas_side/"                 # how configs name the heat-load tables in TABLES / "gas_side"


def dump_json(o, **kw) -> str:
    """json.dumps with null for a number that is not finite. `NaN` is no JSON, and most programs refuse a file that holds it."""
    def plain(v):
        if isinstance(v, dict):
            return {k: plain(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [plain(x) for x in v]
        return None if isinstance(v, float) and not math.isfinite(v) else v
    default = kw.pop("default", None)
    return json.dumps(plain(o), default=None if default is None else lambda v: plain(default(v)), allow_nan=False, **kw)


def read_user_text(path) -> str:
    """The text of a UTF-8 file, with or without the byte order mark Excel's "CSV UTF-8" puts first. Line ends become \\n."""
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as e:
        raise ValueError(f"{path}: not UTF-8 text (byte {e.start}); save it as UTF-8, in Excel as 'CSV UTF-8'") from e


class _Strict(yaml.SafeLoader):
    """SafeLoader that refuses a key written twice. Plain YAML keeps the last one and drops the first without a word."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for k, _ in node.value if isinstance(node, yaml.MappingNode) else []:
            key = k.value if isinstance(k, yaml.ScalarNode) and k.tag != "tag:yaml.org,2002:merge" else None
            if key in seen:
                raise yaml.constructor.ConstructorError(None, None, f"the key {key!r} is given twice in one block, keep one of them", k.start_mark)
            if key is not None:
                seen.add(key)
        return super().construct_mapping(node, deep)


def load_yaml(text: str):
    """The data of a YAML text a user wrote. Raises yaml.YAMLError, also for a key given twice."""
    return yaml.load(text, Loader=_Strict)                                                                   # noqa: S506  a SafeLoader


def load_json(text: str):
    """The data of a JSON text a user wrote. Raises ValueError, also for a key given twice."""
    def pairs(items):
        keys = [k for k, _ in items]
        twice = next((k for k in keys if keys.count(k) > 1), None)
        if twice is not None:
            raise ValueError(f"the key {twice!r} is given twice in one block, keep one of them")
        return dict(items)
    return json.loads(text, object_pairs_hook=pairs)


def private_data() -> Path:
    """The folder with the data that is not public, laid out like data/ (r2s_drive/, validation/r2s26_*.csv). Set it with
    the environment variable BSEP_DATA_PRIVATE. Without it, the repository's own data/ folder is used."""
    v = os.environ.get("BSEP_DATA_PRIVATE")
    return Path(v).expanduser() if v else WORK / "data"


def data_name(path) -> str:
    """How a file in data/ or private_data() is named in the app and in configs: data/..., wherever the private folder is."""
    base, p = _inside(path)
    if base is None:
        raise ValueError(f"{path} is in neither data/ nor the private data folder")
    return "data/" + p.relative_to(base).as_posix()


def _inside(path):
    """(folder, path), both absolute, for a path in private_data() or data/, else (None, None). An entry directly in one of those folders,
    such as r2s_drive, may be a link to another disk. A link further down that leads out of it does not count as inside. A path with `..`
    in it is only judged by where it ends."""
    bases = (private_data(), WORK / "data")
    if ".." not in Path(path).parts:
        p = Path(os.path.abspath(path))
        for b in (Path(os.path.abspath(b)) for b in bases):
            if b in p.parents:
                end, homes = p.resolve(), (b.resolve(), (b / p.relative_to(b).parts[0]).resolve())
                return (b, p) if any(h == end or h in end.parents for h in homes) else (None, None)
    p = Path(path).resolve()
    for b in (b.resolve() for b in bases):
        if b in p.parents:
            return b, p
    return None, None


def in_data(path) -> bool:
    """Is this path inside data/ or the private data folder?"""
    return _inside(path)[0] is not None


def is_nan(v) -> bool:
    return isinstance(v, Real) and v != v


def csv_cell(v):
    """A cell for a CSV file. Text that a spreadsheet would run as a formula (it starts with =, +, -, @, tab or return) gets an
    apostrophe in front. Numbers, also those held as text, stay as they are. A value that does not exist (NaN) is an empty cell."""
    if is_nan(v):
        return ""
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
        if (WORK / p).exists():
            return WORK / p
    return ROOT / p


def no_nan(o):
    """The same data with None, null in JSON, for every value that does not exist. NaN is not JSON."""
    if isinstance(o, dict):
        return {k: no_nan(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [no_nan(v) for v in o]
    return None if is_nan(o) else o
