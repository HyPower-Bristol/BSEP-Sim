# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Score the throat discharge-coefficient model (corrected toroidal inviscid series, optionally minus the Tang-Fenn
laminar viscous deficit) against measured Cd. Nothing is tuned; every constant is the published one.

PRE-REGISTRATION (written before the combined model was run, 2026-12-12)
Sets:
  DECLARED: cases A, B, C of data/extracted/nozzle/cd_model_comparison_measured.csv (primary_gamma = 1 rows): Cuffel 1969
    R 0.625 (0.985, no stated uncertainty), Back 1965 R 2.0 (0.9868) and R 0.625 (0.9807), stated mass-flow accuracy
    +-1 percent. Sonic Reynolds numbers are the extractor-computed ones in that file (not printed in the papers); for
    B and C (range 1.2e6-2.9e6) the arithmetic mean is used. Cases A and C are the same nozzle shape, not independent.
  SUPPLEMENTARY (added by this module, rule fixed here): Szaniszlo NASA TN D-7848 Figs 4-5 continuous-curvature nozzle, N2,
    R = 2.29, text-stated Cd 0.989 (Re 6e5) and 0.991 (Re 8e6) plus three digitised points; stated RSS +-0.25 percent.
    Reynolds number is defined there with plenum viscosity: Re*_D(sonic) = Re (g+1)/2 (viscosity proportional to T,
    the Tang-Fenn assumption). Not a circular-arc throat (R varies along the wall): scored as supplementary only.
  VISCOUS (Tang-Fenn): 57 digitised points of Figs 3-8, Re* 2e3-3.4e4, R 0.709-2.18, gamma 1.4 and 1.67, stated maximum
    error +-1 percent (room temperature, Re* >= 1e4), +-2 percent (below), +-3.6 percent (heated, R = 0.709).
