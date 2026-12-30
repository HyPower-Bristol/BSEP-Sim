# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Does an IN718 wall survive three fires? The repeated-fire slice (structures/cyclic.py) on the start, burn and stop of the design
(engine.analysis.transient), judged for five failure modes. Docs: docs/verification/cyclic-fea.md, "Three-fire check".

Per fire: the transient block of the design, or its default ramps, then 300 s of soak to cold. Every fire is the same. The shape of the
start and stop is an assumption, not a measurement. Modes: (a) limit load, (b) creep, (c) low-cycle fatigue, (d) ratchet and ductility,
(e) melting. Each is "yes" (survives), "no" or "cannot say", for each property bracket above the strength tables ('hold', 'pess').
UNVALIDATED: no fired wall has been compared.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
import pandas as pd

from bsep_sim.textio import TABLES

from . import chamber_wall as cw
from . import cyclic as cy
from . import life as lf

JPL = "data/gas_side/jpl_matched_{}_2026-12-16.csv"
SILICA = dict(thickness=30e-6, conductivity=0.62)      # low end of the published 30 to 140 um, and the published conductivity (config.Deposit)
CASES = {                                              # None: the design as it is. The others replace its heat load and its silica layer
    "asis": None,
    "gas2.3x": dict(gas_side=dict(scale=0.247)),
    "JPLmed": dict(gas_side=dict(ratio_table=JPL.format("median"))),
    "JPLhigh": dict(gas_side=dict(ratio_table=JPL.format("highest"))),
    "JPLmed+PDMS": dict(gas_side=dict(ratio_table=JPL.format("median")), deposit=SILICA),
    "JPLhigh+PDMS": dict(gas_side=dict(ratio_table=JPL.format("highest")), deposit=SILICA),
}
STATIONS = ("throat", "hottest")
BRACKETS, HARDENINGS = ("hold", "pess"), ("kin", "epp")
# melting, K (docs/sources/structures/in718-above-1255K.md, section 6)
T_INCIPIENT_ASBUILT = 1110.0 + 273.15     # Zhao 2020: Scheil calculation, printed IN718 with Laves phase
T_INCIPIENT_CAST = 1165.0 + 273.15        # as-cast, cited by Zhao 2020
# creep: Chen, Dong, Yao, Met. Mater. Int. 27 (2021) 970, wrought IN718, 900 C and 25 MPa: not ruptured after 117.4 h. n = 2.3, largest Q 491.8 kJ/mol
CHEN_TIME, CHEN_STRESS, CHEN_T, CHEN_N, CHEN_Q, CHEN_T_MIN = 117.4 * 3600.0, 25e6, 1173.15, 2.3, 491.8e3, 1073.15
R_GAS = 8.314
CORNER = "cw"                             # rib-root corner probe: a sharp-corner singularity, reported but not judged


def why_not(cfg) -> str | None:
    """What stops this check for a design, or None."""
    if not cfg.cooling:
        return "the design has no cooling circuit"
    if cfg.structures is None:
        return "the design has no structures block"
    if not cfg.liner.startswith("IN718"):
        return f"the creep, fatigue and melting data of this check are for IN718, and the liner is {cfg.liner}"
    if cfg.cooling[0].coolant != "IPA":
        return f"the start-up solver holds liquid properties for IPA only, and the coolant is {cfg.cooling[0].coolant}"
    if cfg.cooling[0].n_legs != 1:
        return "the start-up solver covers a jacket with a single pass only"
    if cfg.film is not None:
        return "the start-up solver does not cover film cooling"
    return None


def case_config(cfg, case):
    d = cfg.model_dump()
    if CASES[case] is not None:
        d["gas_side"], d["deposit"] = CASES[case]["gas_side"], CASES[case].get("deposit")
    d["transient"] = dict(d["transient"] or {}, soak_time=None)
    d["transient"]["closeout_thickness"] = d["transient"].get("closeout_thickness") or cfg.structures.closeout_thickness
    d["structures"] = None                # the wall screen is not used here, and it has no result above its tables
    return type(cfg).model_validate(d)


