# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Input handling: size limits, patching, validation with errors tied to fields, safe file paths."""
from __future__ import annotations

import copy
import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.migrate import newer
from bsep_sim.textio import EXAMPLES, TABLES, WORK, in_data, input_file, load_yaml, read_user_text

ROOT = WORK
DESIGNS = ROOT / "designs"
RUNS = ROOT / "runs"
CONFIGS = EXAMPLES
DATA = ROOT / "data"

MAX_BYTES = 1_000_000
MAX_NODES = 20_000
MAX_DEPTH = 12
MAX_STR = 2_000
MAX_LIST = 2_000
MAX_CIRCUITS = 4
STATIONS = (20, 1000)
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ -]{0,79}\Z")


class InputError(ValueError):
    """Bad request content. `.errors` is a list of dict(path, message)."""

    def __init__(self, errors):
        self.errors = errors if isinstance(errors, list) else [dict(path="", message=str(errors))]
        super().__init__("; ".join(e["message"] if e["path"] in ("", "body", "file", "path") else f"{e['path']}: {e['message']}" for e in self.errors))


class Outdated(InputError):
    """A save on top of a version that this page has not seen. `.version` is the newest one."""

    def __init__(self, name, version):
        super().__init__([dict(path="name", message=f"{name} was saved somewhere else since it was opened here, and is now at version {version}. Nothing was saved")])
        self.version = version


def check_size(obj, depth=0, count=None):
    """Reject oversized or too deeply nested input (only plain JSON types are ever accepted)."""
    count = count if count is not None else [0]
    count[0] += 1
    if count[0] > MAX_NODES:
        raise InputError("input has too many values (limit %d)" % MAX_NODES)
    if depth > MAX_DEPTH:
        raise InputError("input nested too deeply (limit %d)" % MAX_DEPTH)
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str) or len(k) > 200:
                raise InputError("keys must be short strings")
            check_size(v, depth + 1, count)
    elif isinstance(obj, list):
        if len(obj) > MAX_LIST:
            raise InputError("a list is longer than %d" % MAX_LIST)
        for v in obj:
            check_size(v, depth + 1, count)
    elif isinstance(obj, str):
        if len(obj) > MAX_STR:
            raise InputError("a string is longer than %d characters" % MAX_STR)
    elif obj is not None and not isinstance(obj, (int, float, bool)):
        raise InputError("only JSON values are accepted")


def _steps(path):
    for p in re.split(r"[.\[\]]+", path):
        if p != "":
            yield int(p) if p.lstrip("-").isdigit() else p


def normalise(d):
    """A single cooling mapping becomes a one-item list (the schema accepts both)."""
    if not isinstance(d, dict):
        raise InputError([dict(path="config", message="expected an object with the design's blocks")])
    d = copy.deepcopy(d)
    if isinstance(d.get("cooling"), dict):
        d["cooling"] = [d["cooling"]]
    return d


def set_path(d, path, value):
    steps = list(_steps(path))
    if not steps:
        raise InputError(dict(path=path, message="empty path"))
    cur = d
    for i, s in enumerate(steps[:-1]):
        nxt = steps[i + 1]
        if isinstance(cur, list):
            if not isinstance(s, int) or not -len(cur) <= s < len(cur):
                raise InputError([dict(path=path, message=f"index {s} out of range")])
            cur = cur[s]
        elif not isinstance(cur, dict):
            raise InputError([dict(path=path, message="goes through a value that has no fields")])
        else:
            if s not in cur or cur[s] is None:
                cur[s] = [] if isinstance(nxt, int) else {}
            cur = cur[s]
    last = steps[-1]
    if isinstance(cur, list):
        if not isinstance(last, int) or not -len(cur) <= last <= len(cur):
            raise InputError([dict(path=path, message=f"index {last} out of range")])
        if last == len(cur):
            cur.append(value)
        else:
            cur[last] = value
    elif not isinstance(cur, dict):
        raise InputError([dict(path=path, message="goes through a value that has no fields")])
    else:
        cur[last] = value


def merge(d, patch):
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(d.get(k), dict):
            merge(d[k], v)
        else:
            d[k] = copy.deepcopy(v)


