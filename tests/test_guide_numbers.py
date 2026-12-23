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
    return json.loads(json.dumps(tier3.run_task(name, demo(**patch), p or {}), default=lambda v: v.tolist() if hasattr(v, "tolist") else float(v)))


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


# ---------------------------------------------------------------- Nozzle, Structure and Make

STRUCTURE = (ROOT / "docs/guide/structure.md").read_text(encoding="utf-8")


def says(page, *texts):
    """The page holds each of these texts, so a number that a test works out is the one the reader sees."""
    flat = " ".join(page.replace("*", "").split())
    for t in texts:
        assert t in flat, t


def nozzle(**patch):
    """One row of the nozzle calculation. The keys of a change are config paths with __ for the dots."""
    return task("st_nozzle", dict(items=[dict(x=0, patch={k.replace("__", "."): v for k, v in patch.items()})]))["rows"][0]


def about(v, digits=1):
    return pytest.approx(v, abs=0.6 * 10 ** -digits)


def test_expansion_and_separation_of_the_nozzle_page():
    says(NOZZLE, "The demo engine has 6, and 5.52 is the best at sea level. The two differ by 0.1 s", "It is at most 230 N for the demo engine between 2 and 40 bar, and no longer there above 16.2 bar")
    at = {e: nozzle(chamber__eps=e)["isp"] for e in (5.4, 5.52, 5.64, 6.0)}
    assert max(at, key=at.get) == 5.52 and at[5.52] - at[6.0] == pytest.approx(0.1, abs=0.05)
    s = task("side_load")
    assert s["ceiling_peak"]["ceiling"] == pytest.approx(230, abs=0.6) and s["full_flow_pc"] / 1e5 == about(16.2) and s["at_pc"]["ceiling"] == 0


def test_chamber_and_bell_numbers_of_the_nozzle_page():
    rows = rows_of(NOZZLE, r"^\| ([\d.]+) m \| ([\d.]+) ms \| \d+ mm \| (\d+) cm² \|$")
    assert len(rows) == 3
    for l_star, ms, area in rows:
        r = nozzle(chamber__l_star=l_star)
        assert (r["t_res"] * 1e3, r["area"] * 1e4) == (about(ms, 2), about(area, 0)), l_star
    shapes = {"Cone, 15°": dict(chamber__divergent="cone"), "Parabola, this design": {}, "Ideal contour, cut": dict(chamber__divergent="tic"), "Optimum bell": dict(chamber__divergent="toc")}
    rows = re.findall(r"^\| ([^|]+) \| ([\d.]+) mm \| (0\.\d+) \| ([\d.]+) s \|$", NOZZLE.replace("*", ""), re.M)
    assert {r[0] for r in rows} == set(shapes)
    for name, length, lam, isp in rows:
        r = nozzle(**shapes[name])
        assert (r["l_div"] * 1e3, r["lam"], r["isp_div"]) == (about(float(length)), about(float(lam), 4), about(float(isp))), name


def test_losses_and_throttle_of_the_nozzle_page():
    says(NOZZLE, "The nozzle accounts for 5.1 s of the 22.5 s lost on the demo engine. Divergence takes 2.3 s, the boundary layer 2.1 s and reaction rates 0.7 s")
    s, d = summary(), task("delivered")["delivered"]
    parts = (s["isp_sl"] - d["isp_sl_div"], d["d_isp_bl"], d["d_isp_kin"])
    assert parts == (about(2.3), about(2.1), about(0.7)) and s["isp_sl"] - d["isp_sl_delivered"] == about(5.1)
    rows = rows_of(NOZZLE, r"^\| (\d+) bar \| ([\d,]+) N \| ([\d.]+) s \| ([\d.]+) \| ([\d,]+) K \| ([\d.]+) \|$")
    got = {r["pc_bar"]: r for r in task("throttle", dict(pc_bar=[20, 30, 40]))["rows"]}
    assert len(rows) == 3
    for pc, F, isp, sep, T, dp in rows:
        r = got[pc]
        assert (r["thrust_sl_N"], r["isp_sl_delivered"], r["pe_over_psep"], r["T_wg_max_K"], r["dp_inj_over_pc_fuel"]) == (about(F, 0), about(isp), about(sep, 2), about(T, 0), about(dp, 3)), pc