def boundary(cfg):
    """Geometry and histories of one fire at the throat and at the hottest station of the steady march."""
    from bsep_sim.engine import analysis as an
    res = an.analyze(cfg)
    run = an.transient(res)
    r, tc = run.result, cfg.transient
    tt, prof, _ = an._profiles(tc, res)
    film, _ = an._gas_film(res, tt, prof)
    st, gas, p_gas = res.regen.arrays(), res.gas, an.gas_static_pressure(res)
    boil, cut = run.summary["bulk_boiling_t_s"], float(tt[np.nonzero(prof["pc"] > 0.5)[0][-1]])
    end = min(boil, float(r.t[-1])) if boil == boil else float(r.t[-1])           # the solver has no boiling model: its last part is replaced by the soak
    if end < cut:
        raise ValueError(f"the coolant boils in the jacket at {end:.2f} s, before cut-off at {cut:.2f} s, and the start-up solver has no boiling model")
    keep = r.t <= end + 1e-9
    t, order, pn = r.t[keep], np.argsort(r.x), np.maximum(run.inputs["pc_n"][keep], 0.0)
    f = np.array([film(v) for v in t])
    Tw = np.linspace(250.0, gas.t0 - 1.0, 40)
    Tk = np.arange(250.0, 2001.0, 25.0)
    k_table = (Tk, np.array([res.liner.conductivity(T) for T in Tk]))
    out = {}
    for name, x in zip(STATIONS, (0.0, float(st["x"][int(np.argmax(st["T_wg"]))]))):
        rad = float(res.contour.radius(x))
        w, h, wall, _, b, _, _ = res.channels.section(x, rad)
        at = lambda a: np.array([np.interp(x, r.x[order], row[order]) for row in a[keep]])                       # noqa: E731, B023
        pc, pg = np.maximum(at(r.p) - an.P_ATM, 0.0), pn * max(float(p_gas(x)) - an.P_ATM, 0.0)
        bc = cy.FireBC(t=t - t[0], fh=f[:, 0], T0=f[:, 1], hc=at(r.h_c), Tb=at(r.T_b), pc=pc, pg=pg, h_ss_T=Tw,
                       h_ss=np.array([gas.q(x, T)[0] / (gas.t0 - T) for T in Tw]), Fx=(pc - pg) * rad)
        out[name] = dict(x=x, r=rad, geom=dict(w=w, b=b, t=wall, h=h, clo=tc.closeout_thickness), bc=bc, k_table=k_table)
    return out, run


def _slice(st, mat):
    return cy.build_cell(*(st["geom"][k] for k in ("w", "b", "t", "h", "clo")), mat, cy.liner_thermal_props(k_table=st["k_table"]))


def station_runs(st, fires=3, tick=lambda: None):
    """The slice for every bracket and hardening law. The heat is solved once."""
    bc, s0 = st["bc"], _slice(st, cy.Material("kin", "hold"))
    heat = cy.heat_cycle(s0, bc)
    tt, TT = heat[0], heat[1]
    hot = np.array([float(T[s0.node_dof(0.0, 0.0)]) for T in TT])
    pg = np.array([cy.mech_pressures(bc, t)[1] for t in tt])
    i_peak, i_steady = int(np.argmax(hot)), int(np.nonzero(pg > 0.9 * pg.max())[0][-1])
    runs, loads = {}, {}
    for br in BRACKETS:
        for hd in HARDENINGS:
            mat = cy.Material(hd, br)
            out = cy.run_fires(_slice(st, mat), bc, fires, heat)
            runs[br, hd] = pd.DataFrame(cy.fire_metrics(out, mat)), out
            tick()
        s = _slice(st, cy.Material("epp", br))
        loads[br] = min(cy.limit_load(s, TT[i], *cy.mech_pressures(bc, tt[i])) for i in (i_steady, i_peak))
    return runs, loads, dict(t=tt, hot=hot, T_steady=hot[i_steady], t_steady=float(tt[i_steady]), T_peak=float(max(T.max() for T in TT)))


