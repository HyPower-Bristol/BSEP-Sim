# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 height redesign: printed part under 280 mm (docs/e5/survival-60bar.md, section "Under 280 mm"; docs/e5/decisions.md).

Printed height = gas path (injector face to nozzle exit) + 10 mm sacrificial depowdering base + 8 mm injector flange + 0.3 mm machining stock
on the flange face (cad/e5_picogk: bbox z -10 .. L + 8.3 on the built chamber, data in cad/e5_picogk/out/E5_A_checks.json).

Usage
  e5_height_280.py geometry                  lengths of every lever (no march)                  -> data/e5/e5_height280_geometry.csv
  e5_height_280.py sweep                     contraction ratio sweep, full checks               -> data/e5/e5_height280_sweep.csv
  e5_height_280.py levers                    other levers on the chosen contraction            -> data/e5/e5_height280_levers.csv
  e5_height_280.py write CR [WIDTH_MM]       write the candidate config and its barrel heat table
  e5_height_280.py handcalc CR               barrel length from L* by hand against the contour builder

Barrel heat table. configs/e5_60bar_2kN_design.yaml carries its barrel heat from an OpenFOAM run on the CR 5 chamber, tabulated against x / r_t from
the throat. On another chamber that table would be read at the wrong place (a shorter barrel starts at a smaller |x / r_t| and would skip the hot
first rows at the injector). `barrel_table` carries it by position instead: the injector-end rows by distance from the face, stretched by the chamber
radius ratio (the entry-length scale of a duct is its size); the last 6 r_t of barrel (the cone-start drop) by distance from the cylinder end,
scaled to the new barrel's level at the junction; the JPL rows from the cone on by x / r_t as before. No parameter is fitted. UNVALIDATED off the
CR 5 chamber; the sweep also reports the table carried by plain distance in mm (no stretch) and by plain x / r_t (the config's own rule, which
under-reads the injector end), so the dependence on the rule is visible.
"""
import copy
import math
import sys
import tempfile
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
TABLE = ROOT / "data/gas_side/jpl_throat_sa_barrel_2026-12-17.csv"
TDIR = ROOT / "data/gas_side/e5_280"
OUT = ROOT / "data/e5"
LIMIT = 1255.0
BASE_MM, FLANGE_MM, STOCK_MM = 10.0, 8.0, 0.3
PRINT_LIMIT = 280.0


def printed_height(length_mm):
    return length_mm + BASE_MM + FLANGE_MM + STOCK_MM


def base():
    return yaml.safe_load(open(CFG))


def geom(d):
    """(length, barrel length from face to throat, r_c, r_t, x_inj, x_cyl_end, cylinder length), mm."""
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d = copy.deepcopy(d)
    d["structures"] = d["losses"] = d["transient"] = None
    r = analyze(EngineConfig.model_validate(d), run_regen=False)
    c = r.contour
    seg = {s[0]: (1e3 * s[1], 1e3 * s[2]) for s in c.segments}
    cyl = seg["cylinder"]
    return dict(length=1e3 * (c.x_exit - c.x_injector), barrel=-1e3 * c.x_injector, r_c=1e3 * float(c.radius(c.x_injector)), r_t=1e3 * c.r_t,
                x_inj=1e3 * c.x_injector, x_cyl=cyl[1], cyl_len=cyl[1] - cyl[0], x_exit=1e3 * c.x_exit)


G5 = None
TMP = None


def g5():
    global G5
    if G5 is None:
        G5 = geom(base())
    return G5


def read_table():
    rows = [ln.split(",") for ln in TABLE.read_text().splitlines() if ln.strip() and not ln.startswith("#")][1:]
    x, h = np.array([[float(v) for v in r[:2]] for r in rows]).T
    return x, h


def barrel_table(g, rule="radius", scale=1.0):
    """(x/r_t, ratio) arrays for chamber geometry g (geom() dict). rule: 'radius' (design rule), 'mm' (distance, no stretch), 'rt' (config's own rule)."""
    x5, h5 = read_table()
    e = g5()
    rt = e["r_t"]
    if rule == "rt":
        return x5, h5
    s = g["r_c"] / e["r_c"] if rule == "radius" else 1.0
    tail_from = -6.0                                           # E5 rows with x / r_t >= this are the cone-start drop
    jpl_from = -2.7                                            # E5 rows from here are the JPL measurement, kept by x / r_t
    head = x5 < tail_from
    tail = (x5 >= tail_from) & (x5 < jpl_from)
    jpl = x5 >= jpl_from
    d5 = x5 * rt - e["x_inj"]                                  # mm from the face (E5)
    xh = g["x_inj"] + s * d5[head]                             # new position of each head row, mm
    xj_new = g["x_cyl"] - (e["x_cyl"] - tail_from * rt)        # junction: same distance (mm) from the cylinder end as E5's -6 r_t
    ok = xh < xj_new
    xs, hs = list(xh[ok]), list(h5[head][ok])
    hj = float(np.interp(xj_new, xh, h5[head])) if xh[-1] >= xj_new else float(h5[head][-1])
    fac = hj / float(h5[tail][0])                              # tail rows keep their drop relative to the level at the junction
    xs.append(xj_new)
    hs.append(hj)
    xt = g["x_cyl"] + (x5[tail] * rt - e["x_cyl"])
    xs += list(xt[1:])
    hs += list(h5[tail][1:] * fac)
    xs += list(x5[jpl] * rt)
    hs += list(h5[jpl])
    xs, hs = np.array(xs) / rt, np.array(hs)
    hs = np.where(xs * rt < g["x_cyl"], hs * scale, hs)         # barrel rows only (sensitivity to the CFD barrel heat, not a fit)
    keep = np.r_[True, np.diff(xs) > 1e-6]
    return xs[keep], hs[keep]


def write_table(g, tag, rule="radius", note="", scale=1.0, final=False):
    """Final tables go to data/gas_side/e5_280; candidates to a temporary directory (they are regenerated by every run)."""
    global TMP
    if final:
        TDIR.mkdir(parents=True, exist_ok=True)
        tdir = TDIR
    else:
        TMP = TMP or Path(tempfile.mkdtemp(prefix="e5_280_"))
        tdir = TMP
    x, h = barrel_table(g, rule, scale)
    p = tdir / f"{tag}.csv"
    head = ("# label: Clean gas, JPL measured throat, SA CFD barrel (median), carried to a new chamber by position\n"
            f"# source: data/gas_side/jpl_throat_sa_barrel_2026-12-17.csv remapped by tools/e5_height_280.py barrel_table (rule '{rule}'): injector-end rows by distance from the face "
            "scaled by the chamber radius ratio, the last 6 r_t of barrel (cone-start drop) by distance from the cylinder end, the JPL rows by x/r_t. No fitted parameter. "
            f"UNVALIDATED off the CR 5 chamber the CFD was run on. {note}\n"
            "# chamber: r_c %.3f mm, face at x = %.2f mm, cylinder ends at x = %.2f mm\n" % (g["r_c"], g["x_inj"], g["x_cyl"]))
    p.write_text(head + "x_over_rt,h_ratio\n" + "".join(f"{a:.4f},{b:.4f}\n" for a, b in zip(x, h)))
    return p


def candidate(cr=5.0, theta=None, l_frac=None, eps=None, divergent=None, rule="radius", width_mm=None, tag=None, split_x1=None, write=True, barrel_scale=1.0, final=False):
    """Config dict for a chamber variant; barrel heat table remapped to the variant's geometry; barrel channel width optional (normal width, mm)."""
    d = base()
    c = d["chamber"]
    c["contraction"] = float(cr)
    for k, v in (("theta_conv_deg", theta), ("l_frac", l_frac), ("eps", eps), ("divergent", divergent)):
        if v is not None:
            c[k] = v
    g = geom(d)
    e = g5()
    rt = g["r_t"]
    k = d["cooling"][0]
    # the split sits the same distance (mm) beyond the cylinder end as in E5 (E5: x1 = -2.9 r_t, cylinder ends at -3.48 r_t), so it stays on the nearly straight wall
    # the 3-D split study was run on
    x1 = (g["x_cyl"] + (-2.9 * e["r_t"] - e["x_cyl"])) / rt if split_x1 is None else split_x1
    k["split_outside"] = [round(float(x1), 4), k["split_outside"][1]]
    w5 = k["width"]["chamber"]
    if width_mm is not None:                                    # circumferential width in the 18-channel barrel for the requested normal width
        wb = width_mm * 1e-3 / math.cos(math.radians(k["helix_deg"]))
        k["width"]["points"] = [[-60.0, wb], [round(x1 - 0.3, 4), wb], [round(x1, 4), w5], [10.0, w5]]
    tag = tag or f"cr{cr:g}" + ("" if width_mm is None else f"_w{width_mm:g}")
    if write:
        p = write_table(g, f"e5_280_{tag}", rule, scale=barrel_scale, final=final)
        d["gas_side"]["ratio_table"] = p.relative_to(ROOT).as_posix() if final else str(p)
    d["name"] = f"e5_60bar_2kN_design_280_{tag}"
    return d, g


def stations_metrics(d, g):
    from bsep_sim.engine.analysis import analyze, stations, _Roof
    from bsep_sim.engine.config import EngineConfig
    r = analyze(EngineConfig.model_validate(d), ipa_table=False)
    st, s = stations(r), r.summary
    x, T = st["x"], st["T_wg"]
    xc = float(r.contour.segments[0][2])
    i = int(np.argmax(T))
    q = r.circuits[0]
    ch = q["channels"]
    sec = [ch.section(float(xx), float(r.contour.radius(xx))) for xx in x]
    land = np.array([c[4] for c in sec])
    wn = np.array([c[0] for c in sec])
    np.array([c[3] for c in sec])
    nb = np.array([ch.branches(float(xx)) for xx in x])
    barrel = x < xc
    # roof facets: angle from horizontal of the shallowest roof face, from the facet normals (heat.regen.roof_angles convention)
    roof = _Roof(d_cfg_cooling(r), r.contour, q["channels"].helix)
    ang = []
    for xx in x:
        lo, hi = float(r.contour.x_injector), float(r.contour.x_exit)
        a_, b_ = max(float(xx) - 1e-5, lo), min(float(xx) + 1e-5, hi)
        g1, g2 = roof(float(xx))
        b = math.atan((float(r.contour.radius(b_)) - float(r.contour.radius(a_))) / (b_ - a_))
        hx = float(ch.helix(float(xx)))
        un, ur = math.sin(hx) * math.cos(b), -math.sin(b)
        n1, n2 = (math.cos(g1), -math.sin(g1)), (math.cos(g2), math.sin(g2))
        dot = max(un * n1[0] + ur * n1[1], un * n2[0] + ur * n2[1])
        ang.append(math.degrees(math.acos(min(1.0, max(-1.0, dot)))))
    ang = np.array(ang)
    f = lambda m: float(T[m].max()) if m.any() else float("nan")
    x1 = d["cooling"][0]["split_outside"][0] * float(r.contour.r_t)
    rib_at = lambda xm: 1e3 * float(ch.section(xm * 1e-3, float(r.contour.radius(xm * 1e-3)))[4])
    xb = float(x[barrel][int(np.argmax(T[barrel]))])
    return dict(
        x_split_mm=1e3 * x1, rib_at_m12=rib_at(-12.0), rib_9ch_at_split=rib_at(1e3 * x1 + 1.0), x_barrel_peak_mm=1e3 * xb,
        L_gas=g["length"], H_print=printed_height(g["length"]), D_c=2 * g["r_c"], barrel=g["barrel"], cyl_len=g["cyl_len"],
        T_peak=float(T[i]), x_peak_mm=1e3 * float(x[i]), T_barrel=f(barrel), T_conv=f((x >= xc) & (x <= 0)), T_throat=f(np.abs(x) <= 0.01), T_div=f(x > 0),
        T_wc_max=float(st["T_wc"].max()), T_out=float(s["c0_IPA_T_out"]), dp_bar=s["c0_IPA_dp"] / 1e5, spare_bar=s["fuel_p_margin"] / 1e5,
        Q_kW=s["Q_jacket"] / 1e3, q_max=s["q_max"] / 1e6, rib_min=1e3 * float(land.min()), rib_barrel_max=1e3 * float(land[barrel].max()),
        w_min=1e3 * float(wn.min()) * math.cos(math.radians(65)), n_ch_barrel=int(nb[barrel].max()) * ch.n_wall,
        n_ch_throat=int(nb[np.abs(x) < 0.005].max()) * ch.n_wall, roof_min_deg=float(ang.min()),
        isp_delivered=float(s["isp_sl_delivered"]), isp_ideal_1d=float(s["isp_sl"]), eta_cstar=d["operating"]["eta_cstar"], thrust_sl=float(s["thrust_sl"]),
        mdot_fuel=float(s["mdot_fuel"]), structures_ok=bool(s.get("structures_ok", 0)), max_melan_hot=float(s.get("max_melan_hot", float("nan"))),
        max_shakedown=float(s.get("max_shakedown_ratio", float("nan"))), min_sf_rib=float(s.get("min_sf_rib", float("nan"))),
        MS_proof=float(s.get("surv_min_MS_proof", float("nan"))), MS_burst=float(s.get("surv_min_MS_burst", float("nan"))),
        MS_buckle=float(s.get("surv_MS_buckle_steady", float("nan"))), creep_hotface=float(s.get("surv_creep_fraction_hotface", float("nan"))),
        r=r)


def d_cfg_cooling(r):
    return r.config.cooling[0]


def row(a):
    tag, kw = a
    try:
        d, g = candidate(tag=tag, **kw)
        m = stations_metrics(d, g)
        m.pop("r")
        if any(k in kw for k in ("l_frac", "eps", "divergent", "theta")):
            m["isp_delivered"] = float("nan")      # lambda_div in the config is for the current bell only; Isp of other bells comes from isp2d (data/e5/e5_height280_isp.csv)
        w2 = wall2d_peak(d, m)
        return dict(tag=tag, **{k: v for k, v in kw.items()}, **m, **w2)
    except Exception as ex:                                      # reported in the table, not swallowed
        return dict(tag=tag, **kw, error=f"{type(ex).__name__}: {str(ex)[:100]}")


def wall2d_peak(d, m):
    """2-D section model (tools/verify_wall2d.py via e5_roughness_study.wall2d) at fixed stations: 1-D peak, throat region (x = -3 mm), barrel hottest,
    9-channel side of the split. Planar cell, reads up to about 16 K high at the throat."""
    try:
        import e5_roughness_study as rs
        xs = [m["x_peak_mm"], -3.0, m["x_barrel_peak_mm"], m["x_split_mm"] + 1.0]
        out = rs.wall2d(d, xs, table=False)
        mx = [max(o[2], o[3]) for o in out]
        return dict(T2d_at_peak=mx[0], T2d_throat=mx[1], T2d_barrel=mx[2], T2d_split=mx[3], T2d_max=max(mx), T1d_split=out[3][1])
    except Exception as ex:
        return dict(T2d_max=float("nan"), err2d=str(ex)[:80])


def isp2d(d):
    """Sea-level Isp from the 2-D flow solver for the contour in d (as tools/e5_bell_score.py): 1-D CEA less shape loss (perfect-gas 1-D minus 2-D Euler, same gas)
    less boundary layer and kinetics. lambda_div is removed so the chart is not used. Returns dict(isp2d, shape, flags)."""
    from bsep_sim.cfd import euler2d
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.thermochem import cea
    from e5_bell_score import isp_1d, G0
    d = copy.deepcopy(d)
    d["structures"] = d["transient"] = None
    d["chamber"].pop("lambda_div", None)
    c = EngineConfig.model_validate(d)
    res = analyze(c)
    f = euler2d.from_engine(res, quality="fine")
    o, sm, m = c.operating, f.summary, res.summary
    tr = cea.chamber_transport(o.pc, o.of, c.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    R = 8314.462618 / res.perf.mw_chamber
    shape = isp_1d(float(tr.cp / (tr.cp - R)), R, float(res.perf.tc * o.eta_cstar ** 2), c.chamber.eps) - sm["thrust_amb"] / sm["mdot"] / G0
    return dict(isp2d=float(m["isp_sl"]) - shape - float(m["d_isp_bl"]) - float(m["d_isp_kin"]), shape_loss=shape, thrust_2d=float(sm["thrust_amb"]),
                pe_flags="; ".join(f.flags)[:120])


def row2(a):
    r_ = row(a)
    tag, kw = a
    if "error" in r_:
        return r_
    try:
        d, g = candidate(tag=tag, write=False, **{k: v for k, v in kw.items() if k != "barrel_scale"})
        r_.update(isp2d(d))
    except Exception as ex:
        r_["isp_err"] = f"{type(ex).__name__}: {str(ex)[:80]}"
    return r_


def _isp_job(a):
    tag, kw = a
    try:
        d, g = candidate(tag=tag, write=False, **kw)
        return dict(tag=tag, **kw, L_gas=g["length"], H_print=printed_height(g["length"]), **isp2d(d))
    except Exception as ex:
        return dict(tag=tag, **kw, error=f"{type(ex).__name__}: {str(ex)[:100]}")


def isp_table():
    """Sea-level Isp, 2-D flow, same method for every row (c* efficiency 0.94 input)."""
    jobs = [("cr5 (current)", dict(cr=5.0)), ("cr7", dict(cr=7.0)), ("cr7_cone40", dict(cr=7.0, theta=40.0)), ("cr7_eps6.5", dict(cr=7.0, eps=6.5)),
            ("cr7_tic", dict(cr=7.0, divergent="tic")), ("cr7_lfrac0.95", dict(cr=7.0, l_frac=0.95)), ("cr7_lfrac0.85", dict(cr=7.0, l_frac=0.85)),
            ("cr7_lfrac0.75", dict(cr=7.0, l_frac=0.75)), ("cr6_lfrac0.85", dict(cr=6.0, l_frac=0.85)), ("cr6_lfrac0.75", dict(cr=6.0, l_frac=0.75)),
            ("cr6_tic_lfrac0.85", dict(cr=6.0, divergent="tic", l_frac=0.85)), ("cr6.5_lfrac0.95", dict(cr=6.5, l_frac=0.95))]
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(_isp_job, jobs))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "e5_height280_isp.csv", index=False, float_format="%.6g")
    pd.set_option("display.width", 250)
    print(df.round(3).to_string())


