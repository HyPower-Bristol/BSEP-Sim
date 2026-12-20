# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Blind classical predictions for the E5 plume CFD (steady Beq_ad / Beq_fr plume, near-plume DDES, 2-D start-up),
written before any plume CFD result is seen. No BSEP plume model exists; these are textbook relations applied to
the CFD gas and the E5 exit, plus BSEP's own separation criteria for the start-up.

Steady / DDES plume at p0 = 59.35 bar, T0 = 3138 K, ambient 1.01325 bar (CFD gas gamma 1.2090 equilibrium-matched and
1.1693 frozen):
  pe/pa                        1-D isentropic exit pressure over ambient (< 1 means overexpanded).
  M_j, D_j/D_e                 fully expanded (pressure = ambient) Mach number and jet diameter by isentropic
                               expansion from p0 to pa and mass conservation: D_j = D* sqrt(A_j/A*).
  prandtl_pack_cell_length     L_s = 1.306 D_j sqrt(M_j^2 - 1), i.e. pi / j0,1 with j0,1 = 2.4048 the first zero of
                               J0 (Prandtl 1904 linear vortex-sheet wavelength as refined by Pack, Quart. J. Mech.
                               Appl. Math. 3, 173, 1950). Source status: the coefficient is the commonly quoted
                               value and equals pi / 2.4048; the 1950 note itself has not been re-read for this
                               repository (UNVERIFIED against the primary). Uniform, parallel exit flow assumed; the
                               E5 bell exits at 10.3 deg, so the real first cell differs.
  lip_shock_*                  overexpansion shock at the lip: pressure ratio pa/pe across a weak oblique shock at the
                               1-D exit Mach number, the turning angle, and whether the turning needed for regular
                               reflection on the axis is below the detachment angle of the shocked state
                               (regular reflection => no Mach disk predicted at this condition).
  mach_disk                    Ashkenas-Sherman x_M/D ~ 0.67 sqrt(p0/pa) is a correlation for UNDER-expanded
                               jets from a sonic orifice and does not apply when pe < pa; no value is predicted.
Start-up (2-D transient, ramp of p0 from ambient to 59.35 bar):
  p0_attach_<criterion>        chamber pressure above which BSEP's quasi-steady 1-D criterion says the E5 bell flows
                               full (bisection between 1.1 bar and 59.35 bar, CFD gamma 1.2090, T0 3138 K). The
                               time of attachment follows from the ramp definition once it is fixed
                               (compare_nozzle_cfd.py), assuming quasi-steady behaviour: BSEP has no model of the
                               5 ms establishment dynamics (bsep_sim/heat/transient.py is a seconds-scale thermal model).
Writes data/verification/plume_cfd_predictions.csv and data/verification/plume_cfd_startup_xsep_bsep.csv
(x_sep in mm from the throat versus time for the 5 ms linear ramp of case Bst, quasi-steady, per criterion).
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from bsep_sim.nozzle import separation

P_A = 101325.0
J01 = 2.404825557695773
R_THROAT = 8.214e-3


def area_ratio(M, g):
    return (1 / M) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * M * M)) ** ((g + 1) / (2 * (g - 1)))


def isentropic(g, p0, pa, eps_e):
    Me = brentq(lambda M: area_ratio(M, g) - eps_e, 1.01, 10)
    pe = p0 * (1 + (g - 1) / 2 * Me ** 2) ** (-g / (g - 1))
    Mj = math.sqrt(2 / (g - 1) * ((p0 / pa) ** ((g - 1) / g) - 1))
    return Me, pe, Mj


def oblique(M1, g, beta):
    """Pressure ratio and flow deflection of an oblique shock of wave angle beta."""
    mn = M1 * math.sin(beta)
    pr = 1 + 2 * g / (g + 1) * (mn ** 2 - 1)
    th = math.atan(2 / math.tan(beta) * (mn ** 2 - 1) / (M1 ** 2 * (g + math.cos(2 * beta)) + 2))
    return pr, th


def max_deflection(M1, g):
    betas = np.linspace(math.asin(1 / M1) + 1e-6, math.pi / 2 - 1e-6, 4000)
    return max(oblique(M1, g, b)[1] for b in betas)


def lip_shock(M, g, pr_target):
    """Weak-solution wave angle giving pressure ratio pr_target, its deflection and downstream Mach number."""
    b0 = math.asin(1 / M) + 1e-9
    beta = brentq(lambda b: oblique(M, g, b)[0] - pr_target, b0, math.pi / 2 - 1e-6)
    pr, th = oblique(M, g, beta)
    mn2 = (M * math.sin(beta)) ** 2
    mn2d = (1 + (g - 1) / 2 * mn2) / (g * mn2 - (g - 1) / 2)
    M2 = math.sqrt(mn2d) / math.sin(beta - th)
    return beta, th, M2


def contour_eps():
    import e5_transient as e
    res, _ = e.setup(1.0)
    con = res.contour
    return con, float((con.radius(con.x_exit) / con.r_t) ** 2)


