# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E4 injector effective flow area (CdA) predicted from released geometry, against the E4 AEL hot-fire measurements.

Geometry (read from Injector 4.6 drawing 26P16212-0001-VT Rev A, 2026-07-27, page images checked; see
docs/models/injector-swirl.md for the reading and conflicts):
  stage 1 (LOx, inner):   nozzle/post bore D 6.48 mm (R_n 3.24), 2 tangential holes D 1.93 mm, inclined 30 deg
                          (sheet 3 sections F-F, G-G, detail E)
  stage 2 (IPA, outer):   nozzle bore D 11.79 mm (R_n 5.895), swirl chamber D 14.21, 3 tangential holes D 1.30 mm,
                          inclined 30 deg (sheet 14, detail Y, section ZZ); post OD 8.78 mm lies inside the gas core
  5 elements.  R_in = R_n - r_in (passage tangent to the nozzle wall): this reproduces the design swirl-cone angles of
  the E4 test document Table 2 (120.7, 147.1 deg) to within the table precision - see check below.
  Passage length l_in is NOT dimensioned: E4 code defaults lbar_in = 2 (inner), 3 (outer) are used; 1-4 r_in swept.
Conflict: the test document Table 2 lists LOX 2 x D1.3 and IPA 3 x D1.9, the drawing the opposite diameters; the
drawing is the released document and reproduces the design cone angles, the table is used as a sensitivity only.
Measured CdA: E4_hotfire_results.csv (CdA = mdot/sqrt(2 rho dP_inj), dP = manifold - chamber). Caveats (Test Report s7,
s10): Fire 1 IPA CdA inflated by a measured 15 % fuel leak (excluded); Fire 2 window includes the LOx surge (flagged);
Fire 3 LOx CdA stepped +14 % at ~6 s (window average used, flagged); LOx CdA also moves with LOx temperature
(+-3 %, Report s7); fuel CdA is 17 % under design in Fires 2-4 (Report s10, cause not established).
Roles: nothing fitted. Scored set = Fires 3 and 4, both circuits (n = 4); Fires 1 (LOx) and 2 listed, not scored.
"""
import csv
import pathlib
import sys

import numpy as np
from scipy.optimize import brentq

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.injector import swirl as sw  # noqa: E402
from bsep_sim.props import ipa_transport, oxygen  # noqa: E402

E4 = pathlib.Path(__file__).resolve().parents[2] / "BSEP-Engines/BSEP-Engine-4/Testing/AEL_R2S_2026_Engine_Data"
OUT = ROOT / "data" / "validation" / "injector_swirl_e4_cda.csv"
N_EL = 5

LOX = dict(R_n=6.48e-3 / 2, r_in=1.93e-3 / 2, n=2, tilt=30.0, lbar_in=2.0)
IPA = dict(R_n=11.79e-3 / 2, r_in=1.30e-3 / 2, n=3, tilt=30.0, lbar_in=3.0)
DESIGN_CONE = {"LOX": 120.7, "IPA": 147.1}   # E4 test document Table 2 (full angle, deg)
DESIGN_CDA = {"LOX": 22.6, "IPA": 17.1}      # mm2, Test Report Table 15 (from design flows at 15 bar)
FIRES = {"Fire 1": "106", "Fire 2": "107", "Fire 3": "110", "Fire 4": "111"}


def element(spec, lbar_in=None):
    r_in = spec["r_in"]
    return sw.SwirlGeometry(R_n=spec["R_n"], R_in=spec["R_n"] - r_in, r_in=r_in, n=spec["n"],
                            l_in=(lbar_in or spec["lbar_in"]) * r_in, tilt_deg=spec["tilt"])


def load():
    with open(E4 / "E4_hotfire_results.csv", encoding="utf-8") as f:
        return {r["test"]: r for r in csv.DictReader(f)}


def lox_viscosity(rho, p):
    T = brentq(lambda T: oxygen.state_Tp(T, p).rho - rho, 70.0, 150.0)
    return oxygen.state_Tp(T, p).mu, T


def run(write=True):
    res = load()
    out = []
    checks = {}
    for name, spec in (("LOX", LOX), ("IPA", IPA)):
        g = element(spec)
        r = sw.analyze(g, 1000.0, 1e6)
        checks[name] = dict(A=g.A, A_eff=g.A_eff, cone_inviscid=2 * r.half_angle_deg, cone_design=DESIGN_CONE[name])
    # alternative (test-document) diameters as a sensitivity on the geometry reading
    alt = {"LOX": dict(LOX, r_in=1.3e-3 / 2), "IPA": dict(IPA, r_in=1.9e-3 / 2)}
    for name in alt:
        g = element(alt[name])
        checks[name]["cone_testdoc_diameters"] = 2 * sw.analyze(g, 1000.0, 1e6).half_angle_deg
    for fire, tid in FIRES.items():
        row = res[tid]
        for circuit, spec, key in (("LOX", LOX, "ox"), ("IPA", IPA, "fuel")):
            dp = float(row[f"dP_{key}_inj"]) * 1e5
            cda_meas = float(row[f"CdA_{key}_mm2"])
            rho = float(row["rho_LOX"] if key == "ox" else row["rho_IPA"])
            if key == "ox":
                mu, Tf = lox_viscosity(rho, float(row["P_LOX_del"]) * 1e5)
            else:
                Tf = float(row["T_IPA_in"]) + 273.15
                mu = ipa_transport.viscosity_es(Tf, float(row["P_IPA_del"]) * 1e5)
            flag = {"Fire 1": "IPA: 15 % leak inflates CdA" if key == "fuel" else "LOx leak inside CdA scatter",
                    "Fire 2": "window includes LOx surge", "Fire 3": "LOx CdA +14 % step at ~6 s" if key == "ox" else "",
                    "Fire 4": ""}[fire]
            scored = fire in ("Fire 3", "Fire 4")
            inv = N_EL * sw.cda(sw.analyze(element(spec), rho, dp), element(spec)) * 1e6
            fr = {}
            for lb in (1.0, spec["lbar_in"], 4.0):
                g = element(spec, lb)
                fr[lb] = N_EL * sw.cda(sw.analyze(g, rho, dp, mu, model="friction"), g) * 1e6
            gd = element(spec)
            rr = sw.analyze(gd, rho, dp, mu, model="friction")
            out.append(dict(fire=fire, circuit=circuit, dP_bar=dp / 1e5, rho=rho, mu_mPas=mu * 1e3, T_K=Tf,
                            Re_in=rr.Re_in, CdA_meas_mm2=cda_meas, CdA_inviscid=inv,
                            CdA_friction=fr[spec["lbar_in"]], CdA_friction_lin1=fr[1.0], CdA_friction_lin4=fr[4.0],
                            resid_inviscid_pct=100 * (inv / cda_meas - 1),
                            resid_friction_pct=100 * (fr[spec["lbar_in"]] / cda_meas - 1),
                            half_angle_friction_deg=rr.half_angle_deg, scored=scored, flag=flag,
                            CdA_design_mm2=DESIGN_CDA[circuit]))
    if write:
        OUT.parent.mkdir(exist_ok=True)
        with open(OUT, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return out, checks


def stats(vals):
    v = np.array(vals)
    return dict(n=len(v), mean=float(v.mean()), min=float(v.min()), max=float(v.max()), aad=float(np.abs(v).mean()))


def main():
    out, checks = run()
    print("geometry check (design cone angles, E4 test document Table 2):")
    for k, v in checks.items():
        print(f"  {k}: A {v['A']:.3f}, A_eff {v['A_eff']:.3f}; inviscid full cone {v['cone_inviscid']:.1f} deg vs "
              f"design {v['cone_design']:.1f}; with test-document diameters {v['cone_testdoc_diameters']:.1f}")
    print(f"\n{'fire':7s}{'ckt':5s}{'dP bar':>8s}{'Re_in':>9s}{'meas':>7s}{'invisc':>8s}{'fric':>7s}{'(l=1..4)':>14s}"
          f"{'res_inv%':>9s}{'res_fr%':>8s} scored flag")
    for o in out:
        print(f"{o['fire']:7s}{o['circuit']:5s}{o['dP_bar']:8.1f}{o['Re_in']:9.0f}{o['CdA_meas_mm2']:7.1f}"
              f"{o['CdA_inviscid']:8.1f}{o['CdA_friction']:7.1f}  {o['CdA_friction_lin1']:5.1f}-{o['CdA_friction_lin4']:5.1f}"
              f"{o['resid_inviscid_pct']:9.1f}{o['resid_friction_pct']:8.1f} {str(o['scored']):6s}{o['flag']}")
    sc = [o for o in out if o["scored"]]
    print("\nscored set (Fires 3-4, both circuits):")
    print("  friction :", stats([o["resid_friction_pct"] for o in sc]))
    print("  inviscid :", stats([o["resid_inviscid_pct"] for o in sc]))
    for c in ("LOX", "IPA"):
        print(f"  {c} friction:", stats([o["resid_friction_pct"] for o in sc if o["circuit"] == c]))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
