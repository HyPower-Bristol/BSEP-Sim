# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 as-printed hot-wall roughness study (todo A20): can the engine survive a rough hot wall, and what is the cheapest way?
All results UNVALIDATED (gas_side.roughness, Norris form on Bartz; Boldman validation pending). Wall limit 1255 K.
Usage: e5_roughness_study.py finish | design | levers | sens | check      (writes data/e5/e5_roughness_study_*.csv)
Searches use the IPA property table (analyze(ipa_table=True), about 1.5 s); finalists are confirmed with direct properties (check)."""
import copy
import os
from functools import partial
import math
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

CFG = ROOT / "configs/e5_60bar_2kN_design.yaml"
LIMIT, RIB_MIN, CH_MIN, TOUT_MAX = 1255.0, 1.1e-3, 1.5e-3, 600.0
RIB_HOT_MAX = 1.9e-3     # search guard: rib normal width over the hot stretch x = -12..+8 mm (design has 1.84); the 1-D march cannot see a hot spot over a wider rib
RA_KS = {25: 25e-6, 50: 50e-6, 75: 4.43 * math.sqrt(math.pi / 2) * 13.5e-6}        # 75 = Ra 13.5 um -> k_rms -> ks (Flack-Schultz, Sk 0)
OUT = ROOT / "data/e5"


def base():
    d = yaml.safe_load(open(CFG))
    d["structures"], d["losses"], d["transient"] = None, None, None
    return d


def geom():
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    r = analyze(EngineConfig.model_validate(base()), run_regen=False)
    return float(r.contour.segments[0][2]), float(r.contour.x_injector), float(r.contour.x_exit), float(r.contour.r_t)


def ev(d, table=True):
    """Analyse config dict d. Returns metrics dict or dict(error=...)."""
    from bsep_sim.engine.analysis import analyze, stations
    from bsep_sim.engine.config import EngineConfig
    try:
        r = analyze(EngineConfig.model_validate(d), ipa_table=table)
    except (RuntimeError, ValueError) as e:
        return dict(error=str(e)[:80])
    st, s = stations(r), r.summary
    x, T = st["x"], st["T_wg"]
    xc = float(r.contour.segments[0][2])
    i = int(np.argmax(T))
    bar, thr = x < xc, np.abs(x) <= 0.01
    q = r.circuits[0]
    sec = [q["channels"].section(float(xx), float(r.contour.radius(xx))) for xx in x]
    rib, wn, hh = min(c[4] for c in sec), min(c[0] for c in sec), min(c[1] for c in sec)
    rib_hot = max(c[4] for c, xx in zip(sec, x) if -0.012 <= xx <= 0.008)
    f = lambda m: float(T[m].max()) if m.any() else float("nan")
    return dict(T_peak=float(T[i]), x_peak_mm=1e3 * float(x[i]), T_barrel=f(bar), T_conv_to_throat=f((x >= xc) & (x <= 0)), T_div=f(x > 0),
                T_throat_window=f(thr), T_wc_max=float(st["T_wc"].max()), T_out=float(s["c0_IPA_T_out"]), dp_bar=s["c0_IPA_dp"] / 1e5,
                spare_bar=s["fuel_p_margin"] / 1e5, spare_1p5dp_bar=s["fuel_p_margin"] / 1e5 - 0.5 * s["c0_IPA_dp"] / 1e5,
                rib_min_mm=1e3 * rib, rib_max_hot_mm=1e3 * rib_hot, w_min_mm=1e3 * wn, h_min_mm=1e3 * hh, Q_kW=s["Q_jacket"] / 1e3, q_max=s["q_max"] / 1e6,
                F_throat=s.get("gas_rough_F_throat", 1.0), ks_plus_throat=s.get("gas_rough_ks_plus_throat", 0.0), isp_sl=s["isp_sl"],
                mdot_fuel=s["mdot_fuel"], v_max=float(st["velocity"].max()) if "velocity" in st else float("nan"))


INTERVALS = None        # tool-level hook: list of (x0, x1) m treated smooth; the config's single finished_from/to cannot hold two regions


def _patch_intervals():
    from bsep_sim.heat import roughness as rg
    if getattr(rg.RoughGas, "_multi", False):
        return
    old = rg.RoughGas.ks_at

    def ks_at(self, x):
        if INTERVALS is not None and any(a <= x <= b for a, b in INTERVALS):
            return 0.0
        return old(self, x)
    rg.RoughGas.ks_at, rg.RoughGas._multi = ks_at, True


def ev_multi(d, intervals, table=True):
    """ev() with several finished intervals (monkeypatch of RoughGas.ks_at in this process only; bsep_sim is not edited)."""
    global INTERVALS
    _patch_intervals()
    INTERVALS = list(intervals)
    d = copy.deepcopy(d)
    d["gas_side"]["roughness"].update(finished_from=1.0, finished_to=1.001)       # a dummy region far downstream, the real ones are INTERVALS
    try:
        return ev(d, table)
    finally:
        INTERVALS = None


def with_rough(d, ks, sb="nikuradse_5", fin=None):
    d = copy.deepcopy(d)
    if ks:
        rr = {"ks": ks, "smooth_below": sb}
        if fin:
            rr.update(finished_from=fin[0], finished_to=fin[1])
        d["gas_side"]["roughness"] = rr
    return d


def _finish(a):
    ks, fa, fb, sb = a
    return dict(ks_um=ks * 1e6, fin_from_mm=fa * 1e3, fin_to_mm=fb * 1e3, smooth_below=sb, **ev(with_rough(base(), ks, sb, (fa, fb))))


def finish():
    xc, xi, xe, rt = geom()
    froms = [xi - 1e-3, -0.200, -0.150, -0.100, -0.060, -0.040, xc, -0.020, -0.010, -0.005, 0.0]
    tos = [0.0, 0.002, 0.005, 0.008, 0.010, 0.015, 0.020, 0.030, 0.050, xe]
    jobs = [(RA_KS[k], fa, fb, "nikuradse_5") for k in (25, 50, 75) for fa in froms for fb in tos if fb >= fa]
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(_finish, jobs, chunksize=4))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "e5_roughness_study_finish.csv", index=False, float_format="%.6g")
    return df


def _patch(a):
    ks, e, tail = a
    xc, xi, xe, rt = geom()
    iv = [(xi - 1e-3, e)] + ([(xc, xe)] if tail else [])
    return dict(ks_um=ks * 1e6, patch_to_mm=e * 1e3, throat_zone_finished=tail, **ev_multi(with_rough(base(), ks), iv))


def patch():
    """Injector-end patch alone (convergent start to exit finished, or not): where must the barrel's finished patch end."""
    xc, xi, xe, rt = geom()
    ends = [xi - 1e-3] + [v * 1e-3 for v in (-254, -252, -251, -250, -249, -248, -246, -244, -240, -230, -200)]
    jobs = [(RA_KS[k], e, True) for k in (25, 50, 75) for e in ends]
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(_patch, jobs))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "e5_roughness_study_patch.csv", index=False, float_format="%.6g")
    return df


