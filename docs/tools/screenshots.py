# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Retake every app screenshot in the wiki, from the demo engine only.

    python docs/tools/screenshots.py                 # start a server, take all shots into docs/img/app/
    python docs/tools/screenshots.py design test     # only these groups (home, window, design, igniter, vehicle, extension, studies, changed, walkthrough, own_engine, branches, results, test, plan)
    python docs/tools/screenshots.py --url http://127.0.0.1:8765   # use a server that is already running

A picture of the whole window gives an overview. Everything else is cropped to the cards that the text is about and taken at twice the size,
so it can be read in the width of a page. Run it from the repository root after the app changes, then look at every image before committing it. The test group freezes the demo
engine, which leaves a copy in data/uploads/frozen/. Also prints the numbers that the walkthrough quotes, to compare with its text."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from browser import Browser, free_port

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "img" / "app"
SETTLED = "typeof engine!=='undefined' && engine.s.t2 && !engine.stale1() && !engine.stale2() && !Object.values(CAE.A.tk).some(t=>t.busy)"
DELIVERED = "CAE.deliveredIsp().v!==null"
HEAD = """(()=>{const p=engine.s.t1.perf,s=engine.s.t2.summary,d=CAE.deliveredIsp();return {of:engine.cfg.operating.of,isp_delivered:d.v,isp_1d:p.isp_sl,
mdot_fuel:p.mdot_fuel,T_wg_max:s.T_wg_max,q_max:s.q_max,T_cool_out:s.c0_IPA_T_out,dp_jacket:s.c0_IPA_dp,p_margin:s.fuel_p_margin}})()"""


def open_demo(b, url):
    b.size(1440, 900)
    b.goto(url + "/cae/")
    b.wait("!document.querySelector('#splash') || document.querySelector('#splash').offsetParent===null")
    b.wait(SETTLED)
    name = b.js("engine.cfg.name")
    if name != "demo_3kN_40bar":
        raise SystemExit(f"the app opened {name}; screenshots are taken from the demo engine only")


def stage(b, name, section=None):
    """Open a stage, with one of its cards at the top of the window when a section is given."""
    b.js(f"CAE.gotoStage({json.dumps(name)})")
    time.sleep(0.5)
    b.wait(SETTLED)
    for _ in range(2 if section else 0):      # banners that arrive late move the page, so scroll again
        b.js(f"CAE.scrollToEl(document.querySelector({json.dumps('#' + section)}))")
        time.sleep(1)
    time.sleep(1)


WINDOWS = {                                                                    # picture of the whole window: the stage or the branch it shows, and what says that its main button has run
    "combustion": ("combustion", None), "nozzle": ("2.2/bell", "/Use/.test(document.querySelector('#sec-bell').innerText)"), "material": ("material", None), "cooling": ("cooling", None),
    "structure": ("5.6", None), "injector": ("injector", None), "make": ("9.1/over", "/this design/.test(document.querySelector('#sec-helix').innerText)"),
}
CARDS = {                                                                      # picture: (stage or branch, cards, height to cut at, what says that its main button has run)
    "combustion-sweep": ("1.4", "#sec-sweeps", None, None),
    "nozzle-inputs": ("nozzle", "#sec-inputs", None, None), "nozzle-charts": ("2.1", "#sec-wallp,#sec-mach", None, None), "nozzle-sweep": ("2.1", "#sec-exp", None, None),
    "nozzle-losses": ("2.3", "#sec-losses", None, None), "nozzle-bell": ("2.2/bell", "#sec-bell", None, "/Use/.test(document.querySelector('#sec-bell').innerText)"),
    "cooling-charts": ("cooling", "#sec-wall,#sec-flux,#sec-press", None, None),
    "structure-checks": ("structure", "#brparts", None, None), "structure-margins": ("5.5", "#sec-margins", None, None), "structure-stress": ("5.2/hot", "#sec-stress", None, None),
    "structure-fe": ("5.3/cell", "#sec-fe", None, None), "structure-bree": ("5.2/bree", "#sec-bree", None, None), "structure-survival": ("5.5/proof", "#sec-checks", None, None),
    "injector-elements": ("6.2", "#sec-spray", 690, None), "injector-sheets": ("6.6", "#sec-sheets", None, None), "injector-face": ("6.7", "#sec-face", None, None),
    "injector-hf": ("6.3/hf", "#sec-hf", None, None), "injector-chug": ("6.3/chug", "#sec-stab", None, None), "injector-cold": ("6.10/water", "#sec-cold", None, "!!document.querySelector('#ch-cold svg')"),
    "feed-budget": ("7.1", "#sec-budget", None, None),
    "make-overhang": ("9.1/over", "#sec-helix", None, "/this design/.test(document.querySelector('#sec-helix').innerText)"), "make-print": ("9.1/walls", "#sec-walls", None, None),
    "make-sections": ("9.2/section", "#sec-sections", None, None), "make-mass": ("9.4", "#sec-mass", None, None),
    "make-limits": ("9.1", "#sec-print", None, "/Every limit is met/.test(document.querySelector('#sec-print').innerText)"),      # last, because it sets the missing print limits
}


