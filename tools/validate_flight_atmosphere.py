# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""US Standard Atmosphere 1976 (NASA-TM-X-74335) model vs its printed Table I (SI, geopotential altitude H).

Rows were read from page images of the primary document (PDF pp. 73-81; printed page = PDF page - 15), five
significant figures as printed; the printed precision (about 1e-5 relative) is the only measurement resolution.
Geometric altitude for the model call: Z = r0 H / (r0 - H) with r0 = 6356766 m (eq 18 inverse).
Output: data/validation/flight_atmosphere_us76_residuals.csv
"""
import csv
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.flight import atmosphere as atm  # noqa: E402

# H (m), T (K), P (mb), rho (kg/m3)
TABLE_I = [
    (0, 288.150, 1013.25, 1.2250), (11000, 216.650, 2.2632e2, 3.6392e-1), (12000, 216.650, 1.9330e2, 3.1083e-1),
    (20000, 216.650, 5.4748e1, 8.8035e-2), (25000, 221.650, 2.5110e1, 3.9466e-2), (30000, 226.650, 1.1718e1, 1.8012e-2),
    (32000, 228.650, 8.6801, 1.3225e-2), (38000, 245.450, 3.6545, 5.1869e-3), (47000, 270.650, 1.1090, 1.4275e-3),
    (51000, 270.650, 6.6938e-1, 8.6160e-4), (60000, 245.450, 2.0314e-1, 2.8832e-4), (70000, 217.450, 4.6342e-2, 7.4243e-5),
    (80000, 196.650, 8.8627e-3, 1.5701e-5), (84500, 187.650, 3.9814e-3, 7.3914e-6)]
# Table III rows (Z m, a m/s, mu Pa s, nu m2/s)
TABLE_III = [(3000, 328.58, 1.6938e-5, 1.8628e-5), (4000, 324.59, 1.6612e-5, 2.0275e-5)]


def geometric(H):
    return atm.R0_EARTH * H / (atm.R0_EARTH - H)


def run(write=True):
    rows = []
    for H, T, P, rho in TABLE_I:
        z = geometric(H)
        rows.append(dict(H_m=H, quantity="T_K", table=T, model=atm.molecular_scale_temperature(z)))
        rows.append(dict(H_m=H, quantity="P_Pa", table=P * 100.0, model=atm.pressure(z)))
        rows.append(dict(H_m=H, quantity="rho", table=rho, model=atm.density(z)))
    for Z, a, mu, nu in TABLE_III:
        rows.append(dict(H_m=Z, quantity="a_ms_(Z)", table=a, model=atm.speed_of_sound(Z)))
        rows.append(dict(H_m=Z, quantity="mu_(Z)", table=mu, model=atm.dynamic_viscosity(Z)))
        rows.append(dict(H_m=Z, quantity="nu_(Z)", table=nu, model=atm.kinematic_viscosity(Z)))
    for r in rows:
        r["rel_resid"] = r["model"] / r["table"] - 1.0
    if write:
        out = ROOT / "data/validation/flight_atmosphere_us76_residuals.csv"
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    return rows


if __name__ == "__main__":
    rows = run()
    print("max |rel resid| =", max(abs(r["rel_resid"]) for r in rows))
    for q in ("T_K", "P_Pa", "rho", "a_ms_(Z)", "mu_(Z)", "nu_(Z)"):
        print(q, max(abs(r["rel_resid"]) for r in rows if r["quantity"] == q))
