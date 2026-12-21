# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every text read and write names its encoding, so Windows (cp1252 by default) reads the same bytes as Linux and macOS."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ABAQUS = {"tools/abaqus_make_decks.py", "tools/abaqus_sector3d_gen.py"}   # run by Abaqus python, which may be 2.7


def _mode(call, pos):
    for k in call.keywords:
        if k.arg == "mode":
            return str(getattr(k.value, "value", "?"))
    return str(getattr(call.args[pos], "value", "?")) if len(call.args) > pos else ""


def _missing(call):
    f = call.func
    if any(k.arg == "encoding" for k in call.keywords):
        return False
    if isinstance(f, ast.Name):
        return f.id == "open" and "b" not in _mode(call, 1)
    if not isinstance(f, ast.Attribute):
        return False
    base = getattr(f.value, "id", None)
    if f.attr == "read_text":
        return not call.args
    if f.attr == "write_text":
        return len(call.args) < 2
    if f.attr in ("loadtxt", "genfromtxt", "savetxt"):
        return base in ("np", "numpy")
    if f.attr == "fdopen":
        return "b" not in _mode(call, 1)
    if f.attr == "open" and base not in ("webbrowser", "h5py", "os"):
        return "b" not in _mode(call, 1 if base in ("io", "gzip") else 0)
    return False


def test_text_io_names_an_encoding():
    bad = []
    for top in ("bsep_sim", "tools", "tests"):
        for path in sorted((ROOT / top).rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if path.name.startswith("._") or rel in ABAQUS:
                continue
            tree = ast.parse(path.read_bytes())
            bad += [f"{rel}:{n.lineno}" for n in ast.walk(tree) if isinstance(n, ast.Call) and _missing(n)]
    assert not bad, "pass encoding='utf-8': " + ", ".join(bad)
