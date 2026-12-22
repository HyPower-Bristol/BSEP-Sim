# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Apogee validation harness against Niskanen 2013 Table 6.1 (held out; nothing is fitted to it).

STATUS: BLIND APOGEE REPRODUCTION IS BLOCKED BY MISSING INPUTS. The source gives the 56 cm / 29 mm model's length and
diameter and the motors' designations, but not the vehicle mass, the measured thrust curves (only total impulses
7.5 Ns for the Estes... C6 and 4.3 Ns for B4 appear in the text read), the fin planform, or the nose shape. Without
the mass an apogee prediction is not a prediction. What this tool can honestly do:

 1. Launch-lug test (measured change 151.5 -> 147.2 m mid-body, 149.0 m next to the fins): NOT RUN, the lug-drag
    coefficient inputs of Niskanen 3.95-3.96 are not extracted.
 2. Implied-mass diagnostic: the total mass at which this model (designation-derived rectangular thrust curve,
    placeholder fins) reproduces each measured apogee. If B4-4 and C6-3 imply masses that differ from each other by more
    than the plausible spread of a single model rocket, the drag model (not the mass) is suspect. This is a
    consistency diagnostic, NOT validation, and the placeholder fin geometry makes it indicative only.

Liquid-vehicle (pressure-fed, multi-kilometre) validation: none available; the flight module is UNVALIDATED for
that class. Outputs: data/validation/flight_apogee_implied_mass.csv
"""
import csv
import math
import pathlib
import sys

import numpy as np
from scipy.optimize import brentq

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.flight import aero, trajectory as tj, vehicle as vh  # noqa: E402

OUT = ROOT / "data/validation/flight_apogee_implied_mass.csv"
CASES = {  # name: (experimental apogee m, total impulse Ns, designation average thrust N)
    "B4-4": (64.0, 4.3, 4.0),
    "C6-3": (151.5, 7.5, 6.0),
}
D, L = 0.029, 0.56


def rocket(mass, fins, impulse, thrust):
    nose = aero.make_nose(0.0, 3.0 * D, 0.5 * D, "tangent_ogive")
    body = aero.Cylinder(3.0 * D, L - 3.0 * D, 0.5 * D)
    fl = [aero.FinSet(3, 0.05, 0.03, 0.03, 0.02, L - 0.05, 0.0015, "rounded")] if fins else []
    veh = aero.Vehicle([nose, body], fl, roughness_m=0.0)
    tb = impulse / thrust
    eng = vh.Engine(np.array([0.0, tb]), np.array([thrust, thrust]), np.array([0.0, 0.0]), 0.0, L)
    mm = vh.MassModel([vh.Lump(mass, 0.35 * L, 0.0, 0.0)], [], eng, x_ref=0.35 * L)
    return tj.Rocket(veh, mm, allow_transonic=True)


def apogee(mass, fins, impulse, thrust):
    tr = tj.simulate(rocket(mass, fins, impulse, thrust), tj.Launch(math.pi / 2, 0.0, 0.0), mode="3dof",
                     gravity="variable", rtol=1e-8, atol=1e-8, dt_out=0.1)
    return tr.apogee


def run():
    rows = []
    for fins in (False, True):
        for name, (exp, imp, thr) in CASES.items():
            f = lambda m: apogee(m, fins, imp, thr) - exp
            try:
                m = brentq(f, 0.06, 0.4, xtol=1e-5)
            except ValueError:
                m = float("nan")
            rows.append(dict(case=name, placeholder_fins=fins, experimental_apogee_m=exp, implied_mass_kg=m,
                             note="diagnostic only: designation-derived rectangular thrust, placeholder fins, no tuning"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    for r in run():
        print(r)
