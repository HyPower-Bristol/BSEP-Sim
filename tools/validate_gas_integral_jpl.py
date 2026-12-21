# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out check of the integral boundary-layer gas-side model (bsep_sim.heat.gas_integral) against Back, Massier and Gier, JPL TR 32-415 (1965):
heated air in the water-cooled 30-15 conical nozzle, p_t 30-254 psia, T_to 1030/1500/2000 R, 21 plugs per run.

Same inputs and stations as the blind Bartz check (tools/validate_bartz_bmg.py, data/validation/bartz_bmg_TR32-415.csv): measured wall temperature,
air transport at (p_t, T_to) from CoolProp, the report's gamma per temperature class, G* = mdot / A* with A* = 2.552 in^2, 1-D isentropic edge flow
from the contour area ratio. What the integral march needs in addition is a starting layer and the wall-temperature history, and both are measured:
  * theta, phi at 1.25 in upstream of the nozzle inlet (Table B-1) for the runs that have them printed (theta and a non-zero phi);
  * runs with no cooled approach (l = 0) print phi = 'approximately 0': the source's own start is used (TR 32-415 Section VII, phi = 0.001 in at the inlet,
    heating beginning at the inlet), with theta carried from the traverse station to the inlet by dtheta/dx = Cf/2 over the 1.25 in cylinder;
  * the wall temperature is the plug thermocouple value at each plug (linear between plugs, first plug value upstream).
Method settings are the published ones fixed before the comparison: n = 0.1, adiabatic-wall property basis, Blasius skin friction, von Karman analogy.
Nothing is fitted. The sensitivities (n = 0, n = 0.25, film-temperature properties) are printed as the source's alternatives, not as selected values.
Runs without a printed boundary-layer traverse (no theta, phi) cannot be started without an assumption and are left out; separated-flow rows are excluded
as in the Bartz check. The authors' stated error in h: about +-8 % maximum in the throat region, up to +-21 % worst case (TR 32-415 p.28).

Writes data/validation/gas_integral_jpl_TR32-415.csv (per station) and prints the tables used in docs/models/heat-gas-integral.md.
Usage: PYTHONPATH=. python tools/validate_gas_integral_jpl.py
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from CoolProp.CoolProp import PropsSI

from bsep_sim.heat import bartz
from bsep_sim.heat import gas_integral as gi

D = ROOT / "data/extracted/hotgas"
IN, LB, R2K, PSI = 0.0254, 0.45359237, 5.0 / 9.0, 6894.757
BTU_S_IN2 = 1055.056 / IN ** 2
GAMMA = {1030: 1.380, 1500: 1.345, 2000: 1.328}
A_STAR = 2.552 * IN ** 2
R_STAR = 0.9015 * IN
RC = 1.800 * IN
R_I = 1.420 * IN
R_APP = 2.535 * IN
L = 5.925 * IN
Z_THROAT = 0.603 * L
Z_BL = -1.25 * IN          # boundary-layer traverse station upstream of the nozzle inlet plane (z = 0)
HALF_CONV, HALF_DIV = math.radians(30.0), math.radians(15.0)
PHI_L0 = 0.001 * IN        # source's energy thickness at the inlet for the uncooled-approach runs


def _printed_area_ratios():
    """(z [m], A/A*) from the printed plug table (Fig. 3) and the pressure-tap table (Table B-2)."""
    h = pd.read_csv(D / "back_massier_gier1965_TR32-415_heat_transfer.csv", comment="#")[["z_over_L", "A_over_Astar"]]
    w = pd.read_csv(D / "back_massier_gier1965_TR32-415_wall_pressure.csv", comment="#")[["z_over_L", "A_over_Astar"]]
    a = pd.concat([h, w]).dropna().drop_duplicates("z_over_L").sort_values("z_over_L")
    return a.z_over_L.values * L, a.A_over_Astar.values


def radius(z):
    """Analytic contour scaled by a smooth factor so that A/A* equals the printed value at every plug and tap (up to 3 % in the convergent)."""
    z = np.asarray(z, float)
    zp, ap = _printed_area_ratios()
    corr = np.sqrt(ap) * R_STAR / _radius_analytic(zp)
    return _radius_analytic(z) * np.interp(z, zp, corr)