def rupture_time(T, stress):
    """A lower bound on the rupture time, s: the longest unbroken test at 900 C, shorter with stress (no credit below 25 MPa) and above
    900 C (extrapolated), with no credit below 900 C."""
    T, stress = np.asarray(T, float), np.maximum(stress, CHEN_STRESS)
    return CHEN_TIME * (CHEN_STRESS / stress) ** CHEN_N * np.exp(np.where(T > CHEN_T, CHEN_Q / R_GAS * (1.0 / T - 1.0 / CHEN_T), 0.0))


def creep(st, info):
    """Life used per fire by the pressure stress alone, and by a hot face that stays at its yield stress (upper bound: it relaxes)."""
    g, (pc, pg, _) = st["geom"], cy.mech_pressures(st["bc"], info["t_steady"])
    dp, t, T = abs(pc - pg), info["t"], info["hot"]
    primary = max(cw.ligament_bending(dp, g["w"], g["t"])[0], dp * st["r"] / (g["t"] + g["h"] * g["b"] / (g["w"] + g["b"]) + g["clo"]))
    sy = np.array([float(cy.Material("kin", "hold").sy(v)) for v in T])            # the stronger bracket: more stress, so conservative
    used = lambda s: float(np.trapezoid((T >= CHEN_T_MIN) / rupture_time(T, s), t))              # noqa: E731
    return used(np.full_like(T, primary)), used(np.maximum(sy, primary))


@lru_cache
def _nasa():
    """NASA TN D-7532 table IV: IN718 bar at 300 K, log total strain range against log cycles."""
    rows = [ln.split(",") for ln in (TABLES / "structures" / "19740008106_IN718_tables_III_IV.csv").read_text(encoding="utf-8").splitlines() if ln.startswith("IV,300,")]
    a = np.log(np.array([[float(r[3]), float(r[2])] for r in rows]))
    return a[np.argsort(a[:, 0])].T


def cycles_nasa(rng):
    x, y = _nasa()
    v = math.log(rng)                    # above the largest range: the line through the two highest levels, each tested twice
    return math.exp(y[-1] + (y[-1] - y[-3]) / (x[-1] - x[-3]) * (v - x[-1]) if v > x[-1] else np.interp(v, x, y))


def cycles_slopes(rng, T, mat):
    """Universal slopes (life.mus_life) with the strength and ductility at T."""
    try:
        return lf.mus_life(rng, float(mat.su(T)), float(mat.E(T)), 100.0 * (1.0 - math.exp(-float(mat.fracture_strain(T)))), N_bounds=(0.01, 1e15))
    except ValueError:
        return 1e15 if rng < 1e-3 else 0.01


def fatigue(row, mat):
    """Cycles to failure at the range of one fire, the lowest of the universal slopes from 300 K to the peak and the NASA curve at 300 K."""
    rng = row.dEps_p_eq + row.dSigma_eq_MPa * 1e6 / float(mat.E(row.Tmax_K))
    return rng, min(cycles_nasa(rng), *(cycles_slopes(rng, T, mat) for T in np.append(np.arange(300.0, row.Tmax_K, 50.0), row.Tmax_K)))


def judge(value, yes, no):
    return "no" if value >= no else "yes" if value < yes else "cannot say"


