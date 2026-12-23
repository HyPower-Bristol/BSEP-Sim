# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""docs/guide/own-engine.md: every number of the page comes from the engine that New engine makes and the changes the page asks for. And the names of places in the
app, docs/tools/app_places.csv, against the app."""
import copy
import csv
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bsep_sim.engine import analysis
from bsep_sim.engine.analysis import exit_pressure
from bsep_sim.engine.config import EngineConfig
from bsep_sim.props import ipa
from bsep_sim.server import inputs, tier3
from bsep_sim.server.cae_fix import new_engine

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "docs/guide/own-engine.md").read_text(encoding="utf-8")
WEB = ROOT / "bsep_sim/web/cae/js"


def created(of=1.2, fuel="IPA", ox="LOX"):
    return new_engine(dict(name="my_engine", fuel=fuel, oxidizer=ox, thrust_N=2000, pc_bar=30, of=of, cooled=True))


def run(d, **kw):
    r = analysis.analyze(EngineConfig.model_validate(copy.deepcopy(d)), **kw)
    chf = [re.search(r"minimum CHF/q_coolant = ([\d.]+)", f) for f in r.flags]
    return r, next((float(m[1]) for m in chf if m), None)


def sized(d):
    """What the window does when Create is pressed: the check of the cooling, and its answer."""
    cfg, errors = inputs.validate(copy.deepcopy(d))
    assert cfg is not None, errors
    return tier3.run_task("jacket_check", cfg, {})


@pytest.fixture(scope="module")
def steps():
    d, out = created(of=1.08), []

    def add():
        out.append(run(d))
    d.update(sized(d)["patch"])
    add()
    d["feed"]["dp_orifice_fuel"] = 14e5
    add()
    k = d["cooling"][0]
    k["width"]["throat"] = 1.2e-3
    k.update(n_channels=32, helix_deg=30.0)
    add()
    d["structures"].update(tensile_condition="wrought_Haynes_plate", expansion_condition="wrought_Haynes", skip_life_without_ra=True)       # the button of 5.2
    d["losses"] = {}
    add()
    d["chamber"]["eps"] = 5.0
    d["injector"]["rbar_in_fuel"] = 1.1
    d["transient"]["t_after"] = 30.0
    add()
    return out, d


def test_the_refusal_of_the_first_mixture_ratio():
    a = sized(created(of=1.2))
    assert not a["ok"] and a["tried"] == 6 and a["of_ok"] == 1.08 and a["T_wg_max_K"] > a["limit_K"] == 1255 and "mixture ratio of 1.2 is over the limit. The app has entered 1.08" in PAGE


def test_the_table_of_steps(steps):
    rows = re.findall(r"^\| Step \d, [^|]+\| ([\d,]+) K \| ([^|]+) \| ([\d.]+) bar \|$", PAGE, re.M)
    assert len(rows) == 3
    for (T, chf, spare), (r, got) in zip(rows, steps[0]):
        s = r.summary
        assert (int(T.replace(",", "")), float(spare)) == (pytest.approx(s["T_wg_max"], abs=0.8), pytest.approx(s["fuel_p_margin"] / 1e5, abs=0.06))
        assert chf == ("no boiling" if got is None else f"{got:.2f}")
    a, b, c = (x[0] for x in steps[0][:3])
    assert a.summary["c0_IPA_p_out"] == pytest.approx(36e5, rel=1e-3) and b.summary["c0_IPA_p_out"] == pytest.approx(50e5, rel=1e-3) and ipa.PC == pytest.approx(47.6e5, rel=2e-3)
    assert (b.summary["fuel_p_margin"] - c.summary["fuel_p_margin"]) / 1e5 == pytest.approx(8.8, abs=0.06) and b.summary["T_wg_max"] - c.summary["T_wg_max"] == pytest.approx(14, abs=0.6)
    k = a.config.cooling[0]
    assert (k.n_channels, k.width.throat, k.helix_deg or 0) == (40, 1e-3, 0) and a.config.feed.p_fuel_delivery == 75e5 and 1.2 * math.cos(math.radians(30)) == pytest.approx(1.04, abs=0.005)
    assert 1255 - c.summary["T_wg_max"] == pytest.approx(94, abs=0.8)


def test_what_the_window_does_for_every_pair():
    pairs = {"LOx and IPA": ("LOX", "IPA"), "LOx and methane": ("LOX", "METHANE"), "LOx and RP-1": ("LOX", "RP1"), "Nitrous oxide and ethanol": ("N2O", "ETHANOL"), "Nitrous oxide and IPA": ("N2O", "IPA")}
    offered = {(ox, fuel): float(of) for ox, fuel, of in re.findall(r"\['(\w+)\|(\w+)', '[^']+', ([\d.]+)\]", (WEB / "fix5.js").read_text(encoding="utf-8"))}
    rows = re.findall(r"^\| ([^|]+) \| ([\d.]+) \| (yes|no) \| ([\d.]*) ?\| ([\d,]+) K \|$", PAGE, re.M)
    assert [r[0] for r in rows] == list(pairs)
    for name, of, holds, low, T in rows:
        ox, fuel = pairs[name]
        assert float(of) == offered[ox, fuel]
        a = sized(created(float(of), fuel, ox))
        assert (holds == "yes") == a["ok"] and (float(low) if low else None) == a.get("of_ok")
        assert int(T.replace(",", "")) == round(a["T_wg_max_K"] if a["ok"] else a["of_T_K"]), name


def test_the_finished_design(steps):
    seven, five = steps[0][3][0], steps[0][4][0]
    s = five.summary
    assert (round(seven.summary["isp_sl_delivered"], 1), round(s["isp_sl_delivered"], 1)) == (208.4, 212.4) and "is 208.4 s" in PAGE and "rises to 212.4 s" in PAGE
    assert (round(exit_pressure(seven) / 1e5, 2), round(exit_pressure(five) / 1e5, 2)) == (0.54, 0.86)
    assert round(s["T_wg_max"]) == 1170 and round(s["T_wg_max"] - seven.summary["T_wg_max"]) == 9 and s["structures_ok"] and "at 1,170 K, 85 K below" in PAGE
    assert s["coolant_not_checked_stations"] == 21 and s["coolant_stations"] == 120 and not s["coolant_not_checked_at_hottest"] and "21 of 120 stations" in PAGE
    assert not steps[0][2][0].summary["structures_ok"] and steps[0][2][0].summary["T_wg_max"] < 1173                   # no result before the button, and the button is there
    assert "HAYNES = 1173" in (WEB / "br_structure.js").read_text(encoding="utf-8")
    import yaml
    block = yaml.safe_load(re.search(r"```yaml\n(.*?)```", PAGE, re.S)[1])          # the lines of the page are the ones that were run
    d = steps[1]
    for k, v in block.items():
        assert all(d[k][a] == b for a, b in v.items()), k


def test_the_injector_of_the_page_can_be_built(steps):
    from bsep_sim.injector import design
    out = []
    for r in (steps[0][3][0], steps[0][4][0]):
        bad = [c for c in design.size(r, r.config.injector)["face"]["checks"] if not c["ok"]]
        out.append({c["name"]: c["value"] for c in bad})
    assert list(out[0]) == ["fuel inlets clear of the LOx post"] and out[0]["fuel inlets clear of the LOx post"] == pytest.approx(-0.17, abs=0.005) and not out[1]


@pytest.mark.slow
def test_the_shutdowns_of_the_page(steps):
    from bsep_sim.engine.analysis import transient
    table = re.findall(r"^\| (\d) s \| ([^|]+) \| ([^|]+) \|$", PAGE, re.M)
    assert len(table) == 4
    for lag, *cells in table:
        for hold, text in zip((101325.0, 20e5), cells):
            d = copy.deepcopy(steps[1])
            d["transient"].update(fuel_lag=float(lag), p_hold=hold)
            cfg = EngineConfig.model_validate(d)
            t = transient(analysis.analyze(cfg), cfg.transient).summary["bulk_boiling_t_s"]
            m = re.fullmatch(r"boils at ([\d.]+) s", text)
            assert (m is None and text == "no boiling") if t != t else float(m[1]) == pytest.approx(t, abs=0.051), (lag, hold, t)


# ---------- names of places in the app ----------
def test_the_names_of_app_places_are_those_of_the_app():
    import sys
    sys.path.insert(0, str(ROOT / "docs/tools"))
    import app_style
    state, chrome = ((WEB / f"{n}.js").read_text(encoding="utf-8") for n in ("state", "chrome"))
    every = "\n".join(p.read_text(encoding="utf-8") for p in sorted(WEB.glob("*.js")))
    tree = dict(re.findall(r"T\('([\w./]+)', '([^']+)'", state))
    if shutil.which("node"):                                                # the number on screen is not the id of a branch, so the app works it out
        added = json.dumps([dict(stage=s, id=i, label=n) for s, i, n in re.findall(r"x\.stage === '(\w+)'\).*?push\(\{ id: '([\d.]+)', label: '([^']+)'", (WEB / "st_inj.js").read_text(encoding="utf-8"))])   # put into the tree later
        tree.update({a["id"]: a["label"] for a in json.loads(added)})
        code = "const S=require(process.argv[1]);for(const a of JSON.parse(process.argv[2]))S.TREE.find(x=>x.stage===a.stage).kids.push(a);console.log(JSON.stringify(Object.fromEntries(S.TREE.flatMap(g=>g.kids).flatMap(k=>[k].concat(S.partsOf(k))).map(k=>[k.id,S.num(k.id)+' '+k.label]))))"
        numbered = json.loads(subprocess.run(["node", "-e", code, str(WEB / "state.js"), added], capture_output=True, text=True, encoding="utf-8", check=True, timeout=60).stdout)
    else:
        numbered = {}
    stages = {f"{n} {name}" for _, n, name, _ in app_style.stages()}
    rows = list(csv.DictReader((ROOT / "docs/tools/app_places.csv").read_text(encoding="utf-8").splitlines()))
    assert len({r["key"] for r in rows}) == len(rows)
    for r in rows:
        text, where = r["text"], r["where"]
        if where == "stage":
            assert text in stages, r
        elif where == "branch":
            assert text.startswith("All of ") and text[7:] in stages and "All of " in every, r
        elif where == "menu":
            menu, entry = text.split(", ")
            assert re.search(rf"\b{menu}: \(\) => \[", chrome) and re.search(rf"'{entry}(\.\.\.)?'", chrome), r
        elif where == "button":
            assert text in every, r
        else:
            assert text in (numbered.get(where), tree[where], f"Results, {tree[where]}", f"{where} {tree[where]}" if where[0] == "T" or not numbered else None), r


def test_pages_take_the_names_from_the_file():
    """A place typed by hand would be missed when the app moves it."""
    places = [r["text"] for r in csv.DictReader((ROOT / "docs/tools/app_places.csv").read_text(encoding="utf-8").splitlines())]
    typed = re.compile("|".join(re.escape(", ".join(f"**{w}**" for w in p.split(", "))) for p in places))
    for f in sorted((ROOT / "docs").rglob("*.md")):
        assert not typed.search(f.read_text(encoding="utf-8")), f
