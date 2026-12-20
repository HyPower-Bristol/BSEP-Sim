# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 chug: the conditional criterion (Wenzel-Szuch, shared total lag) against the combustion lags that the held
literature gives. Writes data/e5/e5_chug_conditional.csv.

E5: Pc 60 bar, O/F 1.5, eps 9.069, L* 0.80 m, equal dP/Pc on both circuits, injector exponent a = b = 1/2 (swirl Cd
nearly constant: the friction-model exponent is computed below for the record). K = A_o + B_f = a/x (c* terms cancel).
theta_g = L*/(Gamma^2 c*) from CEA (ideal), and divided by eta_c* 0.94 (theta_g with T0 = Tc eta^2, c* = eta c*_ideal).

Lags (none is LOx/IPA swirl coax at 60 bar; see docs/models/stability.md):
  Matthews LOX/ethanol total lag, SP-194 Fig 6.2.2a, three points at 21-41 bar (read from the figure), and the same law
      extended in log-log to 60 bar: an EXTRAPOLATION with no data behind it (Fig 6.2.2b says the trend does not hold above
      the critical pressure; LOx is 50.4 bar).
  Supercritical coaxial total lags, SP-194 Fig 6.2.2b, 0.86-2.50 ms (1000-2500 psia; propellants not read).
  Fastrac LOX/RP-1 50 %-vaporisation lags (Rocker 2002, NTRS 20020050537 p.7 and Fig 8): the text gives 3.00775e-2 s (LOx)
      and 3.58088e-2 s (RP-1), Fig 8 prints the same digits in msec. Both readings are carried. These are Priem-Heidmann
      vaporisation estimates, not measurements, and the Fastrac engine was stable in mainstage with dP/Pc 0.19-0.20.
  Szuch TN D-5303 mixing time (LOx/GH2, 250 psia): 0.2 and 0.5 ms; part of a total lag only, context.
"""
import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bsep_sim.stability import chug
from bsep_sim.thermochem import cea

PC, OF, EPS, LSTAR, ETA = 60.0e5, 1.5, 9.069250827225751, 0.80, 0.94
DFH = "snelson_skinner_1961"
XS = (0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50)


def lags():
    L = [("Matthews LOX/ethanol 21 bar (301 psia) data", chug.MATTHEWS_LOX_ETHANOL[0][1], "data"),
         ("Matthews LOX/ethanol 29 bar (424 psia) data", chug.MATTHEWS_LOX_ETHANOL[1][1], "data"),
         ("Matthews LOX/ethanol 41 bar (595 psia) data", chug.MATTHEWS_LOX_ETHANOL[2][1], "data"),
         ("Matthews law extended to 60 bar", chug.total_lag_matthews(PC, allow_extrapolation=True), "EXTRAPOLATED"),
         ("supercritical coaxial total lag, lowest (Fig 6.2.2b)", 0.86e-3, "data, other propellants"),
         ("supercritical coaxial total lag, highest (Fig 6.2.2b)", 2.50e-3, "data, other propellants"),
         ("Fastrac LOX 50 % vaporisation, Fig 8 reading (msec)", 3.00775e-3, "estimate"),
         ("Fastrac RP-1 50 % vaporisation, Fig 8 reading (msec)", 3.58088e-3, "estimate"),
         ("Fastrac LOX 50 % vaporisation, text reading (x1e-2 s)", 3.00775e-2, "estimate"),
         ("Fastrac RP-1 50 % vaporisation, text reading (x1e-2 s)", 3.58088e-2, "estimate")]
    return L


def main():
    perf = cea.performance(PC, OF, EPS, DFH)
    th_id = chug.gas_residence_time_gamma(LSTAR, perf.cstar, perf.gamma_chamber)
    rows = []
    for th_name, th in (("ideal", th_id), ("eta_c* 0.94", th_id / ETA)):
        for x in XS:
            chug.gains(x, x, OF, 0.0)
            K = 0.5 / x
            tc = chug.single_lag_critical_tau(K, th)
            rows.append(dict(kind="criterion", theta_g=th_name, theta_g_ms=th * 1e3, dp_over_pc=x, K=K,
                             tau_crit_ms=tc * 1e3 if math.isfinite(tc) else math.nan, unconditional=K <= 1.0))
        for name, tau, basis in lags():
            xmin = chug.min_dp_over_pc_equal(th, tau)
            row = dict(kind="lag", theta_g=th_name, theta_g_ms=th * 1e3, lag=name, basis=basis, tau_ms=tau * 1e3,
                       min_dp_over_pc_stable=xmin)
            for x in (0.15, 0.20, 0.30):
                ok, tc = chug.stable_for_total_lag(chug.Gains(0.5 / x * 0.5, 0.5 / x * 0.5), th, tau)
                row[f"stable_at_{x}"] = ok
                row[f"tau_crit_over_tau_at_{x}"] = tc / tau if math.isfinite(tc) else math.inf
            rows.append(row)
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(ROOT / "data/e5/e5_chug_conditional.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"c* ideal {perf.cstar:.1f} m/s, gamma {perf.gamma_chamber:.4f}, theta_g ideal {th_id * 1e3:.3f} ms, "
          f"with eta {th_id / ETA * 1e3:.3f} ms")
    for r in rows:
        if r["kind"] == "criterion":
            print(f"{r['theta_g']:12s} x={r['dp_over_pc']:.2f} K={r['K']:.2f} tau_crit={r['tau_crit_ms']:.3f} ms")
    for r in rows:
        if r["kind"] == "lag":
            print(f"{r['theta_g']:12s} {r['lag']:55s} tau={r['tau_ms']:.3f} ms xmin={r['min_dp_over_pc_stable']:.3f} "
                  f"stable@0.2={r['stable_at_0.2']} ratio@0.2={r['tau_crit_over_tau_at_0.2']:.2f}")


if __name__ == "__main__":
    main()
