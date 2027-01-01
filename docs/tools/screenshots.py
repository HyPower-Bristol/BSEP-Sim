# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Retake every app screenshot in the wiki, from the demo engine only.

    python docs/tools/screenshots.py                 # start a server, take all shots into docs/img/app/
    python docs/tools/screenshots.py design test     # only these groups (home, window, views, design, igniter, vehicle, extension, sector, cfd, clips, studies, changed, walkthrough, own_engine, finish, results, test, plan)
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


def branch(b, node):
    """Open a branch of the model tree by its id in state.js. The ids stay the same when the numbers in the tree move."""
    b.js(f"CAE.openNode({json.dumps(node)});1")
    time.sleep(0.8)
    b.wait(SETTLED)
    time.sleep(1)


WINDOWS = ("combustion", "nozzle", "material", "cooling", "structure", "injector", "make")
CARDS = {                                                                     # picture: (stage, branch or None for the whole stage, cards, height to cut at)
    "combustion-sweep": ("combustion", "1.4", "#sec-sweeps", None),
    "nozzle-inputs": ("nozzle", None, "#sec-inputs", None), "nozzle-charts": ("nozzle", "2.1", "#sec-mach,#sec-wallp", None),
    "nozzle-losses": ("nozzle", "2.3", "#sec-losses", None), "nozzle-sweep": ("nozzle", "2.6", "#sec-sweeps", None),
    "cooling-charts": ("cooling", None, "#sec-wall,#sec-flux,#sec-press", None),
    "material-library": ("material", None, "#sec-library", None),
    "structure-checks": ("structure", "5.5/list", "#sec-stlist", None), "structure-stress": ("structure", "5.2/hot", "#sec-stress", None),
    "feed-budget": ("feed", "7.1", "#sec-budget", None),
    "make-print": ("make", "9.1/walls", "#sec-walls", None), "make-sections": ("make", "9.2/section", "#sec-sections", None), "make-mass": ("make", "9.4", "#sec-mass", None),
    "injector-elements": ("injector", "6.1", "#sec-els", None),
    "injector-sheets": ("injector", "6.6", "#sec-sheets", None), "injector-face": ("injector", "6.7", "#sec-face", None), "injector-hf": ("injector", "6.3/hf", "#sec-hf", None),
    "injector-chug": ("injector", "6.3/chug", "#sec-stab", None), "injector-cold": ("injector", "6.10/water", "#sec-cold", None),
}


def checked(b):
    """The survival checks finish after the rest of the Structure stage."""
    b.wait("!/running(?! jacket| total)/.test((document.querySelector('#page')||{}).innerText)")


def cards(b, only=None):
    """The cropped pictures. The window is made tall enough to hold every card at once."""
    for st, node in dict.fromkeys(v[:2] for v in CARDS.values()):
        todo = {k: v for k, v in CARDS.items() if v[:2] == (st, node) and (only is None or k in only)}
        if todo:
            b.size(1440, 3000, 2)
            stage(b, st)
            if node:
                branch(b, node)
            if st == "structure":
                checked(b)
            if "injector-cold" in todo:
                b.js("document.querySelector('#coldRun').click()")
                b.wait("CAE.A.tk.cold && CAE.A.tk.cold.d")
                time.sleep(1)
            for name, (*_, sel, height) in todo.items():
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
    for name in WINDOWS:
        b.size(1440, 900, 1.5)
        stage(b, name)
        if name == "structure":
            checked(b)
        b.shot(OUT / f"{name}.webp")
    cards(b)


BADGES = {1: "#menubar", 2: "#tb1", 3: "#ctx", 4: "#tree", 5: "#toolbox", 6: "#page svg", 7: "#inspector", 8: "#brparts, #page [id^=sec-]:not(#sec-inputs)", 9: "#prompt"}


