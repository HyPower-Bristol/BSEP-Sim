# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chambers without a coolant jacket for short fires: heat sink, radiation-cooled and ablative walls (docs/models/heat-uncooled.md). SI units.

heat sink   radial transient conduction in a solid wall of thickness t(x), heated on the bore by the engine's own gas side (Bartz or the chosen basis,
            film, deposit, radiation), outer surface adiabatic or radiating. Implicit cylindrical finite volumes, k(T) and c_p(T).
radiation   steady balance of the same gas-side flux with emissivity sigma T^4 on the outer surface and the conduction drop through the wall.
ablative    char depth of silica-phenolic after the burn, Huzel and Huang, NASA SP-125 equation 4-36 with the material constants of its sample
            calculation 4-6.
A film-cooled chamber without a jacket is the heat sink with a `film` block.
"""
from __future__ import annotations

import math

import numpy as np

SIGMA = 5.670374419e-8
IN, PSIA, BTU, LB = 0.0254, 6894.757293168, 1055.05585, 0.45359237
# SP-125 sample calculation 4-6 (printed page 120): c, R_r, R_v, C_p Btu/(lb F), rho lb/in3, k Btu/(in2 s F/in), L_p Btu/lb, T_d R
SILICA_PHENOLIC = dict(c=1.05, Rr=0.3, Rv=0.41, cp=0.38, rho=0.061, k=9.8e-6, Lp=686.0, Td=1460.0)
EROSION_IN_S = (0.00005, 0.0005)            # throat erosion rates below 150 psia, same page
# how the lines of a failed check start (bsep uncooled, exit code 3)
FAILS = ("UNCOOLED CHAMBER: above the", "UNCOOLED CHAMBER: the bore reaches", "UNCOOLED CHAMBER: the char")
ABLATIVE_PC_PSIA = (300.0, 1000.0)          # most designs up to 300 psia, with film or a throat insert up to 1000 psia (printed page 118)


def char_depth(t, pc, T_aw, m=SILICA_PHENOLIC):
    """Char depth in m after t seconds at chamber pressure pc [Pa] and adiabatic wall temperature T_aw [K], SP-125 equation 4-36."""
    if not (t > 0 and pc > 0):
        raise ValueError("ablative wall: burn time and chamber pressure must be above 0")
    Tr = 1.8 * T_aw
    if Tr <= m["Td"]:
        return 0.0
    g = m["Rr"] * m["Rv"] * m["cp"]
    a = m["c"] * math.sqrt(2.0 * m["k"] * t / (g * m["rho"]) * math.log(1.0 + g * (Tr - m["Td"]) / m["Lp"])) * (pc / PSIA / 100.0) ** 0.4
    return a * IN


class Wall:
    """Wall material: k(T), c_p(T), density. T_max: end of its conductivity data, T_use: its own hot-wall limit, T_melt: start of melting. None = not held."""

    def __init__(self, k, cp, rho, name, T_max=None, T_use=None, T_melt=None):
        self.k, self.cp, self.rho, self.name, self.T_max, self.T_use, self.T_melt = k, cp, rho, name, T_max, T_use, T_melt

    @property
    def limit(self):
        """(K, what it is): the lower of the material's hot-wall limit and the end of its conductivity data, or None."""
        q = [(v, n) for v, n in ((self.T_use, "limit of the material"), (self.T_max, "end of the material data")) if v is not None]
        return min(q) if q else None

    @classmethod
    def named(cls, name):
        from bsep_sim.materials import liner as lm, registry
        m = lm.get(name)
        g = registry.get(name)
        cp, rho = lm.thermal_mass(name)
        return cls(lambda T: np.vectorize(m.conductivity, otypes=[float])(T), lambda T: np.vectorize(cp, otypes=[float])(T), rho, name, m.T_range[1], g.T_wg_limit, g.T_melt)

    @classmethod
    def constant(cls, k, cp, rho, name="user material"):
        return cls(lambda T: np.full(np.shape(T), float(k)), lambda T: np.full(np.shape(T), float(cp)), float(rho), name)

    def table(self, lo=250.0, hi=3500.0, n=326):
        T = np.linspace(lo, hi, n)
        return T, self.k(T), self.cp(T)


