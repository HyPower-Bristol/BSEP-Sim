# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What a result came from: the inputs, the code, the data tables and the packages (docs/models/design-report.md).

`manifest(cfg)` goes on every EngineResult. `registry_status()` is added when a run is written to disk."""
from __future__ import annotations

import functools
import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ("data/extracted", "data/gas_side", "data/external")          # the tables the models read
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


def input_files(cfg) -> dict:
    """{field: {name, sha256}} of the files the config points to."""
    out = {}
    for field, v in (("gas_side.ratio_table", getattr(cfg.gas_side, "ratio_table", None)),
                     ("transient.ael_file", getattr(cfg.transient, "ael_file", None)),
                     ("transient.table_file", getattr(cfg.transient, "table_file", None))):
        if v:
            p = Path(v) if Path(v).is_absolute() else ROOT / v
            out[field] = dict(name=p.name, sha256=_sha(_text(p)) if p.is_file() else None)
    return out


def manifest(cfg) -> dict:
    code, conf = code_version(), json.loads(cfg.model_dump_json())
    return dict(created=datetime.now(timezone.utc).isoformat(), python=platform.python_version(), git=code["git"], code=dict(code),
                packages={n: _version(n) for n in PACKAGES}, data=dict(data_version()),
                config_sha256=_sha(json.dumps(conf, sort_keys=True, separators=(",", ":")).encode()), input_files=input_files(cfg),
                config=conf)


def registry_status(rows=None) -> dict:
    """{check id: status} of the verification registry, or {"error": reason} when it cannot be read."""
    try:
        from bsep_sim.validation import registry
        return {r["id"]: r["status"] for r in (registry.run_all() if rows is None else rows)}
    except Exception as e:                      # the run is still written, with the reason in place of the statuses
        return {"error": f"{type(e).__name__}: {e}"}