def _zone(a):
    ks, fa, fb = a
    xc, xi, xe, rt = geom()
    return dict(ks_um=ks * 1e6, zone_from_mm=fa * 1e3, zone_to_mm=fb * 1e3, **ev_multi(with_rough(base(), ks), [(xi - 1e-3, -0.240), (fa, fb)]))


def zone():
    """Injector patch fixed (injector face to x = -240 mm, enough for ks 25 to 75), map the throat-side finished zone start and end."""
    xc, xi, xe, rt = geom()
    froms = [-0.060, -0.040, xc, -0.020, -0.015, -0.010, -0.007, -0.005, -0.003, -0.002, -0.001, 0.0]
    tos = [0.0, 0.001, 0.002, 0.003, 0.004, 0.005, 0.006, 0.008, 0.010, 0.012, 0.015, 0.020]
    jobs = [(RA_KS[k], fa, fb) for k in (25, 50, 75) for fa in froms for fb in tos if fb >= fa]
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(_zone, jobs, chunksize=4))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "e5_roughness_study_zone.csv", index=False, float_format="%.6g")
    return df


def zone2():
    """Fine start of the throat-side zone, end fixed at the least that works for each ks (patch as in zone())."""
    xc, xi, xe, rt = geom()
    jobs = [(RA_KS[k], fa * 1e-3, fb * 1e-3) for k, fb in ((25, 2), (50, 6), (75, 12)) for fa in (-20, -18, -16, -15, -14, -13, -12, -11, -10)]
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(_zone, jobs))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "e5_roughness_study_zone_fine.csv", index=False, float_format="%.6g")
    return df