Models: inviscid = cd_inviscid_toroidal; combined = inviscid - Tang-Fenn Eq (1) deficit (extrapolated above Re* 3.4e4 for
DECLARED and SUPPLEMENTARY, which is a test of that extrapolation); viscous-only = 1 - Eq (1) deficit (the authors' own model);
printed KL Eq 14 alone. Metric: pred - meas (absolute Cd). Fraction of rows within the stated measurement uncertainty.
"""
import csv
import pathlib
import re as re_mod
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.nozzle import discharge as d  # noqa: E402

NOZ = ROOT / "data" / "extracted" / "nozzle"


RE_NUM = r"[0-9.]+e[+-]?[0-9]+"


def declared():
    out = []
    rd = csv.DictReader(l for l in open(NOZ / "cd_model_comparison_measured.csv", encoding="utf-8") if not l.startswith("#"))
    for r in rd:
        if r["case"] not in ("A", "B", "C") or r["primary_gamma"] != "1":
            continue
        re = [float(x) for x in re_mod.findall(RE_NUM, r["Re_throat"])]
        unc = r["cd_measured_uncertainty_stated"]
        out.append(dict(set="declared", id=r["case"], R=float(r["R_rc_over_rth"]), gamma=float(r["gamma"]),
                        re_sonic=float(np.mean(re)), cd=float(r["cd_measured"]),
                        unc=0.01 if "0.01" in unc else None))
    return out


def supplementary():
    pts = [(6e5, 0.989, "text"), (8e6, 0.991, "text"), (1.1e6, 0.9886, "figure"), (1.9e6, 0.9886, "figure"), (3.7e6, 0.9894, "figure")]
    return [dict(set="supplementary", id=f"Szaniszlo {k} Re0={re:.1e}", R=2.29, gamma=1.4, re_sonic=re * 1.2, cd=cd,
                 unc=0.0025) for re, cd, k in pts]


def tang_fenn():
    out = []
    rd = csv.DictReader(l for l in open(NOZ / "tang_fenn1978_Fig3-8_cd_vs_Re_figure_digitised.csv", encoding="utf-8") if not l.startswith("#"))
    for r in rd:
        re = float(r["Re_star_D_figure_digitised"])
        heated = float(r["T0_K"]) > 400
        out.append(dict(set="tang_fenn", id=f"{r['figure']} {r['gas']} {r['marker']}", R=float(r["R_rc_over_rt"]),
                        gamma=float(r["gamma"]), re_star=re, cd=float(r["cd_measured_figure_digitised"]),
                        unc=0.036 if heated else (0.01 if re >= 1e4 else 0.02)))
    return out


def evaluate(c):
    g, R = c["gamma"], c["R"]
    inv = d.cd_inviscid_toroidal(R, g)
    rs = c.get("re_star") or d.reynolds_star(c["re_sonic"], R)
    vd = d.viscous_deficit_tang_fenn(rs, g, allow_extrapolation=True)
    forms = d.cd_inviscid_forms(R, g)
    return dict(c, re_star=rs, cd_inviscid=inv, viscous_deficit=vd, cd_combined=inv - vd, cd_viscous_only=1 - vd,
                cd_kl14=forms["kl1969_eq14"], cd_hall92=forms["hall1962_eq92"], cd_kl13=forms["kl1969_eq13"],
                status=d.cd_throat(R, g, c["re_sonic"] if "re_sonic" in c else None, True).status if "re_sonic" in c
                else d.cd_throat(R, g).status)


def stats(rows, key):
    r = np.array([x[key] - x["cd"] for x in rows])
    w = [abs(x[key] - x["cd"]) <= x["unc"] for x in rows if x["unc"]]
    return dict(n=len(r), aad=np.mean(np.abs(r)), bias=np.mean(r), lo=r.min(), hi=r.max(),
                within=(sum(w), len(w)))


def run(write=True):
    allc = declared() + supplementary() + tang_fenn()
    below = [c for c in allc if c.get("re_star", 1e9) < d.RE_STAR_MIN]
    rows = [evaluate(c) for c in allc if c not in below]
    run.excluded_below_re200 = len(below)
    if write:
        with open(ROOT / "data" / "validation" / "nozzle_discharge_residuals.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    return rows


if __name__ == "__main__":
    rows = run()
    print("excluded (Re* < 200, outside Eq 1 validity):", run.excluded_below_re200)
    keys = ("cd_inviscid", "cd_combined", "cd_viscous_only", "cd_kl14", "cd_hall92", "cd_kl13")
    groups = {"declared": lambda r: r["set"] == "declared", "supplementary": lambda r: r["set"] == "supplementary",
              "TF all": lambda r: r["set"] == "tang_fenn",
              "TF R<0.95": lambda r: r["set"] == "tang_fenn" and r["R"] < 0.95,
              "TF 0.95<=R<1.5": lambda r: r["set"] == "tang_fenn" and 0.95 <= r["R"] < 1.5,
              "TF R>=2": lambda r: r["set"] == "tang_fenn" and r["R"] >= 2.0,
              "TF Re*>=1e4": lambda r: r["set"] == "tang_fenn" and r["re_star"] >= 1e4,
              "TF Re*<1e4": lambda r: r["set"] == "tang_fenn" and r["re_star"] < 1e4}
    for gname, sel in groups.items():
        sub = [r for r in rows if sel(r)]
        print(gname, "n=%d" % len(sub))
        for k in keys:
            s = stats(sub, k)
            print("   %-16s AAD %.4f bias %+.4f range [%+.4f, %+.4f] within stated %d/%d" % ((k, s["aad"], s["bias"], s["lo"], s["hi"]) + s["within"]))
    for r in rows:
        if r["set"] != "tang_fenn":
            print(r["set"], r["id"], "R", r["R"], "g", r["gamma"], "Re* %.2e" % r["re_star"], "meas %.4f inv %.4f comb %.4f (visc %.4f) KL14 %.4f" % (r["cd"], r["cd_inviscid"], r["cd_combined"], r["viscous_deficit"], r["cd_kl14"]))
