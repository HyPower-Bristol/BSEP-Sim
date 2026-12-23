# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Second equilibrium solver for the propellant pairs and for fuel with water (docs/verification/equilibrium-second-opinion.md, which holds the plan and the limits).

    python tools/check_equilibrium.py            writes data/verification/equilibrium_pairs.csv and equilibrium_water.csv

Gibbs energy minimised with element potentials, thermodynamic data of GRI-Mech 3.0 (NASA polynomials of its thermo30.dat), ideal gas mixture. Nothing of CEA is used here."""
import csv
import math
import re
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, minimize_scalar

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.thermochem import cea  # noqa: E402

R = 8.314462618
P0 = 101325.0                                    # reference pressure of the polynomials
MASS = dict(C=12.011e-3, H=1.00794e-3, O=15.9994e-3, N=14.0067e-3)
SPECIES = ("H2", "H", "O", "O2", "OH", "H2O", "HO2", "H2O2", "CO", "CO2", "CH4", "N2", "N", "NO", "NO2", "N2O")
OUT = ROOT / "data/verification"
CSTAR, TC, OF, CHANGE = 0.005, 0.01, 0.1, 0.002          # limits of the page
WATER, WATER_OF, WATER_PC = (0.0, 0.05, 0.10, 0.15, 0.30), 1.2, 40e5


def polynomials():
    """{species: (elements, T_mid, low 7, high 7)}"""
    L = (ROOT / "bsep_sim/tables/gri-mech30/thermo30.dat").read_text(encoding="utf-8").splitlines()
    out = {}
    for i, l in enumerate(L):
        name = l[:18].split()[0] if l[:18].split() else ""
        if len(l) >= 80 and l[79] == "1" and name in SPECIES and name not in out:
            el = {m[0].strip(): int(float(m[1])) for m in re.findall(r"([A-Z][A-Z ]) *(\d+)", l[24:44]) if int(float(m[1]))}
            c = [float(l2[15 * k:15 * k + 15]) for l2, n in zip(L[i + 1:i + 4], (5, 5, 4)) for k in range(n)]
            out[name] = (el, float(l[65:73]), c[7:], c[:7])
    return out


POLY = polynomials()
NAMES = [s for s in SPECIES if s in POLY]


def props(T):
    """(h/RT, s/R at the reference pressure) of every species."""
    h, s = [], []
    for n in NAMES:
        _, mid, lo, hi = POLY[n]
        a = lo if T < mid else hi
        h.append(a[0] + a[1] * T / 2 + a[2] * T ** 2 / 3 + a[3] * T ** 3 / 4 + a[4] * T ** 4 / 5 + a[5] / T)
        s.append(a[0] * math.log(T) + a[1] * T + a[2] * T ** 2 / 2 + a[3] * T ** 3 / 3 + a[4] * T ** 4 / 4 + a[6])
    return np.array(h), np.array(s)


class Mix:
    """Equilibrium gas of 1 kg with the element amounts b [mol]."""

    def __init__(self, b):
        self.el = [e for e in b if b[e] > 0]
        self.b = np.array([b[e] for e in self.el])
        self.use = [i for i, n in enumerate(NAMES) if set(POLY[n][0]) <= set(self.el)]
        self.A = np.array([[POLY[NAMES[i]][0].get(e, 0) for e in self.el] for i in self.use], float)
        self.x = None

    def at(self, T, p):
        """(mol of each species, h [J/kg], s [J/(kg K)], density) at T and p. Newton steps on the element potentials and the logarithm of the total amount."""
        h, s = (v[self.use] for v in props(T))
        g = h - s + math.log(p / P0)
        if self.x is None:                                                    # start: least squares for a plain guess of the main species
            n0 = np.full(len(g), 1e-3)
            for k in ("H2O", "CO", "CO2", "N2", "H2"):
                if k in NAMES and NAMES.index(k) in self.use:
                    n0[self.use.index(NAMES.index(k))] = 0.2
            n0 *= self.b.sum() / (self.A.T @ n0).sum()
            self.x = np.append(np.linalg.lstsq(self.A * np.sqrt(n0)[:, None], (g + np.log(n0 / n0.sum())) * np.sqrt(n0), rcond=None)[0], math.log(n0.sum()))
        x = self.x.copy()
        for _ in range(400):
            n = np.exp(np.clip(self.A @ x[:-1] - g + x[-1], -300, 50))
            r = np.append(self.A.T @ n - self.b, n.sum() - math.exp(x[-1]))
            if np.abs(r).max() < 1e-12 * self.b.max():
                break
            J = np.block([[self.A.T @ (n[:, None] * self.A), (self.A.T @ n)[:, None]], [(self.A.T @ n)[None], np.array([[n.sum() - math.exp(x[-1])]])]])
            d = np.linalg.solve(J, -r)
            x += d * min(1.0, 1.0 / max(np.abs(d).max(), 1e-30))
        else:
            raise RuntimeError(f"no equilibrium at {T:.0f} K")
        self.x = x
        N = n.sum()
        with np.errstate(divide="ignore"):
            mixing = np.where(n > 0, n * np.log(np.maximum(n, 1e-300) / N * p / P0), 0.0).sum()
        return n, R * T * (n @ h), R * (n @ s - mixing), p / (N * R * T)


def chamber(b, h, p):
    """(Mix, T, entropy, molar mass) of the chamber: 1 kg with the enthalpy h [J/kg]."""
    m = Mix(b)
    T = brentq(lambda T: m.at(T, p)[1] - h, 1200.0, 4500.0, xtol=1e-6)
    n, _, s, _ = m.at(T, p)
    return m, T, s, 1.0 / n.sum()


def cstar(b, h, p):
    """(c* [m/s], T [K]) with the composition in equilibrium down to the throat."""
    m, Tc, s, _ = chamber(b, h, p)

    def flow(ratio):
        q = ratio * p
        T = brentq(lambda T: m.at(T, q)[2] - s, 0.6 * Tc, Tc, xtol=1e-7)
        _, ht, _, rho = m.at(T, q)
        return rho * math.sqrt(2.0 * max(h - ht, 0.0))
    k = minimize_scalar(lambda r: -flow(r), bounds=(0.45, 0.70), method="bounded", options=dict(xatol=1e-6))
    return p / -k.fun, Tc


FUELS = dict(IPA=dict(C=3, H=8, O=1), ETHANOL=dict(C=2, H=6, O=1), METHANE=dict(C=1, H=4), RP1=dict(C=1, H=1.9423))


def reactants(ox, fuel, of, T_f=293.15, T_ox=None, water=0.0, p=0.101325e6):
    """(element amounts [mol/kg], enthalpy [J/kg]) of the mixture. The enthalpies of the liquids are inputs of both solvers."""
    mass = lambda f: sum(MASS[e] * v for e, v in f.items())          # noqa: E731
    hf = dict(IPA=lambda: cea.ipa_card_enthalpy("chao_rossini_1965", T_f, p), ETHANOL=lambda: cea.ethanol_card_enthalpy(T_f, p), METHANE=lambda: cea.methane_card_enthalpy(T_f, p),
              RP1=lambda: cea.rp1_card_enthalpy(T_f))[fuel]()
    parts = [((1 - water) / (1 + of), FUELS[fuel], hf)]
    if water:
        parts.append((water / (1 + of), dict(H=2, O=1), cea.water_card_enthalpy(T_f, p)))
    parts.append((of / (1 + of), dict(O=2), cea.lox_card_enthalpy(T_ox)) if ox == "LOX" else (of / (1 + of), dict(N=2, O=1), cea.n2o_card_enthalpy(T_ox, None)))
    b, h = {}, 0.0
    for y, f, hm in parts:
        n = y / mass(f)
        h += n * hm
        for e, v in f.items():
            b[e] = b.get(e, 0.0) + n * v
    return b, h


def best(f, lo, hi):
    return minimize_scalar(lambda x: -f(x), bounds=(lo, hi), method="bounded", options=dict(xatol=1e-3)).x


def pairs():
    """Rows for the pairs of `bsep propellants` at its own conditions."""
    from bsep_sim.optimise import propellants as pp
    rows = []
    for r in pp.compare()["rows"]:
        (ox, fuel), of = r["pair"].split("/"), r["of"]
        T_f, T_ox = 111.67 if fuel == "METHANE" else 293.15, 288.15 if ox == "N2O" else None
        mine = lambda x: cstar(*reactants(ox, fuel, x, T_f, T_ox, p=40e5), 40e5)          # noqa: E731, B023
        theirs = lambda x: cea.performance(40e5, x, 6.0, "chao_rossini_1965", fuel=fuel, ox=ox, fuel_T=T_f, fuel_p=40e5, **(dict(ox_T=T_ox) if T_ox else {})).cstar          # noqa: E731, B023
        c, T = mine(of)
        rows.append(dict(pair=f"{ox}/{fuel}", of=of, cstar=r["cstar_m_s"], cstar_second=c, cstar_error=r["cstar_m_s"] / c - 1, T=r["tc_K"], T_second=T, T_error=r["tc_K"] / T - 1,
                         of_best=best(theirs, 0.6 * of, 1.3 * of), of_best_second=best(lambda x: mine(x)[0], 0.6 * of, 1.3 * of)))
    a, b = (sorted(range(len(rows)), key=lambda i: rows[i][k]) for k in ("cstar", "cstar_second"))
    for q in rows:
        q["inside"] = bool(abs(q["cstar_error"]) <= CSTAR and abs(q["T_error"]) <= TC and abs(q["of_best"] - q["of_best_second"]) <= OF and a == b)
    return rows


def water():
    rows = []
    for fuel in ("IPA", "ETHANOL"):
        for w in WATER:
            p = cea.performance(WATER_PC, WATER_OF, 6.0, "chao_rossini_1965", fuel=cea.fuel_spec(fuel, w), fuel_T=293.15)
            c, T = cstar(*reactants("LOX", fuel, WATER_OF, water=w), WATER_PC)
            rows.append(dict(fuel=fuel, water=w, cstar=p.cstar, cstar_second=c, cstar_error=p.cstar / c - 1, T=p.tc, T_second=T, T_error=p.tc / T - 1))
    for q in rows:
        dry = next(r for r in rows if r["fuel"] == q["fuel"] and r["water"] == 0.0)
        q["change"], q["change_second"] = q["cstar"] / dry["cstar"] - 1, q["cstar_second"] / dry["cstar_second"] - 1
        q["inside"] = bool(abs(q["cstar_error"]) <= CSTAR and abs(q["T_error"]) <= TC and abs(q["change"] - q["change_second"]) <= CHANGE)
    return rows


def write(name, rows):
    with (OUT / name).open("w", newline="", encoding="utf-8") as f:
        f.write("# tools/check_equilibrium.py, plan and limits in docs/verification/equilibrium-second-opinion.md\n")
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows({k: (f"{v:.7g}" if isinstance(v, float) else v) for k, v in r.items()} for r in rows)


def main():
    for name, rows in (("equilibrium_pairs.csv", pairs()), ("equilibrium_water.csv", water())):
        write(name, rows)
        for r in rows:
            print({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main()
