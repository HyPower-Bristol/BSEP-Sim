# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shape of E5's channel split (one channel into two, 24 mm upstream of the throat): print angles, pressure load, pressure loss and a 3-D
wall temperature check. docs/e5/channel-split.md. Writes data/e5/e5_channel_split*.csv, .npz and
docs/e5/img/channel_split.png.

Local frame on the liner's coolant face at the split: s along the channel toward the injector, n across it (+n is the roof side, up in
the print), y off the wall. Shape: the upper branch runs straight on from the single channel; the lower branch moves down by one pitch
over `L`, so no roof has to widen upward. The wall between them starts with a round nose once the opening is wide enough for two
branches of `b0` and a nose of 2 `rn`. Printed nozzle up.
3-D conduction: finite volumes on a cubic grid over one throat channel's pitch, joined to its neighbours at equal engine station (a shift
along s), hot face from the engine's gas model at x0, coolant h from the march scaled with the local mass flux^0.8 Dh^-0.2."""
import math
import sys
import warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import scipy.sparse as sp  # noqa: E402
import yaml  # noqa: E402
from scipy.sparse.linalg import cg  # noqa: E402
CFG = ROOT / "configs/e5_60bar_2kN_design.yaml"


def engine(low=False):
    from bsep_sim.engine.analysis import analyze, stations
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load(open(CFG))
    if low:
        d["deposit"], d["gas_side"] = None, {"scale": 0.247}
    r = analyze(EngineConfig.model_validate(d))
    return r, stations(r)


class Shape:
    """Edges of the voids (mm) against s (mm)."""

    def __init__(self, w, pitch18, L=10.0, b0=0.9, rn=0.25):
        self.w, self.p, self.L, self.b0, self.rn = w, pitch18, L, b0, rn
        self.sn = (2 * b0 + 2 * rn - w) / pitch18 * L              # nose position: opening = 2 b0 + 2 rn

    def low(self, s):                                              # lower edge of the opening, then of the lower branch
        return -self.w / 2 - self.p * np.clip(s / self.L, 0, 1)

    def div(self, s):                                              # (bottom, top) of the dividing wall, without the nose rounding
        f = np.clip((s - self.sn) / (self.L - self.sn), 0, 1)
        top = self.w / 2 - self.b0 - f * (self.w - self.b0)
        bot = self.low(s) + self.b0 + f * (self.w - self.b0)
        return bot, top

    def void(self, s, n, lift):
        """True inside the coolant. lift: how far the roof stands out at this height, mean zero (mm)."""
        up = self.w / 2
        bot, top = self.div(s)
        inside = (n > self.low(s)) & (n < up + lift)
        c = 0.5 * (self.div(self.sn)[0] + self.div(self.sn)[1])
        wall = (n > bot + lift) & (n < top) & (s > self.sn + self.rn)
        nose = (s - self.sn - self.rn) ** 2 + (n - c) ** 2 < self.rn ** 2
        return inside & ~(wall | nose)


def lift_fn(g1, g2, h):
    t1, t2 = math.tan(g1), math.tan(g2)
    d = h * t1 * t2 / (t1 + t2) if t1 + t2 > 0 else 0.0
    ya = d / t1 if t1 > 0 else h / 2
    return lambda y: d * np.where(y < ya, y / max(ya, 1e-9), (h - y) / max(h - ya, 1e-9)) - d / 2


def print_angles(sh, up, g1, g2):
    """Shallowest angle from horizontal of each down-facing surface, degrees. up = build direction in (s, n, y)."""
    out = {}
    def ang(normal):                                                # normal: out of the coolant, into the metal above it
        m = np.asarray(normal, float)
        c = float(m @ up) / np.linalg.norm(m)
        return 90.0 if c <= 0 else math.degrees(math.acos(min(1.0, c)))
    slope = (sh.div(sh.L)[0] - sh.div(sh.sn)[0]) / (sh.L - sh.sn)   # dn/ds of the dividing wall's underside
    for k, m in (("roof of the single channel and upper branch", 0.0), ("roof of the lower branch (underside of the dividing wall)", slope)):
        out[k] = min(ang((-m, 1.0, -math.tan(g1))), ang((-m, 1.0, math.tan(g2))))
    psi = np.radians(np.linspace(-90, 90, 181))                      # round nose, facing the throat
    out["nose of the dividing wall"] = min(ang((math.cos(a), -math.sin(a), 0.0)) for a in psi)
    out["closeout over the channel"] = ang((0, 0, 1.0))
    return out