def _radius_analytic(z):
    """30-15 nozzle: constant-radius approach, inlet arc r_i, 30 deg cone, throat arc r_c, 15 deg cone. z from the inlet plane [m]."""
    z = np.asarray(z, float)
    zc = Z_THROAT - RC * math.sin(HALF_CONV)                       # cone / throat-arc tangent point
    rc_ = R_STAR + RC * (1.0 - math.cos(HALF_CONV))
    # inlet arc centre (z0, R_APP - R_I) tangent to the 30 deg cone line r = rc_ + (zc - z) tan(30)
    k = math.tan(HALF_CONV)
    c = (rc_ + zc * k) - (R_APP - R_I)                              # line: r + k z = rc_ + zc k ; distance to centre = R_I
    z0 = (c - R_I * math.sqrt(1 + k * k)) / k
    zt = z0 + R_I * math.sin(HALF_CONV)                            # inlet arc / cone tangent point
    out = np.empty_like(z)
    for i, zz in np.ndenumerate(z):
        if zz <= z0:
            out[i] = R_APP
        elif zz < zt:
            out[i] = (R_APP - R_I) + math.sqrt(R_I ** 2 - (zz - z0) ** 2)
        elif zz <= zc:
            out[i] = rc_ + (zc - zz) * k
        elif zz <= Z_THROAT + RC * math.sin(HALF_DIV):
            out[i] = R_STAR + RC - math.sqrt(RC ** 2 - (zz - Z_THROAT) ** 2)
        else:
            zd = Z_THROAT + RC * math.sin(HALF_DIV)
            out[i] = R_STAR + RC * (1.0 - math.cos(HALF_DIV)) + (zz - zd) * math.tan(HALF_DIV)
    return out


def edge_arrays(z, gamma):
    r = radius(z)
    eps = np.maximum((r / R_STAR) ** 2, 1.0)
    mach = np.array([1.0 if e <= 1.0 + 1e-12 else bartz.mach_from_area_ratio(e, gamma, supersonic=zz > Z_THROAT) for e, zz in zip(eps, z)])
    return r, eps, mach


def run_case(run, runs_row, ht, n=gi.N_STANTON, cf_model="adiabatic"):
    """Integral-model heat flux at the plugs of one run. Returns a DataFrame (one row per scored plug) or None."""
    g = GAMMA[int(runs_row.Tt_class_R)]
    p0, T0 = runs_row.p_t_psia * PSI, runs_row.T_to_degR * R2K
    mu0, cp0 = PropsSI("V", "T", T0, "P", p0, "Air"), PropsSI("C", "T", T0, "P", p0, "Air")
    pr0 = PropsSI("PRANDTL", "T", T0, "P", p0, "Air")
    gstar = runs_row.mdot_lb_per_sec * LB / A_STAR
    st = ht[(ht.run == run) & (ht.separated == 0) & ht.T_w_degR.notna()].sort_values("z_over_L")
    if st.empty:
        return None
    zs = st.z_over_L.values * L
    tws = st.T_w_degR.values * R2K
    l0 = runs_row.cooled_approach_length_in == 0
    if l0:
        z_start = 0.0
    else:
        z_start = Z_BL
    z_end = zs.max()
    npt = 2 * 500 + 1
    z = np.linspace(z_start, z_end, npt)
    r, eps, mach = edge_arrays(z, g)
    rho_u = gstar / eps
    tw = np.interp(z, zs, tws)
    f0 = 1.0 + 0.5 * (g - 1.0) * mach[0] ** 2
    mu_e0 = mu0 * f0 ** (-gi.OMEGA)
    th0 = runs_row.theta_in * IN
    if l0:
        re0 = gstar / eps[0] * th0 / mu_e0
        th0 += 0.5 * gi.cf_flat(re0, 1.0) * 1.25 * IN             # growth over the cylinder between traverse station and inlet
        ph0 = PHI_L0
    else:
        ph0 = runs_row.phi_in * IN
        if not ph0 > 0:
            return None
    out = gi.march(z, r, mach, rho_u, tw, t0=T0, gamma=g, cp0=cp0, mu0=mu0, pr0=pr0, theta0=th0, phi0=ph0, n=n, cf_model=cf_model)
    rows = []
    for _, s in st.iterrows():
        if not (s.q_w_BTU_per_sec_in2 == s.q_w_BTU_per_sec_in2):
            continue
        zz = s.z_over_L * L
        h = float(np.interp(zz, z, out["h"]))
        taw = float(np.interp(zz, z, out["t_aw"]))
        q = h * (taw - s.T_w_degR * R2K)
        rows.append(dict(run=run, plug=s.plug, z_over_L=s.z_over_L, q_meas=s.q_w_BTU_per_sec_in2 * BTU_S_IN2, q_int=q,
                         re_theta=float(np.interp(zz, z, out["re_theta"])), phi_over_theta=float(np.interp(zz, z, out["phi"] / out["theta"])),
                         H=float(np.interp(zz, z, out["H"])), clipped=out["clipped"]))
    return pd.DataFrame(rows)