def checked(b):
    """The survival checks finish after the rest of the Structure stage."""
    b.wait("!(CAE.A.tk['st-surv']&&CAE.A.tk['st-surv'].busy)")


def show(b, node):
    """Open a stage by its name, or a branch by its id in the tree."""
    if not node[0].isdigit():
        stage(b, node)
        checked(b)
        return
    b.js(f"CAE.selectNode({json.dumps(node)})")
    time.sleep(1.5)
    b.wait(SETTLED)
    checked(b)


def run_page(b, done):
    """Press the main button of a branch page, unless its result is there already, and wait for the result."""
    if not b.js(f"!!({done})"):
        b.js("document.querySelector('#bract').click()")
        b.wait(done, 240)
    b.wait(SETTLED)
    time.sleep(2)


def cards(b, only=None):
    """The cropped pictures. The window is made tall enough to hold every card at once."""
    b.size(1440, 3000, 2)
    for name, (node, sel, height, done) in CARDS.items():
        if only is None or name in only:
            show(b, node)
            if done:
                run_page(b, done)
            time.sleep(1)
            b.shot(OUT / f"{name}.webp", sel, height=height)
    b.size(1440, 900)


def card(b, inner):
    """Marks the card that holds an element and returns a selector for it."""
    b.js(f"document.querySelector({json.dumps(inner)}).closest('.xyt,.panelbox').dataset.shot='1'")
    return "[data-shot]"


def home(b, url):
    """The window on the home page: the wall temperature on the engine in 3-D."""
    open_demo(b, url)
    b.size(1240, 775, 2)
    stage(b, "cooling")
    b.js("[...document.querySelectorAll('button')].find(e=>e.offsetParent&&e.textContent.trim()==='3-D').click()")
    time.sleep(4)
    b.shot(OUT / "home.webp")


def design(b, url):
    open_demo(b, url)
    b.wait(DELIVERED)
    print("demo engine", json.dumps(b.js(HEAD)))
    for name, (node, done) in WINDOWS.items():
        b.size(1440, 900, 1.5)
        show(b, node)
        if done:
            run_page(b, done)
        time.sleep(1 if node[0].isalpha() else 4)      # the 3-D picture needs a moment
        b.shot(OUT / f"{name}.webp")
    cards(b)


BADGES = {1: "#menubar", 2: "#tb1", 3: "#ctx", 4: "#tree", 5: "#toolbox", 6: "#page svg", 7: "#inspector", 8: "#page [id^=sec-]:not(#sec-inputs)", 9: "#prompt"}


def window(b, url):
    """The window with its parts numbered, for the page about the app."""
    open_demo(b, url)
    b.size(1440, 900, 1.5)
    stage(b, "nozzle")
    print(b.js("""(m=>Object.entries(m).map(([n,s])=>{const e=[...document.querySelectorAll(s)].find(x=>x.getBoundingClientRect().height>12&&x.getBoundingClientRect().width>12);
        if(!e)return n+' missing';const r=e.getBoundingClientRect(),d=document.createElement('div');d.textContent=n;const thin=r.height<60;
        d.style.cssText='position:fixed;z-index:99999;width:24px;height:24px;border-radius:12px;background:#c8102e;color:#fff;font:600 14px/24px Arial;text-align:center;box-shadow:0 0 0 2px #fff;'
        +'left:'+(n==5?r.left+r.width/2-12:thin?r.left+r.width*0.74:r.right-34)+'px;top:'+(thin?r.top+r.height/2-12:n==5||n==4?r.top+r.height*0.75:r.top+8)+'px';document.body.appendChild(d);return n+' ok'}))(%s)""" % json.dumps(BADGES)))
    b.shot(OUT / "window.webp")


