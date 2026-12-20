# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Does the IN718 wall survive three fires? Cyclic elastic-plastic slice (bsep_sim.structures.cyclic) on any config.

Usage
  python tools/e5_three_fires.py <config.yaml> [--case NAME ...] [--station throat hottest x-3mm ...] [--fires 3]
         [--scale-mult 1.0] [--burn 5.0] [--out data/e5/e5_three_fires.csv] [--append]
  python tools/e5_three_fires.py <config.yaml> --sweep [--station hottest] [--scales 0.15,0.2,...]
  python tools/e5_three_fires.py --verify        # the verification set of docs/verification/cyclic-fea.md

Cases (heat load set by the config block gas_side; edit CASES to add one):
  gas2.3x   gas_side {scale: 0.247}                                   the "2.3x case"
  JPLmed, JPLhigh   gas_side {ratio_table: data/gas_side/jpl_matched_{median,highest}_2026-12-16.csv} (measured)
  JPLmed+PDMS, JPLhigh+PDMS   the same with deposit {thickness 30e-6, conductivity 0.62}
  SST, SA   withdrawn CFD tables (not run by default)
Per fire: 5 s burn of the measured IPSA-102 sequence (tools/e5_transient.py), 300 s soak to cold, identical every fire.
Failure modes (a) limit load, (b) creep, (c) low-cycle fatigue, (d) ratchet / ductility, (e) melting are judged
yes / no / cannot say per property bracket ('hold', 'pess') and per hardening law ('kin', 'epp'); see the docs page for
what each verdict means. Nothing is fitted.
"""
import argparse
import hashlib
import math
import pickle
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd
import yaml

from bsep_sim.structures import chamber_wall as cw
from bsep_sim.structures import cyclic as cy
from bsep_sim.structures import life as lf

CACHE = ROOT / "data/verification/cyclic_fea/cache"
OUTV = ROOT / "data/verification/cyclic_fea"
CASES = {
    "asis": None,                                   # the config exactly as written (its own gas_side and deposit)
    "gas2.3x": dict(gas_side={"scale": 0.247}),
    "JPLmed": dict(gas_side={"ratio_table": "data/gas_side/jpl_matched_median_2026-12-16.csv"}),
    "JPLhigh": dict(gas_side={"ratio_table": "data/gas_side/jpl_matched_highest_2026-12-16.csv"}),
    "JPLmed+PDMS": dict(gas_side={"ratio_table": "data/gas_side/jpl_matched_median_2026-12-16.csv"},
                        deposit={"thickness": 30e-6, "conductivity": 0.62}),
    "JPLhigh+PDMS": dict(gas_side={"ratio_table": "data/gas_side/jpl_matched_highest_2026-12-16.csv"},
                         deposit={"thickness": 30e-6, "conductivity": 0.62}),
    # Abaqus 3-D run 2 (58 deg, 2.3x residual gas scale 0.271, 30 um layer): same-case slice for the hot-spot ratio
    "abq_run2": dict(gas_side={"scale": 0.271}, deposit={"thickness": 30e-6, "conductivity": 0.62}),
    # withdrawn CFD tables, kept only to reproduce earlier numbers
    "SST": dict(gas_side={"ratio_table": "data/gas_side/clean_gas_SST_2026-12-14.csv"}),
    "SA": dict(gas_side={"ratio_table": "data/gas_side/clean_gas_SA_2026-12-14.csv"}),
}
DEFAULT_CASES = ["gas2.3x", "JPLmed", "JPLhigh", "JPLmed+PDMS", "JPLhigh+PDMS"]
# melting references, K (docs/sources/structures/in718-above-1255K.md, in718-high-temperature.md)
T_INCIPIENT_ASBUILT_CALC = 1110.0 + 273.15      # Zhao 2020 Scheil calculation, LPBF IN718 with Laves
T_INCIPIENT_CAST_CITED = 1165.0 + 273.15        # as-cast experimental value cited by Zhao 2020
T_SOLIDUS_DATASHEET = 1533.0                    # Special Metals data sheet
T_SOLIDUS_DTA = 1297.0 + 273.15                 # Cieslak 1989 DTA matrix solidus (heating)
SINGULAR = "cw"                                # rib-root corner probe: sharp-corner singularity, not mesh-convergent, reported but not judged
MESH = (8, 6, 8, 8, 3)                          # production mesh; converged to <1 % on the quoted quantities


# ------------------------------------------------------------------------------------------------ boundary data
def load_cfg(path, case, scale_mult=1.0):
    d = yaml.safe_load(open(path))
    clo = (d.get("structures") or {}).get("closeout_thickness", 1.0e-3)
    d["structures"] = None
    ov = CASES[case] if isinstance(case, str) else case
    if ov is None:                                   # as written
        d["gas_side"] = dict(d.get("gas_side") or {"scale": 1.0})
    else:
        d["gas_side"] = dict(ov.get("gas_side", {}))
        d["deposit"] = dict(ov["deposit"]) if "deposit" in ov else None     # a case without "deposit" is bare
    d["gas_side"]["scale"] = d["gas_side"].get("scale", 1.0) * scale_mult
    return d, clo


def _cea_tables(res):
    from bsep_sim.thermochem import cea
    o = res.config.operating
    ofs = np.linspace(0.6, 4.0, 35)
    perf = [cea.performance(o.pc, of, res.config.chamber.eps, o.ipa_dfh_source) for of in ofs]
    return ofs, np.array([p.tc for p in perf]), np.array([p.cstar for p in perf])


def compute_bc(cfg_path, case, scale_mult=1.0, burn=5.0, stations=("throat", "hottest"), use_cache=True, start="measured"):
    """Per-station FireBC and geometry. Heavy (about 1 min): analysis march + transient circuit."""
    d, clo = load_cfg(cfg_path, case, scale_mult)
    key = hashlib.md5(repr((open(cfg_path).read(), d, burn, tuple(stations), start)).encode()).hexdigest()[:12]
    cf = CACHE / f"bc_{Path(cfg_path).stem}_{key}.pkl"
    if use_cache and cf.exists():
        return pickle.loads(cf.read_bytes())
    import e5_transient as e5
    from bsep_sim.engine import analysis
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import regen, transient as tr
    res = analysis.analyze(EngineConfig.model_validate(d))
    gas, con, ch = res.gas, res.contour, res.channels
    st = res.regen.arrays()
    ofs, tc_t, cs_t = _cea_tables(res)
    o = res.config.operating
    cs_ss = float(np.interp(o.of, ofs, cs_t))
    pg0 = analysis.gas_static_pressure(res)
    props = tr.IPATable(regen.IPACoolant())
    circ = e5.build(res, props)
    tt, prof = e5.ipsa_profiles()
    t2, p2 = e5.stretch(tt, prof, burn)
    if start == "no_overshoot":
        # fuel flow and injector-manifold pressure established before Pc rises: coolant flow and outlet pressure sit at their
        # steady values until the hold ends. The gas side is also limited to its plateau: no Pc above steady and no O/F
        # (T0) above nominal during the start (the measured start has an oxidiser lead and overshoot). The measured
        # shutdown is kept. This is an idealised best-case start.
        p2 = {k: v.copy() for k, v in p2.items()}
        t_cut = t2[np.nonzero(p2["PTX101"] > 0.5)[0][-1]]
        for k in ("M730", "PTX105"):
            p2[k][t2 < t_cut - 1.0] = 1.0
    elif start != "measured":
        raise ValueError(start)
    c = res.circuits[0]
    m0, p_out0, T_in = c["mdot"], c["p_out"], c["cfg"].T_in
    inp = tr.Inputs(mdot=lambda t: m0 * max(float(np.interp(t, t2, p2["M730"])), 0.0),
                    p_out=lambda t: max(p_out0 * float(np.interp(t, t2, p2["PTX105"])), 1.0e5),
                    T_in=lambda t: T_in, gas_q=e5.gas_model(res, gas, t2, p2))
    r = circ.run(inp, (-1.0, burn + 7.0), circ.initial(T_in), np.round(np.arange(-1.0, burn + 7.0, 0.05), 6), max_step=0.01)
    t_valid = burn + 7.0
    for fl in r.flags:
        mm = re.search(r"BULK BOILING.*from t = ([0-9.]+) s", fl)
        if mm:
            t_valid = min(t_valid, float(mm.group(1)))
    Tk = np.arange(250.0, 2001.0, 25.0)
    out = dict(start=start, k_table=(Tk, np.array([res.liner.conductivity(T) for T in Tk])), liner=res.config.liner,
               case=case if isinstance(case, str) else "custom", cfg=str(cfg_path), scale_mult=scale_mult, burn=burn,
               flags=list(res.flags) + list(r.flags), t_valid=t_valid, stations={}, march=dict(
                   x=st["x"], T_wg=st["T_wg"], q=st["q"]), summary=dict(res.summary), gas_label=getattr(res, "gas_side_label", ""))
    xs = st["x"]
    picks = {"throat": 0.0, "hottest": float(xs[int(np.argmax(st["T_wg"]))])}
    for name in stations:
        x = picks[name] if name in picks else float(name.lower().lstrip("x").rstrip("mm")) * 1e-3     # e.g. "x-3mm"
        rad = float(con.radius(x))
        w, h, t, pitch, b, area, dh = ch.section(x, rad)
        order = np.argsort(r.x)
        sel = (r.t >= -0.2 - 1e-9) & (r.t <= t_valid + 1e-9)
        tcl = r.t[sel]
        hc = np.array([np.interp(x, r.x[order], r.h_c[i][order]) for i in np.nonzero(sel)[0]])
        Tb = np.array([np.interp(x, r.x[order], r.T_b[i][order]) for i in np.nonzero(sel)[0]])
        pc_abs = np.array([np.interp(x, r.x[order], r.p[i][order]) for i in np.nonzero(sel)[0]])
        pn = np.maximum(np.interp(tcl, t2, p2["PTX101"]), 0.0)
        t_cut_start = t2[np.nonzero(p2["PTX101"] > 0.5)[0][-1]]
        mf, mo = p2["M730"], p2["M801"]
        fh, ft0 = [], []
        for tv, pnv in zip(tcl, pn):
            of = o.of * max(np.interp(tv, t2, mo), 1e-3) / max(np.interp(tv, t2, mf), 1e-3)
            of = min(max(of, ofs[0]), ofs[-1])
            if start == "no_overshoot" and tv < t_cut_start - 1.0:
                of = min(of, o.of)
                pnv = min(pnv, 1.0)
            fh.append(0.0 if pnv < 0.1 else (pnv * cs_ss / float(np.interp(of, ofs, cs_t))) ** 0.8)
            ft0.append(float(np.interp(of, ofs, tc_t)) * o.eta_cstar ** 2 if pnv >= 0.1 else gas.t0)
        Tg = np.unique(np.concatenate([np.linspace(250.0, gas.t0 - 1.0, 40)]))
        hss = np.array([gas.q(x, Tr)[0] / (gas.t0 - Tr) for Tr in Tg])
        pg_abs = float(pg0(x)) if callable(pg0) else float(np.interp(x, xs, np.asarray(pg0)))
        pcg = np.maximum(pc_abs - 1e5, 0.0)
        pgg = pn * (pg_abs - 1e5)
        bc = cy.FireBC(t=tcl + 0.2, fh=np.array(fh), T0=np.array(ft0), hc=hc, Tb=Tb, pc=pcg, pg=pgg, h_ss_T=Tg, h_ss=hss,
                       Fx=(pcg - pgg) * rad)
        int(np.argmin(abs(tcl - (burn - 0.5))))
        out["stations"][name] = dict(x=x, r=rad, geom=dict(w=w, b=b, t=t, h=h, clo=clo), bc=bc, march_T_wg=float(
            np.interp(x, np.sort(xs), st["T_wg"][np.argsort(xs)])), march_q=float(np.interp(x, np.sort(xs), st["q"][np.argsort(xs)])),
            t_on=0.2, pn=pn)
    if use_cache:
        CACHE.mkdir(parents=True, exist_ok=True)
        cf.write_bytes(pickle.dumps(out))
    return out


# ------------------------------------------------------------------------------------------------ one station
def build_slice(geom, mat, mesh=MESH, quad="reduced", k_table=None):
    return cy.build_cell(geom["w"], geom["b"], geom["t"], geom["h"], geom["clo"], mat, cy.liner_thermal_props(k_table=k_table),
                         mesh=mesh, quad=quad)


def station_runs(st, nfires=3, brackets=("hold", "pess"), hardenings=("kin", "epp"), mesh=MESH):
    """FE for every (bracket, hardening); heat solved once. Returns dict[(bracket, hardening)] -> (metrics df, out), heat,
    and limit loads per bracket."""
    g, bc = st["geom"], st["bc"]
    KT = st["k_table"]
    s0 = build_slice(g, cy.Material("kin", "hold"), mesh, k_table=KT)
    heat = cy.heat_cycle(s0, bc)
    tt, TT = heat[0], heat[1]
    Tmax_t = np.array([T.max() for T in TT])
    hot_idx = [(i, float(T[s0.node_dof(0.0, 0.0)])) for i, T in enumerate(TT)]
    i_peak = int(np.argmax([h[1] for h in hot_idx]))
    runs, loads = {}, {}
    for br in brackets:
        for hd in hardenings:
            mat = cy.Material(hd, br)
            s = build_slice(g, mat, mesh, k_table=KT)
            out = cy.run_fires(s, bc, nfires, heat)
            df = pd.DataFrame(cy.fire_metrics(out, mat))
            runs[(br, hd)] = (df, out)
        mat = cy.Material("epp", br)
        lam = {}
        # steady plateau: the last state with full chamber pressure before shutdown; and the hottest-hot-face state
        pn_on = np.nonzero(np.array([mech_p(bc, t)[1] for t in tt]) > 0.9 * max(bc.pg.max(), 1.0))[0]
        i_ss = int(pn_on[-1]) if len(pn_on) else i_peak
        for tag, i in (("steady", i_ss), ("peak", i_peak)):
            s = build_slice(g, mat, mesh, k_table=KT)
            pc, pg, fx = mech_p(bc, tt[i])
            lam[tag] = cy.limit_load(s, TT[i], pc, pg, fx)
            lam[tag + "_T_hot"] = float(TT[i][s.node_dof(0.0, 0.0)])
            lam[tag + "_t"] = float(tt[i])
        loads[br] = lam
    # temperature extremes over all states
    info = dict(T_peak=float(Tmax_t.max()), T_hot_face_peak=max(h[1] for h in hot_idx), t_peak=float(tt[i_peak]))
    # hand calc at the peak state and at the last plateau state
    s_h = build_slice(g, cy.Material("kin", "hold"), mesh, k_table=KT)
    pcs = [mech_p(bc, t)[1] for t in tt]
    i_pl = int(np.nonzero(np.array(pcs) > 0.9 * max(pcs))[0][-1])
    hc = {}
    for br in brackets:
        sm = build_slice(g, cy.Material("kin", br), mesh, k_table=KT)
        hc[br] = dict(peak=cy.cell_hand_calc(sm, TT[i_peak]), steady=cy.cell_hand_calc(sm, TT[i_pl]))
    info["T_hot_face_steady"] = float(TT[i_pl][s_h.node_dof(0.0, 0.0)])
    d_r = s_h.node_dof(s_h.geom["half_p"], 0.0)
    info["T_hr_steady"] = float(TT[i_pl][d_r])
    info["T_hr_peak"] = max(float(T[d_r]) for T in TT)
    info["t_steady"] = float(tt[i_pl])
    # temperatures of the hot-face centre through the fire, for the creep estimate
    info["hot_hist"] = np.array([[tt[i], float(TT[i][s_h.node_dof(0.0, 0.0)])] for i in range(len(tt))])
    return runs, loads, info, hc, heat


def mech_p(bc, t):
    return float(np.interp(t, bc.t, bc.pc)), float(np.interp(t, bc.t, bc.pg)), float(np.interp(t, bc.t, bc.Fx))


# ------------------------------------------------------------------------------------------------ failure modes
CREEP_B = [(1283.0, 1.6e-6), (1394.0, 2.5e-5), (1450.0, 7.2e-5)]   # Garcia 1994 Eq (5) roots at 14 MPa (extrapolated)
Q_GARCIA = 485e3                                                   # J/mol, Garcia 1994 activation energy
CREEP_N = 5.5                                                      # Deng 2024 local slope, upper end (3.8-5.5)
CREEP_SPREAD = 1.0e3                                               # the three decades between methods A and B
R_GAS = 8.314


def creep_rate_14MPa(T):
    """strain rate at 14 MPa [1/s]: log-linear in 1/T through the Garcia roots, the same activation energy outside."""
    Ts = np.array([c[0] for c in CREEP_B])
    lr = np.log([c[1] for c in CREEP_B])
    T = np.asarray(T, float)
    inside = np.interp(1.0 / T, 1.0 / Ts[::-1], lr[::-1])
    lo = lr[0] - Q_GARCIA / R_GAS * (1.0 / T - 1.0 / Ts[0])
    hi = lr[-1] - Q_GARCIA / R_GAS * (1.0 / T - 1.0 / Ts[-1])
    return np.exp(np.where(T < Ts[0], lo, np.where(T > Ts[-1], hi, inside)))


# Chen, Dong, Yao, Met. Mater. Int. 27 (2021) 970-984: wrought IN718, constant stress, 800-900 C. Used as printed:
# at 900 C (1173 K) and 25 MPa the specimen had not ruptured after 117.4 h; n = 2.3 at 900 C; Q 446-492 kJ/mol.
CHEN_TR_H, CHEN_SIG, CHEN_T, CHEN_N, CHEN_Q, CHEN_TMIN = 117.4, 25e6, 1173.15, 2.3, 491.8e3, 1073.15


def t_rupture_s(T, sigma):
    """Lower bound on rupture time [s]: 117.4 h at 25 MPa and 900 C, stress scaling with n = 2.3 (no credit below 25 MPa),
    temperature acceleration with Chen's largest Q above 900 C (EXTRAPOLATION beyond the tests), no credit below 900 C."""
    T = np.asarray(T, float)
    sg = np.maximum(np.asarray(sigma, float), CHEN_SIG)
    acc = np.exp(np.where(T > CHEN_T, CHEN_Q / R_GAS * (1.0 / T - 1.0 / CHEN_T), 0.0))
    return CHEN_TR_H * 3600.0 * (CHEN_SIG / sg) ** CHEN_N * acc


