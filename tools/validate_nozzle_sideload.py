# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Side-load screening: what the data can and cannot test. Nothing is tuned.

(1) Shi 2005 (NTRS 20050204019) Table 1: SSME hatband/actuator hot-fire 3-sigma peak loads vs the Boeing-Rocketdyne
    prediction (J-2S-derived forcing, scaling factor 0.13). Statistics of printed predicted/measured only: that
    method has no equations in the source, so it cannot be recomputed here.
(3) Readings at their own pressure ratio: every held reading of the two Stark nozzles, and the side thrust of Lawrence's 9 deg cone A-1
    (NTRS 19680006505, air, 0.157 of the ideal momentum, about the largest seen), against Eq (21) and against the ceiling of one-sided
    separation. Writes data/validation/nozzle_sideload_readings.csv.
(2) Schmucker TM-77395 Eq (20)-(21) (K_fl = 0.05, K_g = 1 maximum, as published) against the two coarse envelope values
    in Stark 2010 Figs 4.22 and 4.74. The nozzle contours are NOT tabulated in the source: parabola bells are built from
    Tab 3.1 (alpha, beta, L, eps) with a downstream throat arc of 0.5 r* (the value the survey quotes for the DLR TIC; a
    secondary, assumed here) and ambient 101325 Pa (not stated for the cold stand; the hot stand is test-cell air).
    Stark's force is the equivalent force at the exit plane. One cold and one hot point: a plausibility check on
    order of magnitude and on the location of the peak, not a validation and not a source of any band.
(4) Moments of the thrust-optimised bell of NTRS 20120014182 at four pressure ratios against the moment of the ceiling about the same point. Plan and limits:
    docs/models/nozzle-separation.md. Writes data/validation/nozzle_sideload_moments.csv.
