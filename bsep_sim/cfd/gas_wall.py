# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Gas-side wall heat flux from the 2-D axisymmetric Euler edge state and the integral boundary layer (docs/models/fast-gas-wall.md).

The inviscid wall pressure of bsep_sim.cfd.euler2d, interpolated to the march grid, sets the boundary-layer edge: with uniform p0 and T0 and no
shocks the wall streamline is isentropic, so M, T and rho U follow from p_wall (the Euler near-wall M and T, which are linear extrapolations from
the first two cell rows, are returned as `mach_euler` and `T_euler` for comparison). The edge feeds bsep_sim.heat.gas_integral.march unchanged
(Elliott-Bartz-Silver integral method as in Bartz 1965), so q(x) = St rho_e U_e cp (T_aw - T_w) differs from IntegralGas only through the edge.
The same march over the 1-D isentropic area-ratio edge is returned beside it. two_way=True displaces the wall by the displacement thickness and
solves the inviscid flow again.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d

from bsep_sim.cfd import euler2d
from bsep_sim.heat import gas_integral as gi

T_WALL_DEFAULT = 0.25          # T_w / T0 when no wall temperature is given and the source has no cooling march (IntegralGas default)
PT_FLAG = 0.03                 # flag the isentropic wall-edge assumption when total pressure one cell row off the wall departs from p0 by more than this
SMOOTH_RT = 1.0                # Gaussian width of the displacement applied to the inviscid wall, in throat radii
P_RATIO_MAX = 0.9999           # wall p / p0 above this is clipped (M about 0.015): a stagnation-pressure spike would otherwise give M -> 0
MESH_FAST_FLAG = ("FAST_MESH: at quality 'fast' q changed by up to 17 % within 5 mm downstream of a 0.38 r_t throat arc and by up to 10 % at the barrel-to-convergent "
                  "junction against 'fine' on the test case (2 % or less elsewhere, docs/models/fast-gas-wall.md)")


class GasWallCancelled(RuntimeError):
    pass


@dataclass
class GasWallResult:
    x: np.ndarray
    r: np.ndarray
    mach_edge: np.ndarray
    p_edge: np.ndarray
    T_edge: np.ndarray
    rho_u_edge: np.ndarray
    tw: np.ndarray
    T_aw: np.ndarray
    h: np.ndarray
    q: np.ndarray
    st: np.ndarray
    cf: np.ndarray
    re_theta: np.ndarray
    theta: np.ndarray
    phi: np.ndarray
    H: np.ndarray
    delta_star: np.ndarray
    mach_euler: np.ndarray
    T_euler: np.ndarray
    one_d: dict
    summary: dict
    flags: list = field(default_factory=list)
    flow: object = None
    gas: dict = field(default_factory=dict)

    def arrays(self):
        """Every plottable array by name (SI: m, Pa, K, W/m2, W/m2K, kg/m2s); `*_1d` keys are the 1-D isentropic-edge march."""
        keys = ("x", "r", "mach_edge", "p_edge", "T_edge", "rho_u_edge", "tw", "T_aw", "h", "q", "st", "cf", "re_theta", "theta", "phi", "H",
                "delta_star", "mach_euler", "T_euler")
        out = {k: getattr(self, k) for k in keys}
        out.update({k + "_1d": v for k, v in self.one_d.items()})
        return out


def gas_from_engine(res):
    """Gas of an EngineResult as euler2d.from_engine takes it: p0 = Pc, T0 = Tc eta_c*^2, R = Ru / MW, gamma = cp / (cp - R) with the frozen chamber cp."""
    from bsep_sim.thermochem import cea
    cfg, o = res.config, res.config.operating
    tr = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    R = 8314.462618 / res.perf.mw_chamber
    return dict(p0=float(o.pc), T0=float(res.perf.tc * o.eta_cstar ** 2), gamma=float(tr.cp / (tr.cp - R)), R=float(R), cp=float(tr.cp),
                mu0=float(tr.mu), pr=float(tr.pr), p_amb=float(o.p_amb))


def _check_gas(gas):
    need = ("p0", "T0", "gamma", "R", "mu0", "pr")
    miss = [k for k in need if k not in gas]
    if miss:
        raise ValueError(f"gas lacks {miss}. Needs p0, T0, gamma, R, mu0, pr (cp optional)")
    gas = dict(gas)
    gas.setdefault("cp", gas["gamma"] * gas["R"] / (gas["gamma"] - 1.0))
    gas.setdefault("p_amb", 101325.0)
    if gas["p_amb"] >= gas["p0"]:
        gas["p_amb"] = 1e-3 * gas["p0"]
    return gas


def mass_flux_ideal(gas, r_t):
    g = gas["gamma"]
    return gas["p0"] * math.pi * r_t ** 2 * math.sqrt(g / (gas["R"] * gas["T0"])) * (2.0 / (g + 1.0)) ** ((g + 1.0) / (2.0 * (g - 1.0)))


