# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Input pack for the 2-D axisymmetric gas-side CFD of E5 (Windows host): contour, gas properties and wall
temperature boundary condition, plus the frozen BSEP Bartz predictions kept on the Mac for a blind comparison.
Gas model matches Bartz's own assumptions (frozen composition, constant cp and Pr, mu ~ T^omega with omega 0.6,
T0 = Tc eta_c*^2 as BSEP uses) so the CFD-vs-Bartz difference isolates boundary-layer physics (acceleration,
curvature, history, wall-temperature effect). Writes data/verification/gas_side_2d/."""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import numpy as np  # noqa: E402
import yaml  # noqa: E402
from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.heat import bartz  # noqa: E402
from bsep_sim.thermochem import cea  # noqa: E402

OUT = ROOT / "data/verification/gas_side_2d"
CFG = ROOT / "configs/e5_60bar_2kN.yaml"


def run(scale):
    bartz.C_BARTZ_1957 = 0.026 * scale
    d = yaml.safe_load(open(CFG))
    d["structures"] = None
    r = analyze(EngineConfig.model_validate(d))
    bartz.C_BARTZ_1957 = 0.026
    legs = [leg.arrays() for c in r.circuits for leg in c["legs"]]
    keys = [k for k in legs[0] if np.ndim(legs[0][k]) == 1]
    a = {k: np.concatenate([np.asarray(L[k]) for L in legs]) for k in keys}
    o = np.argsort(a["x"])
    return r, {k: v[o] for k, v in a.items()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    r23, a23 = run(0.247)
    r10, a10 = run(1.0)
    cfg, con = r23.config, r23.contour
    o = cfg.operating
    tr = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    perf = r23.perf
    t0 = perf.tc * o.eta_cstar ** 2
    R = 8314.462618 / perf.mw_chamber          # not cp (g-1)/g: cp is frozen, gamma_chamber is equilibrium
    gamma = tr.cp / (tr.cp - R)                # frozen gamma, consistent with cp and R
    x0, x1 = float(con.x_injector), float(con.x_exit)
    xs = np.unique(np.concatenate([np.arange(x0, -0.010, 0.5e-3), np.arange(-0.010, 0.010, 0.05e-3),
                                   np.arange(0.010, x1, 0.5e-3), [x1]]))   # 0.05 mm across the throat arcs
    with open(OUT / "contour_e5.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["x_m (0 = throat, injector face at min x)", "r_wall_m"])
        for x in xs:
            w.writerow([f"{x:.6f}", f"{float(con.radius(x)):.6f}"])
    gas = dict(pc_Pa=o.pc, of=o.of, mdot_total_kg_s=float(r23.mdot), T0_K=t0, Tc_ideal_K=float(perf.tc),
               eta_cstar=o.eta_cstar, gamma=float(gamma), cp_J_kgK=float(tr.cp), R_J_kgK=float(R),
               mu0_Pa_s=float(tr.mu), Pr=float(tr.pr), mu_exponent_omega=0.6, r_throat_m=float(con.r_t),
               throat_curvature_upstream_m=float(cfg.chamber.r1_over_rt * con.r_t))
    with open(OUT / "gas_properties.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["quantity", "value", "note"])
        notes = dict(T0_K="driving total temperature = Tc eta_c*^2 (BSEP basis)", mu0_Pa_s="at T0; mu = mu0 (T/T0)^omega",
                     cp_J_kgK="frozen chamber, held constant", Pr="frozen chamber, held constant",
                     R_J_kgK="universal gas constant / CEA chamber MW; gamma = cp/(cp-R)", throat_curvature_upstream_m="R1 = r1_over_rt * r_t")
        for k, v in gas.items():
            w.writerow([k, v, notes.get(k, "")])
    with open(OUT / "wall_temperature_bc.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["x_m", "T_wall_K (BSEP 2.3x basis hot-wall temperature, isothermal-wall BC)"])
        for x, T in zip(a23["x"], a23["T_wg"]):
            w.writerow([f"{x:.6f}", f"{T:.2f}"])
    with open(OUT / "bsep_bartz_predictions_FROZEN.csv", "w", newline="") as f:   # stays on the Mac
        w = csv.writer(f)
        w.writerow(["x_m", "T_wall_K", "q_bartz_scale1_W_m2", "h_g_bartz_scale1_W_m2K", "q_scale0247_W_m2", "h_g_scale0247_W_m2K"])
        np.interp(a23["x"], a10["x"], a10["q"])
        for x, T, q23 in zip(a23["x"], a23["T_wg"], a23["q"]):
            # Bartz at scale 1 evaluated at the SAME wall temperature as the CFD BC (h scales linearly with C)
            h1 = q23 / 0.247 / (t0 - T)
            w.writerow([f"{x:.6f}", f"{T:.2f}", f"{h1 * (t0 - T):.1f}", f"{h1:.2f}", f"{q23:.1f}", f"{q23 / (t0 - T):.2f}"])
    print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in gas.items()})
    print("x range", xs[0], xs[-1], "wall BC points", len(a23["x"]), "T_wall range", a23["T_wg"].min().round(0), a23["T_wg"].max().round(0))


if __name__ == "__main__":
    main()