# ---- Q2: channel design under the print and feed limits -----------------------------------------------------------------------
NAMES = ["n", "split", "x1", "x2", "a_b", "a_t", "a_d", "w_b", "w_t", "w_d", "h_b", "h_t", "h_d", "xa", "xb"]
V0 = dict(n=9, split=1, x1=-2.9, x2=7.5, a_b=65.0, a_t=65.0, a_d=65.0, w_b=1.5, w_t=1.5, w_d=1.5, h_b=3.0, h_t=1.5, h_d=3.0, xa=-1.5, xb=0.4)
BOUNDS = dict(n=(6, 14), split=(0, 1), x1=(-4.5, -1.8), x2=(1.0, 9.0), a_b=(35, 75), a_t=(35, 75), a_d=(35, 75), w_b=(1.5, 3.0), w_t=(1.5, 3.0),
              w_d=(1.5, 3.0), h_b=(1.5, 4.0), h_t=(1.5, 3.0), h_d=(1.5, 4.0), xa=(-3.0, -0.6), xb=(0.0, 2.5))


def design(v, ks, sb="nikuradse_5", fin=None):
    """Config dict for channel variables v (dict NAMES). Angles in deg, widths/heights in mm (w = normal width), x in x/r_t. Roof: 45 deg, nozzle up."""
    d = with_rough(base(), ks, sb, fin)
    c = d["cooling"][0]
    c["n_channels"] = int(round(v["n"]))
    hx = [(-40.0, v["a_b"]), (-3.0, v["a_b"]), (-0.8, v["a_t"]), (0.8, v["a_t"]), (2.5, v["a_d"]), (10.0, v["a_d"])]
    wn = [(-40.0, v["w_b"]), (-3.0, v["w_b"]), (-0.8, v["w_t"]), (0.8, v["w_t"]), (2.5, v["w_d"]), (10.0, v["w_d"])]
    c["helix_points"] = [list(p) for p in hx]
    c["helix_deg"] = float(v["a_t"])
    c["width"]["points"] = [[x, 1e-3 * w / math.cos(math.radians(np.interp(x, *zip(*hx))))] for x, w in wn]
    xa, xb = v["xa"], v["xb"]
    c["height"]["points"] = [[-40.0, 1e-3 * v["h_b"]], [xa - 1.2, 1e-3 * v["h_b"]], [xa, 1e-3 * v["h_t"]], [xb, 1e-3 * v["h_t"]], [xb + 1.2, 1e-3 * v["h_d"]],
                             [10.0, 1e-3 * v["h_d"]]]
    if v["split"] >= 0.5:
        c["split_outside"] = [float(v["x1"]), float(v["x2"])]
    else:
        c.pop("split_outside", None)
    return d


def feasible(m, floor=0.0):
    """Violation score (0 = feasible): rib >= 1.1 mm, channel >= 1.5 mm, fuel spare >= 0, coolant out <= 600 K."""
    return (max(0.0, RIB_MIN * 1e3 - m["rib_min_mm"]) / 0.1 + max(0.0, CH_MIN * 1e3 - m["w_min_mm"] - 1e-9) / 0.05 + max(0.0, CH_MIN * 1e3 - m["h_min_mm"] - 1e-9) / 0.05
            + max(0.0, m["rib_max_hot_mm"] - RIB_HOT_MAX * 1e3) / 0.1 + max(0.0, floor - m["spare_bar"]) / 0.2 + max(0.0, m["T_out"] - TOUT_MAX) / 10.0)