@pytest.mark.slow
def test_two_dimensional_flow_of_the_nozzle_page():
    d = task("flow")["summary"]
    page = {k: number(v) for k, v in re.findall(r"^\| ([^|]+) \| ([\d.,]+)(?: N| kg/s)? \| [\d.,]+(?: N| kg/s)? \|$", NOZZLE, re.M)}
    assert (d["thrust_amb"], d["mdot"], d["cd"], d["mach_exit_mean"]) == (about(page["Thrust at sea level, no boundary layer"], 0), about(page["Mass flow"], 3), about(page["Discharge coefficient of the throat"], 4),
                                                                            about(page["Mach number at the exit, mean"], 2))
    says(NOZZLE, "The thrust is 1.9 % lower")
    assert 1 - d["thrust_amb"] / 3000 == pytest.approx(0.019, abs=6e-4)


def test_the_deflector_load_of_the_nozzle_page():
    says(NOZZLE, "sees 750 N along the jet and 1,299 N across it")
    f = task("exhaust", dict(distance=0.5, angle_deg=30.0, shape="plate"))["force"]
    assert (f["along"], f["side"]) == (about(750, 0), about(1299, 0))


def test_stress_and_pressure_checks_of_the_structure_page():
    says(STRUCTURE, "gives 47 MPa, while the cold outer wall holds the hot liner back with 1,544 MPa", "It is 1.24 at the least loaded station of the demo engine and 10.4 at the throat",
         "only 13 of the 120 stations", "The demo engine has 1.58", "870 fires of 5 s", "a proof pressure of 90 bar(g). Its outer wall would begin to yield at 504 bar(g)", "The smallest margin of the demo engine is 10, at shutdown",
         "the area grows by 0.8 % if the cold outer wall holds the liner, and by 3.0 % if it does not. The chamber pressure falls by 0.8 % or 2.9 %", "0.6 K brings it from the running pressure to MEOP, and 3.6 K to the proof pressure. The hot wall could heat it by up to 261 K")
    st = task("fig_stress")["stations"]
    use = [a / b for a, b in zip(st["vm_hot"], st["sy_hot"])]
    i = use.index(max(use))
    assert (max(use), min(use)) == (about(10.4), about(1.24, 2)) and abs(st["x_mm"][i]) < 1
    assert (st["sigma_p"][i], -st["sigma_mis"][i]) == (about(47, 0), about(1544, 0)) and max(st["melan_hot"]) == about(1.58, 2)
    assert sum(x + y > 1 for x, y in zip(st["bree_X"], st["bree_Y"])) == 13
    s = task("survival")
    assert (s["proof_bar"], s["first_yield_bar"]) == (about(90, 0), about(504, 0)) and s["creep"]["n_fires"] / s["creep"]["worst"]["fraction_hotface"] == about(870, 0)
    supported = {(case, k): v["MS"] for case, d in s["buckling"].items() for k, v in d.items() if k != "unsupported_liner"}
    assert min(supported, key=supported.get)[0] == "shutdown" and min(supported.values()) == about(10, 0) and max(d["unsupported_liner"]["MS"] for d in s["buckling"].values()) < 0
    g = s["throat_growth"]
    assert [100 * (g[k]["area_ratio"] - 1) for k in ("ring", "free")] == [about(0.8), about(3.0)] and [-100 * g[k]["dpc_frac"] for k in ("ring", "free")] == [about(0.8), about(2.9)]
    t = s["trapped"]
    assert (t["heating_to_reach"]["MEOP"], t["heating_to_reach"]["proof"], t["worst"]["T2"] - t["worst"]["T0"]) == (about(0.6), about(3.6), about(261, 0))


def survival(**patch):
    s = task("survival", **patch)
    return s["min_MS_proof"], s["min_MS_burst"], s