def heat_sink(x, r, t, q, wall, burn, T_start=293.15, emissivity=0.0, T_ambient=293.15, n=24, dt=None):
    """March all stations together. x, r, t: arrays (station, bore radius, thickness). q(x_i, T) -> W/m2. Returns dict(t, T_hot (n_t, n_x), T_out, T (n_x, n + 1), E)."""
    x, r, t = (np.asarray(v, float) for v in (x, r, t))
    if np.any(t <= 0) or not burn > 0:
        raise ValueError("heat sink: wall thickness and burn time must be above 0")
    # node spacing grows outwards: the steep gradient sits at the bore
    s = (np.linspace(0.0, 1.0, n + 1)) ** 1.6
    rn = r[:, None] + t[:, None] * s
    rf = 0.5 * (rn[:, 1:] + rn[:, :-1])
    edge = np.concatenate([rn[:, :1], rf, rn[:, -1:]], axis=1)
    V = math.pi * (edge[:, 1:] ** 2 - edge[:, :-1] ** 2)              # per metre of length
    G = 2.0 * math.pi / np.log(rn[:, 1:] / rn[:, :-1])
    Tt, kt, ct = wall.table()
    Tq = np.linspace(200.0, 3500.0, 67)
    Q = np.array([[q(float(a), float(v)) for v in Tq] for a in x]) * (2.0 * math.pi * r)[:, None]
    dT = Tq[1] - Tq[0]
    T = np.full((len(x), n + 1), float(T_start))
    dt = dt or min(0.01, burn / 200.0)
    steps = int(math.ceil(burn / dt))
    dt = burn / steps
    ts, hot, out, E = [0.0], [T[:, 0].copy()], [T[:, -1].copy()], np.zeros(len(x))
    ii = np.arange(len(x))
    for _ in range(steps):
        Tn = T
        for _ in range(3):                                             # Picard on properties and the linearised gas flux
            km = np.interp(0.5 * (Tn[:, 1:] + Tn[:, :-1]), Tt, kt) * G
            C = wall.rho * np.interp(Tn, Tt, ct) * V / dt
            j = np.clip(((Tn[:, 0] - Tq[0]) / dT).astype(int), 0, len(Tq) - 2)
            sl = (Q[ii, j + 1] - Q[ii, j]) / dT
            q0 = Q[ii, j] + sl * (Tn[:, 0] - Tq[j]) - sl * Tn[:, 0]
            a, c = np.zeros_like(T), np.zeros_like(T)
            a[:, 1:], c[:, :-1] = -km, -km
            b = C - a - c
            d = C * T
            b[:, 0] -= sl
            d[:, 0] += q0
            if emissivity > 0:
                A = 2.0 * math.pi * rn[:, -1] * emissivity * SIGMA
                b[:, -1] += 4.0 * A * Tn[:, -1] ** 3
                d[:, -1] += A * (3.0 * Tn[:, -1] ** 4 + T_ambient ** 4)
            for m in range(1, n + 1):                                  # Thomas algorithm, all stations at once
                w = a[:, m] / b[:, m - 1]
                b[:, m] -= w * c[:, m - 1]
                d[:, m] -= w * d[:, m - 1]
            new = np.empty_like(T)
            new[:, n] = d[:, n] / b[:, n]
            for m in range(n - 1, -1, -1):
                new[:, m] = (d[:, m] - c[:, m] * new[:, m + 1]) / b[:, m]
            Tn = new
        E += (q0 + sl * Tn[:, 0]) * dt
        T = Tn
        ts.append(ts[-1] + dt)
        hot.append(T[:, 0].copy())
        out.append(T[:, -1].copy())
    return dict(t=np.array(ts), T_hot=np.array(hot), T_out=np.array(out), T=T, r=rn, V=V, E=E)


def equalised(sol, wall, T_start):
    """Temperature of each station after the heat has spread through its wall with no loss, K."""
    Tt, _, ct = wall.table()
    H = np.concatenate([[0.0], np.cumsum(0.5 * (ct[1:] + ct[:-1]) * np.diff(Tt))])
    h = (np.interp(sol["T"], Tt, H) * sol["V"]).sum(axis=1) / sol["V"].sum(axis=1)
    return np.interp(h, H, Tt)


def time_to(sol, T_limit):
    """Earliest time at which any station reaches T_limit on the bore: (time, station index), or (nan, None)."""
    hit = sol["T_hot"] >= T_limit
    if not hit.any():
        return float("nan"), None
    i = int(np.argmax(hit.any(axis=1)))
    j = int(np.argmax(hit[i]))
    a, b = sol["T_hot"][i - 1, j], sol["T_hot"][i, j]
    f = (T_limit - a) / (b - a) if i and b > a else 1.0
    return float(sol["t"][i - 1] + f * (sol["t"][i] - sol["t"][i - 1])) if i else 0.0, j