def cost(x, ks, spare_floor=0.0):
    v = dict(zip(NAMES, x))
    m = ev(design(v, ks))
    if "error" in m:
        return 5000.0
    viol = feasible(m, spare_floor)
    return m["T_peak"] + 60.0 * viol


def wall2d(d, xs_mm, table=True):
    """2-D conduction check (tools/verify_wall2d.py, 1.0 mm cooled closeout) of the hot-wall maximum at stations nearest xs_mm:
    [(x mm, 1-D T_wg, 2-D max at channel centre, 2-D max over the rib, rib mm)]. Planar cell, reads up to about 16 K high at the throat (curvature left out)."""
    import verify_wall2d as w2
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    r = analyze(EngineConfig.model_validate(d), ipa_table=table)
    q = r.circuits[0]
    a, ch, out = q["legs"][0].arrays(), q["channels"], []
    for xm in xs_mm:
        i = int(abs(a["x"] - xm * 1e-3).argmin())
        x = float(a["x"][i])
        w, h, t, _, b, *_ = ch.section(x, float(r.contour.radius(x)))
        o, *_ = w2.solve_cell(r.gas, x, r.liner.conductivity, w, b, t, h, float(a["h_c"][i]), float(a["T_b"][i]), 1.0e-3)
        out.append((round(1e3 * x, 1), round(float(a["T_wg"][i])), round(o["T_wg_at_channel"]), round(o["T_wg_at_rib"]), round(1e3 * b, 2)))
    return out


def optimise(ks_um, spare_floor, popsize=6, maxiter=35, seed=1):
    from scipy.optimize import differential_evolution
    ks = RA_KS[ks_um]
    b = [BOUNDS[k] for k in NAMES]
    x0 = [V0[k] for k in NAMES]
    integ = [k in ("n", "split") for k in NAMES]
    o = differential_evolution(cost, b, args=(ks, spare_floor), popsize=popsize, maxiter=maxiter, seed=seed, tol=1e-4, polish=False, workers=10,
                               updating="deferred", integrality=integ, x0=x0, init="sobol")
    v = dict(zip(NAMES, o.x))
    return v


def design2(jobs=((25, 0.0), (50, 0.0), (75, 0.0), (25, -6.0)), popsize=8, maxiter=30):
    """Second, larger search: population seeded with the designs found so far, spare floor swept (a negative floor is a fuel pressure the stand does not
    have: it shows what the roughness would cost in feed pressure)."""
    from scipy.optimize import differential_evolution
    rng = np.random.default_rng(3)
    known = [[float(r[k]) for k in NAMES] for _, r in pd.read_csv(OUT / "e5_roughness_study_design_raw.csv").iterrows()] + [[V0[k] for k in NAMES]]
    lo, hi = np.array([BOUNDS[k][0] for k in NAMES]), np.array([BOUNDS[k][1] for k in NAMES])
    integ = [k in ("n", "split") for k in NAMES]
    rows, out = [], OUT / "e5_roughness_study_design2_raw.csv"
    for k, floor in jobs:
        if True:
            pop = lo + rng.random((popsize * len(NAMES) - len(known), len(NAMES))) * (hi - lo)
            pop = np.vstack([known, pop])
            o = differential_evolution(cost, list(zip(lo, hi)), args=(RA_KS[k], floor), maxiter=maxiter, seed=4, tol=1e-5, polish=False, workers=10,
                                       updating="deferred", integrality=integ, init=pop)
            v = dict(zip(NAMES, o.x))
            m = ev(design(v, RA_KS[k]))
            rows.append(dict(ks_um=k, spare_floor=floor, cost=o.fun, nit=o.nit, **v, **m))
            pd.DataFrame(rows).to_csv(out, index=False, float_format="%.6g")
            print(k, floor, round(o.fun, 1), o.nit, {a: round(float(b), 2) for a, b in m.items() if a in ("T_peak", "dp_bar", "spare_bar", "rib_min_mm", "T_out")}, flush=True)