def levers(cr=7.0):
    jobs = [(f"cr{cr:g}", dict(cr=cr)), ("cr5", dict(cr=5.0))]
    jobs += [(f"cr{cr:g}_barrel x1.14", dict(cr=cr, barrel_scale=1.14)), (f"cr{cr:g}_barrel x1.25", dict(cr=cr, barrel_scale=1.25)),
             ("cr5_barrel x1.14", dict(cr=5.0, barrel_scale=1.14))]
    jobs += [(f"cr{cr:g}_cone40", dict(cr=cr, theta=40.0))]
    for lf in (0.95, 0.85, 0.75):
        jobs.append((f"cr{cr:g}_lfrac{lf}", dict(cr=cr, l_frac=lf)))
    jobs += [(f"cr{cr:g}_eps6.5", dict(cr=cr, eps=6.5)), (f"cr{cr:g}_tic", dict(cr=cr, divergent="tic")),
             ("cr6_lfrac0.85", dict(cr=6.0, l_frac=0.85)), ("cr6_lfrac0.75", dict(cr=6.0, l_frac=0.75)), ("cr6_tic_lfrac0.85", dict(cr=6.0, divergent="tic", l_frac=0.85))]
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(row, jobs))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "e5_height280_levers.csv", index=False, float_format="%.6g")
    pd.set_option("display.width", 250)
    print(df.round(3).T.to_string())


