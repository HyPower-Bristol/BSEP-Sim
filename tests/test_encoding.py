# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every text read and write, and the text output of every child process, names its encoding, so Windows (cp1252 by default) reads the same bytes as Linux and macOS."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ABAQUS = {"tools/abaqus_make_decks.py", "tools/abaqus_sector3d_gen.py"}   # run by Abaqus python, which may be 2.7


def _arg(call, pos, name):
    """A constant argument by keyword or position, "" when it is left out and "?" when it is not a constant."""
    for k in call.keywords:
        if k.arg == name:
            return str(getattr(k.value, "value", "?"))
    return str(getattr(call.args[pos], "value", "?")) if len(call.args) > pos else ""


def _missing(call):
    f = call.func
    kw = {k.arg for k in call.keywords}
    if "encoding" in kw:
        return False
    if isinstance(f, ast.Name):
        return f.id == "open" and "b" not in _arg(call, 1, "mode")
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
        return "b" not in _arg(call, 1, "mode")
    if f.attr in ("run", "Popen", "check_output"):            # a child process's text output
        return any(_arg(call, 99, k) == "True" for k in ("text", "universal_newlines"))
    if f.attr == "open" and base in ("gzip", "bz2", "lzma"):          # binary unless the mode says text
        return "t" in _arg(call, 1, "mode")
    if f.attr == "open" and base == "io":
        return "b" not in _arg(call, 1, "mode")
    if f.attr == "open" and base not in ("webbrowser", "h5py", "os"):
        first = _arg(call, 0, "mode")                         # Path.open takes a mode here, ZipFile.open a member name
        return "b" not in first and (first == "" or re.fullmatch(r"[rwax+tU]+", first) is not None)
    return False


def _flagged(code):
    return any(_missing(n) for n in ast.walk(ast.parse(code)) if isinstance(n, ast.Call))


def test_the_check_tells_text_from_binary():
    for code in ("open(p)", "open(p, 'w')", "p.open()", "p.open('w')", "p.read_text()", "gzip.open(p, 'rt')", "io.open(p)",
                 "subprocess.run(c, text=True)", "subprocess.check_output(c, universal_newlines=True)"):
        assert _flagged(code), code
        assert not _flagged(code[:-1] + (", " if code[-2] != "(" else "") + "encoding='utf-8')"), code
    for code in ("open(p, 'rb')", "p.open('rb')", "gzip.open(p)", "gzip.open(p, 'rb')", "z.open(name)", "z.open('data.csv')",
                 "webbrowser.open(url)", "subprocess.run(c)", "subprocess.run(c, text=False)"):
        assert not _flagged(code), code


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