def design3(ks_um=25, floor=0.0, ns=(None,), frac=0.2, popsize=12, maxiter=40, seed=7):
    """Polish: DE in a box of +-frac of each variable's range around the best design2 row, n and split fixed (ns: list of n to try, None = the best row's)."""
    from scipy.optimize import differential_evolution
    df = pd.concat([pd.read_csv(f) for f in (OUT / "e5_roughness_study_design_raw.csv", OUT / "e5_roughness_study_design2_raw.csv",
                                             OUT / "e5_roughness_study_design3_raw.csv") if f.exists()])
    best = df[(df.ks_um == ks_um) & (df.spare_floor == floor)].sort_values("T_peak").iloc[0]
    names = [k for k in NAMES if k not in ("n", "split")]
    lo = np.array([max(BOUNDS[k][0], best[k] - frac * (BOUNDS[k][1] - BOUNDS[k][0])) for k in names])
    hi = np.array([min(BOUNDS[k][1], best[k] + frac * (BOUNDS[k][1] - BOUNDS[k][0])) for k in names])
    out = OUT / (f"e5_roughness_study_design3_raw{os.environ.get('D3TAG', '')}.csv")
    rows = pd.read_csv(out).to_dict("records") if out.exists() else []
    for n in ns:
        n = int(best["n"]) if n is None else n
        fixed = dict(n=n, split=best["split"])
        f = partial(cost_fixed, names=names, fixed=fixed, ks=RA_KS[ks_um], floor=floor)
        o = differential_evolution(f, list(zip(lo, hi)), maxiter=maxiter, popsize=popsize, seed=seed, tol=1e-6, polish=False, workers=10, updating="deferred",
                                   x0=[best[k] for k in names])
        v = {**dict(zip(names, o.x)), **fixed}
        m = ev(design(v, RA_KS[ks_um]))
        rows.append(dict(ks_um=ks_um, spare_floor=floor, cost=o.fun, nit=o.nit, **v, **m))
        pd.DataFrame(rows).to_csv(out, index=False, float_format="%.6g")
        print(ks_um, floor, n, round(o.fun, 1), o.nit, {a: round(float(b), 2) for a, b in m.items() if a in ("T_peak", "dp_bar", "spare_bar", "rib_min_mm", "T_out")}, flush=True)


def cost_fixed(x, names, fixed, ks, floor):
    return cost([{**dict(zip(names, x)), **fixed}[k] for k in NAMES], ks, floor)


def design_run():
    """Differential evolution per ks and fuel-spare floor (0 bar, and 4.75 bar = no more jacket dp than the design's 10.1 bar)."""
    rows = []
    for floor in (0.0, 4.7):
        for k in (25, 50, 75):
            v = optimise(k, floor)
            m = ev(design(v, RA_KS[k]))
            rows.append(dict(ks_um=k, spare_floor=floor, **v, **m))
            pd.DataFrame(rows).to_csv(OUT / "e5_roughness_study_design_raw.csv", index=False, float_format="%.6g")
            print(k, floor, {a: round(float(b), 2) for a, b in {**v, **m}.items() if a != "error"}, flush=True)


SK = {-0.3: 0.7 ** 1.37, 0.0: 1.0, 0.3: 1.3 ** 1.37}     # Flack-Schultz ks multiplier (1+Sk)^1.37 relative to Sk = 0


def _sens(a):
    kind, ks_um, sk, sb, extra = a
    ks = RA_KS[ks_um] * SK[sk]
    row = dict(kind=kind, ks_um_nominal=ks_um, skew=sk, ks_um=ks * 1e6, smooth_below=sb)
    if kind == "whole_wall_base":
        return {**row, **ev(with_rough(base(), ks, sb))}
    if kind.startswith("finished"):                  # extra = (patch_to_mm, zone_from_mm, zone_to_mm)
        xc, xi, xe, rt = geom()
        pt, zf, zt = extra
        iv = ([(xi - 1e-3, pt * 1e-3)] if pt is not None else []) + [(zf * 1e-3, zt * 1e-3)]
        return {**row, "patch_to_mm": pt, "zone_from_mm": zf, "zone_to_mm": zt, **ev_multi(with_rough(base(), ks, sb), iv)}
    if kind.startswith("design"):                    # extra = variable dict
        return {**row, **ev(design(extra, ks, sb))}