def geometry():
    rows = []
    for name, kw in [("current CR5", {}), *[(f"CR {c:g}", dict(contraction=c)) for c in (5.5, 6, 6.5, 7, 7.5, 8, 9, 10)]]:
        d = base()
        d["chamber"].update(kw)
        g = geom(d)
        rows.append(dict(case=name, **kw, L_gas=g["length"], barrel=g["barrel"], cyl_len=g["cyl_len"], D_c=2 * g["r_c"], H_print=printed_height(g["length"])))
    for th in (30, 35, 40):
        for cr in (5, 6.5, 7):
            d = base()
            d["chamber"].update(contraction=cr, theta_conv_deg=th)
            try:
                g = geom(d)
                rows.append(dict(case=f"CR {cr:g} cone {th} deg", contraction=cr, theta_conv_deg=th, L_gas=g["length"], barrel=g["barrel"], D_c=2 * g["r_c"],
                                 H_print=printed_height(g["length"])))
            except ValueError as ex:
                rows.append(dict(case=f"CR {cr:g} cone {th} deg", contraction=cr, theta_conv_deg=th, error=str(ex)[:60]))
    for cr in (5, 6.5):
        for lf in (1.05, 0.95, 0.85, 0.75, 0.65):
            d = base()
            d["chamber"].update(contraction=cr, l_frac=lf)
            g = geom(d)
            rows.append(dict(case=f"CR {cr:g} l_frac {lf}", contraction=cr, l_frac=lf, L_gas=g["length"], barrel=g["barrel"], D_c=2 * g["r_c"], H_print=printed_height(g["length"])))
        for e in (7.5, 6.5, 5.5):
            d = base()
            d["chamber"].update(contraction=cr, eps=e)
            g = geom(d)
            rows.append(dict(case=f"CR {cr:g} eps {e}", contraction=cr, eps=e, L_gas=g["length"], barrel=g["barrel"], D_c=2 * g["r_c"], H_print=printed_height(g["length"])))
        d = base()
        d["chamber"].update(contraction=cr, divergent="tic")
        try:
            g = geom(d)
            rows.append(dict(case=f"CR {cr:g} TIC", contraction=cr, divergent="tic", L_gas=g["length"], barrel=g["barrel"], D_c=2 * g["r_c"], H_print=printed_height(g["length"])))
        except Exception as ex:
            rows.append(dict(case=f"CR {cr:g} TIC", error=str(ex)[:80]))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "e5_height280_geometry.csv", index=False, float_format="%.4g")
    print(df.round(2).to_string())


