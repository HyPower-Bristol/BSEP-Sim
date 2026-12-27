# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""mkdocs hooks for the wiki. How to use each one is in docs/reference/writing-pages.md.

1. Lists that directly follow a paragraph get the blank line Python-Markdown needs, so pages read the same on GitHub.
2. `facts:` in a page's front matter becomes the summary table under its title, with the ranks and their evidence read from
   docs/status/features.csv.
3. `[@key]` becomes a citation of docs/references.bib, `<!-- references -->` the page's reference list and `<!-- bibliography -->` the full list.
4. Colours, stage names, icons and the logo come from the app's own files through docs/tools/app_style.py. `stage: cooling` in the front
   matter gives a page that stage's accent, icon and the strip above its title. `:stage-cooling:`, `:mark-pass:` and `:icon-play:` place
   the app's symbols in text, and `:rank-H01:` the rank of a feature. `:app-channels:` names a place in the app, from docs/tools/app_places.csv.
5. `moved:` in the front matter keeps the addresses of headings that a rewrite removed. A list leads to the top of the page, and
   `moved: {new-heading: [old, old]}` to a heading.
6. An image with the class `diagram` is set into the page as SVG, so it follows the light and dark colours and its `page.md` links work.
   Pictures of the app get a link to the full-size file.
7. The build warns, so `--strict` fails, when a page under docs/models has no rank or no source, a key or a feature id is unknown, a link
   written as HTML goes nowhere, or an address that was
   published before (docs/tools/published.txt) or that the app links to no longer exists."""
import csv
import html
import logging
import re
import sys
import unicodedata
from pathlib import Path
from posixpath import dirname, join, normpath, relpath

from jinja2 import ChoiceLoader, DictLoader
from mkdocs.structure.files import File

ROOT = Path(__file__).resolve().parent
REPO = "https://github.com/HyPower-Bristol/BSEP-Sim"
sys.path.insert(0, str(ROOT / "docs" / "tools"))
import app_style  # noqa: E402

log = logging.getLogger("mkdocs.hooks.wiki")

_ITEM = re.compile(r"^(\s{0,3})([-*+]|\d+[.)])\s+\S")
_SKIP_PREV = re.compile(r"^(\s+|\||>|#|!!!|\?\?\?|<|\[.*\]:)")
_CITE = re.compile(r"\[@([\w-]+)\]")
_UNIT = re.compile(r"(?<=\d) (?=(?:%|K|N|s|m|mm|kg/s|kN|kW|bar|MPa|Hz|MW/m²|µm)(?![\w/²³]))")      # a number stays with its unit
_ACCENTS = {"'": "\u0301", "`": "\u0300", '"': "\u0308", "^": "\u0302", "~": "\u0303", "c": "\u0327", "v": "\u030c", "=": "\u0304", ".": "\u0307"}
_LETTERS = {r"\o": "ø", r"\O": "Ø", r"\ss": "ß", r"\ae": "æ", r"\aa": "å", r"\AA": "Å", r"\l": "ł", r"\i": "i"}

_SYMBOL = re.compile(r":(stage|mark|icon|rank|app)-(\w+):")

BIB, FEATURES, CITED, STAGES, PLACES = {}, {}, {}, {}, {}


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
            raw, pos = text[f.end():i - 1], i
            fields[f[1].lower()] = _plain(raw)
            if f[1].lower() == "author" and re.fullmatch(r"\{[^{}]*\}", raw.strip()):          # {{NASA}}: a body, in one piece
                fields["body"] = [_plain(raw)]
        names = [n.strip() for n in fields.get("author", "").split(" and ") if n.strip()]
        fields["surnames"] = fields.pop("body", None) or [n.split(",")[0] if "," in n else n.split()[-1] for n in names]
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


def _rank(f):
    return f'<span class="rank r{f["rank"]}">{f["rank"]} {f["rank_name"].replace("-", ", ")}</span>'


def _evidence(feature, up):
    """What a rank of 4 or 5 rests on, as links: the test, the entry of `bsep verify` or the section of the hand calculations."""
    out = []
    for e in filter(None, (x.strip() for x in feature["evidence"].split(";"))):
        kind, _, ref = e.partition(":")
        path, _, name = ref.partition("::" if kind == "test" else "#")
        if kind == "test":
            out.append(f"[`{name}`]({REPO}/blob/main/{path})")
        elif kind == "registry":
            out.append(f"[`bsep verify`: {ref}]({up}verification/registry.md)")
        elif kind == "handcalc":
            out.append(f"[hand calculations: {name}]({up}{path.removeprefix('docs/')}#{re.sub('[^a-z0-9]+', '-', name.lower()).strip('-')})")
    return ", ".join(out)


def _facts(facts, page):
    up = "../" * page.file.src_uri.count("/")
    rows = []
    for name, value in facts.items():
        if name == "features":
            lines, proof = [], []
            for i in value:
                if i not in FEATURES:
                    log.warning("%s: feature %s is not in docs/status/features.csv", page.file.src_uri, i)
                    continue
                f = FEATURES[i]
                name = re.sub(r"([*_])", r"\\\1", html.escape(f["feature"]))
                lines.append(f"{_rank(f)} {i}, {name}")
                if _evidence(f, up):
                    proof.append(f"{i}: {_evidence(f, up)}")
            rows.append(("[Rank](" + up + "status/index.md)", "<br>".join(lines)))
            if proof:
                rows.append(("Evidence", "<br>".join(proof)))
        else:
            rows.append((name, " ".join(value) if isinstance(value, list) else str(value)))
    body = "\n".join(f"| {a} | {b} |" for a, b in ((a, b.replace("|", "\\|")) for a, b in rows))
    return f'\n<div class="facts" markdown>\n\n| | |\n|---|---|\n{body}\n\n</div>\n'


def on_config(config):
    docs = Path(config["docs_dir"])
    BIB.clear(), FEATURES.clear(), CITED.clear(), STAGES.clear()
    STAGES.update({i: (n, name, icon) for i, n, name, icon in app_style.stages()})
    BIB.update(_read_bib(docs / "references.bib"))
    with open(docs / "tools" / "app_places.csv", encoding="utf-8", newline="") as f:
        PLACES.clear()
        PLACES.update({r["key"]: r["text"] for r in csv.DictReader(f)})
    with open(docs / "status" / "features.csv", encoding="utf-8", newline="") as f:
        FEATURES.update({r["id"]: r for r in csv.DictReader(f)})
    return config


def on_env(env, config, files):
    """The stage icons, where the theme looks for the icon of a navigation entry."""
    env.loader = ChoiceLoader([env.loader, DictLoader({f".icons/stage/{i}.svg": app_style.icon_svg(s[2]) for i, s in STAGES.items()})])
    return env


def on_files(files, config):
    files.append(File.generated(config, "assets/app-style.css", content=app_style.css()))
    files.append(File.generated(config, "assets/bsep-mark.svg", abs_src_path=str(app_style.MARK)))
    for f in files.documentation_pages():
        found = []
        _outside_code(f.content_string, lambda t: found.extend(_CITE.findall(t)) or t)
        CITED[f.src_uri] = list(dict.fromkeys(found))
    return files


def _symbols(text, src):
    marks, icons = app_style.marks(), app_style.icons()

    def one(m):
        kind, name = m[1], m[2]
        if kind == "rank":
            if name not in FEATURES:
                log.warning("%s: feature %s is not in docs/status/features.csv", src, name)
                return m[0]
            return _rank(FEATURES[name])
        if kind == "app":
            if name not in PLACES:
                log.warning("%s: %s is not in docs/tools/app_places.csv", src, name)
                return m[0]
            return ", ".join(f"**{w}**" for w in PLACES[name].split(", "))
        if name not in dict(stage=STAGES, mark=marks, icon=icons)[kind]:
            log.warning("%s: the app has no %s called %s", src, kind, name)
            return m[0]
        if kind == "stage":
            return f'<span class="st-ic st-{name}">{app_style.icon_svg(STAGES[name][2])}</span>'
        return marks[name] if kind == "mark" else f'<span class="st-ic">{app_style.icon_svg(name)}</span>'
    return _SYMBOL.sub(one, text)


def _strip(stage, src, config):
    """The bar above the title of a stage's page: icon, number and name as in the app, and the stage's pages in each section."""
    n, name, icon = STAGES[stage]
    pages = dict(config["extra"]["stages"][stage])
    guide = pages.get("guide")
    here = "guide" if src == guide else "theory" if src.startswith("models/") else "validation" if src.startswith(("verification/", "sources/")) else None
    label = f"{app_style.icon_svg(icon)}<b>{f'{n} {name}'.strip()}</b>"
    tag = f"[{label}]({_to(guide, src)})" if guide and here != "guide" else label
    tabs = "".join(f"[{t}]({_to(pages[k], src)}){{{'.on' if k == here else '.off'}}}" for k, t in (("guide", "User guide"), ("theory", "Theory"), ("validation", "Validation")) if k in pages)
    return f'<div class="chead" data-search-exclude markdown="span"><span class="tag" markdown="span">{tag}</span><span class="seg" markdown="span">{tabs}</span></div>\n\n'


def _to(target, src):
    page, _, anchor = target.partition("#")
    return relpath(page, dirname(src) or ".") + ("#" + anchor if anchor else "")


def on_page_markdown(markdown, page, config, files):
    src = page.file.src_uri
    stage = page.meta.get("stage")
    if stage and stage not in STAGES:
        log.warning("%s: the app has no stage called %s", src, stage)
        stage = page.meta["stage"] = None
    if stage and src == config["extra"]["stages"][stage].get("guide"):
        page.meta.setdefault("icon", f"stage/{stage}")
    # search lists the guide and theory pages ahead of the records of what each source says
    page.meta.setdefault("search", {"boost": 0.2 if src.startswith(("sources/", "status/")) else 2 if src.startswith(("guide/", "models/")) else 1})
    keys = CITED.get(src, [])
    for k in keys:
        if k not in BIB:
            log.warning("%s: citation [@%s] is not in docs/references.bib", src, k)
    summary = page.meta.get("facts")
    if src.startswith("models/") and not page.is_index:
        if not (summary or {}).get("features"):
            log.warning("%s: a model page has to name its rows of docs/status/features.csv under features", src)
        why = page.meta.get("no_source")
        if not keys and (not why or page.ancestors and page.ancestors[-1].title == "Theory"):
            log.warning("%s: a model page has to cite at least one source. A page that describes a tool can say why it has none under no_source", src)
        if keys and why:
            log.warning("%s: cites a source and has a no_source line", src)
        if why and summary:
            summary = page.meta["facts"] = {**summary, "Source": f"None. {why[:1].upper()}{why[1:]}"}
    if summary and keys and "<!-- references -->" not in markdown:
        log.warning("%s: cites sources but has no <!-- references --> list", src)
    if summary:
        markdown = re.sub(r"^# .+$", lambda m: m[0] + "\n" + _facts(summary, page), markdown, count=1, flags=re.M)

    if stage:
        markdown = re.sub(r"^# ", lambda m: _strip(stage, src, config) + m[0], markdown, count=1, flags=re.M)

    def swap(text):
        text = _symbols(text, src)
        text = _UNIT.sub("\u00a0", text)
        text = _CITE.sub(lambda m: f'<a class="cite" href="#ref-{m[1]}">{html.escape(_label(BIB[m[1]]))}</a>' if m[1] in BIB else m[0], text)
        order = sorted((k for k in keys if k in BIB), key=lambda k: _label(BIB[k]).lower())
        text = text.replace("<!-- references -->", '<ul class="refs">' + "".join(map(_reference, order)) + "</ul>")
        if "<!-- bibliography -->" in text:
            every = sorted({k for ks in CITED.values() for k in ks if k in BIB}, key=lambda k: _label(BIB[k]).lower())
            text = text.replace("<!-- bibliography -->", '<ul class="refs">' + "".join(map(_reference, every)) + "</ul>")
        return text
    return _blank_line_before_lists(_outside_code(markdown, swap))


def _breaks(cell):
    """Places where a long name in a table cell may be broken, after _ / : , or =. A name of 14 to 24 letters is broken on a narrow
    screen only. Copied text is not changed."""
    cell = [re.sub(r"<code>[^<]*</code>", lambda c: c[0].replace("\\|", "|"), cell[0])]              # the bar is escaped in the source, for GitHub
    out = re.sub(r'(<span class="arithmatex">.*?</span>|<[^>]*>|&#?\w+;)|[^\s<&]{14,}',
                 lambda w: w[0] if w[1] else re.sub(r"(?<=[_/:,=])(?=[^_/:,=])|(?<=\w\.)(?=[a-z]{4})", "<wbr>" if len(w[0]) > 24 else '<wbr class="narrow">', w[0]), cell[0], flags=re.S)
    return re.sub(r"<code>(?=[^<]* )(?=[^<]{45})", '<code class="long">', out)


def on_page_content(content, page, config, files):
    src = page.file.src_uri
    moved = page.meta.get("moved") or {}
    for new, old in (moved if isinstance(moved, dict) else {"": moved}).items():
        tags = "".join(f'<a id="{i}"></a>' for i in old)
        at = re.search(rf'<h\d id="{re.escape(new)}"', content) if new else None
        if new and not at:
            log.warning("%s: `moved` names the heading #%s, which is not on the page", src, new)
        content = content[:at.start()] + tags + content[at.start():] if at else tags + content

    def raw_link(m):
        """A link written as HTML is left alone by mkdocs, so its page.md is turned into the address of the page here."""
        target = files.get_file_from_path(normpath(join(dirname(src), m[1])))
        if target is None:
            log.warning("%s: a link goes to %s, which does not exist", src, m[1])
            return m[0]
        return f'href="{target.url_relative_to(page.file)}{m[2] or ""}"'

    content = re.sub(r'href="([\w./-]+\.md)(#[\w-]+)?"', raw_link, content)

    def diagram(m):
        tag = m[0]
        name = re.search(r'src="([^"]+)"', tag)[1]
        f = files.get_file_from_path(normpath(join(dirname(src), re.sub(r"^(\.\./)", "", name) if page.file.use_directory_urls and page.file.name != "index" else name)))
        if f is None:
            log.warning("%s: diagram %s was not found", src, name)
            return tag
        svg = re.sub(r"<\?xml.*?\?>|<!DOCTYPE.*?>|<!--.*?-->|<metadata>.*?</metadata>", "", Path(f.abs_src_path).read_text(encoding="utf-8"), flags=re.S).strip()

        def link(h):
            target = files.get_file_from_path(h[1])
            if target is None:
                log.warning("%s: a link in %s goes to %s, which does not exist", src, name, h[1])
                return h[0]
            return f'href="{target.url_relative_to(page.file)}{h[2]}"'
        svg = re.sub(r'(?:xlink:)?href="([\w/-]+\.md)(#[\w-]+)?"', lambda h: link([h[0], h[1], h[2] or ""]), svg)
        alt = re.search(r'alt="([^"]*)"', tag)[1]
        return f'<span class="dia" role="img" aria-label="{alt}" tabindex="0">{svg}</span>' if "<a " not in svg else f'<span class="dia">{svg}</span>'

    content = re.sub(r"<td.*?</td>", _breaks, content, flags=re.S)
    content = re.sub(r'<img [^>]*class="diagram"[^>]*>', diagram, content)
    return re.sub(r'(?<!">)(<img [^>]*src="([^"]*/?img/app/[^"]+)"[^>]*>)', r'<a class="full" href="\2" title="Open full size">\1</a>', content)


def on_post_page(output, page, config):
    stage = page.meta.get("stage")
    return output.replace("<body ", f'<body data-stage="{stage}" ', 1) if stage else output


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