def window(b, url):
    """The window with its parts numbered, for the page about the app."""
    open_demo(b, url)
    b.size(1440, 900, 1.5)
    stage(b, "nozzle")
    b.wait("!/calculating/i.test(document.querySelector('#page').innerText)", 120)
    time.sleep(1)
    print(b.js("""(m=>Object.entries(m).map(([n,s])=>{const e=[...document.querySelectorAll(s)].find(x=>x.getBoundingClientRect().height>12&&x.getBoundingClientRect().width>12);
        if(!e)return n+' missing';const r=e.getBoundingClientRect(),d=document.createElement('div');d.textContent=n;const thin=r.height<60;
        d.style.cssText='position:fixed;z-index:99999;width:24px;height:24px;border-radius:12px;background:#c8102e;color:#fff;font:600 14px/24px Arial;text-align:center;box-shadow:0 0 0 2px #fff;'
        +'left:'+(n==5?r.left+r.width/2-12:thin?r.left+r.width*0.74:r.right-34)+'px;top:'+(thin?r.top+r.height/2-12:n==5||n==4?r.top+r.height*0.75:n==6?r.top+r.height/2-12:r.top+8)+'px';document.body.appendChild(d);return n+' ok'}))(%s)""" % json.dumps(BADGES)))
    b.shot(OUT / "window.webp")


def views(b, url):
    """A page with its own views under the engine."""
    open_demo(b, url)
    b.size(1440, 1000, 1.5)
    branch(b, "2.2/throat")
    checked(b)
    b.shot(OUT / "views-page.webp")


def entry(b, tab, name):
    """Open an entry of the Studies or Results tab, in a window tall enough for all its cards."""
    b.js(f"CAE.setTab({json.dumps(tab)})")
    time.sleep(0.5)
    b.js(f"[...document.querySelectorAll('#tree *')].find(e=>!e.children.length&&e.textContent.trim().startsWith({json.dumps(name)})).click()")
    time.sleep(2)
    b.wait(SETTLED, 300)
    time.sleep(1.5)


def feed(b, url):
    """The feed system cards with the made-up system of the demo engine."""
    open_demo(b, url)
    b.size(1440, 5200, 2)
    stage(b, "feed")
    checked(b)
    b.js("document.querySelector('#fsAdd').click()")
    b.wait("engine.cfg.feed_system")
    b.wait(SETTLED)
    checked(b)
    branch(b, "7.3/fuel")
    b.shot(OUT / "feed-lines.webp", "#sec-linefuel")
    branch(b, "7.6/start")
    b.js("document.querySelector('#sec-runstart [data-fs=start]').click()")
    b.wait("!document.querySelector('#fsTrChstart').hidden&&!!document.querySelector('#ch-fstpstart svg')", 180)
    time.sleep(1)
    b.shot(OUT / "feed-start.webp", "#sec-runstart")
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
    b.size(1100, 4000, 2)
    b.goto(report.as_uri())
    time.sleep(1)
    b.js("""[...document.querySelectorAll('table')][0].querySelectorAll('tr').forEach(r=>{
        if(/^(Fuel feed|Oxidiser feed|Transient|Start-up)/.test(r.innerText.trim()))r.dataset.shot=1})""")
    b.shot(OUT / "report-shutdown.webp", "[data-shot]")


def sector(b, url):
    """The wall cell and the solved 3-D sector, each on its own page."""
    open_demo(b, url)
    stage(b, "structure")
    b.size(1440, 1800, 2)
    b.js("CAE.openNode('5.3/cell')")
    b.wait("!!document.querySelector('#feV') && !!(CAE.A.tk['st-line'] || {}).d", 100)
    time.sleep(1.5)
    b.shot(OUT / "structure-fe.webp", "#sec-fe")
    b.js("CAE.openNode('5.3/sector')")
    b.js("document.querySelector('#bract').click()")
    b.wait("document.querySelector('#s3pic').hidden===false", 120)
    time.sleep(1.5)
    b.shot(OUT / "structure-sector.webp", "#s3pic")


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
    b.js("CAE.selectNode('8.1')")
    b.wait(SETTLED + " && !!document.querySelector('#igPic')")
    b.size(1440, 3000, 2)
    b.wait("!/unvalidated/.test(document.querySelector('#igOut').textContent)")          # the app turns the word into a badge a moment later
    time.sleep(1.5)
    b.shot(OUT / "igniter.webp", "#brparts,#sec-ign")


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
    """The walkthrough's one change, O/F 1.0 to 1.4."""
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


