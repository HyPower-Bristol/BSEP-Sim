# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""QA sweep: many engines through the analysis, with invariant checks and an independent ideal-rocket hand calc.

    ~/.venvs/bsep-sim/bin/python tools/qa_sweep.py [--only SUBSTR] [--workers N] [--phase 1|2|trends|all]

Output (data/qa_sweep/): results.csv (one row per case), cases/<name>.json (summary, flags, check failures, timing),
configs/<name>.yaml (the generated engine config, so any case can be rerun with `bsep run`), findings.json.

Outcome per case: ok | reject (a ValueError / RuntimeError / validation error with a message, the intended behaviour for
an impossible design) | CRASH (any other exception, a traceback is a bug) | BAD (ran, but a check failed: NaN, a
conservation or hand-calc mismatch, an implausible value). Cases with expect == "reject" must reject cleanly.

Hand calc (house rule: every sim has one that lines up). Independent of CEA: from the CEA chamber state alone (T_c, MW, gamma)
    c* = sqrt(R T_c) / Gamma(gamma),   Gamma = sqrt(gamma) (2/(gamma+1))^((gamma+1)/(2(gamma-1)))
    A/A* -> M_e (isentropic), p_e/p_c, Cf_vac = Gamma sqrt(2 gamma/(gamma-1) (1 - (p_e/p_c)^((gamma-1)/gamma))) + eps p_e/p_c
    Cf_amb = Cf_vac - eps p_a/p_c;   Isp = c* Cf / g0;   mdot = p_c pi r_t^2 / c*_delivered;   F = p_c A_t Cf_amb
Expected gap (fixed before comparing): CEA shifting-equilibrium c* and Isp differ from the frozen-gamma formula by up to
2 % (c*) and 6 % (Isp, rising with eps and for low-gamma dissociating products). Bands below are those, not tuned.
Coolant energy: Q_jacket against  mdot_c (h_out - h_in)  and against the hot-wall flux integrated over the wall area.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
import signal
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "qa_sweep"
G0 = 9.80665
RU = 8314.462618
CASE_TIMEOUT = 300

# ---------------------------------------------------------------------------------------------------------------
# case generation
# ---------------------------------------------------------------------------------------------------------------

BASE = dict(
    fuel="IPA", ox="LOX", pc_bar=30.0, thrust=2000.0, of=1.5, eta=0.94, eps=6.0, p_amb=101325.0, l_star=1.0,
    contraction=5.0, cool="auto", layout="single", helix=0.0, split=None, direction="counter", flow_fraction=1.0,
    ra=None, roughness=0.0, gable=0.0, overhang=None, fillet=0.0, corr="dittus_boelter", w_frac=0.19, n_scale=1.0,
    wall=0.8e-3, liner="IN718", film=None, deposit=None, coating=None, radiation=False, gas_rough=None, bartz="bartz_1957",
    structures=True, transient=False, injector="auto", fuel_water=0.0, ox_T=None, scale=1.0, passes=3, manifold=False,
    divergent="parabola", cone_alpha=15.0, theta_conv=30.0, r_cu=1.0, r1=1.5, r2=0.382, theta_n=22.0, theta_e=12.0,
    l_frac=0.85, T_in=None, p_in=None, n_stations=60, frozen=False, thr_is_rt=False, extra={},
)

DEFAULT_OF = {("IPA", "LOX"): 1.5, ("ETHANOL", "LOX"): 1.4, ("METHANE", "LOX"): 3.0, ("RP1", "LOX"): 2.3,
              ("IPA", "N2O"): 4.5, ("ETHANOL", "N2O"): 4.5, ("METHANE", "N2O"): 7.0, ("RP1", "N2O"): 7.5}
T_IN = {"IPA": 293.15, "ETHANOL": 293.15, "RP1": 293.15, "METHANE": 111.7, "LOX": 90.2}
COOL_OF_FUEL = {"IPA": "IPA", "ETHANOL": "ETHANOL", "METHANE": "METHANE", "RP1": "RP1"}


