# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out comparison of bsep_sim.cfd.cht_sector with the OpenFOAM channel CHT of the TC-A channel (data/verification/coolant_cht_tca_a/).

Inputs are only what was sent to the CFD team (send/: h_g_eff(x), r_hot(x), h_ch(x), mass flow, inlet state, IN718 k(T), IPA 76 bar table) plus the stated
geometry (65 deg to the generatrix, 9 channels, 1.5 mm wide, gable 38.72 deg, 0.2 mm corners, liner 0.8 mm, closeout 1.0 mm). Nothing is tuned.
Error = code minus CFD. Writes data/verification/cht_sector/{stations_<case>.csv, scalars.csv, summary.csv}.
Run: PYTHONPATH=. ~/.venvs/bsep-sim/bin/python tools/validate_cht_sector.py [quality]
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from bsep_sim.cfd import cht_sector as cs  # noqa: E402

VER = ROOT / "data/verification"
PACK = VER / "coolant_cht_tca_a"
RES = PACK / "results"
OUT = VER / "cht_sector"
CASES = {"tca_split_2p3x": [("fine", "tca_split_fine"), ("coarse", "tca_split_coarse")],
         "tca_split_jpl_silica30": [("coarse", "tca_split_jpl_silica30_coarse")]}
X_USE = (-0.0205, 0.0105)     # outside the 10 mm next to the inlet and the end bins (CFD README: use -20..+19, x > +10 is inlet-affected)
X_ALL = (-0.0205, 0.0195)


def pack_case(case, **kw):
    pr = pd.read_csv(PACK / f"send/{case}_profile.csv")
    c = pd.read_csv(PACK / "send/cases.csv").set_index("case").loc[case]
    kc = pd.read_csv(PACK / "send/in718_conductivity.csv")
    fluid = cs.FluidTable.from_csv(VER / "coolant_cht/ipa_properties_76bar.csv", 76e5)
    o = np.argsort(pr.x.values)
    d = dict(x=pr.x.values[o], r_hot=pr.r_hot.values[o], h_ch=pr.h_ch.values[o], h_g=pr.h_g_eff.values[o], t_drive=float(c.T_drive_K),
             n_channels=int(c.n_channels), width=c.width_normal_mm * 1e-3, liner=c.liner_mm * 1e-3, closeout=c.closeout_mm * 1e-3,
             helix=math.radians(c.helix_deg), gable=math.radians(c.gable_deg), fillet=c.fillet_mm * 1e-3, mdot=float(c.mdot_per_channel_kg_s),
             T_in=float(c.inlet_T_K), p_in=float(c.inlet_p_Pa), fluid=fluid, k_wall=lambda T: np.interp(T, kc.T_K, kc.k_W_mK),
             window=(c.outlet_x_mm * 1e-3, c.inlet_x_mm * 1e-3))
    d.update(kw)
    return cs.SectorCase(**d)


def cfd_tables(suffix):
    f = pd.read_csv(RES / f"profile_floor_{suffix}.csv")
    h = pd.read_csv(RES / f"hotwall_{suffix}.csv")
    sc = pd.read_csv(RES / f"scalars_{suffix}.csv").set_index("quantity").value
    sc = pd.to_numeric(sc, errors="coerce")
    f = f.assign(x_mm=(f.x_m * 1e3).round(3)).merge(h[["x_mm", "T_wg_max_K"]].assign(x_mm=lambda d: d.x_mm.round(3)), on="x_mm", how="left")
    return f, sc


def compare(case, mesh, suffix, res):
    f, sc = cfd_tables(suffix)
    st = pd.DataFrame(res.stations)
    f = f[(f.x_m >= X_ALL[0]) & (f.x_m <= X_ALL[1])].sort_values("x_m")
    code = lambda col: np.interp(f.x_m, st.x, st[col])
    t = pd.DataFrame(dict(x_mm=f.x_mm.values))
    pairs = [("T_wg_mean", "T_wg_mean_K", "T_wg_mean"), ("T_wg_max", "T_wg_max_K", "T_wg_max"), ("T_floor_mean", "T_wc_floor_mean_K", "T_floor_mean"),
             ("T_floor_max", "T_wc_floor_max_K", "T_floor_max"), ("T_b", "T_b_K", "T_b"), ("q_hot", "q_hot_W_m2", "q_hot"),
             ("h_c_floor_basis", "h_c_floor_basis_W_m2K", "h_c_floor_basis"), ("h_c_wetted", "h_c_wetted_W_m2K", "h_c_wetted")]
    for name, ccol, scol in pairs:
        t[f"cfd_{name}"] = f[ccol].values
        t[f"code_{name}"] = code(scol)
        t[f"err_{name}"] = t[f"code_{name}"] - t[f"cfd_{name}"]
    t["case"], t["mesh"] = case, mesh
    return t, sc