ENGINE = "/Finished engine, a look model/.test(document.querySelector('#vp').innerText)"
FINISH = {                                                                    # picture: (branch, part of the design file, its settings, card, height to cut at)
    "make-body": ("9.11", "body", dict(ribs=dict(count=4, start=0.55, end=0.8, height=4e-3, width=3e-3, bridge=True), scallop=6e-3), "#sec-body", 800),
    "make-fittings": ("9.9", "fittings", dict(inlet=dict(size="1/2", thread="NPT"), outlet=dict(size="3/8", thread="BSPP")), "#sec-fittings", 1100),
    "make-mounting": ("9.13", "mount", dict(type="gimbal"), "#sec-mount", None),
    "make-isogrid": ("9.14", "isogrid", dict(mode="functional", pattern="iso"), "#sec-iso", 1400),
    "make-engraving": ("9.15", "engraving", dict(marks=[dict(text="BSEP", place="chamber", mode="cut", size=0.014, depth=1e-3, angle=40)]), "#sec-engrave", 800),
    "make-fuel-outlet": ("9.10", "collector", dict(route="manifold"), "#sec-collector", 1000),
    "make-print-check": ("9.16", "mount", dict(type="lugs"), "#sec-plate", None),
    "make-views": ("9.13", "mount", dict(type="gimbal"), "#vx", None),
}


def finish(b, url, only=None):
    """The pages that shape the outside of the engine, each with one feature on. The exact solid takes up to a minute each."""
    for name, (node, key, settings, sel, height) in FINISH.items():
        if only and name not in only:
            continue
        open_demo(b, url)
        b.size(1420, 2000 if height else 3200, 1.5)
        b.js(f"engine.edit({json.dumps(key)},{json.dumps(settings)});1")
        time.sleep(1)
        branch(b, node)
        b.js("(e=>e&&/3-D/.test(e.textContent)&&e.click())(document.querySelector('#bract'))")
        b.wait(ENGINE if height else "CAE.HERO.settled()", 180)
        time.sleep(3)
        b.shot(OUT / f"{name}.webp", f"#vp,{sel}" if height else sel, height=height)
    if only and "make-full-render" not in only:
        return
    open_demo(b, url)
    b.size(1420, 900, 1.5)
    b.js(f"engine.edit('body',{json.dumps(FINISH['make-body'][2])});engine.edit('fittings',{json.dumps(FINISH['make-fittings'][2])});1")
    time.sleep(1)
    branch(b, "9.12")
    b.js("[...document.querySelectorAll('button')].find(e => e.textContent.trim() === '3-D').click()")  # the toolbar: this branch has no 3-D button
    b.wait(ENGINE, 180)
    b.js("""(()=>{const e=[...document.querySelectorAll('#page select')].find(e=>[...e.options].some(o=>o.text==='Full render'));
            e.value=[...e.options].find(o=>o.text==='Full render').value;e.dispatchEvent(new Event('change',{bubbles:true}))})()""")
    time.sleep(30)  # the full render has no caption to wait for
    b.shot(OUT / "make-full-render.webp", "#vp")