def build_cfg(p, r_t=None):
    """Engine config dict from the parameter dict p. r_t scales the channel geometry (m)."""
    p = {**BASE, **p}
    if p["of"] is None:
        p["of"] = DEFAULT_OF[(p["fuel"], p["ox"])]
    pc = p["pc_bar"] * 1e5
    op = dict(pc=pc, of=p["of"], eta_cstar=p["eta"], p_amb=p["p_amb"], fuel=p["fuel"], oxidizer=p["ox"], frozen=p["frozen"])
    if p["ox"] == "N2O":
        op["ox_T"] = p["ox_T"] or 288.15
    elif p["ox_T"]:
        op["ox_T"] = p["ox_T"]
    if p["fuel_water"]:
        op["fuel_water"] = p["fuel_water"]
    if p["fuel"] == "METHANE":
        op["fuel_T"] = 460.0
    ch = dict(eps=p["eps"], contraction=p["contraction"], l_star=p["l_star"], theta_conv_deg=p["theta_conv"],
              r_cu_over_rt=p["r_cu"], r1_over_rt=p["r1"], r2_over_rt=p["r2"], divergent=p["divergent"])
    if p["divergent"] == "parabola":
        ch.update(theta_n_deg=p["theta_n"], theta_e_deg=p["theta_e"], l_frac=p["l_frac"])
    elif p["divergent"] == "tic":
        ch.update(l_frac=p["l_frac"])
    else:
        ch.update(alpha_deg=p["cone_alpha"])
    if p["thr_is_rt"]:
        ch["r_t"] = p["thr_is_rt"]
    else:
        ch["thrust"] = p["thrust"]
    from bsep_sim.engine.migrate import CONFIG_VERSION
    cfg = dict(schema_version=CONFIG_VERSION, name=p["name"], operating=op, chamber=ch, liner=p["liner"])
    cool = p["cool"]
    if cool == "auto":
        cool = COOL_OF_FUEL[p["fuel"]]
    if cool != "none" and not p["fuel_water"]:
        rt = r_t or 0.01
        w = p["w_frac"] * rt
        t = p["wall"]
        n = int(math.pi * (rt + t) / (2.0 * w) * p["n_scale"])
        n = max(6, (n // 6) * 6)
        k = dict(coolant=cool, n_channels=n, layout=p["layout"], direction=p["direction"], x_from="injector", x_to="exit",
                 width=dict(chamber=w, throat=w, exit=w), height=dict(chamber=1.6 * w, throat=1.0 * w, exit=1.6 * w),
                 wall=dict(chamber=t, throat=t, exit=t), helix_deg=p["helix"], T_in=p["T_in"] or T_IN[cool],
                 flow_fraction=p["flow_fraction"], correlation=p["corr"], n_stations=p["n_stations"])
        if p["layout"] == "multi_pass":
            k["passes"] = p["passes"]
        if p["split"]:
            k["split_outside"] = list(p["split"])
        if p["ra"] is not None:
            k["ra"] = p["ra"]
        if p["roughness"]:
            k["roughness"] = p["roughness"]
        if p["gable"]:
            k["roof_gable_deg"] = p["gable"]
        if p["overhang"]:
            k["roof_overhang_deg"] = p["overhang"]
        if p["fillet"]:
            k["corner_fillet"] = p["fillet"] * w
        if p["p_in"]:
            k["p_in"] = p["p_in"]
        if p["manifold"]:
            a = 6.0 * n * w * w
            k["manifold"] = dict(inlet_area=a, outlet_area=a)
        cfg["cooling"] = [k]
    fu = p["fuel"]
    cfg["feed"] = dict(p_fuel_delivery=pc * 3.0 + 10e5, p_ox_delivery=pc * 3.0 + 10e5 if p["ox"] == "LOX" else 60e5,
                       dp_inj_over_pc_fuel=0.2, dp_inj_over_pc_ox=0.2)
    if p["structures"]:
        cfg["structures"] = dict(closeout_thickness=1e-3)
    inj = p["injector"]
    if inj == "auto":
        inj = "swirl" if (p["ox"] == "LOX" and fu in ("IPA", "ETHANOL") and not p["fuel_water"]) else "orifice"
    if inj == "swirl":
        cfg["injector"] = dict(n_elements=3, t_post=0.5e-3)
    elif inj == "orifice":
        cfg["orifice_injector"] = dict(n_holes_ox=24, n_holes_fuel=24, cd_ox=0.66, cd_fuel=0.7)
    if p["transient"]:
        cfg["transient"] = dict(profile="ramp", burn=3.0, n_stations=25)
    if p["film"]:
        cfg["film"] = p["film"]
    if p["deposit"]:
        cfg["deposit"] = dict(thickness=p["deposit"], conductivity=0.62)
    if p["coating"]:
        cfg["coating"] = p["coating"]
    gs = {}
    if p["scale"] != 1.0:
        gs["scale"] = p["scale"]
    if p["radiation"]:
        gs["radiation"] = True
    if p["gas_rough"]:
        gs["roughness"] = p["gas_rough"]
    if gs:
        cfg["gas_side"] = gs
    if p["bartz"] != "bartz_1957":
        cfg["gas_side_constant"] = p["bartz"]
    for k_, v_ in p["extra"].items():
        cfg[k_] = v_
    return cfg


def _deep_set(d, path, val):
    cur = d
    for k in path[:-1]:
        cur = cur[k]
    cur[path[-1]] = val


def cases():
    """[(name, params, expect, category, mutate)]; mutate edits the built config dict (bad inputs)."""
    C = []

    def add(name, cat, expect="ok", mutate=None, **kw):
        kw["name"] = name
        C.append(dict(name=name, params=kw, expect=expect, cat=cat, mutate=mutate))

    # --- propellant pairs at 2 kN / 30 bar, own default O/F
    for fu in ("IPA", "ETHANOL", "METHANE", "RP1"):
        for ox in ("LOX", "N2O"):
            add(f"pair_{ox}_{fu}", "pairs", fuel=fu, ox=ox, of=None, eta=0.92, pc_bar=30.0 if ox == "LOX" else 25.0,
                cool="auto" if ox == "LOX" or fu in ("IPA", "ETHANOL", "RP1", "METHANE") else "none")
    add("pair_LOX_IPA_loxcooled", "pairs", cool="LOX", T_in=95.0, of=1.5)
    add("pair_LOX_IPA_water10", "pairs", fuel_water=0.1, cool="none")
    add("pair_LOX_ETHANOL_water25", "pairs", fuel="ETHANOL", fuel_water=0.25, of=1.2, cool="none")
    add("pair_LOX_IPA_frozen", "pairs", frozen=True)
    add("pair_LOX_IPA_eta1.0", "pairs", eta=1.0)
    add("pair_LOX_IPA_eta0.6", "pairs", eta=0.6)
    # --- Pc sweep
    for pc in (10, 20, 40, 60, 80, 100):
        add(f"pc_LOXIPA_{pc}bar", "pc", pc_bar=pc, of=1.5)
    for pc in (10, 50, 100):
        add(f"pc_LOXCH4_{pc}bar", "pc", fuel="METHANE", of=3.0, pc_bar=pc, eta=0.92)
        add(f"pc_LOXRP1_{pc}bar", "pc", fuel="RP1", of=2.3, pc_bar=pc, eta=0.92)
    for pc in (10, 20, 35):
        add(f"pc_N2OIPA_{pc}bar", "pc", ox="N2O", of=4.5, pc_bar=pc, eta=0.9)
    add("pc_N2OIPA_45bar_above_psat", "pc", ox="N2O", of=4.5, pc_bar=45, eta=0.9)
    # --- thrust sweep (Pc 30 bar)
    for th in (200, 500, 1000, 5000, 10000, 20000):
        add(f"thrust_{th}N", "thrust", thrust=float(th))
    add("thrust_200N_100bar", "thrust", thrust=200.0, pc_bar=100.0)
    add("thrust_20kN_10bar", "thrust", thrust=20000.0, pc_bar=10.0)
    add("thrust_20kN_100bar", "thrust", thrust=20000.0, pc_bar=100.0)
    # --- O/F sweep, each pair
    for of in (0.7, 1.0, 1.2, 2.0, 2.5, 3.5):
        add(f"of_LOXIPA_{of}", "of", of=of)
    for of in (1.5, 2.0, 2.8, 3.5, 4.5):
        add(f"of_LOXCH4_{of}", "of", fuel="METHANE", of=of, eta=0.92)
    for of in (1.2, 1.8, 2.8, 3.5):
        add(f"of_LOXRP1_{of}", "of", fuel="RP1", of=of, eta=0.92)
    for of in (2.0, 3.0, 6.0, 8.0):
        add(f"of_N2OIPA_{of}", "of", ox="N2O", of=of, pc_bar=25, eta=0.9)
    for of in (0.8, 2.0):
        add(f"of_LOXETH_{of}", "of", fuel="ETHANOL", of=of, eta=0.92)
    # --- expansion ratio, SL and altitude
    for eps in (2, 4, 10, 20, 40):
        add(f"eps_{eps}_sl", "eps", eps=float(eps), theta_e=8.0 if eps > 10 else 12.0)
    for pa, tag in ((1e4, "10kPa"), (1e3, "1kPa"), (10.0, "10Pa"), (1e-3, "vac")):
        add(f"eps_40_alt_{tag}", "eps", eps=40.0, p_amb=pa, theta_e=6.0)
        add(f"eps_6_alt_{tag}", "eps", eps=6.0, p_amb=pa)
    add("eps_2_alt_vac", "eps", eps=2.0, p_amb=1e-3)
    # --- L*, contraction ratio, contour variants
    for ls in (0.2, 0.6, 2.0, 3.0):
        add(f"lstar_{ls}", "geometry", l_star=ls)
    for cr in (1.5, 3.0, 8.0, 15.0):
        add(f"contraction_{cr}", "geometry", contraction=cr)
    # --- truncated ideal contour (chamber.divergent = tic): propellants x eps x l_frac; documented MOC limits are clean rejects
    for (fu, ox, of_) in (("IPA", "LOX", 1.5), ("ETHANOL", "LOX", 1.5), ("METHANE", "LOX", 3.0), ("RP1", "LOX", 2.3), ("IPA", "N2O", 6.0)):
        for eps in (2.0, 3.0, 5.0, 8.0, 12.0, 20.0, 30.0, 40.0):
            for lf in (0.7, 0.85, 1.0, 1.2):
                add(f"tic_{ox}_{fu}_eps{eps:g}_lf{lf:g}", "tic", fuel=fu, ox=ox, of=of_, eps=eps, l_frac=lf, divergent="tic", cool="none",
                    pc_bar=30.0 if ox == "LOX" else 25.0, eta=0.92)
    for eps in (1.2, 1.4, 1.6, 1.8):
        add(f"tic_lowM_eps{eps:g}", "tic", divergent="tic", eps=eps, l_frac=1.0, cool="none")
    for eps in (8.0, 20.0, 40.0):
        for lf in (0.2, 0.3, 0.4, 0.5):
            add(f"tic_short_eps{eps:g}_lf{lf:g}", "tic", divergent="tic", eps=eps, l_frac=lf, cool="none")
    for g_ in (1.05, 1.1, 1.3, 1.6):
        add(f"tic_moc_gamma_{g_}", "tic", divergent="tic", eps=8.0, l_frac=1.0, cool="none",
            mutate=lambda c, g_=g_: c["chamber"].update(moc_gamma=g_))
    add("tic_moc_gamma_override", "tic", divergent="tic", eps=8.0, l_frac=1.0, cool="none",
        mutate=lambda c: c["chamber"].update(moc_gamma=1.25))
    add("cone_15deg", "geometry", divergent="cone", cone_alpha=15.0)
    add("cone_30deg_eps20", "geometry", divergent="cone", cone_alpha=30.0, eps=20.0)
    add("thr_as_rt_8mm", "geometry", thr_is_rt=0.008, thrust=None)
    add("theta_conv_45", "geometry", theta_conv=45.0)
    add("theta_conv_15", "geometry", theta_conv=15.0)
    add("r2_zero_sharp_throat", "geometry", r2=0.0, r1=0.0, r_cu=0.0)
    # --- cooling modes
    add("cool_none", "cooling", cool="none")
    add("cool_ch_halved", "cooling", n_scale=0.5)
    add("cool_ch_wide", "cooling", w_frac=0.4)
    add("cool_ch_narrow", "cooling", w_frac=0.08, n_scale=1.0)
    add("cool_helix30", "cooling", helix=30.0)
    add("cool_helix65", "cooling", helix=65.0)
    add("cool_split", "cooling", split=(-2.9, 7.5), n_scale=0.5)
    add("cool_codirect", "cooling", direction="co")
    add("cool_upandback", "cooling", layout="up_and_back")
    add("cool_multipass3", "cooling", layout="multi_pass", passes=3, n_scale=1.0)
    add("cool_multipass4_helix", "cooling", layout="multi_pass", passes=4, helix=20.0)
    add("cool_flowfrac0.5", "cooling", flow_fraction=0.5)
    add("cool_flowfrac0.2", "cooling", flow_fraction=0.2)
    add("cool_ra13um", "cooling", ra=13.5e-6)
    add("cool_sandgrain50um", "cooling", roughness=50e-6)
    add("cool_gable30", "cooling", gable=30.0)
    add("cool_overhang45", "cooling", overhang=45.0, helix=65.0)
    add("cool_fillet", "cooling", fillet=0.15)
    add("cool_manifold", "cooling", manifold=True)
    add("cool_p_in_fixed", "cooling", p_in=120e5)
    add("cool_spencer_rousar_lox", "cooling", cool="LOX", T_in=95.0, corr="spencer_rousar")
    add("cool_film10", "cooling", film=dict(fraction=0.1, state="gas", slot_height=2e-4, u_c=30.0))
    add("cool_film10_liquid", "cooling", film=dict(fraction=0.1, state="liquid"))
    add("cool_deposit30um", "cooling", deposit=30e-6)
    add("cool_tbc", "cooling", coating=dict(thickness=2e-4, conductivity=0.8, bond_thickness=5e-5, bond_conductivity=5.0,
                                          bond_T_limit=1250.0))
    add("cool_radiation", "cooling", radiation=True)
    add("cool_gas_rough_ks25", "cooling", gas_rough=dict(ks=25e-6))
    add("cool_gas_rough_finished", "cooling", gas_rough=dict(ks=50e-6, finished_from="throat", finished_to=0.02))
    add("cool_bartz1965", "cooling", bartz="bartz_1965")
    add("cool_scale0.4", "cooling", scale=0.4)
    add("cool_scale2", "cooling", scale=2.0)
    add("cool_screens", "cooling", extra=dict(screens=dict(axial_conduction=True, ipa_decomposition=True)))
    add("cool_channel_fault", "cooling", extra=dict(channel_fault=dict(flow_loss=[0.3, 0.6])))
    add("cool_wall_0.3mm", "cooling", wall=0.3e-3)
    add("cool_wall_2mm", "cooling", wall=2e-3)
    add("cool_CH4_help", "cooling", fuel="METHANE", of=3.0, eta=0.92, helix=30.0, layout="up_and_back")
    add("cool_RP1_multipass", "cooling", fuel="RP1", of=2.3, eta=0.92, layout="multi_pass", passes=2)
    add("cool_ETH_100bar", "cooling", fuel="ETHANOL", of=1.4, pc_bar=100.0)
    add("cool_water_external", "cooling", cool="WATER", T_in=293.15)   # rebuilt with mdot and p_in in run_case
    # --- liners
    from bsep_sim.materials.liner import LINERS
    for ln in LINERS:
        add(f"liner_{ln}", "liner", liner=ln)
    add("liner_CuCrZr_hotter_pc60", "liner", liner="CuCrZr_wrought_SAA", pc_bar=60.0)
    # --- structures / transient / extras
    add("struct_printed_hip", "structures", extra=dict(structures=dict(closeout_thickness=1e-3, printed="lpbf_HIP_HT_Sufiiarov2022",
                                                                       meop_g=60e5, n_fires=3, burn_time=5.0)))
    add("struct_haynes_tables", "structures", extra=dict(structures=dict(closeout_thickness=1e-3, tensile_condition="wrought_Haynes_plate",
                                                                         modulus_condition="wrought_SM_T4",
                                                                         expansion_condition="wrought_Haynes",
                                                                         skip_life_without_ra=True, meop_g=40e5)))
    add("transient_ramp", "transient", transient=True)
    add("transient_ramp_methane", "transient", transient=True, fuel="METHANE", of=3.0, eta=0.92)
    # --- existing configs end to end are added at run time (kind "existing")
    # --- bad inputs
    def bad(name, mut, why):
        C.append(dict(name=f"bad_{name}", params=dict(name=f"bad_{name}"), expect="reject", cat="bad", mutate=mut, why=why))

    bad("pc_zero", lambda c: _deep_set(c, ["operating", "pc"], 0.0), "pc = 0")
    bad("pc_negative", lambda c: _deep_set(c, ["operating", "pc"], -1e6), "pc < 0")
    bad("pc_inf", lambda c: _deep_set(c, ["operating", "pc"], float("inf")), "pc = inf")
    bad("pc_nan", lambda c: _deep_set(c, ["operating", "pc"], float("nan")), "pc = nan")
    bad("pc_1kPa", lambda c: _deep_set(c, ["operating", "pc"], 1e3), "pc below ambient")
    bad("pc_5000bar", lambda c: _deep_set(c, ["operating", "pc"], 5e8), "pc absurd")
    bad("of_zero", lambda c: _deep_set(c, ["operating", "of"], 0.0), "O/F = 0")
    bad("of_negative", lambda c: _deep_set(c, ["operating", "of"], -1.0), "O/F < 0")
    bad("of_1e6", lambda c: _deep_set(c, ["operating", "of"], 1e6), "impossible O/F (ox only)")
    bad("of_1e-6", lambda c: _deep_set(c, ["operating", "of"], 1e-6), "impossible O/F (fuel only)")
    bad("of_inf", lambda c: _deep_set(c, ["operating", "of"], float("inf")), "O/F = inf")
    bad("eta_zero", lambda c: _deep_set(c, ["operating", "eta_cstar"], 0.0), "eta = 0")
    bad("eta_1.5", lambda c: _deep_set(c, ["operating", "eta_cstar"], 1.5), "eta > 1")
    bad("pamb_zero", lambda c: _deep_set(c, ["operating", "p_amb"], 0.0), "p_amb = 0")
    bad("thrust_zero", lambda c: _deep_set(c, ["chamber", "thrust"], 0.0), "thrust = 0")
    bad("thrust_negative", lambda c: _deep_set(c, ["chamber", "thrust"], -5.0), "thrust < 0")
    bad("thrust_inf", lambda c: _deep_set(c, ["chamber", "thrust"], float("inf")), "thrust = inf")
    bad("thrust_1e-6", lambda c: _deep_set(c, ["chamber", "thrust"], 1e-6), "thrust 1 uN")
    bad("thrust_1e9", lambda c: _deep_set(c, ["chamber", "thrust"], 1e9), "thrust 1 GN")
    bad("thrust_and_rt", lambda c: _deep_set(c, ["chamber", "r_t"], 0.01), "both thrust and r_t")
    bad("thrust_nor_rt", lambda c: c["chamber"].pop("thrust"), "neither thrust nor r_t")
    bad("eps_1", lambda c: _deep_set(c, ["chamber", "eps"], 1.0), "eps = 1")
    bad("eps_0.5", lambda c: _deep_set(c, ["chamber", "eps"], 0.5), "eps < 1")
    bad("eps_1000", lambda c: _deep_set(c, ["chamber", "eps"], 1000.0), "eps absurd")
    bad("contraction_1", lambda c: _deep_set(c, ["chamber", "contraction"], 1.0), "contraction = 1")
    bad("lstar_zero", lambda c: _deep_set(c, ["chamber", "l_star"], 0.0), "L* = 0")
    bad("lstar_tiny", lambda c: _deep_set(c, ["chamber", "l_star"], 1e-4), "L* 0.1 mm: shorter than the convergent")
    bad("theta_conv_0", lambda c: _deep_set(c, ["chamber", "theta_conv_deg"], 0.0), "theta_conv = 0")
    bad("theta_conv_89", lambda c: _deep_set(c, ["chamber", "theta_conv_deg"], 89.0), "theta_conv 89")
    bad("theta_n_gt_90", lambda c: _deep_set(c, ["chamber", "theta_n_deg"], 120.0), "bell inflection angle 120")
    bad("theta_e_gt_theta_n", lambda c: (_deep_set(c, ["chamber", "theta_e_deg"], 40.0)), "exit angle above inflection angle")
    bad("tic_r2_zero", lambda c: c["chamber"].update(divergent="tic", r2_over_rt=0.0), "tic with r2_over_rt = 0")
    bad("tic_no_l_frac", lambda c: (c["chamber"].update(divergent="tic"), c["chamber"].pop("l_frac")), "tic without l_frac")
    bad("tic_gamma_1p8", lambda c: c["chamber"].update(divergent="tic", moc_gamma=1.8), "moc_gamma 1.8")
    bad("tic_gamma_1p0", lambda c: c["chamber"].update(divergent="tic", moc_gamma=1.0), "moc_gamma 1.0")
    bad("tic_l_frac_zero", lambda c: c["chamber"].update(divergent="tic", l_frac=0.0), "tic l_frac 0")
    bad("tic_eps_1p3_theta_given", lambda c: c["chamber"].update(divergent="tic", eps=1.3), "tic eps 1.3 (needs eps > 1.5)")
    bad("l_frac_big", lambda c: _deep_set(c, ["chamber", "l_frac"], 5.0), "l_frac 5")
    bad("unknown_key", lambda c: _deep_set(c, ["operating", "pcc"], 3e6), "misspelt key")
    bad("string_for_number", lambda c: _deep_set(c, ["operating", "pc"], "thirty bar"), "string for a number")
    bad("channel_wider_than_circumference", lambda c: (_deep_set(c, ["cooling", 0, "width", "chamber"], 0.5),
                                                       _deep_set(c, ["cooling", 0, "width", "throat"], 0.5),
                                                       _deep_set(c, ["cooling", 0, "width", "exit"], 0.5)), "width 0.5 m")
    bad("channel_width_exceeds_pitch", lambda c: [_deep_set(c, ["cooling", 0, "width", k], 0.02) for k in ("chamber", "throat", "exit")],
        "width 20 mm on a 2 kN engine, wider than the pitch at the throat")
    bad("channel_width_zero", lambda c: _deep_set(c, ["cooling", 0, "width", "throat"], 0.0), "width 0")
    bad("channel_height_negative", lambda c: _deep_set(c, ["cooling", 0, "height", "throat"], -1e-3), "height < 0")
    bad("wall_zero", lambda c: [_deep_set(c, ["cooling", 0, "wall", k], 0.0) for k in ("chamber", "throat", "exit")], "wall = 0")
    bad("wall_negative", lambda c: [_deep_set(c, ["cooling", 0, "wall", k], -1e-3) for k in ("chamber", "throat", "exit")], "wall < 0")
    bad("wall_1um", lambda c: [_deep_set(c, ["cooling", 0, "wall", k], 1e-6) for k in ("chamber", "throat", "exit")],
        "liner 1 um: thinner than any printable minimum")
    bad("wall_thicker_than_radius", lambda c: [_deep_set(c, ["cooling", 0, "wall", k], 0.5) for k in ("chamber", "throat", "exit")],
        "liner 0.5 m thick")
    bad("channels_zero", lambda c: _deep_set(c, ["cooling", 0, "n_channels"], 0), "n_channels = 0")
    bad("channels_1", lambda c: _deep_set(c, ["cooling", 0, "n_channels"], 1), "n_channels = 1")
    bad("channels_100000", lambda c: _deep_set(c, ["cooling", 0, "n_channels"], 100000), "100000 channels (width exceeds pitch)")
    bad("helix_85", lambda c: _deep_set(c, ["cooling", 0, "helix_deg"], 85.0), "helix 85 deg")
    bad("helix_negative", lambda c: _deep_set(c, ["cooling", 0, "helix_deg"], -10.0), "helix < 0")
    bad("split_bad_order", lambda c: _deep_set(c, ["cooling", 0, "split_outside"], [5.0, -5.0]), "split x1 > x2")
    bad("x_from_after_x_to", lambda c: (_deep_set(c, ["cooling", 0, "x_from"], "exit"), _deep_set(c, ["cooling", 0, "x_to"], "injector")),
        "span reversed")
    bad("x_from_equals_x_to", lambda c: (_deep_set(c, ["cooling", 0, "x_from"], "throat"), _deep_set(c, ["cooling", 0, "x_to"], "throat")),
        "zero-length span")
    bad("T_in_zero", lambda c: _deep_set(c, ["cooling", 0, "T_in"], 0.0), "T_in = 0")
    bad("T_in_100K_IPA", lambda c: _deep_set(c, ["cooling", 0, "T_in"], 100.0), "IPA below its freezing point")
    bad("T_in_900K_IPA", lambda c: _deep_set(c, ["cooling", 0, "T_in"], 900.0), "IPA at 900 K (above EOS range)")
    bad("p_in_negative", lambda c: _deep_set(c, ["cooling", 0, "p_in"], -1e5), "p_in < 0")
    bad("p_in_1bar_IPA", lambda c: _deep_set(c, ["cooling", 0, "p_in"], 1e5), "p_in 1 bar: boils / cannot pass flow")
    bad("flow_fraction_2", lambda c: _deep_set(c, ["cooling", 0, "flow_fraction"], 2.0), "flow fraction > 1")
    bad("flow_fraction_0", lambda c: _deep_set(c, ["cooling", 0, "flow_fraction"], 0.0), "flow fraction 0")
    bad("flow_fraction_1e-4", lambda c: _deep_set(c, ["cooling", 0, "flow_fraction"], 1e-4), "flow fraction 0.01 %: boils out")
    bad("n_stations_5", lambda c: _deep_set(c, ["cooling", 0, "n_stations"], 5), "n_stations 5")
    bad("up_and_back_odd", lambda c: (_deep_set(c, ["cooling", 0, "layout"], "up_and_back"), _deep_set(c, ["cooling", 0, "n_channels"], 15)),
        "odd channel count on two legs")
    bad("water_no_mdot", lambda c: _deep_set(c, ["cooling", 0, "coolant"], "WATER"), "water coolant without mdot")
    bad("ethanol_coolant_ipa_fuel", lambda c: _deep_set(c, ["cooling", 0, "coolant"], "ETHANOL"), "coolant not the fuel")
    bad("methane_coolant_ipa_fuel", lambda c: _deep_set(c, ["cooling", 0, "coolant"], "METHANE"), "coolant not the fuel")
    bad("spencer_rousar_ipa", lambda c: _deep_set(c, ["cooling", 0, "correlation"], "spencer_rousar"), "oxygen correlation on IPA")
    bad("n2o_without_ox_T", lambda c: (_deep_set(c, ["operating", "oxidizer"], "N2O"), c["cooling"][0].update(T_in=293.15)), "N2O without ox_T")
    bad("n2o_above_critical", lambda c: (_deep_set(c, ["operating", "oxidizer"], "N2O"), _deep_set(c, ["operating", "ox_T"], 320.0)), "N2O above critical")
    bad("fuel_water_0.6", lambda c: _deep_set(c, ["operating", "fuel_water"], 0.6), "60 % water")
    bad("fuel_water_with_cooling", lambda c: _deep_set(c, ["operating", "fuel_water"], 0.1), "water blend with cooling")
    bad("unknown_liner", lambda c: _deep_set(c, ["liner"], "Unobtainium"), "unknown liner")
    bad("film_gas_no_slot", lambda c: c.__setitem__("film", dict(fraction=0.1, state="gas")), "gas film without slot")
    bad("film_fraction_0.9", lambda c: c.__setitem__("film", dict(fraction=0.9, state="liquid")), "film fraction 0.9")
    bad("contour_xr_garbage", lambda c: _deep_set(c, ["chamber", "contour_xr"], [[0, 1]] * 10), "garbage imported contour")
    bad("both_injectors", lambda c: c.__setitem__("orifice_injector", dict(n_holes_ox=4, n_holes_fuel=4, cd_ox=0.6, cd_fuel=0.6)), "both injectors")
    bad("injector_zero_elements", lambda c: _deep_set(c, ["injector", "n_elements"], 0), "0 injector elements")
    bad("injector_1000_elements", lambda c: _deep_set(c, ["injector", "n_elements"], 1000), "1000 elements: do not fit")
    bad("feed_delivery_below_pc", lambda c: _deep_set(c, ["feed", "p_fuel_delivery"], 1e5), "delivery pressure below Pc")
    bad("structures_closeout_zero", lambda c: _deep_set(c, ["structures", "closeout_thickness"], 0.0), "closeout 0")
    bad("transient_burn_zero", lambda c: c.__setitem__("transient", dict(profile="ramp", burn=0.0)), "burn = 0")
    bad("transient_ael_missing_file", lambda c: c.__setitem__("transient", dict(profile="ael", ael_file="nope.h5")), "missing AEL file")
    bad("schema_version_future", lambda c: c.__setitem__("schema_version", 99), "future schema version")
    bad("coating_bond_no_k", lambda c: c.__setitem__("coating", dict(thickness=1e-4, conductivity=1.0, bond_thickness=5e-5)), "bond without k")
    bad("gas_rough_two_inputs", lambda c: c.__setitem__("gas_side", dict(roughness=dict(ks=1e-5, ra=1e-5))), "two roughness inputs")
    bad("gas_scale_negative", lambda c: c.__setitem__("gas_side", dict(scale=-1.0)), "gas scale < 0")
    bad("gas_ratio_table_missing", lambda c: c.__setitem__("gas_side", dict(ratio_table="data/nope.csv")), "missing ratio table")
    bad("cooling_empty_list", lambda c: c.__setitem__("cooling", []), "empty cooling list")
    return C


# ---------------------------------------------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------------------------------------------

def _gamma_fn(g):
    return math.sqrt(g) * (2.0 / (g + 1.0)) ** ((g + 1.0) / (2.0 * (g - 1.0)))


def _pe_over_pc(eps, g):
    """Supersonic root of A/A* = eps for gamma g by bisection on Mach; returns p_e/p_c."""
    def ar(M):
        return (1.0 / M) * ((2.0 / (g + 1.0)) * (1.0 + 0.5 * (g - 1.0) * M * M)) ** ((g + 1.0) / (2.0 * (g - 1.0)))
    lo, hi = 1.0, 60.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if ar(mid) < eps:
            lo = mid
        else:
            hi = mid
    M = 0.5 * (lo + hi)
    return (1.0 + 0.5 * (g - 1.0) * M * M) ** (-g / (g - 1.0))


def hand_ideal(perf, eps, p_amb, pc):
    g, T, R = perf.gamma_chamber, perf.tc, RU / perf.mw_chamber
    G = _gamma_fn(g)
    cstar = math.sqrt(R * T) / G
    pr = _pe_over_pc(eps, g)
    cf_vac = G * math.sqrt(2.0 * g / (g - 1.0) * (1.0 - pr ** ((g - 1.0) / g))) + eps * pr
    return dict(cstar=cstar, cf_vac=cf_vac, isp_vac=cstar * cf_vac / G0, cf_amb=cf_vac - eps * p_amb / pc, pe_pc=pr)


def scan_finite(obj, path, bad, depth=0):
    if depth > 4:
        return
    if isinstance(obj, (float, np.floating)):
        if not math.isfinite(obj):
            bad.append(f"{path} = {obj}")
    elif isinstance(obj, np.ndarray):
        if obj.dtype.kind == "f" and not np.all(np.isfinite(obj)):
            bad.append(f"{path} has {int((~np.isfinite(obj)).sum())} non-finite of {obj.size}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            scan_finite(v, f"{path}.{k}", bad, depth + 1)
    elif isinstance(obj, (list, tuple)) and len(obj) < 5000:
        for i, v in enumerate(obj):
            scan_finite(v, f"{path}[{i}]", bad, depth + 1)


def run_checks(res, fails, notes):
    """Invariant checks on an EngineResult. Appends to fails (bugs) and notes (observations)."""
    from bsep_sim.engine import analysis as an
    cfg, o, ch = res.config, res.config.operating, res.config.chamber
    sm, perf = res.summary, res.perf
    # 1. finite
    bad = []
    no_life = cfg.structures is not None and (cfg.structures.skip_life_without_ra or not str(cfg.liner).startswith("IN718"))
    fault_nan = any("no steady march" in f for f in res.flags)   # screens.fault_summary: NaN stands for a flagged failed march
    scan_finite({k: v for k, v in sm.items() if not (k in ("min_life", "x_min_life") and no_life) and not (fault_nan and k.startswith("fault_"))},
                "summary", bad)
    if no_life and "min_life" in sm and not math.isfinite(sm["min_life"]) and not any("life" in f.lower() for f in res.flags):
        fails.append("min_life is NaN with no flag saying the life was not assessed")
    for f in ("cstar", "isp_sl", "cf_amb", "mdot", "thrust"):
        scan_finite(getattr(res, f), f, bad)
    scan_finite(perf.__dict__, "perf", bad)
    scan_finite(res.contour.r, "contour.r", bad)
    for b in bad:
        fails.append(f"non-finite: {b}")
    # 2. ideal-rocket hand calc
    h = hand_ideal(perf, ch.eps, o.p_amb, o.pc)
    r_cs = h["cstar"] / perf.cstar
    if not 0.98 <= r_cs <= 1.02:
        fails.append(f"hand c* / CEA c* = {r_cs:.4f} outside 0.98..1.02 (gamma {perf.gamma_chamber:.3f}, MW {perf.mw_chamber:.2f}, Tc {perf.tc:.0f})")
    r_isp = h["isp_vac"] / perf.isp_vac
    if not 0.94 <= r_isp <= 1.06:
        fails.append(f"hand Isp_vac / CEA Isp_vac = {r_isp:.4f} outside 0.94..1.06")
    notes["hand_cstar_ratio"] = r_cs
    notes["hand_ispvac_ratio"] = r_isp
    if perf.cf_amb is not None and perf.amb_mode and "OverExpanded" not in perf.amb_mode and "Separat" not in perf.amb_mode:
        r_cf = h["cf_amb"] / perf.cf_amb
        notes["hand_cfamb_ratio"] = r_cf
        if not 0.94 <= r_cf <= 1.06:
            fails.append(f"hand Cf_amb / CEA Cf_amb = {r_cf:.4f} outside 0.94..1.06 (mode {perf.amb_mode})")
    # 3. mass flow, thrust, throat sizing
    at = math.pi * res.contour.r_t ** 2
    md_hand = o.pc * at / (o.eta_cstar * perf.cstar) if res.config.film is None else res.mdot
    if abs(md_hand / res.mdot - 1) > 1e-6:
        fails.append(f"mdot = Pc At / c*: hand {md_hand:.6g} vs sim {res.mdot:.6g}")
    if abs(res.thrust / (o.pc * at * res.cf_amb) - 1) > 1e-6:
        fails.append(f"F = Pc At Cf: hand {o.pc * at * res.cf_amb:.6g} vs sim {res.thrust:.6g}")
    if ch.thrust is not None and abs(res.thrust / ch.thrust - 1) > 1e-6:
        fails.append(f"thrust {res.thrust:.6g} != requested {ch.thrust:g}")
    if abs(res.mdot_ox / res.mdot_fuel - o.of) > 1e-9 * o.of:
        fails.append(f"mdot_ox / mdot_fuel = {res.mdot_ox / res.mdot_fuel:.6g} != O/F {o.of}")
    isp_h = o.eta_cstar * h["cstar"] * (h["cf_amb"]) / G0
    notes["hand_isp_sl"] = isp_h
    if res.isp_sl <= 0 or res.isp_sl > 600:
        fails.append(f"Isp_sl {res.isp_sl:.1f} s implausible")
    # 4. contour
    con = res.contour
    if abs((con.r[-1] / con.r_t) ** 2 / ch.eps - 1) > 5e-3:
        fails.append(f"exit area ratio from contour {(con.r[-1] / con.r_t) ** 2:.4f} != eps {ch.eps}")
    if abs(con.l_star() / ch.l_star - 1) > 0.02:
        fails.append(f"L* from contour {con.l_star():.4f} m != input {ch.l_star} m")
    if abs(con.r[0] / con.r_t - math.sqrt(ch.contraction)) > 0.01 * math.sqrt(ch.contraction):
        fails.append(f"chamber/throat radius ratio {con.r[0] / con.r_t:.4f} != sqrt(contraction) {math.sqrt(ch.contraction):.4f}")
    if not np.all(np.diff(con.x) > 0):
        fails.append("contour x not strictly increasing")
    if np.any(con.r <= 0):
        fails.append("contour radius <= 0")
    # 5. units
    if abs(sm["r_t_mm"] - con.r_t * 1e3) > 1e-9 or abs(sm["d_t_mm"] - 2e3 * con.r_t) > 1e-9:
        fails.append("r_t_mm / d_t_mm inconsistent with contour.r_t")
    if getattr(res, "circuits", None):
        st = an.stations(res)
        for k in ("T_wg", "T_wc", "T_b"):
            if np.any(st[k] < 0) or np.any(st[k] < 10) :
                fails.append(f"{k} below 10 K: min {st[k].min():.1f}")
            if np.any(st[k] > 6000):
                fails.append(f"{k} above 6000 K: max {st[k].max():.1f}")
        if np.any(st["p"] <= 0):
            fails.append(f"negative/zero coolant pressure: min {st['p'].min():.3g} Pa")
        if np.any(st["q"] < 0):
            fails.append(f"negative hot-wall heat flux (min {st['q'].min():.3g} W/m2)")
        if np.any(st["velocity"] <= 0):
            fails.append("coolant velocity <= 0")
        bad = []
        scan_finite({k: v for k, v in st.items()}, "stations", bad)
        fails += [f"non-finite: {b}" for b in bad]
        t0 = sm.get("T0_gas", perf.tc)
        if sm["T_wg_max"] > t0 * 1.001:
            fails.append(f"T_wg_max {sm['T_wg_max']:.0f} K above the gas total temperature {t0:.0f} K")
        if np.any(st["T_wg"] + 1e-6 < st["T_wc"]):
            fails.append("hot-face T_wg below cold-face T_wc at some station (heat flowing outward)")
        if np.any(st["T_wc"] + 1e-6 < st["T_b"]) and not any("driving temperature at or below the coolant" in f for f in res.flags):
            fails.append("wall cold face colder than the coolant bulk at some station")
        if sm["q_max"] > 5e8:
            fails.append(f"q_max {sm['q_max']:.3g} W/m2 implausible (> 500 MW/m2)")
        for i, c in enumerate(res.circuits):
            for j, leg in enumerate(c["legs"]):
                a = leg.arrays()
                tb, p = a["T_b"], a["p"]
                dv = np.diff(a["velocity"])
                rise = (np.diff(p) > 1e-6 * p[0]) & (dv >= -1e-9)
                if np.any(rise):   # a pressure rise is physical only where the flow decelerates (channel widens): Bernoulli recovery
                    fails.append(f"circuit {i} leg {j}: coolant pressure rises while the coolant speeds up (max step +{np.diff(p)[rise].max():.3g} Pa)")
                saturated = any("saturated" in f or "two-phase" in f for f in res.flags)   # past saturation the IPA bulk T is not monotone: flagged by the model
                if np.any(np.diff(tb) < -1e-6) and not saturated:
                    fails.append(f"circuit {i} leg {j}: bulk T falls along the flow while heated (min step {np.diff(tb).min():.3g} K)")
            if c["p_in"] < c["p_out"]:
                fails.append(f"circuit {i}: p_out {c['p_out']:.3g} above p_in {c['p_in']:.3g}")
            # coolant energy: enthalpy rise vs Q, and Q vs integrated hot-wall flux
            try:
                for j, leg in enumerate(c["legs"]):
                    mdot_leg_total = c["mdot"]
                    dh = (leg.H_out - leg.H_in) * mdot_leg_total
                    if abs(dh / leg.Q_total - 1) > 1e-6 and leg.Q_total > 0:
                        fails.append(f"circuit {i} leg {j}: mdot (H_out - H_in) = {dh:.6g} W vs Q_total {leg.Q_total:.6g} W")
                    a = leg.arrays()
                    x, q = a["x"], a["q"]
                    r = np.interp(x, con.x, con.r)
                    order = np.argsort(x)
                    xs_, rs_, qs_ = x[order], r[order], q[order]
                    ds = np.hypot(np.diff(xs_), np.diff(rs_))
                    qa = 0.5 * (qs_[1:] + qs_[:-1])
                    rm = 0.5 * (rs_[1:] + rs_[:-1])
                    Q_int = float(np.sum(qa * 2 * math.pi * rm * ds)) / c["cfg"].n_legs
                    ratio = Q_int / leg.Q_total if leg.Q_total else float("nan")
                    notes[f"c{i}l{j}_Qwall_over_Qcool"] = ratio
                    if not 0.8 <= ratio <= 1.25 and c["cfg"].n_legs == 1 and c["cfg"].split_outside is None:
                        fails.append(f"circuit {i}: integral of hot-wall q over wall area {Q_int:.4g} W vs coolant Q {leg.Q_total:.4g} W (ratio {ratio:.3f})")
            except Exception as e:   # noqa: BLE001
                fails.append(f"energy check raised {type(e).__name__}: {e}")
        # jacket heat vs the propellant's sensible capacity: outlet T consistent with Q and mdot
        # coolant outlet temperature not above the gas temperature
        for i, c in enumerate(res.circuits):
            if c["T_out"] > sm.get("T0_gas", perf.tc):
                fails.append(f"circuit {i}: coolant outlet {c['T_out']:.0f} K above the gas total temperature")
        # feed budget units
        for k in ("fuel_p_required", "ox_p_required"):
            if k in sm and not (1e5 <= sm[k] <= 2e9):
                fails.append(f"{k} = {sm[k]:.4g} outside 1 bar .. 20000 bar (unit slip?)")
        dpl = cfg.feed.dp_lines_fuel if cfg.feed is not None else 0.0
        if "c0_IPA_p_in" in sm and "fuel_p_required" in sm and cfg.cooling[0].manifold is None and abs(sm["c0_IPA_p_in"] + dpl - sm["fuel_p_required"]) > 2e3:
            fails.append(f"IPA jacket p_in {sm['c0_IPA_p_in']:.6g} != fuel_p_required {sm['fuel_p_required']:.6g}")
        # unconverged p_out target
        for i, c in enumerate(res.circuits):
            e = c.get("converged_err_Pa")
            if e is not None and abs(e) > 5e3:
                fails.append(f"circuit {i}: jacket outlet pressure misses the injector requirement by {e / 1e5:.3f} bar")
    # 6. built-in hand calcs
    try:
        from bsep_sim.validation import handcalc as hc
        checks = hc.engine_checks(res)
        notes["handcalc_n"] = len(checks)
        if getattr(res, "handcalc_skipped", None):
            notes["handcalc_skipped"] = res.handcalc_skipped
        for c in checks:
            if c.status == "does not line up":
                fails.append(f"handcalc '{c.sim} / {c.quantity}': hand {c.hand:.5g} vs sim {c.sim_value:.5g} {c.unit} (ratio {c.ratio:.3f})")
            elif c.status == "explained difference":
                notes.setdefault("handcalc_explained", []).append(f"{c.quantity}: {c.ratio:.3f}")
    except Exception as e:   # noqa: BLE001
        fails.append(f"handcalc.engine_checks raised {type(e).__name__}: {e}")


MOC_LIMITS = ("design Mach number must exceed", "throat arc passes", "no ideal contour reaches", "area ratio must exceed 1.5", "mass check")


def tic_checks(res, fails, notes):
    """chamber.divergent = tic: exit radius, bell length, mass check (r_E/r_t)^2 against A/A*(M_D) / A/A*(M0 = 1.01), lambda, monotone wall."""
    from bsep_sim.geometry import moc
    cfg, sm = res.config, res.summary
    c, con = cfg.chamber, res.contour
    g = res.config.chamber.moc_gamma
    if g is None:
        from bsep_sim.engine.analysis import moc_gamma
        g = moc_gamma(cfg)
    g = round(float(g), 5)
    M_D = sm.get("moc_mach_design")
    if M_D is None:
        fails.append("tic: summary has no moc_mach_design")
        return
    r_t = con.r_t
    r_exit = float(con.r[-1])
    if abs((r_exit / r_t) ** 2 / c.eps - 1) > 1e-4:
        fails.append(f"tic: exit (r_E/r_t)^2 = {(r_exit / r_t) ** 2:.4f} against eps {c.eps}")
    L_hand = c.l_frac * moc.cone_length(c.eps, c.r2_over_rt) * r_t
    xs = np.asarray(con.x)
    i_t = int(np.argmin(np.asarray(con.r)))
    L_sim = float(xs[-1] - xs[i_t])
    if abs(L_sim / L_hand - 1) > 2e-3:
        fails.append(f"tic: bell length {L_sim * 1e3:.2f} mm against l_frac x cone length {L_hand * 1e3:.2f} mm")
    # mass check: the full ideal contour of this design Mach number reaches A/A*(M_D)/A/A*(1.01); the cut contour lies on it
    hand_full = moc.area_ratio(M_D, g) / moc.area_ratio(moc.M0, g)
    if hand_full < c.eps * (1 - 2e-3):
        fails.append(f"tic: design Mach {M_D:.3f} gives full-contour area ratio {hand_full:.3f} below eps {c.eps}")
    x_i, r_i, *_rest, err, _w = moc.ideal(g, c.r2_over_rt, round(M_D, 6))
    if abs(r_i[-1] ** 2 / hand_full - 1) > 0.004:
        fails.append(f"tic: ideal contour mass check {r_i[-1] ** 2:.4f} against hand {hand_full:.4f}")
    notes["tic_M_D"] = round(M_D, 3)
    lam = sm.get("moc_lambda_div")
    if lam is None or not 0.8 < lam <= 1.0005:
        fails.append(f"tic: lambda_div {lam}")
    seg = np.asarray(con.r)[i_t:]
    if (np.diff(seg) < -1e-9).any():
        fails.append("tic: wall radius decreases downstream of the throat")
    if not np.isfinite(sm.get("isp_sl_div", float("nan"))):
        fails.append("tic: isp_sl_div not finite")


def extras_for(res, fails, notes, case):
    """Per-case extra analyses that run on a cheap subset: transient, sweep, throttle, mass, band."""
    cfg = res.config
    if cfg.chamber.divergent == "tic":
        tic_checks(res, fails, notes)
    if cfg.transient is not None and getattr(res, "circuits", None):
        from bsep_sim.engine import analysis as an
        try:
            run = an.transient(res)
            bad = []
            for k, v in run.__dict__.items():
                if isinstance(v, np.ndarray):
                    scan_finite(v, f"transient.{k}", bad)
            fails += [f"non-finite: {b}" for b in bad]
        except (ValueError, RuntimeError) as e:
            notes["transient_reject"] = f"{type(e).__name__}: {e}"[:300]


# ---------------------------------------------------------------------------------------------------------------
# worker
# ---------------------------------------------------------------------------------------------------------------

class _Timeout(Exception):
    pass


def _alarm(_signum, _frame):
    raise _Timeout(f"case exceeded {CASE_TIMEOUT} s")


def uncooled_fallback(cfgd, out):
    """A design the jacket cannot cool without boiling is a legitimate rejection. The rest of the design (CEA, contour, injector,
    hand calc) is still run with the cooling circuit removed so the case keeps its coverage; its result goes in out['uncooled']."""
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.engine.analysis import analyze
    d = {k: v for k, v in cfgd.items() if k not in ("cooling", "structures", "transient", "channel_fault", "screens", "feed")}
    try:
        res = analyze(EngineConfig(**d))
        fails, notes = [], {}
        run_checks(res, fails, notes)
        out["uncooled"] = dict(ok=not fails, fails=fails)
        out["summary"] = {k: v for k, v in res.summary.items() if isinstance(v, (int, float))}
    except Exception as e:   # noqa: BLE001
        out["uncooled"] = dict(ok=False, fails=[f"uncooled run raised {type(e).__name__}: {str(e)[:200]}"])


def run_case(name):
    """Build, validate, analyse and check one case, looked up by name (lambdas do not pickle). Returns a JSON-able dict."""
    case = next(c for c in cases() + existing_cases() if c["name"] == name)
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(CASE_TIMEOUT)
    t0 = time.time()
    out = dict(name=case["name"], cat=case["cat"], expect=case["expect"], outcome="?", message="", fails=[], notes={}, flags=[])
    cfgd = None
    try:
        os.chdir(ROOT)
        from bsep_sim.engine.config import EngineConfig
        from bsep_sim.engine.analysis import analyze
        if "config_dict" in case:
            cfgd = case["config_dict"]
        else:
            p = case["params"]
            # r_t for channel scaling: analysis without cooling gives it
            probe = build_cfg({**p, "cool": "none", "structures": False, "injector": "none", "extra": {}})
            probe.pop("cooling", None)
            r_t = None
            try:
                r_t = analyze(EngineConfig(**probe), run_regen=False).contour.r_t
            except Exception:   # noqa: BLE001  (bad probe: still build, bad case reports its own error)
                r_t = None
            cfgd = build_cfg(p, r_t=r_t)
            if p.get("cool") == "WATER" and r_t:
                cfgd = build_cfg({**p, "cool": "IPA"}, r_t=r_t)
                cfgd["cooling"][0].update(coolant="WATER", mdot=0.5, p_in=20e5, T_in=293.15)
            if case.get("mutate"):
                case["mutate"](cfgd)
        # save the config as given
        (OUT / "configs").mkdir(parents=True, exist_ok=True)
        try:
            (OUT / "configs" / f"{case['name']}.yaml").write_text(yaml.safe_dump(json.loads(json.dumps(cfgd, default=str)), sort_keys=False), encoding="utf-8")
        except Exception:   # noqa: BLE001
            (OUT / "configs" / f"{case['name']}.yaml").write_text(repr(cfgd), encoding="utf-8")
        try:
            cfg = EngineConfig(**cfgd)
        except Exception as e:   # noqa: BLE001  pydantic ValidationError and ValueError
            out["outcome"] = "reject"
            out["message"] = f"config: {type(e).__name__}: " + str(e).replace("\n", " | ")[:400]
            return out
        res = analyze(cfg)
        out["flags"] = list(res.flags)
        out["summary"] = {k: v for k, v in res.summary.items() if isinstance(v, (int, float))}
        run_checks(res, out["fails"], out["notes"])
        extras_for(res, out["fails"], out["notes"], case)
        out["outcome"] = "BAD" if out["fails"] else "ok"
        if case["expect"] == "reject":
            out["outcome"] = "BAD"
            out["fails"].append(f"bad input accepted and run to completion: {case.get('why', '')}")
    except _Timeout as e:
        out["outcome"] = "CRASH"
        out["message"] = f"TIMEOUT {e}"
    except (ValueError, RuntimeError) as e:
        msg = str(e).replace("\n", " | ")
        out["outcome"] = "reject"
        out["message"] = f"{type(e).__name__}: {msg[:400]}"
        out["tb"] = traceback.format_exc()[-1500:]
        if case["expect"] == "ok" and cfgd and cfgd.get("cooling") and any(
                t in msg for t in ("two-phase", "no steady solution", "jacket cannot pass")):
            uncooled_fallback(cfgd, out)
    except Exception as e:   # noqa: BLE001
        out["outcome"] = "CRASH"
        out["message"] = f"{type(e).__name__}: {str(e)[:300]}"
        out["tb"] = traceback.format_exc()[-2000:]
    finally:
        signal.alarm(0)
        out["seconds"] = round(time.time() - t0, 2)
    return out


# Bad inputs the library accepts by design or leaves to a later stage
KNOWN_ACCEPTED = {"bad_wall_1um", "bad_channels_1", "bad_x_from_after_x_to", "bad_injector_1000_elements",
                  "bad_feed_delivery_below_pc", "bad_transient_ael_missing_file"}


def classify(r, case):
    """Final verdict: a rejection of an expect=ok case is a finding to inspect (flag it), a clean reject of a bad input is ok."""
    if r["outcome"] == "reject":
        if case["cat"] == "tic" and case["expect"] == "ok":
            r["verdict"] = "documented MOC limit" if any(t in r["message"] for t in MOC_LIMITS) else "REJECTED VALID?"
        elif case["expect"] == "reject":
            msg = r["message"]
            unclear = (not msg.strip()) or any(s in msg for s in ("KeyError", "IndexError", "ZeroDivision", "NoneType",
                                                                  "object is not", "unsupported operand", "list index",
                                                                  "math domain", "singular matrix", "out of bounds",
                                                                  "float division", "cannot convert", "invalid value", "overflow"))
            r["verdict"] = "UNCLEAR MESSAGE" if unclear else "clean reject"
        elif r.get("uncooled", {}).get("ok"):
            r["verdict"] = "boiling-limited (uncooled ok)"
        else:
            r["verdict"] = "REJECTED VALID?"
    elif r["outcome"] == "ok":
        r["verdict"] = "pass"
    elif r["outcome"] == "BAD" and case["name"] in KNOWN_ACCEPTED and all("bad input accepted" in f for f in r["fails"]):
        r["verdict"] = "accepted (documented)"
    else:
        r["verdict"] = r["outcome"]
    return r


# ---------------------------------------------------------------------------------------------------------------
# existing configs and trend tests
# ---------------------------------------------------------------------------------------------------------------

EXISTING = ["e4_like", "demo_3kN_40bar", "example_1kN_50bar",
            "example_2kN_30bar_lox_methane", "example_2kN_30bar_lox_rp1", "example_2kN_30bar_n2o_ethanol",
            "example_2kN_30bar_n2o_ethanol90", "example_2kN_30bar_n2o_ipa"]


def existing_cases():
    out = []
    for n in EXISTING:
        f = ROOT / "configs" / f"{n}.yaml"
        if f.exists():
            out.append(dict(name=f"cfg_{n}", params={}, expect="ok", cat="existing", mutate=None,
                            config_dict=yaml.safe_load(f.read_text(encoding="utf-8"))))
    return out


def trends():
    """Paired-run trend checks. Returns list of (name, ok, detail)."""
    os.chdir(ROOT)
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.thermochem import cea
    res = []

    def chk(name, ok, detail):
        res.append(dict(name=name, ok=bool(ok), detail=detail))

    def mono(vals, inc=True, tol=1e-9):
        d = np.diff(vals)
        return bool(np.all(d >= -tol * np.abs(vals[:-1]))) if inc else bool(np.all(d <= tol * np.abs(vals[:-1])))

    pairs = [("IPA", "LOX", 1.5), ("ETHANOL", "LOX", 1.4), ("METHANE", "LOX", 3.0), ("RP1", "LOX", 2.3), ("IPA", "N2O", 4.5)]
    for fu, ox, of in pairs:
        kw = dict(fuel=fu, ox=ox, ox_T=288.15 if ox == "N2O" else None)
        kw = {k: v for k, v in kw.items() if v is not None}
        pcs = np.array([5, 10, 20, 40, 80, 120]) * 1e5
        try:
            isp = [cea.performance(p, of, 6.0, "chao_rossini_1965", p_amb_pa=1e-3, **kw).isp_vac for p in pcs]
            chk(f"Isp_vac rises with Pc, {ox}/{fu}", mono(isp), [round(x, 2) for x in isp])
            cs = [cea.performance(p, of, 6.0, "chao_rossini_1965", **kw).cstar for p in pcs]
            chk(f"c* rises (weakly) with Pc, {ox}/{fu}", mono(cs, tol=2e-3), [round(x, 1) for x in cs])
            eps = [2, 4, 8, 16, 32, 64]
            ie = [cea.performance(30e5, of, e, "chao_rossini_1965", **kw).isp_vac for e in eps]
            chk(f"Isp_vac rises with eps, {ox}/{fu}", mono(ie), [round(x, 2) for x in ie])
            ofs = np.linspace(0.4 * of, 2.2 * of, 15)
            tc = [cea.performance(30e5, o, 6.0, "chao_rossini_1965", **kw).tc for o in ofs]
            k = int(np.argmax(tc))
            chk(f"T_c has an interior maximum over O/F, {ox}/{fu}", 0 < k < len(ofs) - 1, f"max at O/F {ofs[k]:.2f}")
            isp_of = [cea.performance(30e5, o, 6.0, "chao_rossini_1965", **kw).isp_vac for o in ofs]
            k = int(np.argmax(isp_of))
            chk(f"Isp_vac has an interior maximum over O/F, {ox}/{fu}", 0 < k < len(ofs) - 1, f"max at O/F {ofs[k]:.2f}")
        except Exception as e:   # noqa: BLE001
            chk(f"ideal trends {ox}/{fu}", False, f"{type(e).__name__}: {e}")
    # delivered sea-level: thrust-independence of Isp, c*
    base = build_cfg(dict(name="t", cool="none", structures=False, injector="none"))
    iss, rts = [], []
    for th in (200.0, 2000.0, 20000.0):
        c = copy.deepcopy(base)
        c["chamber"]["thrust"] = th
        r = analyze(EngineConfig(**c))
        iss.append(r.isp_sl)
        rts.append(r.contour.r_t)
    chk("Isp independent of thrust", max(iss) - min(iss) < 1e-6, iss)
    chk("r_t scales with sqrt(thrust)", abs(rts[2] / rts[0] - 10.0) < 1e-6, rts)
    # heat load trends: points whose design cannot be solved (boiling, pressure collapse) are left out, at least 2 must remain
    def solve(**kw):
        try:
            return analyze(EngineConfig(**build_cfg(dict(name="t", **kw), r_t=0.0075)))
        except (ValueError, RuntimeError):
            return None

    def key(r, suffix):
        return r.summary[next(k for k in r.summary if k.endswith(suffix))]

    for tag, kw in (("LOX/IPA", dict(pc_bar=40.0)), ("LOX/CH4", dict(fuel="METHANE", of=3.0, eta=0.92, pc_bar=60.0)),
                    ("LOX/RP1", dict(fuel="RP1", of=2.3, eta=0.92, pc_bar=40.0))):
        rr = [(s_, solve(scale=s_, **kw)) for s_ in (0.5, 0.75, 1.0, 1.25)]
        rr = [(s_, r) for s_, r in rr if r is not None]
        if len(rr) >= 2:
            a = np.array([(r.summary["q_max"], r.summary["T_wg_max"], r.summary["Q_jacket"], key(r, "_T_out")) for _, r in rr])
            chk(f"q_max, T_wg, Q_jacket, T_out rise with the gas-side scale, {tag}", all(mono(a[:, i]) for i in range(4)),
                dict(scales=[s_ for s_, _ in rr], rows=a.round(1).tolist()))
        else:
            chk(f"gas-side scale trend, {tag}: fewer than 2 solvable points", False, [s_ for s_, _ in rr])
        rr = [(ns, solve(n_scale=ns, **kw)) for ns in (0.6, 0.8, 1.0, 1.2, 1.4)]
        rr = [(ns, r) for ns, r in rr if r is not None]
        if len(rr) >= 3:
            us = [r.summary["u_max"] for _, r in rr]
            dps = [key(r, "_dp") for _, r in rr]
            chk(f"jacket dp rises with coolant velocity (channel count varied), {tag}", bool((np.argsort(us) == np.argsort(dps)).all()),
                dict(n_scale=[ns for ns, _ in rr], u=us, dp=dps))
        else:
            chk(f"dp vs velocity trend, {tag}: fewer than 3 solvable points", False, [ns for ns, _ in rr])
    qs = []
    for pc in (20.0, 40.0, 60.0, 80.0, 100.0):
        r = solve(pc_bar=pc)
        if r:       # a Pc at which the jacket boils is infeasible and left out
            qs.append(r.summary["q_max"])
    chk("q_max rises with Pc (fixed engine size), feasible points", len(qs) >= 3 and mono(qs), qs)
    to = []
    for ff in (1.0, 0.8, 0.65):
        r = solve(flow_fraction=ff, pc_bar=40.0)
        to.append(key(r, "_T_out") if r else float("nan"))
    ok_ = [t for t in to if np.isfinite(t)]
    chk("coolant outlet T rises as the coolant flow fraction falls", len(ok_) >= 2 and mono(ok_), to)
    # eta_c* scales delivered c* and Isp linearly
    i1 = analyze(EngineConfig(**build_cfg(dict(name="t", eta=0.9, cool="none", structures=False, injector="none")))).isp_sl
    i2 = analyze(EngineConfig(**build_cfg(dict(name="t", eta=0.99, cool="none", structures=False, injector="none")))).isp_sl
    chk("delivered Isp scales with eta_c*", abs(i2 / i1 - 0.99 / 0.9) < 1e-9, [i1, i2])
    return res


# ---------------------------------------------------------------------------------------------------------------
# phase 2: every command-line path on a subset of engines (report, export, sweeps, throttle, ...)
# ---------------------------------------------------------------------------------------------------------------

PATH_ENGINES = ["pair_LOX_IPA", "pair_LOX_ETHANOL", "pair_N2O_IPA", "pair_LOX_RP1", "pc_LOXIPA_100bar", "thrust_20000N",
                "eps_20_sl", "cool_upandback", "pc_LOXCH4_100bar", "transient_ramp", "cool_helix30", "cool_deposit30um"]
PATH_CMDS = [
    ("check", []), ("run", ["-o", "{tmp}/run"]), ("report", ["--quick", "-o", "{tmp}/report"]), ("mass", []), ("handcalc", ["-o", "{tmp}/hc.csv"]),
    ("export", ["-o", "{tmp}/export"]), ("sweep", ["--kind", "of", "--of", "0.6:3.5:6", "--json", "{tmp}/sw_of.json"]),
    ("sweep", ["--kind", "pc", "--pc", "10:100:5", "--json", "{tmp}/sw_pc.json"]),
    ("sweep", ["--kind", "eps", "--eps", "2:40:5", "--json", "{tmp}/sw_eps.json"]),
    ("sweep", ["--kind", "altitude", "--alt", "0:60000:5", "--json", "{tmp}/sw_alt.json"]),
    ("throttle", ["--pc", "0.6x", "-o", "{tmp}/thr.csv"]),
    ("tc", ["--x", "0", "--depth", "0.4"]), ("transient", ["-o", "{tmp}/tr"]), ("injector", ["-o", "{tmp}/inj.json"]),
    ("sensitivity", ["--workers", "1", "-o", "{tmp}/sens.csv", "--inputs", "pc", "of", "gas_scale"]),
    ("fire", ["--json", "{tmp}/fire.json"]), ("envelope", ["--n", "4", "-o", "{tmp}/env"]), ("plan", ["-o", "{tmp}/plan"]),
]


def run_paths(workers):
    import subprocess
    import tempfile
    from concurrent.futures import ThreadPoolExecutor
    (OUT / "paths").mkdir(parents=True, exist_ok=True)
    py = sys.executable
    jobs = []
    for eng in PATH_ENGINES:
        cf = OUT / "configs" / f"{eng}.yaml"
        if not cf.exists():
            continue
        for cmd, args in PATH_CMDS:
            jobs.append((eng, cmd, args, cf))

    def one(job):
        eng, cmd, args, cf = job
        with tempfile.TemporaryDirectory() as tmp:
            a = [x.replace("{tmp}", tmp) for x in args]
            if cmd == "throttle":
                pc_bar = yaml.safe_load(cf.read_text(encoding="utf-8"))["operating"]["pc"] / 1e5
                a = ["--pc", f"{0.6 * pc_bar:.2f}", f"{0.8 * pc_bar:.2f}", "-o", a[-1]]
            if cmd == "fire":
                pc_bar = yaml.safe_load(cf.read_text(encoding="utf-8"))["operating"]["pc"] / 1e5
                a = ["--pc", f"{pc_bar:.2f}", "--of", str(yaml.safe_load(cf.read_text(encoding="utf-8"))["operating"]["of"])] + a
            if cmd == "envelope":
                a = a[:-2] + ["-o", f"{tmp}/env.csv"]
            argv = [py, "-m", "bsep_sim.cli", cmd, str(cf), *a] if cmd not in ("tc",) else [py, "-m", "bsep_sim.cli", cmd, str(cf), *a]
            if cmd in ("fire", "envelope", "plan"):
                argv = [py, "-m", "bsep_sim.cli", cmd, str(cf), *a]
            t0 = time.time()
            try:
                pr = subprocess.run([argv[0], "-X", "utf8", *argv[1:]], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
                rc, so, se = pr.returncode, pr.stdout, pr.stderr
            except subprocess.TimeoutExpired as e:
                rc, so, se = -9, "", f"TIMEOUT 600 s {e}"
            dt = time.time() - t0
        tb = "Traceback" in se or "Traceback" in so
        nan = ("nan" in (so.lower().replace("nanosecond", "")) and "nan" in so.lower().split()) or " nan " in so.lower() or "\tnan" in so.lower()
        verdict = "ok" if rc == 0 and not tb else ("CRASH" if tb or rc not in (0, 1, 2, 3) else "clean exit %d" % rc)
        rec = dict(engine=eng, cmd=cmd, args=" ".join(args), rc=rc, seconds=round(dt, 1), verdict=verdict, nan_in_output=bool(nan),
                   stderr_tail=se.strip().splitlines()[-3:] if se.strip() else [], stdout_tail=so.strip().splitlines()[-2:])
        (OUT / "paths" / f"{eng}__{cmd}__{abs(hash(' '.join(args))) % 10000}.log").write_text(json.dumps(rec, indent=1) + "\n--- stdout\n" + so[-4000:] + "\n--- stderr\n" + se[-4000:], encoding="utf-8")
        print(f"  {verdict:14s} {eng:22s} {cmd:12s} {dt:6.1f}s " + (" | ".join(rec["stderr_tail"])[:150] if verdict != "ok" else ""), flush=True)
        return rec

    with ThreadPoolExecutor(max_workers=workers) as ex:
        recs = list(ex.map(one, jobs))
    (OUT / "paths.json").write_text(json.dumps(recs, indent=1), encoding="utf-8")
    from collections import Counter
    print(Counter(r["verdict"] for r in recs))


# ---------------------------------------------------------------------------------------------------------------
# phase 3: the same engines through the server's REST API (start `bsep serve --port 8767` first), against analyze()
# ---------------------------------------------------------------------------------------------------------------

API_ENGINES = ["pair_LOX_IPA", "pair_LOX_ETHANOL", "pair_LOX_RP1", "pair_N2O_IPA", "pc_LOXCH4_100bar", "pc_LOXIPA_100bar",
               "pc_LOXIPA_10bar", "thrust_20000N", "thrust_5000N", "eps_20_sl", "eps_6_alt_vac", "cool_upandback", "cool_helix30",
               "cool_split", "cool_multipass3", "lstar_0.6", "liner_GRCop84_wrought", "pair_LOX_IPA_water10", "cool_none",
               "cfg_demo_3kN_40bar", "cfg_example_1kN_50bar", "cfg_e4_like"]
API_CALLS = [("validate", "/api/validate", {}), ("tier1", "/api/tier1", {}), ("tier2", "/api/tier2", {}), ("arrays", "/api/arrays", {}),
             ("handcalc", "/api/handcalc", {}), ("stress", "/api/task/stress", {}), ("throttle", "/api/task/throttle", {"params": {"pc_bar": "SCALE"}}),
             ("sweep_of", "/api/sweeps/of", {}), ("sweep_pc", "/api/sweeps/pc", {}), ("sweep_eps", "/api/sweeps/eps", {}),
             ("sweep_altitude", "/api/sweeps/altitude", {}), ("heat_engine", "/api/heatmap/engine", {}), ("heat_wall", "/api/heatmap/wall", {}),
             ("heat_flow", "/api/heatmap/flow", {}), ("surface", "/api/surface", {}), ("transient", "/api/task/transient", {}),
             ("envelope", "/api/task/envelope", {})]


def _count_null_in_numeric_lists(o, path="", out=None, depth=0):
    """Lists of numbers with a null among them (a NaN that the server turned into null)."""
    out = [] if out is None else out
    if depth > 6:
        return out
    if isinstance(o, list):
        if len(o) > 2 and any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in o) and any(v is None for v in o):
            out.append(f"{path}: {sum(v is None for v in o)} null of {len(o)}")
        else:
            for i, v in enumerate(o[:50]):
                _count_null_in_numeric_lists(v, f"{path}[{i}]", out, depth + 1)
    elif isinstance(o, dict):
        for k, v in o.items():
            if k in ("z", "grids", "channel_paths"):   # masked grid cells outside the contour and path breaks are null by design
                continue
            _count_null_in_numeric_lists(v, f"{path}.{k}", out, depth + 1)
    return out


def run_api(port, only=""):
    global ONLY
    ONLY = only
    import urllib.error
    import urllib.request
    os.chdir(ROOT)
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.engine.analysis import analyze
    base = f"http://127.0.0.1:{port}"
    (OUT / "api").mkdir(parents=True, exist_ok=True)

    def post(path, body, timeout=600):
        r = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=timeout) as f:
                raw = f.read()
                return f.status, json.loads(raw), len(raw)
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, json.loads(raw), len(raw)
            except json.JSONDecodeError:
                return e.code, {"raw": raw[:300].decode("utf8", "replace")}, len(raw)

    recs = []
    for eng in [e for e in API_ENGINES if ONLY in e]:
        cf = OUT / "configs" / f"{eng}.yaml"
        if not cf.exists():
            continue
        cfgd = yaml.safe_load(cf.read_text(encoding="utf-8"))
        try:
            res = analyze(EngineConfig(**cfgd))
        except Exception:   # noqa: BLE001
            res = None
        for name, path, extra in API_CALLS:
            if name in ("stress", "transient", "throttle") and not cfgd.get("cooling"):
                continue
            t0 = time.time()
            if extra.get("params", {}).get("pc_bar") == "SCALE":
                pc_pa = EngineConfig(**cfgd).operating.pc
                extra = {"params": {"pc_bar": [round(0.7 * pc_pa / 1e5, 2), round(0.85 * pc_pa / 1e5, 2)]}}
            try:
                st, d, n = post(path, dict(config=cfgd, **extra))
            except Exception as e:   # noqa: BLE001
                st, d, n = -1, {"raw": f"{type(e).__name__}: {e}"}, 0
            dt = time.time() - t0
            issues = []
            if st != 200:
                msg = (d.get("error") or {}).get("message", "") if isinstance(d, dict) else ""
                issues.append(f"HTTP {st}: {msg[:200] or str(d)[:200]}")
            else:
                issues += [f"null in numeric list {x}" for x in _count_null_in_numeric_lists(d)[:5]]
                if res is not None:
                    sm = res.summary
                    if name == "tier1":
                        pf = d.get("performance") or d.get("perf") or {}
                        for k_api, v_sim in (("isp_sl", res.isp_sl), ("thrust", res.thrust), ("mdot", res.mdot), ("cstar", res.cstar), ("cf_amb", res.cf_amb)):
                            if k_api in pf and v_sim and abs(pf[k_api] / v_sim - 1) > 1e-6:
                                issues.append(f"tier1 {k_api} {pf[k_api]:.8g} != analyze {v_sim:.8g}")
                    if name == "tier2" and getattr(res, "circuits", None):
                        s2 = d.get("summary", {})
                        for k_api, k_sim in (("T_wg_max", "T_wg_max"), ("q_max", "q_max"), ("Q_jacket", "Q_jacket"), ("u_max", "u_max")):
                            if k_api in s2 and k_sim in sm and s2[k_api] and abs(s2[k_api] / sm[k_sim] - 1) > 2e-3:
                                issues.append(f"tier2 {k_api} {s2[k_api]:.6g} != analyze {sm[k_sim]:.6g}")
                        hc = (d.get("hand_checks") or {}).get("summary", {})
                        if hc.get("does not line up"):
                            issues.append(f"tier2 hand checks: {hc['does not line up']} do not line up")
                    if name == "handcalc":
                        rows = d.get("rows") or d.get("checks") or []
                        bad_ = [r for r in rows if isinstance(r, dict) and r.get("status") == "does not line up"]
                        if bad_:
                            issues.append(f"handcalc: {len(bad_)} rows do not line up: " + "; ".join(str(r.get("quantity")) for r in bad_[:3]))
            rec = dict(engine=eng, call=name, status=st, seconds=round(dt, 2), bytes=n, issues=issues)
            recs.append(rec)
            (OUT / "api" / f"{eng}__{name}.json").write_text(json.dumps(dict(rec, response=d), default=str)[:400000], encoding="utf-8")
            print(f"  {'ok ' if not issues else 'ISS'} {eng:24s} {name:14s} {st} {dt:6.1f}s " + ("; ".join(issues)[:200]), flush=True)
    (OUT / "api.json").write_text(json.dumps(recs, indent=1), encoding="utf-8")
    from collections import Counter
    print(Counter("ok" if not r["issues"] else "issue" for r in recs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--port", type=int, default=8767)
    ap.add_argument("--phase", default="all", choices=["1", "trends", "paths", "api", "all"])
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cases").mkdir(exist_ok=True)
    allc = cases() + existing_cases()
    sel = [c for c in allc if a.only in c["name"]]
    print(f"{len(sel)} cases ({len([c for c in sel if c['expect'] == 'reject'])} bad-input)", flush=True)
    rows = []
    if a.phase in ("1", "all"):
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=a.workers) as ex:
            futs = [(c, ex.submit(run_case, c['name'])) for c in sel]
            for c, f in futs:
                try:
                    r = f.result()
                except Exception as e:   # noqa: BLE001  (worker died)
                    r = dict(name=c["name"], cat=c["cat"], expect=c["expect"], outcome="CRASH", message=f"worker: {e}", fails=[], notes={}, flags=[], seconds=0)
                r = classify(r, c)
                (OUT / "cases" / f"{c['name']}.json").write_text(json.dumps(r, indent=1, default=str), encoding="utf-8")
                rows.append(r)
                tag = r["verdict"]
                print(f"  {tag:16s} {r['name']:42s} {r.get('seconds', 0):6.1f}s  {r['message'][:110] if r['message'] else ''}"
                      f"{' | ' + r['fails'][0][:110] if r['fails'] else ''}", flush=True)
        print(f"phase 1 done in {time.time() - t0:.0f} s")
        import csv
        keys = ["name", "cat", "expect", "verdict", "seconds", "message", "n_fails", "fails", "isp_sl", "thrust_sl", "mdot", "T_wg_max", "q_max",
                "Q_jacket", "hand_cstar_ratio", "hand_ispvac_ratio", "n_flags"]
        with open(OUT / "results.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, keys)
            w.writeheader()
            for r in rows:
                s = r.get("summary", {})
                w.writerow(dict(name=r["name"], cat=r["cat"], expect=r["expect"], verdict=r["verdict"], seconds=r.get("seconds"),
                                message=r["message"][:300], n_fails=len(r["fails"]), fails=" || ".join(r["fails"])[:600],
                                isp_sl=s.get("isp_sl"), thrust_sl=s.get("thrust_sl"), mdot=s.get("mdot"), T_wg_max=s.get("T_wg_max"),
                                q_max=s.get("q_max"), Q_jacket=s.get("Q_jacket"), hand_cstar_ratio=r["notes"].get("hand_cstar_ratio"),
                                hand_ispvac_ratio=r["notes"].get("hand_ispvac_ratio"), n_flags=len(r["flags"])))
        from collections import Counter
        print(Counter((r["cat"], r["verdict"]) for r in rows))
    if a.phase == "api":
        run_api(a.port, a.only)
    if a.phase in ("paths", "all"):
        run_paths(min(a.workers, 5))
    if a.phase in ("trends", "all"):
        tr = trends()
        (OUT / "trends.json").write_text(json.dumps(tr, indent=1, default=str), encoding="utf-8")
        for t in tr:
            print(("  ok   " if t["ok"] else "  FAIL ") + t["name"] + ("" if t["ok"] else f"  {str(t['detail'])[:200]}"))


if __name__ == "__main__":
    main()
