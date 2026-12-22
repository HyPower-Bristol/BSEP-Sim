# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Swirl-element hydraulics against the Kenny et al. 2008 cold-flow data (NTRS 20090001890), held out.

Hardware (slide 11 table + slide 8 sketch): tangential orifice D 1.58 mm (r_in 0.79), orifice-to-centreline radius
1.55 mm (R_in), vortex chamber D 3.35 mm, nozzle D 2.08 mm (R_n 1.04), orifice length 3.73 mm, nozzle length 16.05 mm.
The number of tangential orifices is NOT in the table. Slide 8 (image checked) shows three inlets in the C-C section
(n = 3); n = 2 is reported as a sensitivity. Fluid: water at "room temperature" (not stated; 20 C assumed, CoolProp);
back pressure GN2 0.10-4.83 MPa; mdot 0.09 kg/s.

Roles (fixed before running): the model has no free parameters. Verification: reproduce Kenny's published *Bazarov*
design numbers (Cd 0.463, film 0.43 mm, dP 1.72 MPa) for the same hardware. Validation (held out): measured Cd, dP and
spray angle at 0.10 MPa and the pressure trends (figs 16, 17, 21 of the slides, digitised).
Spray 'angle': Kenny's slide-4 sketch draws theta between the two sheet edges (FULL cone angle), compared with twice
the model half-angles (free-surface formula and the Yoon & Ahn 2018 Eq 8 exit angle).
"""
import csv
import pathlib
import sys

import CoolProp.CoolProp as CP
from scipy.optimize import brentq

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.injector import swirl as sw  # noqa: E402

D = ROOT / "data" / "extracted" / "injector"
OUT = ROOT / "data" / "validation" / "injector_swirl_kenny_residuals.csv"
MDOT = 0.09


def rd(name):
    with open(D / name, encoding="utf-8") as f:
        return [r for r in csv.DictReader(l for l in f if not l.startswith("#"))]


def water(T=293.15, p=0.1e6):
    return CP.PropsSI("D", "T", T, "P", p, "Water"), CP.PropsSI("V", "T", T, "P", p, "Water")


def geom(n):
    return sw.SwirlGeometry(R_n=1.04e-3, R_in=1.55e-3, r_in=0.79e-3, n=n, l_in=3.73e-3, l_n=16.05e-3, R_vc=1.675e-3)


def design_dp(g, rho, mu, model):
    """Pressure drop that delivers 0.09 kg/s."""
    f = lambda dp: sw.analyze(g, rho, dp, mu, model=model).mdot - MDOT
    return brentq(f, 1e5, 2e7, xtol=1e-3)


def run(write=True):
    rho, mu = water()
    out = {"rho": rho, "mu": mu, "verification": {}, "validation": [], "trend": []}
    # ---- verification: published Bazarov design numbers
    pub = {k: float(v) for k, v in zip(("Cd", "film_mm", "dP_MPa", "angle"), (0.463, 0.43, 1.72, 49.0))}
    for n in (3, 2):
        g = geom(n)
        for model in ("inviscid", "friction"):
            dp = design_dp(g, rho, mu, model)
            r = sw.analyze(g, rho, dp, mu, model=model)
            out["verification"][(n, model)] = dict(A=g.A, dP_MPa=dp / 1e6, Cd=r.Cd, film_mm=r.film_thickness * 1e3,
                                                   angle=2 * r.half_angle_deg, angle_exit=2 * r.half_angle_exit_deg,
                                                   phi=r.phi)
    out["published_bazarov"] = pub
    # ---- validation: measured at 0.10 MPa and the pressure trend
    cd = rd("20090001890_fig17_cd_dp_vs_backpressure.csv")
    ang = {float(r["Pc_MPa"]): float(r["theta_deg"]) for r in rd("20090001890_fig21_spray_angle_vs_pc.csv")}
    fth = {float(r["Pc_MPa"]): float(r["h_over_h_at_0p10MPa"]) for r in rd("20090001890_fig16_film_thickness_vs_pc.csv")}
    rows = []
    for n in (3, 2):
        g = geom(n)
        for model in ("inviscid", "friction"):
            r0 = sw.analyze(g, water(p=0.1e6)[0], float(cd[0]["injector_dP_MPa"]) * 1e6, mu, model=model)
            h0 = r0.film_thickness
            for row in cd:
                pc = float(row["Pc_MPa"])
                rho_w, mu_w = water(p=max(pc, 0.1) * 1e6)
                dp = float(row["injector_dP_MPa"]) * 1e6
                r = sw.analyze(g, rho_w, dp, mu_w, model=model, p_back=pc * 1e6)
                # measured Cd uses the slide-17 definition at the measured dP and mdot (0.09); the model Cd is at the same dP
                rows.append(dict(n=n, model=model, Pc_MPa=pc, Cd_meas=float(row["Cd"]), Cd_model=r.Cd,
                                 Cd_resid_pct=100 * (r.Cd / float(row["Cd"]) - 1),
                                 angle_meas=ang.get(pc, float("nan")), angle_model=2 * r.half_angle_deg,
                                 angle_resid_deg=2 * r.half_angle_deg - ang.get(pc, float("nan")),
                                 angle_exit_model=2 * r.half_angle_exit_deg,
                                 angle_exit_resid_deg=2 * r.half_angle_exit_deg - ang.get(pc, float("nan")),
                                 film_ratio_meas=fth.get(pc, float("nan")), film_ratio_model=r.film_thickness / h0,
                                 dP_MPa=dp / 1e6, mdot_model=r.mdot))
    out["rows"] = rows
    if write:
        OUT.parent.mkdir(exist_ok=True)
        with open(OUT, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    return out


def main():
    o = run()
    print(f"water 293.15 K: rho {o['rho']:.1f}, mu {o['mu']*1e3:.3f} mPa s")
    print("published Bazarov (Kenny slide 11): Cd 0.463, film 0.43 mm, dP 1.72 MPa, free-cone angle 49 deg")
    for (n, m), v in o["verification"].items():
        print(f"verification n={n} {m:8s}: A {v['A']:.3f} phi {v['phi']:.3f} Cd {v['Cd']:.4f} film {v['film_mm']:.3f} mm "
              f"dP(0.09 kg/s) {v['dP_MPa']:.2f} MPa full angle {v['angle']:.1f} (exit Eq 8 {v['angle_exit']:.1f})")
    print("\nvalidation at 0.10 MPa (measured dP 2.443 MPa, Cd 0.3798, theta 53.6 deg):")
    for r in o["rows"]:
        if r["Pc_MPa"] == 0.10 or r["Pc_MPa"] == 4.82:
            print(f"  n={r['n']} {r['model']:8s} Pc {r['Pc_MPa']:.2f}: Cd model {r['Cd_model']:.4f} "
                  f"({r['Cd_resid_pct']:+.1f} %), angle {r['angle_model']:.1f} vs {r['angle_meas']:.1f} "
                  f"({r['angle_resid_deg']:+.1f}; exit Eq 8 {r['angle_exit_model']:.1f}, {r['angle_exit_resid_deg']:+.1f}), film ratio model {r['film_ratio_model']:.3f} vs {r['film_ratio_meas']:.3f}")
    print("\nwrote", OUT)


if __name__ == "__main__":
    main()
