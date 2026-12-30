# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Gas-side CFD (bsep_sim.cfd.gas_case) of a run of JPL TR 32-415 against its measured heat flux. Geometry from the report's printed
dimensions, 18 in cooled approach, smoothed measured wall temperature (data/verification/gas_side_study/send). Needs OpenFOAM.

    python3 tools/gas_side_jpl_cfd.py FOLDER RUN [CELLS_ACROSS] [ITERATIONS]"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from bsep_sim.cfd import gas_case, openfoam as of  # noqa: E402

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


def main():
    folder, run = sys.argv[1], int(sys.argv[2])
    cells = int(sys.argv[3]) if len(sys.argv) > 3 else 48
    iterations = int(sys.argv[4]) if len(sys.argv) > 4 else 12000
    send = ROOT / "data/verification/gas_side_study/send"
    row = pd.read_csv(send / "jpl_runs.csv").set_index("run").loc[run]
    tw = pd.read_csv(send / f"jpl_run{run}_Tw.csv")
    T0 = float(row.T_t_K)
    mu0 = 1.716e-5 * (T0 / 273.15) ** 1.5 * (273.15 + 110.4) / (T0 + 110.4)     # Sutherland, air
    case = gas_case.build(Nozzle(), float(row.p_t_Pa), T0, float(row.gamma), 287.05, mu0, 0.70,
                          (tw.x_from_throat_m.values, tw.T_w_smooth_K.values), cells, iterations)
    of.write_case(case, folder)
    of.run(folder)
    r = gas_case.read(folder)
    print({k: r[k] for k in ("mdot", "yplus_max", "settled", "energy_open")}, "mdot measured", row.mdot_measured_kg_s)
    m = pd.read_csv(ROOT / "data/validation/bartz_bmg_TR32-415.csv")
    m = m[m.run == run]
    q = np.interp(m.z_over_L * LN - ZT, r["x"], r["q"])
    print(pd.DataFrame(dict(z_over_L=m.z_over_L, A_over_Astar=m.A_over_Astar, q_meas=m.q_meas, q_cfd=q, cfd_over_meas=q / m.q_meas,
                            bartz_over_meas=m.q_pred / m.q_meas)).to_string(index=False, float_format=lambda v: f"{v:.3g}"))


if __name__ == "__main__":
    main()
