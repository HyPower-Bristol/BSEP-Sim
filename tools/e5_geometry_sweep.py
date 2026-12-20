# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 60 bar / 2 kN: chamber-geometry and 2-pass sweep.

The adopted design kept the E4 heritage chamber (contraction 6.17, L* 0.80 m, theta_conv 30 deg, upstream throat
radius 1.0 r_t) from tools/e5_stage_d_highpc.make_config; those were never swept. This sweep varies them one at a time
around the adopted single-pass 65 deg layout, and sweeps 2-pass layouts (helix 40-60 deg, far-field channel height
2-3 mm) on the adopted chamber.

Each variant runs at the gas-side scales of `tools/e5_60bar_design.py thrust` (1.0 ... 0.15). As there, the residual
needed for T_wg <= 1033 K is matched in COOLANT RISE (the quantity the 2026 fires measured), and the wall is read at
the held residuals 3.1 / 2.3 / 1.5 / 1.3x. Not modelled: the effect of L*, contraction and convergence angle on
eta_c* (held fixed at 0.94) and on injector packaging. Writes data/e5/e5_geometry_sweep.csv (all runs) and
data/e5/e5_geometry_summary.csv (one row per variant).
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd

import e5_stage_d_highpc as sd

RATIOS = (1.0, 0.77, 0.5, 0.32, 0.2, 0.15)
RESIDUALS = (3.1, 2.3, 1.5, 1.3)
BASE = dict(thrust=2e3, pc_bar=60, of=1.5, wall=0.8e-3, w_n=1.5e-3, h=1.5e-3, h_far=3.0e-3, constant_width=True,
            helix=65.0, passes=1)
CH0 = dict(contraction=6.17, l_star=0.80, theta_conv_deg=30.0, r_cu_over_rt=1.0)


def variants_lstar(L=1.2):
    """User 2026-12-12: L* at least 1.2 m, the rest open. One-at-a-time around L* = L, plus 2-pass layouts there."""
    b = dict(l_star=L)
    v = [(f"L* {L:g} baseline", {}, dict(b))]
    v += [(f"L* {L:g}, contraction {c:g}", {}, dict(b, contraction=c)) for c in (3.0, 4.0, 5.0, 8.0)]
    v += [(f"L* {L:g}, theta_conv {t:g} deg", {}, dict(b, theta_conv_deg=t)) for t in (20.0, 45.0)]
    v += [(f"L* {L:g}, r_cu {r:g} r_t", {}, dict(b, r_cu_over_rt=r)) for r in (1.5, 2.0)]
    v += [(f"L* {L:g}, contraction 4, r_cu 2 r_t", {}, dict(b, contraction=4.0, r_cu_over_rt=2.0))]
    v += [(f"L* {L:g}, 2-pass {hx:g} deg, h_far {hf*1e3:g} mm", dict(passes=2, helix=hx, h_far=hf), dict(b))
          for hx in (40.0, 50.0, 60.0) for hf in (2.0e-3, 3.0e-3)]
    v += [(f"L* 1.5, {n}", lay, dict(l_star=1.5)) for n, lay in (("baseline", {}), ("2-pass 50 deg", dict(passes=2, helix=50.0)))]
    return v


def variants_helix30(L=1.2):
    """User 2026-12-12: a version with helix at most 30 deg (printability), at L* = L. Coolant velocity is recovered by
    passes (2-3 legs in series) or wider ribs (fewer channels); channel normal width stays 1.5 mm."""
    b = dict(l_star=L)
    v = []
    for hx in (30.0, 20.0, 0.0):
        for n in (1, 2, 3):
            v.append((f"L* {L:g}, helix {hx:g}, {n}-pass", dict(helix=hx, passes=n), dict(b)))
    for rib in (2.0e-3, 3.0e-3, 4.5e-3):
        for n in (1, 2):
            v.append((f"L* {L:g}, helix 30, {n}-pass, rib {rib*1e3:g} mm", dict(helix=30.0, passes=n, rib_n=rib), dict(b)))
    return v


def variants_thermal(L=1.2):
    """User 2026-12-12: feed margin is not a constraint (more delivery pressure available). Thermal optimum at L* = L:
    helix x passes x contraction x far-field channel height."""
    v = []
    for c in (4.0, 6.17):
        for hx in (60.0, 65.0, 70.0, 75.0):
            for n in (1, 2, 3):
                for hf in (2.0e-3, 3.0e-3):
                    v.append((f"L* {L:g}, CR {c:g}, helix {hx:g}, {n}-pass, h_far {hf*1e3:g}",
                              dict(helix=hx, passes=n, h_far=hf), dict(l_star=L, contraction=c)))
    return v