def own_engine(b, url):
    """The page about a new engine: the window with the five answers, and the wall after the changes of step 4."""
    open_demo(b, url)
    b.size(1440, 900, 2)
    b.js("CAE.newEngineDialog()")
    time.sleep(1)
    b.js("""(()=>{for(const [k,v] of [['neName','my_engine'],['neF','2000'],['nePc','30']])document.querySelector('#'+k).value=v;
            document.querySelector('.dlg').dataset.shot=1;document.activeElement.blur()})()""")
    b.shot(OUT / "new-engine.webp", "[data-shot]")
    b.js("document.querySelector('#neOF').value='1.2'")
    b.js("[...document.querySelectorAll('button')].find(e=>e.offsetParent&&e.textContent.trim()==='Create').click()")
    b.wait("!!document.querySelector('#neAny')")          # no jacket holds at 1.2: the page keeps it
    b.js("document.querySelector('#neAny').click()")
    b.wait("engine.cfg.name==='my_engine'")
    b.wait(SETTLED)
    b.js("""(async()=>{const k=['chamber','throat','exit'],s=(p,v)=>engine.edit(p,v);s('feed.dp_orifice_fuel',14e5);s('operating.of',1.1);s('cooling.0.n_channels',24);
            s('cooling.0.helix_deg',30);k.forEach(x=>s('cooling.0.width.'+x,1.2e-3));k.forEach((x,i)=>s('cooling.0.height.'+x,[1.4e-3,1e-3,1.4e-3][i]))})()""")
    time.sleep(2)
    b.wait(SETTLED)
    print("own engine", json.dumps(b.js("(s=>({T:s.T_wg_max,spare:s.fuel_p_margin}))(engine.s.t2.summary)")))
    b.size(1440, 3000, 2)
    stage(b, "cooling")
    b.shot(OUT / "own-engine-cooling.webp", "#sec-wall")


def cfd(b, url):
    """The flow field, the plume, the cooled wall in 3-D and the CFD videos. The solves take about six minutes."""
    open_demo(b, url)
    stage(b, "nozzle")
    b.size(1440, 1300, 1.5)
    b.js("CAE.openNode('2.5/in')")
    b.js("void CAE.task('nz-flow','flow',{plume:false,quality:'fine'},{run:true,label:'Gas flow, 2-D',stage:'nozzle'})")
    b.wait("!!(CAE.A.tk['nz-flow']||{}).d", 200)
    b.js("document.querySelector('#flF [data-v=fine]').click()")
    b.js("CAE.pageRefresh(true)")
    time.sleep(1.5)
    b.shot(OUT / "nozzle-flow.webp", "#flMap")
    b.js("CAE.openNode('2.5/plume')")
    b.js("void CAE.task('nz-pl-0-'+(engine.cfg.operating.pc/1e5),'flow',{plume:true,quality:'fast',alt_km:0,pc_bar:engine.cfg.operating.pc/1e5,crop_d:4,crop_r:3},{run:true,label:'Plume',stage:'nozzle'})")
    b.wait(SETTLED, 200)
    b.js("(()=>{const p=document.querySelector('#plP');p.value=p.max;p.dispatchEvent(new Event('input',{bubbles:true}));CAE.pageRefresh(true)})()")
    time.sleep(1.5)
    b.shot(OUT / "nozzle-plume.webp", "#plMap")
    b.js("CAE.openEmbed('r:heat')")
    b.wait("!!document.querySelector('[data-hv] [data-v=jacket]')", 60)
    b.js("document.querySelector('[data-hv] [data-v=jacket]').click()")
    b.js("document.querySelector('#hm-jacket').click()")
    b.wait("!!document.querySelector('#hmv .fp-c canvas')", 400)
    time.sleep(1.5)
    b.shot(OUT / "cooled-wall-3d.webp", "#hmv")
    b.js("CAE.openEmbed('r:video')")
    b.wait("!!document.querySelector('#cvSlider')", 60)
    time.sleep(3)
    b.js("(()=>{const s=document.querySelector('#cvSlider');s.value=150;s.dispatchEvent(new Event('input',{bubbles:true}))})()")
    time.sleep(1.5)
    b.shot(OUT / "cfd-video.webp", "#cvCanvas")


