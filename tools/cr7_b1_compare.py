# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""B1 on the contraction-7 E5 chamber: the section 17 analyses of docs/verification/external-benchmark-checks.md (rules fixed before the runs).

Usage: PYTHONPATH=. python tools/cr7_b1_compare.py [--write]
Reads data/verification/external_benchmarks/e5_cr7_b1_results/faces_{N1,N2,N3,F3}.csv (Windows), the CR 5 per-face ratios
(e5_b2_inlet_turbulence_ratio.csv: SA_low = B1 SA, SST_2pct = B1 SST, SA_10pct = B2) and the carried table e5_280_design.csv.
Bartz = tools/b1_barrel_ratio.py on contour_cr7.csv at the run's own wall temperature. Nothing is fitted.
--write writes e5_cr7_b1_barrel_ratio.csv and data/gas_side/e5_280/e5_280_cfd_proposed.csv.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import numpy as np
import pandas as pd

import b1_barrel_ratio as b1

RES = ROOT / "data/verification/external_benchmarks/e5_cr7_b1_results"
EXT = ROOT / "data/verification/external_benchmarks"
CONT = ROOT / "data/verification/gas_side_study/send_cr7/contour_cr7.csv"
CARRIED = ROOT / "data/gas_side/e5_280/e5_280_design.csv"
X_INJ7, X_CYL7 = -190.3010899934304, -34.41898528731299
X_INJ5, X_CYL5 = -254.65915136916212, -28.590376710798665
RT = 8.21402399109124
S = math.sqrt(7 / 5)
SEAM = -2.7  # x/r_t of the carried table's JPL rows
R1_START = -16.428


def load(case):
    d = pd.read_csv(RES / f"faces_{case}.csv")
    x = d.x_m.values
    hb, T0, rt = b1.bartz_h(x, d.T_wall_K.values, CONT)
    h = d.q_wall_W_m2.values / (T0 - d.T_wall_K.values)
    return pd.DataFrame(dict(x_mm=x * 1e3, d_face=x * 1e3 - X_INJ7, x_over_rt=x / rt, Tw=d.T_wall_K.values, q=d.q_wall_W_m2.values, h=h, hb=hb, ratio=h / hb, yplus=d.yplus.values))


def med(a, m):
    return float(np.median(a[m])) if m.any() else float("nan")


def bands(df, col="ratio", dcol="d_face"):
    out = {}
    for lo, hi, name in [(0, 2, "1 mm"), (2, 4, "3 mm"), (4, 6, "5 mm"), (6, 10, "7-10 mm"), (10, 20, "10-20"), (20, 50, "20-50"), (50, 100, "50-100"), (100, 155, "100-155")]:
        out[name] = med(df[col].values, (df[dcol].values >= lo) & (df[dcol].values < hi))
    return out


def cr5():
    d = pd.read_csv(EXT / "e5_b2_inlet_turbulence_ratio.csv", comment="#")
    out = {}
    for k, c in (("SA_low", "ratio_SA_low_T0"), ("SST_2pct", "ratio_SST_2pct_T0"), ("SA_10pct", "ratio_SA_10pct_T0")):
        out[k] = pd.DataFrame(dict(x_mm=d.x_mm.values, d_face=d.distance_from_injector_face_mm.values, ratio=d[c].values))
    return out


def dip(x_mm, ratio, x_cyl):
    ref = np.median(ratio[(x_mm >= x_cyl - 60) & (x_mm <= x_cyl - 30)])
    w = (x_mm >= x_cyl - 10) & (x_mm <= x_cyl + 10)
    i = np.argmin(np.where(w, ratio, np.inf))
    after = (x_mm >= x_mm[i]) & (x_mm <= R1_START)
    return dict(ref=ref, minv=ratio[i], depth=1 - ratio[i] / ref, x_min_rel_cyl=x_mm[i] - x_cyl, rec_max=ratio[after].max(), x_rec_rel_cyl=x_mm[after][np.argmax(ratio[after])] - x_cyl)


def interp(x, y, xq):
    return np.interp(xq, x, y)