def euler_edge(wall, x, gas):
    """Edge state on the grid x from an Euler wall dict (x, p, mach, T): ln p interpolated (PCHIP, end values held, last half cell extrapolated
    linearly), then M, T, rho U from isentropic relations at p0, T0. Returns dict mach, p, T, rho_u."""
    g, R, p0, T0 = gas["gamma"], gas["R"], gas["p0"], gas["T0"]
    xw, pw = np.asarray(wall["x"], float), np.asarray(wall["p"], float)
    lp = np.log(pw)
    lo, hi = xw[0], xw[-1]
    ex = [x[0]] if x[0] < lo else []
    xs = np.concatenate((ex, xw, [x[-1]] if x[-1] > hi else []))
    ys = np.concatenate(([lp[0]] * len(ex), lp, [lp[-1] + (lp[-1] - lp[-2]) / (xw[-1] - xw[-2]) * (x[-1] - hi)] if x[-1] > hi else []))
    p = np.exp(PchipInterpolator(xs, ys)(x))
    pr = np.minimum(p / p0, P_RATIO_MAX)
    M = np.maximum(np.sqrt(2.0 / (g - 1.0) * (pr ** (-(g - 1.0) / g) - 1.0)), 1e-4)
    T = T0 * pr ** ((g - 1.0) / g)
    return dict(mach=M, p=p0 * pr, T=T, rho_u=p0 * pr / (R * T) * M * np.sqrt(g * R * T))


def _wall_cell_check(flow, gas):
    """Largest departure of total pressure and temperature from p0 and T0 in the wall-adjacent cell row and in the row beyond it. The
    first row carries a numerical entropy layer behind a sharp expansion (test case: -12 to -19 % in p_t downstream of the throat arc); the second does not."""
    g = gas["gamma"]
    b = next(b for b in flow.blocks if b["name"] == "nozzle")
    out = []
    for j in (-1, -2):
        M, p, T = b["mach"][:, j], b["p"][:, j], b["T"][:, j]
        f = 1.0 + 0.5 * (g - 1.0) * M * M
        out += [float(np.abs(p * f ** (g / (g - 1.0)) / gas["p0"] - 1.0).max()), float(np.abs(T * f / gas["T0"] - 1.0).max())]
    return tuple(out)


class _Displaced:
    """Contour with the wall moved by the displacement thickness; the constant-area chamber upstream of the Euler start keeps one value so the
    inviscid chamber stays cylindrical."""

    def __init__(self, base, x, delta):
        self.x = np.asarray(x, float)
        self.r = np.asarray(base.radius(self.x), float) - delta
        self.r_t = float(self.r.min())
        self.x_injector, self.x_exit = float(base.x_injector), float(base.x_exit)
        self.segments = ()

    def radius(self, x):
        return np.interp(x, self.x, self.r)

    def area_ratio(self, x):
        return (self.radius(x) / self.r_t) ** 2


def _wall_profile(tw, x, source, gas):
    if tw is None or (isinstance(tw, str) and tw == "engine"):
        circ = getattr(source, "circuits", None)
        if circ:
            from bsep_sim.engine import analysis as an
            xs, ts = an._gas_surface_profile(source, circ)
            return np.interp(x, xs, ts), "engine"
        if isinstance(tw, str):
            raise ValueError("tw='engine' needs an EngineResult with the cooling march run")
        return np.full_like(x, T_WALL_DEFAULT * gas["T0"]), "assumed"
    if callable(tw):
        return np.array([float(tw(v)) for v in x]), "given"
    if isinstance(tw, (tuple, list)) and len(tw) == 2 and np.ndim(tw[0]) == 1:
        xs, ts = np.asarray(tw[0], float), np.asarray(tw[1], float)
        o = np.argsort(xs)
        return np.interp(x, xs[o], ts[o]), "given"
    return np.full_like(x, float(tw)), "given"


def _march(x, r, edge, tw, gas, re_theta0, n, cf_model):
    f0 = 1.0 + 0.5 * (gas["gamma"] - 1.0) * edge["mach"][0] ** 2
    th0 = gi.theta_start(re_theta0, edge["rho_u"][0], gas["mu0"] * f0 ** (-gi.OMEGA))
    return gi.march(x, r, edge["mach"], edge["rho_u"], tw, t0=gas["T0"], gamma=gas["gamma"], cp0=gas["cp"], mu0=gas["mu0"], pr0=gas["pr"],
                    theta0=th0, n=n, cf_model=cf_model)


def _heat(bl, tw):
    return bl["h"] * (bl["t_aw"] - tw)


def _wall_heat(x, r, q):
    rx = np.gradient(r, x)
    return float(np.trapezoid(2.0 * math.pi * r * np.sqrt(1.0 + rx * rx) * q, x))


