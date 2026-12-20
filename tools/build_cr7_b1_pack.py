# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""B1 on the contraction-7 E5 chamber: write the contour and wall-temperature inputs for Windows (docs/verification/external-benchmark-checks.md, section 17).

Usage: PYTHONPATH=. python tools/build_cr7_b1_pack.py [OUTDIR]     (default data/verification/gas_side_study/send_cr7)

Contour: bsep_sim.geometry.contour.build with the chamber block of configs/e5_channels_opt.yaml (contraction 7, L* 1.2 m, r1 4.0 r_t,
r2 1.0 r_t, r_cu 1.0 r_t, 30 deg convergent, parabola 23 / 5.5 deg, l_frac 1.05, eps 7.5) and the B1 throat radius of the send pack
(r_t = 8.21402 mm, the same gas and throat as B1). The same builder with the CR 5 parameters reproduces contour_e5.csv for x < +1 mm
(max difference printed below); past +1 mm the B1 divergent was an earlier bell, so B1 and this run differ there.

Wall temperature: the B1 file (BSEP 2.3x basis, CR 5 design) carried by position. Barrel: same distance from the cylinder end. Cone and
downstream: same x from the throat; the 5.8 mm of extra convergent cone upstream of the old junction holds the old junction value.
This is a mapping rule, not a recomputation of the new design's wall temperature.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import yaml

from bsep_sim.geometry import contour as ct

SEND = ROOT / "data/verification/gas_side_study/send"


def chamber(cfg_chamber, rt):
    c = cfg_chamber
    kw = dict(r_t=rt, r_c=rt * math.sqrt(c["contraction"]), theta_conv=math.radians(c["theta_conv_deg"]), r_cu=c["r_cu_over_rt"] * rt,
              r1=c["r1_over_rt"] * rt, r2=c["r2_over_rt"] * rt, eps=c["eps"], divergent=c["divergent"],
              theta_n=math.radians(c["theta_n_deg"]), theta_e=math.radians(c["theta_e_deg"]), l_frac=c["l_frac"])
    l_cyl = ct.l_cyl_for_lstar(c["l_star"], **kw)
    return ct.build(l_cyl=l_cyl, **kw)


def x_cyl(con):
    return [s[2] for s in con.segments if s[0] == "cylinder"][0]


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/verification/gas_side_study/send_cr7"
    out.mkdir(parents=True, exist_ok=True)
    gp = pd.read_csv(SEND / "gas_properties.csv").set_index("quantity").value
    rt = float(gp["r_throat_m"])
    new_c = yaml.safe_load(open(ROOT / "configs/e5_channels_opt.yaml"))["chamber"]
    old_c = yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_design.yaml"))["chamber"]
    old_c = dict(old_c, l_frac=old_c["l_frac"])
    new = chamber(new_c, rt)
    old = chamber(old_c, rt)

    ref = pd.read_csv(SEND / "contour_e5.csv")
    ref.columns = ["x", "r"]
    m = ref.x < 0.001
    dmax = float(np.abs(np.interp(ref.x[m], old.x, old.r) - ref.r[m]).max())
    print(f"CR 5 builder against the B1 contour, x < +1 mm: max |dr| {dmax * 1e6:.2f} um; injector face {old.x_injector * 1e3:.3f} mm "
          f"(pack {ref.x.iloc[0] * 1e3:.3f})")

    pd.DataFrame({"x_m (0 = throat, injector face at min x)": new.x, "r_wall_m": new.r}).to_csv(out / "contour_cr7.csv", index=False, float_format="%.9g")

    t = pd.read_csv(SEND / "wall_temperature_bc.csv")
    t.columns = ["x", "T"]
    xo, xn = x_cyl(old), x_cyl(new)
    T_junc_old = float(np.interp(xo, t.x, t["T"]))

    def tmap(x):
        x = np.asarray(x, dtype=float)
        T = np.empty_like(x)
        a = x < xn
        T[a] = np.interp(xo - (xn - x[a]), t.x, t["T"])
        b = (x >= xn) & (x < xo)
        T[b] = T_junc_old
        c = x >= xo
        T[c] = np.interp(x[c], t.x, t["T"])
        return T

    xs = np.unique(np.concatenate([np.linspace(new.x_injector, new.x_exit, 150), [xn, xo]]))
    pd.DataFrame({"x_m": xs, "T_wall_K (B1 BSEP 2.3x-basis file carried by position, see SPEC_cr7.txt)": tmap(xs)}).to_csv(
        out / "wall_temperature_cr7.csv", index=False, float_format="%.6g")

    seg = {s[0]: (s[1], s[2]) for s in new.segments}
    info = dict(r_t_mm=rt * 1e3, r_c_mm=float(new.r[0]) * 1e3, contraction=(new.r[0] / rt) ** 2, x_injector_mm=new.x_injector * 1e3,
                x_cyl_end_mm=xn * 1e3, x_cone_end_mm=seg["cone (convergent)"][0] * 1e3, x_exit_mm=new.x_exit * 1e3,
                l_star_m=new.l_star(), eps_exit=float(new.area_ratio(new.x_exit)), old_x_cyl_end_mm=xo * 1e3, old_x_injector_mm=old.x_injector * 1e3,
                segments=[(s[0], round(s[1] * 1e3, 3), round(s[2] * 1e3, 3)) for s in new.segments])
    for k, v in info.items():
        print(k, v)
    pd.Series({k: v for k, v in info.items() if k != "segments"}).to_csv(out / "chamber_numbers.csv", header=["value"])


if __name__ == "__main__":
    main()
