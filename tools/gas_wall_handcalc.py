# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand calculation for bsep_sim.cfd.gas_wall at three TC-A stations (throat, one convergent and one divergent station).
Formulas in docs/models/fast-gas-wall.md (Hand calculation). No solver code is used: the edge state comes from the isentropic area-Mach relation solved here
by bisection; h from Bartz 1957 Eq 7 and from a flat plate with Eckert's reference temperature. The solver and CFD values are read from files.
Needs data/verification/gas_wall/tca_b1_solver_profile.csv and b1_tca_stations.csv (tools/validate_gas_wall.py b1).
Writes data/verification/gas_wall/handcalc.csv. Usage: python tools/gas_wall_handcalc.py"""
import csv
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data/verification/gas_side_study/send"
OUT = ROOT / "data/verification/gas_wall"
STATIONS = [("convergent", "A/A* 2.0 (subsonic)", 2.0, -1), ("throat", "x = 0", 1.0, 0), ("divergent", "A/A* 3.0 (supersonic)", 3.0, 1)]


def read(path):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(l for l in f if not l.startswith("#")))
    num = lambda v: float(v) if v != "" else np.nan
    return {k: np.array([num(r[k]) for r in rows]) for k in rows[0] if k != "band"}


def area_ratio(M, g):
    return (1.0 / M) * ((2.0 / (g + 1.0)) * (1.0 + 0.5 * (g - 1.0) * M * M)) ** ((g + 1.0) / (2.0 * (g - 1.0)))


def mach(eps, g, sup):
    lo, hi = (1.0, 30.0) if sup else (1e-6, 1.0)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if (area_ratio(mid, g) > eps) == sup:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def main():
    gp = {r["quantity"]: float(r["value"]) for r in csv.DictReader(open(PACK / "gas_properties.csv", encoding="utf-8"))}
    ct = np.loadtxt(PACK / "contour_tca.csv", delimiter=",", skiprows=1, encoding="utf-8")
    xc, rc = ct[:, 0], ct[:, 1]
    p0, T0, g, R, cp, mu0, Pr = (gp[k] for k in ("pc_Pa", "T0_K", "gamma", "R_J_kgK", "cp_J_kgK", "mu0_Pa_s", "Pr"))
    rt = rc.min()
    D, rcurv = 2 * rt, 4 * rt
    Gs = p0 * math.sqrt(g / (R * T0)) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))
    prof = read(OUT / "tca_b1_solver_profile.csv")
    st = read(OUT / "b1_tca_stations.csv")
    seg = np.concatenate(([0.0], np.cumsum(np.hypot(np.diff(xc), np.diff(rc)))))
    xt = xc[np.argmin(rc)]
    out = []
    for name, desc, eps, side in STATIONS:
        sel = (xc < xt) if side < 0 else (xc > xt)
        if side == 0:
            x, r = 0.0, rt
        else:
            ar = (rc / rt) ** 2
            idx = np.nonzero(sel)[0]
            x = float(np.interp(eps, ar[idx][::-1], xc[idx][::-1])) if side < 0 else float(np.interp(eps, ar[idx], xc[idx]))
            r = float(np.interp(x, xc, rc))
        e = (r / rt) ** 2
        M = 1.0 if side == 0 else mach(e, g, side > 0)
        f = 1 + 0.5 * (g - 1) * M * M
        T = T0 / f
        p = p0 * f ** (-g / (g - 1))
        rho = p / (R * T)
        U = M * math.sqrt(g * R * T)
        taw = T0 * (1 + Pr ** (1 / 3) * 0.5 * (g - 1) * M * M) / f
        tw = float(np.interp(x * 1e3, st["x_mm"], st["Tw_K"]))
        sigma = (0.5 * tw / T0 * f + 0.5) ** -0.68 * f ** -0.12
        h_b = 0.026 / D ** 0.2 * mu0 ** 0.2 * cp / Pr ** 0.6 * Gs ** 0.8 * (D / rcurv) ** 0.1 * (rt ** 2 / r ** 2) ** 0.9 * sigma
        q_b = h_b * (T0 - tw)
        s = float(np.interp(x, xc, seg))
        tstar = T * (1 + 0.5 * (tw / T - 1) + 0.22 * (taw / T - 1))
        rho_s, mu_s = p / (R * tstar), mu0 * (tstar / T0) ** 0.6
        re_s = rho_s * U * s / mu_s
        h_f = 0.0296 * re_s ** -0.2 * Pr ** (-2 / 3) * rho_s * U * cp
        q_f = h_f * (taw - tw)
        xs = x
        row = dict(station=name, where=desc, x_mm=x * 1e3, r_mm=r * 1e3, A_over_Astar=e, run_length_mm=s * 1e3, Tw_K=tw, M_hand=M, p_hand_over_p0=p / p0, T_hand_K=T,
                   rho_u_hand=rho * U, rho_u_hand_check_Gstar_over_eps=Gs / e, Taw_hand_K=taw,
                   M_solver_1d=float(np.interp(xs, prof["x"], prof["mach_1d"])), M_solver_euler=float(np.interp(xs, prof["x"], prof["mach_edge"])),
                   rho_u_solver_1d=float(np.interp(xs, prof["x"], prof["rho_u_1d"])), rho_u_solver_euler=float(np.interp(xs, prof["x"], prof["rho_u_edge"])),
                   Taw_solver_1d=float(np.interp(xs, prof["x"], prof["T_aw_1d"])), Taw_solver_euler=float(np.interp(xs, prof["x"], prof["T_aw"])),
                   h_bartz_hand=h_b, q_bartz_hand=q_b, Re_star_flat_plate=re_s, h_flat_plate_hand=h_f, q_flat_plate_hand=q_f,
                   h_solver_1d=float(np.interp(xs, prof["x"], prof["h_1d"])), h_solver_euler=float(np.interp(xs, prof["x"], prof["h"])),
                   q_solver_1d=float(np.interp(xs, prof["x"], prof["q_1d"])), q_solver_euler=float(np.interp(xs, prof["x"], prof["q"])),
                   Re_theta_solver=float(np.interp(xs, prof["x"], prof["re_theta"])), H_solver=float(np.interp(xs, prof["x"], prof["H"])),
                   phi_over_theta_solver=float(np.interp(xs, prof["x"], prof["phi"]) / np.interp(xs, prof["x"], prof["theta"])),
                   Re_theta_flat_plate_hand=0.036 * re_s ** 0.8,
                   q_cfd_SA=float(np.interp(x * 1e3, st["x_mm"], st["q_SA"])), q_cfd_SST=float(np.interp(x * 1e3, st["x_mm"], st["q_SST"])))
        for k in ("q_solver_euler", "q_solver_1d", "q_bartz_hand", "q_flat_plate_hand"):
            row[k + "_over_cfd_SA"] = row[k] / row["q_cfd_SA"]
        row["h_solver_euler_over_h_flat_plate_hand"] = row["h_solver_euler"] / h_f
        row["h_solver_1d_over_h_flat_plate_hand"] = row["h_solver_1d"] / h_f
        pt, ret = row["phi_over_theta_solver"], row["Re_theta_solver"]
        c_phi = 0.0128 * (pt * ret) ** -0.25 * (taw / T) ** -0.6
        fk = 5 * (Pr - 1 + math.log((5 * Pr + 1) / 6))
        parts = dict(f_phi_over_theta=pt ** -0.15, f_re_theta=(ret / row["Re_theta_flat_plate_hand"]) ** -0.25, f_taw_over_T=(taw / T) ** -0.6,
                     f_von_karman_over_colburn=Pr ** (2 / 3) / (1 + math.sqrt(c_phi) * fk), f_rho_edge_over_rho_star=tstar / T)
        row.update(parts)
        row["h_ratio_from_factors"] = float(np.prod(list(parts.values())))
        row["q_solver_euler_over_q_bartz_hand"] = row["q_solver_euler"] / q_b
        row["q_solver_euler_over_q_flat_plate_hand"] = row["q_solver_euler"] / q_f
        row["q_solver_1d_over_q_flat_plate_hand"] = row["q_solver_1d"] / q_f
        out.append(row)
    with open(OUT / "handcalc.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        for r_ in out:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r_.items()})
    for r_ in out:
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r_.items()})


if __name__ == "__main__":
    main()