def entry(b, tab, name):
    """Open an entry of the Studies or Results tab, in a window tall enough for all its cards."""
    b.js(f"CAE.setTab({json.dumps(tab)})")
    time.sleep(0.5)
    b.js(f"[...document.querySelectorAll('#tree *')].find(e=>!e.children.length&&e.textContent.trim().startsWith({json.dumps(name)})).click()")
    time.sleep(2)
    b.wait(SETTLED, 300)
    time.sleep(1.5)


def demo_feed(b):
    """Put the made-up feed system into the demo engine."""
    show(b, "7.3")
    run_page(b, "!document.querySelector('#sec-lines .startbox')")


def feed(b, url):
    """The feed system cards with the made-up system of the demo engine."""
    open_demo(b, url)
    b.size(1440, 5200, 2)
    demo_feed(b)
    show(b, "7.3/fuel")
    b.shot(OUT / "feed-lines.webp", "#sec-linefuel")
    show(b, "7.6/start")
    run_page(b, "!!document.querySelector('#ch-fstpstart svg')&&!document.querySelector('#fsTrChstart').hidden")
    b.shot(OUT / "feed-start.webp", "#sec-runstart", height=452)
    b.size(1440, 900)


def titled(b, *titles):
    """Marks the cards with these titles and returns a selector for them."""
    b.js("""(ts=>{document.querySelectorAll('[data-shot]').forEach(e=>delete e.dataset.shot);
        for(const e of document.querySelectorAll('#page .xyt,#page .panelbox'))if(e.offsetParent&&ts.some(t=>e.innerText.trim().startsWith(t)))e.dataset.shot=1})(%s)""" % json.dumps(titles))
    return "[data-shot]"


def walkthrough(b, url):
    """The design walkthrough: the shutdown case on the Structure stage, and the start and stop rows of the full report."""
    open_demo(b, url)
    b.size(1440, 3000, 2)
    stage(b, "structure")
    b.js("CAE.cases.pick('Shutdown')")
    b.wait("/Bulk boiling from/.test((document.querySelector('#sec-case')||{}).innerText)", 240)
    time.sleep(1)
    b.shot(OUT / "structure-shutdown.webp", "#sec-case")
    report = ROOT / "runs" / "demo_3kN_40bar_report" / "report.html"
    if not report.is_file():
        print("no report found, run: bsep report configs/demo_3kN_40bar.yaml")
        return
    b.size(1100, 1600, 2)
    b.goto(report.as_uri())
    b.js("""[...document.querySelectorAll('table')][0].querySelectorAll('tr').forEach(r=>{
        if(/^(Fuel feed|Oxidiser feed|Transient|Start-up)/.test(r.innerText.trim()))r.dataset.shot=1})""")
    b.shot(OUT / "report-shutdown.webp", "[data-shot]")


def studies(b, url):
    """The Studies and Results tabs: the charts and the study board."""
    open_demo(b, url)
    b.size(1440, 4600, 2)
    entry(b, "results", "Charts")
    b.shot(OUT / "charts.webp", titled(b, "Cause and effect"))
    entry(b, "studies", "Study board")
    b.shot(OUT / "study-board.webp", titled(b, "Templates", "Board", "Method", "Goals", "Limits"))


def vehicle(b, url):
    """The example vehicle, flown with the engine of the design."""
    open_demo(b, url)
    stage(b, "vehicle")
    press = "[...document.querySelectorAll('#page button')].find(e=>e.offsetParent&&e.textContent.includes(%s)).click()"
    b.js(press % "'Switch the vehicle on'")
    time.sleep(1.5)
    b.js("""(()=>{const s=[...document.querySelectorAll('#page select')].find(x=>/Design point held/.test(x.textContent));s.value='steady';
            s.dispatchEvent(new Event('change',{bubbles:true}))})()""")
    time.sleep(1)
    b.js(press % "'Fly'")
    b.wait("/Apogee/.test(document.querySelector('#vehOut').innerText)")
    time.sleep(1)
    print(b.js("document.querySelector('#vehOut').innerText"))
    b.size(1440, 900, 1.5)
    time.sleep(1.5)
    b.shot(OUT / "vehicle.webp")
    b.size(1440, 3000, 2)
    time.sleep(1.5)
    b.shot(OUT / "vehicle-flight.webp", "#sec-veh,#sec-flight")
    b.js(press % "'Switch the vehicle off'")


