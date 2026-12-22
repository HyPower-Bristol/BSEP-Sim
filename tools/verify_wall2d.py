# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent check of the regen march wall model (1-D liner + straight-fin rib, bsep_sim.heat.regen) by 2-D
finite-element conduction in one half channel pitch, cut normal to the channel.

Same inputs as the march at the station: the Bartz gas side q(x, T_wg) (the march's own BartzGas object, so h_g
varies with the local wall temperature), the coolant h_c and bulk T_b the march found there, the liner conductivity
condition of the config, the normal channel width, height, rib and liner. What differs is the conduction model
only: 2-D spreading in liner and rib instead of 1-D radial conduction plus fin efficiency.

Domain (half cell, symmetric about the channel centre line x=0 and the rib centre line x=p_n/2):
    liner 0 <= x <= p_n/2, 0 <= y <= t ;  rib w_n/2 <= x <= p_n/2, t <= y <= t + h
    hot face y=0: q = h_g(T)(T0 - T) (Bartz, Picard on h_g);  channel floor and rib side: h_c (T - T_b)
    rib top: adiabatic (variant A, the march's fin tip assumption) or a 1.0 mm closeout whose channel-side face is
    cooled and outer face adiabatic (variant B, physical; the closeout thickness is an assumption of this check)
Planar: the liner curvature (log factor) is not represented; the march uses ln((r+t)/r) (about 4 % at the throat).

Outputs data/verification/wall2d_<config>.csv and prints the comparison.
Usage: python tools/verify_wall2d.py [config.yaml] [gas_scale]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import yaml
from skfem import Basis, BilinearForm, ElementQuad1, FacetBasis, LinearForm, MeshQuad1, asm, solve
from skfem.helpers import grad

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import bartz, regen

CLOSEOUT = 1.0e-3


def run_engine(cfg_path, scale):
    bartz.C_BARTZ_1957 = 0.026 * scale
    captured = []

    class Cap(regen.BartzGas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            captured.append(self)

    analysis.regen.BartzGas = Cap
    try:
        d = yaml.safe_load(open(cfg_path, encoding="utf-8"))
        d["structures"] = None
        res = analysis.analyze(EngineConfig.model_validate(d))
    finally:
        analysis.regen.BartzGas = regen.BartzGas
    return res, captured[0]


def mesh_halfcell(w, b, t, h, closeout, nx=48, ny_l=16, ny_r=40):
    half_p = 0.5 * (w + b)
    if b <= 0:                        # verification case: liner strip only, coolant on the whole floor (exact 1-D)
        return MeshQuad1.init_tensor(np.linspace(0, half_p, nx // 2 + 1), np.linspace(0, t, ny_l + 1)), half_p
    xs = np.unique(np.concatenate([np.linspace(0, 0.5 * w, nx // 2 + 1), np.linspace(0.5 * w, half_p, nx // 2 + 1)]))
    ys = [np.linspace(0, t, ny_l + 1), np.linspace(t, t + h, ny_r + 1)[1:]]
    if closeout:
        ys.append(np.linspace(t + h, t + h + closeout, 9)[1:])
    ys = np.concatenate(ys)
    m = MeshQuad1.init_tensor(xs, ys)
    cx, cy = m.p[:, m.t].mean(axis=1)
    keep = ~((cx < 0.5 * w) & (cy > t) & (cy < t + h))
    return m.remove_elements(np.nonzero(~keep)[0]), half_p


def solve_cell(gas, x, k_of_T, w, b, t, h, hc, Tb, closeout, r=None):
    """r: radius of the hot face. With it the cell is a sector of the ring, solved in ring coordinates: x is the arc at the channel floor (radius r + t), lengths
    across scale with J = (r + y)/(r + t), and the channel walls are parallel in space (docs/models/heat-wall-section.md). The mesh returned is the unrolled one,
    with the temperatures on its nodes. Without r the cell is flat, as in docs/verification/wall-2d-conduction.md: its hot face is (r + t)/r too wide."""
    m, half_p = mesh_halfcell(w, b, t, h, closeout)
    flat, J0 = m, 1.0 if r is None else r / (r + t)
    J = (lambda y: 1.0 + 0.0 * y) if r is None else (lambda y: (r + y) / (r + t))
    eps = 1e-12
    f = m.facets_satisfying
    hot = f(lambda X: np.abs(X[1]) < eps, boundaries_only=True)
    floor = f(lambda X: (np.abs(X[1] - t) < eps) & (X[0] < 0.5 * w + eps), boundaries_only=True)
    side = f(lambda X: (np.abs(X[0] - 0.5 * w) < eps) & (X[1] > t - eps) & (X[1] < t + h + eps), boundaries_only=True)
    cool = [floor] if b <= 0 else [floor, side]
    if closeout:
        cool.append(f(lambda X: (np.abs(X[1] - (t + h)) < eps) & (X[0] < 0.5 * w + eps), boundaries_only=True))
    cool = np.concatenate(cool)
    if r is not None and b > 0:                       # facets are found on the unrolled mesh; the solve is on the mapped one with the same numbering
        X, Y = m.p
        c = (r + t) * np.arcsin(np.sin(0.5 * w / (r + t)) * (r + t) / (r + np.maximum(Y, t)))
        X = np.where(X <= 0.5 * w + eps, X * c / (0.5 * w), c + (X - 0.5 * w) * (half_p - c) / (half_p - 0.5 * w))
        m = MeshQuad1(np.vstack([X, Y]), m.t)
    ib = Basis(m, ElementQuad1())
    fb_hot, fb_cool = FacetBasis(m, ElementQuad1(), facets=hot), FacetBasis(m, ElementQuad1(), facets=cool)
    edge = lambda z: np.sqrt((J(z.x[1]) * z.n[1]) ** 2 + z.n[0] ** 2)          # noqa: E731  true length of an edge over its length in x and y
    T = np.full(ib.N, 0.5 * (gas.t0 + Tb)) * 0 + Tb + 300.0
    for it in range(60):
        Tq = ib.interpolate(T)
        kq = np.vectorize(k_of_T)(np.asarray(Tq))
        Th = np.asarray(fb_hot.interpolate(T))
        hg = np.vectorize(lambda TT: gas.q(x, TT)[0] / (gas.t0 - TT))(Th)

        @BilinearForm
        def a(u, v, w_):
            s, a, c = J(w_.x[1]), grad(u), grad(v)
            return w_["k"] * (a[0] * c[0] / s + a[1] * c[1] * s)

        @BilinearForm
        def rob(u, v, w_):
            return w_["hh"] * u * v * edge(w_)

        @LinearForm
        def l_rob(v, w_):
            return w_["hh"] * w_["Tinf"] * v * edge(w_)

        K = (asm(a, ib, k=kq) + asm(rob, fb_hot, hh=hg) + asm(rob, fb_cool, hh=hc))
        F = asm(l_rob, fb_hot, hh=hg, Tinf=gas.t0) + asm(l_rob, fb_cool, hh=hc, Tinf=Tb)
        Tn = solve(K, F)
        if np.max(np.abs(Tn - T)) < 1e-4:
            T = Tn
            break
        T = 0.5 * T + 0.5 * Tn
    xh = m.p[0, np.unique(m.facets[:, hot])]
    Thot = T[np.unique(m.facets[:, hot])]
    nf = np.unique(m.facets[:, floor])
    Th = np.asarray(fb_hot.interpolate(T))
    hg = np.vectorize(lambda TT: gas.q(x, TT)[0] / (gas.t0 - TT))(Th)

    @LinearForm
    def flux(v, w_):
        return w_["hh"] * (w_["Tinf"] - w_["T"]) * v * edge(w_)

    Q_half = float(asm(flux, fb_hot, hh=hg, Tinf=gas.t0, T=fb_hot.interpolate(T)).sum())
    return dict(T_wg_max=float(Thot.max()), T_wg_mean=float(np.average(Thot)), T_wg_at_channel=float(Thot[np.argmin(xh)]),
                T_wg_at_rib=float(Thot[np.argmax(xh)]), T_floor_mean=float(T[nf].mean()), T_max=float(T.max()),
                q_mean=Q_half / (half_p * J0), iterations=it + 1, n_nodes=int(ib.N)), T, flat


def main(cfg="configs/demo_3kN_40bar.yaml", scale=1.0):
    cfg_path = ROOT / cfg
    res, gas = run_engine(cfg_path, scale)
    st = res.regen.arrays()
    ch, con = res.channels, res.contour
    k_of_T = res.liner.conductivity
    i_thr = int(np.argmax(st["q"]))
    picks = {"max q": i_thr, "chamber": int(np.argmin(st["x"])), "exit": int(np.argmax(st["x"]))}
    rows = []
    for name, i in picks.items():
        x = float(st["x"][i])
        r = float(con.radius(x))
        w, h, t, pitch, b, area, dh = ch.section(x, r)
        hc, Tb = float(st["h_c"][i]), float(st["T_b"][i])
        row = dict(config=cfg, gas_scale=scale, station=name, x_mm=x * 1e3, w_n_mm=w * 1e3, rib_n_mm=b * 1e3,
                   t_mm=t * 1e3, h_mm=h * 1e3, h_c=hc, T_b=Tb, march_T_wg=float(st["T_wg"][i]),
                   march_T_wc=float(st["T_wc"][i]), march_q=float(st["q"][i]), march_eta=float(st["eta"][i]))
        for tag, clo in (("A_fin_tip", 0.0), ("B_closeout", CLOSEOUT)):
            out, _, _ = solve_cell(gas, x, k_of_T, w, b, t, h, hc, Tb, clo)
            row.update({f"{tag}_{k}": v for k, v in out.items()})
        rows.append(row)
    df = pd.DataFrame(rows)
    out = ROOT / "data/verification"
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / f"wall2d_{Path(cfg).stem}_s{scale:.3f}.csv", index=False)
    show = ["station", "x_mm", "march_T_wg", "A_fin_tip_T_wg_max", "A_fin_tip_T_wg_mean", "B_closeout_T_wg_max",
            "march_T_wc", "A_fin_tip_T_floor_mean", "march_q", "A_fin_tip_q_mean", "B_closeout_q_mean", "march_eta"]
    print(df[show].round(1).to_string())
    return df


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if a else "configs/demo_3kN_40bar.yaml", float(a[1]) if len(a) > 1 else 1.0)
