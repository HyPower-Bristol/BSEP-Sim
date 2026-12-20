# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 bell: Rao parabola against the truncated ideal contour (method of characteristics), same length and area ratio,
scored as tools/e5_bell_score.py does (CEA 1-D, less the 2-D Euler shape loss, the boundary-layer and kinetics losses),
plus the MOC's own divergence efficiency and the cooling march. docs/e5/survival-60bar.md (MOC bell section).
Usage: e5_moc_bell.py <fast|fine> <out.csv> [l_frac ...]"""
import math
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from e5_bell_score import G0, isp_1d  # noqa: E402

CFG = ROOT / "configs/e5_60bar_2kN_design.yaml"


def job(a):
    try:
        return _job(a)
    except (ValueError, RuntimeError, FloatingPointError) as e:
        return dict(contour=a[1], l_frac=a[2], flags=str(e)[:120])


def _job(a):
    from bsep_sim.cfd import euler2d
    from bsep_sim.engine.analysis import analyze, moc_gamma
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.geometry import moc
    from bsep_sim.thermochem import cea
    q, kind, lf = a
    d = yaml.safe_load(open(CFG))
    ch = d["chamber"]
    ch.update(l_frac=lf)
    ch.pop("lambda_div", None)                     # the design's given lambda belongs to its parabola
    if kind == "tic":
        ch.update(divergent="tic", theta_n_deg=None, theta_e_deg=None)
    c = EngineConfig.model_validate(d)
    res = analyze(c)
    row = dict(contour=kind, l_frac=lf, eps=c.chamber.eps)
    if kind == "tic":
        g = moc_gamma(c)
        _, _, t, M_D, thT, err, lam = moc.tic(round(g, 5), c.chamber.r2_over_rt, c.chamber.eps, lf)
        row.update(gamma=g, M_D=M_D, theta_arc_end=math.degrees(thT), theta_exit=math.degrees(t[-1]), mass_err=err, lambda_moc=lam)
    else:
        row.update(theta_arc_end=c.chamber.theta_n_deg, theta_exit=c.chamber.theta_e_deg)
    f = euler2d.from_engine(res, quality=q)
    o, s, m = c.operating, f.summary, res.summary
    tr = cea.chamber_transport(o.pc, o.of, c.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    R = 8314.462618 / res.perf.mw_chamber
    g2 = float(tr.cp / (tr.cp - R))
    T0 = float(res.perf.tc * o.eta_cstar ** 2)
    i1 = isp_1d(g2, R, T0, c.chamber.eps)
    shape = i1 - s["thrust_amb"] / s["mdot"] / G0
    # the same loss as a vacuum-momentum lambda, for comparison with lambda_moc
    Me = __import__("scipy.optimize", fromlist=["brentq"]).brentq(lambda M: moc.area_ratio(M, g2) - c.chamber.eps, 1.01, 12)
    ue = Me * math.sqrt(g2 * R * T0 / (1 + (g2 - 1) / 2 * Me * Me))
    row.update(length_mm=1e3 * float(res.contour.x[-1]), isp_1d_cea=float(m["isp_sl"]), isp_1d_gas=i1, shape=shape,
               lambda_euler=1 - shape * G0 / ue, bl=float(m["d_isp_bl"]), kin=float(m["d_isp_kin"]),
               isp=float(m["isp_sl"]) - shape - float(m["d_isp_bl"]) - float(m["d_isp_kin"]),
               T_wg=float(m["T_wg_max"]), T_wg_throat=float(m.get("T_wg_throat", float("nan"))),
               dp_bar=float(m.get("dp_jacket", float("nan"))) / 1e5 if m.get("dp_jacket") else float("nan"),
               spare=float(m["fuel_p_margin"]) / 1e5, p_wall_exit=float(f.wall["p"][-1]) / 1e3, flags="; ".join(f.flags))
    return row


if __name__ == "__main__":
    q, out = sys.argv[1], sys.argv[2]
    lfs = [float(v) for v in sys.argv[3:]] or [1.05]
    jobs = [(q, k, lf) for lf in lfs for k in ("parabola", "tic")]
    with ProcessPoolExecutor(min(6, len(jobs))) as ex:
        t = pd.DataFrame(list(ex.map(job, jobs)))
    t.to_csv(ROOT / out, index=False)
    print(t.round(4).to_string())
