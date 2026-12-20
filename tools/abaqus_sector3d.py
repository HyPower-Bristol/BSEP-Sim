# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Inputs of the 3-D Abaqus sector model of the E5 throat region (abaqus/sector3d/).

Writes abaqus/sector3d/gen_sector3d.py (tools/abaqus_sector3d_gen.py with PARAMS filled in): a standalone pure-Python
Abaqus generator for one channel pitch (1/9 of the circumference), x = -25..+25 mm about the throat, helical channel
(65 deg), real contour and channel height, 0.2 mm corner fillets (ASSUMED: no fillet radius is held for E5), cyclic
symmetry by *Equation in cylindrical components, quadratic hexahedra.

Boundary conditions are the 2.3x residual case (gas scale 0.271) of tools/e5_startup_stress.py:
  steady   : regen march h_c, T_b, p; h_g(x) = q(x, T_wg)/(T0 - T_wg) of the march at its own wall temperature
  transient: tools/e5_transient.py with the measured IPSA-102 start-up/shut-down sequence, burn 5.6 s, coolant h_c,
             T_b, p per axial zone from the transient circuit; gas side h_g(x) f(t), T0(t) as the transient's gas_model
  soak     : after t = 7.5 s (the transient's own bulk-boiling flag) the section returns to 293 K (ASSUMED film 500 W/m2K
             on the channel faces, hot face adiabatic) so the residual stress is read at uniform temperature.