def sens():
    """Roughness-model sensitivity: smooth criterion (nikuradse_5 / boldman_20) x skewness (-0.3, 0, +0.3) on (a) the whole hot wall as printed on the
    design channels, (b) the finished-zone recipes of the finish study, (c) the best channel designs of design_run (read from the raw csv)."""
    jobs = []
    rec = {25: (-248.0, -11.0, 1.0), 50: (-244.0, -11.0, 5.0), 75: (-240.0, -11.0, 10.0)}
    for sb in ("nikuradse_5", "boldman_20"):
        for sk in (-0.3, 0.0, 0.3):
            for k in (25, 50, 75):
                jobs.append(("whole_wall_base", k, sk, sb, None))
                jobs.append(("finished", k, sk, sb, rec[k]))
                jobs.append(("finished_zone_only", k, sk, sb, (None, rec[k][1], rec[k][2])))
    raw = OUT / "e5_roughness_study_design2_raw.csv"
    if raw.exists():
        d2 = pd.read_csv(raw)
        d2 = pd.concat([d2, pd.read_csv(OUT / "e5_roughness_study_design3_raw.csv")]) if (OUT / "e5_roughness_study_design3_raw.csv").exists() else d2
        d2 = d2[d2.spare_floor == 0].sort_values("T_peak").groupby("ks_um").head(1)
        for _, r in d2.iterrows():
            v = {k: float(r[k]) for k in NAMES}
            for sb in ("nikuradse_5", "boldman_20"):
                for sk in (-0.3, 0.0, 0.3):
                    for k in (25, 50, 75):
                        jobs.append((f"design_for_ks{int(r.ks_um)}_floor{r.spare_floor:g}", k, sk, sb, v))
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(_sens, jobs, chunksize=2))
    pd.DataFrame(rows).to_csv(OUT / "e5_roughness_study_sensitivity.csv", index=False, float_format="%.6g")


def _lever(a):
    kind, ks_um, val = a
    d = with_rough(base(), RA_KS[ks_um])
    if kind == "pc":
        d["operating"]["pc"] = val * 1e5
    else:
        d["operating"]["of"] = val
    return dict(lever=kind, ks_um=ks_um, value=val, **ev(d))


def levers():
    """Information only (decided values stay O/F 1.5, 60 bar): whole hot wall as printed on the design channels, thrust 2 kN, delivery pressure unchanged;
    p_c or O/F varied alone. Channel dimensions are the design's (same metres), so the rib and pitch move with r_t."""
    jobs = [("pc", k, v) for k in (25, 50, 75) for v in (60, 55, 50, 45, 40, 35, 30, 25)]
    jobs += [("of", k, v) for k in (25, 50, 75) for v in (1.5, 1.4, 1.3, 1.2, 1.1, 1.0, 0.9, 0.8)]
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(_lever, jobs))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "e5_roughness_study_levers.csv", index=False, float_format="%.6g")
    return df


def _root(a):
    from scipy.optimize import brentq
    kind, k = a
    lo, hi = (40.0, 60.0) if kind == "pc" else (1.25, 1.5)
    f = lambda v: _lever((kind, k, v))["T_peak"] - LIMIT
    v = brentq(f, lo, hi, xtol=0.01 if kind == "pc" else 0.0005)
    return dict(lever=kind, ks_um=k, value_at_limit=v, **{a: b for a, b in _lever((kind, k, v)).items() if a not in ("lever", "ks_um", "value")})


def levers_root():
    """p_c (bar) or O/F at which the as-printed whole wall just reaches 1255 K (design channels, thrust 2 kN)."""
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(_root, [(l, k) for l in ("pc", "of") for k in (25, 50, 75)]))
    pd.DataFrame(rows).to_csv(OUT / "e5_roughness_study_levers_root.csv", index=False, float_format="%.6g")


