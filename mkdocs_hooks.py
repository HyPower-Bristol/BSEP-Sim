# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""mkdocs hook: Python-Markdown only starts a list after a blank line, GitHub and Obsidian do not need one.
Insert the blank line before a list that directly follows a paragraph line, so the pages read the same everywhere."""
import re

_ITEM = re.compile(r"^(\s{0,3})([-*+]|\d+[.)])\s+\S")
_SKIP_PREV = re.compile(r"^(\s+|\||>|#|!!!|\?\?\?|<|\[.*\]:)")


def on_page_markdown(markdown, **kwargs):
    out, fence, prev = [], False, ""
    for line in markdown.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        elif not fence and _ITEM.match(line) and prev.strip() and not _ITEM.match(prev) and not _SKIP_PREV.match(prev) \
                and not prev.startswith(("---", "===")):
            out.append("")
        out.append(line)
        prev = line
    return "\n".join(out)
