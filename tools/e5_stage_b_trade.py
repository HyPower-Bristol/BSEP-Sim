# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 stage B: thermal / structural / feed trade over coolant layout, thrust, Pc and hot-wall thickness.

Fixed inputs and their sources (docs/e5/design-study.md):
  AEL J1 ICD AEDN-1665 Iss 8: IPA 80 bar(g), 1.3 kg/s; LOx 95 bar(g), 7.0 kg/s; thrust table to 8 kN.
  injector dP/Pc = 0.20 both circuits (MASTER_PLAN 0.15-0.20; Wenzel-Szuch gives conditional stability there).
  eta_c* = 0.94 (injector/efficiency.e5_statement central value, swirl-coax literature 0.90-0.97, UNVALIDATED).
  O/F, eps: stage A optimum per Pc (CEA shifting, Pe = Pa).
  Heritage chamber from E4 CAD: contraction 6.17, L* 0.80 m, theta_conv 30 deg, r_cu = 1 r_t (E4 value not
  measured: Huzel default), r2 = 0.382 r_t (Rao), r1 = 2.0 r_t (throat Cd measured band), 80 % parabola with
  Fig 4-14 angles interpolated in log(eps) between the 5 and 20 nodes (eps < 5: extrapolated, flagged).
  Channels: rib 1.1 mm everywhere (E4 as-built throat rib), throat width and height from the GEOM set,
  width elsewhere = local pitch - rib; E4 demonstrated hot wall 0.8 mm; 0.5 mm included as an undemonstrated option.
