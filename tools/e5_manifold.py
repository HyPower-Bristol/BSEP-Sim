# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 manifold sizing: flow distribution among the 9 channels for ring inlet (nozzle exit end) and outlet (injector
end) headers, with bsep_sim.heat.manifold, and the wall temperature of the starved channel.

Channel characteristic: the regen march of configs/e5_60bar_2kN.yaml rerun with every channel at flow factor
0.6-1.4 of nominal (cooling.mdot override), giving dp_channel(m) and T_wg,max(m) (each channel taken as seeing the
same gas side; conduction between neighbouring channels ignored, which makes the starved-channel temperature an
upper bound). Gas scale 0.271 (2.3x residual) and 1.0 (as built).
Sweep: header area / total channel normal area 0.5-4, 1-3 ports per ring, gamma 0 and 1 (both bounds), header
square section, ring radius = hot-wall radius + liner + channel height + 1.0 mm closeout + half header side.
K_in 0.5 (sharp-edged entry from a plenum, textbook vena contracta value) and K_out 1.0 (Borda-Carnot).
Writes data/e5/e5_manifold_channel_curve.csv and data/e5/e5_manifold_sweep.csv.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import bartz, regen
from bsep_sim.heat import manifold as mf

CFG = ROOT / "configs/e5_60bar_2kN.yaml"
FACTORS = (0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4)
K_IN, K_OUT, CLOSEOUT = 0.5, 1.0, 1.0e-3


def channel_curve(scale):
    bartz.C_BARTZ_1957 = 0.026 * scale
    d = yaml.safe_load(open(CFG))
    d["structures"] = None
    base = analysis.analyze(EngineConfig.model_validate(d))
    m_nom = base.mdot_fuel
    rows = []
    for f in FACTORS:
        d2 = yaml.safe_load(open(CFG))
        d2["structures"] = None
        d2["cooling"][0]["mdot"] = f * m_nom
        r = analysis.analyze(EngineConfig.model_validate(d2))
        a = r.regen.arrays()
        rows.append(dict(scale=scale, factor=f, m_channel=f * m_nom / 9, dp_channel=float(a["p"][0] - a["p"][-1]),
                         T_wg_max=float(a["T_wg"].max()), T_out=float(a["T_b"][-1]), p_in=float(a["p"][0]),
                         p_out=float(a["p"][-1])))
    bartz.C_BARTZ_1957 = 0.026
    return pd.DataFrame(rows), base


def main():
    curves, bases = [], {}
    for s in (0.271, 1.0):
        c, b = channel_curve(s)
        curves.append(c)
        bases[s] = b
    cur = pd.concat(curves)
    cur.to_csv(ROOT / "data/e5/e5_manifold_channel_curve.csv", index=False)
    print(cur.round(4).to_string())
    b = bases[0.271]
    con, ch = b.contour, b.channels
    a = b.regen.arrays()
    cool = regen.IPACoolant()
    st_in = cool.state_Tp(float(a["T_b"][0]), float(a["p"][0]))
    st_out = cool.state_Tp(float(a["T_b"][-1]), float(a["p"][-1]))
    x_in, x_out = float(a["x"][0]), float(a["x"][-1])
    sec_in, sec_out = ch.section(x_in, float(con.radius(x_in))), ch.section(x_out, float(con.radius(x_out)))
    A_b = sec_in[5]                                    # channel flow area at the inlet end
    A_tot = 9 * A_b
    rows = []
    for s in (0.271, 1.0):
        cs = cur[cur.scale == s]
        mc, dpc, Tw = cs.m_channel.values, cs.dp_channel.values, cs.T_wg_max.values
        dp_fun = lambda m, mc=mc, dpc=dpc: float(np.interp(m, mc, dpc))         # noqa: E731
        m_nom = float(mc[list(FACTORS).index(1.0)])
        for ar in (0.5, 1.0, 2.0, 4.0):
            side = math.sqrt(ar * A_tot)
            for n_p in (1, 2, 3):
                for g in (0.0, 1.0):
                    def ring(x, sec, st, gamma):
                        r_c = float(con.radius(x)) + sec[2] + sec[1] + CLOSEOUT + side / 2
                        return mf.Ring(area=side * side, dh=side, radius=r_c, rho=st.rho, mu=st.mu, n_ports=n_p,
                                       gamma=gamma, port_offset=math.pi / 9)
                    res = mf.distribute(9, 9 * m_nom, ring(x_in, sec_in, st_in, g), ring(x_out, sec_out, st_out, g),
                                        dp_fun, A_b, st_in.rho, K_IN, K_OUT)
                    mmin = float(res.m.min())
                    rows.append(dict(scale=s, area_ratio=ar, side_mm=side * 1e3, ports=n_p, gamma=g,
                                     min_over_mean=mmin / m_nom, max_over_mean=float(res.m.max()) / m_nom,
                                     T_wg_nominal=float(np.interp(m_nom, mc, Tw)),
                                     T_wg_starved=float(np.interp(mmin, mc, Tw)),
                                     dp_manifolds_bar=(float(res.p_in.mean() - res.p_out.mean()) - dp_fun(m_nom)) / 1e5,
                                     flags="; ".join(res.flags)))
    sw = pd.DataFrame(rows)
    sw.to_csv(ROOT / "data/e5/e5_manifold_sweep.csv", index=False)
    print(f"A_branch {A_b*1e6:.2f} mm2, total {A_tot*1e6:.1f} mm2; rho in {st_in.rho:.0f}, out {st_out.rho:.0f}")
    print(sw.round(3).to_string())


if __name__ == "__main__":
    main()