"""
import csv
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.geometry import contour as C  # noqa: E402
from bsep_sim.nozzle import sideload as sl  # noqa: E402

NOZ = ROOT / "data" / "extracted" / "nozzle"
PA = 101325.0
CASES = {  # name: (r*, eps, alpha, beta, L, gamma, measured peak N, measured p_c/p_a of peak)
    "Stark cold TIC (GN2)": (0.010, 20.6, 17.3, 5.7, 0.14825, 1.4, 51.0, 35.0),
    "Stark hot CALO config C (LOX/GH2)": (0.0253, 33.64, 24.5, 9.1, 0.37472, 1.223, 830.0, 55.0),
}


def shi():
    rd = list(csv.DictReader(l for l in open(NOZ / "20050204019_Table1_SSME_side_load_correlation.csv", encoding="utf-8") if not l.startswith("#")))
    r = np.array([float(x["pred_over_meas"]) for x in rd])
    return r


def bell(r_t, eps, alpha, beta, length):
    r2 = 0.5 * r_t
    lf = length / C.cone_length(r_t, eps, r2, math.radians(15.0))
    return C.build(r_t=r_t, r_c=3 * r_t, l_cyl=0.0, theta_conv=math.radians(30), r_cu=0.0, r1=r_t, r2=r2, eps=eps,
                   divergent="parabola", theta_n=math.radians(alpha), theta_e=math.radians(beta), l_frac=lf)


def run(write=True):
    out = []
    for name, (rt, eps, a, b, L, g, meas, q_meas) in CASES.items():
        c = bell(rt, eps, a, b, L)
        qff = sl.full_flow_pc_over_pa(c, g)
        qs = np.linspace(3, qff, 80)
        sw = sl.side_load_sweep(c, PA, g, qs)
        pk = max(sw, key=lambda s: s.force)
        out.append(dict(case=name, full_flow_pc_over_pa=qff, peak_pc_over_pa=pk.pc_over_pa, peak_force_N=pk.force,
                        k_g=1.0, k_fl=0.05, meas_peak_N=meas, meas_peak_pc_over_pa=q_meas, ratio_pred_over_meas=pk.force / meas,
                        force_at_meas_pcpa=min(sw, key=lambda s: abs(s.pc_over_pa - q_meas)).force))
    if write:
        with open(ROOT / "data" / "validation" / "nozzle_sideload_stark_check.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return out


READINGS = [("Stark cold TIC (GN2)", 35.0, 51.0), ("Stark cold TIC (GN2)", 26.0, 40.0), ("Stark cold TIC (GN2)", 5.0, 25.0), ("Stark cold TIC (GN2)", 55.0, 10.0),
            ("Stark hot CALO config C (LOX/GH2)", 55.0, 830.0), ("Stark hot CALO config C (LOX/GH2)", 10.0, 250.0), ("Stark hot CALO config C (LOX/GH2)", 80.0, 200.0)]


def readings(write=True):
    """Upper readings of data/extracted/nozzle/stark2010_fig4.22_4.74_side_loads.csv and the A-1 example, at the pressure ratio read."""
    out = []
    for name, q, m in READINGS:
        rt, eps, a, b, L, g = CASES[name][:6]
        c = bell(rt, eps, a, b, L)
        out.append((name, rt, q, m, sl.side_load_at(c, q * PA, PA, g).force, sl.side_load_ceiling(c, q * PA, PA, g)))
    # A-1: throat 0.204 in, exit 0.548 in, 9 deg. The pressure ratio is not printed. The ideal momentum of 6.18 lbf gives it
    from scipy.optimize import brentq

    from bsep_sim.nozzle import separation as sep
    i, g, lbf = 0.0254, 1.4, 4.4482216
    c = C.build(r_t=0.204 * i, r_c=0.612 * i, l_cyl=0.0, theta_conv=math.radians(30), r_cu=0.0, r1=0.204 * i, r2=0.0102 * i, eps=(0.548 / 0.204) ** 2,
                divergent="cone", alpha=math.radians(9))

    def momentum(q):
        M = sep.separation_location(c, q * PA, PA, g, "schmucker").mach_sep
        return g * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1))) * M / math.sqrt(1 + (g - 1) / 2 * M * M) * q * PA * math.pi * c.r_t ** 2
    q = brentq(lambda z: momentum(z) - 6.18 * lbf, 2.4, 6.0)
    out.append(("Lawrence cone A-1 (air)", c.r_t, q, 0.97 * lbf, sl.side_load_at(c, q * PA, PA, g).force, sl.side_load_ceiling(c, q * PA, PA, g)))
    rows = [dict(case=n, throat_radius_mm=f"{rt * 1e3:.2f}", pc_over_pa=f"{q:.2f}", measured_N=f"{m:.2f}", screen_N=f"{s:.2f}", ceiling_N=f"{c_:.1f}",
                 measured_over_screen=f"{m / s:.2f}", measured_over_ceiling=f"{m / c_:.3f}") for n, rt, q, m, s, c_ in out]
    if write:
        with open(ROOT / "data" / "validation" / "nozzle_sideload_readings.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    return rows


TOP = dict(r_t=0.01905, eps=38.0, length=18.40 * 0.01905, p0=9.2 * 101325.0, gauge=0.280, gamma=1.4)
TOP_ANGLES = ((30.0, 12.0), (34.0, 9.0), (37.0, 6.0))       # wall angles at the throat and the exit. Not printed: a wide range for a parabola of this size


def moments(write=True):
    """Largest measured moment against that of the ceiling about the strain gauges, for a range of wall angles. The report prints its moments times NPR p_atm / p_0 (Eq. 1),
    which is taken out again. The force acts where the pressures put it. `half_empty`: one
    half of the wall at ambient pressure and none on the other, the most that pressures up to ambient can give."""
    from bsep_sim.nozzle import separation as sep
    out = []
    with open(NOZ / "20120014182_Fig10b_Table1_side_moments.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for m in rows:
        q, got = float(m["pc_over_pa"]), dict(ceiling=[], half_empty=[], screen=[])
        pa = TOP["p0"] / q
        for a, b in TOP_ANGLES:
            c = bell(TOP["r_t"], TOP["eps"], a, b, TOP["length"])
            s = sep.separation_location(c, TOP["p0"], pa, TOP["gamma"], "schmucker")
            x = np.linspace(s.x_sep, c.x_exit, 400)
            r = np.interp(x, c.x, c.r)
            pw = TOP["p0"] * np.array([sep.wall_pressure_ratio(max(v, 1.0), TOP["gamma"]) for v in (r / c.r_t) ** 2])
            got["ceiling"].append(np.trapezoid(2 * r * np.maximum(pa - pw, 0.0) * (x + TOP["gauge"]), x))
            got["half_empty"].append(np.trapezoid(2 * r * pa * (x + TOP["gauge"]), x))
            got["screen"].append(sl.side_load_at(c, TOP["p0"], pa, TOP["gamma"]).force * (c.x_exit + TOP["gauge"]))
        scale = q * 101325.0 / TOP["p0"]
        big = float(m["largest_moment_Nm"]) / scale
        out.append(dict(pc_over_pa=q, flow_state=m["flow_state"], printed_Nm=float(m["largest_moment_Nm"]), scale=f"{scale:.3f}", measured_Nm=f"{big:.1f}", ceiling_low_Nm=f"{min(got['ceiling']):.0f}", ceiling_high_Nm=f"{max(got['ceiling']):.0f}", half_empty_Nm=f"{max(got['half_empty']):.0f}",
                        screen_Nm=f"{max(got['screen']):.1f}", measured_over_ceiling_low=f"{big / max(got['ceiling']):.2f}", measured_over_ceiling_high=f"{big / min(got['ceiling']):.2f}"))
    if write:
        with open(ROOT / "data" / "validation" / "nozzle_sideload_moments.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(out)
    return out


if __name__ == "__main__":
    for o in moments():
        print(o)
    for o in readings():
        print(o)
    r = shi()
    print("Shi Table 1 pred/meas: n=%d mean %.3f min %.2f max %.2f (all >= 1: conservative)" % (len(r), r.mean(), r.min(), r.max()))
    for o in run():
        print(o)
