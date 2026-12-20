# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Effect of the channel floor's shape on the hot-wall temperature (docs/e5/channel-floor.md): the 2-D wall cell of tools/verify_wall2d.py
(planar, normal to the channel, same gas side as the march (res.gas: Bartz x JPL ratio table, radiation, 30 um deposit) with the Picard iteration on h_g(T), same coolant h_c and bulk T_b from the march at
the station, same conduction conditions) widened to one full pitch (channel centred, a half rib either side, symmetric edges) so the floor
thickness can vary across the channel and need not be symmetric.
Floor thickness t(n) over the channel width w_n, n from -w/2 to +w/2:
    arc      t0                                    (what the march, the CFD mesh and the PicoGK model have)
    dome     t0 + s (1 - (2n/w)^2)                 chord drawn between edge points at t0: thicker in the middle by s
    bowl     t0 - s (1 - (2n/w)^2)                 centre thinner by s, edges at t0
    edges    t0 - s (2n/w)^2                       centre at t0, edges thinner by s (flat floor tangent to the wall at the centre)
    uniform  t0 + s                                (whole floor shifted: the 1-D liner sensitivity, for scale)
    tilt     t0 + s n / (w/2)                      straight floor tilted across the channel by +-s at the edges (throat coupon, tangent-line loft)
