# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Schema versions of design configs and as-built hardware files, and the upgrade of older files (docs/models/schema.md).

A file's `schema_version` is an integer; a file without one is version 0. Each step below turns version n into n + 1 on the
parsed mapping, returns what it changed, and never alters a number. `upgrade` applies the steps in memory when a file is
loaded; `bsep migrate FILE [--write]` shows the same changes and writes them only with --write (keeping FILE.bak).
"""
from __future__ import annotations

import copy
import difflib
import re
import sys
from pathlib import Path

import yaml

from bsep_sim.textio import read_user_text

CONFIG_VERSION = 1
HARDWARE_VERSION = 1
HARDWARE_FORMAT = "bsep-as-built-engine/1"

_noticed: set[str] = set()


def _config_0_to_1(d: dict) -> list[str]:
    changes = []
    if isinstance(d.get("cooling"), dict):
        d["cooling"] = [d["cooling"]]
        changes.append("cooling: a single mapping became a one-circuit list")
    return changes


_CONFIG_STEPS = [_config_0_to_1]
_HARDWARE_STEPS = [lambda d: []]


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
        raise ValueError(f"{label}schema_version {v} is newer than this code reads ({current}); update BSEP-Sim")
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
    """One stderr line per file and process when an older file was upgraded in memory."""
    if changes and str(path) not in _noticed:
        _noticed.add(str(path))
        print(f"bsep: {path}: older schema, upgraded in memory ({len(changes)} change{'s' if len(changes) > 1 else ''}; "
              f"`bsep migrate {path}` shows them)", file=sys.stderr)


def _only_stamps(changes) -> bool:
    return all("schema_version" in c for c in changes)


def _stamp_text(text: str, k: str, d: dict) -> str | None:
    """Insert `schema_version: n` lines into the original text (comments and layout kept); None if the layout is not simple."""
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


def migrate_file(path, write: bool = False) -> tuple[str, list[str], bool]:
    """(unified diff, changes, written). Without write nothing is touched; with it FILE.bak keeps the original."""
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"{path}: no such file")
    text = read_user_text(p)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ValueError(f"{path}: not valid YAML: {e}") from e
    k = kind(data)
    if k is None:
        raise ValueError(f"{path}: not an engine config or as-built engine file")
    new, changes = upgrade(data)
    if not changes:
        return "", [], False
    new_text = _stamp_text(text, k, new) if _only_stamps(changes) else None
    if new_text is None:
        new_text = yaml.safe_dump(new, sort_keys=False, default_flow_style=None, width=120)
        if "#" in text:
            changes = changes + ["file rewritten from the parsed data: its comments are not kept (the .bak has them)"]
    diff = "".join(difflib.unified_diff(text.splitlines(keepends=True), new_text.splitlines(keepends=True),
                                        f"{p.name} (old)", f"{p.name} (migrated)"))
    if write:
        bak = p.with_name(p.name + ".bak")
        bak.write_text(text, encoding="utf-8")
        p.write_text(new_text, encoding="utf-8")
    return diff, changes, write
