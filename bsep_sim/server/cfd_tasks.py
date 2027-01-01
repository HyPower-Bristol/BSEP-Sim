# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks for the fast built-in CFD: the conjugate channel sector (bsep_sim/cfd/cht_sector.py, docs/models/fast-cht-sector.md) and the gas-side wall
heat flux from the Euler solution (bsep_sim/cfd/gas_wall.py, docs/models/fast-gas-wall.md). Additive; registered with one line in tier3.py.
Both report progress and honour cancel through ctx (the worker sets the cancel flag; ctx.check() raises)."""
from __future__ import annotations

import copy

import numpy as np

from bsep_sim.cfd import cht_sector as cht
from bsep_sim.cfd import gas_wall as gw
from bsep_sim.cfd import coupled as cpl
from bsep_sim.server import compute, inputs


def _res(cfg, ctx):
    if cfg.cooling is None:
        raise ValueError("this task needs a cooling circuit in the config")
    ctx.progress(0.02, "cooling march")
    res, _, _ = compute.analyse_cooled(cfg)
    r = copy.copy(res)
    r.summary, r.flags, r.config = dict(res.summary), [], cfg
    return r


def _window(res, p, circuit=0):
    q = res.circuits[circuit]
    cfg = q["cfg"]
    w = p.get("window_mm")
    if w is not None:
        if not (isinstance(w, (list, tuple)) and len(w) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in w) and w[0] < w[1]):
            raise inputs.InputError([dict(path="window_mm", message="[x_low, x_high] in mm from the throat, low < high")])
        return float(w[0]), float(w[1])
    lo, hi = -22.5, 20.5
    x0, x1 = q["x_range"]
    lo, hi = max(lo, x0 * 1e3 + 2.5), min(hi, x1 * 1e3 - 2.5)
    if cfg.split_outside is not None:
        r_t = float(res.contour.r_t) * 1e3
        lo, hi = max(lo, cfg.split_outside[0] * r_t), min(hi, cfg.split_outside[1] * r_t)
    if not lo < hi:
        raise inputs.InputError([dict(path="window_mm", message="no single-channel window in this circuit. Give window_mm")])
    return lo, hi


def _flag(p, key):
    v = p.get(key, False)
    if not isinstance(v, bool):
        raise inputs.InputError([dict(path=key, message="true or false")])
    return v


def cht_sector(cfg, p, ctx):
    """3-D conjugate heat transfer of one helical channel over a window along the jacket: metal conduction over one pitch with a 1-D coolant march.
    params: window_mm [lo, hi] (default -22.5..20.5, clipped to the circuit and its splits), quality 'fast' (about 10 s) | 'standard' (about 30 s),
    sections_mm [x, ...] (default [-10, 0, 10], at most 6), nx, nc (hot-wall map grid), mu_exp (wall-viscosity exponent, default 0.14)."""
    quality = p.get("quality", "fast")
    if quality not in ("fast", "standard"):
        raise inputs.InputError([dict(path="quality", message="fast or standard")])
    secs = p.get("sections_mm", [-10.0, 0.0, 10.0])
    if not isinstance(secs, list) or len(secs) > 6 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in secs):
        raise inputs.InputError([dict(path="sections_mm", message="up to 6 stations [mm from the throat]")])
    nx, nc = int(min(max(p.get("nx", 120), 20), 400)), int(min(max(p.get("nc", 48), 8), 160))
    mu_exp = float(p.get("mu_exp", 0.14))
    curv = _flag(p, "curvature")
    res = _res(cfg, ctx)
    ctx.own_progress()
    lo, hi = _window(res, p)
    case = cht.from_engine(res, (lo, hi))
    case.mu_exp = mu_exp
    case.curvature = curv
    out = cht.solve(case, quality, progress=lambda f, m="": ctx.progress(0.15 + 0.8 * f, m), check=ctx.check, return_field=True)
    ctx.progress(0.96, "maps")
    st = out.stations
    q = res.circuits[0]
    a = q["legs"][0].arrays()
    o = np.argsort(a["x"])
    march = {k: np.interp(st["x"], a["x"][o], a[k][o]) for k in ("T_wg", "T_wc", "T_b", "h_c", "q")}
    hm = cht.hot_wall_map(out, nx, nc)
    sections = []
    for x in secs:
        s = cht.section(out, x * 1e-3)
        sections.append(dict(x_mm=s["x"] * 1e3, n_mm=s["n"] * 1e3, z_mm=s["z"] * 1e3, T=s["T"], outline_mm=s["outline"] * 1e3, T_bulk=s["T_bulk"]))
    mx = np.nanmax(out.stations["T_wg_mean"])
    return dict(task="cht_sector", quality=quality, window_mm=[lo, hi], flags=out.flags, summary=out.summary,
                stations=dict(x_mm=st["x"] * 1e3, T_wg_mean=st["T_wg_mean"], T_wg_max=st["T_wg_max"], T_wg_min=st["T_wg_min"], T_floor_mean=st["T_floor_mean"],
                              T_floor_max=st["T_floor_max"], T_wetted_mean=st["T_wetted_mean"], q_hot_MW_m2=st["q_hot"] * 1e-6, T_b=st["T_b"], p_bar=st["p"] * 1e-5,
                              h_c_floor_basis=st["h_c_floor_basis"], h_c_wetted=st["h_c_wetted"]),
                march=dict(x_mm=st["x"] * 1e3, T_wg=march["T_wg"], T_wc=march["T_wc"], T_b=march["T_b"], h_c=march["h_c"], q_MW_m2=march["q"] * 1e-6,
                           peak_T_wg=float(a["T_wg"].max())),
                hot_map=dict(x_mm=hm["x"] * 1e3, c=hm["c"], T=hm["T_hot"], q_MW_m2=hm["q_hot"] * 1e-6,
                             note="rows x, columns c = fraction of one circumferential pitch. The channel crosses the map diagonally. NaN where the window plane cuts the sector"),
                sections=sections, peak_binned=float(mx),
                basis="3-D conduction over one channel pitch (finite volumes, cut cells for the gable and fillets), 1-D coolant march, Gnielinski face h with the Sieder-Tate wall viscosity "
                      "factor, h_g_eff frozen from the cooling march. Held out against the OpenFOAM channel CHT in docs/models/fast-cht-sector.md.")


def _picture(runs, contour):
    """cht.wall_section for the app: mm and K, rounded to what a screen shows."""
    d, mm = cht.wall_section(runs, contour), lambda v: np.round(np.asarray(v) * 1e3, 4)
    k = lambda v: np.round(np.asarray(v), 1)                                      # noqa: E731
    return dict(windows=[dict(x=mm(w["x"]), r=mm(w["r"]), ex=np.round(w["ex"], 5), er=np.round(w["er"], 5), H=mm(w["H"]), T=k(w["T"]), T_low=k(w["T_low"]) if w["n_channels"] % 2 else None, x_hot=mm(w["x_hot"]),
                              r_hot=mm(w["r_hot"]), hot=k(w["hot"]), n_channels=w["n_channels"]) for w in d["windows"]],
                channels=[dict(x=mm(c["x"]), r=mm(c["r"]), T=round(c["T"], 1), side=c["side"]) for c in d["channels"]], mesh=[mm(v) for v in d["mesh"]])


def cht_jacket(cfg, p, ctx):
    """The whole cooling jacket as a chain of sector solves, one per section between channel splits (adiabatic planes between them, coolant state handed on).
    params: quality 'fast' (about 50 s on a 2 kN chamber) | 'standard', nx (hot-wall map columns per window, default 80), nc, mu_exp, curvature.
    `picture` is the engine cut in half along its axis, with the channels, the coolant in them and the grid round the throat (cht.wall_section)."""
    quality = p.get("quality", "fast")
    if quality not in ("fast", "standard"):
        raise inputs.InputError([dict(path="quality", message="fast or standard")])
    nx, nc = int(min(max(p.get("nx", 80), 20), 400)), int(min(max(p.get("nc", 32), 8), 160))
    res = _res(cfg, ctx)
    ctx.own_progress()
    runs, summ = cht.solve_jacket(res, quality, progress=lambda f, m="": ctx.progress(0.05 + 0.9 * f, m), check=ctx.check, return_field=True,
                                  mu_exp=float(p.get("mu_exp", 0.14)), curvature=_flag(p, "curvature"))
    ctx.progress(0.97, "maps")
    q = res.circuits[0]
    a = q["legs"][0].arrays()
    o = np.argsort(a["x"])
    wins, st = [], {}
    for (lo, hi), case, r in runs:
        s = r.stations
        for k, v in s.items():
            st.setdefault(k, []).append(np.asarray(v))
        hm = cht.hot_wall_map(r, nx, nc)
        wins.append(dict(window_mm=[lo, hi], n_channels=case.n_channels, mdot_per_channel=case.mdot, flags=r.flags, summary=r.summary,
                         hot_map=dict(x_mm=hm["x"] * 1e3, c=hm["c"], T=hm["T_hot"], q_MW_m2=hm["q_hot"] * 1e-6)))
    st = {k: np.concatenate(v) for k, v in st.items()}
    srt = np.argsort(st["x"])
    st = {k: v[srt] for k, v in st.items()}
    keep = np.r_[True, np.diff(st["x"]) > 1e-9]
    st = {k: v[keep] for k, v in st.items()}
    march = {k: np.interp(st["x"], a["x"][o], a[k][o]) for k in ("T_wg", "T_wc", "T_b", "h_c", "q")}
    return dict(task="cht_jacket", quality=quality, summary=summ, windows=wins, picture=_picture(runs, res.contour),
                stations=dict(x_mm=st["x"] * 1e3, T_wg_mean=st["T_wg_mean"], T_wg_max=st["T_wg_max"], T_wg_min=st["T_wg_min"], T_floor_mean=st["T_floor_mean"],
                              T_floor_max=st["T_floor_max"], q_hot_MW_m2=st["q_hot"] * 1e-6, T_b=st["T_b"], p_bar=st["p"] * 1e-5,
                              h_c_floor_basis=st["h_c_floor_basis"], h_c_wetted=st["h_c_wetted"]),
                march=dict(x_mm=st["x"] * 1e3, T_wg=march["T_wg"], T_wc=march["T_wc"], T_b=march["T_b"], h_c=march["h_c"], q_MW_m2=march["q"] * 1e-6),
                basis="chain of sector solves between the channel splits. Planes between windows adiabatic. Coolant outlet state of each window is the inlet of the next. h_g_eff frozen from the "
                      "cooling march. Windows other than the one between the splits are not compared with any CFD (docs/models/fast-cht-sector.md).")


def coupled_cht(cfg, p, ctx):
    """Gas side (Euler edge, integral boundary layer) iterated with the 3-D channel sector over one window: the wall temperature of the sector sets the gas-side
    heat flux, the gas-side coefficient and adiabatic-wall temperature set the sector's hot face (about 60 s on a 2 kN chamber).
    params: window_mm, quality 'fast' | 'standard', iterations (1-8, default 6), tol_K (default 1), sections_mm, nx, nc, curvature."""
    quality = p.get("quality", "fast")
    if quality not in ("fast", "standard"):
        raise inputs.InputError([dict(path="quality", message="fast or standard")])
    its = p.get("iterations", 6)
    if isinstance(its, bool) or not isinstance(its, int) or not 1 <= its <= 8:
        raise inputs.InputError([dict(path="iterations", message="integer 1 to 8")])
    secs = p.get("sections_mm", [-10.0, 0.0, 10.0])
    if not isinstance(secs, list) or len(secs) > 6 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in secs):
        raise inputs.InputError([dict(path="sections_mm", message="up to 6 stations [mm from the throat]")])
    nx, nc = int(min(max(p.get("nx", 120), 20), 400)), int(min(max(p.get("nc", 48), 8), 160))
    res = _res(cfg, ctx)
    ctx.own_progress()
    lo, hi = _window(res, p)
    g, sec, hist = cpl.coupled_solve(res, (lo, hi), quality, iterations=its, tol_K=float(p.get("tol_K", 1.0)), progress=ctx.progress, check=ctx.check,
                                     curvature=_flag(p, "curvature"), return_field=True)
    ctx.progress(0.98, "maps")
    a = g.arrays()
    st = sec.stations
    hm = cht.hot_wall_map(sec, nx, nc)
    sections = []
    for x in secs:
        s = cht.section(sec, x * 1e-3)
        sections.append(dict(x_mm=s["x"] * 1e3, n_mm=s["n"] * 1e3, z_mm=s["z"] * 1e3, T=s["T"], outline_mm=s["outline"] * 1e3, T_bulk=s["T_bulk"]))
    return dict(task="coupled_cht", quality=quality, window_mm=[lo, hi], history=hist, flags=sorted(set(sec.flags) | set(g.flags)), summary=sec.summary, gas_summary=g.summary,
                gas=dict(x_mm=a["x"] * 1e3, r_mm=a["r"] * 1e3, q_MW_m2=a["q"] * 1e-6, h=a["h"], T_aw=a["T_aw"], tw=a["tw"], mach_edge=a["mach_edge"]),
                stations=dict(x_mm=st["x"] * 1e3, T_wg_mean=st["T_wg_mean"], T_wg_max=st["T_wg_max"], T_wg_min=st["T_wg_min"], T_floor_mean=st["T_floor_mean"],
                              T_floor_max=st["T_floor_max"], q_hot_MW_m2=st["q_hot"] * 1e-6, T_b=st["T_b"], p_bar=st["p"] * 1e-5),
                hot_map=dict(x_mm=hm["x"] * 1e3, c=hm["c"], T=hm["T_hot"], q_MW_m2=hm["q_hot"] * 1e-6), sections=sections,
                basis="gas side from the Euler wall pressure and the integral boundary layer (UNVALIDATED for combustion gas), wall temperature from the 3-D sector solve. "
                      "Iterated to the wall-temperature tolerance. docs/models/fast-coupled.md.")


def gas_wall(cfg, p, ctx):
    """Gas-side wall heat flux q(x) from the Euler edge conditions and the integral boundary layer, injector face to exit.
    params: quality 'fast' (about 10 s) | 'fine', two_way (bool, displace the wall by the displacement thickness, default false), iterations (1-3, two-way only),
    tw 'engine' (default when the config has cooling) | a wall temperature in K."""
    quality = p.get("quality", "fast")
    if quality not in ("fast", "fine"):
        raise inputs.InputError([dict(path="quality", message="fast or fine")])
    two_way = p.get("two_way", False)
    if not isinstance(two_way, bool):
        raise inputs.InputError([dict(path="two_way", message="true or false")])
    its = p.get("iterations", 1)
    if isinstance(its, bool) or not isinstance(its, int) or not 1 <= its <= 3:
        raise inputs.InputError([dict(path="iterations", message="integer 1 to 3")])
    tw = p.get("tw")
    if tw is not None and tw != "engine" and (isinstance(tw, bool) or not isinstance(tw, (int, float)) or not 150.0 <= tw <= 3000.0):
        raise inputs.InputError([dict(path="tw", message="'engine' or a wall temperature in K, 150 to 3000")])
    if cfg.cooling is not None:
        res = _res(cfg, ctx)
    else:
        from bsep_sim.engine.analysis import analyze
        ctx.progress(0.02, "engine analysis")
        res = analyze(cfg)
        if tw == "engine":
            raise inputs.InputError([dict(path="tw", message="the config has no cooling circuit")])
    ctx.own_progress()
    try:
        out = gw.solve_gas_wall(res, tw, two_way=two_way, iterations=its, quality=quality,
                                progress=lambda f, m="": ctx.progress(0.05 + 0.93 * f, m), cancel=ctx.cancelled)
    except gw.GasWallCancelled:
        ctx.check()
        raise
    a = out.arrays()
    return dict(task="gas_wall", quality=quality, two_way=two_way, flags=out.flags, summary=out.summary,
                x_mm=a["x"] * 1e3, r_mm=a["r"] * 1e3,
                q_MW_m2=a["q"] * 1e-6, q_1d_MW_m2=a["q_1d"] * 1e-6, h=a["h"], h_1d=a["h_1d"], T_aw=a["T_aw"], tw=a["tw"],
                mach_edge=a["mach_edge"], mach_edge_1d=a["mach_1d"], p_edge_bar=a["p_edge"] * 1e-5, re_theta=a["re_theta"], cf=a["cf"], st=a["st"],
                delta_star_mm=a["delta_star"] * 1e3, H=a["H"],
                basis="Euler wall pressure sets the integral boundary-layer edge. Stanton-number march of bsep_sim/heat/gas_integral.py. "
                      "UNVALIDATED for combustion gas. Held out against the RANS and JPL TR 32-415 in docs/models/fast-gas-wall.md.")


TASKS = dict(cht_sector=cht_sector, cht_jacket=cht_jacket, gas_wall=gas_wall, coupled_cht=coupled_cht)
DESCRIPTIONS = dict(cht_sector="3-D conjugate channel sector: wall and coolant temperature over one pitch (fast CFD)",
                    coupled_cht="Gas side (Euler edge) iterated with the 3-D channel sector over one window (fast CFD)",
                    cht_jacket="3-D conjugate channel sectors over the whole jacket, chained between the channel splits (fast CFD)",
                    gas_wall="Gas-side wall heat flux q(x) from the Euler edge and the integral boundary layer (fast CFD)")