Usage: python tools/e5_channel_floor_wall.py [config.yaml]  -> data/e5/e5_channel_floor_wall[_<config>].csv"""
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from skfem import Basis, BilinearForm, ElementQuad1, FacetBasis, LinearForm, MeshQuad1, asm, solve  # noqa: E402
from skfem.helpers import dot, grad  # noqa: E402

CFG = sys.argv[1] if len(sys.argv) > 1 else "configs/e5_60bar_2kN_design.yaml"
CLOSEOUT = 1.0e-3


def profile(kind, s, w):
    def f(n):
        u = 2.0 * n / w
        return {"arc": 0.0 * n, "dome": s * (1 - u ** 2), "bowl": -s * (1 - u ** 2), "edges": -s * u ** 2, "tilt": s * u, "uniform": s + 0.0 * n}[kind]
    return f


def solve_full(gas, x, k_of_T, w, b, t, h, hc, Tb, dt):
    """Full-pitch cell. dt(n): floor thickness change (m) across the channel."""
    p = w + b
    nx = 96
    xs = np.unique(np.concatenate([np.linspace(-0.5 * p, -0.5 * w, nx // 4 + 1), np.linspace(-0.5 * w, 0.5 * w, nx // 2 + 1), np.linspace(0.5 * w, 0.5 * p, nx // 4 + 1)]))
    ys = np.concatenate([np.linspace(0, t, 17), np.linspace(t, t + h, 41)[1:], np.linspace(t + h, t + h + CLOSEOUT, 9)[1:]])
    m0 = MeshQuad1.init_tensor(xs, ys)
    cx, cy = m0.p[:, m0.t].mean(axis=1)
    m = m0.remove_elements(np.nonzero((np.abs(cx) < 0.5 * w) & (cy > t) & (cy < t + h))[0])
    eps = 1e-12
    f = m.facets_satisfying
    hot = f(lambda X: np.abs(X[1]) < eps, boundaries_only=True)
    floor = f(lambda X: (np.abs(X[1] - t) < eps) & (np.abs(X[0]) < 0.5 * w + eps), boundaries_only=True)
    side = f(lambda X: (np.abs(np.abs(X[0]) - 0.5 * w) < eps) & (X[1] > t - eps) & (X[1] < t + h + eps), boundaries_only=True)
    clo = f(lambda X: (np.abs(X[1] - (t + h)) < eps) & (np.abs(X[0]) < 0.5 * w + eps), boundaries_only=True)
    cool = np.concatenate([floor, side, clo])
    P = m.p.copy()                                                   # warp the floor after the boundary sets are fixed
    inn = np.abs(P[0]) <= 0.5 * w + eps
    d = np.where(inn, dt(np.clip(P[0], -0.5 * w, 0.5 * w)), 0.0)
    P[1] = np.where(inn, np.where(P[1] <= t + eps, P[1] * (t + d) / t, P[1] + d), P[1])
    m = MeshQuad1(P, m.t)
    ib = Basis(m, ElementQuad1())
    fh, fc = FacetBasis(m, ElementQuad1(), facets=hot), FacetBasis(m, ElementQuad1(), facets=cool)
    T = np.full(ib.N, Tb + 300.0)
    for it in range(80):
        Th = np.asarray(fh.interpolate(T))
        hg = np.vectorize(lambda TT: gas.q(x, TT)[0] / (gas.t0 - TT))(Th)
        kq = np.vectorize(k_of_T)(np.asarray(ib.interpolate(T)))

        @BilinearForm
        def a(u, vv, w_):
            return w_["k"] * dot(grad(u), grad(vv))

        @BilinearForm
        def rob(u, vv, w_):
            return w_["hh"] * u * vv

        @LinearForm
        def lr(vv, w_):
            return w_["hh"] * w_["Tinf"] * vv
        K = asm(a, ib, k=kq) + asm(rob, fh, hh=hg) + asm(rob, fc, hh=hc)
        F = asm(lr, fh, hh=hg, Tinf=gas.t0) + asm(lr, fc, hh=hc, Tinf=Tb)
        Tn = solve(K, F)
        if np.max(np.abs(Tn - T)) < 1e-4:
            T = Tn
            break
        T = 0.5 * T + 0.5 * Tn
    nh = np.unique(m.facets[:, hot])
    Th = T[nh]
    xh = m.p[0, nh]
    Th_g = np.asarray(fh.interpolate(T))
    hg = np.vectorize(lambda TT: gas.q(x, TT)[0] / (gas.t0 - TT))(Th_g)

    @LinearForm
    def flux(vv, w_):
        return w_["hh"] * (w_["Tinf"] - w_["T"]) * vv
    Q = float(asm(flux, fh, hh=hg, Tinf=gas.t0, T=fh.interpolate(T)).sum())
    return dict(T_max=float(Th.max()), T_mean=float(np.trapezoid(Th[np.argsort(xh)], np.sort(xh)) / (xh.max() - xh.min())),
                T_centre=float(Th[np.argmin(np.abs(xh))]), q_mean=Q / p, x_at_max_mm=float(xh[np.argmax(Th)] * 1e3), iters=it + 1)


def main():
    import yaml
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    res = analyze(EngineConfig.model_validate(yaml.safe_load(open(ROOT / CFG))))
    gas = res.gas                                                    # the design's gas side as the march used it: Bartz x ratio table, radiation, 30 um deposit
    st, ch, con, k_of_T = res.regen.arrays(), res.channels, res.contour, res.liner.conductivity
    picks = {"peak T_wg (injector-end barrel)": int(np.argmax(st["T_wg"])), "max q (throat)": int(np.argmax(st["q"]))}
    rows = []
    for name, i in picks.items():
        x = float(st["x"][i])
        w, h, t, pitch, b, area, dh = ch.section(x, float(con.radius(x)))
        hc, Tb = float(st["h_c"][i]), float(st["T_b"][i])
        print(f"{name}: x = {x * 1e3:.2f} mm  w_n {w * 1e3:.3f}  h {h * 1e3:.3f}  t {t * 1e3:.3f}  rib {b * 1e3:.3f}  h_c {hc:.0f}  T_b {Tb:.1f}  march T_wg {st['T_wg'][i]:.1f}", flush=True)
        for kind, s_mm in [("arc", 0.0)] + [(k, s) for k in ("dome", "bowl", "edges", "tilt") for s in (0.0026, 0.025, 0.08, 0.17)] + [("uniform", -0.07), ("uniform", 0.1)]:
            o = solve_full(gas, x, k_of_T, w, b, t, h, hc, Tb, profile(kind, s_mm * 1e-3, w))
            rows.append(dict(station=name, x_mm=x * 1e3, kind=kind, s_mm=s_mm, t_floor_min_mm=(t * 1e3 + (min(profile(kind, s_mm * 1e-3, w)(np.linspace(-w / 2, w / 2, 201))) * 1e3)), **o,
                             march_T_wg=float(st["T_wg"][i])))
            print(f"  {kind:6s} s={s_mm:6.4f}  T_max {o['T_max']:.2f}  T_mean {o['T_mean']:.2f}  q {o['q_mean'] / 1e6:.4f} MW/m2", flush=True)
    df = pd.DataFrame(rows)
    for st_ in df.station.unique():
        d = df[df.station == st_]
        base = d[d.kind == "arc"].iloc[0]
        df.loc[d.index, "dT_max"] = d.T_max - base.T_max
        df.loc[d.index, "dT_mean"] = d.T_mean - base.T_mean
        df.loc[d.index, "dq_pct"] = 100 * (d.q_mean / base.q_mean - 1)
    df.to_csv(ROOT / ("data/e5/e5_channel_floor_wall.csv" if CFG.endswith("2kN_design.yaml") else f"data/e5/e5_channel_floor_wall_{Path(CFG).stem}.csv"), index=False)
    print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
