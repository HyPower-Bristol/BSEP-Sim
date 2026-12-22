# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flows and c* efficiency through a burn from the chamber pressure and the feed readings, with an extended Kalman filter and a backward pass
(docs/models/inverse-heat-flux.md#filter).

State: oxidiser flow, fuel flow, c* efficiency, each a random walk. Readings: chamber pressure = eta c*(pc, O/F) (mo + mf) / At, the flowmeters, and the pressure ahead of the
injector = pc + (m / CdA)^2 / (2 rho) where the CdA is given. The noise of each reading comes from its own record, and the two speeds at which the state may walk (flows,
efficiency) are the ones that make the record most likely. A flow that no reading fixes is refused.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from bsep_sim.data.inverse import NotDetermined, noise_of

SAMPLES = 1200               # the record is averaged to about this many steps


@dataclass
class Track:
    t: np.ndarray
    x: np.ndarray                  # (step, 3): oxidiser flow, fuel flow, efficiency
    sd: np.ndarray                 # the same shape
    walk: tuple                    # relative change per square root of a second: flows, efficiency
    tau: tuple                     # s, how fast the flows and the efficiency are followed
    whiteness: float               # mean of the squared, scaled surprises. 1 for a filter that fits the record
    dt: float
    checks: list = field(default_factory=list)
    flags: list = field(default_factory=list)


def _model(At, cstar, inj):
    """h(x) -> predicted readings, and its slopes. inj: [(state index, 1 / (2 rho CdA^2))]."""
    def h(x, pc0):
        mo, mf, eta = x
        c = lambda a, b: cstar(pc0, a / b)                                                                        # noqa: E731
        pc = lambda a, b, e: e * c(a, b) * (a + b) / At                                                              # noqa: E731
        p = pc(mo, mf, eta)
        s = 1e-4
        dp = np.array([(pc(mo * (1 + s), mf, eta) - p) / (mo * s), (pc(mo, mf * (1 + s), eta) - p) / (mf * s), p / eta])
        z, H = [p, mo, mf], [dp, np.array([1.0, 0, 0]), np.array([0, 1.0, 0])]
        for i, k in inj:
            g = dp.copy()
            g[i] += 2 * k * x[i]
            z.append(p + k * x[i] ** 2)
            H.append(g)
        return np.array(z), np.array(H)
    return h


def _filter(z, use, R, h, x0, P0, q, dt, keep=False):
    x, P, Q = x0.copy(), P0.copy(), np.diag((q * x0) ** 2 * dt)
    like, nis, count, hist = 0.0, 0.0, 0, []
    for k in range(len(z)):
        Pp = P + Q if k else P
        xp = x
        ok = use & np.isfinite(z[k])
        pred, H = h(x, z[k, 0] if np.isfinite(z[k, 0]) else 1e6)
        H, v = H[ok], (z[k] - pred)[ok]
        S = H @ Pp @ H.T + np.diag(R[ok])
        Si = np.linalg.inv(S)
        G = Pp @ H.T @ Si
        x = xp + G @ v
        x[:2] = np.maximum(x[:2], 1e-3 * x0[:2])
        P = (np.eye(3) - G @ H) @ Pp
        e = float(v @ Si @ v)
        like += 0.5 * (e + np.linalg.slogdet(S)[1])
        nis, count = nis + e, count + len(v)
        if keep:
            hist.append((xp, Pp, x.copy(), P.copy(), G @ H))
    return like, nis / max(count, 1), hist


def track(t, readings, At, cstar, *, cda=None, rho=None, start=None, stop=None) -> Track:
    """readings: dict of arrays in SI units: pc, and mdot_ox, mdot_fuel, p_ox_manifold, p_fuel_manifold as far as they are there. cstar(pc, O/F): ideal c*, m/s.
    cda, rho: dict(ox=, fuel=) of the injector, m2 and kg/m3. start, stop: the burn, with flow on both sides."""
    from scipy.optimize import minimize
    cda, rho = cda or {}, rho or {}
    flags = []
    if "pc" not in readings:
        raise NotDetermined("the chamber pressure is needed: nothing else fixes the c* efficiency")
    sides = dict(ox="mdot_ox", fuel="mdot_fuel")
    inj, extra = [], []
    for i, s in enumerate(sides):
        if cda.get(s) and rho.get(s) and f"p_{s}_manifold" in readings:
            inj.append((i, 1 / (2 * rho[s] * cda[s] ** 2)))
            extra.append(f"p_{s}_manifold")
        elif sides[s] not in readings:
            name = dict(ox="oxidiser", fuel="fuel")[s]
            raise NotDetermined(f"nothing fixes the {name} flow: there is no flowmeter reading, and no pressure ahead of the injector with a CdA and a density")
    keys = ["pc", "mdot_ox", "mdot_fuel", *extra]
    t = np.asarray(t, float)
    sel = (t >= (t[0] if start is None else start)) & (t <= (t[-1] if stop is None else stop))
    if sel.sum() < 50:
        raise ValueError("the stretch holds fewer than 50 samples")
    n = max(1, int(sel.sum()) // SAMPLES)
    tt = t[sel]
    m = len(tt) // n
    block = lambda v: np.nanmean(np.where(np.isfinite(v), v, np.nan)[:m * n].reshape(m, n), axis=1) if np.isfinite(v).any() else np.full(m, np.nan)              # noqa: E731
    z = np.column_stack([block(np.asarray(readings[k], float)[sel]) if k in readings else np.full(m, np.nan) for k in keys])
    tb = tt[:m * n].reshape(m, n).mean(1)
    dt = float(tb[1] - tb[0])
    use = np.isfinite(z).any(0)
    R = np.array([noise_of(z[:, j]) if use[j] else 1.0 for j in range(len(keys))])
    scale = np.nanmedian(np.abs(z[:, use]), axis=0)
    R[use] = np.maximum(R[use], 1e-5 * scale)
    R = R ** 2
    med = {k: float(np.nanmedian(z[:, j])) for j, k in enumerate(keys) if use[j]}
    if not med["pc"] > 0:
        raise ValueError("the chamber pressure must be absolute and above zero in the stretch")
    flow = {}
    for i, s in enumerate(sides):
        if sides[s] in med:
            flow[s] = med[sides[s]]
        else:
            k = next(v for a, v in inj if a == i)
            flow[s] = math.sqrt(max(med[f"p_{s}_manifold"] - med["pc"], 0.0) / k)
        if not flow[s] > 0:
            raise ValueError(f"the {'oxidiser' if s == 'ox' else 'fuel'} flow is not above zero in the stretch: choose the burn")
    eta = med["pc"] * At / (cstar(med["pc"], flow["ox"] / flow["fuel"]) * (flow["ox"] + flow["fuel"]))
    x0, P0 = np.array([flow["ox"], flow["fuel"], eta]), np.diag([(0.3 * flow["ox"]) ** 2, (0.3 * flow["fuel"]) ** 2, (0.3 * eta) ** 2])
    h = _model(At, cstar, inj)
    speeds = lambda u: 10.0 ** np.array([u[0], u[0], u[1]])                                                             # noqa: E731
    lo, hi = -4.5, 1.0

    def cost(u):
        w = np.clip(u, lo, hi)
        return _filter(z, use, R, h, x0, P0, speeds(w), dt)[0] + 1e3 * float(np.sum((np.asarray(u) - w) ** 2))
    best = min((minimize(cost, u0, method="Nelder-Mead", options=dict(xatol=0.03, fatol=0.05, maxfev=60)) for u0 in ((-1.5, -1.5), (-3.0, -3.0))), key=lambda r: r.fun)
    u = np.clip(best.x, lo, hi)
    _, white, hist = _filter(z, use, R, h, x0, P0, speeds(u), dt, keep=True)
    x, P = hist[-1][2], hist[-1][3]
    xs, ps = [x], [P]
    for k in range(m - 2, -1, -1):                                                # backward pass of Rauch, Tung and Striebel
        xf, Pf = hist[k][2], hist[k][3]
        Pn, xn = hist[k + 1][1], hist[k + 1][0]
        C = Pf @ np.linalg.inv(Pn)
        x, P = xf + C @ (x - xn), Pf + C @ (P - Pn) @ C.T
        xs.append(x)
        ps.append(P)
    x, P = np.array(xs[::-1]), np.array(ps[::-1])
    gain = np.median([np.clip(np.diag(g[4]), 1e-9, 1 - 1e-9) for g in hist[m // 4:]], axis=0)              # share of a change of the state taken up in one step
    follow = lambda g: float(-dt / math.log(1 - g))                                                          # noqa: E731
    if abs(white - 1) > 0.3:
        flags.append(f"NOT CHECKED: the surprises are {white:.2f} times as large as the filter expects, so the noise of the record is not white or the model does not fit. The bands are not to be trusted")
    if inj:
        flags.append("the CdA of the injector is taken as it is given: an error in it goes into the flow")
    flags += ["NOT CHECKED: the bands hold the noise of the record. Errors of the instruments, the throat area and the ideal c* are not in them", "The filling of the chamber is left out, so a change within a few milliseconds is not followed"]
    a, b = m // 4, 3 * m // 4
    mid = {k: float(np.nanmean(z[a:b, j])) for j, k in enumerate(keys) if use[j]}
    checks = []
    if "mdot_ox" in mid and "mdot_fuel" in mid:
        hand = mid["pc"] * At / (cstar(mid["pc"], mid["mdot_ox"] / mid["mdot_fuel"]) * (mid["mdot_ox"] + mid["mdot_fuel"]))
        checks.append(dict(quantity="c* efficiency, middle half", sim=float(x[a:b, 2].mean()), hand=hand, ratio=hand / float(x[a:b, 2].mean()), method="mean pressure times throat area over the ideal c* and the mean flows"))
    return Track(tb, x, np.sqrt(np.maximum(np.einsum("kii->ki", P), 0)), (float(10 ** u[0]), float(10 ** u[1])), (follow(min(gain[:2])), follow(gain[2])), white, dt, checks, flags)


def cstar_table(cfg, p_amb=101325.0, fuel_T=293.15, ox_T=None, of=(0.5, 6.0), pc=(5e5, 1.2e7)):
    """Ideal c*(pc, O/F) of an engine config from CEA, on a table so that the filter can call it often."""
    from scipy.interpolate import RectBivariateSpline

    from bsep_sim.engine.offdesign import Cstar
    c = Cstar(cfg, p_amb, fuel_T, ox_T, 70e5 if ox_T else None).bind(cfg.chamber.eps)
    ofs, ps = np.geomspace(*of, 45), np.geomspace(*pc, 6)
    s = RectBivariateSpline(np.log(ps), ofs, [[c.direct(p, o) for o in ofs] for p in ps], kx=2, ky=1)
    return lambda p, o: float(s(math.log(min(max(p, pc[0]), pc[1])), min(max(o, of[0]), of[1]))[0, 0])