def radiation(x, r, t, q, wall, emissivity, T_ambient=293.15):
    """(T_bore, T_outer) of the steady radiation-cooled wall at each station."""
    from scipy.optimize import brentq
    hot, out = [], []
    for a, ri, th in zip(x, r, t):
        ro = ri + th

        def bore(To):
            f = emissivity * SIGMA * (To ** 4 - T_ambient ** 4) * ro            # W/m over 2 pi
            Ti = To
            for _ in range(30):
                Ti = To + f * math.log(ro / ri) / float(wall.k(np.array(0.5 * (Ti + To))))
            return Ti, f
        g = lambda To: q(float(a), bore(To)[0]) * ri - bore(To)[1]          # noqa: B023, E731
        lo, hi = T_ambient, 3500.0
        if g(hi) > 0:
            raise ValueError(f"radiation-cooled wall: no balance below {hi:.0f} K at x = {a * 1e3:.1f} mm")
        To = brentq(g, lo, hi, xtol=1e-6)
        hot.append(bore(To)[0])
        out.append(To)
    return np.array(hot), np.array(out)


def verdict(T, user, wall):
    """Hottest wall temperature T against the design's limit `user` and the material. -> dict(status, limit, basis, why), status pass, fail or not checked.
    The design's limit applies when it is stricter than the material's. Above the material's limit nothing is known, so nothing passes there. Above melting everything fails."""
    m = wall.limit
    if wall.T_melt is not None and T >= wall.T_melt:
        return dict(status="fail", limit=wall.T_melt, basis="melting", why=f"{T:.0f} K is above the start of melting of {wall.name}, {wall.T_melt:.0f} K")
    if user is not None and T > user:
        return dict(status="fail", limit=user, basis="user limit", why=f"{T:.0f} K is above the user limit {user:.0f} K")
    if m is not None and T > m[0]:
        return dict(status="not checked", limit=m[0], basis=m[1], why=f"{T:.0f} K is above the {m[1]}, {m[0]:.0f} K, so nothing is known about the wall there")
    if user is None and m is None:
        return dict(status="not checked", limit=None, basis=None, why="this material has no limit. Give uncooled.T_limit")
    lim, basis = (user, "user limit") if m is None or (user is not None and user <= m[0]) else m
    return dict(status="pass", limit=lim, basis=basis, why="" if user is None or user <= lim else f"the user limit {user:.0f} K is above the {basis}, so {lim:.0f} K applies")


def _say(res, v, T, burn=None):
    """Summary keys and flags of a verdict."""
    if v["status"] == "pass":
        res.summary["unc_limit_margin"] = float(v["limit"] - T)
        res.flags.append(f"UNCOOLED CHAMBER: the wall stays {v['limit'] - T:.0f} K below the {v['basis']} {v['limit']:.0f} K" + (f" through the {burn:g} s burn" if burn else "") + (f". {v['why'][0].upper()}{v['why'][1:]}" if v["why"] else ""))
    else:
        res.flags.append(f"UNCOOLED CHAMBER: wall temperature {'NOT CHECKED' if v['status'] == 'not checked' else 'FAILS'}: {v['why']}")