def mode_b(st, info, runs, br):
    g = st["geom"]
    bc = st["bc"]
    pc, pg, _ = mech_p(bc, info["t_steady"])
    dp = pc - pg
    sb = cw.ligament_bending(abs(dp), g["w"], g["t"])[0]
    sring = abs(dp) * st["r"] / (g["t"] + g["h"] * g["b"] / (g["w"] + g["b"]) + g["clo"])
    sp_ = max(sb, sring)
    hh = info["hot_hist"]
    t, T = hh[:, 0], hh[:, 1]
    mat = cy.Material("kin", "hold")          # creep stress = hot-face yield of the 'hold' bracket for both brackets (higher stress, conservative)
    on = (T >= CHEN_TMIN).astype(float)
    sy_T = np.array([float(mat.sy(x)) for x in T])
    # life fractions per fire: primary stress alone, and the hot face held at its yield stress (thermal stress, upper bound:
    # the stress relaxes as it creeps)
    D_pri = float(np.trapezoid(on / t_rupture_s(T, np.full_like(T, sp_)), t))
    D_hot = float(np.trapezoid(on / t_rupture_s(T, np.maximum(sy_T, sp_)), t))
    # Garcia / Deng extrapolated strain-rate estimate at 14 MPa, kept for comparison (spread of three decades)
    rate = creep_rate_14MPa(np.maximum(T, 900.0)) * (sp_ / 14e6) ** CREEP_N
    eps_fire = float(np.trapezoid(rate, t))
    return dict(sigma_primary_MPa=sp_ / 1e6, creep_eps_per_fire=eps_fire, D_primary_per_fire=D_pri, D_hotface_per_fire=D_hot,
                t_above_1100K=float(np.trapezoid((T > 1100.0).astype(float), t)),
                T_max_stressed=float(T.max()), extrap_K=float(max(T.max() - CHEN_T, 0.0)))