def main():
    write = "--write" in sys.argv
    cases = {c: load(c) for c in ("N1", "N2", "N3", "F3")}
    old = cr5()
    pair = {"N1": "SA_low", "N2": "SST_2pct", "N3": "SA_10pct"}
    names = {"N1": "SA low (B1 inlet)", "N2": "SST 2 % (B1)", "N3": "SA 10 % (B2 convention)"}

    print("A. CFD/Bartz by distance from the injector face (median per band)")
    hdr = ["1 mm", "3 mm", "5 mm", "7-10 mm", "10-20", "20-50", "50-100", "100-155"]
    print("case".ljust(28) + "".join(h.rjust(9) for h in hdr))
    for c in ("N1", "N2", "N3", "F3"):
        b = bands(cases[c])
        print((c + " CR7 " + names.get(c, "SA 10 % fine axial")).ljust(28) + "".join(f"{b[h]:9.3f}" for h in hdr))
        if c in pair:
            b5 = bands(old[pair[c]])
            print(("  CR5 " + pair[c]).ljust(28) + "".join(f"{b5[h]:9.3f}" for h in hdr))
    for c in ("N1", "N2", "N3", "F3"):
        d = cases[c]
        bm = d[(d.d_face > 4) & (d.x_mm < X_CYL7 - 10)]
        pk = d[d.d_face > 4].ratio.max()
        print(f"{c}: barrel mean ratio (4 mm to cyl end - 10 mm) {bm.ratio.mean():.3f}; max after 4 mm {pk:.3f} at d={d[d.d_face > 4].iloc[np.argmax(d[d.d_face > 4].ratio.values)].d_face:.1f} mm; "
              f"last d above 1.2 {d[d.ratio > 1.2].d_face.max():.1f}, above 1.0 {d[(d.ratio > 1.0) & (d.x_mm < X_CYL7)].d_face.max():.1f}")
    print()
    print("B1. CR7 / CR5 ratio of CFD/Bartz, same distance in mm and distance scaled by the radius ratio (CR7 at d, CR5 at d/%.4f), medians over d in the bands" % S)
    edges = [(5, 10), (10, 20), (20, 50), (50, 100), (100, 150)]
    for c, k in pair.items():
        d7, d5 = cases[c], old[k]
        r = []
        for lo, hi in edges:
            m = (d7.d_face >= lo) & (d7.d_face < hi)
            a = d7.ratio.values[m]
            same = interp(d5.d_face.values, d5.ratio.values, d7.d_face.values[m])
            scaled = interp(d5.d_face.values, d5.ratio.values, d7.d_face.values[m] / S)
            r.append((lo, hi, np.median(a / same), np.median(a / scaled)))
        print(f"{c} vs {k}: " + "; ".join(f"{lo}-{hi} mm: same {s:.3f}, scaled {sc:.3f}" for lo, hi, s, sc in r))
    print("expected E1: same mm 1.034, scaled 1.000 (developed barrel)")
    print()

    print("B2. against the carried table e5_280_design.csv (at its own nodes; CFD interpolated onto them)")
    car = pd.read_csv(CARRIED, comment="#")
    xc = car.x_over_rt.values * RT  # mm (RT is in mm)
    for c in ("N3", "N1", "N2"):
        d = cases[c]
        cf = interp(d.x_mm.values, d.ratio.values, xc)
        rel = cf / car.h_ratio.values
        for name, m in [("barrel d>=3 mm to cyl end-10", (xc - X_INJ7 >= 3) & (xc < X_CYL7 - 10)), ("d 3-20 mm", (xc - X_INJ7 >= 3) & (xc - X_INJ7 < 20)),
                        ("d 20-60", (xc - X_INJ7 >= 20) & (xc - X_INJ7 < 60)), ("d 60 - cyl end-10", (xc - X_INJ7 >= 60) & (xc < X_CYL7 - 10)),
                        ("cyl end +-10 mm", (xc >= X_CYL7 - 10) & (xc <= X_CYL7 + 10)), ("cyl end+10 to seam (-2.7 r_t)", (xc > X_CYL7 + 10) & (car.x_over_rt.values < SEAM)),
                        ("JPL rows (x/r_t>=-2.7 to -0.7)", (car.x_over_rt.values >= SEAM) & (car.x_over_rt.values < -0.7)), ("throat -0.7..+0.4 r_t", (car.x_over_rt.values >= -0.7) & (car.x_over_rt.values <= 0.4))]:
            if m.any():
                print(f"{c} CFD / carried, {name}: median {np.median(rel[m]):.3f} (min {rel[m].min():.3f}, max {rel[m].max():.3f}), n={m.sum()}")
    print()

    print("C. junction dip (reference = median of ratio 60 to 30 mm upstream of the cylinder end; minimum within +-10 mm of it; recovery max from the minimum to the R1 arc start at -16.43 mm)")
    for c, k in pair.items():
        r7 = dip(cases[c].x_mm.values, cases[c].ratio.values, X_CYL7)
        r5 = dip(old[k].x_mm.values, old[k].ratio.values, X_CYL5)
        print(f"{c} CR7 {names[c]}: ref {r7['ref']:.3f}, min {r7['minv']:.3f}, depth {100 * r7['depth']:.1f} %, min at {r7['x_min_rel_cyl']:+.1f} mm from cyl end, recovery max {r7['rec_max']:.3f} at {r7['x_rec_rel_cyl']:+.1f}")
        print(f"   CR5 {k}: ref {r5['ref']:.3f}, min {r5['minv']:.3f}, depth {100 * r5['depth']:.1f} %, min at {r5['x_min_rel_cyl']:+.1f} mm, recovery max {r5['rec_max']:.3f} at {r5['x_rec_rel_cyl']:+.1f}; CR7/CR5 depth {r7['depth'] / r5['depth']:.2f} (E3 expects about 0.85)")
    # the carried table's own dip, by the same definition on its nodes
    cd = dip(xc, car.h_ratio.values, X_CYL7)
    print(f"carried table: ref {cd['ref']:.3f}, min {cd['minv']:.3f}, depth {100 * cd['depth']:.1f} % at {cd['x_min_rel_cyl']:+.1f} mm from cyl end")
    print()

    print("D. mesh check F3 against N3 (fine q interpolated onto the coarse faces), median / worst face change per band, d from the face")
    n3, f3 = cases["N3"], cases["F3"]
    qf = interp(f3.x_mm.values, f3.q.values, n3.x_mm.values)
    ch = 100 * (qf / n3.q.values - 1)
    dfc = n3.d_face.values
    xm = n3.x_mm.values
    bnd = [("0-4 mm (reported, no pass/fail)", dfc < 4), ("4-20 mm", (dfc >= 4) & (dfc < 20)), ("20-60 mm", (dfc >= 20) & (dfc < 60)),
           ("60 mm to cyl end-10", (dfc >= 60) & (xm < X_CYL7 - 10)), ("cyl end +-10 mm", (xm >= X_CYL7 - 10) & (xm <= X_CYL7 + 10)), ("cyl end+10 to throat", (xm > X_CYL7 + 10) & (xm < 0))]
    ok = True
    for name, m in bnd:
        w = np.argmax(np.abs(ch[m]))
        print(f"{name}: median {np.median(ch[m]):+.3f} %, worst face {ch[m][w]:+.2f} % at d={dfc[m][w]:.1f} mm (x {xm[m][w]:.1f}), n={m.sum()}")
        if not name.startswith("0-4"):
            if abs(np.median(ch[m])) > 2 or np.abs(ch[m]).max() > 5:
                ok = False
    print("rule 7 (every band median within 2 %, no face over 5 % outside the first 4 mm):", "coarse good enough" if ok else "FAILS in a band")
    print("first faces coarse (d, q MW/m2, ratio):", [(round(a, 2), round(b / 1e6, 2), round(c, 2)) for a, b, c in zip(dfc[:4], n3.q.values[:4], n3.ratio.values[:4])])
    print("first faces fine:", [(round(a, 2), round(b / 1e6, 2), round(c, 2)) for a, b, c in zip(f3.d_face.values[:8], f3.q.values[:8], f3.ratio.values[:8])])
    print()

    # hand calc E2
    gp = pd.read_csv(b1.PACK / "gas_properties.csv").set_index("quantity").value
    cp, T0 = float(gp["cp_J_kgK"]), float(gp["T0_K"])
    sm = pd.read_csv(RES / "summary.csv").set_index("case")
    print("E2 mass flow: CFD/ideal, predicted (1-f)^-1/2 with f = Q to the throat / (m cp T0)")
    for c in ("N1", "N2", "N3", "F3"):
        m, Q = float(sm.loc[c, "mdot_in_kg_s"]), float(sm.loc[c, "Q_wall_to_throat_kW"]) * 1e3
        f = Q / (m * cp * T0)
        print(f"{c}: CFD {sm.loc[c, 'mdot_over_ideal']:.4f}, f {f:.4f}, predicted {(1 - f) ** -0.5:.4f}, difference {100 * (sm.loc[c, 'mdot_over_ideal'] - (1 - f) ** -0.5):+.2f} points")
    print()

    if write:
        allf = []
        for c, d in cases.items():
            e = d.copy()
            e.insert(0, "case", c)
            allf.append(e)
        pd.concat(allf).to_csv(EXT / "e5_cr7_b1_barrel_ratio.csv", index=False, float_format="%.6g")
        # proposed table (rule D): N3 from the second face to the seam, carried JPL rows beyond; F3 where a band fails check 7
        use_fine = {name for name, m in bnd if not name.startswith("0-4") and (abs(np.median(ch[m])) > 2 or np.abs(ch[m]).max() > 5)}
        n3x = n3.x_mm.values
        sel = (n3.d_face.values >= 2) & (n3.x_over_rt.values < SEAM)
        rows = []
        for i in np.where(sel)[0]:
            xm_i = n3x[i]
            src = "cfd_N3_SA10_coarse"
            val = n3.ratio.values[i]
            for name, m in bnd:
                if name in use_fine and m[i]:
                    val = interp(f3.x_mm.values, f3.ratio.values, xm_i)
                    src = "cfd_F3_SA10_fine_axial"
            rows.append((n3.x_over_rt.values[i], val, src,
                         interp(cases["N1"].x_mm.values, cases["N1"].ratio.values, xm_i), interp(cases["N2"].x_mm.values, cases["N2"].ratio.values, xm_i),
                         interp(f3.x_mm.values, f3.ratio.values, xm_i)))
        # the face end: the carried table's convention puts the second face (3 mm) at the injector face
        x_inj_r = X_INJ7 / RT
        rows[0:0] = [(x_inj_r, rows[0][1], rows[0][2] + "_second_face_carried_to_face", rows[0][3], rows[0][4], rows[0][5])]
        seam = car[car.x_over_rt >= SEAM]
        last_cfd = rows[-1][1]
        step = seam.h_ratio.values[0] / last_cfd
        for xr, hr in zip(seam.x_over_rt.values, seam.h_ratio.values):
            rows.append((xr, hr, "carried_JPL_measured_over_Bartz", np.nan, np.nan, np.nan))
        df = pd.DataFrame(rows, columns=["x_over_rt", "h_ratio", "source", "SA_low_N1", "SST_2pct_N2", "F3_SA10_fine"])
        # variant B (information): the carried table's own convention, CFD in the straight barrel only (x <= cylinder end), carried rows from there on
        xmm = df.x_over_rt.values * RT
        carried_here = interp(xc, car.h_ratio.values, xmm)
        df["h_ratio_barrel_only_B"] = np.where(xmm <= X_CYL7, df.h_ratio.values, carried_here)
        out = ROOT / "data/gas_side/e5_280/e5_280_cfd_proposed.csv"
        head = ("# label: PROPOSED, not adopted. Contraction 7 chamber: SA CFD at the 10 % inlet (the carried table's convention) from the injector face to x/r_t = -2.7, then the carried JPL measured/Bartz rows. UNVALIDATED for combustion gas.\n"
                "# source: Windows B1-on-CR7 runs (data/verification/external_benchmarks/e5_cr7_b1_results/), tools/cr7_b1_compare.py --write, docs/verification/external-benchmark-checks.md section 17. Coarse mesh N3, except the bands that failed the section 17 mesh check, where the value is F3 (source column). First face (1 mm) left out, second face (3 mm) carried to the injector face, as the carried table.\n"
                f"# seam: at x/r_t = -2.7 the carried JPL row over the last CFD row is {step:.3f}; no blending. The CFD in the convergent cone is above the measured-basis rows (SA over-reads the measured convergent, sections 10 and 13).\n"
                "# chamber: r_c 21.732 mm, face at x = -190.30 mm, cylinder ends at x = -34.42 mm.\n"
                "# Columns after source are information, not the proposal: SA_low_N1, SST_2pct_N2 and F3_SA10_fine are CFD/Bartz of those runs at the same x (same Bartz basis); h_ratio_barrel_only_B = CFD in the straight barrel only (x <= cylinder end) and the carried table's own rows from there on.\n")
        df.to_csv(out, index=False, float_format="%.4f")
        out.write_text(head + out.read_text())
        print("written", out, "step at the seam (carried / CFD):", round(step, 3), "bands using F3:", use_fine or "none")


if __name__ == "__main__":
    main()