def clips(b, url):
    """The videos in the pages, each stopped at one frame."""
    open_demo(b, url)
    b.size(1440, 1700, 1.5)
    for node, host, frame, name in (("2.5/in", "#flClip", 125, "video-nozzle"), ("4.4", "#layClip", 60, "video-coolant")):
        b.js(f"CAE.openNode('{node}')")
        b.wait(SETTLED, 200)
        b.js(f"document.querySelector('{host}').scrollIntoView({{block:'center'}})")
        b.wait(f"!!document.querySelector('{host} input')", 60)
        b.js(f"(()=>{{const s=document.querySelector('{host} input');s.value={frame};s.dispatchEvent(new Event('input'))}})()")
        b.wait(f"!!document.querySelector('{host} .clhas')", 60)
        time.sleep(1)
        b.js(f"(()=>{{document.querySelector('{host} .clbig').style.display='none';document.querySelector('{host}').scrollIntoView({{block:'center'}})}})()")
        time.sleep(1)
        b.shot(OUT / f"{name}.webp", f"{host} figure")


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
        b.size(1100, 860, 1.5)        # ends above the silica and heat load rows, whose criteria read as if a test had been done
        b.goto(report.as_uri())
        b.shot(OUT / "report.webp")
    else:
        print("no report found, run: bsep report configs/demo_3kN_40bar.yaml")
    sheet = ROOT / "runs" / "demo_3kN_40bar_datasheet.html"
    if sheet.is_file():
        b.size(1500, 1400, 1.5)
        b.goto(sheet.as_uri())
        time.sleep(1)
        b.shot(OUT / "datasheet.webp")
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
    b.shot(OUT / "test-sheet.webp", "#shot", height=760)  # settings and planned fires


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
    stage(b, "nozzle")
    branch(b, "2.1")
    press(b, "#sdRun", "!!document.querySelector('#ch-side svg')")
    b.shot(OUT / "nozzle-side.webp", "#sec-side")
    branch(b, "2.5/out")
    press(b, "#xhRun", has("#xhOut", "Heat flux"))
    b.shot(OUT / "nozzle-exhaust.webp", "#sec-exhaust")
    b.size(1440, 9000, 2)
    stage(b, "cooling")
    branch(b, "4.12")
    b.js("[...document.querySelectorAll('#sec-tc button')].find(e=>e.textContent.trim()==='Predict readings').click()")
    b.wait(f"document.querySelectorAll('#sec-tc table tr').length>14 && {SETTLED}", 240)
    time.sleep(2)
    b.shot(OUT / "cooling-tc.webp", "#sec-tc")
    stage(b, "cooling")
    b.shot(OUT / "cooling-cell.webp", "#sec-fe")
    branch(b, "4.3")
    b.wait("/Up to date/.test((document.querySelector('#chsB')||{}).innerText||'')", 60)
    b.shot(OUT / "cooling-channels.webp", "#sec-chs")
    stage(b, "structure")
    branch(b, "5.2/bree")
    b.shot(OUT / "structure-bree.webp", "#sec-bree")
    branch(b, "5.5/proof")
    checked(b)
    b.shot(OUT / "structure-survival.webp", "#sec-checks")
    stage(b, "injector")
    branch(b, "6.5")
    b.js("[...document.querySelectorAll('#sec-orifice button')].find(e=>e.textContent.trim()==='Size').click()")
    b.wait(has("#oriOut", "[0-9]") + " && " + SETTLED)
    time.sleep(1)
    b.shot(OUT / "injector-orifice.webp", "#sec-orifice")
    stage(b, "feed")
    b.js("document.querySelector('#fsAdd').click()")
    b.wait("engine.cfg.feed_system")
    b.wait(SETTLED)
    branch(b, "7.9")
    press(b, "#sqRun", "!document.querySelector('#sqCh').hidden")
    b.shot(OUT / "feed-sequence.webp", "#sec-sequence")
    branch(b, "7.8")
    press(b, "#mfAdd", "!document.querySelector('#mfCh').hidden")
    b.shot(OUT / "feed-manifold.webp", "#sec-manifold")
    branch(b, "7.10")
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


GROUPS = dict(theory=theory, sector=sector, cfd=cfd, clips=clips, stand=stand, home=home, window=window, views=views, design=design, igniter=igniter, vehicle=vehicle, extension=extension, feed=feed, studies=studies, changed=changed, walkthrough=walkthrough, own_engine=own_engine, finish=finish, results=results, test=test, plan=plan)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("groups", nargs="*", help="home, window, views, design, igniter, vehicle, extension, feed, sector, cfd, clips, studies, changed, walkthrough, own_engine, finish, results, test, plan (default all)")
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
