# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""mkdocs hooks for the wiki. How to use each one is in docs/reference/writing-pages.md.

1. Lists that directly follow a paragraph get the blank line Python-Markdown needs, so pages read the same on GitHub.
2. `facts:` in a page's front matter becomes the summary table under its title, with the ranks read from docs/status/features.csv.
3. `[@key]` becomes a citation of docs/references.bib, `<!-- references -->` the page's reference list and `<!-- bibliography -->` the full list.
4. The build warns, so `--strict` fails, when a theory page cites nothing, a key or a feature id is unknown, or an address that was
   published before (docs/tools/published.txt) or that the app links to no longer exists."""
import csv
import html
import logging
import re
import unicodedata
from pathlib import Path

log = logging.getLogger("mkdocs.hooks.wiki")
ROOT = Path(__file__).resolve().parent

_ITEM = re.compile(r"^(\s{0,3})([-*+]|\d+[.)])\s+\S")
_SKIP_PREV = re.compile(r"^(\s+|\||>|#|!!!|\?\?\?|<|\[.*\]:)")
_CITE = re.compile(r"\[@([\w-]+)\]")
_UNIT = re.compile(r"(?<=\d) (?=(?:%|K|N|s|m|mm|kg/s|kN|kW|bar|MPa|Hz|MW/m²|µm)(?![\w/²³]))")      # a number stays with its unit
_ACCENTS = {"'": "\u0301", "`": "\u0300", '"': "\u0308", "^": "\u0302", "~": "\u0303", "c": "\u0327", "v": "\u030c", "=": "\u0304", ".": "\u0307"}
_LETTERS = {r"\o": "ø", r"\O": "Ø", r"\ss": "ß", r"\ae": "æ", r"\aa": "å", r"\AA": "Å", r"\l": "ł", r"\i": "i"}

BIB, FEATURES, CITED = {}, {}, {}


# ---- bibliography ------------------------------------------------------------------------------------------------------------

def _plain(s):
    for k, v in _LETTERS.items():
        s = re.sub(re.escape(k) + r"(?![A-Za-z])", v, s)
    s = re.sub(r"\\([cv])\s*\{?(\w)\}?", lambda m: unicodedata.normalize("NFC", m[2] + _ACCENTS[m[1]]), s)
    s = re.sub(r"\\(['`\"^~=.])\s*\{?(\w)\}?", lambda m: unicodedata.normalize("NFC", m[2] + _ACCENTS[m[1]]), s)
    s = s.replace(r"\&", "&").replace(r"\%", "%").replace(r"\_", "_").replace("--", "–").replace("~", " ")
    return re.sub(r"\s+", " ", s.replace("{", "").replace("}", "")).strip()


def _read_bib(path):
    text, out = path.read_text(encoding="utf-8"), {}
    for m in re.finditer(r"^@\w+\{([^,\s]+),", text, re.M):
        end = text.find("\n}", m.end())
        fields, pos = {}, m.end()
        while f := re.compile(r"[\s,]*(\w+)\s*=\s*\{").match(text, pos, end):
            depth, i = 1, f.end()
            while depth:
                depth += {"{": 1, "}": -1}.get(text[i], 0)
                i += 1
            fields[f[1].lower()], pos = _plain(text[f.end():i - 1]), i
        names = [n.strip() for n in fields.get("author", "").split(" and ") if n.strip()]
        fields["surnames"] = [n.split(",")[0] if "," in n else n.split()[-1] for n in names]
        out[m[1]] = fields
    return out


def _label(e):
    s = e["surnames"] or [e.get("title", "?")]
    who = s[0] + " et al." if len(s) > 3 else ", ".join(s[:-1]) + " and " + s[-1] if len(s) > 1 else s[0]
    return f"{who} {e.get('year', '')}".strip()


def _reference(key, back=True):
    e = BIB[key]
    where = next((e[k] for k in ("journal", "booktitle", "series", "institution", "publisher", "school", "howpublished") if e.get(k)), "")
    if e.get("volume"):
        where += f" {e['volume']}" + (f"({e['number']})" if e.get("number") else "")
    elif e.get("number") and e["number"] not in where:
        first = where.split()[-1] if where else ""
        where += " " + (e["number"][len(first) + 1:] if first and e["number"].startswith((first + " ", first + "-")) else e["number"])
    if e.get("pages"):
        where += f", {e['pages']}"
    authors = e.get("author", "").replace(" and ", "; ")
    url = f"https://doi.org/{e['doi']}" if e.get("doi") else e.get("url", "")
    text = ". ".join(html.escape(x.rstrip(".")) for x in (authors, e.get("title", ""), where, e.get("year", "")) if x)
    if url:
        text += f'. <a href="{html.escape(url)}">{html.escape(e.get("doi") or url.split("//")[-1])}</a>'
    return f'<li id="ref-{key}">{text}</li>' if back else f"<li>{text}</li>"


# ---- page markdown -----------------------------------------------------------------------------------------------------------

def _outside_code(markdown, fn):
    """fn applied to the text outside fenced blocks and inline code."""
    parts = re.split(r"(^[ \t]*(?:```|~~~).*?^[ \t]*(?:```|~~~)[ \t]*$|`[^`\n]+`)", markdown, flags=re.S | re.M)
    return "".join(p if i % 2 else fn(p) for i, p in enumerate(parts))


def _blank_line_before_lists(markdown):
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


def _facts(facts, page):
    up = "../" * page.file.src_uri.count("/")
    rows = []
    for name, value in facts.items():
        if name == "features":
            lines = []
            for i in value:
                if i not in FEATURES:
                    log.warning("%s: feature %s is not in docs/status/features.csv", page.file.src_uri, i)
                    continue
                f = FEATURES[i]
                name = re.sub(r"([*_])", r"\\\1", html.escape(f["feature"]))
                lines.append(f'<span class="rank r{f["rank"]}">{f["rank"]} {f["rank_name"].replace("-", ", ")}</span> {i}, {name}')
            rows.append(("[Rank](" + up + "status/index.md)", "<br>".join(lines)))
        else:
            rows.append((name, " ".join(value) if isinstance(value, list) else str(value)))
    body = "\n".join(f"| {a} | {b} |" for a, b in ((a, b.replace("|", "\\|")) for a, b in rows))
    return f'\n<div class="facts" markdown>\n\n| | |\n|---|---|\n{body}\n\n</div>\n'


def on_config(config):
    docs = Path(config["docs_dir"])
    BIB.clear(), FEATURES.clear(), CITED.clear()
    BIB.update(_read_bib(docs / "references.bib"))
    with open(docs / "status" / "features.csv", encoding="utf-8", newline="") as f:
        FEATURES.update({r["id"]: r for r in csv.DictReader(f)})
    return config


def on_files(files, config):
    for f in files.documentation_pages():
        found = []
        _outside_code(f.content_string, lambda t: found.extend(_CITE.findall(t)) or t)
        CITED[f.src_uri] = list(dict.fromkeys(found))
    return files


def on_page_markdown(markdown, page, config, files):
    src = page.file.src_uri
    # search lists the guide and theory pages ahead of the records of what each source says
    page.meta.setdefault("search", {"boost": 0.2 if src.startswith(("sources/", "status/")) else 2 if src.startswith(("guide/", "models/")) else 1})
    keys = CITED.get(src, [])
    for k in keys:
        if k not in BIB:
            log.warning("%s: citation [@%s] is not in docs/references.bib", src, k)
    if "facts" in page.meta:
        if src.startswith("models/") and not keys:
            log.warning("%s: a theory page has to cite at least one source", src)
        if keys and "<!-- references -->" not in markdown:
            log.warning("%s: cites sources but has no <!-- references --> list", src)
        markdown = re.sub(r"^# .+$", lambda m: m[0] + "\n" + _facts(page.meta["facts"], page), markdown, count=1, flags=re.M)

    def swap(text):
        text = _UNIT.sub("\u00a0", text)
        text = _CITE.sub(lambda m: f'<a class="cite" href="#ref-{m[1]}">{html.escape(_label(BIB[m[1]]))}</a>' if m[1] in BIB else m[0], text)
        order = sorted((k for k in keys if k in BIB), key=lambda k: _label(BIB[k]).lower())
        text = text.replace("<!-- references -->", '<ul class="refs">' + "".join(map(_reference, order)) + "</ul>")
        if "<!-- bibliography -->" in text:
            every = sorted({k for ks in CITED.values() for k in ks if k in BIB}, key=lambda k: _label(BIB[k]).lower())
            text = text.replace("<!-- bibliography -->", '<ul class="refs">' + "".join(map(_reference, every)) + "</ul>")
        return text
    return _blank_line_before_lists(_outside_code(markdown, swap))


# ---- built site --------------------------------------------------------------------------------------------------------------

def _app_links():
    web = ROOT / "bsep_sim" / "web"
    out = set()
    for name in ("js/wikimap.js", "js/p_wiki.js", "js/p_design.js", "js/shell.js"):
        if (web / name).is_file():
            out |= set(re.findall(r"""['"]((?:models|verification|sources|status|guide|reference)/[\w/-]*/(?:#[\w-]+)?)['"]""", (web / name).read_text(encoding="utf-8")))
    return out


def on_post_build(config):
    site, ids = Path(config["site_dir"]), {}

    def missing(url, anchor):
        f = site / url / "index.html"
        if url not in ids:
            ids[url] = set(re.findall(r'\bid="([^"]+)"', f.read_text(encoding="utf-8"))) if f.is_file() else None
        return "page" if ids[url] is None else f"heading #{anchor}" if anchor and anchor not in ids[url] else None

    for link in sorted(_app_links()):
        url, _, anchor = link.partition("#")
        what = missing(url, anchor)
        if what:
            log.warning("the app links to %s and the wiki has no such %s", link, what)
    published = Path(config["docs_dir"]) / "tools" / "published.txt"
    for line in published.read_text(encoding="utf-8").splitlines():
        url, *anchors = line.split(" ")
        for a in anchors or [""]:
            what = missing(url.lstrip("/"), a)
            if what:
                log.warning("published address %s has lost its %s", url, what)
