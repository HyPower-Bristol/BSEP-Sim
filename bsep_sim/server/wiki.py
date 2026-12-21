# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The built mkdocs site, served read only at /wiki/ (docs/ui.md). Build it with `mkdocs build` in the project folder."""
from __future__ import annotations

import html
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DOCS = ROOT / "docs"
CONFIG = ROOT / "mkdocs.yml"
BUILD_COMMAND = "mkdocs build"


def _hidden(parts) -> bool:
    return any(p.startswith(".") or "\\" in p or "\0" in p for p in parts)


def resolve(path: str):
    """URL path under /wiki/ -> (file, was_a_directory). (None, False) for anything missing, hidden or outside the site folder."""
    parts = [p for p in path.split("/") if p]
    if _hidden(parts) or ".." in parts:
        return None, False
    root = SITE.resolve()
    p = (root / "/".join(parts)).resolve()
    if p != root and root not in p.parents:
        return None, False
    if p.is_dir():
        p = p / "index.html"
        return (p, True) if p.is_file() else (None, False)
    return (p, False) if p.is_file() else (None, False)


def newest_source():
    """(mtime, name) of the newest page, image or data file under docs/ or the mkdocs.yml, skipping macOS '._' files."""
    best = (0.0, "")
    for p in DOCS.rglob("*") if DOCS.is_dir() else ():
        if p.name.startswith("._") or not p.is_file():
            continue
        if "ui-concepts" in p.relative_to(DOCS).parts:      # design screenshots and review notes are not built into the site
            continue
        m = p.stat().st_mtime
        if m > best[0]:
            best = (m, str(p.relative_to(DOCS.parent)))
    if CONFIG.is_file() and CONFIG.stat().st_mtime > best[0]:
        best = (CONFIG.stat().st_mtime, CONFIG.name)
    return best


def _iso(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else None


def status() -> dict:
    index = SITE / "index.html"
    built = index.is_file()
    t_site = index.stat().st_mtime if built else 0.0
    t_doc, name = newest_source()
    return dict(built=built, stale=bool(built and t_doc > t_site + 1), built_at=_iso(t_site), newest_doc=_iso(t_doc), newest_doc_file=name,
                command=BUILD_COMMAND, folder=str(ROOT))


def message_page(title: str, lines: list[str], code: str | None = None) -> str:
    body = "".join(f"<p>{html.escape(x)}</p>" for x in lines)
    if code:
        body += f"<pre>{html.escape(code)}</pre>"
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="color-scheme" content="light dark">'
            f"<title>{html.escape(title)}</title><style>"
            "body{font:15px/1.5 -apple-system,BlinkMacSystemFont,'Segoe UI',system-ui,sans-serif;max-width:40rem;margin:12vh auto;padding:0 1.2rem;"
            "background:Canvas;color:CanvasText}pre{padding:.7rem 1rem;border:1px solid GrayText;border-radius:8px;overflow:auto}"
            f"</style></head><body><h1>{html.escape(title)}</h1>{body}</body></html>")


def not_built_page() -> str:
    return message_page("The wiki has not been built yet",
                        ["The wiki is the mkdocs site built from the docs folder. No built copy was found, so there is nothing to show.",
                         "Open a terminal in the project folder and run this (install the docs tools first with pip install -e \".[docs]\"), then reload this page."],
                        BUILD_COMMAND)


def missing_page(path: str) -> str:
    return message_page("No such wiki page",
                        [f"The wiki has no page at /wiki/{path}. The page may have been renamed, or the wiki may be older than the docs.",
                         "Go back to the wiki home page or search for the page name."]).replace("</body>", '<p><a href="/wiki/">Wiki home</a></p></body>')