def region(z):
    return "convergent" if z < 0.543 else ("throat" if z <= 0.643 else "divergent")


def build(n=gi.N_STANTON, cf_model="adiabatic"):
    runs = pd.read_csv(D / "back_massier_gier1965_TR32-415_runs.csv", comment="#")
    ht = pd.read_csv(D / "back_massier_gier1965_TR32-415_heat_transfer.csv", comment="#")
    bz = pd.read_csv(ROOT / "data/validation/bartz_bmg_TR32-415.csv")[["run", "plug", "p_t_psia", "l_in", "Tt_class_R", "q_pred"]].rename(columns={"q_pred": "q_bartz"})
    out = []
    for _, rr in runs.iterrows():
        if not rr.theta_in == rr.theta_in:
            continue                                    # no printed traverse
        d = run_case(rr.run, rr, ht, n, cf_model)
        if d is not None and len(d):
            out.append(d)
    df = pd.concat(out).merge(bz, on=["run", "plug"], how="inner")
    df["region"] = df.z_over_L.map(region)
    df["group"] = np.where(df.l_in == 0, "uncooled approach (phi0 = 0.001 in)", "cooled approach (theta, phi measured)")
    df["ratio_int"] = df.q_int / df.q_meas
    df["ratio_bartz"] = df.q_bartz / df.q_meas
    df["ae_int"] = (df.ratio_int - 1.0).abs() * 100
    df["ae_bartz"] = (df.ratio_bartz - 1.0).abs() * 100
    df["p_band"] = pd.cut(df.p_t_psia, [0, 75, 150, 300], labels=["<75 psia", "75-150", ">150"])
    return df


def summarise(df, by, label=None):
    g = df.groupby(by, observed=True)
    s = g.agg(n=("run", "size"), mae_int=("ae_int", "mean"), mae_bartz=("ae_bartz", "mean"),
              med_int=("ratio_int", "median"), med_bartz=("ratio_bartz", "median"))
    return s


def main():
    pd.set_option("display.width", 200)
    z = np.array([0.133, 0.276, 0.385, 0.469, 0.512, 0.603, 0.75, 0.905]) * L
    ra, rc = _radius_analytic(z), radius(z)
    print("geometry (z/L, A/A* analytic contour, A/A* used):", [(round(a / L, 3), round((b / R_STAR) ** 2, 3), round((c / R_STAR) ** 2, 3)) for a, b, c in zip(z, ra, rc)])
    df = build()
    df.to_csv(ROOT / "data/validation/gas_integral_jpl_TR32-415.csv", index=False)
    cl = df.groupby("run").clipped.first()
    print(f"\n{len(df)} stations, {df.run.nunique()} runs; shape lookups clipped (phi/theta outside the table) in runs: {dict(cl[cl > 0])}")
    print("\nALL\n", summarise(df.assign(all="all"), "all").round(3).to_string())
    print("\nBY REGION\n", summarise(df, "region").round(3).to_string())
    print("\nBY REGION x P BAND\n", summarise(df, ["p_band", "region"]).round(3).to_string())
    print("\nBY GROUP\n", summarise(df, "group").round(3).to_string())
    print("\nBY GROUP x REGION\n", summarise(df, ["group", "region"]).round(3).to_string())
    print("\nBY T0 CLASS\n", summarise(df, "Tt_class_R").round(3).to_string())
    alt = {}
    for lab, kw in (("n = 0", dict(n=0.0)), ("n = 0.25", dict(n=0.25)), ("film-temperature properties", dict(cf_model="film"))):
        d2 = build(**kw)
        alt[lab] = d2
        s = summarise(d2.assign(all="all"), "all")
        sr = summarise(d2, "region")
        print(f"\nALTERNATIVE {lab} (not selected): MAE {s.mae_int.iloc[0]:.1f} % (Bartz {s.mae_bartz.iloc[0]:.1f} %); by region MAE",
              {k: round(v, 1) for k, v in sr.mae_int.items()}, "median ratio", {k: round(v, 3) for k, v in sr.med_int.items()})
    # per-run convergent ratios for the laminarisation question
    cv = df[df.region == "convergent"]
    pr = cv.groupby(["p_t_psia", "run"]).agg(n=("run", "size"), int_med=("ratio_int", "median"), bartz_med=("ratio_bartz", "median"),
                                          re_theta_min=("re_theta", "min")).reset_index().sort_values("p_t_psia")
    print("\nCONVERGENT BY RUN\n", pr.round(3).to_string(index=False))
    return df


if __name__ == "__main__":
    main()
