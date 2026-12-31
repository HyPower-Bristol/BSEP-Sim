# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""docs/guide/own-engine.md: every number of the page comes from the engine that New engine makes and the changes the page asks for. And the names of places in the
app, docs/tools/app_places.csv, against the app."""
import copy
import csv
import re
from pathlib import Path

import pytest

from bsep_sim.engine import analysis
from bsep_sim.engine.analysis import exit_pressure
from bsep_sim.engine.config import EngineConfig
from bsep_sim.props import ipa
from bsep_sim.server import tier3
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


@pytest.fixture(scope="module")
def steps():
    d, out = created(), []

    def add():
        out.append(run(d))
    add()
    d["feed"]["dp_orifice_fuel"] = 14e5
    add()
    k = d["cooling"][0]
    k.update(n_channels=24, width=dict.fromkeys(("chamber", "throat", "exit"), 1.2e-3), height=dict(chamber=1.4e-3, throat=1.0e-3, exit=1.4e-3))
    add()
    k["helix_deg"] = 30.0
    add()
    d["operating"]["of"] = 1.1
    add()
    d["limits_profile"] = "lpbf_in718"
    add()
    d["chamber"]["eps"] = 5.0
    add()
    return out, d


def test_the_table_of_steps(steps):
    rows = re.findall(r"^\| Step \d, [^|]+\| ([\d,]+) K \| ([^|]+) \| ([\d.]+) bar \| ([\d.]+) s \|$", PAGE, re.M)
    assert len(rows) == 5
    for (T, chf, spare, isp), (r, got) in zip(rows, steps[0]):
        s = r.summary
        assert (int(T.replace(",", "")), float(spare), float(isp)) == (round(s["T_wg_max"]), round(s["fuel_p_margin"] / 1e5, 1), round(s["isp_sl_div"], 1))
        assert chf == ("no boiling" if got is None else f"{got:.2f}")
    a, c, d = steps[0][0][0], steps[0][3][0], steps[0][4][0]
    assert a.summary["c0_IPA_p_out"] == pytest.approx(36e5, rel=1e-3) and steps[0][1][0].summary["c0_IPA_p_out"] == pytest.approx(50e5, rel=1e-3) and ipa.PC == pytest.approx(47.6e5, rel=2e-3)
    assert d.summary["mdot_fuel"] / c.summary["mdot_fuel"] == pytest.approx(1.09, abs=0.005) and c.summary["isp_sl_div"] - d.summary["isp_sl_div"] == pytest.approx(8, abs=0.5)
    k = a.config.cooling[0]
    assert [round(x * 1e3, 2) for x in (k.width.throat, k.height.throat, k.height.chamber)] == [2.26, 1.98, 2.83] and k.n_channels == 16 and a.config.feed.p_fuel_delivery == 75e5


def test_the_first_wall_temperature_of_every_pair():
    pairs = {"LOx and IPA": ("LOX", "IPA"), "LOx and methane": ("LOX", "METHANE"), "LOx and RP-1": ("LOX", "RP1"), "Nitrous oxide and ethanol": ("N2O", "ETHANOL"), "Nitrous oxide and IPA": ("N2O", "IPA")}
    offered = {(ox, fuel): float(of) for ox, fuel, of in re.findall(r"\['(\w+)\|(\w+)', '[^']+', ([\d.]+)\]", (WEB / "fix5.js").read_text(encoding="utf-8"))}
    rows = re.findall(r"^\| ([^|]+) \| ([\d.]+) \| ([\d,]+) K \| 1,255 K \|$", PAGE, re.M)
    assert [r[0] for r in rows] == list(pairs)
    for name, of, T in rows:
        ox, fuel = pairs[name]
        assert float(of) == offered[ox, fuel]
        d = created(float(of), fuel, ox)
        p = tier3.run_task("jacket_check", EngineConfig.model_validate(d), dict(start=True))
        assert p["ok"] and int(T.replace(",", "")) == round(run({**d, **p["patch"]})[0].summary["T_wg_max"]), name          # the first press of Create makes an engine whose wall holds


def test_the_finished_file(steps):
    (seven, _), (five, _) = steps[0][5:]
    s = five.summary
    assert (round(seven.summary["isp_sl_delivered"], 1), round(s["isp_sl_delivered"], 1)) == (210.2, 214.1) and "210.2 to 214.1 s" in PAGE
    assert (round(exit_pressure(seven) / 1e5, 2), round(exit_pressure(five) / 1e5, 2)) == (0.54, 0.86)
    assert round(s["T_wg_max"]) == 1191 and round(s["T_wg_max"] - seven.summary["T_wg_max"]) == 14 and s["structures_ok"]
    assert round(s["wall_judged_T_max"]) == 1228 and "1,228 K in the" in PAGE and "27 K below the limit" in PAGE
    assert s["coolant_not_checked_stations"] == 7 and s["coolant_stations"] == 60 and not s["coolant_not_checked_at_hottest"]
    fails = [f for f in five.flags if "FAIL" in f]
    assert len(fails) == 1 and "shakedown, thermal and pressure stress 1.75 (at most 1)" in fails[0] and "1.75 against a limit of 1" in PAGE
    assert steps[0][4][0].summary["structures_ok"]                           # the strength data that New engine picks reach the wall temperature
    d = steps[1]
    assert d["structures"]["tensile_condition"] == "wrought_Haynes_plate" and d["losses"] is not None and d["injector"]["rbar_in_fuel"] == 1.1
    import yaml
    block = yaml.safe_load(re.search(r"```yaml\n(.*?)```", PAGE, re.S)[1])          # the lines of the page are the ones that were run
    for k, v in block.items():
        assert d[k] == v if not isinstance(v, dict) else all(d[k][a] == b for a, b in v.items()), k


def test_the_injector_of_the_page_can_be_built(steps):
    from bsep_sim.injector import design
    out = []
    for r in (steps[0][4][0], steps[0][6][0]):
        bad = [c for c in design.size(r, r.config.injector)["face"]["checks"] if not c["ok"]]
        out.append({c["name"]: c["value"] for c in bad})
    assert out == [{}, {}]


@pytest.mark.slow
def test_the_shutdowns_of_the_page(steps):
    from bsep_sim.engine.analysis import transient
    d = copy.deepcopy(steps[1])
    d["cooling"][0]["n_stations"] = 60
    table = re.findall(r"^\| (\d) s \| ([^|]+) \| ([^|]+) \|$", PAGE, re.M)
    assert len(table) == 3
    for lag, *cells in table:
        for hold, text in zip((101325.0, 20e5), cells):
            d["transient"].update(fuel_lag=float(lag), p_hold=hold, t_after=30.0)
            cfg = EngineConfig.model_validate(copy.deepcopy(d))
            t = transient(analysis.analyze(cfg), cfg.transient).summary["bulk_boiling_t_s"]
            assert text == ("no boiling" if t != t else f"boils at {t:.1f} s"), (lag, hold, t)


# ---------- names of places in the app ----------
def branch_numbers(state):
    """The number the tree shows for each branch: its place in the list of its stage. The ids in state.js do not move when a branch does."""
    seen, out = {}, {}
    for i in re.findall(r"T\('(\d+\.\d+)', '", state):
        stage = i.split(".")[0]
        seen[stage] = seen.get(stage, 0) + 1
        out[i] = f"{stage}.{seen[stage]}"
    return out


def test_find_a_feature_lists_every_branch():
    state = (WEB / "state.js").read_text(encoding="utf-8")
    state += "".join(f"T('{i}', '{t}'" for i, t in re.findall(r"kids\.push\(\{ id: '([\d.]+)', label: '([^']+)'", (WEB / "st_inj.js").read_text(encoding="utf-8")))     # a branch another file adds
    page = (ROOT / "docs/guide/find.md").read_text(encoding="utf-8")
    tree, no = dict(re.findall(r"T\('([\w.]+)', '([^']+)'", state)), branch_numbers(state)
    assert re.findall(r"^\| (\d+\.\d+ [^|]+) \|", page, re.M) == sorted((f"{n} {tree[i]}" for i, n in no.items()), key=lambda r: [int(x) for x in r.split()[0].split(".")])
    assert re.findall(r"^\| (T\d+ [^|]+) \|", page, re.M) == [f"{i} {t}" for i, t in tree.items() if re.fullmatch(r"T\d+", i)]


def test_the_names_of_app_places_are_those_of_the_app():
    import sys
    sys.path.insert(0, str(ROOT / "docs/tools"))
    import app_style
    state, chrome = ((WEB / f"{n}.js").read_text(encoding="utf-8") for n in ("state", "chrome"))
    every = "\n".join(p.read_text(encoding="utf-8") for p in sorted(WEB.glob("*.js")))
    tree = dict(re.findall(r"T\('([\w.]+)', '([^']+)'", state))
    tree_no = branch_numbers(state)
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
            assert text in (f"{tree_no.get(where, where)} {tree[where]}", tree[where], f"Results, {tree[where]}"), r


def test_pages_take_the_names_from_the_file():
    """A place typed by hand would be missed when the app moves it."""
    places = [r["text"] for r in csv.DictReader((ROOT / "docs/tools/app_places.csv").read_text(encoding="utf-8").splitlines())]
    typed = re.compile("|".join(re.escape(", ".join(f"**{w}**" for w in p.split(", "))) for p in places))
    for f in sorted((ROOT / "docs").rglob("*.md")):
        assert not typed.search(f.read_text(encoding="utf-8")), f
