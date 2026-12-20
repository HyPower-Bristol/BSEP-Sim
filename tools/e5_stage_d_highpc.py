# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 stage D: find a regen-only (no film) IPA-cooled layout above 40 bar.

User constraints (2026-12-12): no film; thrust free (AEL fuel flow <= 1.3 kg/s caps it); 1.5 x 1.5 mm channels are
manufacturable; multi-pass and spiral channels in scope. Stage C showed the coolant side, not the liner, is the
bottleneck at 40 bar (T_wc ~ 900 K, u ~ 27 m/s, jacket dP 4 bar of ~29 available), so this grid raises coolant velocity
with interleaved passes (velocity x passes for a given channel) and steep helices (fewer starts at the same normal
pitch). Channel width and rib are specified NORMAL to the channel: circumferential pitch = (w_n + b_n)/cos(helix).
Everything else as stage B (tools/e5_stage_b_trade.py): E4-heritage chamber, R1 4 r_t, Rao bell, eta_c* 0.94.
"""
import math
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd

from e5_stage_b_trade import AEL, ETA, r_t_estimate, rao_angles, stage_a

RIB_N = 1.1e-3          # normal rib, E4 as-built throat rib


def make_config(thrust, pc_bar, wall, w_n, h, helix, passes, of=None, dp_inj=0.2, n_stations=50, rib_n=RIB_N,
                coolant="IPA", dp_orifice_ox=0.0, constant_width=False, h_far=None, contraction=6.17, l_star=0.80):
    pc = pc_bar * 1e5
    of_opt, eps = stage_a(pc_bar)
    of = of_opt if of is None else of
    tn, te = rao_angles(eps, 85)
    r_t = r_t_estimate(thrust, pc, of, eps)
    r_c, r_e = r_t * math.sqrt(contraction), r_t * math.sqrt(eps)
    c = math.cos(math.radians(helix))
    n = int(2 * math.pi * (r_t + wall) * c / (w_n + rib_n)) // passes * passes
    if n < passes:
        raise ValueError("fewer channels than passes")
    pitch = lambda r: 2 * math.pi * (r + wall) / n               # noqa: E731  circumferential
    w_c = lambda r: pitch(r) - rib_n / c                         # noqa: E731  circumferential width, normal rib fixed
    layout = "single" if passes == 1 else "multi_pass"

    def circuit(cool_name, x_from="injector", x_to="exit"):
        return dict(coolant=cool_name, n_channels=n, layout=layout, passes=max(passes, 2), direction="counter",
                    x_from=x_from, x_to=x_to,
                    width=(dict(chamber=w_n / c, throat=w_n / c, exit=w_n / c) if constant_width
                           else dict(chamber=w_c(r_c), throat=w_n / c, exit=w_c(r_e))),
                    height=dict(chamber=h_far or h, throat=h, exit=h_far or h), wall=dict(chamber=wall, throat=wall, exit=wall),
                    helix_deg=helix, p_in=None, T_in=293.15 if cool_name == "IPA" else 90.17,
                    correlation="dittus_boelter" if cool_name == "IPA" else "spencer_rousar", n_stations=n_stations)
    if coolant == "DUAL":         # LOx cools throat and nozzle (x >= -2 r_t), IPA cools the chamber upstream
        cools = [circuit("IPA", "injector", -2 * r_t), circuit("LOX", -2 * r_t, "exit")]
    else:
        cools = [circuit(coolant)]
    return dict(name=f"D_F{thrust/1e3:.1f}_P{pc_bar:.0f}_t{wall*1e3:.1f}_w{w_n*1e3:.1f}h{h*1e3:.1f}_hx{helix:g}"
                     f"_x{passes}_of{of:.2f}_{coolant}",
                operating=dict(pc=pc, of=of, eta_cstar=ETA),
                chamber=dict(thrust=thrust, eps=eps, contraction=contraction, l_star=l_star, theta_conv_deg=30.0,
                             r_cu_over_rt=1.0, r1_over_rt=4.0, r2_over_rt=0.382, divergent="parabola",
                             theta_n_deg=tn, theta_e_deg=te, l_frac=0.85),
                cooling=cools, feed=dict(dp_inj_over_pc_fuel=dp_inj, dp_inj_over_pc_ox=dp_inj,
                                         dp_orifice_ox=dp_orifice_ox, **AEL),
                structures=dict())


def run_case(kw):
    import warnings
    warnings.filterwarnings("ignore")
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    row = dict(kw)
    kw = dict(kw)
    ratio = kw.pop("ratio", 1.0)        # requirement what-if only: measured/Bartz-1957 flux ratio via scaled C
    from bsep_sim.heat import bartz
    bartz.C_BARTZ_1957 = 0.026 * ratio    # set every call: worker processes are reused across cases
    try:
        d = make_config(**kw)
        row.update(case=d["name"], n_channels=d["cooling"][0]["n_channels"], of=d["operating"]["of"],
                   eps=d["chamber"]["eps"])
        r = analyze(EngineConfig.model_validate(d))
        row.update({k: float(v) for k, v in r.summary.items() if isinstance(v, (float, int, np.floating))})
        row["u_max"] = float(max(np.max(leg.arrays()["velocity"]) for c in r.circuits for leg in c["legs"]))
        row["flags"] = " | ".join(f for f in r.flags if f.startswith(("FEED", "STRUCT", "NOZZLE", "subcooled", "bulk")))
        row["error"] = ""
    except Exception as e:
        row["error"] = f"{type(e).__name__}: {e}"[:300]
    return row


def grid(name):
    if name == "passes":
        return [dict(thrust=8e3, pc_bar=P, wall=0.5e-3, w_n=1.5e-3, h=1.5e-3, helix=hx, passes=n, of=of)
                for P in (40, 50, 60) for hx in (30.0, 50.0, 65.0) for n in (1, 2, 3) for of in (None, 1.5)]
    if name == "thin":            # liner conduction dominates once T_wc ~ 750 K: 0.3/0.4 mm liner on feed-feasible layouts
        return [dict(thrust=8e3, pc_bar=P, wall=t, w_n=1.5e-3, h=1.5e-3, helix=hx, passes=n, of=1.5)
                for P in (40, 45, 50) for t in (0.3e-3, 0.4e-3) for hx, n in ((30.0, 3), (50.0, 2), (65.0, 1), (40.0, 2))]
    if name == "w08":             # user liner limit 0.8 mm: passes x spirals x coolant, 40 bar, 8 kN, O/F 1.5
        base = dict(thrust=8e3, pc_bar=40, wall=0.8e-3, w_n=1.5e-3, h=1.5e-3, of=1.5)
        return ([dict(base, helix=hx, passes=n, coolant="IPA") for hx in (30.0, 50.0, 65.0) for n in (1, 2, 3)]
                + [dict(base, helix=hx, passes=n, coolant=cl) for cl in ("LOX", "DUAL")
                   for hx in (30.0, 65.0) for n in (1, 2)])
    if name == "w08ox":           # LOx circuits with the jacket held >= 60 bar (O2 critical 50.4 bar) by an ox orifice
        base = dict(thrust=8e3, pc_bar=40, wall=0.8e-3, w_n=1.5e-3, h=1.5e-3, of=1.5, dp_orifice_ox=12e5)
        return [dict(base, helix=hx, passes=n, coolant=cl) for cl in ("LOX", "DUAL")
                for hx in (30.0, 65.0) for n in (1, 2)]
    if name == "thrust60":        # 60 bar (user Isp target), thrust sweep incl. ~2 kN (user preference), 0.8 mm liner,
        #                           constant 1.5 mm channels, 1.5 mm tall at the throat growing to 3 mm off the throat
        base = dict(pc_bar=60, wall=0.8e-3, w_n=1.5e-3, h=1.5e-3, h_far=3.0e-3, of=1.5, constant_width=True)
        return [dict(base, thrust=F, helix=hx, passes=n) for F in (1.5e3, 2e3, 3e3, 4e3, 6e3, 8e3)
                for hx, n in ((45.0, 1), (65.0, 1), (50.0, 2))]
    if name == "ratio60":         # REQUIREMENT table: flux ratio needed at 60 bar vs thrust (not a model)
        base = dict(pc_bar=60, wall=0.8e-3, w_n=1.5e-3, h=1.5e-3, h_far=3.0e-3, of=1.5, constant_width=True,
                    helix=65.0, passes=1)
        return [dict(base, thrust=F, ratio=r) for F in (2e3, 4e3, 8e3) for r in (0.2, 0.25, 0.3, 0.35, 0.45)]
    raise ValueError(name)


def main(name="passes", workers=8):
    cases = grid(name)
    out = ROOT / f"data/e5/stage_d_{name}.csv"
    rows = []
    with ProcessPoolExecutor(workers) as ex:
        futs = [ex.submit(run_case, c) for c in cases]
        for i, f in enumerate(as_completed(futs)):
            rows.append(f.result())
            r = rows[-1]
            print(f"[{i+1}/{len(cases)}] {r.get('case', r)}: T_wg={r.get('T_wg_max', float('nan')):.0f} "
                  f"T_wc={r.get('T_wc_max', float('nan')):.0f} u={r.get('u_max', float('nan')):.0f} "
                  f"{r['error'][:90]}", flush=True)
            pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["passes"]))