def mode_c(df_kin, mat_br, nfires):
    """low-cycle fatigue screen at the worst probe: damage sum over the fires for three estimates."""
    out = {}
    probes = [p for p in df_kin.probe.unique() if p != SINGULAR]
    worst = None
    for p in probes:
        d = df_kin[df_kin.probe == p].sort_values("cycle")
        Ts = d.Tmax_K.values
        rngs = d.dEps_p_eq.values + d.dSigma_eq_MPa.values * 1e6 / np.array([float(mat_br.E(T)) for T in Ts])
        est = {}
        # (i) MUS at the peak temperature of the fire, ductility from tensile elongation
        # (ii) MUS at the worst temperature between 300 K and the peak (ductility trough)
        # (iii) NASA TN D-7532 IN718 total-strain-range vs Nf at 300 K (log-log interpolation of the held data)
        Nf_i, Nf_ii, Nf_iii = [], [], []
        for rg, Tm in zip(rngs, Ts):
            Nf_i.append(mus_nf(rg, Tm, mat_br))
            Tgrid = np.arange(300.0, Tm + 1.0, 50.0)
            Nf_ii.append(min(mus_nf(rg, T, mat_br) for T in Tgrid))
            Nf_iii.append(nasa300_nf(rg))
        for k, v in (("mus_peak", Nf_i), ("mus_worstT", Nf_ii), ("nasa300K", Nf_iii)):
            est[k] = (1.0 / sum(1.0 / n for n in v), min(v))      # cycles to failure at the 3-fire damage rate, and at the worst fire
        tot = rngs.max()
        if worst is None or tot > worst[1]:
            worst = (p, tot, est, rngs)
    p, tot, est, rngs = worst
    out.update(probe=p, total_range=tot, ranges=list(rngs))
    for k, (nf_eff, nf_min) in est.items():
        out[f"Nf_{k}"] = nf_min
        out[f"damage_{k}"] = nfires / nf_min if nf_min > 0 else float("inf")
    return out


def mus_nf(rng, T, mat):
    T = float(T)
    Su, E = float(mat.su(T)), float(mat.E(T))
    D = float(mat.fracture_strain(T))
    RA = 100.0 * (1.0 - math.exp(-D))
    try:
        return lf.mus_life(rng, Su, E, RA, N_bounds=(0.01, 1e15))
    except ValueError:
        return 1e15 if rng < 1e-3 else 0.01


_NASA = None


def nasa300_nf(rng):
    global _NASA
    if _NASA is None:
        rows = [ln.split(",") for ln in open(ROOT / "data/extracted/structures/19740008106_IN718_tables_III_IV.csv")
                if ln.startswith("IV,300,")]
        a = np.array([[float(r[2]), float(r[3])] for r in rows])
        _NASA = (np.log(a[::-1, 1]), np.log(a[::-1, 0]))
    x, y = _NASA
    if rng > math.exp(x[-1]):
        s = (y[-1] - y[-2]) / (x[-1] - x[-2])
        return math.exp(y[-1] + s * (math.log(rng) - x[-1]))
    return math.exp(np.interp(math.log(rng), x, y))


def judge(modes):
    """modes: dict mode -> list of per-variant statuses -> 'yes' | 'no' | 'cannot say' (all agree or cannot say)."""
    v = set(modes)
    if v == {"yes"}:
        return "yes"
    if v == {"no"}:
        return "no"
    if "no" in v and "yes" not in v:
        return "no"
    return "cannot say"