def run_jobs(jobs, name, workers=4):
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(row, jobs))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / name, index=False, float_format="%.6g")
    pd.set_option("display.width", 250)
    print(df.drop(columns=[c for c in ("error", "err2d") if c in df and df[c].isna().all()]).round(3).T.to_string())
    return df


def sweep():
    jobs = [("cr5_check", dict(cr=5.0))]
    for cr in (5.5, 6.0, 6.5, 7.0, 7.5, 8.0):
        jobs.append((f"cr{cr:g}", dict(cr=cr)))
        jobs.append((f"cr{cr:g}_w2.0", dict(cr=cr, width_mm=2.0)))
    for cr in (6.5, 7.0):
        jobs.append((f"cr{cr:g}_mm", dict(cr=cr, rule="mm")))
        jobs.append((f"cr{cr:g}_rt", dict(cr=cr, rule="rt")))
    return run_jobs(jobs, "e5_height280_sweep.csv")


def handcalc(cr, r_t_mm=None):
    """Barrel length from L*, by hand: chamber volume from the injector face to the throat plane = L* A_t, built from the five pieces of the
    convergent contour (cylinder, chamber arc r_cu, 30 deg cone, throat arc R1) with closed-form tangent geometry and quadrature, then compared with the
    contour builder (bsep_sim.geometry.contour). r_t is the only input taken from the program (it comes from thrust, pc, c* and Cf)."""
    from scipy.integrate import quad
    d = base()
    d["chamber"]["contraction"] = cr
    g = geom(d)
    c = d["chamber"]
    th = math.radians(c["theta_conv_deg"])
    rt = (r_t_mm if r_t_mm else g["r_t"]) * 1e-3
    rc, rcu, R1 = math.sqrt(cr) * rt, c["r_cu_over_rt"] * rt, c["r1_over_rt"] * rt
    # throat arc (centre r_t + R1 above the axis at x = 0), from the throat to the cone tangent at angle th
    x1, r1 = -R1 * math.sin(th), rt + R1 * (1 - math.cos(th))
    v_thr = math.pi * quad(lambda f: (rt + R1 * (1 - math.cos(f))) ** 2 * R1 * math.cos(f), 0, th)[0]
    # chamber arc (radius rcu, tangent to the cylinder and the cone), cone between the two arcs
    r2 = rc - rcu * (1 - math.cos(th))
    x2 = x1 - (r2 - r1) / math.tan(th)
    x_cyl = x2 - rcu * math.sin(th)
    v_cone = math.pi * (x1 - x2) / 3 * (r1 * r1 + r1 * r2 + r2 * r2)
    v_arc = math.pi * quad(lambda a: ((rc - rcu) + rcu * math.cos(a)) ** 2 * rcu * math.cos(a), 0, th)[0]
    at = math.pi * rt * rt
    v_tot = c["l_star"] * at
    l_cyl = (v_tot - v_thr - v_cone - v_arc) / (math.pi * rc * rc)
    barrel = l_cyl - x_cyl
    print(f"CR {cr:g}: r_t {1e3 * rt:.3f} mm, r_c = sqrt(CR) r_t = {1e3 * rc:.3f} mm, A_t {1e6 * at:.2f} mm2, V_total = L* A_t = {1e9 * v_tot:.0f} mm3")
    print(f"  throat arc ends x {1e3 * x1:.2f} mm r {1e3 * r1:.2f}; cone to x {1e3 * x2:.2f} mm r {1e3 * r2:.2f}; cylinder ends x {1e3 * x_cyl:.2f} mm")
    print(f"  V throat arc {1e9 * v_thr:.0f}, cone {1e9 * v_cone:.0f}, chamber arc {1e9 * v_arc:.0f} mm3; cylinder needs {1e9 * (v_tot - v_thr - v_cone - v_arc):.0f} mm3")
    print(f"  cylinder {1e3 * l_cyl:.2f} mm (builder {g['cyl_len']:.2f}); face to throat {1e3 * barrel:.2f} mm (builder {g['barrel']:.2f}); gas path {1e3 * barrel + g['x_exit']:.2f} mm (builder {g['length']:.2f})")
    return dict(r_c=1e3 * rc, l_cyl=1e3 * l_cyl, barrel=1e3 * barrel, x_cyl=1e3 * x_cyl)


