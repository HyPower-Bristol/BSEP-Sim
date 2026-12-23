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
    assert T[1.3] < 1255 < T[1.4] and T[1.9] - 1255 == pytest.approx(190, abs=10)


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


def rows_of(page, pattern):
    out = [[number(x) for x in r] for r in re.findall(pattern, page.replace("*", ""), re.M)]
    assert out, pattern
    return out


NOZZLE, MAKE = ((ROOT / f"docs/guide/{n}.md").read_text(encoding="utf-8") for n in ("nozzle", "make"))


def test_the_chamber_and_throat_tables_of_the_nozzle_page():
    chamber = rows_of(NOZZLE, r"^\| ([\d.]+) m \| [\d.]+ ms \| (\d+) mm \| \d+ cm² \|$")
    throat = rows_of(NOZZLE, r"^\| ([\d.]+) \| (0\.\d+) \| ([\d,]+) K \| (\d+) mm \|$")
    assert len(chamber) == 3 and len(throat) == 3
    from bsep_sim.engine import analysis
    for l_star, length in chamber:
        c = analysis.analyze(demo(chamber__l_star=l_star)).contour
        assert (c.x[-1] - c.x[0]) * 1e3 == pytest.approx(length, abs=0.6)
    for r1, cd, T, length in throat:
        res = analysis.analyze(demo(chamber__r1_over_rt=r1))
        assert res.summary["T_wg_max"] == pytest.approx(T, abs=0.8) and res.summary["cd_inviscid"] == pytest.approx(cd, abs=1e-4)
        assert (res.contour.x[-1] - res.contour.x[0]) * 1e3 == pytest.approx(length, abs=0.6)


def test_the_helix_and_count_tables_of_the_make_page():
    helix = rows_of(MAKE, r"^\| (\d+)° \| \d+°[^|]* \| [\d.]+ mm \| ([\d,]+) K \| ([\d.]+) bar \| (−?[\d.]+) bar \|$")
    count = rows_of(MAKE, r"^\| (\d+) \| [\d.]+ mm \| ([\d,]+) K \| ([\d.]+) bar \|$")
    assert len(helix) == 5 and len(count) == 3
    for hx, T, dp, spare in helix:
        s = summary(cooling__0__helix_deg=hx)
        assert s["T_wg_max"] == pytest.approx(T, abs=0.8) and s["c0_IPA_dp"] / 1e5 == pytest.approx(dp, abs=0.06) and s["fuel_p_margin"] / 1e5 == pytest.approx(spare, abs=0.06), hx
    for n, T, dp in count:
        s = summary(cooling__0__n_channels=int(n))
        assert s["T_wg_max"] == pytest.approx(T, abs=0.8) and s["c0_IPA_dp"] / 1e5 == pytest.approx(dp, abs=0.06), n


def test_the_pressure_of_a_steep_helix_gives_out_before_the_printer():
    assert "the pressure gives out before the printer does" in MAKE and summary(cooling__0__helix_deg=54.0)["fuel_p_margin"] < 0