def igniter(b, url):
    """The Igniter stage with the made-up torch of the demo engine."""
    open_demo(b, url)
    stage(b, "igniter")
    b.js("document.querySelector('#igAdd').click()")
    b.wait(SETTLED + " && /Throat/.test(document.querySelector('#igOut').innerText)")
    b.size(1440, 3000, 2)
    b.wait("!/unvalidated/.test(document.querySelector('#igOut').textContent)")          # the app turns the word into a badge a moment later
    time.sleep(1.5)
    b.shot(OUT / "igniter.webp", "#sec-ign,#sec-igeng")


def extension(b, url):
    """The Nozzle extension stage with a cone of bare C-103 to an area ratio of 12."""
    open_demo(b, url)
    stage(b, "extension")
    b.js("document.querySelector('#exOn').click()")
    time.sleep(1.5)
    for key, value in (("material", "C103"), ("val", "12"), ("ring", "yes")):
        b.js(f"""(()=>{{const e=document.querySelector('[data-ex={key}]');e.value='{value}';e.dispatchEvent(new Event('input',{{bubbles:true}}));
                e.dispatchEvent(new Event('change',{{bubbles:true}}))}})()""")
        time.sleep(0.7)
    b.js("document.querySelector('#exRun').click()")
    time.sleep(1)
    b.wait(SETTLED, 120)
    b.size(1440, 3000, 2)
    time.sleep(2)
    print(b.js("document.querySelector('#page').innerText.slice(-3000)"))
    b.shot(OUT / "extension.webp", "#sec-extdef,#sec-extperf,#sec-exttemp,#sec-extchecks")


def changed(b, url):
    """The walkthrough's one change, O/F 1.2 to 1.4."""
    open_demo(b, url)
    stage(b, "combustion")
    b.js("""(()=>{const e=document.querySelector('#inspector tr[data-r=of] input');e.focus();e.value='1.4';
            e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));e.blur()})()""")
    b.wait("engine.cfg.operating.of===1.4")
    b.wait(SETTLED)
    b.wait(DELIVERED)
    print("O/F 1.4", json.dumps(b.js(HEAD)))
    b.size(1440, 3000, 2)
    stage(b, "cooling")
    b.shot(OUT / "cooling-of14.webp", "#sec-wall")


def own_engine(b, url):
    """The page about a new engine: the window that refuses the first mixture ratio, the wall after step 3, and the Wall stress page before other strength data are taken."""
    open_demo(b, url)
    b.size(1440, 900, 2)
    b.js("CAE.newEngineDialog()")
    time.sleep(1)
    b.js("""(()=>{for(const [k,v] of [['neName','my_engine'],['neF','2000'],['nePc','30'],['neOF','1.2']])document.querySelector('#'+k).value=v})()""")
    create = "[...document.querySelectorAll('button')].find(e=>e.offsetParent&&e.textContent.trim()==='Create').click()"
    b.js(create)
    b.wait("/press Create/.test(document.querySelector('.dlg').innerText)", 120)
    b.js("document.querySelector('.dlg').dataset.shot=1;document.activeElement.blur()")
    b.shot(OUT / "new-engine.webp", "[data-shot]")
    b.js(create)
    b.wait("engine.cfg.name==='my_engine'", 120)
    b.wait(SETTLED)
    b.js("engine.edit({'feed.dp_orifice_fuel':14e5,'cooling.0.n_channels':32,'cooling.0.helix_deg':30,'cooling.0.width.throat':1.2e-3})")
    time.sleep(2)
    b.wait(SETTLED)
    print("own engine", json.dumps(b.js("(s=>({T:s.T_wg_max,spare:s.fuel_p_margin}))(engine.s.t2.summary)")))
    b.size(1440, 3000, 2)
    stage(b, "cooling")
    b.shot(OUT / "own-engine-cooling.webp", "#sec-wall")
    b.size(1440, 900, 1.5)
    show(b, "5.2")
    b.wait("/Haynes/.test(document.querySelector('#bract').innerText)")
    b.shot(OUT / "own-engine-structure.webp", "#page", height=604)