def evaluate(st, runs, loads, info, fires=3):
    """(verdict rows, per-fire rows) of one station."""
    rows, per = [], []
    primary, hot = (fires * v for v in creep(st, info))
    for br in BRACKETS:
        damage, exhaustion, solved = 0.0, 0.0, True
        for hd in HARDENINGS:
            mat, (df, out) = cy.Material(hd, br), runs[br, hd]
            ok = {f["cycle"]: bool(f["ok"]) for f in out["fires"]}
            solved &= all(ok.get(c, False) for c in range(1, fires + 1))
            used = {}
            for r in df.itertuples():
                rng, n = fatigue(r, mat)
                if r.probe != CORNER:
                    used[r.probe] = used.get(r.probe, 0.0) + 1.0 / n
                    exhaustion = float(np.maximum(exhaustion, r.exhaustion))          # a missing number stays missing
                per.append(dict(bracket=br, hardening=hd, probe=r.probe, fire=int(r.cycle), converged=bool(r.ok), T_peak_K=r.Tmax_K, dEps_p_eq_pct=100 * r.dEps_p_eq,
                                total_range_pct=100 * rng, D_LCF_fire=1.0 / n, D_ratchet_drift_pct=100 * r.drift_eq, exhaustion_cum=r.exhaustion))
            damage = max([damage, *used.values()])
        Tp = info["T_peak"]
        row = dict(bracket=br, T_hot_face_steady_K=info["T_steady"], T_peak_K=Tp, a_load_factor=loads[br], a_verdict="yes" if loads[br] > 1.0 else "no",
                   b_life_pressure=primary, b_life_hot_face=hot, b_verdict="no" if primary >= 1.0 else judge(hot, 0.1, 1.0),
                   c_damage_max=damage, c_verdict=judge(damage, 0.1, 1.0), d_exhaustion=exhaustion, d_verdict=judge(exhaustion, 0.5, 1.0), solved=solved,
                   e_verdict_asbuilt="no" if Tp >= T_INCIPIENT_CAST else "yes" if Tp < T_INCIPIENT_ASBUILT else "cannot say", e_verdict_homog="no" if Tp >= cy.T_SOLIDUS else "yes")
        if not solved:                    # the slice found no equilibrium: its strains are not those of three fires
            row.update({k: "cannot say" for k in ("c_verdict", "d_verdict") if row[k] == "yes"})
        rows.append(row)
    for tag in ("asbuilt", "homog"):
        v = {r[k] for r in rows for k in ("a_verdict", "b_verdict", "c_verdict", "d_verdict", f"e_verdict_{tag}")}
        for r in rows:
            r[f"overall_{tag}"] = "no" if "no" in v else "yes" if v == {"yes"} else "cannot say"
    return rows, per


def run(cfg, case="asis", fires=3, progress=lambda frac, text: None):
    """(verdict rows, per-fire rows, notes) of a design. Takes about 2 minutes."""
    why = why_not(cfg)
    if why:
        raise ValueError(f"NOT CHECKED: {why}")
    progress(0.02, "start-up, burn and stop")
    stations, tr = boundary(case_config(cfg, case))
    rows, per, done = [], [], [0]
    n = len(STATIONS) * len(BRACKETS) * len(HARDENINGS)

    def tick():
        done[0] += 1
        progress(0.2 + 0.8 * done[0] / n, f"plastic strain, {done[0]} of {n} runs done")

    progress(0.2, f"plastic strain, {n} runs")
    for name, st in stations.items():
        a, b = evaluate(st, *station_runs(st, fires, tick), fires)
        head = dict(case=case, station=name, x_mm=st["x"] * 1e3)
        rows += [dict(head, **r) for r in a]
        per += [dict(head, **r) for r in b]
    boil = tr.summary["bulk_boiling_t_s"]
    notes = ["UNVALIDATED. The start and stop follow the " + {"ramp": "ramps of the transient block, an assumed shape", "table": "table of the design",
             "ael": "measured shape of another fire"}[case_config(cfg, case).transient.profile]]
    if boil == boil:
        notes.append(f"The coolant boils from {boil:.2f} s, after cut-off. The solver has no boiling model, so the wall cools as in the soak from there")
    return rows, per, notes
