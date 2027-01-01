# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pages of the model-tree branches (issue #9): every branch has one, and what it names exists. tests/ui opens each in a browser and checks
its input rows."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "bsep_sim" / "web"
JS = WEB / "cae" / "js"
SRC = {p.name: p.read_text(encoding="utf-8") for p in JS.glob("*.js")}


@pytest.fixture(scope="module")
def data():
    if not shutil.which("node"):
        pytest.skip("node not installed")
    src = SRC["branch.js"]
    view = src[src.index("  const V = "):src.index("  const css = ")]
    js = (f"const ST = require({json.dumps(str(JS / 'state.js'))}), C = {{}};" + view
          + "console.log(JSON.stringify({view: VIEW, tree: ST.TREE}))")
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_every_branch_has_a_page(data):
    ids = {k["id"] for g in data["tree"] for b in g["kids"] for k in [b, *b.get("kids", [])]}
    more = set(re.findall(r"\{ id: '(\d+\.\d+)', label:", "\n".join(SRC.values())))      # added by the page files
    assert not {m for m in more if m.split(".")[0] in ("6", "7", "8", "10", "11")}      # state.js holds every branch of these stages
    ids |= more
    assert ids == {v for v in data["view"] if not v.endswith("/*")}      # 1.4/* is the page of every line under 1.4, 9.6/* of every CAD part


def test_no_two_results_pages_share_an_address():
    ids = re.findall(r"(?:\{ id: |\[)'(R\.\w+)', (?:label: )?'", "\n".join(t for n, t in SRC.items() if n != "state.js"))      # results.js empties the list of state.js
    assert len(ids) > 15 and len(ids) == len(set(ids)), [i for i in set(ids) if ids.count(i) > 1]


def test_pages_name_cards_and_wiki_pages_that_exist(data):
    everything = "\n".join(SRC.values())
    wiki = set(re.findall(r"^  '([^']+)': \[", (WEB / "js" / "wikimap.js").read_text(encoding="utf-8"), re.M))
    for node, v in data["view"].items():
        assert v["wiki"] and all(w in wiki for w, _ in v["wiki"]), node
        for sec in v["secs"]:
            assert f"'{sec}'" in everything.replace(SRC["branch.js"], "") or f'"{sec}"' in everything, (node, sec)


def test_results_pages_show_the_field_of_their_stage():
    """Every Results page showed the Mach contour (issue #40). The viewport follows the stage of the page: wall temperature for the wall pages,
    Mach for the gas pages, von Mises for Structure."""
    shows = dict(re.findall(r"'(r:\w+)': '(\w+)'", re.search(r"const SHOWS = \{(.*?)\}", SRC["results.js"])[1]))
    assert shows["r:charts"] == shows["r:heat"] == shows["r:wall3d"] == shows["r:station"] == "cooling" and shows["r:cfd"] == "nozzle"
    first = dict(re.findall(r"^    (\w+): \[\['(\w+)'", SRC["view.js"], re.M))
    assert (first["cooling"], first["structure"], first["nozzle"], first["feed"]) == ("wall_t", "mises", "mach", "press")
    assert "if (n.stage &&" in SRC["studies.js"] and "A.stage = n.stage" in SRC["studies.js"]



def test_a_branch_page_opens_at_the_top():
    """A branch page holds only its own cards. Scrolling to the card pushed the menus out of the window."""
    assert "C.branchShown = () => !!css.textContent" in SRC["branch.js"]
    goto = SRC["main.js"][SRC["main.js"].index("C.gotoStage = "):]
    assert "if (sec && !(C.branchShown && C.branchShown())) setTimeout" in goto[:goto.index("\n  };")]


def test_feed_branches_say_what_they_need():
    """The feed branches were blank on their own while the design had no feed system. Each says what it will hold, and no two say the same."""
    feed = SRC["st_feed.js"]
    holds = dict(re.findall(r"'(sec-\w+)': (\[.*?\])(?=[,\n])", feed[feed.index("const HOLDS = {"):feed.index("C.needFeed = ")]))
    draw = feed[feed.index("H0 = {"):feed.index("if (!fs) {")]
    cards = re.findall(r"'(sec-\w+)':", draw)
    assert {"sec-lines", "sec-linefuel", "sec-lineox", "sec-gas", "sec-burn", "sec-start", "sec-runstart", "sec-runstop", "sec-trap"} == set(cards)
    assert set(cards) | {"sec-sequence", "sec-feedcal", "sec-igstart"} == set(holds) and len({v for k, v in holds.items() if not k.startswith("sec-line")}) == 9
    assert "for (const id in H0) q('#' + H0[id]).innerHTML = C.needFeed(id)" in feed
    assert "#fsAdd, [data-fsadd]" in feed
    for name in ("st_feedcal.js", "st_sequence.js", "st_igniter.js"):      # the button only where there is no system to overwrite
        assert re.search(r"if \(!fs\) (return off\(|\{ \w\.innerHTML = )C\.needFeed\(", SRC[name]), name