def apply_patch(base, patch=None, merge_patch=None):
    """patch: {dotted.path: value} (value None clears an optional field; a path ending in an index appends or sets).
    merge_patch: nested mapping merged into the config."""
    for name, p in (("patch", patch), ("merge", merge_patch)):
        if p is not None and not isinstance(p, dict):
            raise InputError([dict(path=name, message="expected an object")])
    check_size(patch or {})
    check_size(merge_patch or {})
    d = normalise(base)
    if merge_patch:
        merge(d, normalise(merge_patch) if isinstance(merge_patch.get("cooling"), dict) else merge_patch)
    for p, v in (patch or {}).items():
        set_path(d, p, copy.deepcopy(v))
    return d


def _loc(loc):
    return ".".join(str(x) for x in loc)


def server_checks(d):
    """Limits the server adds to the schema: station range, circuit count, file paths inside the repository's data
    folder. Returns a list of dict(path, message)."""
    errs = []
    cool = d.get("cooling")
    if isinstance(cool, list):
        if len(cool) > MAX_CIRCUITS:
            errs.append(dict(path="cooling", message=f"at most {MAX_CIRCUITS} circuits"))
        for i, k in enumerate(cool):
            n = k.get("n_stations") if isinstance(k, dict) else None
            if isinstance(n, (int, float)) and not isinstance(n, bool) and not STATIONS[0] <= n <= STATIONS[1]:
                errs.append(dict(path=f"cooling.{i}.n_stations", message=f"number of stations must be {STATIONS[0]} to {STATIONS[1]}"))
    for path, base in (("gas_side.ratio_table", ROOT), ("transient.ael_file", ROOT)):
        a, b = path.split(".")
        v = (d.get(a) or {}).get(b) if isinstance(d.get(a), dict) else None
        if isinstance(v, str):
            try:
                p = input_file(v, working_dir=False)
                shipped = (TABLES / "gas_side").resolve() in p.resolve().parents
                if not in_data(p) and not shipped:
                    errs.append(dict(path=path, message="must be an existing file inside the repository data/ folder"))
                elif not p.is_file() and (DATA / "r2s_drive").resolve() in p.resolve().parents:
                    pass    # team-private test data, absent from the public repository; the run that reads it says so
                elif not p.is_file():
                    errs.append(dict(path=path, message="must be an existing file inside the repository data/ folder"))
            except (OSError, ValueError):
                errs.append(dict(path=path, message="bad path"))
    return errs


def validate(d):
    """-> (EngineConfig | None, [dict(path, message, type)]). Never raises on content."""
    try:
        d = normalise(d)
    except Exception as e:      # noqa: BLE001 - malformed input
        return None, [dict(path="", message=str(e), type="input")]
    errs = []
    try:
        check_size(d)
    except InputError as e:
        return None, e.errors
    late = newer(d)
    if late:
        return None, [dict(path="schema_version", message=late, type="version")]
    errs += [dict(e, type="server") for e in server_checks(d)]
    try:
        cfg = EngineConfig.model_validate(d)
    except ValidationError as e:
        for x in e.errors():
            msg = x["msg"].removeprefix("Value error, ")
            if x["type"] == "extra_forbidden":
                msg = "unknown field (not in the schema)"
            elif x["type"] == "missing":
                msg = "required"
            errs.append(dict(path=_loc(x["loc"]), message=msg, type=x["type"]))
        return None, errs
    if errs:
        return None, errs
    return cfg, []


def safe_name(name):
    if not isinstance(name, str) or not NAME_RE.match(name) or name.endswith((".", " ")):
        raise InputError([dict(path="name", message="names use letters, digits, spaces, '.', '_' and '-' (max 80), starting with a letter or digit")])
    return name


def safe_child(folder: Path, name: str, suffix=".yaml") -> Path:
    """folder/name+suffix, refusing anything that resolves outside the folder."""
    safe_name(name)
    p = (folder / (name + suffix)).resolve()
    if folder.resolve() not in p.parents:
        raise InputError([dict(path="name", message="path outside the allowed folder")])
    return p


def safe_run_file(rel: str) -> Path:
    """A file under runs/ (reports and exports), refusing traversal and dot files."""
    p = (RUNS / rel).resolve()
    if RUNS.resolve() not in p.parents or any(part.startswith(".") for part in Path(rel).parts) or not p.is_file():
        raise InputError([dict(path="file", message="no such file in runs/")])
    return p


def load_yaml_file(p: Path):
    try:
        return load_yaml(read_user_text(p))
    except (yaml.YAMLError, ValueError) as e:
        raise InputError([dict(path="file", message=f"{p.name} cannot be read: {e}")]) from e