def variants():
    v = [("baseline", {}, {})]
    v += [(f"contraction {c:g}", {}, dict(contraction=c)) for c in (4.0, 5.0, 8.0, 10.0)]
    v += [(f"L* {l:g} m", {}, dict(l_star=l)) for l in (0.6, 1.0, 1.2)]
    v += [(f"theta_conv {t:g} deg", {}, dict(theta_conv_deg=t)) for t in (20.0, 45.0)]
    v += [(f"r_cu {r:g} r_t", {}, dict(r_cu_over_rt=r)) for r in (1.5, 2.0)]
    v += [(f"2-pass {hx:g} deg, h_far {hf*1e3:g} mm", dict(passes=2, helix=hx, h_far=hf), {})
          for hx in (40.0, 45.0, 50.0, 55.0, 60.0) for hf in (2.0e-3, 3.0e-3)]
    return v


def run(args):
    name, lay, ch, ratio = args
    import warnings
    warnings.filterwarnings("ignore")
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import bartz
    bartz.C_BARTZ_1957 = 0.026 * ratio
    row = dict(variant=name, ratio=ratio, **{**CH0, **ch}, helix=lay.get("helix", BASE["helix"]),
               passes=lay.get("passes", 1), h_far=lay.get("h_far", BASE["h_far"]), rib_n=lay.get("rib_n", sd.RIB_N))
    try:
        d = sd.make_config(**{**BASE, **lay})
        d["chamber"].update(ch)
        r = analyze(EngineConfig.model_validate(d))
        s = r.summary
        row.update(n_channels=d["cooling"][0]["n_channels"], T_wg_max=float(s["T_wg_max"]), T_wc_max=float(s["T_wc_max"]),
                   dT=float(s["c0_IPA_T_out"]) - 293.15, fuel_p_margin_bar=float(s["fuel_p_margin"]) / 1e5,
                   jacket_dp_bar=float(s["c0_IPA_dp"]) / 1e5, isp_sl=float(s.get("isp_sl", np.nan)),
                   L_chamber_mm=1e3 * float(r.contour.x[0]) * -1 if hasattr(r.contour, "x") else np.nan, error="")
    except Exception as e:
        row["error"] = f"{type(e).__name__}: {e}"[:200]
    return row


def summarise(d):
    rows = []
    for name, g in d[d.error == ""].groupby("variant", sort=False):
        g = g.sort_values("ratio")
        if len(g) < len(RATIOS):
            continue
        r, Tw, dT = g.ratio.values, g.T_wg_max.values, g.dT.values
        frac = dT / dT[-1]
        row = {k: g[k].iloc[-1] for k in ("variant", "contraction", "l_star", "theta_conv_deg", "r_cu_over_rt", "helix",
                                          "passes", "h_far", "rib_n", "n_channels", "fuel_p_margin_bar", "jacket_dp_bar", "isp_sl")}
        row["T_wg_built"] = Tw[-1]
        for k in RESIDUALS:
            row[f"T_wg_at_{k}x"] = float(np.interp(np.interp(1 / k, frac, r), r, Tw))
        s_req = float(np.interp(1033.0, Tw, r))
        row["needed_for_1033K"] = float(dT[-1] / np.interp(s_req, r, dT))
        s_1255 = float(np.interp(1255.0, Tw, r))
        row["needed_for_1255K"] = float(dT[-1] / np.interp(s_1255, r, dT))
        rows.append(row)
    return pd.DataFrame(rows)


def main(tag=""):
    vs = {"lstar12": variants_lstar, "helix30": variants_helix30, "thermal": variants_thermal}.get(tag, variants)()
    jobs = [(n, lay, ch, ra) for n, lay, ch in vs for ra in RATIOS]
    with ProcessPoolExecutor(max_workers=7) as ex:
        d = pd.DataFrame(list(ex.map(run, jobs)))
    sfx = f"_{tag}" if tag else ""
    d.to_csv(ROOT / f"data/e5/e5_geometry_sweep{sfx}.csv", index=False)
    s = summarise(d)
    s.to_csv(ROOT / f"data/e5/e5_geometry_summary{sfx}.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(s.round(2).to_string())
        err = d[d.error != ""]
        if len(err):
            print(err[["variant", "ratio", "error"]].to_string())


if __name__ == "__main__":
    main(*sys.argv[1:2])
