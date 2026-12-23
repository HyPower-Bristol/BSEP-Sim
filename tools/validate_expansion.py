#!/usr/bin/env python3
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shifting and frozen expansion of CEA against Cantera, a separate solver with a separate property file (docs/models/thermochem-cea.md).
Cantera is not a dependency of the package. Two steps, which may use different Python environments:

    python tools/validate_expansion.py cea cases.json            with bsep_sim installed: runs CEA and writes the cases
    python tools/validate_expansion.py cantera cases.json        with Cantera installed: solves them again and writes
                                                                 data/validation/expansion_shifting_frozen.csv
"""
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/validation/expansion_shifting_frozen.csv"
# fuel, elements per mole, molar mass kg/mol, mixture ratios
FUELS = {"IPA": (dict(C=3, H=8, O=1), 60.09502e-3, (1.2, 1.6, 2.2)), "METHANE": (dict(C=1, H=4), 16.04246e-3, (2.6, 3.4)), "RP1": (dict(C=1, H=1.9423), 13.96742e-3, (2.0, 2.6))}
PC, EPS = (20e5, 40e5, 80e5), (4.0, 15.0, 60.0)
SPECIES = "H H2 H2O H2O2 HO2 O O2 O3 OH C CO CO2 CH CH2 CH3 CH4 HCO H2CO COOH C2H2 C2H4 C2H6".split()


def cea(path):
    sys.path.insert(0, str(ROOT))
    from bsep_sim.thermochem import cea as c
    rows = []
    for fuel, (_, _, ofs) in FUELS.items():
        for of in ofs:
            for pc in PC if of == ofs[0] else PC[1:2]:
                for eps in EPS:
                    r = dict(fuel=fuel, of=of, pc=pc, eps=eps)
                    for name, fz in (("shifting", False), ("frozen", True)):
                        p = c.performance(pc, of, eps, "chao_rossini_1965" if "chao_rossini_1965" in c.IPA_DFH_LIQ else sorted(c.IPA_DFH_LIQ)[0], frozen=fz, fuel=fuel, fuel_p=c.P_ATM)
                        r[name] = dict(isp_vac=p.isp_vac, cstar=p.cstar)
                    r.update(tc=p.tc, h_fuel=p.h_fuel_J_mol, h_ox=p.h_ox_J_mol)
                    rows.append(r)
    Path(path).write_text(json.dumps(rows), encoding="utf-8")


def cantera(path):
    import cantera as ct
    from scipy.optimize import brentq, minimize_scalar
    G0 = 9.80665
    have = {s.name: s for s in ct.Species.list_from_file("nasa_gas.yaml")}
    gas = ct.Solution(thermo="ideal-gas", species=[have[s] for s in SPECIES if s in have])
    rows, cache = [], {}
    for c in json.loads(Path(path).read_text(encoding="utf-8")):
        el, mf, _ = FUELS[c["fuel"]]
        k = (c["fuel"], c["of"], c["pc"])
        if k not in cache:
            n_f, n_o = 1.0 / (1 + c["of"]) / mf, c["of"] / (1 + c["of"]) / 31.9988e-3        # mol per kg of propellant
            b = dict(C=el.get("C", 0) * n_f, H=el.get("H", 0) * n_f, O=el.get("O", 0) * n_f + 2 * n_o)
            gas.TPX = 3000.0, c["pc"], {"C": b["C"], "H": b["H"], "O": b["O"]}
            gas.equilibrate("TP")                      # atoms to molecules, so that the enthalpy can be set
            gas.HP = n_f * c["h_fuel"] + n_o * c["h_ox"], c["pc"]
            gas.equilibrate("HP", rtol=1e-10)
            h0, s0, Y0, T0 = gas.h, gas.s, gas.Y.copy(), gas.T
            m = {}
            for name in ("shifting", "frozen"):
                def at(p, name=name):
                    gas.SPY = s0, p, Y0
                    if name == "shifting":
                        gas.equilibrate("SP", rtol=1e-10)
                    u = math.sqrt(max(2 * (h0 - gas.h), 0.0))
                    return u, gas.density
                flux = lambda p, at=at: (lambda q: q[0] * q[1])(at(p))
                r = minimize_scalar(lambda x: -flux(x * c["pc"]), bounds=(0.4, 0.75), method="bounded", options=dict(xatol=1e-7))
                m[name] = (at, flux, r.x, -r.fun)
            cache[k] = T0, m
        T0, m = cache[k]
        out = dict(fuel=c["fuel"], of=c["of"], pc_bar=c["pc"] / 1e5, eps=c["eps"], tc_cea=f"{c['tc']:.1f}", tc_cantera=f"{T0:.1f}")
        for name in ("shifting", "frozen"):
            at, flux, xt, Gt = m[name]
            p = brentq(lambda x: flux(math.exp(x)) - Gt / c["eps"], math.log(c["pc"] * 1e-6), math.log(c["pc"] * xt * 0.999), xtol=1e-10)
            u, _ = at(math.exp(p))
            isp = (u + math.exp(p) * c["eps"] / Gt) / G0
            out.update({f"isp_vac_{name}_cea": f"{c[name]['isp_vac']:.3f}", f"isp_vac_{name}_cantera": f"{isp:.3f}",
                        f"cstar_{name}_cea": f"{c[name]['cstar']:.2f}", f"cstar_{name}_cantera": f"{c['pc'] / Gt:.2f}"})
        rows.append(out)
    with open(OUT, "w", encoding="utf-8", newline="") as fh:
        fh.write(f"# CEA2 against Cantera {ct.__version__}, nasa_gas.yaml (NASA TM-4513 polynomials), same reactant enthalpies. s and m/s. Written by tools/validate_expansion.py\n")
        w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    f = lambda r, k: float(r[k + "_cantera"]) / float(r[k + "_cea"]) - 1
    for k in ("isp_vac_shifting", "isp_vac_frozen", "cstar_shifting", "cstar_frozen"):
        v = [f(r, k) for r in rows]
        print(k, f"mean {sum(v) / len(v):+.3%}, largest {max(v, key=abs):+.3%}")
    g = [(float(r["isp_vac_shifting_cantera"]) - float(r["isp_vac_frozen_cantera"])) - (float(r["isp_vac_shifting_cea"]) - float(r["isp_vac_frozen_cea"])) for r in rows]
    print("shifting less frozen: largest difference", max(g, key=abs), "s", len(rows), "cases")


if __name__ == "__main__":
    {"cea": cea, "cantera": cantera}[sys.argv[1]](sys.argv[2])