def branch(b, node, card, name, height=None, run=None, done=None, wait=240):
    """One card of a branch page. run: press its main button first and wait for done."""
    b.js(f"CAE.selectNode({json.dumps(node)})")
    time.sleep(1.5)
    b.wait(SETTLED)
    if run:
        b.js("document.querySelector('#bract').click()")
        time.sleep(1)
    b.wait(done or f"!/Calculating|Running|on its way/.test((document.querySelector({json.dumps(card)})||{{}}).innerText)", wait)
    time.sleep(2)
    if name:
        b.shot(OUT / f"{name}.webp", card, height=height)


def branches(b, url):
    """The pages of the tree for Combustion, Material and Cooling, all in a window of the same width. The optimiser takes minutes. Prints its answer, for the guide page."""
    open_demo(b, url)
    b.size(1440, 2600, 2)
    branch(b, "1.1/pairs", "#sec-pairs", "combustion-pairs", done="/Use also sets/.test(document.querySelector('#sec-pairs').innerText)&&!/Calculating|Working/.test(document.querySelector('#sec-pairs').innerText)")
    branch(b, "1.2", "#sec-point", "combustion-point", run=True, done="/^Use O.F/.test(document.querySelector('#bract').innerText)&&/The wall allows/.test(document.querySelector('#sec-point').innerText)")
    branch(b, "1.5", "#sec-window", "combustion-window", done="/Best feasible|Apply best point/.test(document.querySelector('#sec-window').innerText)&&!/Cancel|Not run/.test(document.querySelector('#sec-window').innerText)")
    b.js("CAE.selectNode('3.1')")
    time.sleep(6)      # a value that has just changed is marked for a moment
    b.js("document.querySelector('#libTbl').style.maxHeight='none'")
    b.shot(OUT / "material-library.webp", "#sec-library")
    branch(b, "3.3/props", "#sec-matprops", "material-curves")
    branch(b, "3.3/design", "#sec-matcmp", "material-each")
    branch(b, "4.1", "#sec-ccmp", "cooling-coolants")
    branch(b, "4.3/w", "#sec-chw", "cooling-widths")
    branch(b, "4.6/down", "#sec-tr", "cooling-shutdown", run=True, done="/Coolant boils/.test(document.querySelector('#sec-tr').innerText)")
    b.js("CAE.selectNode('4.13')")
    time.sleep(1.5)
    for name in ("Channels", "Helix", "Width, throat", "Height, throat"):
        b.js("(n=>[...[...document.querySelectorAll('#sec-chopt tr')].find(r=>r.innerText.trim().startsWith(n)).querySelectorAll('button')].find(b=>b.innerText.trim()==='Optimise').click())(%s)" % json.dumps(name))
        time.sleep(0.8)
    b.js("(s=>{s.value=[...s.options].find(o=>/Standard/.test(o.text)).value;s.dispatchEvent(new Event('change',{bubbles:true}))})(document.querySelector('#coSize'))")
    time.sleep(0.8)
    branch(b, "4.13", "#coR", "cooling-optimise", height=668, run=True, done="/Use this design/.test(document.querySelector('#coR').innerText)", wait=1200)
    print("optimiser", b.js("document.querySelector('#coR').innerText.slice(0,1500)"))
    b.size(1440, 900, 1.5)
    b.js("engine.edit({'cooling':null})")
    time.sleep(4)
    b.js("CAE.selectNode('4.3')")
    time.sleep(3)
    b.wait("/This engine is not cooled/.test(document.querySelector('#content').innerText)")
    b.shot(OUT / "cooling-none.webp", "#tree, #page", height=560)