def predictions():
    con, eps_e = contour_eps()
    de = 2 * R_THROAT * math.sqrt(eps_e)
    rows = []
    for g, tag in ((1.2090, "eq"), (1.1693, "frozen")):
        p0 = 59.35e5
        Me, pe, Mj = isentropic(g, p0, P_A, eps_e)
        dj_over_de = math.sqrt(area_ratio(Mj, g) / eps_e)
        cond = f"p0 59.35 bar {tag} gamma {g}"
        rows += [
            dict(quantity="pe_over_pa", condition=cond, value=pe / P_A, unit="-", note="1-D isentropic"),
            dict(quantity="exit_mach_1D", condition=cond, value=Me, unit="-", note=f"eps_e {eps_e:.4f}"),
            dict(quantity="fully_expanded_mach", condition=cond, value=Mj, unit="-",
                 note="isentropic p0 to pa"),
            dict(quantity="fully_expanded_diameter_over_De", condition=cond, value=dj_over_de, unit="-",
                 note="mass conservation, D_e = %.2f mm" % (de * 1e3)),
            dict(quantity="prandtl_pack_cell_length_over_De", condition=cond,
                 value=(math.pi / J01) * dj_over_de * math.sqrt(Mj ** 2 - 1), unit="-",
                 note="L_s = 1.306 D_j sqrt(M_j^2-1); uniform parallel exit assumed; UNVERIFIED coefficient source"),
        ]
        if pe < P_A:
            pr = P_A / pe
            beta, th, M2 = lip_shock(Me, g, pr)
            th_max = max_deflection(M2, g)
            rows += [
                dict(quantity="lip_shock_pressure_ratio", condition=cond, value=pr, unit="-", note="pa/pe"),
                dict(quantity="lip_shock_turning_deg", condition=cond, value=math.degrees(th), unit="deg",
                     note=f"weak oblique shock, wave angle {math.degrees(beta):.2f} deg, M behind {M2:.3f}"),
                dict(quantity="axis_reflection_max_turning_deg", condition=cond, value=math.degrees(th_max),
                     unit="deg", note="detachment angle at the shocked Mach number; regular reflection needs "
                                      "turning <= this"),
                dict(quantity="mach_disk_predicted", condition=cond,
                     value=0.0 if th < th_max else 1.0, unit="flag",
                     note="0 = regular reflection, no Mach disk (1-D, uniform exit flow); Ashkenas-Sherman not applicable"),
            ]
    # start-up: p0 where each criterion first gives full flow
    g = 1.2090
    for crit in ("schmucker", "summerfield", "schilling", "kalt_badal", "stark", "morrisette"):
        def sep(p0b):
            try:
                return separation.separation_location(con, p0b * 1e5, P_A, g, crit).separated
            except ValueError:
                return None
        grid = np.linspace(1.1, 59.35, 120)
        flags = [sep(p) for p in grid]
        last_sep = max((i for i, f in enumerate(flags) if f is True), default=None)
        nxt = next((i for i in range(last_sep + 1, len(grid)) if flags[i] is False), None) if last_sep is not None else None
        if last_sep is None or nxt is None or nxt != last_sep + 1:
            rows.append(dict(quantity=f"p0_attach_{crit}", condition="ramp up", value=np.nan, unit="bar",
                             note="no adjacent separated/attached pair inside the criterion's validity range"))
            continue
        lo, hi = grid[last_sep], grid[nxt]
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            r = sep(mid)
            if r is None:
                break
            if r:
                lo = mid
            else:
                hi = mid
        rows.append(dict(quantity=f"p0_attach_{crit}", condition="ramp up", value=hi, unit="bar",
                         note="p0 at which the criterion first has the bell flowing full (scan 0.5 bar, bisected); "
                              "criteria with a validity range are evaluated only inside it"))
    df = pd.DataFrame(rows)
    # Ramp as set up on Windows (case Bst): p0 linear from 1.01325 bar at t = 0 to 59.35 bar at t = 5 ms, then held.
    t_ramp, p_lo, p_hi = 5.0e-3, 1.01325, 59.35
    ta = []
    for _, r in df[df.quantity.str.startswith("p0_attach_")].iterrows():
        if np.isfinite(r.value):
            ta.append(dict(quantity="t_attach_" + r.quantity[len("p0_attach_"):] + "_ms", condition="ramp 5 ms linear",
                           value=1e3 * t_ramp * (r.value - p_lo) / (p_hi - p_lo), unit="ms",
                           note="quasi-steady: time at which p0(t) reaches the criterion's attach pressure; no "
                                "flow-establishment dynamics or hysteresis"))
    # x_sep versus time under the same quasi-steady assumption
    tt = np.linspace(0.0, t_ramp, 51)[1:]
    xs = []
    for t in tt:
        p0b = p_lo + (p_hi - p_lo) * t / t_ramp
        row = dict(t_ms=1e3 * t, p0_bar=p0b)
        for crit in ("schmucker", "summerfield", "schilling", "kalt_badal", "stark", "morrisette"):
            try:
                sp = separation.separation_location(con, p0b * 1e5, P_A, 1.2090, crit)
                row[crit] = 1e3 * sp.x_sep if sp.separated else np.nan
                row[crit + "_status"] = "separated" if sp.separated else "attached"
            except ValueError:
                row[crit] = np.nan
                row[crit + "_status"] = "outside validity"
        xs.append(row)
    pd.DataFrame(xs).to_csv(ROOT / "data/verification/plume_cfd_startup_xsep_bsep.csv", index=False)
    return pd.concat([df, pd.DataFrame(ta)], ignore_index=True)


if __name__ == "__main__":
    df = predictions()
    out = ROOT / "data/verification/plume_cfd_predictions.csv"
    df.to_csv(out, index=False)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_colwidth", 70)
    print(df.to_string())
