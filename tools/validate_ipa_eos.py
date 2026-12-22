# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare bsep_sim.props.ipa with experimental 2-propanol data (NIST TRC ThermoML extract plus
hand-transcribed post-2009 densities in ipa_density_extra.csv).

Writes data/validation/ipa_eos_residuals.csv and prints per-source statistics. Role of each source:
- in_fit: used by Scalabrin and Stringari 2009 in their regression (Table 7/22): implementation check
  against the paper's own residual statistics;
- independent: published after the EOS (2009-05-13), never seen by it.
Points above 50 MPa or within 10 K and 50 % in density of the EOS critical point (508.52 K, 230.65 kg/m3) are reported separately
(outside stated validity), not dropped.
"""

import csv
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.props import ipa  # noqa: E402

IN_FIT = {"10.1016/j.jct.2008.12.014"}       # Stringari et al. 2008, paper Table 7 ref 56
EOS_PUBLISHED = 2009


def region(T, p_pa, rho=None):
    if p_pa is not None and p_pa > ipa.P_MAX:
        return "p>50MPa"
    if not (ipa.T_MIN <= T <= ipa.T_MAX):
        return "T outside 280-600 K"
    if rho is not None and abs(T - 508.52) < 10.0 and abs(rho / 230.65 - 1) < 0.5:
        return "near-critical"
    return "valid"


def main():
    warnings.simplefilter("ignore")
    rows = []
    for name in ("ipa_thermoml_pure.csv", "ipa_density_extra.csv"):
        src = ROOT / "data/extracted/props" / name
        rows += [r for r in csv.DictReader(l for l in open(src, encoding="utf-8") if not l.startswith("#"))]
    # experimental phase-transition temperature of each isochore (saturated-density rows of the same
    # source): Cv points at or below it are two-phase and are not comparable with a one-phase EOS
    t_sat = {(r["doi"], round(float(r["value"]), 2)): float(r["T_K"]) for r in rows
             if r["property"].startswith("Mass density") and "+" in r["phase"] and r["T_K"]}
    out = []
    for r in rows:
        prop, T = r["property"], r["T_K"]
        if not T:
            continue
        T = float(T)
        val = float(r["value"])
        U = float(r["U_expanded"]) if r["U_expanded"] else None
        role = "in_fit" if r["doi"] in IN_FIT else ("independent" if int(r["year"]) >= EOS_PUBLISHED else "unknown")
        if prop.startswith("Mass density") and r["p_kPa"] and r["phase"] == "Liquid":
            p = float(r["p_kPa"]) * 1e3
            calc = ipa.density(T, p, "liquid", allow_extrapolation=True) * ipa.M
            reg = region(T, p)
        elif prop.startswith("Molar heat capacity at constant pressure") and r["p_kPa"]:
            p = float(r["p_kPa"]) * 1e3
            calc = ipa.state_Tp(T, p, "liquid", allow_extrapolation=True).cp * ipa.M
            reg = region(T, p)
        elif prop.startswith("Molar heat capacity at constant volume") and r["rho_kg_m3"] \
                and r["phase"].startswith("Fluid"):
            rho = float(r["rho_kg_m3"])
            ts = t_sat.get((r["doi"], round(rho, 2)))
            if ts is None or T <= ts + 0.05:
                continue
            st = ipa.state_Trho(T, rho / ipa.M)
            calc = st.cv * ipa.M
            reg = region(T, st.p, rho)
            if st.p <= 0:
                reg = "EOS two-phase"
            p = st.p
        elif prop.startswith("Mass density") and "+" in r["phase"] and T < 507.0:
            _, rl, rv = ipa.saturation(T, allow_extrapolation=True)
            calc = (rl if val > 230.65 else rv) * ipa.M
            p = None
            reg = "saturation"
        else:
            continue
        dev = 100 * (calc - val) / val
        out.append({"doi": r["doi"], "year": r["year"], "role": role, "property": prop, "T_K": T,
                    "p_MPa": p / 1e6 if p is not None else "", "exp": val, "calc": calc, "dev_pct": dev,
                    "U_exp": U if U is not None else "",
                    "within_U": (abs(calc - val) <= U) if U is not None else "", "region": reg})
    dst = ROOT / "data/validation/ipa_eos_residuals.csv"
    with open(dst, "w", encoding="utf-8", newline="") as fh:
        fh.write("# bsep_sim.props.ipa (Scalabrin and Stringari 2009) vs NIST TRC ThermoML 2-propanol data; "
                 "tools/validate_ipa_eos.py. dev = 100 (calc - exp) / exp.\n")
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    groups = {}
    for o in out:
        groups.setdefault((o["doi"], o["role"], o["property"].split(",")[0], o["region"]), []).append(o)
    print(f"{'source':28} {'role':11} {'property':42} {'region':18} {'n':>4} {'AAD%':>7} {'bias%':>7} "
          f"{'MAD%':>7} {'in U':>6}")
    for k, g in sorted(groups.items()):
        d = [o["dev_pct"] for o in g]
        wu = [o["within_U"] for o in g if o["within_U"] != ""]
        frac = f"{sum(wu) / len(wu):.0%}" if wu else "n/a"
        print(f"{k[0]:28} {k[1]:11} {k[2]:42} {k[3]:18} {len(d):4d} {sum(map(abs, d)) / len(d):7.3f} "
              f"{sum(d) / len(d):7.3f} {max(map(abs, d)):7.3f} {frac:>6}")


if __name__ == "__main__":
    main()
