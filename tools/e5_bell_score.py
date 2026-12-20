# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Delivered sea-level Isp of E5 bells: CEA equilibrium 1-D at each area ratio, less the shape loss (1-D minus 2-D Euler, same gas), less the
boundary-layer and kinetics losses. docs/e5/survival-60bar.md. Usage: e5_bell_score.py <grid> <out.csv> theta_n:theta_e:l_frac:eps ..."""
import math
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
warnings.filterwarnings("ignore")
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from scipy.optimize import brentq  # noqa: E402
G0, P0, PA = 9.80665, 60e5, 101325.0


def isp_1d(g, R, T0, eps):
    """Sea-level Isp of a one-dimensional nozzle of a perfect gas [s]: the hand formula."""
    M = brentq(lambda M: (1 / M) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * M * M)) ** ((g + 1) / (2 * (g - 1))) - eps, 1.2, 9)
    t = 1 + (g - 1) / 2 * M * M
    cstar = math.sqrt(R * T0 / g) * ((g + 1) / 2) ** ((g + 1) / (2 * (g - 1)))
    return (M * math.sqrt(g * R * T0 / t) + (P0 * t ** (-g / (g - 1)) - PA) * eps * cstar / P0) / G0


def job(a):
    from bsep_sim.cfd import euler2d
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.thermochem import cea
    q, (tn, te, lf, eps) = a
    d = yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_65split_90bar.yaml"))
    d["chamber"].update(theta_n_deg=tn, theta_e_deg=te, l_frac=lf, eps=eps)
    row = dict(theta_n=tn, theta_e=te, l_frac=lf, eps=eps)
    try:
        c = EngineConfig.model_validate(d)
        res = analyze(c)
        f = euler2d.from_engine(res, quality=q)
    except (ValueError, RuntimeError, FloatingPointError) as e:
        return dict(row, flags=str(e)[:90])
    o, s, m = c.operating, f.summary, res.summary
    tr = cea.chamber_transport(o.pc, o.of, eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    R = 8314.462618 / res.perf.mw_chamber
    shape = isp_1d(float(tr.cp / (tr.cp - R)), R, float(res.perf.tc * o.eta_cstar ** 2), eps) - s["thrust_amb"] / s["mdot"] / G0
    return dict(row, length_mm=1e3 * float(res.contour.x[-1]), r_exit_mm=1e3 * float(res.contour.r[-1]), isp_1d_cea=float(m["isp_sl"]), shape=shape, bl=float(m["d_isp_bl"]), kin=float(m["d_isp_kin"]),
                isp=float(m["isp_sl"]) - shape - float(m["d_isp_bl"]) - float(m["d_isp_kin"]), T_wg=float(m["T_wg_max"]), spare=float(m["fuel_p_margin"]) / 1e5,
                p_wall_exit=float(f.wall["p"][-1]) / 1e3, flags="; ".join(f.flags))


if __name__ == "__main__":
    pts = [tuple(float(v) for v in a.split(":")) for a in sys.argv[3:]]
    with ProcessPoolExecutor(6) as ex:
        t = pd.DataFrame(list(ex.map(job, [(sys.argv[1], p) for p in pts]))).sort_values("isp", ascending=False)
    t.to_csv(ROOT / sys.argv[2], index=False)
    print(t.round(3).to_string())
