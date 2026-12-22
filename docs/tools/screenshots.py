# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Retake every app screenshot in the wiki, from the demo engine only.

    python docs/tools/screenshots.py                 # start a server, take all shots into docs/img/app/
    python docs/tools/screenshots.py design test     # only these groups (design, results, test, plan)
    python docs/tools/screenshots.py --url http://127.0.0.1:8765   # use a server that is already running

Run it from the repository root after the app changes, then look at every image before committing it. The test group freezes the demo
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


def design(b, url):
    open_demo(b, url)
    b.wait(DELIVERED)
    print("demo engine", json.dumps(b.js(HEAD)))
    for name, st, sec in (("combustion", "combustion", None), ("nozzle", "nozzle", None), ("material", "material", None), ("cooling-inputs", "cooling", None),
                          ("cooling", "cooling", "sec-wall"), ("structure", "structure", None), ("injector", "injector", None), ("feed", "feed", None),
                          ("make", "make", None)):
        stage(b, st, sec)
        b.shot(OUT / f"{name}.webp")
    stage(b, "combustion")
    b.js("""(()=>{const e=document.querySelector('#inspector tr[data-r=of] input');e.focus();e.value='1.4';
            e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));e.blur()})()""")
    b.wait("engine.cfg.operating.of===1.4")
    b.wait(SETTLED)
    b.wait(DELIVERED)
    print("O/F 1.4", json.dumps(b.js(HEAD)))
    stage(b, "cooling", "sec-wall")
    b.shot(OUT / "cooling-of14.webp")


def results(b, url):
    open_demo(b, url)
    b.js("CAE.setTab('results')")
    b.js("[...document.querySelectorAll('#tree *')].find(e=>!e.children.length&&e.textContent.trim()==='Report').click()")
    time.sleep(1)
    b.wait(SETTLED)
    time.sleep(1.5)
    b.shot(OUT / "report-page.webp")
    report = ROOT / "runs" / "demo_3kN_40bar_report" / "report.html"
    if report.is_file():
        b.size(1100, 619)        # ends above the silica and heat load rows, whose criteria read as if a test had been done
        b.goto(report.as_uri())
        b.shot(OUT / "report.webp")
    else:
        print("no report found, run: bsep report configs/demo_3kN_40bar.yaml")


def test(b, url):
    open_demo(b, url)
    b.js("CAE.freeze().then(()=>1)")
    b.js("CAE.setMode('test')")
    time.sleep(1)
    b.shot(OUT / "test-as-built.webp")
    b.js("CAE.TM.select('T1')")
    time.sleep(0.5)
    b.js("document.querySelector('#t1Run').click()")
    b.wait(SETTLED + " && /\\d/.test(document.querySelector('#t1Checks').innerText)")
    b.js("CAE.scrollToEl(document.querySelector('#t1Fire'))")
    time.sleep(1.5)
    b.shot(OUT / "test-predict.webp")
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
    b.js("CAE.scrollToEl(document.querySelector('#t3Plan'))")
    time.sleep(1.5)
    b.shot(OUT / "test-plan.webp")
    print(b.js("document.querySelector('#t3Plan').innerText"))
    b.js("CAE.TM.select('T4')")
    time.sleep(1.5)
    b.js("CAE.scrollToEl([...document.querySelectorAll('.card')].find(e=>/Pre-fire sheet/.test(e.innerText)))")
    time.sleep(1.5)
    b.shot(OUT / "test-sheet.webp")


GROUPS = dict(design=design, results=results, test=test, plan=plan)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("groups", nargs="*", help="design, results, test, plan (default all)")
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