def test_the_pressure_and_printed_tables_of_the_structure_page():
    rows = rows_of(STRUCTURE, r"^\| (\d+) bar\(g\)[^|]* \| (\d+) bar\(g\) \| (\d+) bar\(g\) \| ([\d.]+) \| ([\d.]+) \|$")
    assert len(rows) == 4
    for meop, proof, burst, ms_p, ms_b in rows:
        p, b, s = survival(structures__meop_g=meop * 1e5)
        assert (s["proof_bar"], s["burst_bar"]) == (pytest.approx(proof, abs=1), pytest.approx(burst, abs=1)) and (p, b) == (pytest.approx(ms_p, abs=0.05), pytest.approx(ms_b, abs=0.05)), meop
    names = {"Wrought table": "wrought", "Printed, hot isostatically pressed and heat treated": "lpbf_HIP_HT_Sufiiarov2022", "Printed, solution treated and aged": "lpbf_STDA_Li2024",
             "Printed, solution treated only": "lpbf_ST_Li2024", "Printed, as built": "lpbf_AB_Li2024"}
    rows = [r for r in re.findall(r"^\| ([^|]+) \| ([\d.]+) \| ([\d.]+) \|$", STRUCTURE, re.M) if r[0] in names]
    assert len(rows) == 5
    for name, ms_p, ms_b in rows:
        assert survival(structures__printed=names[name])[:2] == (about(float(ms_p), 2), about(float(ms_b), 2)), name


def test_the_creep_and_thickness_tables_of_the_structure_page():
    rows = rows_of(STRUCTURE, r"^\| (\d+) \| (\d+) s \| ([\d.]+) % \|$")
    assert len(rows) == 5
    for n, seconds, used in rows:
        c = survival(structures__n_fires=int(n), structures__burn_time=seconds)[2]["creep"]["worst"]["fraction_hotface"]
        assert 100 * c == about(used), (n, seconds)
    rows = re.findall(r"^\| ([^|]+) \| ([\d,]+) K \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) % \| ([\d.]+) kg \|$", STRUCTURE.replace("*", ""), re.M)
    assert len(rows) == 6
    for name, *v in rows:
        T, sf, melan, ms, used, kg = (number(x) for x in v)
        size = float(m[0]) * 1e-3 if (m := re.findall(r"([\d.]+) mm", name)) else None
        patch = {} if size is None else {"cooling__0__wall": dict(chamber=size, throat=size, exit=size)} if name.startswith("Liner") else {"structures__closeout_thickness": size}
        s, mass = summary(**patch), task("mass", **patch)["summary"]
        p, _, sv = survival(**patch)
        assert (s["T_wg_max"], s["min_sf_yield"], s["max_melan_hot"], p, 100 * sv["creep"]["worst"]["fraction_hotface"], mass["mass_dry_kg"]) == \
            (about(T, 0), about(sf, 2), about(melan, 2), about(ms, 2), about(used), about(kg, 2)), name


def test_the_wall_section_of_the_structure_page():
    rows = re.findall(r"^\| (Injector end|Throat|Exit) \| ([\d,]+) K \| ([\d,]+) K \| (\d+) K \|$", STRUCTURE, re.M)
    st = task("wall2d", dict(x_mm=[-200.7, 0.1, 59.1]))["stations"]
    assert len(rows) == 3
    for (name, fe, march, diff), s in zip(rows, st):
        a, b = s["fe"]["T_wg_max"], s["march"]["T_wg"]
        assert (a, b, a - b) == (about(number(fe), 0), about(number(march), 0), about(number(diff), 0)), name
    assert "ribs are three times as wide" in " ".join(STRUCTURE.split()) and st[0]["rib_mm"] / st[1]["rib_mm"] == about(3.0)