def test_numbers_come_from_the_place_and_addresses_keep_working():
    """The number of a branch is its place in the list. The address holds its name, and an address with an old number opens the branch it was made for."""
    js = (f"const S = require({json.dumps(str(JS / 'state.js'))}); S.DYN['1.4'] = () => [{{id: '1.4/of', label: 'O/F'}}];"
          "const ids = S.TREE.flatMap(g => g.kids.flatMap(k => [k].concat(S.partsOf(k))).map(k => k.id));"
          "console.log(JSON.stringify({num: S.num('4.3'), sub: [S.num('1.1/pairs'), S.slug('1.1/pairs'), S.num('1.4/of')], back: ids.every(i => S.bySlug(S.slug(i)) === i && S.bySlug(i) === i),"
          "one: new Set(ids.map(S.slug)).size === ids.length, gone: S.bySlug('combustion-sweeps/deleted'), stage: S.bySlug('cooling'), moved: ['4.13', '4.3/w', 'cooling-channels/widths', 'cooling-optimise-the-channels'].map(S.bySlug), none: S.find('99.9')}))")
    d = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert d["num"] == "4.2" and d["sub"] == ["1.1.3", "combustion-propellants/compare-pairs", "1.4.1"] and d["back"] and d["one"]
    assert d["gone"] == "1.4" and d["stage"] == "cooling" and d["none"] is None
    assert d["moved"] == ["4.3"] * 4      # the pages that the channel page took in


def test_pressure_picture_runs_over_the_jacket_alone():
    """The scale held the chamber pressure too, so that a fall of 7 bar in the jacket showed as one colour. It ends on the numbers of the station table."""
    js = SRC["view.js"]
    fn = re.search(r"C\.pressRange = .*", js)[0]
    out = subprocess.run(["node", "-e", f"const C = {{}}; {fn} console.log(JSON.stringify([C.pressRange([48.003, 51.2, 55.371]), C.pressRange([34.809, 35.0]), C.pressRange([20, 20])]))"], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == [[48.003, 55.371], [34.809, 35.0], [19.99, 20.01]]
    assert "m.ranges.press = L ? C.pressRange(L.p_bar)" in js and "C.pressRange(Array.from(L.p_bar))" in SRC["view3d.js"]
    assert "return reg === 'coolant' ? near(m.L.x, m.L.p_bar) : null; }" in js      # the injector plate has no place on this scale: its pressures are written out


def test_feed_branches_stand_in_working_order(data):
    feed = next(g for g in data["tree"] if g["stage"] == "feed")["kids"]
    assert [k["id"] for k in feed] == ["7.1", "7.2", "7.3", "7.4", "7.8", "7.5", "7.6", "7.9", "7.7", "7.10"]
    assert [[x["id"].split("/")[1] for x in k["kids"]] for k in feed[:3]] == [["fuel", "ox", "loss"], ["fuel", "ox"], ["fuel", "ox"]]
    acts = "\n".join(SRC.values())
    for g in data["tree"]:
        if g["stage"] in ("injector", "feed", "igniter", "vehicle", "extension"):
            for k in g["kids"]:
                assert f"C.branch('{k['id']}', {{ act: " in acts, k["id"]      # one main action on every branch


def test_a_pressure_part_is_not_flagged_beside_the_fuel_delivery():
    """The proof factor and the fuel delivery share the key pf. The warning of the pressure parts stood under the fuel delivery."""
    out = subprocess.run(["node", "-e", f"const F = require({json.dumps(str(JS / 'flags.js'))}); console.log(F.place('Pressure parts NOT CHECKED: x').stage)"], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert out.strip() == "structure" and "(!p.stage || tr.closest('table').dataset.inp === p.stage)" in SRC["flags.js"]


def test_results_stand_beside_the_inputs(data):
    """The results of a branch are moved under its inputs, so what reads the cards of a page must look there too (branch.js, C.place)."""
    index = (WEB / "cae" / "index.html").read_text(encoding="utf-8")
    assert index.index("css/pages.css") > index.index("css/cad.css")
    assert data["view"]["4.3"]["own"] and not any(k.startswith("4.3/") or k == "4.13" for k in data["view"])      # one page for the channels, with its inputs on it
    click = (WEB.parents[1] / "tests" / "ui" / "clickthrough.js").read_text(encoding="utf-8")
    assert "#body [id^=" not in click and "'#body .skelw" not in click