def results(b, url):
    open_demo(b, url)
    b.js("CAE.setTab('results')")
    b.js("[...document.querySelectorAll('#tree *')].find(e=>!e.children.length&&e.textContent.trim()==='Report').click()")
    time.sleep(1)
    b.wait(SETTLED)
    time.sleep(1.5)
    b.size(1440, 900, 1.5)
    time.sleep(1)
    b.shot(OUT / "report-page.webp")
    report = ROOT / "runs" / "demo_3kN_40bar_report" / "report.html"
    if report.is_file():
        b.size(1100, 619, 1.5)        # ends above the silica and heat load rows, whose criteria read as if a test had been done
        b.goto(report.as_uri())
        b.shot(OUT / "report.webp")
    else:
        print("no report found, run: bsep report configs/demo_3kN_40bar.yaml")
    sheet = ROOT / "runs" / "demo_3kN_40bar_datasheet.html"
    if sheet.is_file():
        b.size(1200, 1400, 1.5)
        b.goto(sheet.as_uri())
        time.sleep(1)
        b.shot(OUT / "datasheet.webp", "body")
    else:
        print("no datasheet found, run: bsep datasheet configs/demo_3kN_40bar.yaml")


def test(b, url):
    open_demo(b, url)
    b.js("CAE.freeze().then(()=>1)")
    b.js("CAE.setMode('test')")
    b.size(1440, 900, 1.5)
    time.sleep(1.5)
    b.shot(OUT / "test-as-built.webp")
    b.js("CAE.TM.select('T1')")
    time.sleep(0.5)
    b.js("document.querySelector('#t1Run').click()")
    b.wait(SETTLED + " && /\\d/.test(document.querySelector('#t1Checks').innerText)")
    b.size(1440, 3000, 2)
    time.sleep(2)
    b.shot(OUT / "test-predict.webp", card(b, "#t1Fire"), height=448)
    print(b.js("document.querySelector('#t1Fire').innerText"))
    print(b.js("document.querySelector('#t1Checks').innerText"))


def plan(b, url):
    """The default three-fire plan and the pre-fire sheet. It takes a few minutes."""
    open_demo(b, url)
    b.js("CAE.freeze().then(()=>1)")
    b.js("CAE.setMode('test')")
    b.js("CAE.TM.select('T1')")
    time.sleep(0.5)
    b.js("document.querySelector('#t1Run').click()")
    b.wait(SETTLED + " && /\\d/.test(document.querySelector('#t1Checks').innerText)")
    b.js("CAE.TM.select('T3')")
    time.sleep(0.5)
    b.js("document.querySelector('#plRun').click()")
    time.sleep(1)
    b.wait(SETTLED, 400)
    b.size(1440, 3000, 2)
    time.sleep(2)
    b.shot(OUT / "test-plan.webp", card(b, "#t3Plan"))
    print(b.js("document.querySelector('#t3Plan').innerText"))
    b.js("CAE.TM.select('T4')")
    time.sleep(1.5)
    b.js("[...document.querySelectorAll('.xyt,.panelbox')].filter(e=>e.offsetParent&&/Pre-fire sheet/.test(e.innerText)).pop().id='shot'")
    b.shot(OUT / "test-sheet.webp", "#shot", height=506)  # settings and planned fires


def press(b, sel, done, timeout=180, wait=1.5):
    """Click a button and wait until the condition `done` holds."""
    b.js(f"document.querySelector({json.dumps(sel)}).click()")
    time.sleep(0.6)
    b.wait(f"({done}) && {SETTLED}", timeout)
    time.sleep(wait)