def evaluate(st, runs, loads, info, hc, nfires=3):
    """Per property bracket and per mode: numbers and a verdict. Returns list of dict rows."""
    rows = []
    for br in ("hold", "pess"):
        mat = cy.Material("kin", br)
        row = dict(bracket=br)
        # (a) limit load
        lam = loads[br]
        la = min(lam["steady"], lam["peak"])
        row.update(a_lam_steady=lam["steady"], a_lam_peak=lam["peak"], a_T_hot_peak=lam["peak_T_hot"],
                   a_verdict="yes" if la > 1.0 else "no")
        # (b) creep: Chen 2021 rupture bound (primary stress, and hot face at yield), 3 fires
        mb = mode_b(st, info, runs, br)
        Dp, Dh = mb["D_primary_per_fire"] * nfires, mb["D_hotface_per_fire"] * nfires
        row.update(b_sigma_primary_MPa=mb["sigma_primary_MPa"], b_D_creep_primary=Dp, b_D_creep_hotface=Dh,
                   b_extrapolated_K=mb["extrap_K"], b_strain_rate_estimate_3fires=mb["creep_eps_per_fire"] * nfires,
                   b_hot_time_s=mb["t_above_1100K"] * nfires)
        row["b_verdict"] = "no" if max(Dp, Dh) >= 1.0 else ("yes" if Dh < 0.1 else "cannot say")
        # (c) fatigue, kinematic and perfectly plastic
        cs = {}
        for hd in ("kin", "epp"):
            r = mode_c(runs[(br, hd)][0], mat, nfires)
            cs[hd] = r
        worst_dmg = max(max(r[k] for k in r if k.startswith("damage_")) for r in cs.values())
        max(min(r[k] for k in r if k.startswith("damage_")) for r in cs.values())
        row.update(c_range_total=max(r["total_range"] for r in cs.values()), c_Nf_mus_peak=min(r["Nf_mus_peak"] for r in cs.values()),
                   c_Nf_mus_worstT=min(r["Nf_mus_worstT"] for r in cs.values()),
                   c_Nf_nasa300K=min(r["Nf_nasa300K"] for r in cs.values()), c_damage_max=worst_dmg)
        row["c_verdict"] = "no" if worst_dmg >= 1.0 else ("yes" if worst_dmg <= 0.1 else "cannot say")
        # (d) ductility exhaustion and ratchet
        ex, drift = 0.0, 0.0
        for hd in ("kin", "epp"):
            d = runs[(br, hd)][0]
            d = d[d.probe != SINGULAR]
            last = d[d.cycle == d.cycle.max()]
            ex = max(ex, float(last.exhaustion.max()))
            drift = max(drift, float(d.groupby("probe").drift_eq.apply(lambda v: np.abs(v).sum()).max()))
        row.update(d_exhaustion=ex, d_ratchet_eq_total=drift, d_peeq_end_max=float(
            max(runs[(br, hd)][0].query("probe != @SINGULAR").peeq_end.max() for hd in ("kin", "epp"))))
        row["d_verdict"] = "no" if ex >= 1.0 else ("yes" if ex < 0.5 else "cannot say")
        # (e) melting
        Tpk = info["T_peak"]
        row.update(e_T_peak=Tpk, e_margin_incipient_asbuilt=T_INCIPIENT_ASBUILT_CALC - Tpk,
                   e_margin_incipient_cast=T_INCIPIENT_CAST_CITED - Tpk, e_margin_solidus_dta=T_SOLIDUS_DTA - Tpk,
                   e_margin_solidus_datasheet=T_SOLIDUS_DATASHEET - Tpk)
        row["e_verdict_asbuilt"] = "no" if Tpk >= T_INCIPIENT_CAST_CITED else ("yes" if Tpk < T_INCIPIENT_ASBUILT_CALC else "cannot say")
        row["e_verdict_homog"] = "no" if Tpk >= T_SOLIDUS_DATASHEET else "yes"
        rows.append(row)
    return rows


def overall(rows):
    out = {}
    for tag, key in (("asbuilt", "e_verdict_asbuilt"), ("homog", "e_verdict_homog")):
        vs = []
        for r in rows:
            vs += [r["a_verdict"], r["b_verdict"], r["c_verdict"], r["d_verdict"], r[key]]
        out[tag] = "no" if "no" in vs else ("yes" if set(vs) == {"yes"} else "cannot say")
    return out


def run_station(bcd, name, nfires=3, mesh=MESH):
    st = bcd["stations"][name]
    st["burn"] = bcd["burn"]
    st["k_table"] = bcd["k_table"]
    runs, loads, info, hc, heat = station_runs(st, nfires, mesh=mesh)
    rows = evaluate(st, runs, loads, info, hc, nfires)
    res = []
    for r in rows:
        br = r["bracket"]
        row = dict(config=Path(bcd["cfg"]).name, case=bcd["case"], scale_mult=bcd["scale_mult"], station=name,
                   x_mm=st["x"] * 1e3, march_T_wg_K=st["march_T_wg"], T_hot_face_steady_K=info["T_hot_face_steady"],
                   T_hot_face_peak_K=info["T_hot_face_peak"], T_hr_steady_K=info["T_hr_steady"], T_hr_peak_K=info["T_hr_peak"], start=bcd.get("start", "measured"), T_peak_K=info["T_peak"], t_peak_s=info["t_peak"], **r)
        for hd in ("kin", "epp"):
            df = runs[(br, hd)][0]
            for p in ("hc", "hw", "hr", "cw"):
                d = df[df.probe == p].sort_values("cycle")
                if d.empty:
                    continue
                row[f"{hd}_{p}_dEps_p_eq_f1_pct"] = 100 * d.dEps_p_eq.iloc[0]
                row[f"{hd}_{p}_dEps_p_eq_last_pct"] = 100 * d.dEps_p_eq.iloc[-1]
                row[f"{hd}_{p}_peeq_end_pct"] = 100 * d.peeq_end.iloc[-1]
                row[f"{hd}_{p}_drift_eq_total_pct"] = 100 * d.drift_eq.abs().sum()
                row[f"{hd}_{p}_res_hoop_MPa"] = d.res_hoop_MPa.iloc[-1]
            d = df[df.probe == "hc"].sort_values("cycle")
            row[f"{hd}_thinning_um_last"] = d.thinning_um.iloc[-1] if len(d) else float("nan")
            row[f"{hd}_converged"] = bool(df.ok.all()) and len(df.cycle.unique()) == nfires
            bad = [f["cycle"] for f in runs[(br, hd)][1]["fires"] if not f["ok"]]
            row[f"{hd}_first_failed_fire"] = (bad[0] if bad else (0 if len(df.cycle.unique()) == nfires else len(df.cycle.unique()) + 1))
        h = hc[br]["peak"]
        row.update(hand_total_pct=100 * h["total"], hand_elastic_pct=100 * h["elastic"], hand_plastic_eq_pct=100 * h["plastic_eq"],
                   hand_d_mm_pct=100 * h["d_mm"], hand_d_wall_pct=100 * h["d_wall"])
        res.append(row)
    ov = overall(rows)
    for r in res:
        r["overall_asbuilt"], r["overall_homog"] = ov["asbuilt"], ov["homog"]
    return res, (runs, loads, info, hc, heat)


