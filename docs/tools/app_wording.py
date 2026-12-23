# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""List wording in the text of the program that docs/reference/writing-pages.md rules out. Exit 1 if there is any.

Reads the strings of the Python code, without docstrings and comments, and those of the app's scripts and pages.

    python docs/tools/app_wording.py [FILE ...]"""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = ROOT / "bsep_sim"
SKIP = ("web/vendor/", "web/fonts/", "web/css/", "ui/theme.py")
RULES = (
    ("long dash", re.compile("\u2014")),
    ("bold in place of a heading", re.compile(r"<b>[^<]{2,45}(?::</b>|</b>:)")),
    ("semicolon", re.compile(r"^; (?=[A-Za-z])|(?<=[A-Za-z0-9)%.\]>])(?<!&amp)(?<!&nbsp)(?<!&lt)(?<!&gt)(?<!&thinsp)(?<!&middot)(?<!#\d\d\d\d)(?<!#\d\d\d\d\d); +(?=[A-Za-z0-9(])")),
    ("X, not Y", re.compile(r"\w, not (?:a|an|the|by|from|in|on|to|as)\b", re.IGNORECASE)),
)
CODE_LIKE = re.compile(r"\b(?:const|let|var|return|function)\b|=>|\)\s*;|\{[^}]*;[^}]*\}|;\s*$|; \w+=")          # scripts, styles, headers, OpenFOAM entries


def python(text):
    """(line, string) for every string that is no docstring. An f-string is read as one, with x for each value."""
    tree = ast.parse(text)
    skip, inside = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            skip.add(id(node.value))
        if isinstance(node, ast.JoinedStr):
            inside |= {id(v) for v in node.values}
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            yield node.lineno, "".join(v.value if isinstance(v, ast.Constant) else "x" for v in node.values)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip | inside:
            yield node.lineno, node.value


TOKEN = re.compile(r"""//[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`|(?<=[=(,:!&|?\[;{}])\s*/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n])+/[a-z]*""", re.S)


def script(text):
    for m in TOKEN.finditer(text):
        if m[0][0] in "'\"`":
            yield text.count("\n", 0, m.start()) + 1, re.sub(r"\$\{[^}]*\}", "x", m[0][1:-1]).replace("\\'", "'")


def page(text):
    body = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    for m in re.finditer(r">([^<>]+)<|(?:title|placeholder|aria-label)=\"([^\"]+)\"", body):
        yield body.count("\n", 0, m.start()) + 1, m[1] or m[2]


READ = {".py": python, ".js": script, ".html": page}


def check(path):
    out = []
    for n, s in READ[path.suffix](path.read_text(encoding="utf-8")):
        plain = re.sub(r"<[^>]*>", " ", re.sub(r"</?(?:sub|sup|b|i|span)\b[^>]*>", "", s))
        if len(re.findall(r"[A-Za-z]{2,}", plain)) < (1 if s.startswith("; ") else 3) or CODE_LIKE.search(plain):                       # a name, a unit, a style or code
            continue
        plain += " ".join(["", *re.findall(r"(?:title|placeholder)=\"([^\"]+)\"", s)])
        out += [(n, name, " ".join(plain.split())) for name, rule in RULES if rule.search(s if name.startswith("bold") else plain)]
    return out


def files():
    return [p for p in sorted(CODE.rglob("*")) if p.suffix in READ and not p.relative_to(CODE).as_posix().startswith(SKIP) and "__pycache__" not in p.parts]


def main(argv):
    bad = 0
    for p in map(Path, argv) if argv else files():
        for n, name, line in check(p.resolve()):
            bad += 1
            print(f"{p.resolve().relative_to(ROOT)}:{n}: {name}: {line[:200]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