def run(res):
    """Evaluate the block `uncooled` of an engine without a jacket: summary keys unc_*, res.uncooled, flags."""
    from bsep_sim.engine.analysis import _Station3
    cfg, con = res.config, res.contour
    u = cfg.uncooled
    x = np.unique(np.concatenate([np.linspace(con.x_injector, con.x_exit, u.n_stations), [0.0]]))
    r = np.array([float(con.radius(v)) for v in x])
    th = np.array([_Station3(u.thickness, con)(v) for v in x])
    S, F = res.summary, res.flags
    gas = res.gas
    qf = lambda a, T: float(gas.q(a, T)[0])          # noqa: E731
    out = dict(concept=u.concept, x=x, r=r, thickness=th)
    if u.concept == "ablative":
        T_aw = float(gas.t_drive(0.0))
        a = char_depth(u.burn, cfg.operating.pc, T_aw)
        out.update(char=a, T_aw=T_aw)
        S.update(unc_char_depth=a, unc_wall_min=float(th.min()), unc_char_margin=float(th.min()) - a, unc_erosion_low=EROSION_IN_S[0] * IN * u.burn,
                 unc_erosion_high=EROSION_IN_S[1] * IN * u.burn)
        F.append(f"UNCOOLED CHAMBER, ablative: char depth {a * 1e3:.2f} mm after {u.burn:g} s against a thinnest wall of {th.min() * 1e3:.2f} mm (silica-phenolic, NASA SP-125 equation 4-36). "
                 "UNVALIDATED for this engine")
        if a >= float(th.min()):
            F.append(f"UNCOOLED CHAMBER: the char reaches the outside of the thinnest wall within the {u.burn:g} s burn")
        p = cfg.operating.pc / PSIA
        if p > ABLATIVE_PC_PSIA[0]:
            F.append(f"UNCOOLED CHAMBER: {p:.0f} psia is above the 300 psia of most ablative chambers" + (" and above the 1000 psia reached with film cooling or a throat insert" if p > ABLATIVE_PC_PSIA[1]
                     else ". Up to 1000 psia has been run with film cooling or a throat insert") + " (SP-125)")
        res.uncooled = out
        return out
    wall = Wall.constant(u.conductivity, u.cp, u.density) if u.conductivity is not None else Wall.named(u.material or cfg.liner)
    lims = [v for v in (u.T_limit, wall.limit and wall.limit[0]) if v is not None]
    lim = min(lims) if lims else None                          # where the clock stops: the first limit that is reached
    if u.concept == "radiation":
        hot, outer = radiation(x, r, th, qf, wall, u.emissivity)
        out.update(T_hot=hot, T_outer=outer, wall=wall)
        i = int(np.argmax(hot))
        S.update(unc_T_max=float(hot[i]), unc_x_T_max_mm=float(x[i] * 1e3), unc_T_outer_max=float(outer.max()), unc_T_exit=float(hot[-1]))
        F.append(f"UNCOOLED CHAMBER, radiation-cooled: hottest wall {hot[i]:.0f} K at x = {x[i] * 1e3:.1f} mm, steady, {wall.name}, emissivity {u.emissivity:g}. UNVALIDATED")
        if lim is not None and hot[i] > lim:
            ok = x[hot <= lim]
            F.append(f"UNCOOLED CHAMBER: above the {'user limit' if lim == u.T_limit else wall.limit[1]} {lim:.0f} K" + (f". The wall is below it from x = {ok[ok > 0].min() * 1e3:.1f} mm on" if (ok > 0).any() else " at every station"))
    else:
        sol = heat_sink(x, r, th, qf, wall, u.burn, u.T_start, u.emissivity or 0.0)
        hot = sol["T_hot"][-1]
        i = int(np.argmax(hot))
        eq = equalised(sol, wall, u.T_start)
        out.update(sol=sol, T_hot=hot, T_outer=sol["T_out"][-1], T_equalised=eq, wall=wall)
        S.update(unc_T_max=float(hot[i]), unc_x_T_max_mm=float(x[i] * 1e3), unc_T_outer_max=float(sol["T_out"][-1].max()), unc_T_equalised_max=float(eq.max()),
                 unc_heat_absorbed=float(np.trapezoid(sol["E"], x)))
        F.append(f"UNCOOLED CHAMBER, heat sink{' with film' if cfg.film is not None else ''}: hottest bore {hot[i]:.0f} K at x = {x[i] * 1e3:.1f} mm after {u.burn:g} s, {wall.name}. Full heat flux from t = 0. UNVALIDATED")
        if lim is not None:
            tl, j = time_to(sol, lim)
            if j is not None:
                S["unc_time_to_limit"] = tl
                F.append(f"UNCOOLED CHAMBER: the bore reaches the {'user limit' if lim == u.T_limit else wall.limit[1]} {lim:.0f} K after {tl:.2f} s at x = {x[j] * 1e3:.1f} mm")
    v = out["verdict"] = verdict(float(hot[i]), u.T_limit, wall)
    _say(res, v, float(hot[i]), None if u.concept == "radiation" else u.burn)
    res.uncooled = out
    return out


def without_jacket(cfg, clear=(), **over):
    """The same engine without its jacket: cooling, structures and transient blocks left out, `uncooled` from the config changed by the given fields.
    clear: fields of the config's block that are left empty (emissivity, T_limit)."""
    from bsep_sim.engine.config import EngineConfig
    d = cfg.model_dump(mode="json")
    u = dict(d.get("uncooled") or dict(concept="heat_sink"))
    u.update({k: None for k in clear})
    o = {k: v for k, v in over.items() if v is not None}
    if "thickness" in o:
        o["thickness"] = dict(chamber=o["thickness"], throat=o["thickness"], exit=o["thickness"])
    if "material" in o:
        u.update(conductivity=None, cp=None, density=None)
    u.update(o)
    if "thickness" not in u:
        raise ValueError("uncooled chamber: give a wall thickness")
    if u["concept"] == "ablative":
        u["material"] = None
    d.update(uncooled=u, cooling=None, structures=None, transient=None, losses=None, coating=None, channel_fault=None, screens=None)
    return EngineConfig.model_validate(d)


def profile(res):
    """Rows along the axis for a table or CSV."""
    o = res.uncooled
    rows = []
    for i, x in enumerate(o["x"]):
        row = dict(x_mm=float(x * 1e3), r_mm=float(o["r"][i] * 1e3), wall_mm=float(o["thickness"][i] * 1e3))
        if "T_hot" in o:
            row.update(T_bore_K=float(o["T_hot"][i]), T_outer_K=float(o["T_outer"][i]))
        if "T_equalised" in o:
            row["T_equalised_K"] = float(o["T_equalised"][i])
        if "char" in o:
            row["char_mm"] = float(o["char"] * 1e3)
        rows.append(row)
    return rows
