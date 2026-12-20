# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Does the gentler throat curve cost Isp? Both E5 nozzles in the 2-D Euler solver (no friction, no chemistry), two grids and two gammas.
The divergence factor of BSEP's Isp comes from a chart that does not see the throat curve, so it cannot answer this.
docs/e5/survival-60bar.md. Writes data/e5/e5_throat_curve_isp.csv."""
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
warnings.filterwarnings("ignore")
import pandas as pd  # noqa: E402
import yaml  # noqa: E402


def job(a):
    from bsep_sim.cfd import euler2d
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    r2, q, g = a
    d = yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_65split_90bar_r2.yaml"))
    d["chamber"]["r2_over_rt"] = r2
    res = analyze(EngineConfig.model_validate(d))
    kw = {} if g is None else dict(gamma=g)
    f = euler2d.from_engine(res, quality=q, **kw)
    s = f.summary
    return dict(r2_over_rt=r2, grid=q, gamma=g or "chamber", length_mm=1e3 * (res.contour.x[-1]), **{k: v for k, v in s.items() if isinstance(v, (int, float))}, flags="; ".join(f.flags))


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        t = pd.DataFrame(list(ex.map(job, [(r, q, None) for q in ("fast", "fine") for r in (0.382, 1.0, 1.5)])))
    t.to_csv(ROOT / "data/e5/e5_throat_curve_isp.csv", index=False)
    print(t.T.to_string())