def solve3d(r, st, x0, sh, wall, h, clo, alpha, lift, hc, Tb, A1, D1, dx, s0=-14.0, s1=26.0, split=True, pitch=None):
    """Steady 3-D conduction. Returns coordinates (mm) and T (K) with nan in the coolant."""
    P = pitch
    nn = int(round(P / dx)); dn = P / nn
    s = np.arange(s0 + dx / 2, s1, dx); n = -P / 2 - 0.0 + (np.arange(nn) + 0.5) * dn - (P / 2 - sh.w / 2 - 0.3 * 0) * 0
    H = wall + h + clo; ny = int(round(H / dx)); y = (np.arange(ny) + 0.5) * H / ny; dy = H / ny
    S, N, Y = np.meshgrid(s, n, y, indexing="ij")
    ch = (Y > wall) & (Y < wall + h)
    lf = lift(np.clip(Y - wall, 0, h))
    shift = P * math.tan(alpha)
    void = np.zeros(S.shape, bool)
    for k in (-1, 0, 1, 2):                                         # neighbours at equal engine station
        ss, n2 = S + k * shift, N + k * P
        void |= (sh.void(ss, n2, lf) if split else (np.abs(n2) < 0) | ((n2 > -sh.w / 2) & (n2 < sh.w / 2 + lf))) & ch
    solid = ~void
    idx = -np.ones(S.shape, int); idx[solid] = np.arange(solid.sum()); m = int(solid.sum())
    # local coolant h from the total open area per channel at this s (same station for every neighbour to first order)
    e = np.maximum(sh.w / 2 - sh.low(s), 0) if split else np.full(len(s), sh.w)
    if split:
        b, t = sh.div(s); e = np.where(s > sh.sn, e - np.maximum(t - b, 0), e)
    two = split & (s > sh.sn)
    A = e * h; per = 2 * e + (4 if split else 2) * h * np.where(two, 1.0, 0.5 if split else 1.0)
    D = 4 * A / per
    hs = hc * (A1 / A) ** 0.8 * (D1 / D) ** 0.2
    Ts = np.linspace(700.0, 1700.0, 41); qs = np.array([r.gas.q(x0, t)[0] for t in Ts]); t0 = r.gas.t0
    kT, kv = np.arange(250.0, 1701.0, 25.0), np.array([float(r.liner.conductivity(t)) for t in np.arange(250.0, 1701.0, 25.0)])
    T = np.full(m, 1000.0)
    ds, areaS, areaN, areaY = dx, dn * dy, dx * dy, dx * dn
    mm = 1e-3
    def pairs(a, b):
        ok = (a >= 0) & (b >= 0)
        return a[ok], b[ok]
    ip = [pairs(idx[:-1], idx[1:]) + (areaS / ds * mm,), pairs(idx[:, :-1], idx[:, 1:]) + (areaN / dn * mm,), pairs(idx[:, :, :-1], idx[:, :, 1:]) + (areaY / dy * mm,)]
    js = int(round(shift / dx))                                      # (s, n = top) joins (s - shift, n = bottom) of the next channel
    a, b = idx[js:, -1, :], idx[:-js, 0, :]
    ip.append(pairs(a, b) + (areaN / dn * mm,))
    # coolant faces
    hcF, hcC = [], []
    def faces(a, b, ar, half):
        q = (a >= 0) & (b < 0)
        si = np.nonzero(q)[0]
        hcF.append(a[q]); hcC.append((ar * mm * mm, half * mm, hs_of(si)))
    hs_of = lambda i: hs[np.clip(i, 0, len(hs) - 1)]
    for ax, ar, half in ((0, areaS, ds / 2), (1, areaN, dn / 2), (2, areaY, dy / 2)):
        lo = [slice(None)] * 3; hi = [slice(None)] * 3; lo[ax], hi[ax] = slice(None, -1), slice(1, None)
        A_, B_ = idx[tuple(lo)], idx[tuple(hi)]
        faces(A_, B_, ar, half); faces(B_, A_, ar, half)
    qa, qb = idx[js:, -1, :], idx[:-js, 0, :]
    faces(qa, qb, areaN, dn / 2); faces(qb, qa, areaN, dn / 2)
    hot = idx[:, :, 0].ravel()
    for it in range(12):
        k = np.interp(T, kT, kv)
        rows, cols, vals, diag, rhs = [], [], [], np.zeros(m), np.zeros(m)
        for i, j, g in ip:
            c = 2 * k[i] * k[j] / (k[i] + k[j]) * g
            rows += [i, j]; cols += [j, i]; vals += [-c, -c]
            np.add.at(diag, i, c); np.add.at(diag, j, c)
        for i, (ar, half, hh) in zip(hcF, hcC):
            c = ar / (1.0 / hh + half / k[i])
            np.add.at(diag, i, c); np.add.at(rhs, i, c * Tb)
        half = dy / 2 * mm; Tw = T[hot]
        for _ in range(30):                                          # hot-face temperature from the cell centre
            Tw = 0.5 * Tw + 0.5 * (T[hot] + np.interp(Tw, Ts, qs) * half / k[hot])
        hg = np.interp(Tw, Ts, qs) / (t0 - Tw)
        c = areaY * mm * mm / (1.0 / hg + half / k[hot])
        np.add.at(diag, hot, c); np.add.at(rhs, hot, c * t0)
        M = sp.csr_matrix((np.concatenate(vals + [diag]), (np.concatenate(rows + [np.arange(m)]), np.concatenate(cols + [np.arange(m)]))), shape=(m, m))
        Tn, info = cg(M, rhs, x0=T, rtol=1e-9, maxiter=6000, M=sp.diags(1 / diag))
        if info:
            raise RuntimeError("3-D conduction did not converge")
        dT = np.abs(Tn - T).max(); T = Tn
        if dT < 0.05:
            break
    F = np.full(S.shape, np.nan); F[solid] = T
    Th = np.full(len(hot), np.nan); Th[:] = Tw
    q_in = float((np.interp(Tw, Ts, qs) * areaY * mm * mm).sum())
    q_out = sum(float((ar / (1 / hh + half_ / np.interp(T[i], kT, kv)) * (T[i] - Tb)).sum()) for i, (ar, half_, hh) in zip(hcF, hcC))
    return dict(s=s, n=n, y=y, T=F, hot=Th.reshape(len(s), nn), hs=hs, balance=q_out / q_in - 1, cells=m, area=A)