Each case runs bsep_sim.engine.analysis.analyze with structures; results to data/e5/stage_b_trade.csv.
"""
import math
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

AEL = dict(p_fuel_delivery=80e5 + 101325.0, p_ox_delivery=95e5 + 101325.0, mdot_fuel_max=1.3, mdot_ox_max=7.0)
ETA = 0.94
RIB = 1.1e-3
FIG414_80 = {5.0: (23.3, 13.4), 20.0: None}


def rao_angles(eps, lf=80):
    """theta_n, theta_e [deg] from SP-125 Fig 4-14 nodes (eps 5/20/50), linear in log(eps); eps < 5 extrapolated from
    the 5-20 segment (flagged). lf 85 = mean of the 80 and 90 % curves (contour shape only; performance uses Fig 4-12)."""
    d = pd.read_csv(ROOT / "data/extracted/nozzle/19710019929_Fig4-14_parabola_wall_angles.csv", comment="#")
    if lf == 85:
        a, b = rao_angles(eps, 80), rao_angles(eps, 90)
        return 0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])
    d = d[d.Lf_percent == lf].sort_values("eps")
    le = np.log(d.eps.values)
    out = []
    for col in ("theta_n_deg", "theta_e_deg"):
        y = d[col].values
        if eps >= 5:
            out.append(float(np.interp(math.log(eps), le, y)))
        else:
            out.append(float(np.polyval(np.polyfit(le[:2], y[:2], 1), math.log(eps))))
    return tuple(out)


def stage_a(pc_bar):
    a = pd.read_csv(ROOT / "data/e5/stage_a_performance.csv")
    a = a[a.dfh == "chao_rossini_1965"].sort_values("pc_bar")
    return float(np.interp(pc_bar, a.pc_bar, a.of_opt)), float(np.interp(pc_bar, a.pc_bar, a.eps_opt))


def r_t_estimate(thrust, pc, of, eps):
    from bsep_sim.thermochem import cea
    p = cea.performance(pc, of, eps, "chao_rossini_1965", p_amb_pa=101325.0, fuel_T=293.15)
    cstar = ETA * p.cstar
    mdot = thrust / (cstar * p.cf_amb)
    return math.sqrt(mdot * cstar / pc / math.pi)


def make_config(layout, thrust, pc_bar, wall, w_t, h, n_stations=60, dp_inj=0.20, r1=2.0, helix=0.0, of=None,
                gas="bartz_1957", dp_orifice=0.0):
    pc = pc_bar * 1e5
    of_opt, eps = stage_a(pc_bar)
    of = of_opt if of is None else of
    tn, te = rao_angles(eps)
    r_t = r_t_estimate(thrust, pc, of, eps)
    r_c, r_e = r_t * math.sqrt(6.17), r_t * math.sqrt(eps)
    n = int(2 * math.pi * (r_t + wall) / (w_t + RIB)) // 2 * 2
    pitch = lambda r: 2 * math.pi * (r + wall) / n           # noqa: E731
    coolant, lay = layout.split("_")
    cool = dict(coolant=coolant, n_channels=n, layout="single" if lay == "counter" else "up_and_back",
                direction="counter" if lay == "counter" else "co",
                width=dict(chamber=pitch(r_c) - RIB, throat=pitch(r_t) - RIB, exit=pitch(r_e) - RIB),
                height=dict(chamber=h, throat=h, exit=h), wall=dict(chamber=wall, throat=wall, exit=wall),
                p_in=None, T_in=293.15 if coolant == "IPA" else 90.17, helix_deg=helix,
                correlation="dittus_boelter" if coolant == "IPA" else "spencer_rousar", n_stations=n_stations)
    tag = "" if (r1, helix, of) == (2.0, 0.0, of_opt) else f"_R{r1:g}_hx{helix:g}_of{of:.2f}"
    tag += "" if gas == "bartz_1957" else "_C1965"
    return dict(name=f"{layout}_F{thrust/1e3:.0f}_P{pc_bar:.0f}_t{wall*1e3:.1f}_w{w_t*1e3:.1f}h{h*1e3:.1f}{tag}",
                operating=dict(pc=pc, of=of, eta_cstar=ETA),
                chamber=dict(thrust=thrust, eps=eps, contraction=6.17, l_star=0.80, theta_conv_deg=30.0,
                             r_cu_over_rt=1.0, r1_over_rt=r1, r2_over_rt=0.382, divergent="parabola",
                             theta_n_deg=tn, theta_e_deg=te, l_frac=0.8),
                cooling=[cool], feed=dict(dp_inj_over_pc_fuel=dp_inj, dp_inj_over_pc_ox=dp_inj,
                                          dp_orifice_fuel=dp_orifice, **AEL),
                structures=dict(), gas_side_constant=gas)


def run_case(args):
    import warnings
    warnings.filterwarnings("ignore")
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    layout, thrust, pc_bar, wall, w_t, h = args[:6]
    extra = args[6] if len(args) > 6 else {}
    d = make_config(*args[:6], **extra)
    row = dict(case=d["name"], layout=layout, thrust=thrust, pc_bar=pc_bar, wall_mm=wall * 1e3, w_t_mm=w_t * 1e3,
               h_mm=h * 1e3, r1_over_rt=d["chamber"]["r1_over_rt"], helix_deg=d["cooling"][0]["helix_deg"], n_channels=d["cooling"][0]["n_channels"], of=d["operating"]["of"],
               eps=d["chamber"]["eps"])
    try:
        r = analyze(EngineConfig.model_validate(d))
        row.update({k: float(v) for k, v in r.summary.items() if isinstance(v, (float, int, np.floating))})
        row["flags"] = " | ".join(f for f in r.flags if f.isupper() or f.startswith(("FEED", "STRUCT", "NOZZLE",
                                                                                      "subcooled", "bulk IPA")))
        row["error"] = ""
    except Exception as e:                       # record infeasible / failed cases with the model's own message
        row["error"] = f"{type(e).__name__}: {e}"[:300]
    return row


def main(grid="coarse", workers=8):
    if grid == "coarse":
        cases = [(lay, F, P, t, 2.0e-3, 2.0e-3) for lay in ("IPA_counter", "IPA_ub", "LOX_counter", "LOX_ub")
                 for F in (4e3, 8e3) for P in (30, 40, 50, 60, 70) for t in (0.8e-3, 0.5e-3)]
    elif grid == "chan":          # coolant-side sensitivity: IPA counterflow, 8 kN, 50 bar, 0.5 mm wall
        cases = [("IPA_counter", 8e3, 50, 0.5e-3, w, h) for w, h in
                 ((2.0e-3, 2.0e-3), (1.5e-3, 1.5e-3), (1.2e-3, 1.2e-3), (1.0e-3, 1.0e-3), (1.0e-3, 2.0e-3),
                  (0.8e-3, 1.5e-3), (1.5e-3, 1.0e-3), (0.8e-3, 0.8e-3))]
    elif grid == "regen_only":    # stage C: highest Pc that closes on regen alone (no film credit), IPA only
        cases = [(lay, F, P, t, w, h) for lay in ("IPA_counter", "IPA_ub") for F in (4e3, 6e3, 8e3)
                 for P in (20, 25, 30, 35) for t in (0.5e-3, 0.8e-3)
                 for w, h in ((0.8e-3, 0.8e-3), (1.0e-3, 1.0e-3), (1.0e-3, 1.5e-3))]
    elif grid == "levers":        # stage C refinement: film-free levers at 8 kN, 0.5 mm liner, 0.8 x 0.8 mm channels
        cases = [(lay, 8e3, P, 0.5e-3, 0.8e-3, 0.8e-3, dict(r1=r1, helix=hx, of=of))
                 for lay in ("IPA_counter", "IPA_ub") for P in (20, 25, 30) for r1 in (2.0, 4.0)
                 for hx in (0.0, 30.0) for of in (None, 1.75)]
    elif grid == "design":        # stage C: all film-free levers combined, 8 kN, 0.5 mm liner, R1 4 r_t, 30 deg helix
        cases = [(lay, 8e3, P, 0.5e-3, w, w, dict(r1=4.0, helix=30.0, of=1.75))
                 for lay, w in (("IPA_counter", 0.8e-3), ("IPA_counter", 1.0e-3), ("IPA_ub", 1.0e-3),
                                ("IPA_ub", 1.2e-3)) for P in (20, 22, 24, 26)]
    elif grid == "c1965":         # sensitivity: E5 baseline layout with the Bartz 1965 constant, Pc 20-34 bar
        cases = [("IPA_counter", 8e3, P, 0.5e-3, 0.8e-3, 0.8e-3,
                  dict(r1=4.0, helix=30.0, of=1.75, gas="bartz_1965", dp_inj=0.6, dp_orifice=55e5 - 1.6 * P * 1e5))
                 for P in (20, 24, 28, 32)]
    elif grid == "high_pc":       # stage D: 40-80 bar exploration (user: thrust free, 1.5 mm channels allowed)
        cases = [(lay, F, P, t, w, 1.5e-3, dict(r1=4.0, helix=30.0, of=of))
                 for lay in ("IPA_counter", "LOX_counter") for F in (5e3, 10e3) for P in (40, 60, 80)
                 for t in (0.4e-3, 0.5e-3) for w in (0.8e-3, 1.5e-3) for of in (None, 1.5)]
    else:
        raise ValueError(grid)
    out = ROOT / f"data/e5/stage_b_trade_{grid}.csv"
    rows = []
    with ProcessPoolExecutor(workers) as ex:
        futs = [ex.submit(run_case, c) for c in cases]
        for i, f in enumerate(as_completed(futs)):
            rows.append(f.result())
            r = rows[-1]
            print(f"[{i+1}/{len(cases)}] {r['case']}: T_wg_max={r.get('T_wg_max', float('nan')):.0f} "
                  f"isp={r.get('isp_sl', float('nan')):.1f} {r['error'][:80]}", flush=True)
            pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["coarse"]))