def perfire_rows(bcd, name, runs, nfires):
    """one row per (bracket, hardening, probe, fire): plastic range, MUS fatigue damage of that fire (worst temperature
    between 300 K and the fire peak), PEEQ gain, ratchet drift, cumulative ductility exhaustion, convergence."""
    rows = []
    for (br, hd), (df, out) in runs.items():
        mat = cy.Material(hd, br)
        done = {f["cycle"]: f["ok"] for f in out["fires"]}
        for _, r in df.iterrows():
            Ts = np.arange(300.0, r.Tmax_K + 1.0, 50.0)
            rng = r.dEps_p_eq + r.dSigma_eq_MPa * 1e6 / float(mat.E(r.Tmax_K))
            nf = min(mus_nf(rng, T, mat) for T in Ts) if r.probe != SINGULAR else float("nan")
            rows.append(dict(config=Path(bcd["cfg"]).name, case=bcd["case"], start=bcd.get("start", "measured"), station=name,
                             bracket=br, hardening=hd, probe=r.probe, fire=int(r.cycle), converged=bool(r.ok),
                             T_peak_K=r.Tmax_K, dEps_p_eq_pct=100 * r.dEps_p_eq, total_range_pct=100 * rng,
                             D_LCF_fire=1.0 / nf if nf == nf else float("nan"), peeq_gain_pct=100 * r.peeq_gain,
                             D_ratchet_drift_pct=100 * r.drift_eq, exhaustion_cum=r.exhaustion))
        for c in range(1, nfires + 1):
            if c not in done:
                rows.append(dict(config=Path(bcd["cfg"]).name, case=bcd["case"], start=bcd.get("start", "measured"), station=name,
                                 bracket=br, hardening=hd, probe="all", fire=c, converged=False))
            elif not done[c]:
                rows.append(dict(config=Path(bcd["cfg"]).name, case=bcd["case"], start=bcd.get("start", "measured"), station=name,
                                 bracket=br, hardening=hd, probe="all", fire=c, converged=False))
    return rows


def harmonise_creep(df):
    """Rows written before the creep stress was fixed to the 'hold' yield for both brackets: copy the creep columns of the
    hold row to the pess row of the same case, redo the (b) verdict and the overall verdicts."""
    df = df.copy()
    keys = [k for k in ("config", "case", "station", "scale_mult", "gas_scale", "start") if k in df.columns]
    cols = [c for c in df.columns if c.startswith("b_")]
    out = []
    for _, g in df.groupby(keys, dropna=False, sort=False):
        h = g[g.bracket == "hold"].iloc[0]
        g = g.copy()
        for c in cols:
            g.loc[g.bracket == "pess", c] = h[c]
        g["b_verdict"] = [("no" if max(a, b) >= 1.0 else ("yes" if b < 0.1 else "cannot say"))
                          for a, b in zip(g.b_D_creep_primary, g.b_D_creep_hotface)]
        ov = overall([r for _, r in g.iterrows()])
        g["overall_asbuilt"], g["overall_homog"] = ov["asbuilt"], ov["homog"]
        out.append(g)
    return pd.concat(out).reset_index(drop=True)


# ------------------------------------------------------------------------------------------------ verification set
def _sector_bc():
    """FireBC of the Abaqus 3-D sector run (2.3x residual case, gas scale 0.271) at the throat plane x = 0, from the same
    cached boundary data (tools/abaqus_sector3d.params): zones 3 and 4 averaged, h_g(x=0), T0(t), pn(t)."""
    import abaqus_sector3d as a3
    PAR, _ = a3.params(5, 0.271)
    tt = np.array(PAR["tt"])[:-2]
    n = len(tt)
    i0 = int(round((0.0 - PAR["x0"]) / PAR["dxt"]))
    avg = lambda a: 0.5 * (np.array(a[3]) + np.array(a[4]))[:n]      # noqa: E731
    pc = np.array(PAR["pc"])[:n] * 1e6
    pg = np.array(PAR["pn"])[:n] * PAR["pg"][i0] * 1e6
    r = PAR["rh"][i0] * 1e-3
    hg = PAR["hg"][i0]
    bc = cy.FireBC(t=tt, fh=np.array(PAR["fh"])[:n], T0=np.array(PAR["ft0"])[:n], hc=avg(PAR["hc"]), Tb=avg(PAR["tb"]), pc=pc,
                   pg=pg, h_ss_T=np.array([0.0, 5000.0]), h_ss=np.array([hg, hg]), Fx=(pc - pg) * r)
    kt = np.array(PAR["k"])
    return bc, (kt[:, 0], kt[:, 1]), PAR