Materials: k(T) config liner; E(T), nu(T) Special Metals T4; mean alpha Haynes from T_REF; yield/UTS/elongation of the
Haynes wrought plate table, linear kinematic hardening from yield (plastic strain 0) to UTS at the tabulated elongation
(ASSUMED shape), the same data points at every tabulated temperature.
"""
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd

import e5_transient as e5
import verify_wall2d as w2
from bsep_sim.engine import analysis
from bsep_sim.heat import regen, transient as tr
from bsep_sim.materials import liner as lm
from bsep_sim.structures import allowables as al
from bsep_sim.thermochem import cea

OUT = ROOT / "abaqus" / "sector3d"
BCFILE = ROOT / "abaqus" / "sector3d" / "bc_cache.pkl"
ZED = [-25.0, -14.0, -7.0, -3.0, 0.0, 3.0, 7.0, 14.0, 25.0]       # coolant zone edges, mm
T_START, T_END, T_SOAK = -0.2, 7.5, 300.0
PHASES = [(2.2, 0.02, 0.05), (3.3, 0.1, 0.5), (2.2, 0.02, 0.05), (T_SOAK + 0.0, 0.5, 20.0)]   # (dt, first inc, max inc)
H_SOAK, T_AMB = 500.0, 293.15
TAB_DX = 0.5


def r5(v, n=5):
    if isinstance(v, np.ndarray):
        v = v.tolist()
    if isinstance(v, (list, tuple)):
        return [r5(a, n) for a in v]
    if isinstance(v, dict):
        return {k: r5(a, n) for k, a in v.items()}
    if isinstance(v, (float, np.floating)):
        return float(f"{v:.{n}g}")
    if isinstance(v, np.integer):
        return int(v)
    return v


def time_grid():
    t = [-0.2, -0.1, 0.0] + list(np.round(np.arange(0.05, 0.8001, 0.05), 4)) + list(np.round(np.arange(0.9, 2.0001, 0.1), 4))
    t += list(np.round(np.arange(2.4, 5.2001, 0.4), 4)) + list(np.round(np.arange(5.3, 6.5001, 0.1), 4))
    t += [6.8, 7.2, 7.5]
    return np.array(t)


DESIGNS = {}        # tag -> dict(cfg, scale, gas, um): other configs, gas-side tables and a deposit (--tag on the command line)


def engine_for(design):
    import yaml
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load(open(ROOT / design["cfg"]))
    d["structures"] = None
    d["gas_side"] = dict(scale=1.0, ratio_table=design["gas"] if design["gas"].endswith(".csv") else "data/gas_side/clean_gas_%s_2026-12-14.csv" % design["gas"]) if design.get("gas") else dict(scale=design["scale"])
    d.pop("deposit", None)
    if design.get("um"):
        d["deposit"] = dict(thickness=design["um"] * 1e-6, conductivity=0.62)
    res = analysis.analyze(EngineConfig.model_validate(d))
    return res, res.gas


def build_bc(scale=0.271, burn=5.6, design=None, tag=None):
    """cached: steady march + transient histories"""
    CACHE = BCFILE if (design is None and abs(scale - 0.271) < 1e-9) else BCFILE.with_name("bc_cache_%s.pkl" % (tag or "s%g" % scale))
    if CACHE.exists():
        return pickle.loads(CACHE.read_bytes())
    res, gas = engine_for(design) if design else w2.run_engine(ROOT / "configs/e5_60bar_2kN.yaml", scale)
    st = res.regen.arrays()
    props = tr.IPATable(regen.IPACoolant())
    circ = e5.build(res, props)
    tt, prof = e5.ipsa_profiles()
    t2, p2 = e5.stretch(tt, prof, burn)
    c = res.circuits[0]
    m0, p_out0, T_in = c["mdot"], c["p_out"], res.config.cooling[0].T_in
    inp = tr.Inputs(mdot=lambda t: m0 * max(float(np.interp(t, t2, p2["M730"])), 0.0),
                    p_out=lambda t: max(p_out0 * float(np.interp(t, t2, p2["PTX105"])), 1.0e5),
                    T_in=lambda t: T_in, gas_q=e5.gas_model(res, gas, t2, p2))
    r = circ.run(inp, (-1.0, burn + 6.0), circ.initial(T_in), np.round(np.arange(-1.0, burn + 6.0, 0.05), 6), max_step=0.01)
    # gas model factors of tools/e5_transient.gas_model
    o = res.config.operating
    ofs = np.linspace(0.6, 4.0, 35)
    perf = [cea.performance(o.pc, of, res.config.chamber.eps, o.ipa_dfh_source) for of in ofs]
    tc_t, cs_t = np.array([p.tc for p in perf]), np.array([p.cstar for p in perf])
    cs_ss = float(np.interp(o.of, ofs, cs_t))
    pg0 = analysis.gas_static_pressure(res)
    xg = np.arange(-25.0, 25.0 + 1e-9, TAB_DX)
    Tw = np.interp(xg * 1e-3, st["x"][np.argsort(st["x"])], st["T_wg"][np.argsort(st["x"])])
    hg = np.array([gas.q(x * 1e-3, T)[0] / (gas.t0 - T) for x, T in zip(xg, Tw)])
    pg = np.array([float(pg0(x * 1e-3)) for x in xg])
    ch, con = res.channels, res.contour
    geom = dict(n=int(ch.n_wall), helix=float(np.degrees(ch.helix(0.0))), wall=float(ch.wall(0.0)), cw=float(ch.width(0.0)) / 2.0,
                x=[float(v) for v in con.x], r_hot=[float(v) for v in con.r], h=[float(ch.height(v)) for v in con.x])
    data = dict(geom=geom, st={k: np.asarray(st[k]) for k in ("x", "h_c", "T_b", "p", "T_wg")}, t=r.t, x=r.x, T_b=r.T_b, p=r.p,
                h_c=r.h_c, T_wg=r.T_wg, flags=r.flags, t2=t2, p2=p2, ofs=ofs, tc_t=tc_t, cs_t=cs_t, cs_ss=cs_ss,
                of=o.of, eta=o.eta_cstar, t0=gas.t0, xg=xg, hg=hg, pg=pg, liner=None,
                k=[(T, float(res.liner.conductivity(T))) for T in np.arange(250.0, 1501.0, 50.0)])
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes(pickle.dumps(data))
    return data


def zone_mean(x_m, f, z):
    xs = np.linspace(ZED[z], ZED[z + 1], 41) * 1e-3
    o = np.argsort(x_m)
    return float(np.mean(np.interp(xs, np.asarray(x_m)[o], np.asarray(f)[o])))


def params(ncyc=5, scale=0.271, design=None, tag=None, bound="haynes"):
    d = build_bc(scale, design=design, tag=tag)
    if "geom" in d:
        g = d["geom"]
        ch = pd.DataFrame(dict(x_m=g["x"], r_hot_m=g["r_hot"], channel_height_m=g["h"]))
        geo = dict(t=g["wall"] * 1e3, cw=g["cw"] * 1e3, alpha=g["helix"], N=g["n"])
    else:
        ch = pd.read_csv(ROOT / "runs/e5_60bar_2kN/channels.csv")
        geo = dict(t=0.8, cw=1.7746511873640, alpha=65.0, N=9)
    sub = int(round(TAB_DX / (d["xg"][1] - d["xg"][0])))
    xg, d["hg"], d["pg"] = d["xg"][::sub], d["hg"][::sub], d["pg"][::sub]
    rh = np.interp(xg * 1e-3, ch.x_m, ch.r_hot_m) * 1e3
    hh = np.interp(xg * 1e-3, ch.x_m, ch.channel_height_m) * 1e3
    Z = len(ZED) - 1
    st = d["st"]
    ss = [(zone_mean(st["x"], st["h_c"], z), zone_mean(st["x"], st["T_b"], z), (zone_mean(st["x"], st["p"], z) - 1e5) / 1e6)
          for z in range(Z)]
    tt = time_grid()
    pn = np.maximum(np.interp(tt, d["t2"], d["p2"]["PTX101"]), 0.0)
    mf, mo = d["p2"]["M730"], d["p2"]["M801"]
    fh, ft0 = [], []
    for t in tt:
        of = d["of"] * max(np.interp(t, d["t2"], mo), 1e-3) / max(np.interp(t, d["t2"], mf), 1e-3)
        of = min(max(of, d["ofs"][0]), d["ofs"][-1])
        T0 = float(np.interp(of, d["ofs"], d["tc_t"])) * d["eta"] ** 2
        p_n = float(np.interp(t, d["t2"], d["p2"]["PTX101"]))
        fh.append(0.0 if p_n < 0.1 else (p_n * d["cs_ss"] / float(np.interp(of, d["ofs"], d["cs_t"]))) ** 0.8)
        ft0.append(T0 if p_n >= 0.1 else d["t0"])
    # coolant per zone (from the transient circuit's stations)
    tb = [[] for _ in range(Z)]
    hc = [[] for _ in range(Z)]
    pc = []
    tr_t, tr_x = d["t"], d["x"]
    for t in tt:
        i = int(np.argmin(abs(tr_t - t)))
        assert abs(tr_t[i] - t) < 0.026, (t, tr_t[i])
        for z in range(Z):
            tb[z].append(zone_mean(tr_x, d["T_b"][i], z))
            hc[z].append(zone_mean(tr_x, d["h_c"][i], z))
        pc.append(max(float(np.mean([zone_mean(tr_x, d["p"][i], z) for z in range(Z)])) - 1e5, 0.0) / 1e6)
    # soak (appended): ramp over 1 s to ambient, then constant to the end of the soak
    t_soak0 = tt[-1]
    tt = np.concatenate([tt, [t_soak0 + 1.0, t_soak0 + T_SOAK]])
    fh += [0.0, 0.0]
    ft0 += [ft0[-1], ft0[-1]]
    pn = np.concatenate([pn, [0.0, 0.0]])
    pc += [0.0, 0.0]
    for z in range(Z):
        tb[z] += [T_AMB, T_AMB]
        hc[z] += [H_SOAK, H_SOAK]
    clock = tt - T_START
    # materials
    TZ = al.T_REF
    ths = lambda T: al.thermal_strain(min(T, 1173.15), True, "wrought_Haynes") - al.thermal_strain(TZ, True, "wrought_Haynes")  # noqa
    a_tab = [(T, 1e6 * (al.mean_cte(T, True, "wrought_Haynes") if abs(T - TZ) < 1.0 else ths(T) / (T - TZ)))
             for T in np.arange(275.0, 1326.0, 50.0)]
    E_tab = [(T, al.youngs_modulus(T, "wrought_SM_T4", True) / 1e9, al.poisson(T, True)) for T in np.arange(250.0, 1451.0, 100.0)]
    pl = [(T, sy / 1e6, su / 1e6, el / 100.0) for T, su, sy, el in al._haynes()["tensile"]["wrought_Haynes_plate"]]
    if bound == "lpbf1273":      # Sufiiarov 2022 Table 7, LPBF IN718 + HIP + HT at 1000 C: YS 95, UTS 101 MPa, elongation 43.2 % (docs/sources/structures/in718-high-temperature.md section 3)
        pl.append((1273.0, 95.0, 101.0, 0.432))
    cp = [(T, lm.in718_cp(T)) for T in np.arange(250.0, 1501.0, 50.0)]
    PAR = dict(t=geo["t"], clo=1.0, cw=geo["cw"], R=0.2, alpha=geo["alpha"], N=geo["N"], x0=-25.0, dxt=TAB_DX,
               rh=r5(rh, 6), hh=r5(hh, 5), hg=r5(d["hg"], 4), pg=r5((d["pg"] - 1e5) / 1e6, 5), T0=d["t0"], zed=ZED, ss=r5(ss, 6),
               tt=r5(clock, 5), fh=r5(fh, 4), ft0=r5(ft0, 5), pn=r5(pn, 4), tb=r5(tb, 5), hc=r5(hc, 4), pc=r5(pc, 4),
               k=r5(d["k"], 4), cp=r5(cp, 4), rho=lm.RHO_IN718, E=r5(E_tab, 5), a=r5(a_tab, 4), tz=TZ, pl=r5(pl, 4),
               tinit=T_AMB, ph=[list(p) for p in PHASES], ncyc=ncyc)
    return r5(PAR, 9), d


def main(scale=0.271, ncyc=5, tag=None, cfg=None, gas=None, um=0.0, bound="haynes"):
    OUT.mkdir(parents=True, exist_ok=True)
    design = dict(cfg=cfg, scale=scale, gas=gas, um=um) if cfg else None
    PAR, d = params(ncyc, scale, design, tag, bound)
    src = (ROOT / "tools" / "abaqus_sector3d_gen.py").read_text()
    import textwrap
    body = "PARAMS = {\n" + "".join(" %r: %s,\n" % (k, "\n  ".join(textwrap.wrap(repr(v), 110, break_long_words=False))) for k, v in PAR.items()) + "}"
    src = src[src.index("import sys, math"):].replace("PARAMS = None", body, 1)
    name = ("gen_sector3d.py" if abs(scale - 0.271) < 1e-9 else "gen_sector3d_s%g.py" % scale) if not tag else "gen_sector3d_%s.py" % tag
    (OUT / name).write_text(src)
    import json
    tpl = (ROOT / "tools" / "abaqus_sector3d_gen.py").read_text()
    core = tpl[tpl.index("import sys, math"):].replace("PARAMS = None", "import json\nPARAMS = json.load(open(os.environ.get(\"PARAMS_JSON\", \"params.json\")))", 1)
    (OUT / "gen_sector3d_core.py").write_text(core)
    (OUT / ("params_%s.json" % (tag or "s%g" % scale))).write_text(json.dumps(PAR, separators=(",", ":")))
    print("wrote", OUT / name, len(src), "bytes; transient flags:", d["flags"][:3])


if __name__ == "__main__":
    import argparse
    a = argparse.ArgumentParser()
    a.add_argument("scale", type=float, nargs="?", default=0.271)
    a.add_argument("ncyc", type=int, nargs="?", default=5)
    a.add_argument("--tag"), a.add_argument("--cfg"), a.add_argument("--gas"), a.add_argument("--um", type=float, default=0.0)
    a.add_argument("--bound", default="haynes", choices=("haynes", "lpbf1273"))
    v = a.parse_args()
    main(v.scale, v.ncyc, v.tag, v.cfg, v.gas, v.um, v.bound)