def theory(b, url):
    """One card each for the theory pages: the cards that need a button are run on the demo engine first."""
    open_demo(b, url)
    has = lambda sel, text: f"/{text}/.test((document.querySelector({json.dumps(sel)})||{{}}).innerText||'')"          # noqa: E731
    b.size(1440, 6000, 2)
    show(b, "2.1")
    press(b, "#sdRun", "!!document.querySelector('#ch-side svg')")
    b.shot(OUT / "nozzle-side.webp", "#sec-side")
    show(b, "2.5/out")
    press(b, "#bract", has("#sec-exhaust", "Heat flux"))
    b.shot(OUT / "nozzle-exhaust.webp", "#sec-exhaust")
    show(b, "4.12")
    b.js("[...document.querySelectorAll('#sec-tc button')].find(e=>e.textContent.trim()==='Predict readings').click()")
    b.wait(f"document.querySelectorAll('#sec-tc table tr').length>14 && {SETTLED}", 240)
    time.sleep(2)
    b.shot(OUT / "cooling-tc.webp", "#sec-tc", height=474)
    show(b, "4.5")
    b.shot(OUT / "cooling-cell.webp", "#sec-fe")
    show(b, "6.5")
    b.js("[...document.querySelectorAll('#sec-orifice button')].find(e=>e.textContent.trim()==='Size').click()")
    b.wait(has("#oriOut", "[0-9]") + " && " + SETTLED)
    time.sleep(1)
    b.shot(OUT / "injector-orifice.webp", "#sec-orifice")
    demo_feed(b)
    show(b, "7.9")
    press(b, "#sqRun", "!document.querySelector('#sqCh').hidden")
    b.shot(OUT / "feed-sequence.webp", "#sec-sequence", height=671)
    show(b, "7.8")
    press(b, "#mfAdd", "!document.querySelector('#mfCh').hidden")
    b.shot(OUT / "feed-manifold.webp", "#sec-manifold")
    show(b, "7.10")
    press(b, "#fcEx", "!document.querySelector('#fcRun').disabled")
    press(b, "#fcRun", has("#fcOut", "[0-9]"))
    b.shot(OUT / "feed-calibration.webp", "#sec-feedcal")
    b.js("CAE.setTab('results')")
    b.js("CAE.openNode('R.6e')")
    b.wait("document.querySelectorAll('.wex').length>10", 120)
    b.js("document.querySelector('#ex-impinging').open=true")
    b.size(1440, 2400, 2)
    time.sleep(1)
    b.shot(OUT / "worked-examples.webp", card(b, ".wex"), height=812)


def stand(b, url):
    """Test mode: the map of what the engine may do, and the made-up demo stand."""
    open_demo(b, url)
    b.js("CAE.freeze().then(()=>1)")
    b.js("CAE.setMode('test')")
    b.size(1440, 5000, 2)
    b.js("CAE.TM.select('T1')")
    time.sleep(0.8)
    press(b, "#t1Run", "/\\d/.test(document.querySelector('#t1Checks').innerText)")
    b.js("CAE.TM.select('T2')")
    time.sleep(0.8)
    press(b, "#t2Run", "!!document.querySelector('#t2Map svg')", 400)
    b.shot(OUT / "test-envelope.webp", "#sec-map")
    b.js("CAE.TM.select('T8')")
    b.wait("!!document.querySelector('#t8In select')")
    b.js("""(()=>{const s=[...document.querySelectorAll('#t8In select')].find(x=>/Demo/.test(x.textContent));s.value=[...s.options].find(o=>/Demo/.test(o.text)).value;
            s.dispatchEvent(new Event('change',{bubbles:true}))})()""")
    time.sleep(1)
    press(b, "#t8Run", "/Thrust/.test(document.querySelector('#t8Lim').innerText)")
    b.shot(OUT / "test-stand.webp", "#sec-stlim,#sec-stread")
    print(b.js("document.querySelector('#page').innerText.slice(0,6000)"))


GROUPS = dict(theory=theory, stand=stand, home=home, window=window, design=design, igniter=igniter, vehicle=vehicle, extension=extension, feed=feed, studies=studies, changed=changed, walkthrough=walkthrough, own_engine=own_engine, branches=branches, results=results, test=test, plan=plan)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("groups", nargs="*", help="home, window, design, igniter, vehicle, extension, feed, studies, changed, walkthrough, own_engine, branches, results, test, plan (default all)")
    p.add_argument("--url", help="a running server")
    a = p.parse_args()
    unknown = set(a.groups) - set(GROUPS)
    if unknown:
        p.error(f"unknown group {', '.join(sorted(unknown))}")
    url, server = a.url, None
    if not url:
        port = free_port()
        url = f"http://127.0.0.1:{port}"
        server = subprocess.Popen([sys.executable, "-m", "bsep_sim.cli", "serve", "--port", str(port)], cwd=ROOT, stdout=subprocess.DEVNULL)
        for _ in range(300):
            try:
                urllib.request.urlopen(url + "/cae/")
                break
            except OSError:
                time.sleep(0.2)
    try:
        for g in a.groups or GROUPS:
            with Browser() as b:
                GROUPS[g](b, url)
    finally:
        if server:
            server.terminate()
            server.wait()


if __name__ == "__main__":
    main()