def verify(quick=False):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    OUTV.mkdir(parents=True, exist_ok=True)
    out = {}
    # ---- 1. elastic limit against the wall cell (Abaqus 2026 HF5)
    ex = pd.read_csv(ROOT / "abaqus/wall_cell/expected.csv")
    ab = pd.read_csv(ROOT / "data/verification/wall_cell_bsep_vs_abaqus.csv")
    w2 = pd.read_csv(ROOT / "data/verification/wall2d_e5_60bar_2kN_s0.271.csv")
    names = {"max_q": "max q", "chamber": "chamber", "exit": "exit"}
    rows = []
    for stn in names:
        g = w2[w2.station == names[stn]].iloc[0]
        e = ex[(ex.station == stn) & (ex.point == "hot_mid")].iloc[0]
        kt = cy.parse_abaqus_k(ROOT / f"abaqus/wall_cell/{stn}_heat.inp")
        r = cy.wall_cell_elastic(g.w_n_mm * 1e-3, g.rib_n_mm * 1e-3, g.t_mm * 1e-3, g.h_mm * 1e-3, 1e-3, e.h_g, e.T0, e.h_c,
                                 e.T_b, e.dp_Pa, e.E_Pa, e.nu, kt)
        for k, v in r.items():
            a = ab[(ab.station == stn) & (ab.point == k)].iloc[0]
            rows.append(dict(station=stn, point=k, T_slice=v[0], T_abaqus=a.T_K_abq, dT=v[0] - a.T_K_abq,
                             S11_slice_MPa=v[1] / 1e6, S11_abaqus_MPa=a.S11_MPa_abq, S33_slice_MPa=v[2] / 1e6,
                             Mises_slice_MPa=v[3] / 1e6, Mises_abaqus_MPa=a.Mises_MPa_abq,
                             dMises_pct=100 * (v[3] / 1e6 / a.Mises_MPa_abq - 1)))
    # plate benchmark
    t = 0.8e-3
    from skfem import MeshQuad1
    m = MeshQuad1.init_tensor(np.linspace(0, 0.5e-3, 5), np.linspace(0, t, 9))
    s = cy.Slice(m, cy.Material(elastic=True, E=200e9, nu=0.3, eth=lambda T: 13e-6 * (T - 700.0)))
    s.advance(900 - 400 * s.X[1] / t, 0, 0)
    sv = s.vertex_value(s.sig[:, 0])
    rows.append(dict(station="plate", point="hot_mid", S11_slice_MPa=sv[s.nearest_vertex(0, 0)] / 1e6, S11_abaqus_MPa=-742.857,
                     dMises_pct=100 * (abs(sv[s.nearest_vertex(0, 0)]) / 1e6 / 742.857 - 1)))
    df1 = pd.DataFrame(rows)
    df1.to_csv(OUTV / "v1_wall_cell_elastic.csv", index=False)
    out["v1"] = df1
    print("V1 elastic limit: max |dT| %.3f K, max |dMises| %.3f %%" % (df1.dT.abs().max(), df1.dMises_pct.abs().max()))
    # ---- 2a. one-element uniaxial cyclic
    E, nu, sy, H = 200e9, 0.3, 300e6, 20e9
    mat = cy.Material("kin", E=E, nu=nu, eth=lambda T: 0 * T, sy=sy, H=H)
    m1 = MeshQuad1.init_tensor(np.array([0, 1.0]), np.array([0, 1.0]))
    s = cy.Slice(m1, mat, hoop="strain", axial="force")
    Tn = np.full(s.N, 293.15)
    Et = E * H / (E + H)
    rows = []
    for e in (0.01, -0.01, 0.01, -0.01):
        s.advance(Tn, 0, 0, hoop=e, axial=0.0)
        an = np.sign(e) * (sy + Et * (0.01 - sy / E))
        rows.append(dict(strain=e, sigma_fe_MPa=s.sig[:, 0].mean() / 1e6, sigma_analytic_MPa=an / 1e6,
                         peeq_fe=float(s.peeq.mean()), sigma_z_MPa=s.sig[:, 2].mean() / 1e6))
    # perfectly plastic
    s = cy.Slice(m1, cy.Material("epp", E=E, nu=nu, eth=lambda T: 0 * T, sy=sy, H=0.0), hoop="strain", axial="force")
    s.advance(Tn, 0, 0, hoop=0.01, axial=0.0)
    rows.append(dict(strain=0.01, sigma_fe_MPa=s.sig[:, 0].mean() / 1e6, sigma_analytic_MPa=sy / 1e6, peeq_fe=float(s.peeq.mean()),
                     sigma_z_MPa=s.sig[:, 2].mean() / 1e6))
    df2 = pd.DataFrame(rows)
    # analytic PEEQ after the 4 reversals of the kinematic path: each 1 % leg (after the first) adds 2 x (0.01 - sy/E... )
    df2.to_csv(OUTV / "v2a_uniaxial.csv", index=False)
    out["v2a"] = df2
    print("V2a uniaxial: max |dsigma| %.3g MPa" % (df2.sigma_fe_MPa - df2.sigma_analytic_MPa).abs().max())
    # ---- 2b. Bree plate
    rows = []
    for X in (0.2, 0.4, 0.6, 0.8):
        # elastic limit
        lo, hi = 0.0, 3.0
        for _ in range(9):
            mid = 0.5 * (lo + hi)
            c = cy.bree_run(X, mid, ncyc=4)["cls"]
            lo, hi = (mid, hi) if c == "E" else (lo, mid)
        y_e = 0.5 * (lo + hi)
        lo, hi = (1.0 - X), (1.0 / X if X <= 0.5 else 4 * (1 - X)) * 2.0 + 1.0
        for _ in range(9):
            mid = 0.5 * (lo + hi)
            c = cy.bree_run(X, mid, ncyc=16)["cls"]
            lo, hi = (lo, mid) if c == "R" else (mid, hi)
        y_r = 0.5 * (lo + hi)
        y_p = float("nan")
        if X <= 0.5:
            lo, hi = 1.0 - X, 4.0
            for _ in range(8):
                mid = 0.5 * (lo + hi)
                c = cy.bree_run(X, mid, ncyc=8)["cls"]
                lo, hi = (lo, mid) if c in ("P", "R") else (mid, hi)
            y_p = 0.5 * (lo + hi)
        rows.append(dict(X=X, Y_elastic_fe=y_e, Y_elastic_bree=1 - X, Y_reverse_fe=y_p, Y_reverse_bree=2.0 if X <= 0.5 else float("nan"),
                         Y_ratchet_fe=y_r, Y_ratchet_bree=(1.0 / X if X <= 0.5 else 4 * (1 - X))))
        print("Bree", rows[-1])
    df2b = pd.DataFrame(rows)
    df2b["err_ratchet_pct"] = 100 * (df2b.Y_ratchet_fe / df2b.Y_ratchet_bree - 1)
    df2b["err_elastic_pct"] = 100 * (df2b.Y_elastic_fe / df2b.Y_elastic_bree - 1)
    df2b.to_csv(OUTV / "v2b_bree.csv", index=False)
    out["v2b"] = df2b
    # the plot
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    Xs = np.linspace(0.001, 1, 400)
    Yr = np.where(Xs <= 0.5, 1 / Xs, 4 * (1 - Xs))
    ax.plot(Xs, np.minimum(Yr, 8), "k-", lw=1.6, label="Bree (1967) ratchet boundary")
    ax.plot(Xs, 1 - Xs, "k--", lw=1.2, label="elastic limit X + Y = 1")
    ax.plot([0, 0.5], [2, 2], "k:", lw=1.2, label="reversed plasticity Y = 2")
    ax.plot(df2b.X, df2b.Y_ratchet_fe, "o", color="#c0392b", label="FE ratchet boundary")
    ax.plot(df2b.X, df2b.Y_elastic_fe, "s", color="#2471a3", label="FE elastic limit")
    ax.plot(df2b.X[df2b.X <= 0.5], df2b.Y_reverse_fe[df2b.X <= 0.5], "^", color="#1e8449", label="FE reversed plasticity")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 8)
    ax.set_xlabel("X = primary stress / yield")
    ax.set_ylabel("Y = thermal surface stress / yield")
    ax.set_title("Bree plate: FE boundaries on the analytic diagram")
    ax.legend(fontsize=7.5, loc="upper right")
    fig.tight_layout()
    fig.savefig(OUTV / "bree.png", dpi=140)
    plt.close(fig)
    # ---- 3. 5-cycle Abaqus sector at the 2.3x case
    bc, kt, PAR = _sector_bc()
    g = dict(w=1.5e-3, b=1.1626e-3, t=0.8e-3, h=1.5e-3, clo=1.0e-3)
    mat = cy.Material("kin", "hold")
    s = build_slice(g, mat, MESH, k_table=kt)
    heat = cy.heat_cycle(s, bc)
    out_f = cy.run_fires(s, bc, 5, heat)
    dm = pd.DataFrame(cy.fire_metrics(out_f, mat))
    dm.to_csv(OUTV / "v3_sector3d_slice_all.csv", index=False)
    ab3 = pd.read_csv(ROOT / "data/verification/abaqus3d_sector_cycles.csv")
    rows = []
    for p in ("hc", "hw", "hr", "cc", "cw"):
        a = ab3[(ab3.probe == f"{p}_x0") & (ab3.cycle == 5)].iloc[0]
        a1 = ab3[(ab3.probe == f"{p}_x0") & (ab3.cycle == 1)].iloc[0]
        a4 = ab3[(ab3.probe == f"{p}_x0") & (ab3.cycle == 4)].iloc[0]
        d5 = dm[(dm.probe == p) & (dm.cycle == 5)].iloc[0]
        d1 = dm[(dm.probe == p) & (dm.cycle == 1)].iloc[0]
        rows.append(dict(probe=p, Tmax_abaqus_K=a.Tmax_K, Tmax_slice_K=d5.Tmax_K,
                         dEps_c5_abaqus_pct=100 * a.dEps_p_eq, dEps_c5_slice_pct=100 * d5.dEps_p_eq,
                         dEps_c1_abaqus_pct=100 * a1.dEps_p_eq, dEps_c1_slice_pct=100 * d1.dEps_p_eq,
                         peeq_gain_c5_abaqus_pct=100 * (a.PEEQ_end - a4.PEEQ_end), peeq_gain_c5_slice_pct=100 * d5.peeq_gain,
                         peeq_end_abaqus_pct=100 * a.PEEQ_end, peeq_end_slice_pct=100 * d5.peeq_end,
                         hoop_drift_abaqus_pct=100 * (a.PE22_end - a4.PE22_end), hoop_drift_slice_pct=100 * d5.drift_hoop,
                         axial_drift_abaqus_pct=100 * (a.PE33_end - a4.PE33_end), axial_drift_slice_pct=100 * d5.drift_axial,
                         res_hoop_abaqus_MPa=a.S22_end_MPa, res_hoop_slice_MPa=d5.res_hoop_MPa,
                         res_axial_abaqus_MPa=a.S33_end_MPa, res_axial_slice_MPa=d5.res_axial_MPa))
    df3 = pd.DataFrame(rows)
    df3.to_csv(OUTV / "v3_sector3d_comparison.csv", index=False)
    out["v3"] = df3
    print(df3.round(3).T.to_string())
    # hand calc at this case
    TT = heat[1]
    ipk = int(np.argmax([T[s.node_dof(0.0, 0.0)] for T in TT]))
    h = cy.cell_hand_calc(s, TT[ipk])
    pd.DataFrame([dict(state="peak hot-face temperature (start-up overshoot)", **h,
                       fe_dEps_p_eq_last=float(dm[(dm.probe == "hc") & (dm.cycle == 5)].dEps_p_eq.iloc[0]))]).to_csv(
        OUTV / "v3_hand_calc.csv", index=False)
    out["hand"] = h
    print("hand calc:", {k: round(v, 5) for k, v in h.items()})
    # loops figure: hoop stress against hoop plastic strain at the three hot-face probes
    fig, axs = plt.subplots(1, 2, figsize=(10, 4))
    for p, c in (("hc", "#2471a3"), ("hr", "#c0392b")):
        for f in out_f["fires"]:
            xs = [0.0] + [r[p]["ep"][0] * 100 for r in f["recs"]]
            ys = [0.0 if f["cycle"] == 1 and False else (f["recs"][0][p]["sig"][0] / 1e6)] + [r[p]["sig"][0] / 1e6 for r in f["recs"]]
            axs[0].plot(xs[1:], ys[1:], color=c, alpha=0.25 + 0.15 * f["cycle"], lw=1.1,
                        label=p if f["cycle"] == 5 else None)
    axs[0].set_xlabel("hoop plastic strain, %")
    axs[0].set_ylabel("hoop stress, MPa")
    axs[0].set_title("Hot-face hysteresis, 5 fires (2-D slice)")
    axs[0].legend()
    for p, c in (("hc", "#2471a3"), ("hw", "#1e8449"), ("hr", "#c0392b")):
        sub = dm[dm.probe == p]
        axs[1].plot(sub.cycle, 100 * sub.dEps_p_eq, "o-", color=c, label=f"slice {p}")
        a = ab3[ab3.probe == f"{p}_x0"]
        axs[1].plot(a.cycle, 100 * a.dEps_p_eq, "x--", color=c, label=f"Abaqus 3-D {p}")
    axs[1].set_xlabel("fire")
    axs[1].set_ylabel("plastic strain range, %")
    axs[1].set_title("Strain range per fire: slice and 3-D sector")
    axs[1].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(OUTV / "sector3d_comparison.png", dpi=140)
    plt.close(fig)
    if quick:
        return out
    # ---- mesh convergence (same case)
    rows = []
    for name, mesh in (("A", (6, 4, 6, 6, 2)), ("B", (8, 6, 8, 8, 3)), ("C", (12, 8, 12, 12, 4)), ("D", (16, 12, 16, 16, 6)),
                       ("E", (24, 16, 24, 20, 8))):
        s = build_slice(g, mat, mesh, k_table=kt)
        o = cy.run_fires(s, bc, 5)
        d = pd.DataFrame(cy.fire_metrics(o, mat))
        d = d[d.cycle == 5]
        for _, r in d.iterrows():
            rows.append(dict(mesh=name, nel=s.nel, probe=r.probe, dEps_p_eq_pct=100 * r.dEps_p_eq, peeq_gain_pct=100 * r.peeq_gain,
                             drift_hoop_pct=100 * r.drift_hoop, res_hoop_MPa=r.res_hoop_MPa, Tmax_K=r.Tmax_K))
    dc = pd.DataFrame(rows)
    dc.to_csv(OUTV / "mesh_convergence.csv", index=False)
    # ---- time-step convergence on mesh B
    rows = []
    for name, kw, mdp in (("production", {}, 2e-3), ("2x dt (old default)", dict(mech_dt_fast=0.1, mech_dt_steady=0.5, heat_dt=0.025), 4e-3),
                          ("half dt", dict(mech_dt_fast=0.025, mech_dt_steady=0.125, heat_dt=0.00625), 2e-3),
                          ("dpeeq 5e-4", {}, 5e-4)):
        b2 = cy.FireBC(**{**bc.__dict__, **kw})
        s = build_slice(g, mat, MESH, k_table=kt)
        s.max_dpeeq = mdp
        o = cy.run_fires(s, b2, 5)
        d = pd.DataFrame(cy.fire_metrics(o, mat))
        d = d[d.cycle == 5]
        for _, r in d.iterrows():
            rows.append(dict(variant=name, probe=r.probe, dEps_p_eq_pct=100 * r.dEps_p_eq, peeq_gain_pct=100 * r.peeq_gain,
                             res_hoop_MPa=r.res_hoop_MPa))
    pd.DataFrame(rows).to_csv(OUTV / "timestep_convergence.csv", index=False)
    return out


