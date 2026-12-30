# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE front end (web/cae/): route, JS syntax, wiki ids, the state function (docs/plan/ia/FINAL.md rules)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_server import server  # noqa: F401  (fixture)
from test_web import _get

ROOT = Path(__file__).resolve().parents[1]
CAE = ROOT / "bsep_sim" / "web" / "cae"
JS = sorted(p for p in (CAE / "js").glob("*.js") if not p.name.startswith("._"))
NODE = shutil.which("node")


def test_cae_route_serves_index_and_every_file_it_names(server):
    code, html = _get(server, "/cae/")
    assert code == 200 and b"BSEP-Sim/CAE" in html
    refs = re.findall(rb'(?:src|href)="(/(?:cae|web)/[^"]+)"', html)
    assert any(r.startswith(b"/cae/js/state.js") for r in refs)
    for ref in refs:
        c, body = _get(server, ref.decode())
        assert c == 200 and body, ref
    assert _get(server, "/") == (200, html)          # the address of the server opens this app (#43)
    assert _get(server, "/cae/../server/app.py")[0] in (404, 400)
    assert _get(server, "/cae/js/._x.js")[0] == 404


def test_cae_has_no_external_requests():
    pat = re.compile(r"https?://(?!www\.w3\.org)")
    for p in CAE.rglob("*"):
        if p.is_file() and p.suffix in (".html", ".js", ".css") and not p.name.startswith("._"):
            assert not pat.search(p.read_text(encoding="utf-8")), p.name


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_cae_js_parses():
    for p in JS:
        r = subprocess.run([NODE, "--check", str(p)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, f"{p.name}: {r.stderr[:300]}"


def _wikimap_ids():
    src = (ROOT / "bsep_sim" / "web" / "js" / "wikimap.js").read_text(encoding="utf-8")
    return set(re.findall(r"^\s*'([a-z0-9-]+)': \[", src, re.M))


def test_every_wikimap_id_the_cae_uses_resolves():
    ids = _wikimap_ids()
    assert len(ids) > 50
    used = set()
    pats = [r"\bwk\('([a-z0-9-]+)'", r"\bcap\('([a-z0-9-]+)'", r"\bwki\('([a-z0-9-]+)'", r"\bwk: '([a-z0-9-]+)'", r'data-wkgo="([a-z0-9-]+)"',
            r"(?:chartCard|card)\('[\w-]+', '([a-z0-9-]+)'", r"helpOpen\('([a-z0-9-]+)'"]
    loose = [r"'[^']*', '[^']*', '[^']*', '([a-z][a-z0-9-]+)'\]", r"'\s*,\s*'([a-z][a-z0-9-]+)'\]\)"]
    for p in JS:
        t = p.read_text(encoding="utf-8")
        for pat in pats + (loose if p.name.startswith("stages") else []):
            used |= set(re.findall(pat, t))
        for m in re.finditer(r"\{ combustion: '([\w-]+)'[^}]*\}", t):
            if "'perf'" not in m.group(0):
                continue
            used |= set(re.findall(r"'([a-z0-9-]+)'", m.group(0))) - {"combustion", "nozzle", "material", "cooling", "structure", "injector", "feed", "make"}
    used -= {"sec"}
    assert used, "no wiki ids found"
    missing = sorted(u for u in used if u not in ids and not u.startswith("sec-"))
    assert not missing, missing


STATE_JS = """
const S = require(process.argv[1]);
const m = JSON.parse(process.argv[2]);
const out = S.computeState(m);
console.log(JSON.stringify({ stages: Object.fromEntries(Object.entries(out.stages).map(([k, v]) => [k, [v.status, v.cause && v.cause.from]])), stale: out.stale,
  down: S.downstream('combustion'), up: S.upstream('structure'), path: ['cooling.0.helix_deg', 'liner', 'chamber.eps', 'operating.of', 'operating.p_amb', 'feed.p_fuel_delivery', 'q:pc'].map(S.stageOfPath), next: S.nextStage('structure') }));
"""


def _state(model):
    r = subprocess.run([NODE, "-e", STATE_JS, str(CAE / "js" / "state.js"), json.dumps(model)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


DEMO = dict(operating=dict(fuel="IPA", oxidizer="LOX", pc=4e6, of=1.2), chamber=dict(eps=6.0), liner="IN718", cooling=[dict(coolant="IPA", n_channels=24)], feed={}, injector=dict(n_elements=6))
T1 = dict(within_limits=True, flags=[], perf=dict(separated=False), limits=[], limit_defs=dict(T_wg_max=dict(max=1255.0)), circuits=[dict(printability=dict(within_limits=True))], feed=dict(fuel=dict(mdot_ok=True)))
T2 = dict(summary=dict(T_wg_max=1244.0, fuel_p_margin=4.7e5))
SIG = {s: "x" for s in ("combustion", "nozzle", "material", "cooling", "structure", "injector", "feed", "igniter", "make", "vehicle", "extension")}


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_state_function_rules():
    base = dict(cfg=DEMO, valid=dict(ok=True), t1=T1, t2=T2, pending={}, running={}, sig=SIG, edits={}, materials=[], needs={},
                stress=dict(summary=dict(structures_ok=1.0, max_melan_hot=1.62)))
    base["ran"] = {s: dict(sig=dict(SIG)) for s in SIG}
    o = _state(base)
    st = {k: v[0] for k, v in o["stages"].items()}
    assert st["combustion"] == "pass" and st["cooling"] == "pass" and st["igniter"] == "off" and st["vehicle"] == "off"
    assert st["structure"] == "warn"                                  # Melan ratio above 1
    assert o["stale"] == [] and o["next"] == "injector"
    assert o["down"] == ["nozzle", "cooling", "structure", "injector", "feed", "igniter", "make", "vehicle"] or set(o["down"]) >= {"nozzle", "cooling", "structure", "injector", "feed", "make"}
    assert o["path"] == ["cooling", "material", "nozzle", "combustion", "nozzle", "feed", "combustion"]

    # the igniter and the feed system pass on their own checks, never on being present
    ok, bad, nc = dict(verdict="ok"), dict(verdict="fail", why="SPARK: below the limit"), dict(verdict="not checked", why="NOT CHECKED spark: no limit is held")
    for block, stage in (("igniter", "igniter"), ("feed_system", "feed")):
        cfg = dict(DEMO, **{block: dict(device=dict(kind="torch", spark_energy=1e-3))})
        run = lambda *x: _state(dict(base, cfg=cfg, own={stage: [dict(name=n, must=m, run=r) for n, m, r in x]}))["stages"][stage][0]  # noqa: E731,B023
        assert _state(dict(base, cfg=cfg))["stages"][stage][0] == "idle" and run(("a", True, None)) == "idle" and run(("a", True, dict(busy=True))) == "idle"
        assert run(("a", True, ok)) == "pass" and run(("a", True, nc)) == "warn" and run(("a", True, bad)) == "fail" and run(("a", True, dict(err="no solution"))) == "fail"
        assert run(("a", True, ok), ("start", False, None)) == "warn" and run(("a", True, ok), ("start", False, bad)) == "fail" and run(("a", True, dict(busy=False))) == "warn"

    # one verdict for each run: a stop that passes does not clear a start that failed, and the burn and the ring count
    js = "const S=require(process.argv[1]),[c,k,b]=JSON.parse(process.argv[2]);const r=S.ownRuns(c,k,'now',b);console.log(JSON.stringify(Object.fromEntries(Object.entries(r).map(([n,x])=>[n,S.ownChecks(x).status]))))"
    def badge(kept, burn=5, **cfg):
        r = subprocess.run([NODE, "-e", js, str(CAE / "js" / "state.js"), json.dumps([cfg, kept, burn])], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)["feed"]
    now = lambda v, **k: dict(base="now", verdict=v, **k)  # noqa: E731
    fs, every = dict(start=dict()), {k: now("ok") for k in ("feed-sys", "feed-burn", "feed-start", "feed-stop")}
    assert badge(every, feed_system=fs) == "pass"
    assert badge({**every, "feed-start": now("fail")}, feed_system=fs) == "fail" and badge({**every, "feed-stop": now("fail")}, feed_system=fs) == "fail"
    assert badge({**every, "feed-start": dict(base="before", verdict="fail")}, feed_system=fs) == "warn"               # an input changed: not run for these inputs
    assert badge({**every, "feed-burn": now("fail", burn=5)}, feed_system=fs) == "fail" and badge({**every, "feed-burn": now("fail", burn=30)}, feed_system=fs) == "warn"
    ring = dict(manifold_shape=dict(), cooling=[dict()])
    assert badge(every, feed_system=fs, **ring) == "idle" and badge({**every, "manifold-shape": now("fail")}, feed_system=fs, **ring) == "fail"
    assert badge({"manifold-shape": now("not checked")}, **ring) == "warn"
    stages, feed = ((CAE / "js" / n).read_text(encoding="utf-8") for n in ("stages.js", "st_feed.js"))
    assert "if (!mine.superseded) C.keepVerdict(id, base, mine, params)" in stages and "C.task('feed-' + k, 'feed_transient'" in feed and "'feed-tr'" not in feed

    # an upstream edit marks the stages downstream of it stale, with the cause; material and vehicle are not downstream of combustion's cooling edit
    sig2 = dict(SIG, cooling="y")
    o = _state(dict(base, sig=sig2, edits=dict(cooling=dict(label="Helix"))))
    assert o["stale"] == ["cooling", "structure", "injector", "feed", "make"] or set(o["stale"]) >= {"cooling", "structure"}
    assert o["stages"]["structure"][1] == "cooling" and o["stages"]["combustion"][0] == "pass" and o["stages"]["material"][0] == "pass"
    sig3 = dict(SIG, combustion="z")
    o = _state(dict(base, sig=sig3))
    assert o["stages"]["nozzle"][0] == "stale" and o["stages"]["nozzle"][1] == "combustion" and o["stages"]["material"][0] == "pass"

    # no jacket is "Not cooled" (review 5), never Pass and never an input the user must fill
    o = _state(dict(base, cfg=dict(DEMO, cooling=[])))
    assert o["stages"]["cooling"][0] == "off" and o["stages"]["structure"][0] == "off"
    o = _state(dict(base, cfg=dict(DEMO, liner=None)))
    assert o["stages"]["cooling"][0] == "need"
    o = _state(dict(base, cfg=dict(DEMO, liner=None)))
    assert o["stages"]["material"][0] == "need"

    # a design file that names no liner is computed with the default one, so its hot wall is judged
    bare = {k: v for k, v in DEMO.items() if k != "liner"}
    o = _state(dict(base, cfg=bare, t2=dict(summary=dict(T_wg_max=1300.0, fuel_p_margin=1e5))))
    assert o["stages"]["cooling"][0] == "fail" and o["stages"]["material"][0] == "pass"

    # failures: hot wall over the limit, separation
    o = _state(dict(base, t2=dict(summary=dict(T_wg_max=1300.0, fuel_p_margin=1e5))))
    assert o["stages"]["cooling"][0] == "fail"
    o = _state(dict(base, t1=dict(T1, perf=dict(separated=True))))
    assert o["stages"]["nozzle"][0] == "fail"

    # running shows over pass; not run before any result
    o = _state(dict(base, running=dict(structure=True)))
    assert o["stages"]["structure"][0] == "running"
    o = _state(dict(base, t1=None, t2=None, stress=None, ran={}))
    assert o["stages"]["combustion"][0] == "idle" and o["stages"]["structure"][0] == "idle"


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_tree_follows_final_md_order_and_no_stage_colour_in_chrome():
    t = subprocess.run([NODE, "-e", "const S=require(process.argv[1]);console.log(JSON.stringify([S.STAGES.map(s=>s.id),S.TREE.map(g=>g.kids.map(k=>k.label))]))", str(CAE / "js" / "state.js")], capture_output=True, text=True, encoding="utf-8")
    ids, kids = json.loads(t.stdout)
    assert ids == ["combustion", "nozzle", "material", "cooling", "structure", "injector", "feed", "igniter", "make", "vehicle", "extension"]
    assert len(kids) == len(ids) and all(len(k) >= 2 and len(set(k)) == len(k) for k in kids)
    cool = kids[3]          # inputs first, then results, then checks
    assert cool[:2] == ["Coolant", "Channels"] and cool.index("Channels") < cool.index("Steady result") < cool.index("Screens")
    css = (CAE / "css" / "cae.css").read_text(encoding="utf-8")
    assert "--mod" in css
    for sel in (".tree", ".tabs", ".menubar", ".ctx", ".dd", ".tb", ".prompt"):
        for rule in re.findall(re.escape(sel) + r"[^{}]*\{[^}]*\}", css):
            assert "var(--mod)" not in rule and "--a-" not in rule, rule
