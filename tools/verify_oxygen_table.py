# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify CoolProp's oxygen EOS (Schmidt-Wagner 1985) against Stewart, Jacobsen and Wagner 1991 Table 11.

Compares at the tabulated (T, p); rows whose printed density implies a pressure inconsistent with the
isobar header (OCR header misreads, saturation rows) are skipped and counted. u, h, s are compared after
removing one constant reference-state offset each (the median difference). The table's speed of sound is
truncated, not rounded, to 1 m/s (every CoolProp value lies 0 to 0.99 m/s above it), so w is checked
with that rule. Prints the fraction of values within 1.5 half-units of the last printed digit.
"""

import csv
import statistics
import sys
from pathlib import Path

import CoolProp.CoolProp as CP

ROOT = Path(__file__).resolve().parents[1]
COLS = {"rho": "rho_mol_dm3", "U": "U_J_mol", "H": "H_J_mol", "S": "S_J_molK", "Cv": "Cv_J_molK",
        "Cp": "Cp_J_molK", "w": "w_m_s"}


def _hd(calc, printed):
    dec = len(printed.split(".")[1]) if "." in printed else 0
    return abs(calc - float(printed)) / (0.5 * 10 ** -dec)


def _state(T, p, rho):
    st = CP.AbstractState("HEOS", "Oxygen")
    try:
        st.update(CP.PT_INPUTS, p, T)
        if abs(st.rhomolar() / rho - 1) > 0.2:
            raise ValueError
    except ValueError:
        st = CP.AbstractState("HEOS", "Oxygen")
        st.specify_phase(CP.iphase_liquid if rho > 13630 else CP.iphase_gas)
        st.update(CP.DmolarT_INPUTS, rho, T)
    return st


def run(path=ROOT / "data/extracted/props/stewart1991_O2_table11.csv"):
    rows = [r for r in csv.DictReader(l for l in open(path, encoding="utf-8") if not l.startswith("#"))]
    used, skipped, calc = [], 0, []
    for r in rows:
        T, p, rho = float(r["T_K"]), float(r["p_MPa"]) * 1e6, float(r["rho_mol_dm3"]) * 1e3
        chk = CP.AbstractState("HEOS", "Oxygen")
        chk.specify_phase(CP.iphase_liquid if rho > 13630 else CP.iphase_gas)
        try:
            chk.update(CP.DmolarT_INPUTS, rho, T)
            dpdrho = chk.first_partial_deriv(CP.iP, CP.iDmolar, CP.iT)
        except ValueError:
            skipped += 1
            continue
        drho = 0.5 * 10 ** -len(r["rho_mol_dm3"].split(".")[1]) * 1e3
        if abs(chk.p() - p) > 1.5 * drho * abs(dpdrho) + 1e-4 * p:
            skipped += 1
            continue
        st = _state(T, p, rho)
        used.append(r)
        calc.append({"rho": st.rhomolar() / 1e3, "U": st.umolar(), "H": st.hmolar(), "S": st.smolar(),
                     "Cv": st.cvmolar(), "Cp": st.cpmolar(), "w": st.speed_sound()})
    offsets = {k: statistics.median(c[k] - float(r[COLS[k]]) for c, r in zip(calc, used)) for k in "UHS"}
    frac = {}
    for k, col in COLS.items():
        ok = 0
        for c, r in zip(calc, used):
            if k == "w":
                d = c["w"] - float(r[col])
                ok += -0.05 <= d < 1.05
            else:
                ok += _hd(c[k] - offsets.get(k, 0.0), r[col]) <= 1.5
        frac[k] = ok / len(used)
    return {"rows": len(rows), "compared": len(used), "skipped": skipped, "offsets": offsets, "fraction": frac}


if __name__ == "__main__":
    out = run(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/extracted/props/stewart1991_O2_table11.csv")
    print(out)
