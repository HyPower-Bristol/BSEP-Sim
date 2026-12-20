# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 cooling-layout report: every channel layout of interest on the adopted chamber (60 bar, 2 kN, O/F 1.5,
L* 1.2 m, contraction 5, liner 0.8 mm, 1.5 mm normal channel width, 1.5 mm high at the throat), for an IN718 and a
CuCrZr liner, at two gas-side levels:
  scale 1.000  BSEP march as built (Bartz 1957, T0 eta_c*^2)
  scale 0.247  the 2.3x working basis: the gas-side scale at which the adopted single-pass 65 deg IPA layout's
               coolant rise is 1/2.3 of the as-built value (e5-engine-design re-baseline, 2026-12-13). The SAME
               scale is applied to every layout, so differences between rows are at equal heat-flux model level.
Layouts: helix 0-80 deg x 1-4 passes (IPA counter-flow, channel count from the 1.1 mm normal rib), plus variants
(far-field height 2 mm, wider ribs, co-flow) and LOx cooling (full LOx regen and a dual circuit: LOx on the throat
and nozzle, IPA on the chamber).
Liner conductivity: IN718 Sweet et al. 1987 (repo default); CuCrZr wrought solution-annealed-aged (ITER grade),
293-623 K, held constant above 623 K (flagged per row as extrapolated). No structures screen here (the IN718
allowables do not apply to copper); see docs/e5/safety-case.md for the IN718 structural case.
Writes data/e5/e5_layout_report.csv.
"""
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd

import e5_stage_d_highpc as sd

SCALES = (1.0, 0.247)
LINERS = {"IN718": "IN718", "CuCrZr": "CuCrZr_wrought_SAA"}
BASE = dict(thrust=2e3, pc_bar=60, of=1.5, wall=0.8e-3, w_n=1.5e-3, h=1.5e-3, h_far=3.0e-3, constant_width=True,
            helix=65.0, passes=1, l_star=1.2, contraction=5.0)


def layouts():
    L = []
    for hx in (0.0, 20.0, 30.0, 40.0, 50.0, 55.0, 60.0, 65.0, 70.0, 75.0, 80.0):
        for n in (1, 2, 3, 4):
            L.append((f"{hx:g} deg, {n}-pass", "helix x passes", dict(helix=hx, passes=n), {}))
    L += [("65 deg, 1-pass, h_far 2 mm", "variant", dict(helix=65.0, passes=1, h_far=2.0e-3), {}),
          ("30 deg, 2-pass, h_far 2 mm", "variant", dict(helix=30.0, passes=2, h_far=2.0e-3), {}),
          ("30 deg, 1-pass, rib 2 mm", "variant", dict(helix=30.0, passes=1, rib_n=2.0e-3), {}),
          ("30 deg, 2-pass, rib 2 mm", "variant", dict(helix=30.0, passes=2, rib_n=2.0e-3), {}),
          ("30 deg, 1-pass, rib 3 mm", "variant", dict(helix=30.0, passes=1, rib_n=3.0e-3), {}),
          ("65 deg, 1-pass, co-flow", "variant", dict(helix=65.0, passes=1), dict(direction="co")),
          ("LOx regen, 65 deg, 1-pass", "LOx", dict(helix=65.0, passes=1, coolant="LOX"), {}),
          ("LOx regen, 30 deg, 1-pass", "LOx", dict(helix=30.0, passes=1, coolant="LOX"), {}),
          ("LOx regen, 30 deg, 2-pass", "LOx", dict(helix=30.0, passes=2, coolant="LOX"), {}),
          ("LOx regen, 0 deg, 1-pass", "LOx", dict(helix=0.0, passes=1, coolant="LOX"), {}),
          ("Dual: LOx throat+nozzle / IPA chamber, 65 deg", "LOx", dict(helix=65.0, passes=1, coolant="DUAL"), {}),
          ("Dual: LOx throat+nozzle / IPA chamber, 30 deg", "LOx", dict(helix=30.0, passes=1, coolant="DUAL"), {})]
    return L


def rpa_match():
    """The straight-channel cases RPA ran (c1s 9, c2s 18, c3 21 channels IPA; c4s 9 channels LOx), same channel count
    and 1.5 mm normal width: the normal rib is set so the count matches."""
    rt, t, w = 8.214e-3, 0.8e-3, 1.5e-3
    out = []
    for tag, n, cool in (("c1s", 9, "IPA"), ("c2s", 18, "IPA"), ("c3", 21, "IPA"), ("c4s", 9, "LOX")):
        rib = 2 * math.pi * (rt + t) / n - w - 1e-5
        out.append((f"RPA match {tag}: straight {n} ch {cool}", "rpa", dict(helix=0.0, passes=1, rib_n=rib, coolant=cool), {}))
    return out


ROUGH = 60e-6   # m, equivalent sand-grain roughness for the "rough" run: IPL's LPBF CuCrZr design value (CDR); E5 unmeasured


def norris(h_smooth, ks):
    """Rough-wall coolant h: smooth correlation times Norris (1971) (f_rough/f_smooth)^n, n = 0.68 Pr^0.215,
    friction ratio capped at 4 (textbook form; Norris primary not held). Recreates IPL's CDR wall temperature."""
    from bsep_sim.heat import regen

    def h(ctx):
        ratio = min(regen.colebrook(ctx["Re"], ks / ctx["Dh"]) / regen.colebrook(ctx["Re"], 0.0), 4.0)
        return h_smooth(ctx) * ratio ** (0.68 * ctx["Pr"] ** 0.215)
    return h