def plot_sweep(files, out, labels=None):
    """margins against the peak 2-D hot-face temperature, one line per start sequence; yes / cannot say / no bands."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(2, 2, figsize=(10, 7), sharex=True)
    cols = ["#1f4e79", "#c0392b", "#1e8449"]
    for k, f in enumerate(files):
        d = pd.read_csv(f)
        d = d[d.bracket == "hold"].sort_values("T_peak_K")
        dp = pd.read_csv(f)
        dp = dp[dp.bracket == "pess"].sort_values("T_peak_K")
        lab = (labels or [Path(f).stem])[k]
        axs[0, 0].semilogy(d.T_peak_K, d.a_lam_peak, "o-", color=cols[k], label=lab + " (hold)")
        axs[0, 0].semilogy(dp.T_peak_K, dp.a_lam_peak.clip(lower=0.3), "s--", color=cols[k], alpha=0.6, label=lab + " (pess)")
        axs[0, 1].semilogy(d.T_peak_K, d.b_D_creep_hotface.clip(lower=1e-4), "o-", color=cols[k], label=lab + ": hot face at yield")
        axs[0, 1].semilogy(d.T_peak_K, d.b_D_creep_primary.clip(lower=1e-4), "o:", color=cols[k], alpha=0.6, label=lab + ": primary stress")
        axs[1, 0].semilogy(d.T_peak_K, d.c_damage_max.clip(lower=1e-3), "o-", color=cols[k])
        axs[1, 0].semilogy(dp.T_peak_K, dp.c_damage_max.clip(lower=1e-3), "s--", color=cols[k], alpha=0.6)
        axs[1, 1].semilogy(d.T_peak_K, d.d_exhaustion.clip(lower=1e-2), "o-", color=cols[k])
        axs[1, 1].semilogy(dp.T_peak_K, dp.d_exhaustion.clip(lower=1e-2), "s--", color=cols[k], alpha=0.6)
    ref = {(0, 0): (1.0, "collapse load factor 1"), (0, 1): (1.0, "creep life used"), (1, 0): (1.0, "damage 1"),
           (1, 1): (1.0, "ductility used up")}
    ttl = {(0, 0): "(a) limit-load factor (collapse / applied pressure)", (0, 1): "(b) creep rupture life fraction, 3 fires (Chen 2021 bound)",
           (1, 0): "(c) fatigue damage after 3 fires", (1, 1): "(d) ductility exhaustion after 3 fires"}
    for (i, j), (v, lab) in ref.items():
        axs[i, j].axhline(v, color="k", lw=1)
        axs[i, j].set_title(ttl[(i, j)], fontsize=9)
        for T, c, t in ((T_INCIPIENT_ASBUILT_CALC, "#d68910", "as-built incipient melting (calc.)"),
                        (T_INCIPIENT_CAST_CITED, "#a04000", "as-cast incipient melting (cited)")):
            axs[i, j].axvline(T, color=c, ls="--", lw=1, label=t if (i, j) == (0, 0) else None)
        axs[i, j].grid(alpha=0.3)
        axs[i, j].set_xlabel("peak hot-face temperature, 2-D slice, K") if i == 1 else None
    axs[0, 0].legend(fontsize=6.5)
    axs[0, 1].legend(fontsize=6.5)
    fig.suptitle("Three fires: margins against the peak hot-face temperature (heat load swept)", fontsize=11)
    fig.tight_layout()
    fig.savefig(out, dpi=140)
    plt.close(fig)


def hotspot(slice_csv_perfire, out_csv, abq_csv=None, probe_pair=("hr", "x1.5mm")):
    """3-D hot-spot row: Abaqus run 2 (58 deg, 2.3x, 30 um layer, old k; transcribed nodal values, mesh convergence unknown)
    judged with the slice's own measures. Ratio 3-D hot spot / 2-D slice for the same case. Needs the per-fire csv of
    `--case abq_run2 --station x1.5mm x0mm --fires 5 --burn 5.6` on configs/e5_60bar_2kN_hx58_90bar.yaml."""
    abq = pd.read_csv(abq_csv or ROOT / "data/verification/abaqus3d_sector_run2_hs.csv")
    hs = abq[abq.probe == "hs_x1.5"].set_index("cycle")
    pf = pd.read_csv(slice_csv_perfire)
    pf = pf[(pf.bracket == "hold") & (pf.hardening == "kin")]
    out = []
    mat = cy.Material("kin", "hold")
    for st_name, probe in (("x1.5mm", "hr"), ("x1.5mm", "hc"), ("x0mm", "hr"), ("x0mm", "hc")):
        d = pf[(pf.station == st_name) & (pf.probe == probe)].set_index("fire")
        if d.empty:
            continue
        r3 = d.loc[3]
        r5 = d.loc[5] if 5 in d.index else None
        row = dict(slice_station=st_name, slice_probe=probe, slice_range_f3_pct=r3.dEps_p_eq_pct,
                   slice_range_f5_pct=r5.dEps_p_eq_pct if r5 is not None else float("nan"),
                   slice_peeq_3fires_pct=100 * d.loc[:3].peeq_gain_pct.sum() / 100,
                   slice_exhaustion_3fires=d.loc[3].exhaustion_cum, slice_T_peak_K=r3.T_peak_K,
                   hs_range_f3_pct=100 * hs.loc[3].dEps_p_eq, hs_range_f5_pct=100 * hs.loc[5].dEps_p_eq,
                   hs_peeq_3fires=hs.loc[3].PEEQ_end, hs_peeq_5fires=hs.loc[5].PEEQ_end, hs_Tmax_K=hs.loc[3].Tmax_K)
        row["ratio_range_f3"] = row["hs_range_f3_pct"] / row["slice_range_f3_pct"]
        row["ratio_peeq_3fires"] = row["hs_peeq_3fires"] / (row["slice_peeq_3fires_pct"] / 100)
        # same measures as the slice: exhaustion with the slice's own effective ductility, fatigue with the 3-D range
        eff_ductility = (row["slice_peeq_3fires_pct"] / 100) / row["slice_exhaustion_3fires"]
        row["slice_effective_ductility"] = eff_ductility
        row["hs_exhaustion_3fires"] = row["hs_peeq_3fires"] / eff_ductility
        row["hs_exhaustion_3fires_conservative"] = row["hs_peeq_3fires"] / float(mat.fracture_strain(1033.15))   # Haynes ductility trough
        dsig = (hs.loc[3].S22max_MPa - hs.loc[3].S22min_MPa) * 1e6
        rng = hs.loc[3].dEps_p_eq + dsig / float(mat.E(hs.loc[3].Tmax_K))
        row["hs_total_range_pct"] = 100 * rng
        nfs = {"mus_peak": mus_nf(rng, hs.loc[3].Tmax_K, mat),
               "mus_worstT": min(mus_nf(rng, T, mat) for T in np.arange(300.0, hs.loc[3].Tmax_K + 1, 50.0)), "nasa300K": nasa300_nf(rng)}
        for k, v in nfs.items():
            row[f"hs_Nf_{k}"] = v
        row["hs_LCF_damage_3fires"] = 3.0 / min(nfs.values())
        row["hs_verdict_lcf"] = "no" if row["hs_LCF_damage_3fires"] >= 1 else ("yes" if row["hs_LCF_damage_3fires"] <= 0.1 else "cannot say")
        e = row["hs_exhaustion_3fires"]
        row["hs_verdict_exhaustion"] = "no" if e >= 1 else ("yes" if e < 0.5 else "cannot say")
        out.append(row)
    df = pd.DataFrame(out)
    df.to_csv(out_csv, index=False)
    return df


# ------------------------------------------------------------------------------------------------ sweep
def sweep(cfg, scales, station="hottest", nfires=3, base_case="gas2.3x", burn=5.0, start="measured"):
    allrows = []
    for sc in scales:
        try:
            bcd = compute_bc(cfg, dict(gas_side={"scale": 1.0}), scale_mult=sc, burn=burn, stations=(station,), start=start)
            bcd["case"] = f"sweep_scale{sc:g}"
            bcd["burn"] = burn
            rows, _ = run_station(bcd, station, nfires)
        except Exception as e:      # noqa: BLE001  (report and continue: a failed scale is data)
            print(f"scale {sc}: FAILED {type(e).__name__}: {e}")
            continue
        for r in rows:
            r["gas_scale"] = sc
        allrows += rows
        r0 = rows[0]
        print(f"scale {sc:g}: T_peak {r0['T_peak_K']:.0f} K, overall as-built {r0['overall_asbuilt']}, homogenised {r0['overall_homog']}")
    return pd.DataFrame(allrows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config", nargs="?")
    ap.add_argument("--case", nargs="*", default=DEFAULT_CASES)
    ap.add_argument("--station", nargs="*", default=["throat", "hottest"], help="throat, hottest, or x in mm such as x-3mm")
    ap.add_argument("--fires", type=int, default=3)
    ap.add_argument("--scale-mult", type=float, default=1.0)
    ap.add_argument("--burn", type=float, default=5.0)
    ap.add_argument("--out", default="data/e5/e5_three_fires.csv")
    ap.add_argument("--append", action="store_true")
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--start", default="measured", choices=["measured", "no_overshoot"], help="start sequence: measured AEL-type or coolant flow established before Pc rises")
    ap.add_argument("--scales", default="0.15,0.2,0.25,0.3,0.4,0.5,0.6,0.8,1.0")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--hotspot", help="per-fire csv of the abq_run2 slice run: writes data/e5/e5_three_fires_hotspot.csv")
    ap.add_argument("--figure", nargs="*", help="sweep csv files to plot into docs/e5/img/three_fires_sweep.png")
    a = ap.parse_args(argv)
    if a.hotspot:
        df = hotspot(a.hotspot, ROOT / "data/e5/e5_three_fires_hotspot.csv")
        print(df.T.to_string())
        return df
    if a.figure:
        (ROOT / "docs/e5/img").mkdir(parents=True, exist_ok=True)
        return plot_sweep(a.figure, ROOT / "docs/e5/img/three_fires_sweep.png", ["measured start", "no-overshoot start"][:len(a.figure)])
    if a.verify:
        return verify()
    if not a.config:
        ap.error("config required")
    cfg = Path(a.config)
    cfg = cfg if cfg.is_absolute() else ROOT / cfg
    stations = tuple(a.station)
    if a.sweep:
        df = sweep(cfg, [float(s) for s in a.scales.split(",")], stations[-1], a.fires, burn=a.burn, start=a.start)
        out = ROOT / a.out.replace("e5_three_fires", f"e5_three_fires_sweep_{cfg.stem}") if a.out == "data/e5/e5_three_fires.csv" \
            else ROOT / a.out
        df.to_csv(out, index=False)
        print("wrote", out)
        return df
    rows, prow = [], []
    for case in a.case:
        bcd = compute_bc(cfg, case, a.scale_mult, a.burn, stations, start=a.start)
        bcd["burn"] = a.burn
        for s in stations:
            r, extra = run_station(bcd, s, a.fires)
            rows += r
            prow += perfire_rows(bcd, s, extra[0], a.fires)
            r0 = r[0]
            print(f"{cfg.name} {case} {s}: T_peak {r0['T_peak_K']:.0f} K  as-built {r0['overall_asbuilt']}  homogenised {r0['overall_homog']}")
    df = pd.DataFrame(rows)
    out = ROOT / a.out
    pd.DataFrame(prow).to_csv(out.with_name(out.stem + "_perfire.csv"), index=False)
    if a.append and out.exists():
        df = pd.concat([pd.read_csv(out), df])
    df.to_csv(out, index=False)
    print("wrote", out)
    return df


if __name__ == "__main__":
    main()