def write_config(cr):
    """configs/e5_60bar_2kN_design_280.yaml: the current design with contraction cr, the split moved with the cylinder end, and the barrel heat table remapped."""
    d, g = candidate(cr=cr, tag="design", write=True, final=True)
    src = CFG.read_text()
    x1 = d["cooling"][0]["split_outside"][0]
    tab = d["gas_side"]["ratio_table"]
    L = g["length"]
    head = (f"# E5 60 bar DESIGN, 280 mm printed height (proposed, to be confirmed). The e5_60bar_2kN_design.yaml engine with contraction {cr:g} instead of 5: same L* 1.2 m, same throat and bell,\n"
            f"# so the gas path is {L:.1f} mm instead of 311.0 and the printed part (gas path + 10 mm base + 8 mm flange + 0.3 mm stock) is {printed_height(L):.1f} mm. docs/e5/survival-60bar.md, section \"Under 280 mm\".\n"
            f"# Chamber diameter {2 * g['r_c']:.1f} mm (was 36.7), cylinder {g['cyl_len']:.1f} mm (was 226.1). The split stays {4.77:.2f} mm beyond the cylinder end (x = {x1:.4f} r_t) so it sits on the nearly straight wall the 3-D split study used.\n"
            f"# The barrel heat table is the CR 5 OpenFOAM table carried by position, not by x/r_t ({tab}; tools/e5_height_280.py): UNVALIDATED off the CR 5 chamber.\n"
            f"# Everything below is the current design except those lines. Its own header follows (where it says x = -24 mm, read x = {x1 * g['r_t']:.1f} mm here).\n")
    s = src.replace("contraction: 5.0", f"contraction: {float(cr)}")
    old = "  split_outside:\n  - -2.9\n"
    assert old in s
    s = s.replace(old, f"  split_outside:\n  - {x1:.4f}\n")
    oldt = "  ratio_table: data/gas_side/jpl_throat_sa_barrel_2026-12-17.csv"
    assert oldt in s
    s = s.replace(oldt, f"  ratio_table: {tab}")
    assert "name: e5_60bar_2kN_design\n" in s
    s = s.replace("name: e5_60bar_2kN_design\n", "name: e5_60bar_2kN_design_280\n")
    (ROOT / "configs/e5_60bar_2kN_design_280.yaml").write_text(head + s)
    print(f"wrote configs/e5_60bar_2kN_design_280.yaml: CR {cr:g}, L_gas {L:.2f}, printed {printed_height(L):.2f}, split x1 {x1:.4f} r_t, table {tab}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "geometry":
        geometry()
    elif cmd == "sweep":
        sweep()
    elif cmd == "isp":
        isp_table()
    elif cmd == "levers":
        levers(float(sys.argv[2]) if len(sys.argv) > 2 else 7.0)
    elif cmd == "handcalc":
        handcalc(float(sys.argv[2]))
    elif cmd == "write":
        write_config(float(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