def run(args):
    name, group, lay, circ_over, liner, scale = args[:6]
    rough = args[6] if len(args) > 6 else 0.0
    pdms = args[7] if len(args) > 7 else 0.0
    import warnings
    warnings.filterwarnings("ignore")
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import bartz, regen
    bartz.C_BARTZ_1957 = 0.026 * scale
    if not hasattr(regen, "_h_db_smooth"):
        regen._h_db_smooth, regen._h_sr_smooth = regen.h_dittus_boelter, regen.h_spencer_rousar
    regen.h_dittus_boelter = norris(regen._h_db_smooth, rough) if rough else regen._h_db_smooth
    regen.h_spencer_rousar = norris(regen._h_sr_smooth, rough) if rough else regen._h_sr_smooth
    row = dict(layout=name, group=group, liner=liner, gas_scale=scale, roughness_um=1e6 * rough, pdms_um=1e6 * pdms, helix_deg=lay.get("helix", 65.0),
               passes=lay.get("passes", 1), coolant=lay.get("coolant", "IPA"),
               h_far_mm=1e3 * lay.get("h_far", BASE["h_far"]), rib_n_mm=1e3 * lay.get("rib_n", sd.RIB_N))
    try:
        d = sd.make_config(**{**BASE, **lay})
        d["liner"] = LINERS[liner]
        d["structures"] = None
        for c in d["cooling"]:
            c.update(circ_over)
            if rough:
                c["roughness"] = rough
        if pdms:
            d["deposit"] = dict(thickness=pdms, conductivity=0.62)
        r = analyze(EngineConfig.model_validate(d))
        s = r.summary
        row.update(n_channels=d["cooling"][0]["n_channels"], T_wg_max_K=float(s["T_wg_max"]),
                   T_wc_max_K=float(s["T_wc_max"]), q_max_MWm2=float(s["q_max"]) / 1e6, u_max_ms=float(s["u_max"]),
                   Q_jacket_kW=float(s["Q_jacket"]) / 1e3, isp_sl_s=float(s.get("isp_sl_div", s["isp_sl"])),
                   fuel_margin_bar=float(s["fuel_p_margin"]) / 1e5, ox_margin_bar=float(s["ox_p_margin"]) / 1e5)
        xs, Tg = [], []
        for k, c in enumerate(r.circuits):
            cool = c["cfg"].coolant
            row[f"circ{k}_coolant"] = cool
            row[f"circ{k}_mdot_kgs"] = float(c["mdot"])
            row[f"circ{k}_T_out_K"] = float(c["T_out"])
            row[f"circ{k}_dp_bar"] = float(c["p_in"] - c["p_out"]) / 1e5
            row[f"circ{k}_Q_kW"] = float(c["Q"]) / 1e3
            for leg in c["legs"]:
                a = leg.arrays()
                xs.append(np.asarray(a["x"]))
                Tg.append(np.asarray(a["T_wg"]))
                if np.min(np.abs(a["x"])) < 3e-3:
                    i = int(np.argmin(np.abs(a["x"])))
                    row["throat_h_c_kWm2K"] = float(a["h_c"][i]) / 1e3
                    row["throat_u_ms"] = float(a["velocity"][i])
                    row["throat_T_b_K"] = float(a["T_b"][i])
                    row["throat_T_wg_K"] = float(a["T_wg"][i])
                    row["throat_T_wc_K"] = float(a["T_wc"][i])
        x = np.concatenate(xs)
        T = np.concatenate(Tg)
        row["x_T_wg_max_mm"] = 1e3 * float(x[np.argmax(T)])
        rt = float(s["r_t_mm"]) * 1e-3
        n = row["n_channels"]
        hx = math.radians(row["helix_deg"])
        row["rib_at_throat_mm"] = 1e3 * (2 * math.pi * (rt + 0.8e-3) * math.cos(hx) / n - 1.5e-3)
        row["liner_k_extrapolated_calls"] = int(r.liner.extrapolated_calls)
        row["flags"] = " | ".join(f for f in r.flags if f.startswith(("FEED", "subcooled", "bulk", "coolant", "WALL",
                                                                        "BULK", "PROPERTIES")))[:300]
        row["error"] = ""
    except Exception as e:
        row["error"] = f"{type(e).__name__}: {e}"[:300]
    return row


