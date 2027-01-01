# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What a result came from: the inputs, the code, the data tables and the packages (docs/models/design-report.md).

`manifest(cfg)` goes on every EngineResult. `registry_status()` is added when a run is written to disk."""
from __future__ import annotations

import functools
import hashlib
import json
import ntpath
import platform
import posixpath
import re
import subprocess
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

from bsep_sim.textio import input_file

ROOT = Path(__file__).resolve().parents[2]
DATA = ("bsep_sim/tables",)          # the tables the models read
PACKAGES = ("numpy", "scipy", "CoolProp", "rocketcea", "feos", "scikit-fem")


def _version(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "not installed"


def _git(*args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8", timeout=5)
    return r.stdout.strip() if r.returncode == 0 else ""


@functools.lru_cache(maxsize=1)
def code_version() -> dict:
    """Package version, and the git revision when the package runs from its own checkout. `changed` is True when tracked
    code or data differ from that revision. Read once per process, as the code itself is."""
    out = dict(version=_version("bsep-sim"), git="no git", changed=None)
    try:
        top = _git("rev-parse", "--show-toplevel")
        if top and Path(top).resolve() == ROOT:
            out.update(git=_git("rev-parse", "--short", "HEAD") or "no git",
                       changed=bool(_git("status", "--porcelain", "--untracked-files=no", "--", "bsep_sim", *DATA)))
    except (OSError, subprocess.SubprocessError):
        pass
    return out


def version_text():
    """The version and, in a clone, the commit: what a fault report has to name."""
    c = code_version()
    return c["version"] + (f" ({c['git']}{', changed' if c['changed'] else ''})" if c["git"] != "no git" else "")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _text(path) -> bytes:
    return Path(path).read_bytes().replace(b"\r\n", b"\n")           # a Windows checkout gives the same hash


@functools.lru_cache(maxsize=1)
def data_version() -> dict:
    """One hash over the name and content of every data table, and how many there are."""
    files = sorted((p.relative_to(ROOT).as_posix(), p) for d in DATA for p in (ROOT / d).rglob("*")
                   if p.is_file() and not p.name.startswith("."))
    return dict(sha256=_sha("\n".join(f"{n} {_sha(_text(p))}" for n, p in files).encode()), files=len(files))


NO_NUMBERS = ("web", "ui", "server", "report")                          # parts of the package that show results and do not make them


@functools.lru_cache(maxsize=1)
def results_version() -> str:
    """Package version and one hash over the code and data tables that results come from. Stored designs of another version are not mixed with new ones."""
    src = ROOT / "bsep_sim"
    files = sorted((p.relative_to(src).as_posix(), p) for p in src.rglob("*.py") if p.relative_to(src).parts[0] not in NO_NUMBERS)
    code = "\n".join(f"{n} {_sha(_text(p))}" for n, p in files)
    return f"{code_version()['version']} {_sha((code + data_version()['sha256']).encode())[:12]}"


def input_files(cfg) -> dict:
    """{field: {name, sha256}} of the files the config points to, found the way the model finds them."""
    g, t = cfg.gas_side, cfg.transient
    out = {}
    for field, v, working_dir, read in (("gas_side.ratio_table", getattr(g, "ratio_table", None), False, _text),
                                        ("transient.ael_file", getattr(t, "ael_file", None), True, Path.read_bytes),      # binary HDF5
                                        ("transient.table_file", getattr(t, "table_file", None), True, _text)):
        if v:
            p = input_file(v, working_dir)
            out[field] = dict(name=p.name, sha256=_sha(read(p)) if p.is_file() else None)
    return out


def shown_config(cfg) -> dict:
    """The design with every default filled in, as a report or a run folder shows it: a full path of this computer is cut to the name of the file."""
    def cut(o):
        if isinstance(o, dict):
            return {k: cut(v) for k, v in o.items()}
        if isinstance(o, list):
            return [cut(v) for v in o]
        return ntpath.basename(o) if isinstance(o, str) and (posixpath.isabs(o) or re.match(r"[A-Za-z]:[\\/]|\\\\", o)) else o
    return cut(json.loads(cfg.model_dump_json(exclude={"modes"})))


def manifest(cfg) -> dict:
    code, conf = code_version(), json.loads(cfg.model_dump_json(exclude={"modes"}))      # modes: kept for the app, no result depends on them
    return dict(created=datetime.now(timezone.utc).isoformat(), python=platform.python_version(), git=code["git"], code=dict(code),
                packages={n: _version(n) for n in PACKAGES}, data=dict(data_version()),
                config_sha256=_sha(json.dumps(conf, sort_keys=True, separators=(",", ":")).encode()), input_files=input_files(cfg),
                config=shown_config(cfg))


def registry_status(rows=None) -> dict:
    """{check id: status} of the verification registry, or {"error": reason} when it cannot be read."""
    try:
        from bsep_sim.validation import registry
        return {r["id"]: r["status"] for r in (registry.run_all() if rows is None else rows)}
    except Exception as e:                      # the run is still written, with the reason in place of the statuses
        name = getattr(e, "filename", None)     # the message can hold a local path, so only the file name is kept
        return {"error": type(e).__name__ + (f": {Path(name).name}" if isinstance(name, (str, Path)) else "")}
