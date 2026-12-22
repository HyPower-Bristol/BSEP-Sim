# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out validation of bsep_sim.props.ipa_transport against data/extracted/props/ipa_transport_exp.csv.

Model inputs were fixed (ipa_transport docstring) before this comparison. Deviation = calc/exp - 1.
Also reports input-sensitivity variants (not selected on these results): dipole 1.60 D (NBS 10 second
entry) and 1.7 D (Reid et al. 1977), beta of the isomer 1-propanol (Chung 1984 Table III, 1/1.43),
and the model evaluated at the experimental density instead of the EOS density.
Writes data/validation/ipa_transport_residuals.csv.
"""
import csv
import dataclasses
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.props import ipa, ipa_transport as tr  # noqa: E402

VARIANTS = {
    "base": tr.FLUID,
    "dipole 1.60 D": dataclasses.replace(tr.FLUID, dipole=1.60),
    "dipole 1.7 D": dataclasses.replace(tr.FLUID, dipole=1.7),
    "beta 1-propanol": dataclasses.replace(tr.FLUID, beta=1 / 1.43),
}


def eos_density(r):
    T = r["T_K"]
    ext = not (ipa.T_MIN <= T <= ipa.T_MAX)
    if r["pressure"] in ("sat", "sat+He"):
        return ipa.saturation(T, allow_extrapolation=ext)[1]
    p = r["p_MPa"] * 1e6
    return ipa.density(T, p, phase="liquid", allow_extrapolation=ext or p > ipa.P_MAX)


def region(r):
    if r["pressure"] == "p" and r["p_MPa"] > ipa.P_MAX / 1e6:
        return "p > 50 MPa (EOS extrapolated)"
    if r["T_K"] < ipa.T_MIN:
        return "T < 280 K (EOS extrapolated)"
    return "EOS range"


def load():
    src = ROOT / "data/extracted/props/ipa_transport_exp.csv"
    rows = list(csv.DictReader(l for l in open(src, encoding="utf-8") if not l.startswith("#")))
    for r in rows:
        for k in ("T_K", "value_SI", "U_rel_pct"):
            r[k] = float(r[k])
        r["p_MPa"] = float(r["p_MPa"]) if r["p_MPa"] else None
        r["rho_exp_kg_m3"] = float(r["rho_exp_kg_m3"]) if r["rho_exp_kg_m3"] else None
    return rows


def run(write=True):
    out = []
    for r in load():
        rho = eos_density(r)
        rec = dict(r, rho_eos=rho * ipa.M, region=region(r))
        fn = tr.viscosity_Trho if r["property"] == "viscosity" else tr.conductivity_Trho
        for name, fl in VARIANTS.items():
            rec[f"dev_{name}"] = fn(r["T_K"], rho, fl) / r["value_SI"] - 1
        rec["dev_exp-density"] = (fn(r["T_K"], r["rho_exp_kg_m3"] / ipa.M, tr.FLUID) / r["value_SI"] - 1
                                  if r["rho_exp_kg_m3"] else float("nan"))
        out.append(rec)
    if write:
        (ROOT / "data/validation").mkdir(exist_ok=True)
        with open(ROOT / "data/validation/ipa_transport_residuals.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return out


def summary(res):
    groups = defaultdict(list)
    for r in res:
        groups[(r["property"], r["table"], r["region"])].append(r)
    rows = []
    for (prop, src, reg), g in sorted(groups.items()):
        dv = 100 * np.array([r["dev_base"] for r in g])
        U = np.array([r["U_rel_pct"] for r in g])
        T = [r["T_K"] for r in g]
        row = dict(property=prop, source=src, region=reg, n=len(g), T=f"{min(T):.0f}-{max(T):.0f}",
                   AAD=np.mean(abs(dv)), bias=np.mean(dv), MAD=dv[np.argmax(abs(dv))],
                   within_U=np.mean(abs(dv) <= U))
        for k in list(VARIANTS)[1:] + ["exp-density"]:
            v = np.array([r[f"dev_{k}"] for r in g])
            row[f"bias[{k}]"] = 100 * np.mean(v[np.isfinite(v)]) if np.isfinite(v).any() else float("nan")
        rows.append(row)
    return rows


if __name__ == "__main__":
    s = summary(run())
    keys = list(s[0])
    print(" | ".join(keys))
    for r in s:
        print(" | ".join(f"{r[k]:.2f}" if isinstance(r[k], float) else str(r[k]) for k in keys))