PDMS = 30e-6   # m, SiO2 deposit for the PDMS run: low end of the published 30-140 um, k 0.62 (Agena porous layer)


def main(tag=""):
    if tag == "pdms":
        jobs = [(n, g, lay, co, liner, sc, 0.0, PDMS) for liner in LINERS for n, g, lay, co in layouts() for sc in SCALES]
        with ProcessPoolExecutor(max_workers=7) as ex:
            new = pd.DataFrame(list(ex.map(run, jobs)))
        old = pd.read_csv(ROOT / "data/e5/e5_layout_report.csv")
        if "pdms_um" in old:
            old = old[old.pdms_um.fillna(0) == 0]
        out = pd.concat([old.assign(pdms_um=0.0) if "pdms_um" not in old else old, new], ignore_index=True)
        out.to_csv(ROOT / "data/e5/e5_layout_report.csv", index=False)
        print(len(new), "pdms rows,", (new.error.fillna("") == "").sum(), "solved")
        return
    if tag == "rpa":
        jobs = [(n, g, lay, co, liner, sc) for liner in LINERS for n, g, lay, co in rpa_match() for sc in SCALES]
        with ProcessPoolExecutor(max_workers=7) as ex:
            d = pd.DataFrame(list(ex.map(run, jobs)))
        d.to_csv(ROOT / "data/e5/e5_layout_bsep_rpa_match.csv", index=False)
        print(d[["layout", "liner", "gas_scale", "n_channels", "error", "T_wg_max_K", "throat_T_wg_K", "throat_T_wc_K", "throat_T_b_K",
                 "throat_h_c_kWm2K", "throat_u_ms", "q_max_MWm2", "circ0_T_out_K", "circ0_dp_bar"]].round(1).to_string())
        return
    jobs = [(n, g, lay, co, liner, sc, rg) for liner in LINERS for n, g, lay, co in layouts() for sc in SCALES
            for rg in (0.0, ROUGH)]
    with ProcessPoolExecutor(max_workers=7) as ex:
        d = pd.DataFrame(list(ex.map(run, jobs)))
    d.to_csv(ROOT / "data/e5/e5_layout_report.csv", index=False)
    ok = d[d.error == ""]
    print(f"{len(ok)}/{len(d)} solved")
    with pd.option_context("display.width", 250, "display.max_rows", 400):
        print(ok[ok.gas_scale == 0.247][["liner", "layout", "n_channels", "T_wg_max_K", "T_wc_max_K", "u_max_ms",
                                          "fuel_margin_bar"]].round(1).to_string())
        print(d[d.error != ""][["liner", "layout", "gas_scale", "error"]].to_string())


if __name__ == "__main__":
    main(*sys.argv[1:2])