def summarise(t, case, mesh, res, sc):
    rows = []
    s = res.summary
    for tag, (lo, hi) in (("-20..+10 mm", X_USE), ("-20..+19 mm", X_ALL)):
        d = t[(t.x_mm * 1e-3 >= lo) & (t.x_mm * 1e-3 <= hi)]
        for name in ("T_wg_mean", "T_wg_max", "T_floor_mean", "T_floor_max", "T_b", "q_hot", "h_c_floor_basis", "h_c_wetted"):
            e = d[f"err_{name}"]
            rel = e / d[f"cfd_{name}"] * 100.0
            rows.append(dict(case=case, mesh=mesh, range=tag, quantity=name, bias=e.mean(), mae=e.abs().mean(), max_abs=e.abs().max(),
                             rel_bias_pct=rel.mean(), rel_mae_pct=rel.abs().mean(), n=len(d)))
    sca = dict(case=case, mesh=mesh, T_wg_max_code=s["T_wg_max"], T_wg_max_cfd=sc["T_wg_max_K"], x_T_wg_max_code_mm=s["x_T_wg_max"] * 1e3,
               x_T_wg_max_cfd_mm=sc["x_T_wg_max_m"] * 1e3, T_floor_max_code=s["T_floor_max"], T_floor_max_cfd=sc["throat_T_wc_floor_max_K"],
               dp_code_Pa=s["dp_window"], dp_cfd_Pa=sc["dp_window_Pa"], T_out_code=s["T_out"], T_out_cfd=sc["T_out_massavg_K"],
               Q_hot_code=s["Q_hot"], Q_hot_cfd=sc["Q_hot_W"], solve_seconds=s["solve_seconds"], cells=s["cells"])
    for k, a, b in (("T_wg_max", "T_wg_max_code", "T_wg_max_cfd"), ("T_floor_max", "T_floor_max_code", "T_floor_max_cfd"), ("dp", "dp_code_Pa", "dp_cfd_Pa"),
                    ("T_out", "T_out_code", "T_out_cfd"), ("Q_hot", "Q_hot_code", "Q_hot_cfd")):
        sca[f"d_{k}"] = sca[a] - sca[b]
    sca["d_dp_pct"] = 100.0 * sca["d_dp"] / sca["dp_cfd_Pa"]
    return rows, sca


def main(quality="standard", mu_exp=0.14, tag="", curvature=False):
    OUT.mkdir(parents=True, exist_ok=True)
    allrows, allsc = [], []
    for case, meshes in CASES.items():
        c = pack_case(case, mu_exp=mu_exp, curvature=curvature)
        res = cs.solve(c, quality)
        tabs = []
        for mesh, suffix in meshes:
            t, sc = compare(case, mesh, suffix, res)
            rows, sca = summarise(t, case, mesh, res, sc)
            allrows += rows
            allsc.append(sca)
            tabs.append(t)
            print(case, mesh, {k: round(v, 3) if isinstance(v, float) else v for k, v in sca.items()}, flush=True)
        pd.concat(tabs).to_csv(OUT / f"stations_{case}{tag}.csv", index=False)
        pd.DataFrame(res.stations).to_csv(OUT / f"code_stations_{case}{tag}.csv", index=False)
    pd.DataFrame(allsc).to_csv(OUT / f"scalars{tag}.csv", index=False)
    pd.DataFrame(allrows).to_csv(OUT / f"summary{tag}.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "standard", float(sys.argv[2]) if len(sys.argv) > 2 else 0.14, sys.argv[3] if len(sys.argv) > 3 else "", len(sys.argv) > 4 and sys.argv[4] == "curv")