def picture(sh, alpha, P, lift, h):
    """Shape at mid height and the 3-D hot-face temperature, both with neighbouring channels, engine axis vertical as printed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    z = np.load(ROOT / "data/e5/e5_channel_split_layer.npz")
    s, n, hot = z["s"], z["n"], z["hot"]
    sh_ = P * math.tan(alpha)
    X, Y_ = np.meshgrid(np.linspace(-9, 9, 721), np.linspace(-9, 11, 801))     # X round the engine, Y_ up in the print (mm, unrolled)
    S0, N0 = X * math.sin(alpha) - Y_ * math.cos(alpha) + 4, X * math.cos(alpha) + Y_ * math.sin(alpha)
    void, T = np.zeros(X.shape, bool), np.full(X.shape, np.nan)
    for k in range(-5, 6):
        ss, nn = S0 + k * sh_, N0 + k * P
        void |= sh.void(ss, nn, float(lift(h / 2)))
        q = (nn >= n[0] - (n[1] - n[0])) & (nn <= n[-1] + (n[1] - n[0])) & (ss > s[0]) & (ss < s[-1])
        T[q] = hot[np.clip(((ss[q] - s[0]) / (s[1] - s[0])).round().astype(int), 0, len(s) - 1), np.clip(((nn[q] - n[0]) / (n[1] - n[0])).round().astype(int), 0, len(n) - 1)]
    fig, ax = plt.subplots(1, 2, figsize=(11, 6), layout="constrained")
    ax[0].contourf(X, Y_, void, levels=[-0.5, 0.5, 1.5], colors=["#b9bec6", "#2f7fc1"])
    ax[0].set_title("Channels (blue) and metal (grey), mid height", fontsize=11)
    m = ax[1].pcolormesh(X, Y_, T, cmap="inferno", shading="auto", rasterized=True)
    ax[1].contour(X, Y_, void, levels=[0.5], colors="w", linewidths=0.6)
    ax[1].set_title("Hot wall temperature with the silica layer, 3-D", fontsize=11)
    fig.colorbar(m, ax=ax[1], label="K")
    for a in ax:
        a.set_aspect("equal"); a.set_xlabel("round the engine, mm"); a.set_ylabel("up in the print (toward the throat), mm")
    (ROOT / "docs/e5/img").mkdir(exist_ok=True)
    fig.savefig(ROOT / "docs/e5/img/channel_split.png", dpi=140)


def main():
    import verify_wall2d as w2
    rows = []
    for low in (False, True):
        r, st = engine(low)
        k = r.config.cooling[0]
        x0 = k.split_outside[0] * r.contour.r_t
        R = float(r.contour.radius(x0)); i = np.argsort(st["x"])
        f = lambda key, x: float(np.interp(x, st["x"][i], np.asarray(st[key])[i]))
        x9 = x0 + 1.5e-3
        w, h, t, _, land9, A9, D9 = r.channels.section(x0 + 1e-6, R)
        _, _, _, _, land18, A18, D18 = r.channels.section(x0 - 1e-6, R)
        alpha, beta = r.channels.helix(x0), math.atan((float(r.contour.radius(x0 + 1e-5)) - float(r.contour.radius(x0 - 1e-5))) / 2e-5)
        g1, g2, _ = r.channels.roof_facets(x0)
        sh = Shape(w * 1e3, (w + land18) * 1e3)
        up = np.array([-math.cos(alpha) * math.cos(beta), math.sin(alpha) * math.cos(beta), -math.sin(beta)])
        hc, Tb, p = f("h_c", x9), f("T_b", x0), f("p", x0)
        lift = lift_fn(g1, g2, h * 1e3)
        clo = r.config.structures.closeout_thickness * 1e3
        args = dict(wall=t * 1e3, h=h * 1e3, clo=clo, alpha=alpha, lift=lift, hc=hc, Tb=Tb, A1=w * h * 1e6, D1=2e3 * w * h / (w + h))
        case = "2.3x less heat, no layer" if low else "silica layer"
        for dx in ((0.2, 0.15, 0.12) if not low else (0.15,)):
            sol = solve3d(r, st, x0, sh, dx=dx, pitch=(w + land9) * 1e3, **args)
            core = (sol["s"] > -4) & (sol["s"] < 18)
            Th = sol["hot"][core]; ij = np.unravel_index(np.nanargmax(Th), Th.shape)
            rows.append(dict(case=case, what="3-D split", dx_mm=dx, T_hot_max=float(np.nanmax(Th)), at_s_mm=float(sol["s"][core][ij[0]]), at_n_mm=float(sol["n"][ij[1]]), T_hot_mean=float(Th.mean()), heat_balance=sol["balance"], cells=sol["cells"]))
            print(rows[-1], flush=True)
            if dx == 0.15:
                np.savez_compressed(ROOT / f"data/e5/e5_channel_split_{'low' if low else 'layer'}.npz", s=sol["s"], n=sol["n"], hot=sol["hot"], mid=sol["T"][:, :, int((t * 1e3 + h * 5e2) / (sol["y"][1] - sol["y"][0]))])
        sol = solve3d(r, st, x0, sh, dx=0.15, pitch=(w + land9) * 1e3, split=False, **args)
        mid = np.abs(sol["s"] - 6) < 3
        fe, T2, _ = w2.solve_cell(r.gas, x0, r.liner.conductivity, w, land9, t, h, hc, Tb, clo * 1e-3)
        rows.append(dict(case=case, what="3-D, straight single channel (check)", dx_mm=0.15, T_hot_max=float(np.nanmax(sol["hot"][mid])), heat_balance=sol["balance"]))
        rows.append(dict(case=case, what="2-D FE, straight single channel (check)", T_hot_max=float(np.max(T2))))
        print(rows[-2], rows[-1], flush=True)
        if not low:
            from bsep_sim.engine.analysis import gas_static_pressure
            from bsep_sim.heat.regen import IPACoolant
            ang = print_angles(sh, up, g1, g2)
            span = 2 * sh.b0 + 2 * sh.rn
            load = p - float(gas_static_pressure(r)(x0))
            rho = IPACoolant().state_Tp(Tb, p).rho
            md = r.mdot_fuel / k.n_channels
            An = 2 * sh.b0 * 1e-3 * h                                # both branches just after the nose
            V9, Vn, V18 = md / (rho * A9), md / (rho * An), md / (2 * rho * A18)
            # hand bound: the flow does not recover any of the speed it loses at each widening (Borda-Carnot), plus one velocity head of the branch for the turn
            dp = 0.5 * rho * ((V9 - Vn) ** 2 + (Vn - V18) ** 2 + V18 ** 2)
            sig = lambda b: load * (b * 1e-3) ** 2 / (2 * t * t) / 1e6  # clamped strip
            rows += [dict(case="load", what="liner span at the widest opening, mm", value=span), dict(case="load", what="coolant minus gas pressure, bar", value=load / 1e5),
                     dict(case="load", what="bending stress there, clamped strip, MPa", value=sig(span)), dict(case="load", what="same for the plain channel, MPa", value=sig(w * 1e3)),
                     dict(case="flow", what="speed single / after nose / branch, m/s", value=V9, value2=Vn, value3=V18), dict(case="flow", what="pressure loss, upper bound, bar", value=dp / 1e5),
                     dict(case="shape", what="pitch single / branch, nose position, mm", value=(w + land9) * 1e3, value2=(w + land18) * 1e3, value3=sh.sn)]
            for q in rows[-7:]:
                print(q)
            for a, b in ang.items():
                rows.append(dict(case="print angle from horizontal, deg", what=a, T_hot_max=None, angle=b))
    pd.DataFrame(rows).to_csv(ROOT / "data/e5/e5_channel_split.csv", index=False)
    picture(sh, alpha, (w + land9) * 1e3, lift, h * 1e3)


if __name__ == "__main__":
    main()
