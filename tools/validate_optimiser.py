#!/usr/bin/env python3
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The optimiser and its parts against answers that do not come from it (docs/models/optimise.md#independent-checks), on the demo engine.

    python tools/validate_optimiser.py           about 9 minutes on 4 cores, writes data/validation/optimiser_checks.csv

Tolerances are fixed here, before the comparison. A comparison outside its tolerance is written as FAIL. Rows: the metric library read
again from the raw result with hand arithmetic, two known optima, a brute-force grid run by a plain loop, the worst case of a robust study by
the same loop, serial against parallel, the times of the fast tiers, and the files of the study runner."""
from __future__ import annotations

import copy
import csv
import itertools
import math
import statistics
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim import quiet  # noqa: E402

OUT = ROOT / "data/validation/optimiser_checks.csv"
G0 = 9.80665
ROWS = []


def add(feature, check, unit, reference, result, tol, how, relative=True):
    """tol: allowed difference, relative to the reference or in the unit."""
    d = abs(result - reference) / (abs(reference) if relative and reference else 1.0)
    ROWS.append(dict(feature=feature, check=check, unit=unit, reference=f"{reference:.8g}", result=f"{result:.8g}", tolerance=f"{tol:g}" + (" relative" if relative else f" {unit}"),
                     status="PASS" if d <= tol else "FAIL", reference_from=how))


NOTES = {"metric pressure_margin_bar": "the hand value takes the jacket outlet exactly at the injector pressure. The inlet pressure solve stops within 5 kPa of it, here 300 Pa",
         "metric pressure_margin_stacked_bar": "the same 300 Pa",
         "helix angle of that design": "the pressure limit runs across the grid, so the best grid point sits more than one cell from the optimum. The rows on the pressure limit give the exact place",
         "coolest wall on the pressure limit": "the coordinate refinement moves one variable at a time and stalls where a limit runs across both. The design is allowed, and 0.4 K above the best one",
         "helix angle on the pressure limit": "the same stall",
         "metric life_fires": "the demo engine has no life: its wall screen is set to skip it without the area reduction data"}


def below(feature, check, unit, limit, result, how):
    ROWS.append(dict(feature=feature, check=check, unit=unit, reference=f"{limit:g}", result=f"{result:.4g}", tolerance="at most", status="PASS" if result <= limit else "FAIL", reference_from=how))


def demo(**sets):
    import yaml
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    for k, v in sets.items():
        d[k] = v
    return d


LIGHT = dict(losses=None, structures=None, transient=None, injector=None)


def direct(d):
    """One analysis with no optimiser code: (peak wall K, coolant outlet K, fuel margin bar, ideal Isp s)."""
    quiet.known()
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    try:
        r = analyze(EngineConfig.model_validate(d), ipa_table=True)
    except (ValueError, RuntimeError):
        return None
    c = r.circuits[0]
    return max(float(v) for leg in c["legs"] for v in leg.T_wg), float(c["T_out"]), float(r.summary["fuel_p_margin"]) / 1e5, float(r.isp_sl)


# --- O06: every metric from the raw result -----------------------------------------------------------------------------------------------------------------
def library():
    import numpy as np
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.optimise import metrics as mt
    from bsep_sim.props import ipa
    from bsep_sim.thermochem import cea
    import yaml
    d = demo()
    d["feed"].update(mdot_fuel_max=0.9, mdot_ox_max=1.0)
    cfg = EngineConfig.model_validate(d)
    r = analyze(cfg)
    flight = yaml.safe_load((ROOT / "configs/flight_example.yaml").read_text(encoding="utf-8"))
    par = dict(pressure_margin_stacked_bar=dict(dp_factor=1.5, manifold_bar=1.0, injector_cd_bar=0.5), **{m: dict(flight=flight) for m in ("apogee_m", "flight_burn_s", "liftoff_mass_kg", "rail_exit_m_s")})
    got = mt.compute([m.name for m in mt.M if m.name != "life_fires"], r, par)
    o, k = cfg.operating, cfg.cooling[0]
    p = cea.performance(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop)
    isp = o.eta_cstar * p.isp_amb
    mdot = 3000.0 / (G0 * isp)
    mf, mo = mdot / (1 + o.of), mdot * o.of / (1 + o.of)
    rt = math.sqrt(mdot * o.eta_cstar * p.cstar / o.pc / math.pi)
    leg = r.circuits[0]["legs"][0]
    a = {n: np.array(getattr(leg, n), float) for n in ("x", "q", "T_wg", "T_wc", "T_b", "p", "velocity")}
    R = np.array([float(r.contour.radius(x)) for x in a["x"]])
    ch = r.circuits[0]["channels"]
    w, h, t = (np.array([float(f(x)) for x in a["x"]]) for f in (ch.width, ch.height, ch.wall))
    lean = math.cos(math.radians(k.helix_deg))
    rib = ((2 * math.pi * (R + t) / k.n_channels) - w) * lean
    T_out, p_in, p_out = r.circuits[0]["T_out"], r.circuits[0]["p_in"], r.circuits[0]["p_out"]
    Q = mf * (ipa.state_Tp(T_out, p_out).h - ipa.state_Tp(k.T_in, p_in).h)
    speed = max(mf / (ipa.state_Tp(T, q).rho * k.n_channels * wi * hi * lean) for T, q, wi, hi in zip(a["T_b"], a["p"], w, h))
    need = o.pc * (1 + 0.2) + 1.5e5 + (p_in - p_out)
    cs = lambda of: cea.performance(o.pc, of, cfg.chamber.eps, o.ipa_dfh_source, fuel_T=o.fuel_T, **o.prop).cstar
    nu = math.log(cs(o.of * 1.005) / cs(o.of * 0.995)) / math.log(1.005 / 0.995)
    A_o, B_f = 0.5 / 0.2 * (o.of / (1 + o.of) + nu), 0.5 / 0.2 * (1 / (1 + o.of) - nu)
    vol = {n: math.pi * flight[n]["radius"] ** 2 * flight[n]["length"] * 0.95 * flight[n]["density"] for n in ("ox_tank", "fuel_tank")}
    burn = min(vol["ox_tank"] / mo, vol["fuel_tank"] / mf)
    hand = "hand arithmetic on CEA values"
    sta = "largest or smallest of the station values"
    want = [("thrust_N", 3000.0, 1e-6, "the thrust target"), ("isp_ideal_s", isp, 1e-6, hand), ("cstar_m_s", o.eta_cstar * p.cstar, 1e-6, hand), ("tc_ideal_K", p.tc, 1e-6, "CEA"),
            ("mdot_kg_s", mdot, 1e-6, hand), ("mdot_fuel_kg_s", mf, 1e-6, hand), ("mdot_ox_kg_s", mo, 1e-6, hand), ("mdot_fuel_margin_kg_s", 0.9 - mf, 1e-6, hand), ("mdot_ox_margin_kg_s", 1.0 - mo, 1e-6, hand),
            ("r_t_mm", 1e3 * rt, 1e-6, hand), ("length_mm", 1e3 * (r.contour.x_exit - r.contour.x_injector), 1e-6, "ends of the contour"),
            ("T_wg_max_K", a["T_wg"].max(), 1e-9, sta), ("T_wc_max_K", a["T_wc"].max(), 1e-9, sta), ("q_max_MW_m2", a["q"].max() / 1e6, 1e-9, sta), ("T_coolant_out_K", T_out, 1e-9, "circuit result"),
            ("Q_jacket_kW", Q / 1e3, 2e-3, "flow times enthalpy rise"), ("u_max_m_s", speed, 5e-3, "flow over density and passage area"), ("jacket_dp_bar", (p_in - p_out) / 1e5, 1e-9, "inlet less outlet pressure"),
            ("n_channels", 24, 1e-12, "design file"), ("liner_min_mm", 1e3 * t.min(), 1e-6, "design file"), ("closeout_mm", 1.5, 1e-6, "design file"), ("rib_tip_min_mm", 1e3 * min((2 * math.pi * (R + t + 0.5 * h) / k.n_channels - w) * lean), 0.02, "pitch at half the channel height less width"),
            ("pressure_margin_bar", (72e5 - need) / 1e5, 1e-6, "pressure budget by hand"), ("pressure_margin_stacked_bar", (72e5 - need - 0.5 * (p_in - p_out)) / 1e5 - 1.5, 1e-6, "pressure budget by hand"),
            ("ox_pressure_margin_bar", 72 - 40 * 1.2, 1e-6, "pressure budget by hand"), ("chug_margin", 1 - abs(A_o) - abs(B_f), 5e-3, "gain formula of Wenzel and Szuch by hand"),
            ("min_sf_yield", min(s.sf_yield for s in r.structures if s.sf_yield == s.sf_yield), 1e-9, sta),
            ("isp_delivered_s", isp * (r.summary["cf_sl_div"] - r.summary["d_cf_bl"] - r.summary["d_cf_kin"]) / r.summary["cf_amb"], 1e-6, "thrust coefficients less the losses"),
            ("thrust_delivered_N", mdot * G0 * isp * (r.summary["cf_sl_div"] - r.summary["d_cf_bl"] - r.summary["d_cf_kin"]) / r.summary["cf_amb"], 1e-6, "thrust coefficients less the losses"),
            ("isp_div_s", isp * r.summary["cf_sl_div"] / r.summary["cf_amb"], 1e-6, "thrust coefficients"),
            ("flight_burn_s", burn, 1e-6, "tank volume, 5 % ullage, over flow"), ("liftoff_mass_kg", 32.0 + burn * mdot, 1e-6, "dry mass and propellant by hand")]
    done = set()
    for x in want:
        add("O06", f"metric {x[0]}", mt.get(x[0]).unit, x[1], got[x[0]], x[2], x[3])
        done.add(x[0])
    outer = math.degrees(max(math.atan(math.tan(math.radians(k.helix_deg)) * (a_ + b_ + c_) / (a_ + b_)) for a_, b_, c_ in zip(R, t, h)))
    for n, top, how in (("rib_min_mm", 1e3 * rib.min(), "pitch less width, normal to the channel. The printed channel is closer to the next one at its outer side"),
                        ("channel_min_mm", 1e3 * min((w * lean).min(), h.min()), "configured width normal to the channel, height. The drawn channel is narrower where the wall curves"),
                        ("roof_min_deg", 90 - outer, "helix at the outer side of the channel by hand, before the curve of the wall")):
        ROWS.append(dict(feature="O06", check=f"metric {n}", unit=mt.get(n).unit, reference=f"{top:.8g}", result=f"{got[n]:.8g}", tolerance="up to 15 % below", status="PASS" if 0.85 * top <= got[n] <= top * (1 + 1e-3) else "FAIL", reference_from=how))
        done.add(n)
    add("O06", "metric pressure_margin_bar from the inlet pressure", "bar", (72e5 - p_in - 1.5e5) / 1e5, got["pressure_margin_bar"], 1e-6, "delivery less line loss less jacket inlet")
    from bsep_sim.flight.apogee import dv_estimate
    top = dv_estimate(isp, 32.0 + burn * mdot, burn * mdot, burn, math.radians(85))[1]
    ROWS.append(dict(feature="O06", check="metric apogee_m below the drag-free height", unit="m", reference=f"{top:.6g}", result=f"{got['apogee_m']:.6g}", tolerance="below",
                     status="PASS" if 0 < got["apogee_m"] < top else "FAIL", reference_from="rocket equation less gravity"))
    done.add("apogee_m")
    for m in mt.M:
        if m.name not in done:
            ROWS.append(dict(feature="O06", check=f"metric {m.name}", unit=m.unit, reference="", result="", tolerance="", status="NOT CHECKED", reference_from="no independent value here"))


# --- O06: known optimum and brute force ----------------------------------------------------------------------------------------------------------------------
def optimum():
    from scipy.optimize import brentq
    from bsep_sim.nozzle import performance
    from bsep_sim.optimise import Method, Objective, Study, StudySpec, Variable
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.thermochem import cea
    d = demo(cooling=None, feed=None, deposit=None, gas_side=None, **LIGHT)
    d["chamber"] = dict({k: v for k, v in d["chamber"].items() if k != "thrust"}, r_t=0.0126)
    o = EngineConfig.model_validate(d).operating
    root = brentq(lambda e: o.pc / performance.cea_pc_over_pe(o.pc, o.of, e, o.ipa_dfh_source, o.frozen) - o.p_amb, 3, 16)
    s = Study(StudySpec(name="eps", base=d, variables=[Variable(path="chamber.eps", low=3, high=16)], objectives=[Objective(metric="thrust_N", sense="max")],
                        method=Method(popsize=10, maxiter=30, refine="coordinate", refine_evals=80, tol=1e-8)), workers=0).run()
    add("O06", "area ratio of most sea-level thrust", "-", root, float(s.best["chamber.eps"]), 5e-3, "exit pressure equals ambient (root on CEA)")
    ofs = [1.0 + 0.001 * i for i in range(1201)]
    isp = [cea.performance(o.pc, of, 6.0, o.ipa_dfh_source, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop).isp_amb for of in ofs]
    s = Study(StudySpec(name="of", base=d, variables=[Variable(path="operating.of", low=1.0, high=2.2)], objectives=[Objective(metric="isp_ideal_s", sense="max")],
                        method=Method(popsize=10, maxiter=30, refine="coordinate", refine_evals=80, tol=1e-8)), workers=0).run()
    add("O06", "O/F of most ideal Isp", "-", ofs[isp.index(max(isp))], float(s.best["operating.of"]), 0.01, "scan of 1201 CEA points", relative=False)
    add("O06", "most ideal Isp", "s", 0.93 * max(isp), float(s.best["obj:isp_ideal_s@worst"]), 1e-4, "scan of 1201 CEA points")


def light(of=None, pc=None, height=None, helix=None, scale=None):
    d = demo(**LIGHT)
    c = d["cooling"][0]
    c["n_stations"] = 40
    if of is not None:
        d["operating"]["of"] = of
    if pc is not None:
        d["operating"]["pc"] = pc * 1e5
    if height is not None:
        c["height"]["throat"] = height * 1e-3
    if helix is not None:
        c["helix_deg"] = helix
    if scale is not None:
        d["gas_side"]["scale"] = scale
    return d


def lin(a, b, n):
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def on_limit(h):
    """(peak wall, height, helix) where the pressure to spare is 10 bar at this channel height."""
    from scipy.optimize import brentq
    x = brentq(lambda a: direct(light(height=h, helix=a))[2] - 10.0, 20.0, 40.0, xtol=1e-4)
    return direct(light(height=h, helix=x))[0], h, x


def brute(ex):
    """The example study of the repository against a 21 x 21 grid run by a plain loop."""
    from bsep_sim.optimise import Study, StudySpec
    H, X = lin(1.0, 2.0, 21), lin(15.0, 40.0, 21)
    pts = list(itertools.product(H, X))
    got = list(ex.map(direct, [light(height=h, helix=x) for h, x in pts], chunksize=8))
    ok = [(g[0], p) for g, p in zip(got, pts) if g is not None and g[2] >= 10.0]
    best, at = min(ok)
    s = Study(StudySpec.from_yaml(ROOT / "configs/studies/demo_channels.yaml"), workers=4).run()
    b = s.best
    val = float(b["obj:T_wg_max_K@worst"])
    ROWS.append(dict(feature="O06", check="coolest wall of the example study, not above the best grid point", unit="K", reference=f"{best:.6g}", result=f"{val:.6g}", tolerance="at most",
                     status="PASS" if val <= best + 0.05 else "FAIL", reference_from=f"grid of {len(pts)} designs, {len(ok)} inside the limit"))
    add("O06", "channel height of that design", "mm", at[0], float(b["cooling.0.height.throat"]), H[1] - H[0], "grid, one cell", relative=False)
    add("O06", "helix angle of that design", "deg", at[1], float(b["cooling.0.helix_deg"]), X[1] - X[0], "grid, one cell", relative=False)
    edge = list(ex.map(on_limit, lin(1.0, 1.2, 21)))
    T, h, x = min(edge)
    add("O06", "coolest wall on the pressure limit", "K", T, val, 0.1, "helix angle solved for the limit at 21 heights", relative=False)
    add("O06", "helix angle on the pressure limit", "deg", x, float(b["cooling.0.helix_deg"]), 0.5, "helix angle solved for the limit at 21 heights", relative=False)


# --- O07 -----------------------------------------------------------------------------------------------------------------------------------------------------
def robust(ex):
    """Most ideal Isp with a wall limit (the published heat load governs) and a coolant outlet floor (the lowest heat load governs)."""
    from bsep_sim.engine.band import over_prediction_cases
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.optimise import Constraint, Method, Objective, Study, StudySpec, Variable
    cases = over_prediction_cases(EngineConfig.model_validate(light()), [1.3, 3.1])
    scale = {k: v["gas_side"]["scale"] for k, v in cases.items()}
    rise = {k: direct(light(scale=s))[1] - 293.15 for k, s in scale.items()}
    for k, want in (("over_1.3x", 1.3), ("over_3.1x", 3.1)):
        add("O07", f"coolant rise of the design over that of case {k}", "-", want, rise["over_1x"] / rise[k], 5e-3, "the definition of the residual, one analysis each")
    O, P = lin(1.0, 1.6, 21), lin(25.0, 45.0, 21)
    pts = list(itertools.product(O, P))
    jobs = [light(of=o, pc=p, scale=s) for o, p in pts for s in scale.values()]
    got = list(ex.map(direct, jobs, chunksize=8))
    lim, floor, n = 1130.0, 329.0, len(scale)
    ok, one = [], []
    for i, pt in enumerate(pts):
        g = got[n * i:n * i + n]
        if None in g:
            continue
        if max(x[0] for x in g) <= lim and min(x[1] for x in g) >= floor:
            ok.append((max(x[3] for x in g), pt))
        if g[0][0] <= lim and g[0][1] >= floor:
            one.append((g[0][3], pt))
    if not ok:
        raise SystemExit("robust check: the grid has no feasible point")
    best, at = max(ok)
    base = light()
    kw = dict(base=base, variables=[Variable(path="operating.of", low=1.0, high=1.6), Variable(path="operating.pc", low=25, high=45, scale=1e5)], objectives=[Objective(metric="isp_ideal_s", sense="max")],
              constraints=[Constraint(metric="T_wg_max_K", op="<=", limit=lim), Constraint(metric="T_coolant_out_K", op=">=", limit=floor)],
              method=Method(popsize=10, maxiter=20, refine="coordinate", refine_evals=80), ipa_table=True)
    s = Study(StudySpec(name="robust", cases=cases, **kw), workers=4).run()
    b = s.best
    val = float(b["obj:isp_ideal_s@worst"]) if b else math.nan
    ROWS.append(dict(feature="O07", check="robust ideal Isp, not below the best grid point", unit="s", reference=f"{best:.6g}", result=f"{val:.6g}", tolerance="at least", status="PASS" if val >= best - 0.01 else "FAIL",
                     reference_from=f"grid of {len(pts)} designs in {n} cases, {len(ok)} work in every case, {len(one)} in the published case alone"))
    again = [direct(light(of=float(b["operating.of"]), pc=float(b["operating.pc"]), scale=q)) for q in scale.values()]
    add("O07", "worst wall of that design", "K", max(x[0] for x in again), float(b["con:T_wg_max_K@worst"]), 1e-9, "three separate analyses")
    add("O07", "worst coolant outlet of that design", "K", min(x[1] for x in again), float(b["con:T_coolant_out_K@worst"]), 1e-9, "three separate analyses")
    ROWS.append(dict(feature="O07", check="the robust design meets both limits in every case", unit="", reference="", result=f"wall {max(x[0] for x in again):.5g} K, outlet {min(x[1] for x in again):.5g} K",
                     tolerance=f"{lim:g} K, {floor:g} K", status="PASS" if max(x[0] for x in again) <= lim + 1e-6 and min(x[1] for x in again) >= floor - 1e-6 else "FAIL", reference_from="three separate analyses"))


# --- O09, O10, O11 --------------------------------------------------------------------------------------------------------------------------------------------
def parallel():
    from bsep_sim.optimise import Study, StudySpec
    s = StudySpec.from_yaml(ROOT / "configs/studies/demo_channels.yaml")
    s = s.model_copy(update=dict(method=s.method.model_copy(update=dict(name="grid", levels=6, refine=None))))
    t = time.perf_counter()
    a = Study(s, workers=0).run().designs
    t1 = time.perf_counter() - t
    t = time.perf_counter()
    b = Study(s, workers=4).run().designs
    t4 = time.perf_counter() - t
    cols = [c for c in a.columns if c not in ("elapsed_s",)]
    ROWS.append(dict(feature="O09", check="designs that differ between 1 and 4 processes", unit="", reference="0", result=str(int((a[cols].fillna(-1) != b[cols].fillna(-1)).any(axis=1).sum())), tolerance="0",
                     status="PASS" if a[cols].equals(b[cols]) else "FAIL", reference_from=f"the same {len(a)} designs in one process, bit for bit"))
    ROWS.append(dict(feature="O09", check="speed-up with 4 processes on 4 cores", unit="-", reference="2", result=f"{t1 / t4:.2f}", tolerance="at least", status="PASS" if t1 / t4 >= 2 else "FAIL", reference_from="wall clock, start of the processes included"))


def tiers():
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.server import compute
    full = EngineConfig.model_validate(demo())
    c40, c120 = EngineConfig.model_validate(light()), EngineConfig.model_validate(demo(**LIGHT))

    def ms(f, n=9):
        f()
        t = []
        for _ in range(n):
            q = time.perf_counter()
            f()
            t.append(time.perf_counter() - q)
        return 1e3 * statistics.median(t)
    of = itertools.count()
    vary = lambda c: c.model_copy(update=dict(operating=c.operating.model_copy(update=dict(of=1.2 + 1e-4 * next(of)))))          # so that no cache holds the answer
    clock = "median of 9 calls, each at another O/F"
    below("O10", "sizing and CEA", "ms", 50, ms(lambda: compute.tier1(vary(full))), clock)
    below("O10", "cooling march, 40 stations", "ms", 1000, ms(lambda: analyze(vary(c40), ipa_table=True)), clock)
    below("O10", "cooling march, 120 stations", "ms", 1000, ms(lambda: analyze(vary(c120), ipa_table=True)), clock)
    k = demo(**LIGHT)
    k["cooling"][0]["n_stations"] = 480
    fine = analyze(EngineConfig.model_validate(k)).summary
    fast = analyze(c40, ipa_table=True).summary
    add("O10", "peak wall of the 40-station march with the property table", "K", fine["T_wg_max"], fast["T_wg_max"], 5e-3, "480 stations, direct properties")
    add("O10", "jacket drop of the same march", "bar", fine["c0_IPA_dp"] / 1e5, fast["c0_IPA_dp"] / 1e5, 2e-2, "480 stations, direct properties")
    add("O10", "throat radius of the sizing tier", "mm", fine["r_t_mm"], compute.tier1(full)["geometry"]["r_t"] * 1e3, 1e-9, "full analysis")


def runner():
    from bsep_sim import cli
    with tempfile.TemporaryDirectory() as tmp:
        code = cli.main(["optimise", str(ROOT / "configs/studies/demo_channels.yaml"), "-o", tmp])
        rows = list(csv.DictReader((Path(tmp) / "designs.csv").open(encoding="utf-8")))
        svg = Path(tmp) / "study.svg"
        marks = svg.read_text(encoding="utf-8").count("<use ") if svg.is_file() else 0
        best = (Path(tmp) / "best_config.yaml").read_text(encoding="utf-8")
    ROWS.append(dict(feature="O11", check="exit code of bsep optimise", unit="", reference="0", result=str(code), tolerance="0", status="PASS" if code == 0 else "FAIL", reference_from="command line"))
    pick = rows[:: max(1, len(rows) // 12)]
    worst = max(abs(direct(light(height=float(r["cooling.0.height.throat"]), helix=float(r["cooling.0.helix_deg"])))[0] - float(r["T_wg_max_K@base"])) for r in pick)
    add("O11", f"peak wall in the CSV, largest difference of {len(pick)} rows", "K", 0.0, worst, 1e-9, "each row analysed again by a plain call", relative=False)
    import yaml
    low = min((r for r in rows if r["feasible"] == "True"), key=lambda r: float(r["T_wg_max_K@base"]))
    add("O11", "helix angle of the saved best design", "deg", float(low["cooling.0.helix_deg"]), yaml.safe_load(best)["cooling"][0]["helix_deg"], 1e-9, "lowest feasible row of the CSV", relative=False)
    ROWS.append(dict(feature="O11", check="marks in the plot", unit="", reference=str(len(rows)), result=str(marks), tolerance="at least", status="PASS" if marks >= len(rows) else "FAIL", reference_from="rows of the CSV"))


# --- O12: the sensitivity over stated ranges ------------------------------------------------------------------------------------------------------------------
def stated():
    """Indices from a product rule of 8 x 8 Gauss points, which needs no random sample, and the extremes on a 15 x 15 grid."""
    import numpy as np
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.optimise import global_sens as gs, sensitivity as se
    cfg = EngineConfig.model_validate(demo())
    outs = ["T_wg_max_K", "jacket_dp_bar"]
    r = gs.analyse(cfg, "sobol", n=128, outputs=outs, stations=40)
    base, *_ = se.prepare(cfg, outs, 40)
    box = {i["name"]: (i["lo"] / se.INPUTS[i["name"]].unit_scale, i["hi"] / se.INPUTS[i["name"]].unit_scale) for i in r.inputs}
    a, b = list(box)

    def grid(u, v):
        jobs = [(se.perturb(se.perturb(base, se.INPUTS[a], box[a][0] + p * (box[a][1] - box[a][0])), se.INPUTS[b], box[b][0] + q * (box[b][1] - box[b][0])), True, True, outs) for p in u for q in v]
        with ProcessPoolExecutor(4) as ex:
            y = [x[0] for x in ex.map(se._job, jobs, chunksize=4)]
        return {o: np.array([z[o] for z in y]).reshape(len(u), len(v)) for o in outs}
    x, w = np.polynomial.legendre.leggauss(8)
    x, w = 0.5 * (x + 1), 0.5 * w
    G, D = grid(x, x), grid(np.linspace(0, 1, 15), np.linspace(0, 1, 15))
    for o in outs:
        Y = G[o]
        mean, var = w @ Y @ w, w @ (Y ** 2) @ w - (w @ Y @ w) ** 2
        va, vb = w @ (Y @ w - mean) ** 2, w @ (w @ Y - mean) ** 2
        for n, first, total in ((a, va / var, 1 - vb / var), (b, vb / var, 1 - va / var)):
            q = next(z for z in r.rows if z["output"] == o and z["input"] == n)
            add("O12", f"{o}: first-order index of {n}", "-", first, q["first"], 0.1, "8 x 8 Gauss points", relative=False)
            add("O12", f"{o}: total index of {n}", "-", total, q["total"], 0.1, "8 x 8 Gauss points", relative=False)
        span = float(np.ptp(D[o]))
        for end, f in (("lowest", np.min), ("highest", np.max)):
            add("O12", f"{o}: {end} over the ranges", "K" if o.endswith("K") else "bar", float(f(D[o])), r.worst[o]["low" if end == "lowest" else "high"], 0.01 * span, "15 x 15 grid, 1 % of the spread", relative=False)


# --- O14: the fast what-if surface against the march -----------------------------------------------------------------------------------------------------------
def fast():
    import numpy as np
    from scipy.stats import qmc
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.optimise import sensitivity as se, surrogate as su
    cfg = EngineConfig.model_validate(demo())
    box = {"of": (0.96, 1.44), "pc": (32.0, 48.0), "channel_height": (1.12, 1.68)}
    s = su.build(cfg, box, stations=40)
    base, outs, *_ = se.prepare(cfg, list(su.OUTPUTS), 40)
    lo, hi = np.array(list(box.values())).T
    X = lo + qmc.Sobol(3, seed=77).random(64) * (hi - lo)

    def conf(x):
        d = base
        for n, v in zip(box, x):
            d = se.perturb(d, se.INPUTS[n], v / se.INPUTS[n].unit_scale)
        return d
    with ProcessPoolExecutor(4) as ex:
        Y = [y[0] for y in ex.map(se._job, [(conf(x), True, True, outs) for x in X], chunksize=4)]
    A = [su.ask(s, dict(zip(box, map(float, x))))["values"] for x in X]
    for o in outs:
        e = np.array([a[o]["value"] - y[o] for a, y in zip(A, Y)])
        below("O14", f"{o}: largest error at 64 new points", s["outputs"][o]["unit"], 2 * s["error"][o]["largest"], float(np.abs(e).max()), "twice the largest held-out error that the surface states")
        below("O14", f"{o}: share of 64 new points outside the stated error", "-", 0.1, float((np.abs(e) > s["error"][o]["largest"]).mean()), "the stated error is the largest of 40 points, so about 1 in 41 new ones is expected outside")


def main():
    quiet.known()
    import logging
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    library()
    optimum()
    tiers()
    parallel()
    with ProcessPoolExecutor(4) as ex:
        brute(ex)
        robust(ex)
    runner()
    stated()
    fast()
    for r in ROWS:
        r["note"] = NOTES.get(r["check"], "")
    ROWS.sort(key=lambda r: r["feature"])
    with OUT.open("w", newline="", encoding="utf-8") as f:
        f.write("# Optimiser and study parts against independent answers, demo engine. Written by tools/validate_optimiser.py. Times are from the machine that wrote the file (4 cores).\n")
        w = csv.DictWriter(f, ROWS[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(ROWS)
    for r in ROWS:
        print(f"{r['status']:12s}{r['feature']} {r['check']}: {r['result']} against {r['reference']} {r['unit']} ({r['tolerance']}), {r['reference_from']}")
    bad = [r for r in ROWS if r["status"] == "FAIL"]
    print(f"{len(ROWS)} rows, {len(bad)} failed, {sum(r['status'] == 'NOT CHECKED' for r in ROWS)} not checked. Written to {OUT.relative_to(ROOT)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