def _check(a):
    kind, k, extra = a
    xc, xi, xe, rt = geom()
    if kind == "finish_recipe":
        pt, zf, zt = extra
        iv = [(xi - 1e-3, pt * 1e-3), (zf * 1e-3, zt * 1e-3)]
        d = with_rough(base(), RA_KS[k])
        d["gas_side"]["roughness"].update(finished_from=1.0, finished_to=1.001)
        global INTERVALS
        _patch_intervals()
        INTERVALS = iv
        try:
            m = ev(d, table=False)
            w2 = wall2d(d, [-250, -245, -10, -2, 0, 4, 10, 15, 20, 30], table=False)
        finally:
            INTERVALS = None
    elif kind.startswith("best_design"):
        d = design(extra, RA_KS[k])
        m = ev(d, table=False)
        w2 = wall2d(d, [-250, -10, -2, 0, 4], table=False)
    else:
        d = with_rough(base(), RA_KS[k]) if kind == "as_printed_design" else base()
        m = ev(d, table=False)
        w2 = wall2d(d, [-250, -10, -2, 0, 4], table=False)
    return dict(kind=kind, ks_um=k, zone_to_mm=extra[2] if kind == "finish_recipe" else None, wall2d=str(w2), wall2d_max_channel=max(r[2] for r in w2), wall2d_max_rib=max(r[3] for r in w2), **m)


def check():
    """Finalists with direct IPA properties (no table) and the 2-D wall check: finish recipes (zone.csv/patch.csv conclusions), best channel designs."""
    jobs = [("smooth_design", 0, None), ("as_printed_design", 25, None), ("as_printed_design", 50, None), ("as_printed_design", 75, None),
            ("finish_recipe", 25, (-248.0, -11.0, 1.0)), ("finish_recipe", 50, (-244.0, -11.0, 5.0)), ("finish_recipe", 75, (-240.0, -11.0, 10.0)),
            # zone carried to +20 mm: the 1-D-minimum zone ends leave a 2-D hot spot over the 2.3 mm rib at +10 mm (1273-1292 K); +20 mm clears it
            ("finish_recipe", 25, (-248.0, -11.0, 20.0)), ("finish_recipe", 50, (-244.0, -11.0, 20.0)), ("finish_recipe", 75, (-240.0, -11.0, 20.0))]
    fs = [f for f in (OUT / "e5_roughness_study_design2_raw.csv", OUT / "e5_roughness_study_design3_raw.csv") if f.exists()]
    if fs:
        df = pd.concat([pd.read_csv(f) for f in fs])
        df = df[df.spare_floor == 0].sort_values("T_peak").groupby("ks_um").head(1)
        for _, r in df.iterrows():
            jobs.append((f"best_design_floor{r.spare_floor:g}", int(r.ks_um), {k: float(r[k]) for k in NAMES}))
    jobs = [(kind, k, e) for kind, k, e in jobs]
    with ProcessPoolExecutor(8) as ex:
        rows = list(ex.map(_check, jobs))
    pd.DataFrame(rows).to_csv(OUT / "e5_roughness_study_check.csv", index=False, float_format="%.6g")


def _kscrit(a):
    name, v, ks_um, sb = a
    return dict(design=name, smooth_below=sb, ks_um=ks_um, **ev(design(v, ks_um * 1e-6, sb)))


def kscrit():
    """Peak against ks for the design channels and the best channels found (design3 row for ks 25): where does 1255 K sit, both smooth criteria."""
    d3 = pd.read_csv(OUT / "e5_roughness_study_design3_raw.csv")
    best = {k: float(d3[(d3.ks_um == 25) & (d3.spare_floor == 0)].sort_values("T_peak").iloc[0][k]) for k in NAMES}
    jobs = [(n, v, k, sb) for n, v in (("design", V0), ("best_for_ks25", best)) for sb in ("nikuradse_5", "boldman_20") for k in (4, 6, 8, 10, 12.5, 15, 17.5, 20, 22.5, 25, 30, 35, 40)]
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(_kscrit, jobs))
    pd.DataFrame(rows).to_csv(OUT / "e5_roughness_study_kscrit.csv", index=False, float_format="%.6g")


