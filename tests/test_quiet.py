# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Warnings reach the user unless bsep_sim/quiet.py names them (#105)."""
import ast
import re
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _blanket(call):
    """An "ignore" filter that names no category, message or module."""
    name = getattr(call.func, "attr", getattr(call.func, "id", ""))
    if name not in ("filterwarnings", "simplefilter") or not call.args or getattr(call.args[0], "value", None) != "ignore":
        return False
    return len(call.args) == 1 and not ({"category", "message", "module"} & {k.arg for k in call.keywords})


def test_no_blanket_filter():
    bad = []
    for top in ("bsep_sim", "tools", "tests"):
        for p in sorted((ROOT / top).rglob("*.py")):
            if not p.name.startswith("._"):
                bad += [f"{p.relative_to(ROOT).as_posix()}:{n.lineno}" for n in ast.walk(ast.parse(p.read_bytes()))
                        if isinstance(n, ast.Call) and _blanket(n)]
    assert not bad, "name the category, message or module: " + ", ".join(bad)


def test_only_the_named_warnings_are_hidden():
    from bsep_sim import quiet
    with warnings.catch_warnings(record=True) as seen:
        warnings.resetwarnings()
        warnings.simplefilter("always")
        quiet.known()
        for module, text in (("rocketcea.Isp", "divide by zero encountered in scalar divide"), ("bsep_sim.heat.bartz", "divide by zero encountered in scalar divide"),
                             ("rocketcea.Isp", "overflow encountered in scalar power")):
            warnings.warn_explicit(text, RuntimeWarning, "x.py", 1, module=module)
    assert [re.sub(" .*", "", str(w.message)) for w in seen] == ["divide", "overflow"]
