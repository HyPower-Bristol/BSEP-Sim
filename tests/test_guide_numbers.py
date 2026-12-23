# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The numbers of the demo engine in the guide pages of Combustion, Material and Cooling, from the calculations that the app runs for those pages.
The app reads the fuel properties from a table, which moves the wall by about 0.1 K, so the temperatures have a band of 0.6 K."""
import json
import re
from pathlib import Path

import pytest

from bsep_sim.server import inputs, store, tier3

ROOT = Path(__file__).resolve().parents[1]
COMBUSTION, MATERIAL, COOLING = ((ROOT / f"docs/guide/{n}.md").read_text(encoding="utf-8") for n in ("combustion", "material", "cooling"))


def demo(**patch):
    d = inputs.normalise(store.get_preset("demo_3kN_40bar"))
    for path, v in patch.items():
        inputs.set_path(d, path.replace("__", "."), v)
    cfg, errs = inputs.validate(d)
    assert cfg is not None, errs
    return cfg


def task(name, p=None, **patch):
    return json.loads(json.dumps(tier3.run_task(name, demo(**patch), p or {}), default=float))


def number(s):
    return float(s.replace(",", "").replace("−", "-"))


def summary(**patch):
    from bsep_sim.engine import analysis
    return analysis.analyze(demo(**patch)).summary


def test_pairs_of_the_combustion_page():
    d = task("propellant_compare", dict(pairs=["LOX/IPA", "LOX/METHANE"], basis="isp_amb", curve=8))
    r = {x["pair"]: x for x in d["rows"]}
    assert (r["LOX/METHANE"]["isp_amb_s"] - r["LOX/IPA"]["isp_amb_s"]) * 0.93 == pytest.approx(16, abs=0.5) and "Methane gives 16 s more than IPA" in COMBUSTION
    assert r["LOX/IPA"]["of"] == pytest.approx(1.90, abs=0.01) and "best mixture ratio for performance is 1.90" in COMBUSTION
    assert r["LOX/METHANE"]["bulk_density"] < r["LOX/IPA"]["bulk_density"]


def test_the_jacket_at_other_mixture_ratios():
    """The jacket curves hold the throat: 1.3 is inside the limit, 1.4 is over it, and the best one for performance is far over it."""
    r_t = summary()["r_t_mm"] / 1e3
    T = {of: summary(operating__of=of, chamber__thrust=None, chamber__r_t=r_t)["T_wg_max"] for of in (1.3, 1.4, 1.9)}
    assert T[1.3] < 1255 < T[1.4] and T[1.9] - 1255 == pytest.approx(180, abs=5) and "about 180 K over its limit" in COMBUSTION
    best = summary(operating__of=1.32)["T_wg_max"]
    assert 1255 - best == pytest.approx(5, abs=0.5) and "At 1.32 the wall is only 5 K under its limit" in COMBUSTION


def test_the_first_jacket_of_the_cooling_page():
    p = task("jacket_start", cooling=None)
    c, s = p["patch"]["cooling"][0], summary(cooling=p["patch"]["cooling"], liner=p["patch"]["liner"])
    assert p["tried"] == 6 and (c["n_channels"], c["width"]["throat"], c["height"]["throat"]) == (42, 1e-3, 1e-3)
    assert s["T_wg_max"] == pytest.approx(1126, abs=1.0) and s["fuel_p_margin"] / 1e5 == pytest.approx(11.5, abs=0.06)
    assert "it chose 42 channels of 1.0 × 1.0 mm at the throat, with the wall at 1,126 K and 11.5 bar" in COOLING


def test_coolants_of_the_cooling_page():
    r = {x["coolant"]: x for x in task("st_coolants")["rows"] if x.get("T_wg_max_K")}
    assert set(r) == {"IPA", "WATER", "LOX"} and min(r, key=lambda k: r[k]["T_wg_max_K"]) == "LOX"
    assert "LOx cools best and needs 6.7 bar more than the feed system has" in COOLING and r["LOX"]["pressure_margin_bar"] == pytest.approx(-6.7, abs=0.05)


def test_heat_load_bases_of_the_cooling_page():
    rows = dict(re.findall(r"^\| ([^|]+) \| ([\d,]+) K(?:, fails)? \| (?:does|what)", COOLING, re.M))
    jpl = "data/gas_side/jpl_throat_sa_barrel_2026-12-17.csv"
    want = {"As in this design": {}, "No silica layer": dict(deposit=None), "Measured nozzle, no silica layer": dict(deposit=None, gas_side__ratio_table=jpl),
            "2.3x less heat": dict(deposit=None, gas_side__scale=0.247), "Integral boundary layer": dict(gas_side__model="integral")}
    assert set(rows) == set(want)
    for name, patch in want.items():
        assert number(rows[name]) == pytest.approx(summary(**patch)["T_wg_max"], abs=0.6), name


def test_the_helix_table_of_the_cooling_page():
    rows = re.findall(r"^\| (\d+)° \| ([\d,]+) K \| ([\d.]+) bar \| ([\d.]+) bar \|$", COOLING, re.M)
    assert len(rows) == 3
    for hx, T, dp, spare in rows:
        s = summary(cooling__0__helix_deg=float(hx))
        assert number(T) == pytest.approx(s["T_wg_max"], abs=0.6) and (float(dp), float(spare)) == (round(s["c0_IPA_dp"] / 1e5, 1), round(s["fuel_p_margin"] / 1e5, 1)), hx


def test_the_optimised_channels_of_the_cooling_page():
    rows = re.findall(r"^\| [^|]+ \| (\d+) \| ([\d.]+)° \| ([\d.]+) × ([\d.]+) mm \| ([\d,]+) K \| ([\d.]+) bar \|$", COOLING, re.M)
    assert len(rows) == 3
    for n, hx, w, h, T, spare in rows:
        s = summary(cooling__0__n_channels=int(n), cooling__0__helix_deg=float(hx), cooling__0__width__throat=float(w) / 1e3, cooling__0__height__throat=float(h) / 1e3)
        assert s["T_wg_max"] == pytest.approx(number(T), abs=1.0) and s["fuel_p_margin"] / 1e5 == pytest.approx(float(spare), abs=0.1), n


def test_the_largest_margin_of_the_material_page():
    d = task("st_materials", dict(liners=["Haynes282_wrought_twostepaged", "IN718", "IN718_wrought_Haynes", "Haynes230_wrought_solutionannealed", "GRCop84_wrought"]))
    room = {r["liner"]: r["wall_margin_K"] for r in d["rows"]}
    assert max(room, key=room.get).startswith("Haynes282") and round(max(room.values())) == 116 and "That is Haynes 282 for the demo engine, with 116 K" in MATERIAL


@pytest.mark.slow
def test_start_and_stop_of_the_cooling_page():
    from bsep_sim.engine import analysis
    cfg = demo()
    res = analysis.analyze(cfg)
    s = analysis.transient(res, cfg.transient).summary
    assert s["bulk_boiling_t_s"] == pytest.approx(5.10, abs=0.005) and "boils from 5.10 s" in COOLING
