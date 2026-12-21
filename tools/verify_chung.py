# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Implementation check of bsep_sim.props.chung: reproduce the order of the AADs Chung et al. 1988
report in Tables III (viscosity) and V (thermal conductivity) for fluids with reference correlations,
using CoolProp's reference transport values as stand-ins for the paper's (unpublished) data points
over the paper's stated T/p ranges. A coefficient transcription error shows as a large deviation."""
import sys
from pathlib import Path

import numpy as np
import CoolProp.CoolProp as CP

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bsep_sim.props import chung  # noqa: E402

# fluid: (CoolProp name, dipole D, Table III range (T K, p bar), Table III AAD %, Table V range, Table V AAD %)
CASES = {
    "methane": ("Methane", 0.0, (91, 511, 1, 680), 2.40, (119, 726, 1, 1247), 2.90),
    "nitrogen": ("Nitrogen", 0.0, (183, 373, 1, 257), 1.24, (298, 348, 6, 1015), 7.30),
    "oxygen": ("Oxygen", 0.0, (69, 300, 0.1, 346), 2.33, (80, 180, 1, 500), 4.72),
    "water": ("Water", 1.8, (273, 973, 1, 800), 3.08, (273, 973, 1, 500), 8.33),
}


# Chung 1984 Table III gives rho*D/eta for water (0.78); beta = eta/(rho*D) (1984 Eq. 20 et seq.)
BETA_1984 = {"water": 1 / 0.78}


def fluid(name, dipole, kappa=0.0, beta=None):
    Tc = CP.PropsSI("Tcrit", name)
    Vc = 1e6 / CP.PropsSI("rhomolar_critical", name)
    w = CP.PropsSI("acentric", name)
    M = CP.PropsSI("molar_mass", name) * 1e3
    return chung.Fluid(Tc, Vc, w, M, dipole, kappa, chung.beta_nonpolar(w) if beta is None else beta)


def _devs(cp, f, rng, prop):
    T0, T1, p0, p1 = rng
    dev = []
    for T in np.linspace(T0, T1, 12):
        for p in np.geomspace(p0, p1, 8) * 1e5:
            try:
                if CP.PhaseSI("T", T, "P", p, cp) == "twophase":
                    continue
                rho = CP.PropsSI("Dmolar", "T", T, "P", p, cp) * 1e-6
                if prop == "mu":
                    dev.append(chung.viscosity(f, T, rho) / CP.PropsSI("V", "T", T, "P", p, cp) - 1)
                else:
                    cv0 = CP.PropsSI("Cp0molar", "T", T, "P", p, cp) - 8.314462618
                    dev.append(chung.conductivity(f, T, rho, cv0) / CP.PropsSI("L", "T", T, "P", p, cp) - 1)
            except ValueError:
                continue
    return np.array(dev)


def run(kappa_water=0.075908):
    out = {}
    for key, (cp, dip, rmu, aad_mu, rk, aad_k) in CASES.items():
        f = fluid(cp, dip, kappa_water if key == "water" else 0.0, BETA_1984.get(key))
        dmu, dk = _devs(cp, f, rmu, "mu"), _devs(cp, f, rk, "k")
        out[key] = (len(dmu), 100 * np.mean(abs(dmu)), aad_mu, len(dk), 100 * np.mean(abs(dk)), aad_k)
    return out


if __name__ == "__main__":
    print(f"{'fluid':10s} {'n':>4s} {'AAD mu %':>9s} {'paper':>6s} {'n':>4s} {'AAD k %':>8s} {'paper':>6s}")
    for k, (n, a, ap, nk, ak, akp) in run().items():
        print(f"{k:10s} {n:4d} {a:9.2f} {ap:6.2f} {nk:4d} {ak:8.2f} {akp:6.2f}")