def test_ribs_corners_mass_and_volume_of_the_make_page():
    says(MAKE, "With 0.2 mm the hot wall of the demo engine rises to 1,177 K, and with 0.4 mm to 1,185 K", "23.2 mL and 18 g on the demo engine. At the design flow it fills in 0.03 s", "The chamber has 69 % of the wall",
         "1.40 mm around the throat is 1.21 mm across the flow")
    from bsep_sim.engine import analysis
    for path, pattern in (("cooling__0__helix_deg", r"^\| (\d+)° \| \d+°[^|]* \| ([\d.]+) mm \|"), ("cooling__0__n_channels", r"^\| (\d+) \| ([\d.]+) mm \| [\d,]+ K \| [\d.]+ bar \|$")):
        for v, rib in rows_of(MAKE, pattern):
            got = task("wall2d", dict(x_mm=[0.1]), **{path: int(v)})["stations"][0]
            assert got["rib_mm"] == about(rib, 2), (path, v)
    assert got["width_mm"] == about(1.21, 2) and got["height_mm"] == about(1.40, 2)
    assert summary(cooling__0__corner_fillet=2e-4)["T_wg_max"] == about(1177, 0) and summary(cooling__0__corner_fillet=4e-4)["T_wg_max"] == about(1185, 0)
    m = task("mass")["summary"]
    assert (m["jacket_volume_mL"], m["trapped_coolant_cold_g"], m["jacket_fill_time_s"]) == (about(23.2), about(18, 0), about(0.03, 2))
    c = analysis.analyze(demo()).contour
    area = [0.0, 0.0]
    for x0, x1, r0, r1 in zip(c.x, c.x[1:], c.r, c.r[1:]):
        area[bool(r0 > c.r[0] * (1 - 1e-6) and x1 < 0)] += (r0 + r1) * ((x1 - x0) ** 2 + (r1 - r0) ** 2) ** 0.5
    assert 100 * area[1] / sum(area) == about(69, 0)


def test_what_each_input_changes_on_the_nozzle_page():
    fields = {"ε": "chamber__eps", "L\\": "chamber__l_star", "Contraction": "chamber__contraction", "Bell length": "chamber__l_frac"}
    shapes = {"None": {}, "Ideal contour, cut": dict(chamber__divergent="tic"), "Optimum bell": dict(chamber__divergent="toc")}
    rows = re.findall(r"^\| ([^|]+) \| ([\d.]+) s \| ([\d.]+) mm \| (\d+) mm \| ([\d.]+) \| ([\d,]+) K \| ([\d.]+) bar \|$", NOZZLE, re.M)
    assert len(rows) == 12
    for name, *v in rows:
        isp, d_e, length, sep, T, dp = (number(x) for x in v)
        patch = shapes[name] if name in shapes else next({path: float(re.search(r"([\d.]+)(?: m)?$", name)[1])} for word, path in fields.items() if name.startswith(word))
        s, g = summary(**patch), nozzle(**patch)
        assert (s["isp_sl_delivered"], g["d_e"] * 1e3, g["length"] * 1e3, s["pe_over_psep"], s["c0_IPA_dp"] / 1e5) == (about(isp), about(d_e), about(length, 0), about(sep, 2), about(dp)), name
        assert s["T_wg_max"] == pytest.approx(T, abs=1.0), name


@pytest.mark.slow
def test_the_cut_back_of_the_nozzle_page():
    says(NOZZLE, "Cut back to an area ratio of 4.8, the demo engine loses 16 mm and 23 N at sea level. The new edge leaves the wall at 14.5° where the old one had 9°")
    d = task("nozzle", dict(mode="cut", change=dict(eps=4.8), setting=dict(pc=40e5, of=1.2)))
    g = d["geometry"]
    assert (g["added_length"] * 1e3, -d["sea_level"]["delta_thrust"]) == (about(16, 0), about(23, 0)) and (g["theta_end_deg"], g["theta_joint_deg"]) == (about(14.5), about(9.0))


def test_what_would_fit_on_the_nozzle_page():
    says(NOZZLE, "| Throat at least 30 mm | a thrust of 4,248 N or more, or a chamber pressure of 29.3 bar or less |", "| Exit at most 55 mm | a thrust of 2,380 N or less, or an area ratio of 4.75 or less |", "| Length at most 240 mm | an area ratio of 3.80 or less |")
    limits = json.loads(json.dumps(store.get_preset("demo_3kN_40bar")["limits"]))
    for more, words in (dict(throat_diameter=dict(min=0.030)), ("4248 N or more", "29.3 bar")), (dict(exit_diameter=dict(max=0.055)), ("2380 N or less", "4.75")), (dict(length=dict(max=0.240)), ("3.80",)):
        advice = " ".join(map(str, task("size_fit", limits=dict(limits, **more))["advice"]))
        assert all(w in advice for w in words), advice
