# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out validation of Bartz 1957 Eq 7 on the Aerojet LOX/ethanol and GOX/ethanol calorimeter data.

Data: NASA CR-171714 Vol II (Michel et al. 1983, NTRS 19840003250), water-cooled copper calorimeter, 9 circuits,
8.7 in L', tables extracted to data/extracted/hotgas/19840003250_*.csv. Never used to set any model input.

Pre-registered choices (fixed before any comparison was run, see docs/models/heat-gas-side.md):
- Geometry: A* = 2.20 in2 (text, PDF 116; consistent with the report's c*), D* = 1.674 in; throat radius of
  curvature 0.850 in read from the chamber drawing (Fig. 34 sheet 2; legibility poor, cross-checked by contour
  closure with the 1.700 in upstream radius, 30 deg cone and 2.160 in convergent length, which gives 0.87-0.89 in).
  Station area ratio = (circuit mean diameter as printed / D*)^2; C-2, C-1, D-1 subsonic branch, D-2, D-3
  supersonic; barrel circuits (R, A-3, A-2, A-1) at the contraction ratio, M from the subsonic branch.
- Operating point: measured Pc (injector-face tap), engine MR, total flow; G* = mdot / A*.
  c*_meas = Pc A* / mdot; T0 = Tc_CEA (c*_meas / c*_CEA)^2 (Bartz 1957 and Huzel & Huang practice).
- Gas: CEA2 (RocketCEA) built-in cards LOX (O2(L) 90.18 K) or GOX (O2 gas 298.15 K) with Ethanol (C2H5OH(L),
  -66370 cal/mol). Stagnation transport = CEA frozen chamber values (cp, mu, Pr); gamma = CEA chamber gamma_s.
- Wall: Twg = 1000 R, the source's own stated assumption (not measured).
- Model: Eq 7 with C = 0.026, omega = 0.6, q = h (T0 - Twg).
- Rows: no-film samples only. Film-cooled rows and GOX cold-propellant tests 141, 142 (propellant states
  outside the card set; liner damage reported at 141) are excluded.
- Scored region: nozzle circuits C-2, C-1, D-1, D-2, D-3. Barrel and resonator circuits reported, not scored.\nAdded after the first run showed a Pc trend (stratification only; nothing is adjusted): each run is flagged with the\nSP-8124 eq. 5b throat acceleration parameter (published threshold 3.3e-6, Re from G* D*/mu_throat, CEA frozen).
Variants reported for sensitivity only: C = 0.0225; q = h (Taw - Twg); T0 = Tc_CEA; CEA equilibrium cp and Pr.
"""
import csv
import math
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from rocketcea.cea_obj import CEA_Obj  # noqa: E402

from bsep_sim.heat import bartz  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
HG = ROOT / "data" / "extracted" / "hotgas"
OUT = ROOT / "data" / "validation" / "bartz_aerojet_ethanol_residuals.csv"

IN = 0.0254
LB = 0.45359237
PSI = 6894.757293168
BTU_IN2_S = 1055.05585262 / (IN * IN)     # W/m2 per Btu/(in2 s)
A_THROAT = 2.20 * IN * IN
D_THROAT = math.sqrt(4.0 * A_THROAT / math.pi)
R_CURV = 0.850 * IN
TWG = 1000.0 / 1.8
NOZZLE = ("C-2", "C-1", "D-1", "D-2", "D-3")
BRANCH = {"C-2": False, "C-1": False, "D-1": False, "D-2": True, "D-3": True}

_cea = {}


def cea(ox):
    if ox not in _cea:
        _cea[ox] = CEA_Obj(oxName=ox, fuelName="Ethanol")
    return _cea[ox]


def rows(name):
    with open(HG / name, encoding="utf-8") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def geometry():
    return {r["station"]: float(r["local_dia_in"]) * IN for r in rows("19840003250_station_geometry.csv")}


def gas(ox, pc_pa, mr):
    c = cea(ox)
    pc = pc_pa / PSI
    _, cstar_fts, tc_R = c.get_IvacCstrTc(Pc=pc, MR=mr, eps=4.0)
    _, gam = c.get_Chamber_MolWt_gamma(Pc=pc, MR=mr, eps=4.0)
    out = {"Tc": tc_R / 1.8, "cstar": cstar_fts * 0.3048, "gamma": gam}
    for tag, fz in (("fr", 1), ("eq", 0)):
        cp, mu, k, pr = c.get_Chamber_Transport(Pc=pc, MR=mr, eps=4.0, frozen=fz)
        out[tag] = (float(cp) * 4186.8, float(mu) * 1e-4, float(pr))
    out["mu_throat"] = float(c.get_Throat_Transport(Pc=pc, MR=mr, eps=4.0, frozen=1)[1]) * 1e-4
    return out


def predict(ox, pc_pa, mr, mdot, dia, station, C=bartz.C_BARTZ_1957, props="fr", driving="T0", cstar_corr=True):
    g = gas(ox, pc_pa, mr)
    cp, mu, pr = g[props]
    cstar_meas = pc_pa * A_THROAT / mdot
    t0 = g["Tc"] * (cstar_meas / g["cstar"]) ** 2 if cstar_corr else g["Tc"]
    eps = max((dia / D_THROAT) ** 2, 1.0)
    m = bartz.mach_from_area_ratio(eps, g["gamma"], BRANCH.get(station, False))
    h = bartz.h_gas(D_THROAT, R_CURV, mu, cp, pr, mdot / A_THROAT, eps, m, g["gamma"], TWG / t0, C=C)
    q = bartz.heat_flux(h, t0, TWG, m, g["gamma"], pr, driving=driving)
    re_t = mdot / A_THROAT * D_THROAT / g["mu_throat"]
    k_t = bartz.acceleration_parameter_throat(re_t, D_THROAT / 2, R_CURV, g["gamma"])
    return q, {"eps": eps, "M": m, "T0": t0, "eta_cstar": cstar_meas / g["cstar"], "h": h, "Re_t": re_t, "K_t": k_t}


def cases():
    """(dataset, run, ox, Pc [Pa], MR, mdot [kg/s], station, q_meas [W/m2])"""
    out = []
    for r in rows("19840003250_tableXIV_cont_ethanol_OFO_flux_Cg.csv"):
        if r["condition"] == "no film":
            out.append(("LOX/ethanol EDM OFO", r["run"], "LOX", float(r["Pc_psia"]) * PSI, float(r["MR"]),
                        float(r["Wt_lbm_s"]) * LB, r["station"], float(r["q_Btu_in2_s"]) * BTU_IN2_S))
    for r in rows("19840003250_tableXVI_ethanol_PAT_flux_Cg.csv"):
        if r["condition"] == "no film":
            out.append(("LOX/ethanol PAT platelet", r["run"], "LOX", float(r["Pc_psia"]) * PSI, float(r["MR"]),
                        float(r["Wt_lbm_s"]) * LB, r["station"], float(r["q_Btu_in2_s"]) * BTU_IN2_S))
    st = ("R", "A-3", "A-2", "A-1", "C-2", "C-1", "D-1", "D-2", "D-3")
    for r in rows("19840003250_tableXXI_GOX_ethanol_flux.csv"):
        if float(r["FFC_pct"]) != 0 or r["test"] in ("141", "142"):
            continue
        for s in st:
            key = "q_" + s.replace("-", "")
            out.append(("GOX/ethanol", r["test"], "GOX", float(r["Pc_psia"]) * PSI, float(r["MR_eng"]),
                        float(r["Wt_lbm_s"]) * LB, s, float(r[key]) * BTU_IN2_S))
    return out


VARIANTS = {
    "base": {},
    "C=0.0225": {"C": bartz.C_BARTZ_1965},
    "Taw driving": {"driving": "Taw"},
    "T0=Tc (no c* corr)": {"cstar_corr": False},
    "equilibrium cp, Pr": {"props": "eq"},
}


def run(write=True):
    geo = geometry()
    res = []
    for ds, run_id, ox, pc, mr, mdot, stn, qm in cases():
        rec = {"dataset": ds, "run": run_id, "Pc_bar": pc / 1e5, "MR": mr, "mdot": mdot, "station": stn,
               "region": "nozzle" if stn in NOZZLE else "barrel/head", "q_meas_MW_m2": qm / 1e6}
        for name, kw in VARIANTS.items():
            q, info = predict(ox, pc, mr, mdot, geo[stn], stn, **kw)
            rec[f"dev_{name}"] = q / qm - 1.0 if qm > 0 else float("nan")
            if name == "base":
                rec.update({"q_pred_MW_m2": q / 1e6, "eps": info["eps"], "M": info["M"], "T0_K": info["T0"],
                            "eta_cstar": info["eta_cstar"], "h_W_m2K": info["h"], "Re_throat": info["Re_t"],
                            "K_throat": info["K_t"],
                            "regime": "laminarising (K>=3.3e-6)" if info["K_t"] >= bartz.K_LAMINARISATION
                            else "turbulent (K<3.3e-6)"})
        res.append(rec)
    if write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with open(OUT, "w", encoding="utf-8", newline="") as f:
            f.write("# Bartz 1957 Eq 7 vs Aerojet CR-171714 calorimeter flux; dev = q_pred/q_meas - 1 "
                    "(nan where q_meas <= 0); generated by tools/validate_bartz_aerojet.py\n")
            w = csv.DictWriter(f, fieldnames=list(res[0].keys()))
            w.writeheader()
            for r in res:
                w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})
    return res


def stats(devs):
    d = np.array([x for x in devs if np.isfinite(x)])
    if d.size == 0:
        return 0, float("nan"), float("nan"), float("nan"), float("nan")
    return d.size, 100 * np.mean(np.abs(d)), 100 * np.mean(d), 100 * d.min(), 100 * d.max()


def summary(res, variant="base", by=("dataset", "region")):
    groups = {}
    for r in res:
        groups.setdefault(tuple(r[k] for k in by), []).append(r[f"dev_{variant}"])
    return {k: stats(v) for k, v in sorted(groups.items())}


if __name__ == "__main__":
    res = run()
    for v in VARIANTS:
        print(f"== variant: {v}   (n, AAD %, bias %, min %, max %)")
        for k, s in summary(res, v).items():
            print(f"  {' | '.join(k):45s} n={s[0]:3d} AAD={s[1]:6.1f} bias={s[2]:+6.1f} [{s[3]:+6.1f}, {s[4]:+6.1f}]")
    print("== base, by regime (SP-8124 throat acceleration criterion)")
    for k, s in summary(res, "base", ("dataset", "region", "regime")).items():
        print(f"  {' | '.join(k):70s} n={s[0]:3d} AAD={s[1]:6.1f} bias={s[2]:+6.1f} [{s[3]:+6.1f}, {s[4]:+6.1f}]")
    print("== base, nozzle, by station")
    for k, s in summary([r for r in res if r["region"] == "nozzle"], "base", ("dataset", "station")).items():
        print(f"  {' | '.join(k):45s} n={s[0]:3d} AAD={s[1]:6.1f} bias={s[2]:+6.1f} [{s[3]:+6.1f}, {s[4]:+6.1f}]")
