# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""List wording that docs/reference/writing-pages.md rules out. Exit 1 if there is any.

    python docs/tools/wording.py [PAGE ...]"""
import re
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1]
SKIP = ("status/", "plan/", "research/", "ui-concepts/", "tools/", "reference/commands.md", "reference/design-file.md", "verification/hand-calcs.md",
        "references-audit.md")
RULES = (
    ("long dash", re.compile("\u2014")),
    ("semicolon", re.compile(r";(?=\s|$)")),
    ("bold in place of a heading", re.compile(r"^\s*(?:[-*]\s+|\d+\.\s+)?\*\*[^*]+(?::\*\*|\*\*:)")),
    ("X, not Y", re.compile(r"\w, not (?:a|an|the|by|from|in|on|to|as)\b", re.IGNORECASE)),
)
WORDS = 45


def prose(text):
    """(line number, line) without front matter, code, maths, comments and table rules."""
    fence, maths = False, False
    head = re.match(r"---\n.*?\n---\n", text, re.DOTALL)
    start = head[0].count("\n") if head else 0
    for n, line in enumerate(text.split("\n")[start:], start + 1):
        if re.match(r"\s*(```|~~~)", line):
            fence = not fence
            continue
        if line.strip() in ("\\[", "\\]"):
            maths = line.strip() == "\\["
            continue
        if fence or maths:
            continue
        yield n, re.sub(r"`[^`]*`|\\\(.*?\\\)|\\\[.*?\\\]|<[^>]*>|&\w+;|\]\([^)]*\)|https?://\S+", " x ", line)


def check(path):
    out = []
    if (DOCS / "sources") in path.resolve().parents:                    # notes on what each source says, with quotations: long dashes only
        return [(n, "long dash", line.strip()) for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1) if "\u2014" in line]
    for n, line in prose(path.read_text(encoding="utf-8")):
        out += [(n, name, line.strip()) for name, rule in RULES if rule.search(line)]
        if not line.lstrip().startswith("|"):
            out += [(n, f"{len(s.split())} words", s.strip()) for s in re.split(r"(?<=[.:!?])\s", line) if len(s.split()) > WORDS]
    return out


def pages():
    return [p for p in sorted(DOCS.rglob("*.md")) if not p.relative_to(DOCS).as_posix().startswith(SKIP)]


def main(argv):
    bad = 0
    for p in map(Path, argv) if argv else pages():
        for n, name, line in check(p.resolve()):
            bad += 1
            print(f"{p.resolve().relative_to(DOCS.parent)}:{n}: {name}: {line[:140]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