def solve_gas_wall(source, tw=None, *, gas=None, flow=None, re_theta0=gi.RE_THETA_START, n=gi.N_STANTON, cf_model="adiabatic", two_way=False,
                   iterations=1, quality="fast", n_steps=800, progress=None, cancel=None):
    """Wall heat flux q(x) along the nozzle wall, injector face to exit.

    source: an EngineResult (gas and contour taken from it) or a contour (x, r, r_t, x_injector, x_exit, radius) with `gas`.
    tw: wall temperature [K] for the gas-side surface: None (the engine's cooled wall if its cooling march was run, else 0.25 T0, flagged),
        "engine", a scalar, a callable x -> K, or (x, T) arrays held at the end values.
    gas: dict p0, T0, gamma, R, mu0, pr (cp, p_amb optional); required for a contour.
    flow: a FlowField already solved for this contour and gas (skips the Euler solve; one-way only for the first pass).
    two_way: displace the wall by delta* and re-solve, `iterations` times.
    progress(frac, msg) is called between stages and inside the Euler iterations; cancel() is polled at the same points and a true return
    raises GasWallCancelled; any exception either raises propagates."""
    if hasattr(source, "contour"):
        con = source.contour
        gas = _check_gas(gas or gas_from_engine(source))
    else:
        con = source
        if gas is None:
            raise ValueError("a contour needs gas=dict(p0, T0, gamma, R, mu0, pr)")
        gas = _check_gas(gas)
    if not (re_theta0 > 0 and 0.0 <= n <= 0.5 and iterations >= 1 and n_steps >= 50):
        raise ValueError("re_theta0 > 0, 0 <= n <= 0.5, iterations >= 1, n_steps >= 50 required")
    t_start = time.perf_counter()
    passes = 1 + (iterations if two_way else 0)

    def tick(frac, msg):
        if cancel is not None and cancel():
            raise GasWallCancelled("cancelled")
        if progress is not None:
            progress(min(max(frac, 0.0), 1.0), msg)

    def solve_flow(c, k):
        lo, hi = k / passes, (k + 0.9) / passes
        return euler2d.solve(c, p0=gas["p0"], T0=gas["T0"], gamma=gas["gamma"], R=gas["R"], p_amb=gas["p_amb"], quality=quality,
                             progress=lambda f, m: tick(lo + (hi - lo) * f, f"pass {k + 1}/{passes}: {m}"))

    tick(0.0, "set up")
    mdot_id = mass_flux_ideal(gas, con.r_t)
    ig = gi.IntegralGas(con, gas["T0"], gas["gamma"], gas["cp"], gas["mu0"], gas["pr"], mdot_id, r_curv=0.0, n=n, cf_model=cf_model,
                        re_theta0=re_theta0, n_steps=n_steps)
    x, r = ig.x, ig.r
    twg, tw_kind = _wall_profile(tw, x, source, gas)
    bl1 = ig.set_wall(x, twg)
    one_d = dict(mach=bl1["mach"], rho_u=bl1["rho_u"], T_aw=bl1["t_aw"], h=bl1["h"], q=_heat(bl1, twg), st=bl1["st"], cf=bl1["cf"],
                 re_theta=bl1["re_theta"], theta=bl1["theta"], H=bl1["H"], delta_star=bl1["H"] * bl1["theta"])
    flags, timings, hist = [], dict(), []
    x0 = euler2d._x_start(con)
    fl, k = flow, 0
    cur = con
    while True:
        t0 = time.perf_counter()
        if fl is None:
            tick(k / passes, f"pass {k + 1}/{passes}: inviscid flow")
            fl = solve_flow(cur, k)
        timings[f"euler_{k}"] = time.perf_counter() - t0
        tick((k + 0.9) / passes, f"pass {k + 1}/{passes}: boundary layer")
        t1 = time.perf_counter()
        edge = euler_edge(fl.wall, x, gas)
        bl = _march(x, r, edge, twg, gas, re_theta0, n, cf_model)
        if not np.isfinite(bl["h"]).all() or (bl["theta"] <= 0).any():
            raise RuntimeError(f"boundary-layer march failed on pass {k + 1} (non-positive momentum thickness): the Euler wall pressure is not smooth enough")
        timings[f"march_{k}"] = time.perf_counter() - t1
        q = _heat(bl, twg)
        ds = bl["H"] * bl["theta"]
        hist.append(dict(q_peak=float(q.max()), mdot=fl.summary["mdot"], throat_radius=float(cur.r_t)))
        if k >= passes - 1:
            break
        dsu = gaussian_filter1d(np.interp(np.maximum(x, x0), x, ds), SMOOTH_RT * con.r_t / (x[1] - x[0]), mode="nearest")
        cur = _Displaced(con, x, np.where(x < x0, np.interp(x0, x, dsu), dsu))
        fl, k = None, k + 1
    if two_way:
        d = hist[-1]["q_peak"] / hist[-2]["q_peak"] - 1.0
        flags.append(f"TWO_WAY: wall displaced by delta* {iterations} time(s); peak q changed {d:+.1%} on the last pass, throat radius "
                     f"{hist[0]['throat_radius'] * 1e3:.3f} -> {hist[-1]['throat_radius'] * 1e3:.3f} mm, Euler mdot {hist[-1]['mdot'] / hist[0]['mdot'] - 1.0:+.2%}")
    pt1, tt1, pt_dev, tt_dev = _wall_cell_check(fl, gas)
    flags += [f"EULER: {m}" for m in fl.flags]
    if pt_dev > PT_FLAG:
        flags.append(f"WALL_ENTROPY: total pressure one row off the wall departs from p0 by {pt_dev:.1%}. The isentropic edge from the wall pressure is not exact")
    if tw_kind == "assumed":
        flags.append(f"WALL_ASSUMED: no wall temperature given and no cooling march in the source. T_w = {T_WALL_DEFAULT:g} T0 everywhere")
    flags.append(f"START_ASSUMED: the layer starts at Re_theta {re_theta0:g} at the injector face (assumption, docs/models/heat-gas-integral.md)")
    flags.append("UNVALIDATED: held out against JPL TR 32-415 heated air and against the RANS of test case A only. No combustion-gas heat-flux measurement "
                 "(docs/verification/gas-wall-validation.md)")
    if quality == "fast":
        flags.append(MESH_FAST_FLAG)
    if bl["clipped"]:
        flags.append(f"SHAPE_CLIPPED: phi/theta left the shape table at {bl['clipped']} march evaluations")
    up = np.nonzero(bl["re_theta"] >= gi.RE_THETA_TURBULENT)[0]
    j = int(up[0]) if len(up) else 0
    i = j + int(np.argmin(bl["re_theta"][j:]))
    if bl["re_theta"][i] < gi.RE_THETA_TURBULENT:
        flags.append(f"RE_THETA_LOW: minimum Re_theta {bl['re_theta'][i]:.0f} at x = {x[i] * 1e3:.1f} mm, below the 600 where the JPL layers left turbulent flow")
    ip, ip1 = int(np.argmax(q)), int(np.argmax(one_d["q"]))
    sm = dict(q_peak=float(q[ip]), x_q_peak=float(x[ip]), q_peak_1d=float(one_d["q"][ip1]), x_q_peak_1d=float(x[ip1]),
              q_throat=float(np.interp(0.0, x, q)), q_throat_1d=float(np.interp(0.0, x, one_d["q"])),
              Q_wall=_wall_heat(x, r, q), Q_wall_1d=_wall_heat(x, r, one_d["q"]),
              Q_wall_to_throat=_wall_heat(x[x <= 0], r[x <= 0], q[x <= 0]), enthalpy_flow=mdot_id * gas["cp"] * (gas["T0"] - float(twg.mean())),
              mdot_ideal=mdot_id, mdot_euler=fl.summary["mdot"], wall_cell_pt_dev=pt_dev, wall_cell_Tt_dev=tt_dev, wall_row0_pt_dev=pt1, wall_row0_Tt_dev=tt1,
              mach_edge_dev_max=float(np.abs(edge["mach"] / np.interp(x, fl.wall["x"], fl.wall["mach"]) - 1.0)[x > fl.wall["x"][0]].max()),
              re_theta_min=float(bl["re_theta"][i]), euler_iterations=fl.summary["iterations"], euler_converged=bool(fl.summary["converged"]),
              passes=passes, wall_source=tw_kind, quality=quality, two_way_history=hist, seconds_euler=sum(v for k_, v in timings.items() if k_.startswith("euler")),
              seconds_march=sum(v for k_, v in timings.items() if k_.startswith("march")), seconds=time.perf_counter() - t_start)
    sm["Q_over_enthalpy"] = sm["Q_wall"] / sm["enthalpy_flow"]
    tick(1.0, "done")
    return GasWallResult(x=x, r=r, mach_edge=edge["mach"], p_edge=edge["p"], T_edge=edge["T"], rho_u_edge=edge["rho_u"], tw=twg, T_aw=bl["t_aw"], h=bl["h"],
                         q=q, st=bl["st"], cf=bl["cf"], re_theta=bl["re_theta"], theta=bl["theta"], phi=bl["phi"], H=bl["H"], delta_star=ds,
                         mach_euler=np.interp(x, fl.wall["x"], fl.wall["mach"]), T_euler=np.interp(x, fl.wall["x"], fl.wall["T"]), one_d=one_d,
                         summary=sm, flags=flags, flow=fl, gas=gas)
