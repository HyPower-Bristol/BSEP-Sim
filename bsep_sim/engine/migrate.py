# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Schema versions of design configs and as-built hardware files, and the upgrade of older files (docs/models/schema.md).

A file's `schema_version` is an integer; a file without one is version 0. Each step below turns version n into n + 1 on the
parsed mapping, returns what it changed, and never alters a number. A step also returns a line for an entry that this version treats in
another way. `upgrade` applies the steps in memory when a file is loaded and the list is shown; `bsep migrate FILE [--write]` shows the
same changes and writes them only with --write (keeping FILE.bak).

A version is raised in the first change after a release that adds or alters a field, so that the released program refuses the newer file
by its number (tests/test_schema.py compares the fields with those of the last release).
"""
from __future__ import annotations

import copy
import difflib
import json
import re
import sys
from pathlib import Path

import yaml

from bsep_sim.textio import load_json, load_yaml, read_user_text

CONFIG_VERSION = 2
HARDWARE_VERSION = 2
HARDWARE_FORMAT = "bsep-as-built-engine/1"

# optional entries that had a value of the program's own when left out: what it was, and what a blank one does now
BLANK_NOW = {
    "structures.n_fires": (3, "the creep and life checks read NOT CHECKED until it is given"),
    "structures.burn_time": (5.0, "the creep check reads NOT CHECKED until it is given"),
    "structures.flange.gasket_load": (0.0, "the flange check reads NOT CHECKED until it is given"),
    "transient.t_after": (6.0, "the run goes on until the coolant left in the jacket cannot get hotter"),
}

_noticed: set[str] = set()


def _config_0_to_1(d: dict) -> list[str]:
    changes = []
    if isinstance(d.get("cooling"), dict):
        d["cooling"] = [d["cooling"]]
        changes.append("cooling: a single mapping became a one-circuit list")
    return changes


def _config_1_to_2(d: dict) -> list[str]:
    """After release 0.1.0-alpha.1: new optional fields (injector types, face layout, feed system). No field was removed or renamed.
    Four entries no longer have a value of their own when they are left out (BLANK_NOW), and the list says so. One entry is read in another way: a hot-wall limit above the value held for the liner is no longer used. A key of a `limits`
    entry that nothing reads was accepted without a word and is refused now. It is kept as text in the `note` of the entry."""
    from types import SimpleNamespace

    from bsep_sim.engine.wall_limit import wall_limit
    out = _blank_now(d)
    if not isinstance(d.get("limits"), dict):
        return out
    out += _limit_notes(d["limits"])
    if not d.get("cooling"):
        return out
    try:
        w = wall_limit(SimpleNamespace(liner=d.get("liner") or "IN718", limits=d["limits"]))
    except (ValueError, KeyError, TypeError, AttributeError):          # no liner of this program: the schema refuses it with its own message
        return out
    return out + ([f"limits.T_wg_max is kept in the file and read in another way: {w.note}"] if w.unused else [])


def _blank_now(d: dict) -> list[str]:
    out = []
    for path, (was, now) in BLANK_NOW.items():
        *blocks, key = path.split(".")
        b = d
        for k in blocks:
            b = b.get(k) if isinstance(b, dict) else None
        if isinstance(b, dict) and key not in b:
            out.append(f"{path} is not in the file. It counted as {was:g} and is blank now: {now}")
    return out


def _limit_notes(limits: dict) -> list[str]:
    from bsep_sim.engine.config import ALLOWANCE, LIMIT_KEYS
    out = []
    for name, e in limits.items():
        odd = [k for k in e if k not in LIMIT_KEYS and (k, name) != (ALLOWANCE, "print_height")] if isinstance(e, dict) else []
        if not odd:
            continue
        was = [str(e["note"])] if e.get("note") is not None else []
        e["note"] = "; ".join(was + [f"{k}: {e.pop(k)}" for k in odd])
        out.append(f"limits.{name}: nothing reads {', '.join(map(str, odd))}, kept in the note of the entry. Check that it is no misspelt key")
    return out


_CONFIG_STEPS = [_config_0_to_1, _config_1_to_2]
_HARDWARE_STEPS = [lambda d: [], lambda d: []]


def newer(d, current=None) -> str:
    """Plain message for a file of a newer version than this program reads, else ''."""
    current = CONFIG_VERSION if current is None else current
    v = d.get("schema_version") if isinstance(d, dict) else None
    if not isinstance(v, int) or isinstance(v, bool) or v <= current:
        return ""
    return f"this file was saved by a newer version of BSEP-Sim (schema version {v}, this program reads up to {current}). Update BSEP-Sim to open it"


def kind(data) -> str | None:
    """'hardware', 'config' or None (not an engine file: a flight config has a top-level `body`)."""
    if not isinstance(data, dict) or "body" in data:
        return None
    return "hardware" if "format" in data else "config"


def _run(d: dict, steps: list, current: int, label: str) -> list[str]:
    v = d.get("schema_version", 0)
    if not isinstance(v, int) or isinstance(v, bool) or v < 0:
        raise ValueError(f"{label}schema_version must be a non-negative integer, got {v!r}")
    if v > current:
        raise ValueError(newer(d, current))
    changes = []
    for n in range(v, current):
        changes += steps[n](d)
    if v < current:
        d["schema_version"] = current
        changes.insert(0, f"{label}schema_version {v} -> {current}")
    return changes


def upgrade(data) -> tuple[dict, list[str]]:
    """(upgraded copy, changes). An engine config or a hardware file; anything else is returned unchanged."""
    k = kind(data)
    if k is None:
        return data, []
    d = copy.deepcopy(data)
    if k == "config":
        return d, _run(d, _CONFIG_STEPS, CONFIG_VERSION, "")
    changes = _run(d, _HARDWARE_STEPS, HARDWARE_VERSION, "")
    if isinstance(d.get("config"), dict):
        changes += _run(d["config"], _CONFIG_STEPS, CONFIG_VERSION, "config.")
    return d, changes


def notice(path, changes) -> None:
    """Say on stderr, once per file and process, what was changed in memory when an older file was opened."""
    if changes and str(path) not in _noticed:
        _noticed.add(str(path))
        print("\n".join([f"bsep: {path} is a file of an older version. Changed in memory while opening it:", *(f"  - {c}" for c in changes),
                         f"  The file itself is unchanged. `bsep migrate {path} --write` saves it in the current version."]), file=sys.stderr)


def _only_stamps(changes) -> bool:
    return all("schema_version" in c or "is kept in the file" in c or "is not in the file" in c for c in changes)


def _stamp_text(text: str, k: str, d: dict) -> str | None:
    """The original text with `schema_version: n` lines inserted, or the numbers of the lines there replaced (comments and layout kept).
    None if the layout is not simple."""
    want = HARDWARE_VERSION if k == "hardware" else CONFIG_VERSION
    nested = k == "hardware" and isinstance(d.get("config"), dict)
    old = re.findall(r"(?m)^( *)schema_version: *\d+", text)
    if len(old) == 1 + nested and "" in old:
        return re.sub(r"(?m)^( *)schema_version: *\d+", lambda m: f"{m[1]}schema_version: {CONFIG_VERSION if m[1] else want}", text)
    lines = text.splitlines(keepends=True)
    out, done_top, done_nested = [], False, k == "config" or not isinstance(d.get("config"), dict)
    top = f"schema_version: {HARDWARE_VERSION if k == 'hardware' else CONFIG_VERSION}\n"
    i = 0
    if "schema_version" in text and re.search(r"(?m)^schema_version:", text):
        return None
    while i < len(lines):
        ln = lines[i]
        if not done_top and ln.strip() and not ln.lstrip().startswith("#"):
            out.append(top)
            done_top = True
        out.append(ln)
        if not done_nested and re.match(r"config:\s*(#.*)?$", ln):
            nxt = next((x for x in lines[i + 1:] if x.strip()), "")
            ind = len(nxt) - len(nxt.lstrip())
            if ind == 0:
                return None
            out.append(" " * ind + f"schema_version: {CONFIG_VERSION}\n")
            done_nested = True
        i += 1
    return "".join(out) if done_top and done_nested else None


def _plain(v):
    """The data in one spelling: no order of keys, a NaN equal to itself, and 1 apart from 1.0 and True."""
    if isinstance(v, dict):
        return sorted((repr(k), _plain(x)) for k, x in v.items())
    return [_plain(x) for x in v] if isinstance(v, list) else repr(v)


def _same(text: str, d: dict, read) -> bool:
    try:
        return _plain(read(text)) == _plain(d)
    except (yaml.YAMLError, ValueError):
        return False


def backup_name(p: Path) -> Path:
    """FILE.bak, or FILE.bak2, FILE.bak3 and so on when a backup of an earlier migration is there."""
    n, bak = 1, p.with_name(p.name + ".bak")
    while bak.exists():
        n += 1
        bak = p.with_name(f"{p.name}.bak{n}")
    return bak


def migrate_file(path, write: bool = False) -> tuple[str, list[str], bool]:
    """(unified diff, changes, written). Without write nothing is touched; with it FILE.bak keeps the original."""
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"{path}: no such file")
    text = read_user_text(p)
    json_file = p.suffix.lower() == ".json"
    read = load_json if json_file else load_yaml
    try:
        data = read(text)
    except (yaml.YAMLError, ValueError) as e:
        raise ValueError(f"{path}: not valid {'JSON' if json_file else 'YAML'}: {e}") from e
    k = kind(data)
    if k is None:
        raise ValueError(f"{path}: not an engine config or as-built engine file")
    new, changes = upgrade(data)
    if not changes:
        return "", [], False
    new_text = _stamp_text(text, k, new) if _only_stamps(changes) and not json_file else None
    if new_text is None or not _same(new_text, new, read):          # a layout that a stamp breaks: `---`, `%YAML`, flow style, an indented or quoted key
        new_text = (json.dumps(new, indent=2, ensure_ascii=False) + "\n") if json_file else yaml.safe_dump(new, sort_keys=False, default_flow_style=None, width=120, allow_unicode=True)
        if not _same(new_text, new, read):
            raise ValueError(f"{path}: the file in the current version does not read back as the same design, so nothing was written")
        if "#" in text and not json_file:
            changes = changes + ["file rewritten from the parsed data: its comments are not kept (the .bak has them)"]
    diff = "".join(difflib.unified_diff(text.splitlines(keepends=True), new_text.splitlines(keepends=True),
                                        f"{p.name} (old)", f"{p.name} (migrated)"))
    if write:
        bak = backup_name(p)
        bak.write_bytes(p.read_bytes())
        p.write_text(new_text, encoding="utf-8")
        changes = [*changes, f"the original is kept as {bak.name}"]
    return diff, changes, write