def finish2():
    """Refined map: where the finished start can move off the injector end, and the least downstream end."""
    xc, xi, xe, rt = geom()
    froms = [xi - 1e-3] + [-v * 1e-3 for v in (252, 250, 245, 240, 230, 220, 210)]
    tos = [v * 1e-3 for v in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12)]
    jobs = [(RA_KS[k], fa, fb, "nikuradse_5") for k in (25, 50, 75) for fa in froms for fb in tos]
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(_finish, jobs, chunksize=4))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "e5_roughness_study_finish_fine.csv", index=False, float_format="%.6g")
    return df


BAND_SCALE = 1.0        # tool-level hook: factor on F where the gas is slow (x < 0, A/A* >= 1.34), from the Boldman held-out residuals


def _patch_band():
    from bsep_sim.heat import roughness as rg
    if getattr(rg.RoughGas, "_band", False):
        return
    old = rg.RoughGas.factor

    def factor(self, x):
        F, ksp, fr = old(self, x)
        r_t = self.gas.contour.r_t
        if BAND_SCALE != 1.0 and x < 0 and float(self.gas.contour.radius(x)) ** 2 >= 1.34 * r_t ** 2 and F > 1.0:
            return F * BAND_SCALE, ksp, fr
        return F, ksp, fr
    rg.RoughGas.factor, rg.RoughGas._band = factor, True


def _band(a):
    k, scale = a
    global BAND_SCALE, INTERVALS
    xc, xi, xe, rt = geom()
    pt = {25: -248.0, 50: -244.0, 75: -240.0}[k]
    _patch_band()
    _patch_intervals()
    BAND_SCALE = scale
    out = []
    try:
        for kind, iv in (("as_printed_design", None), ("finish_recipe_20", [(xi - 1e-3, pt * 1e-3), (-11e-3, 20e-3)]),
                         ("finish_full_to_20", [(xi - 1e-3, 20e-3)])):
            d = with_rough(base(), RA_KS[k])
            if iv:
                d["gas_side"]["roughness"].update(finished_from=1.0, finished_to=1.001)
            INTERVALS = iv
            try:
                m = ev(d, table=False)
                w2 = wall2d(d, [-250, -240, -200, -100, -30, -11, 0, 10, 20, 25, 30, 40], table=False) if iv else []
            finally:
                INTERVALS = None
            out.append(dict(kind=kind, ks_um=k, slow_gas_F_scale=scale, wall2d=str(w2),
                            wall2d_max=max((max(r[2], r[3]) for r in w2), default=float("nan")), **m))
    finally:
        BAND_SCALE = 1.0
    return out


def band():
    """Finish recipe (+20 mm zone) and as-printed design with the slow-gas factor scaled by the Boldman held-out under-prediction
    (tools/boldman_roughness_1d.py, p0 300 psia, convergent stations: mean F/measured 0.84, stations 6-7 (not laminarisation-prone) 0.77, worst 0.57). Throat and divergent kept
    as modelled: there the model over-predicted by 4-37 %, so the modelled value is the conservative one."""
    jobs = [(k, s) for k in (25, 50, 75) for s in (1.0, 1 / 0.84, 1 / 0.77, 1 / 0.57)]
    with ProcessPoolExecutor(9) as ex:
        rows = [r for rr in ex.map(_band, jobs) for r in rr]
    pd.DataFrame(rows).to_csv(OUT / "e5_roughness_study_band.csv", index=False, float_format="%.6g")


if __name__ == "__main__":
    if sys.argv[1] == "design3":              # design3 ks_um floor [n n ...]
        design3(int(sys.argv[2]), float(sys.argv[3]), tuple(int(v) for v in sys.argv[4:]) or (None,))
        sys.exit()
    {"finish": finish, "finish2": finish2, "patch": patch, "zone": zone, "sens": sens, "design": design_run, "levers": levers, "kscrit": kscrit, "check": check, "levers_root": levers_root, "design2": design2, "zone2": zone2, "band": band}[sys.argv[1]]()
