# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The app's own style, read from its source, for the wiki and its figures.

Colours, fonts and borders come from the `:root` block of bsep_sim/web/cae/css/cae.css, the eleven stages from state.js, their icons from chrome.js
and ui.js, and the logo from cae/img. Nothing is copied by hand, so a change in the app reaches the wiki at the next build. The app has no dark
theme. The dark version of each accent, chart and status colour is worked out here from the light one, and the dark greys are in docs/assets/wiki.css."""
import re
from pathlib import Path

CAE = Path(__file__).resolve().parents[2] / "bsep_sim" / "web" / "cae"
SOURCES = [CAE / "css" / "cae.css", CAE / "js" / "state.js", CAE / "js" / "chrome.js", CAE / "js" / "ui.js", CAE / "img" / "bsep-mark.svg"]
MARK = CAE / "img" / "bsep-mark.svg"
# share of white mixed into a colour for the dark theme
LIFT = {"a-": 48, "st-": 36, "s": 14, "crit": 24}


def _read(name):
    return (CAE / name).read_text(encoding="utf-8")


def _need(match, what):
    if not match:
        raise RuntimeError(f"docs/tools/app_style.py cannot find {what} in the app's source. Update the pattern that reads it.")
    return match


def root_block():
    return _need(re.search(r"^:root\{\n(.*?)^\}", _read("css/cae.css"), re.S | re.M), "the :root block")[1]


def tokens():
    """name -> value for every custom property the app defines on :root."""
    return dict(re.findall(r"--([\w-]+):([^;]+);", root_block()))


def stages():
    """The app's stages in order, as (id, number, name, icon name), then test mode, which has an accent but no number."""
    icons = _need(re.search(r"ico: (\{[^}]*\})\[g\.stage\]", _read("js/chrome.js")), "the stage icons")[1]
    icon = dict(re.findall(r"(\w+): '(\w+)'", icons))
    found = re.findall(r"\{ id: '(\w+)', n: (\d+), name: '([^']+)', accent: '--a-(\w+)'", _read("js/state.js"))
    _need(len(found) == 11 and all(i == a and i in icon for i, _, _, a in found), "eleven stages, each with an accent and an icon")
    return [(i, n, name, icon[i]) for i, n, name, _ in found] + [("test", "", "Test mode", "lock")]


def links():
    """stage id -> the stages that use its results."""
    block = _need(re.search(r"const DEPS = \{(.*?)\n  \};", _read("js/state.js"), re.S), "the stage links")[1]
    return {k: re.findall(r"'(\w+)'", v) for k, v in re.findall(r"(\w+): \[([^\]]*)\]", block)}


def icons():
    """name -> SVG path data of the app's 16 px line icons."""
    block = _need(re.search(r"const IC = \{(.*?)\n  \};", _read("js/ui.js"), re.S), "the icon set")[1]
    return dict(re.findall(r"(\w+): '([^']+)'", block))


def icon_svg(name):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true"><path style="fill:none" d="{icons()[name]}"/></svg>')


def marks():
    """name -> SVG of the app's status marks (pass, warn, fail, stale, idle, need, coming, off)."""
    block = _need(re.search(r"const GL = \{(.*?)\n  \};", _read("js/ui.js"), re.S), "the status marks")[1]
    return {k: f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 14" class="mk mk-{c}" aria-hidden="true">{inner}</svg>'
            for k, c, inner in re.findall(r"(\w+): G\('(\w+)', '(.*?)'\)", block)}


def _lift(name):
    return next((v for k, v in LIFT.items() if name.startswith(k) and (k != "s" or re.fullmatch(r"s\d", name))), None)


def css():
    """The style sheet that the build writes to assets/app-style.css."""
    t = tokens()
    dark = "".join(f"--{k}:color-mix(in oklab,{v},#fff {_lift(k)}%);" for k, v in t.items() if v.startswith("#") and _lift(k))
    used = {k: v for k, v in icons().items()}
    out = ["/* Written by docs/tools/app_style.py from the app's cae.css, state.js, chrome.js and ui.js. Change the app's files. */",
           ":root{\n" + root_block() + "}", f"[data-md-color-scheme=slate]{{{dark}--mod:var(--a-neutral)}}"]
    for i, _, _, ic in stages():
        img = f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16' fill='none' stroke='%23000' stroke-width='1.3' stroke-linecap='round' stroke-linejoin='round'><path d='{used[ic]}'/></svg>"
        out.append(f"[data-md-color-scheme] .st-{i},[data-md-color-scheme][data-stage={i}]{{--mod:var(--a-{i});--stage-icon:url(\"data:image/svg+xml,{img}\")}}")
    for cls, name in (("", "info"), (".warning", "warn"), (":is(.danger,.failure)", "fail")):
        svg = icon_svg("info") if name == "info" else re.sub(r' class="[^"]*"', "", marks()[name])
        svg = svg.replace("currentColor", "#000").replace('"', "'").replace("#", "%23")
        out.append(f"[data-md-color-scheme] :is(.admonition,details){cls}{{--note-icon:url(\"data:image/svg+xml,{svg}\")}}")
    return "\n".join(out) + "\n"
