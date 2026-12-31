# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Gas-side CFD (bsep_sim.cfd.gas_case) of a run of JPL TR 32-415 against its measured heat flux. Geometry from the report's printed
dimensions, 18 in cooled approach, smoothed measured wall temperature (data/verification/gas_side_study/send). Beside it, the Bartz 1957
equation (bsep_sim.heat.bartz.h_gas) with the same total state, gas, wall temperature and stations as the CFD. --model and --first are
the turbulence model and near-wall mesh variants of docs/verification/bartz-calorimeter.md. The CFD needs OpenFOAM, --bartz-only does not.

    python3 tools/gas_side_jpl_cfd.py FOLDER RUN [CELLS_ACROSS] [ITERATIONS] [--model SpalartAllmaras] [--first 0.25]
    python3 tools/gas_side_jpl_cfd.py - RUN --bartz-only"""
import argparse
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from bsep_sim.cfd import gas_case, openfoam as of  # noqa: E402
from bsep_sim.cfd.plume_case import _field  # noqa: E402
from bsep_sim.heat import bartz  # noqa: E402

IN = 0.0254
RC, RI, RT, RTC, ZT, LN = (v * IN for v in (2.53, 1.42, 0.9015, 1.8, 3.573, 5.925))   # approach, inlet rounding, throat, throat curvature, throat station, length
A30, A15 = math.radians(30), math.radians(15)


class Nozzle:
    """radius(x), throat at x = 0: approach, rounding, 30 degree cone, throat arc, 15 degree cone."""
    x_injector, x_exit = -ZT - 18 * IN, LN - ZT

    def radius(self, x):
        x1, r1 = -RTC * math.sin(A30), RT + RTC * (1 - math.cos(A30))
        x2 = x1 - (RC - RI * (1 - math.cos(A30)) - r1) / math.tan(A30)
        x3, x4 = x2 - RI * math.sin(A30), RTC * math.sin(A15)
        if x <= x3:
            return RC
        if x <= x2:
            return RC - RI + math.sqrt(RI ** 2 - (x - x3) ** 2)
        if x <= x1:
            return r1 + (x1 - x) * math.tan(A30)
        if x <= x4:
            return RT + RTC - math.sqrt(RTC ** 2 - x ** 2)
        return RT + RTC * (1 - math.cos(A15)) + (x - x4) * math.tan(A15)


SEND = ROOT / "data/verification/gas_side_study/send"
R_AIR, PR = 287.05, 0.70
MODELS = ("kOmegaSST", "SpalartAllmaras")


def conditions(run):
    """The inputs of a run that the CFD and Bartz share: total state, gas, wall temperature against x."""
    row = pd.read_csv(SEND / "jpl_runs.csv").set_index("run").loc[run]
    T0 = float(row.T_t_K)
    mu0 = 1.716e-5 * (T0 / 273.15) ** 1.5 * (273.15 + 110.4) / (T0 + 110.4)     # Sutherland, air
    tw = pd.read_csv(SEND / f"jpl_run{run}_Tw.csv")
    return dict(p0=float(row.p_t_Pa), T0=T0, gamma=float(row.gamma), mu0=mu0, mdot=float(row.mdot_measured_kg_s),
                wall=(tw.x_from_throat_m.values, tw.T_w_smooth_K.values))


def stations(run):
    """Heat flux plugs of a run with attached flow: z/L, A/A*, measured q."""
    m = pd.read_csv(ROOT / "data/validation/bartz_bmg_TR32-415.csv")
    return m[m.run == run].reset_index(drop=True)


def bartz_q(run, mdot=None):
    """Bartz 1957 heat flux at the plugs, W/m2, from the CFD's inputs. mdot: measured unless given."""
    c, m = conditions(run), stations(run)
    g, T0 = c["gamma"], c["T0"]
    Tw = np.interp(m.z_over_L * LN - ZT, *c["wall"])
    G = (c["mdot"] if mdot is None else mdot) / (math.pi * RT ** 2)
    q = []
    for z, eps, tw in zip(m.z_over_L, m.A_over_Astar, Tw):
        eps = max(float(eps), 1.0)
        M = bartz.mach_from_area_ratio(eps, g, supersonic=z > ZT / LN)
        h = bartz.h_gas(2 * RT, RTC, c["mu0"], g * R_AIR / (g - 1), PR, G, eps, M, g, tw / T0)
        q.append(h * (T0 - tw))
    return np.array(q)


def variant(case, model, c):
    """Swap the k-omega SST files of a built case for Spalart-Allmaras, with nuTilda of four times the inlet laminar viscosity."""
    if model == "kOmegaSST":
        return case
    f = case.files
    nt = 4 * c["mu0"] * R_AIR * c["T0"] / c["p0"]
    wedge = [("front", "type wedge;"), ("back", "type wedge;")]
    f["0/nuTilda"] = _field("nuTilda", "volScalarField", "0 2 -1 0 0 0 0", f"{nt:.6g}", wedge + [
        ("inlet", f"type fixedValue; value uniform {nt:.6g};"), ("wall", "type fixedValue; value uniform 0;"),
        ("outlet", f"type inletOutlet; inletValue uniform {nt:.6g}; value uniform {nt:.6g};")])
    del f["0/k"], f["0/omega"]
    for name, old, new in (("constant/turbulenceProperties", "RASModel kOmegaSST", "RASModel SpalartAllmaras"),
                           ("constant/turbulenceProperties", "kOmegaSSTCoeffs", "SpalartAllmarasCoeffs"),
                           ("system/fvSchemes", "div(phi,omega) Gauss upwind;", "div(phi,omega) Gauss upwind;\n  div(phi,nuTilda) Gauss upwind;"),
                           ("system/fvSolution", "(U|h|k|omega).*", "(U|h|k|omega|nuTilda).*")):
        if old not in f[name]:
            raise ValueError(f"{old} is not in {name}, the case files have changed")
        f[name] = f[name].replace(old, new)
    return case


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("run", type=int)
    ap.add_argument("cells", type=int, nargs="?", default=48)
    ap.add_argument("iterations", type=int, nargs="?", default=12000)
    ap.add_argument("--model", choices=MODELS, default=MODELS[0])
    ap.add_argument("--first", type=float, default=1.0, help="first cell height as a share of the app's")
    ap.add_argument("--bartz-only", action="store_true")
    a = ap.parse_args()
    c, m = conditions(a.run), stations(a.run)
    t = dict(z_over_L=m.z_over_L, A_over_Astar=m.A_over_Astar, q_meas=m.q_meas, bartz_over_meas=bartz_q(a.run) / m.q_meas)
    if not a.bartz_only:
        gas_case.FIRST_CELL *= a.first
        case = gas_case.build(Nozzle(), c["p0"], c["T0"], c["gamma"], R_AIR, c["mu0"], PR, c["wall"], a.cells, a.iterations)
        of.write_case(variant(case, a.model, c), a.folder)
        of.run(a.folder)
        r = gas_case.read(a.folder)
        print({k: r[k] for k in ("mdot", "yplus_max", "settled", "energy_open", "cells")}, "mdot measured", c["mdot"])
        t["cfd_over_meas"] = np.interp(m.z_over_L * LN - ZT, r["x"], r["q"]) / m.q_meas
        t["bartz_cfd_mdot_over_meas"] = bartz_q(a.run, r["mdot"]) / m.q_meas
    print(pd.DataFrame(t).to_string(index=False, float_format=lambda v: f"{v:.3g}"))


if __name__ == "__main__":
    main()
