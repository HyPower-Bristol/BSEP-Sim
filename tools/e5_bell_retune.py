# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bell angles that give the most sea-level Isp in the 2-D Euler solver for each throat curve. docs/e5/survival-60bar.md.
Usage: e5_bell_retune.py <grid> <out.csv> r2:theta_n:theta_e:l_frac[:eps] ..."""
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
warnings.filterwarnings("ignore")
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
G0 = 9.80665


def job(a):
    from bsep_sim.cfd import euler2d
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    q, (r2, tn, te, lf, *ep) = a
    d = yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_65split_90bar_r2.yaml"))
    d["chamber"].update(r2_over_rt=r2, theta_n_deg=tn, theta_e_deg=te, l_frac=lf)
    if ep:
        d["chamber"]["eps"] = ep[0]
    row = dict(r2=r2, theta_n=tn, theta_e=te, l_frac=lf, eps=d["chamber"]["eps"])
    try:
        res = analyze(EngineConfig.model_validate({k: v for k, v in d.items() if k not in ("losses", "cooling", "structures", "deposit", "gas_side", "limits_profile", "feed", "injector", "transient")}))
        f = euler2d.from_engine(res, quality=q)
    except (ValueError, RuntimeError, FloatingPointError) as e:
        return dict(row, flags=str(e)[:90])
    s = f.summary
    return dict(row, length_mm=1e3 * float(res.contour.x[-1]), isp_sl=s["thrust_amb"] / s["mdot"] / G0, isp_vac=s["isp_vac"], p_wall_exit_kPa=float(f.wall["p"][-1]) / 1e3, p_wall_min_kPa=float(min(f.wall["p"])) / 1e3, flags="; ".join(f.flags))


if __name__ == "__main__":
    pts = [tuple(float(v) for v in a.split(":")) for a in sys.argv[3:]]
    with ProcessPoolExecutor(6) as ex:
        t = pd.DataFrame(list(ex.map(job, [(sys.argv[1], p) for p in pts]))).sort_values(["r2", "isp_sl"], ascending=[True, False])
    t.to_csv(ROOT / sys.argv[2], index=False)
    print(t.round(3).to_string())
