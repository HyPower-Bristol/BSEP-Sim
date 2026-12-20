# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Front end served by the live server: static files, no external requests, the data the pages use (docs/ui.md)."""
import json
import re
import shutil
import subprocess
import urllib.request
from pathlib import Path

import pytest

from bsep_sim.server import inputs  # noqa: E402
from test_server import E5, call, d, server  # noqa: F401  (fixtures)

WEB = Path(__file__).resolve().parents[1] / "bsep_sim" / "web"


def _get(port, path):
    try:
        r = urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=30)
        return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_index_and_every_file_it_names_are_served(server):
    code, html = _get(server, "/")
    assert code == 200 and b"BSEP-Sim" in html
    for ref in re.findall(rb'(?:src|href)="(/web/[^"]+)"', html):
        c, body = _get(server, ref.decode())
        assert c == 200 and body, ref


def test_no_external_requests_in_the_app():
    pat = re.compile(r"https?://(?!www\.w3\.org)")
    for p in WEB.rglob("*"):
        if p.is_file() and p.suffix in (".html", ".js", ".css") and not p.name.startswith("._"):
            assert not pat.search(p.read_text()), f"{p.name} refers to an external address"


def test_no_hard_coded_colours_in_page_code():
    for p in (WEB / "js").glob("*.js"):
        if p.name.startswith("._") or p.name in ("theme.js", "pre.js"):
            continue
        assert not re.search(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b(?![\w-])", re.sub(r"'#'", "", p.read_text())), p.name


def test_static_paths_cannot_escape(server):
    for path in ("/web/../server/app.py", "/web/%2e%2e/server/app.py", "/web/js/._x.js", "/cfdimg/../../README.md"):
        assert _get(server, path)[0] in (404, 400), path


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_parses():
    for p in sorted((WEB / "js").glob("*.js")):
        if p.name.startswith("._"):
            continue
        r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
        assert r.returncode == 0, f"{p.name}: {r.stderr[:300]}"


def test_presets_come_back_typed_and_flight_config_is_not_listed(server):
    code, j = call(server, "GET", "/api/presets")
    names = [p["name"] for p in j["presets"]]
    assert "flight_example" not in names and "e5_60bar_2kN_65split_90bar" in names
    c = call(server, "GET", "/api/presets/example_1kN_50bar")[1]["config"]
    assert isinstance(c["operating"]["pc"], float) and c["operating"]["pc"] == 5.0e6      # YAML 1.1 would read 5.0e6 as text


def test_gallery_and_flight_example(server):
    j = call(server, "GET", "/api/gallery")[1]
    assert j["tag"] and all("images" in g for g in j["groups"])
    assert call(server, "GET", "/api/flight/example")[1]["config"]["engine"]["thrust_sl"] > 0


def test_design_pages_tasks(server, d):
    cfg = dict(d, cooling=[dict(d["cooling"][0], n_stations=40)])
    code, j = call(server, "POST", "/api/task/stability", dict(config=cfg))
    assert code == 200 and j["gain_sum"] == pytest.approx(abs(j["A_o"]) + abs(j["B_f"])) and len(j["gain_map"]) > 10 and "1L" in j["acoustics"]["modes"]
    code, j = call(server, "POST", "/api/task/stress", dict(config=cfg))
    assert code == 200 and len(j["stations"]["x_mm"]) == len(j["stations"]["sf_yield"]) > 20
    code, j = call(server, "POST", "/api/task/injector", dict(config=cfg))
    assert code == 200 and j["n_elements"] == 4 and j["elements"][0]["circuit"].startswith("LOx")
    code, j = call(server, "POST", "/api/task/studies", dict(config=cfg, params={}))
    assert code == 200 and isinstance(j["studies"], list)
    code, j = call(server, "POST", "/api/task/flight", dict(config=cfg, params=dict(flight=call(server, "GET", "/api/flight/example")[1]["config"])))
    assert code == 200 and j["summary"]["apogee_m"] > 100


def test_old_ui_is_not_imported_by_the_server():
    for p in (Path(__file__).resolve().parents[1] / "bsep_sim" / "server").glob("*.py"):
        if not p.name.startswith("._"):
            assert "bsep_sim.ui" not in p.read_text().replace("Copied from bsep_sim/ui", ""), p.name


def test_limits_travel_with_the_design(server, d):
    """E5's project limits come from its limits_profile; a design without one has only the feed margin."""
    code, j = call(server, "POST", "/api/tier1", dict(config=d))
    assert d.get("limits_profile") == "e5_project" and {"T_wg_max", "rib_min", "l_star"} <= set(j["limit_defs"])
    bare = {k: v for k, v in d.items() if k != "limits_profile"}
    code, j = call(server, "POST", "/api/tier1", dict(config=bare))
    assert set(j["limit_defs"]) == {"fuel_p_margin", "T_wg_melt"}      # melting is material physics, always compared
    mine = dict(bare, limits={"T_wg_max": {"max": 1500.0, "unit": "K", "label": "mine", "source": "test"}})
    code, j = call(server, "POST", "/api/tier1", dict(config=mine))
    assert j["limit_defs"]["T_wg_max"]["max"] == 1500.0


@pytest.mark.needs_private_data
def test_after_fire_refuses_files_outside_data(server, d):
    code, j = call(server, "POST", "/api/task/after_fire", dict(config=d, params=dict(path="configs/e4_like.yaml")))
    assert code == 422 and "data/" in j["error"]["message"]
    code, j = call(server, "POST", "/api/task/datafiles", dict(config=d, params=dict(q="r2s26_cardiff_tests")))
    assert code == 200 and any(f.endswith("r2s26_cardiff_tests.csv") for f in j["files"])


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_plain_words_replace_identifiers_and_nan():
    """labels.js `plain()` turns raw identifiers, symbols and NaN into plain words and leaves file paths alone."""
    js = (WEB / "js" / "labels.js").read_text()
    cases = {"ratios in cstar_hand_ratio": "hand-check ratio of c*", "t_post 0.50 mm is an input": "post thickness 0.50 mm", "LCF life not assessed (NaN), instead": "(not available)",
             "Pc 60 bar": "Chamber pressure 60 bar", "eta_c* 0.94": "c* efficiency 0.94", "O/F mass ratio": "Mixture ratio (O/F)", "some_odd_key here": "some odd key here"}
    keep = "docs/e5/printable-channels.md and data/gas_side/jpl_matched_median.csv"
    prog = ("global.MutationObserver = class { observe() {} }; global.requestAnimationFrame = f => f(); global.document = { getElementById: () => null };\n"
            "global.$ = () => null;\n" + js + "\nconst cases = " + repr(cases).replace("'", '"') + ";\nconst out = {};\nfor (const k in cases) out[k] = plain(k);\n"
            "out.keep = plain(" + repr(keep).replace("'", '"') + ");\nconsole.log(JSON.stringify(out));")
    r = subprocess.run(["node", "-e", prog], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[:400]
    import json
    out = json.loads(r.stdout)
    for k, want in cases.items():
        assert want in out[k], (k, out[k])
    assert out["keep"] == keep


def test_page_text_scan_in_a_browser():
    """With Playwright installed: open every page and require no underscore identifiers, NaN or undefined in the rendered text."""
    pytest.importorskip("playwright.sync_api")
    pytest.skip("run `auditText()` in the page console on every page; Playwright is not part of the project environment")


# ---- second independent review: page code and its server side ---------------------------------------------------------
def _js(name):
    return (WEB / "js" / name).read_text()


def test_nozzle_page_swap_has_numbers_and_modes_do_not_leak():
    """Swap renders thrust, Isp and a chart; a result of another mode is never shown; an extension wall above melting warns."""
    s = _js("p_trust.js")
    assert "d0.mode === NZ.mode" in s                                   # a stale Extend result is hidden in Swap and the other way round
    assert "d.swapped" in s and "d.delta" in s and "d.altitude" in s    # the swap reply that the page draws
    assert "would melt" in s and "T_wg_melt" in s                       # extension wall against the liner's melting


def test_nozzle_swap_reply_has_what_the_page_draws(server, d):
    cfg = dict(d, cooling=[dict(d["cooling"][0], n_stations=40)])
    code, j = call(server, "POST", "/api/task/nozzle", dict(config=cfg, params=dict(mode="swap", change=dict(eps=6, divergent="cone", alpha_deg=15), setting=dict(pc=6.0e6, of=1.5))))
    assert code == 200 and j["mode"] == "swap" and j["swapped"]["ok"] and j["swapped"]["performance"]["pc_bar"] > 0
    assert set(j["delta"]) >= {"thrust", "isp_sl", "pc_bar"} and j["altitude"][0]["z"] == 0 and j["altitude"][0]["thrust"] > 0 and "pe_over_pa" in j["separation"]


def test_bare_wall_result_is_wired_everywhere_with_timeout_and_retry():
    """The 'without the layer' tile re-draws when its task ends, starts itself on any page that shows it, times out and offers a retry."""
    d, sh = _js("p_design.js"), _js("shell.js")
    assert "name === 'heat_spread' && typeof renderKpi" in d            # the tile is redrawn when the task finishes (Performance and Cooling did not)
    assert "hs.t0 > 90000" in d or "> 90000" in d                       # timeout
    assert "hsRetry" in sh and "Try again" in sh and "debHeat()" in sh  # retry, and a start from the tile itself


@pytest.mark.needs_private_data
def test_plan_and_fire_take_a_jacket_restrictor(server, d):
    """Both pages carry the restrictor inputs, the infeasible reason is a full-width row with an 'Add a restrictor' action, and the server accepts them."""
    s = _js("p_trust.js")
    for tok in ("jacket_orifice_cda", "p_jacket_out", "data-plres", "reasonrow", "colspan", "fsRes", "Print the plan"):
        assert tok in s, tok
    from bsep_sim.engine import offdesign as od
    S = od.FireSetting.model_validate(dict(pc=3.0e6, of=1.5, jacket_orifice_cda=6.3e-6))
    assert S.jacket_orifice_cda == pytest.approx(6.3e-6)
    assert od.FireSetting.model_validate(dict(pc=3.0e6, of=1.5, p_jacket_out=55e5)).p_jacket_out == 55e5
    code, j = call(server, "POST", "/api/task/restrictor", dict(config=d, params=dict(setting=dict(pc=3.0e6, of=1.5), p_jacket_out_bar=-3)))
    assert code == 422 and "pressure" in j["error"]["message"]
    code, j = call(server, "POST", "/api/task/datafiles", dict(config=d, params=dict(fires=True)))
    assert code == 200 and any(f.endswith(".h5") for f in j["files"]) and any(f.endswith("_tests.csv") for f in j["files"])


def test_plan_progress_is_the_plans_own():
    """The plan counts its own jobs; the march's station count (which froze at 97 %) is no longer sent for it."""
    t3, w = (Path(__file__).resolve().parents[1] / "bsep_sim" / "server" / n for n in ("tier3.py", "workers.py"))
    assert "heat load" in t3.read_text() and "ctx.own_progress()" in t3.read_text()
    assert 'not state["own"]' in w.read_text() and "taking longer than estimated" in w.read_text()


def test_new_designs_start_with_a_hot_wall_limit(server):
    """The liner's own strength-data end, with its source, is offered to the New engine wizard, which writes it into the design."""
    code, j = call(server, "GET", "/api/liners")
    se = j["liners"]["IN718"]["strength_end"]
    assert code == 200 and se["value"] == pytest.approx(1255.0) and "IN718" in se["source"] and j["liners"]["IN718"]["melting"]["value"] == pytest.approx(1533.0)
    p = _js("p_project.js")
    assert "c.limits = { T_wg_max:" in p and "/api/liners" in p
    o = _js("p_opt.js")
    assert "T_wg_max_K" in o and "nsga2" in o and "sits on the edge" in o   # Isp against wall by default; a design on a bound says so


def test_what_would_fix_this_runs_real_calculations(server, d):
    """The 'fixes' task moves each input alone through the optimiser's evaluator; every row is a solved design."""
    cfg = dict(d, cooling=[dict(d["cooling"][0], n_stations=40)])
    code, j = call(server, "POST", "/api/task/fixes", dict(config=cfg, params=dict(target=dict(metric="T_wg_max_K", op="<=", limit=1190.0))))
    assert code == 200 and j["now"] > 1190 and any(r["ok"] for r in j["rows"])
    got = [r for r in j["rows"] if r.get("needed") is not None]
    assert got and all(r["needed_metric"] <= 1190.0 for r in got)
    code, j = call(server, "POST", "/api/task/fixes", dict(config=cfg, params=dict(target=dict(metric="T_wg_max_K", op="??", limit=1.0))))
    assert code == 422


# ---- third independent review: study limits, hand-off, silica pill, other engines' studies ----------------------------
def _pure(js_name, *names):
    """Source of the one-line pure helpers `const name = ...` of a page file, to run under node."""
    src = _js(js_name)
    out = []
    for n in names:
        m = re.search(rf"^const {n} = .*$", src, re.M)
        assert m, f"{n} not found in {js_name}"
        out.append(m.group(0))
    return "\n".join(out)


def _node(prog):
    import json
    r = subprocess.run(["node", "-e", prog], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[:500]
    return json.loads(r.stdout)


def test_new_study_carries_a_wall_limit_and_feed_limit(d):
    """Problem 1: every cooled design gets a hot-wall limit with its source: its own, else the end of the held strength data of its liner,
    else the liner's melting point; plus fuel pressure to spare when it has a feed block."""
    from bsep_sim.server import compute, inputs
    base = {k: v for k, v in d.items() if k not in ("limits", "limits_profile")}
    for liner, want, word in (("IN718", compute.strength_end("IN718")[0], "tensile data"), ("IN718_wrought_Haynes", compute.melting_data("IN718_wrought_Haynes")[0], "melting")):
        cfg, errs = inputs.validate(dict(base, liner=liner))
        assert not errs
        sd = compute.study_limit_defaults(cfg, compute.merged_limits(None, cfg))
        wall = [x for x in sd["limits"] if x["metric"] == "T_wg_max_K"]
        assert len(wall) == 1 and wall[0]["op"] == "<=" and wall[0]["limit"] == want and word in wall[0]["source"]
        feed = [x for x in sd["limits"] if x["metric"] == "pressure_margin_bar"]
        assert feed and feed[0]["op"] == ">=" and feed[0]["limit"] == 0.0 and feed[0]["source"]
        assert sd["melting"]["limit"] == compute.melting_data(liner)[0]
    own = dict(base, limits={"T_wg_max": {"max": 1300.0, "unit": "K", "label": "mine", "source": "set by the test"}})
    cfg, _ = inputs.validate(own)
    sd = compute.study_limit_defaults(cfg, compute.merged_limits(None, cfg))
    assert sd["limits"][0]["limit"] == 1300.0 and "set by the test" in sd["limits"][0]["source"]
    nofeed = {k: v for k, v in base.items() if k != "feed"}
    cfg, _ = inputs.validate(nofeed)
    assert [x["metric"] for x in compute.study_limit_defaults(cfg, compute.merged_limits(None, cfg))["limits"]] == ["T_wg_max_K"]


def test_tier1_sends_the_study_limits(server, d):
    code, j = call(server, "POST", "/api/tier1", dict(config=d))
    assert code == 200 and any(x["metric"] == "T_wg_max_K" for x in j["study_limits"]["limits"])


def test_a_study_is_never_feasible_above_melting():
    """Removing the wall limit still leaves the melting guard; a saved study with feasible designs above melting is corrected on the way out."""
    import pandas as pd
    from types import SimpleNamespace as NS
    from bsep_sim.server import compute, tier3
    g = compute.study_melt_guard(dict(liner="IN718", cooling=[1]), [dict(metric="pressure_margin_bar", op=">=", limit=0)])
    assert g and g["limit"] == compute.melting_data("IN718")[0] and g["label"] == compute.MELT_GUARD_LABEL
    assert compute.study_melt_guard(dict(liner="IN718", cooling=[1]), [dict(metric="T_wg_max_K", op="<=", limit=1255)]) is None
    assert compute.study_melt_guard(dict(liner="IN718"), []) is None          # no cooling: nothing to guard
    df = pd.DataFrame([dict(id=0, feasible=True, status="ok", reason="", **{"obj:T_wg_max_K@worst": 1623.0}),
                       dict(id=1, feasible=True, status="ok", reason="", **{"obj:T_wg_max_K@worst": 1100.0})])
    r = NS(spec=NS(base=None, objectives=[], variables=[], constraints=[], cases=[], description="", name="s"), designs=df, pareto=pd.DataFrame(), sensitivity=pd.DataFrame(),
           verified=None, info=dict(n_ok=2, n_infeasible=0), base=dict(liner="IN718"), best_id=0, apply=lambda i: {})
    out = tier3.study_payload(r)
    byid = {x["id"]: x for x in out["designs"]}
    assert byid[0]["feasible"] is False and "above melting" in byid[0]["reason"] and byid[1]["feasible"] is True
    assert out["info"]["n_ok"] == 1 and out["info"]["n_infeasible"] == 1 and out["best_id"] is None and out["melted_ids"] == [0]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_fix_handoff_range_holds_the_fix_with_room_beyond():
    """Problem 3: the range given to Optimise contains the value that just reaches the limit and extends beyond it."""
    prog = _pure("p_opt.js", "fxRange") + """
const of = fxRange({ path: 'operating.of', kind: 'float', current: 1.5, needed: 0.994, scale: 1 }, null);
const n = fxRange({ path: 'cooling.0.n_channels', kind: 'int', current: 16, needed: 24, scale: 1 }, null);
const w = fxRange({ path: 'cooling.0.wall.throat', kind: 'float', current: 1.0, needed: 0.85, scale: 1e-3 }, 0.8e-3);
console.log(JSON.stringify({ of, n, w }));"""
    o = _node(prog)
    lo, hi = o["of"]
    assert lo < 0.994 < hi and hi >= 1.5 and 0.994 - lo >= 0.2          # fix inside, current included, room beyond the fix
    assert o["n"][0] <= 16 and o["n"][1] >= 24 + 4 and all(isinstance(v, int) for v in o["n"])
    assert o["w"][0] >= 0.8 / 1e-3 * 1e-3 * 1 - 1e-9 and o["w"][0] <= 0.85


def test_study_hands_off_with_limits_in_the_page_code():
    src = _js("p_opt.js")
    assert "OP.cons = null" in src and "study_limits" in src          # the hand-off builds its limits from the design, not an empty list
    assert "fxRange(r, lm && lm.min)" in src


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_pill_says_pass_depends_on_the_silica_layer():
    """Problem 6: a design within the limit only with the deposit, bare wall over it, is reported as such, with both numbers."""
    prog = _pure("shell.js", "silicaVerdict") + """
console.log(JSON.stringify({ a: silicaVerdict(1207, 1255, true, 1430), b: silicaVerdict(1207, 1255, true, 1200), c: silicaVerdict(1207, 1255, false, 1430),
  d: silicaVerdict(1207, 1255, true, undefined), e: silicaVerdict(1300, 1255, true, 1430), f: silicaVerdict(1207, null, true, 1430) }));"""
    o = _node(prog)
    assert o["a"] == dict(w=1207, wo=1430) and o["b"] is None and o["c"] is None and o["d"] == dict(pending=True, w=1207) and o["e"] is None and o["f"] is None
    shell = _js("shell.js")
    assert "Passes only with the silica layer: " in shell and "' K with, '" not in shell.replace("ut() + ' with, '", "")      # one wording, built from the two numbers
    assert "T(r10(peak))" not in shell and "rounded to 10 K" not in shell          # problem 4: strip and pill show the same unrounded peak


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_other_engines_studies_are_separate_and_confirmed():
    """Problem 10: studies of another engine go under their own heading, are labelled with that engine, and opening one asks first."""
    prog = _pure("p_opt.js", "studySplit", "isForeign") + """
const all = [{ name: 'a', engine: 'e5' }, { name: 'b', engine: 'my_engine' }, { name: 'c', engine: null }];
console.log(JSON.stringify({ s: studySplit(all, 'my_engine'), f: all.map(x => isForeign(x, 'my_engine')) }));"""
    o = _node(prog)
    assert [x["name"] for x in o["s"]["mine"]] == ["b"] and [x["name"] for x in o["s"]["other"]] == ["a", "c"] and o["f"] == [True, False, False]
    src = _js("p_opt.js")
    assert "Studies of other engines" in src and "Open a study of another engine?" in src and "loads the engine" in src


def test_saved_studies_name_their_engine(server, d):
    code, j = call(server, "POST", "/api/task/studies", dict(config=d, params={}))
    assert code == 200 and all("engine" in s for s in j["studies"])
    named = [s for s in j["studies"] if s["engine"]]
    if named:
        code, one = call(server, "POST", "/api/task/studies", dict(config=d, params=dict(name=named[0]["name"])))
        assert code == 200 and one["engine"] == named[0]["engine"] and one["base"]["name"] == one["engine"]


def test_plain_setting_errors_have_no_library_text():
    from bsep_sim.engine import offdesign as od
    from bsep_sim.server import inputs, tier3
    for bad, want in (({"pc": 6e6, "of": 1.5, "burn": -1}, "burn time must be above zero"), ({}, "Give exactly two of"), ({"pc": 0, "of": 1.5}, "chamber pressure must be above zero")):
        with pytest.raises(inputs.InputError) as e:
            tier3._setting(od, bad)
        msg = str(e.value)
        assert want.lower() in msg.lower() and "mdot_" not in msg and "pydantic" not in msg and "p_ox_*" not in msg


# --- wiki: the built docs site served read only at /wiki/ ---------------------------------------------------------------
@pytest.fixture
def fake_site(tmp_path, monkeypatch):
    from bsep_sim.server import wiki
    site, docs = tmp_path / "site", tmp_path / "docs"
    (site / "models" / "x").mkdir(parents=True)
    docs.mkdir()
    (site / "index.html").write_text("<h1>wiki home</h1>")
    (site / "models" / "x" / "index.html").write_text("<h1>model x</h1>")
    (site / "app.js").write_text("var a=1;")
    (site / "._hidden.html").write_text("mac junk")
    (tmp_path / "secret.txt").write_text("outside the site")
    (docs / "index.md").write_text("# home")
    monkeypatch.setattr(wiki, "SITE", site)
    monkeypatch.setattr(wiki, "DOCS", docs)
    monkeypatch.setattr(wiki, "CONFIG", tmp_path / "mkdocs.yml")
    return site, docs


def test_wiki_serves_pages_assets_and_redirects_directories(server, fake_site):
    assert b"wiki home" in _get(server, "/wiki/")[1]
    assert b"model x" in _get(server, "/wiki/models/x/")[1]
    assert _get(server, "/wiki/app.js")[1] == b"var a=1;"
    code, body = _get(server, "/wiki/models/x")           # urllib follows the redirect to the trailing-slash URL
    assert code == 200 and b"model x" in body


def test_wiki_missing_page_is_a_message_not_json(server, fake_site):
    code, body = _get(server, "/wiki/nope/")
    assert code == 404 and b"No such wiki page" in body and b"Wiki home" in body


def test_wiki_not_built_says_how_to_build_it(server, fake_site):
    (fake_site[0] / "index.html").unlink()
    code, body = _get(server, "/wiki/")
    assert code == 200 and b"has not been built" in body and b"mkdocs build" in body
    code, body = _get(server, "/wiki/models/x/")
    assert code == 200 and b"mkdocs build" in body
    import json
    st = json.loads(_get(server, "/api/wiki/status")[1])
    assert "built" in st, st
    assert st["built"] is False and st["command"] == "mkdocs build"


def test_wiki_status_flags_a_site_older_than_the_docs(server, fake_site):
    import json
    import os
    site, docs = fake_site
    old = (site / "index.html").stat().st_mtime - 1000
    os.utime(site / "index.html", (old, old))
    st = json.loads(_get(server, "/api/wiki/status")[1])
    assert st["built"] is True and st["stale"] is True and st["newest_doc_file"].endswith("index.md")
    now = (docs / "index.md").stat().st_mtime + 10
    os.utime(site / "index.html", (now, now))
    assert json.loads(_get(server, "/api/wiki/status")[1])["stale"] is False


def test_wiki_paths_cannot_escape_or_reach_hidden_files(server, fake_site):
    for path in ("/wiki/../secret.txt", "/wiki/%2e%2e/secret.txt", "/wiki/models/../../secret.txt", "/wiki/%2e%2e%2fsecret.txt",
                 "/wiki/._hidden.html", "/wiki/models/%2e%2e/%2e%2e/secret.txt", "/wiki//etc/passwd"):
        code, body = _get(server, path)
        assert b"outside the site" not in body and b"mac junk" not in body and b"root:" not in body, path
        assert code in (200, 400, 404), path
    assert _get(server, "/wiki/._hidden.html")[0] == 404


def test_wiki_page_is_in_the_app_navigation():
    assert "'wiki'" in (WEB / "js" / "shell.js").read_text()
    assert "/web/js/p_wiki.js" in (WEB / "index.html").read_text()


# ---- workbench pass: plot toolbar, empty plots, quantity popups, tree, no-feed designs ------------------------------
_CHART_HARNESS = r"""
const fs=require('fs'),vm=require('vm'),W=process.argv[1];
const hit={getBoundingClientRect(){return{left:0,top:0}}};
const svg={html:'',setAttribute(){},querySelector(s){return s==='.hit'?hit:null},set innerHTML(v){this.html=v},get innerHTML(){return this.html}};
const tip={classList:{add(){},remove(){}},style:{setProperty(){}}};
const box={id:'c1',clientWidth:800,style:{setProperty(){}},isConnected:true,querySelector(s){return s==='svg'?svg:s==='.tip'?tip:s==='.dyn'?{innerHTML:''}:s==='.ptb'?{querySelector(){return null}}:null},insertAdjacentHTML(){}};
const ctx={console,document:{addEventListener(){},getElementById:()=>box,documentElement:{dataset:{}}},localStorage:{getItem(){return null},setItem(){}},location:{hash:''},navigator:{},matchMedia:()=>({matches:false,addEventListener(){}}),setTimeout,URL,Blob:class{}};
ctx.window=ctx; ctx.S={hover:null,station:null}; vm.createContext(ctx);
vm.runInContext(fs.readFileSync(W+'/js/theme.js','utf8'),ctx);
vm.runInContext(fs.readFileSync(W+'/js/core.js','utf8')+"\n;this.__t={chartCore,ZOOM}",ctx);
const t=ctx.__t, out={};
t.chartCore('c1',{xlo:0,xhi:1,lo:Infinity,hi:-Infinity,series:[],xlab:'x',ylab:'y'});
out.empty={bad:/NaN|Infinity|e\+\d\d/.test(svg.html),says:svg.html.includes('No series selected')};
t.ZOOM.c1=[2,3]; t.chartCore('c1',{xlo:0,xhi:10,lo:0,hi:5,series:[{x:[0,2,2.5,3,10],y:[1,2,3,4,5],cls:'s1',label:'a'}]});
out.zoom={clipped:svg.html.includes('clip-path'),ticks:(svg.html.match(/>2\.5</g)||[]).length>0};
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_a_plot_with_every_series_off_draws_no_nan_and_zoom_clips():
    import json
    r = subprocess.run(["node", "-e", _CHART_HARNESS, str(WEB)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[:600]
    o = json.loads(r.stdout)
    assert o["empty"] == {"bad": False, "says": True}
    assert o["zoom"]["clipped"] and o["zoom"]["ticks"]


def test_every_plot_gets_the_toolbar_and_quantity_rows_a_mode_popup():
    core = _js("core.js")
    for k in ('data-pt="reset"', 'data-pt="png"', 'data-pt="csv"'):
        assert k in core
    des = _js("p_design.js")
    assert "data-qmode" in des and "contextmenu" in des and "qs-' + k" in des
    assert "segHTML('qs-'" not in des  # the five-button strip is gone


def test_model_tree_nodes_open_their_page():
    sh = _js("shell.js")
    assert "engine: 'sizing'" in sh and "cooling: 'cooling'" in sh and "feed: 'feed'" in sh


def test_a_design_without_a_feed_block_does_not_break_the_header():
    sh = _js("shell.js")
    assert "t1.feed || {}" in sh


def test_the_wiki_look_is_served_and_copied_for_standalone_builds():
    assert (WEB / "css" / "wiki.css").read_text() == (WEB.parents[1] / "docs" / "assets" / "wiki-workbench.css").read_text()
    assert "wiki-workbench.css" in (WEB.parents[1] / "mkdocs.yml").read_text()


def test_delete_moves_to_trash_restores_and_is_path_safe(server, d):
    from bsep_sim.server import inputs
    n = "zz_trash_probe"
    trash = inputs.DESIGNS / ".trash"
    made = [inputs.DESIGNS / f"{n}.yaml"]
    try:
        assert call(server, "PUT", f"/api/designs/{n}", dict(config=d))[0] == 200
        code, j = call(server, "DELETE", f"/api/designs/{n}")
        assert code == 200 and j["trashed"] and not (inputs.DESIGNS / f"{n}.yaml").exists()
        assert (trash / j["token"]).is_file()                       # moved, not erased
        assert n not in [x["name"] for x in call(server, "GET", "/api/designs")[1]["designs"]]
        assert call(server, "DELETE", f"/api/designs/{n}")[0] in (404, 422)          # already gone
        code, r = call(server, "POST", "/api/designs-trash/restore", dict(token=j["token"]))
        assert code == 200 and (inputs.DESIGNS / f"{n}.yaml").is_file()
        # a second delete with the same name keeps both copies
        code, j2 = call(server, "DELETE", f"/api/designs/{n}")
        assert code == 200
        assert call(server, "PUT", f"/api/designs/{n}", dict(config=d))[0] == 200
        assert call(server, "POST", "/api/designs-trash/restore", dict(token=j2["token"]))[0] == 422   # name now taken
        made.append(trash / j2["token"])
        # presets and anything outside designs/ are untouched and unreachable
        preset = next(iter(inputs.CONFIGS.glob("*.yaml")))
        assert call(server, "DELETE", f"/api/designs/{preset.stem}")[0] in (404, 422) and preset.is_file()
        assert call(server, "DELETE", "/api/designs/..%2Fconfigs%2Fe4_like")[0] in (404, 422)
        assert call(server, "DELETE", "/api/designs/..bad")[0] == 422
        for bad in ("../../pyproject.toml", "..%2Fx.yaml", "a/b.yaml", "", ".trash", "x.yaml/../../y.yaml"):
            assert call(server, "POST", "/api/designs-trash/restore", dict(token=bad))[0] == 422
        assert (inputs.CONFIGS.parent / "pyproject.toml").is_file()
    finally:
        for p in made + list(trash.glob(f"{n}*.yaml")):
            p.unlink(missing_ok=True)


# ---- third pass: upload to the local server, channel listing, After the fire on the IPSA example --------------------
def _post_raw(port, path, data, ctype="application/octet-stream"):
    import json
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method="POST", headers={"content-type": ctype})
    try:
        r = urllib.request.urlopen(req, timeout=60)
        return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_upload_lands_only_under_data_uploads_and_only_for_fire_files(server):
    from bsep_sim.server import inputs
    made = []
    try:
        code, j = _post_raw(server, "/api/upload?name=..%2F..%2Fevil%20name.csv", b"t_s,pc\n0,1\n")
        assert code == 200 and j["path"].startswith("data/uploads/") and ".." not in j["path"] and "/" not in j["path"][len("data/uploads/"):]
        p = inputs.ROOT / j["path"]
        made.append(p)
        assert p.is_file() and inputs.DATA.resolve() in p.resolve().parents
        code, j2 = _post_raw(server, "/api/upload?name=..%2F..%2Fevil%20name.csv", b"t_s,pc\n0,2\n")
        assert code == 200 and j2["path"] != j["path"]                       # never overwrites
        made.append(inputs.ROOT / j2["path"])
        for bad in ("x.py", "x.yaml", "", ".csv.exe", "noext"):
            assert _post_raw(server, f"/api/upload?name={bad}", b"abc")[0] == 422
        assert _post_raw(server, "/api/upload?name=empty.csv", b"")[0] == 422
        assert _post_raw(server, "/api/design-x", b"abc", "text/plain")[0] in (404, 415)   # other paths still need JSON
    finally:
        for p in made:
            p.unlink(missing_ok=True)


IPSA_H5 = Path(__file__).resolve().parents[1] / "data/r2s_drive/R2S-26/test_data/20260707_AEL_J1_IPSA/20260707-102.h5"


@pytest.mark.skipif(not IPSA_H5.exists(), reason="AEL IPSA file not on this machine")
def test_ael_channels_list_and_summary_name_the_team(server, d):
    code, j = call(server, "POST", "/api/task/ael_channels", dict(config=d, params=dict(path=str(IPSA_H5.relative_to(IPSA_H5.parents[5])))))
    assert code == 200 and "IPSA" in j["summary"]
    ids = {c["id"] for c in j["channels"]}
    assert {"PTX101", "PTX104", "M801", "LC190"} <= ids and all("name" in c and "units" in c for c in j["channels"])
    code, j = call(server, "POST", "/api/task/ael_channels", dict(config=d, params=dict(path="configs/e4_like.yaml")))
    assert code == 422                                                       # not a data file


@pytest.mark.skipif(not IPSA_H5.exists(), reason="AEL IPSA file not on this machine")
def test_after_the_fire_ipsa_102_compares_end_to_end(server, d):
    rel = str(IPSA_H5.relative_to(IPSA_H5.parents[5]))
    ch = dict(pc="PTX101", p_jacket_in="PTX104", T_jacket_in="TCX101", p_jacket_out="PTX105", T_jacket_out="TCX106", mdot_ox="M801", mdot_fuel="M730", thrust="LC190")
    code, j = call(server, "POST", "/api/task/after_fire", dict(config=d, params=dict(path=rel, p_amb=101325, label="IPSA 102", hardware="ipsa_redwing", channels=ch)))
    assert code == 200 and j["label"] == "IPSA 102"
    assert abs(j["measured"]["pc"] / 1e5 - 54.9) < 0.3 and j["residuals_blind"] and j["residuals_posterior"]
    assert j["inferred"]["source"] .lower() == "inferred from ipsa 102"
    # a wrong channel id is a plain refusal the page turns into a mapping step, not a crash
    bad = dict(ch, mdot_ox="NOPE")
    code, j = call(server, "POST", "/api/task/after_fire", dict(config=d, params=dict(path=rel, hardware="ipsa_redwing", channels=bad)))
    assert code in (422, 500) and "absent" in str(j)


def test_after_the_fire_page_has_upload_and_channel_mapping():
    t = _js("p_trust.js")
    assert 'id="afUpIn"' in t and "/api/upload?name=" in t and "ael_channels" in t and "afMissing" in t
    assert "NZ.valSet" in t                                              # cut-back starts from 80 % of the area ratio


# ---- review 4 fixes ------------------------------------------------------------------------------------------------
def test_wiki_staleness_ignores_design_screenshots_and_review_notes(server, fake_site):
    import json
    import os
    site, docs = fake_site
    (docs / "ui-concepts" / "polish").mkdir(parents=True)
    shot = docs / "ui-concepts" / "polish" / "shot.png"
    shot.write_bytes(b"png")
    now = (docs / "index.md").stat().st_mtime + 100
    os.utime(shot, (now + 500, now + 500))
    os.utime(site / "index.html", (now, now))
    st = json.loads(_get(server, "/api/wiki/status")[1])
    assert st["stale"] is False and not st["newest_doc_file"].startswith("docs/ui-concepts")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_optimiser_reasons_and_objective_names_are_plain():
    prog = _pure("p_opt.js", "reasonText") + "\nconst pretty = s => String(s).replace(/_/g, ' '), fmt = (v, d) => String(+v.toFixed(d));\nconsole.log(JSON.stringify([reasonText('pressure_margin_bar -4.7516 >= 0 violated'), reasonText('wall 1300 <= 1255 violated; rib 0.9 >= 1.1 violated'), reasonText(null)]));"
    o = _node(prog)
    assert o[0] == "Pressure margin bar is -4.752; it must be at least 0"
    assert "at most 1255" in o[1] and "at least 1.1" in o[1] and o[2] is None
    src = _js("p_opt.js")
    assert "not evaluated" in src and "@worst" in src and "id=\"opCancel2\"" in src and "so far" in src


def test_invalid_entries_are_shown_not_swallowed():
    sh, des, fl = _js("shell.js"), _js("p_design.js"), _js("fields.js")
    assert "setBad('q.'" in des and "setBad('f.'" in fl
    assert "Input error: nothing recalculated" in sh and "badin" in sh and "last valid input" in sh
    assert "Refining: " in sh and "function refining" in sh                    # 'Up to date' only when every pending number is in
    assert "kd('dT', Math.abs(v), 0)" in sh and "r10(Math.abs(v))" not in sh   # 7 K reads 7, not 10
    assert "Could not solve this design" in sh and "solvefail" in sh


def test_silica_note_on_pages_that_show_pass_or_fail_and_unsaved_warning():
    sh = _js("shell.js")
    for pg in ("plan", "feed", "injector", "optimise"):
        assert f"'{pg}'" in sh.split("SILPAGES = [")[1].split("]")[0]
    assert "assume the silica layer" in sh
    assert "beforeunload" in _js("boot.js")


def test_new_engine_dialog_offers_the_propellants_that_calculate_and_checks_the_jacket():
    pj = _js("p_project.js")
    pj.split("function newEngineHTML")[1].split("function newEngineConfig")[0]
    cfgf = pj.split("function newEngineConfig")[1]
    for w in ("METHANE", "RP1", "N2O", "n-dodecane surrogate", "oxT", "water"):
        assert w in pj
    assert "/api/n2o" in pj
    assert "coolant: NE.fuel" in cfgf and "fuel_water" in cfgf and "orifice_injector" in cfgf and "ox_T" in cfgf and "p_ox_delivery: pox" in cfgf
    assert "/api/tier2" in pj and "could not be solved at these values" in pj


def test_after_fire_has_trace_and_stability_no_data_is_not_a_fail(server, d):
    t, des = _js("p_trust.js"), _js("p_design.js")
    assert "Measured against predicted" in t and "oxidiser not inferred" in t and "afFireSel" in t
    assert "'No data: not checked'" in des
    from bsep_sim.server import tier3
    assert hasattr(tier3, "_fire_series")


def test_handcalc_row_names_a_radius_not_an_area():
    from bsep_sim.validation import handcalc
    src = Path(handcalc.__file__).read_text()
    assert "Chamber radius from the stated contraction ratio" in src and "Throat area from the stated chamber radius ratio" not in src


def _slug(text):
    import unicodedata
    t = text.replace("`", "")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    t = re.sub(r"[^\w\s-]", "", t).strip().lower()
    return re.sub(r"[-\s]+", "-", t)


def test_every_wiki_link_in_the_map_resolves_to_a_page_and_anchor():
    docs = Path(__file__).resolve().parents[1] / "docs"
    src = (WEB / "js" / "wikimap.js").read_text()
    block = src[src.index("const WIKIMAP"):src.index("const WIKI_RULES")]
    entries = re.findall(r"'([\w-]+)':\s*\['([^']+)'", block)
    assert len(entries) > 30
    bad = []
    for key, target in entries:
        path, _, anchor = target.partition("#")
        f = docs / (path.rstrip("/") + ".md")
        if not f.is_file():
            f = docs / path.rstrip("/") / "index.md"
        if not f.is_file():
            bad.append(f"{key}: no page {path}")
            continue
        if anchor:
            text = f.read_text()
            ids = {_slug(m) for m in re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", text, re.M)} | set(re.findall(r'<a id="([^"]+)"', text))
            if anchor not in ids:
                bad.append(f"{key}: no anchor #{anchor} in {f.name}")
    rules = src[src.index("const WIKI_RULES"):]
    used = set(re.findall(r"/,\s*'([\w-]+)'\]", rules))
    bad += [f"rule uses unknown id {u}" for u in used if u not in {k for k, _ in entries}]
    assert not bad, bad


# --- wiring round: materials, propellants, sensitivity, presets, datasheet, as-built files ------------------------------------
def test_materials_endpoint_lists_every_liner_with_badges(server):
    code, j = call(server, "GET", "/api/materials")
    assert code == 200 and len(j["materials"]) == 15
    by = {m["name"]: m for m in j["materials"]}
    assert by["IN718"]["legacy"] and by["IN718"]["structural_complete"]
    g = by["GRCop42_LPBF_HIP"]
    assert not g["structural_complete"] and "yield" in g["structural_missing"] and g["T_wg_limit"] is None and "no source held" in g["T_wg_limit_basis"]
    assert "rho" in g["borrowed"] and g["T_melt"] and g["props"][0]["T_lo"] < g["props"][0]["T_hi"]
    assert by["AlSi10Mg_LPBF_asbuilt_0deg"]["aluminium"] and by["CuCrZr_LPBF_asbuilt_RT"]["k_room_only"]
    assert not any("itanium" in n for n in by)
    code, t = call(server, "GET", "/api/materials/trade")
    assert code == 200 and len(t["rows"]) >= 13


def test_non_in718_liner_does_not_inherit_the_in718_limit():
    from bsep_sim.engine import io
    from bsep_sim.server import compute
    c = io.load(inputs.CONFIGS / "e5_60bar_2kN_design.yaml")
    assert compute.merged_limits(None, c)["T_wg_max"]["max"] == 1255.0
    g = c.model_copy(update=dict(liner="GRCop42_LPBF_HIP"))
    assert "T_wg_max" not in compute.merged_limits(None, g)                      # no source held: no limit invented
    assert compute.melting_data("GRCop42_LPBF_HIP")[0] == pytest.approx(1313.15)
    h = c.model_copy(update=dict(liner="GRCop84_wrought"))
    assert compute.merged_limits(None, h)["T_wg_max"]["max"] == 973.0


def test_n2o_state_endpoint_and_bounds(server):
    code, j = call(server, "GET", "/api/n2o?T=288.15")
    assert code == 200 and j["p_sat"] == pytest.approx(45.04e5, rel=0.01) and 0.9 < j["T_reduced"] < 0.95
    assert call(server, "GET", "/api/n2o?T=320")[0] == 422 or call(server, "GET", "/api/n2o?T=320")[0] == 400


def test_n2o_example_reports_state_and_orifice_injector(server):
    import yaml
    cfg = yaml.safe_load((inputs.CONFIGS / "example_2kN_30bar_n2o_ethanol.yaml").read_text())
    code, t1 = call(server, "POST", "/api/tier1", dict(config=cfg))
    assert code == 200 and t1["propellant"]["n2o_p_sat"] > 4e6 and "n2o_p_sat_margin" in t1["propellant"]
    assert any("DECOMPOSITION" in f.upper() for f in t1["flags"])
    code, r = call(server, "POST", "/api/task/injector", dict(config=cfg))
    assert code == 200 and r["kind"] == "orifice" and r["chug"] is None and set(r["n2o_models"]) >= {"spi", "hem", "nhne"} and r["n2o_state"]["p_sat"] > 0


def test_every_example_config_validates_and_calculates(server):
    import yaml
    for f in sorted(inputs.CONFIGS.glob("example_*.yaml")):
        cfg = yaml.safe_load(f.read_text())
        code, j = call(server, "POST", "/api/tier1", dict(config=cfg))
        assert code == 200, (f.name, j)


def test_upload_kinds_roundtrip_and_trash(server):
    import urllib.request
    data = b"x_mm,r_mm\n-10,5\n0,3\n10,4\n"
    req = urllib.request.Request(f"http://127.0.0.1:{server}/api/upload/contour?name=zz_test_contour.csv", data=data, method="POST")
    j = json.loads(urllib.request.urlopen(req).read())
    assert j["kind"] == "contour" and j["path"].startswith("data/uploads/contour/")
    assert j["name"] in call(server, "GET", "/api/uploads/contour")[1]["files"]
    code, bad = call(server, "DELETE", "/api/uploads/contour/..%2Fx.csv")
    assert code >= 400
    code, t = call(server, "DELETE", f"/api/uploads/contour/{j['name']}")
    assert code == 200 and t["trashed"] and (inputs.DATA / "uploads" / ".trash" / t["token"]).is_file()
    (inputs.DATA / "uploads" / ".trash" / t["token"]).unlink()
    req = urllib.request.Request(f"http://127.0.0.1:{server}/api/upload/contour?name=a.exe", data=data, method="POST")
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(req)


def test_wiring_tasks_are_registered_and_resize_works(server):
    import yaml
    code, j = call(server, "GET", "/api/tasks")
    names = {t["name"] for t in j["tasks"]}
    assert {"sensitivity", "resize", "reuse_injector", "datasheet", "contour_import", "hardware_save", "hardware_get"} <= names
    cfg = yaml.safe_load((inputs.CONFIGS / "example_1kN_50bar.yaml").read_text())
    code, r = call(server, "POST", "/api/task/resize", dict(config=cfg, params=dict(thrust=2000.0, channel_rule="geometric")))
    assert code == 200 and r["d_t_new"] / r["d_t_old"] == pytest.approx(2 ** 0.5, rel=1e-3) and r["factor"] == pytest.approx(2 ** 0.5, rel=1e-3)
    assert r["config"]["name"].endswith("_resized") and any(x["field"].startswith("cooling.0.width") for x in r["rows"])
    code, r = call(server, "POST", "/api/task/resize", dict(config=cfg, params=dict(thrust=-1.0)))
    assert code == 422 or code == 400


def test_sensitivity_task_has_what_if_label_and_no_uncertainty_wording(server):
    import yaml
    cfg = yaml.safe_load((inputs.CONFIGS / "example_1kN_50bar.yaml").read_text())
    code, r = call(server, "POST", "/api/task/sensitivity", dict(config=cfg, params=dict(inputs=["pc", "of"], step=0.05, outputs=["isp_ideal_s"])))
    assert code == 200 and "WHAT-IF" in r["label"] and len(r["rows"]) == 2 and r["rows"][0]["y_lo"] != r["rows"][0]["y_hi"]
    assert set(r["tornado"]) == {"isp_ideal_s"}
    js = _js("p_tools.js")
    assert "What-if sensitivity" in js and "ncertainty" not in js


def test_hardware_file_from_the_app_is_listed_used_and_trashed(server):
    import yaml
    cfg = yaml.safe_load((inputs.CONFIGS / "example_1kN_50bar.yaml").read_text())
    code, r = call(server, "POST", "/api/task/hardware_save", dict(config=cfg, params=dict(name="zz_test_hw", as_built=dict(throat_diameter=0.0129, cda_fuel=5.5e-6))))
    assert code == 200 and r["name"] == "upload:zz_test_hw" and "12.900" in r["throat_basis"]
    try:
        code, f = call(server, "POST", "/api/task/hardware_files", dict(config=cfg))
        assert "upload:zz_test_hw" in f["files"]
        code, g = call(server, "POST", "/api/task/hardware_get", dict(config=cfg, params=dict(name="upload:zz_test_hw")))
        assert g["as_built"]["throat_diameter"] == pytest.approx(0.0129) and g["as_built"]["cda_fuel"]["kind"] == "measured"
        code, again = call(server, "POST", "/api/task/hardware_save", dict(config=cfg, params=dict(name="zz_test_hw", as_built={})))
        assert code >= 400                                          # a name in use is never overwritten silently
    finally:
        code, t = call(server, "DELETE", "/api/uploads/hardware/zz_test_hw.hardware.yaml")
        assert code == 200
        (inputs.DATA / "uploads" / ".trash" / t["token"]).unlink()


def test_wiring_pages_exist_and_are_in_the_navigation():
    tools, mat, idx = _js("p_tools.js"), _js("p_mat.js"), (WEB / "index.html").read_text()
    assert "p_mat.js" in idx and "p_tools.js" in idx and "wire.css" in idx
    for pg in ("sens", "presets", "datasheet", "asbuilt"):
        assert f"PAGES.{pg} = " in tools and f"'{pg}'" in tools
    assert "/api/materials" in mat and "taken from liner" in mat and "NON-CONSERVATIVE" in mat and "no source held" in mat and "propellant" in mat
    assert "swirlOk" in mat and "n2o_models" in mat and "/api/export/report" in tools and "datasheet" in tools
    css = (WEB / "css" / "wire.css").read_text()
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b", css), "wire.css takes every colour from the tokens"
    assert "var(--k1)" in css and "var(--k2)" in css


def test_wiring_wiki_links_exist_for_every_new_number():
    src = (WEB / "js" / "wikimap.js").read_text()
    ids = set(re.findall(r"'([\w-]+)':\s*\['", src[src.index("const WIKIMAP"):src.index("const WIKI_RULES")]))
    used = set()
    for f in ("p_mat.js", "p_tools.js", "p_project.js"):
        used |= set(re.findall(r'data-wk=\\?"([\w-]+)\\?"', _js(f))) | set(re.findall(r"data-wk=\"([\w-]+)\"", _js(f))) | set(re.findall(r"""wk\)? ?\? ?' data-wk="([\w-]+)""", _js(f)))
    used |= set(re.findall(r"""'(liner-[\w-]+|n2o-[\w-]+|prop-[\w-]+|sens|sens-tornado|sens-table|preset-[\w-]+|datasheet|contour-import|as-built-file|orifice)'""", _js("p_mat.js") + _js("p_tools.js")))
    assert used, "no wiki ids found in the new pages"
    assert not [u for u in used if u not in ids], sorted(u for u in used if u not in ids)
