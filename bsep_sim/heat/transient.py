# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Transient conjugate regen model: start-up, firing and shutdown of one coolant circuit. SI units.

Same physics as heat/regen.py (Bartz-type gas side supplied by the caller, 1-D liner conduction, straight-fin rib,
Colebrook friction), made time-dependent:

  liner      n_l cylindrical finite volumes per station (nodes on the hot face, interior and the cold face), sector of
             one channel; conductance 2 pi k(T) / (n ln(r_b/r_a)) per unit axial length; capacity rho c_p(T) V.
             The cold-face node also carries half the rib metal (assumption: the rib's lower half follows T_wc).
  closeout   one lumped node per station: closeout shell (thickness t_c) + the other half of the rib; exchanges heat
             with the coolant only, h_c (w + h) path_factor (closeout underside + upper half of the rib sides,
             assumption); outer surface adiabatic. In steady firing it carries no heat and sits at T_b; in a
             transient it lags, which is what the mismatch strain sees.
  coolant    upwind finite volumes along the channel path with their liquid hold-up; energy in temperature form with
             tabulated enthalpy; pressure quasi-steady from the outlet pressure p_out(t) upstream by friction
             (64/Re below 2300, Colebrook above 4000, linear blend between; no acceleration term).
             Heat transfer: the caller's turbulent correlation for Re >= RE_TURB (10^4); below 2300 the fully
             developed laminar Nu for constant wall temperature in rectangular ducts (Shah & London 1978, as
             tabulated in Incropera & DeWitt Table 8.1; not re-read from a held copy), interpolated in aspect ratio;
             between, the intermittency interpolation Nu = (1 - g) Nu_lam + g Nu_turb(RE_TURB),
             g = (Re - 2300)/(RE_TURB - 2300) (Gnielinski 2013, Int. J. Heat Mass Transfer 63:134, as recalled; not
             re-read from a held copy), which keeps h_c continuous. Natural convection is not modelled.
  boiling    not modelled. Two flags: WALL SUPERHEAT where T_wc > T_sat(p) with subcooled bulk (onset of subcooled
             nucleate boiling; the single-phase h_c then under-states the heat transfer, conservative for the wall,
             up to the critical heat flux, which is not checked); BULK BOILING where T_b reaches T_sat(p): the table
             continues as a fictitious liquid there (smooth, not physical), so results from then on are not valid.
  gas side   q(x, T_wg, t) from the caller (0 before ignition / after cut-off).

Properties: IN718 c_p and density from Agazhanov et al. 2019 (bsep_sim.materials.liner.in718_cp), conductivity from
the circuit's liner condition. Integrated with scipy solve_ivp (BDF) and a block-sparse Jacobian pattern.
STATUS: verified (steady limit against regen.march, energy closure, slab step response); validation against
measured transients: see docs/models/transient-regen.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
from scipy.sparse import lil_matrix

from bsep_sim.fastinterp import interp as _interp

from . import curvature
from .regen import colebrook, fin_efficiency

STILL = 0.02                      # part of the largest flow below which the coolant counts as standing still
RE_TURB = 1.0e4
# Shah & London 1978 / Incropera Table 8.1: Nu_T (constant wall temperature) vs b/a (long side over short side)
_NU_T_AR = (1.0, 1.43, 2.0, 3.0, 4.0, 8.0, 1e6)
_NU_T = (2.98, 3.08, 3.39, 3.96, 4.44, 5.60, 7.54)


def nu_laminar_rect(w, h):
    ar = max(w, h) / min(w, h)
    return float(np.interp(math.log(ar), np.log(_NU_T_AR), _NU_T))


def _friction(re, rr):
    """Darcy f: 64/Re below 2300, Colebrook above 4000, linear blend between (continuous for the integrator)."""
    if re < 2300.0:
        return 64.0 / re
    if re >= 4000.0:
        return colebrook(re, rr)
    w = (re - 2300.0) / 1700.0
    return (1.0 - w) * 64.0 / re + w * colebrook(re, rr)


_HEAT_T = np.arange(200.0, 1801.0, 2.0)


def wall_heat_table(cp_wall):
    """(T, integral of cp dT) [J/kg] of a wall material on a 2 K grid."""
    c = np.array([cp_wall(float(t)) for t in _HEAT_T])
    return _HEAT_T, np.concatenate([[0.0], np.cumsum(0.5 * (c[1:] + c[:-1]) * np.diff(_HEAT_T))])


def highest_coolant_T(T_metal, m_metal, table, T_b, props_T, rho_cp, V_c):
    """Upper bound of the coolant temperature of one stagnant station, K: the metal nodes hotter than the coolant and the coolant come to one temperature, colder nodes
    take nothing. T_metal, m_metal: metal nodes [K, kg/m] of one channel. table: wall_heat_table.
    props_T, rho_cp: coolant rho cp [J/(m3 K)] on its temperature grid. V_c: coolant volume [m3/m]."""
    Tt, u = table
    hot = np.asarray(T_metal) > T_b
    if not hot.any():
        return float(T_b)
    T, m = np.asarray(T_metal)[hot], np.asarray(m_metal)[hot]
    uT = np.interp(T, Tt, u)
    grid = np.linspace(T_b, float(T.max()), 60)
    given = np.array([float(np.sum(m * np.maximum(uT - np.interp(g, Tt, u), 0.0))) for g in grid])
    c = np.interp(grid, props_T, rho_cp)
    taken = V_c * np.concatenate([[0.0], np.cumsum(0.5 * (c[1:] + c[:-1]) * np.diff(grid))])
    d = given - taken                                       # falls from positive to negative
    i = int(np.argmax(d <= 0.0))
    return float(grid[i - 1] + (grid[i] - grid[i - 1]) * d[i - 1] / (d[i - 1] - d[i]))


def output_times(t_eval, end):
    """Output times of a run that ends at `end`. np.arange can round the last one past the end. The end itself is added when no output falls on it."""
    t = np.minimum(t_eval, end)
    return t if t[-1] >= end - 1e-9 else np.append(t, end)


def next_outputs(last, dt, start, end):
    """Output times in [start, end) that carry on the spacing dt from the output at `last`. The first one can round to just before the start."""
    t = last + dt * np.arange(1, 2 + int((end - last) / dt))
    return np.maximum(t[t < end - 1e-9], start)


def bounds_along_flow(T_b, T_in, bound):
    """Upper bound of the coolant temperature per station with coolant still moving from station 0 on. Coolant enters station j no hotter than the bound of the
    station before, and gains there at most what bound(j, that temperature) gives, so the heat of all stations passed is added up."""
    out, up = np.empty(len(T_b)), T_in
    for j, T in enumerate(T_b):
        out[j] = up = bound(j, max(float(T), up))
    return out


class IPATable:
    """Liquid IPA properties tabulated from regen.IPACoolant on a (p, T) grid, bilinear interpolation. Above the
    last liquid node of each isobar the table is continued as a fictitious liquid (h extended with the last liquid
    c_p, other properties held) so that the equations stay smooth; such states (T >= T_sat(p) - 0.5 K) are reported
    as boiling and are not physical."""

    def __init__(self, coolant, T=np.r_[278.15, np.arange(280.0, 601.0, 5.0)],          # the first one is props/ipa.py T_COLD, the end of the held data
                 p=np.array([1, 2, 3, 5, 7, 10, 15, 20, 30, 40, 50, 60, 70, 80, 90]) * 1e5):
        from bsep_sim.props import ipa
        self.T, self.p = np.asarray(T, float), np.asarray(p, float)
        self.clamped = 0
        self.tsat = np.array([brentq(lambda t: ipa.psat_ancillary(t) - pp, 250.0, ipa.TC - 1e-3) if pp < ipa.PC
                              else np.inf for pp in self.p])
        held = np.isfinite(self.tsat)                                     # the boiling line ends at the critical point, which lies between two isobars
        self._line = np.append(self.p[held], ipa.PC), np.append(self.tsat[held], ipa.TC)
        self.tab = {k: np.full((len(self.p), len(self.T)), np.nan) for k in ("rho", "h", "cp", "mu", "k")}
        for i, pp in enumerate(self.p):
            for j, tt in enumerate(self.T):
                if tt < self.tsat[i] - 0.5:
                    s = coolant.state_Tp(float(tt), float(pp))
                    for k in self.tab:
                        self.tab[k][i, j] = getattr(s, k)
            jl = np.nonzero(~np.isnan(self.tab["h"][i]))[0][-1]   # continue above saturation (see docstring)
            for k in self.tab:
                self.tab[k][i, jl + 1:] = self.tab[k][i, jl]
            self.tab["h"][i, jl + 1:] = self.tab["h"][i, jl] + self.tab["cp"][i, jl] * (self.T[jl + 1:] - self.T[jl])

    def tsat_at(self, p):
        """Saturation temperature [K] at p [Pa], infinite from the critical pressure on (props/ipa.py TC, PC)."""
        ps, ts = self._line
        return math.inf if p >= ps[-1] else float(_interp(p, ps, ts))

    def __call__(self, T, p):
        boil = T >= self.tsat_at(p) - 0.5
        if not (self.p[0] <= p <= self.p[-1] and self.T[0] <= T <= self.T[-1]):
            # integrator trial states can leave the table; clamp, and count it so run() can flag recorded states
            self.clamped += 1
            p = min(max(p, self.p[0]), self.p[-1])
            T = min(max(T, self.T[0]), self.T[-1])
        i = min(np.searchsorted(self.p, p) - 1, len(self.p) - 2)
        i = max(i, 0)
        j = min(max(np.searchsorted(self.T, T) - 1, 0), len(self.T) - 2)
        a = (p - self.p[i]) / (self.p[i + 1] - self.p[i])
        b = (T - self.T[j]) / (self.T[j + 1] - self.T[j])
        out = {}
        for k, A in self.tab.items():
            out[k] = ((1 - a) * (1 - b) * A[i, j] + a * (1 - b) * A[i + 1, j] + (1 - a) * b * A[i, j + 1]
                      + a * b * A[i + 1, j + 1])
        out["T"], out["boil"] = T, boil
        return out


@dataclass
class Inputs:
    mdot: Callable          # t -> circuit coolant mass flow [kg/s]
    p_out: Callable         # t -> coolant outlet pressure [Pa]
    T_in: Callable          # t -> coolant inlet temperature [K]
    gas_q: Callable         # (x, T_wg, t) -> hot-wall heat flux [W/m2]


@dataclass
class TransientResult:
    t: np.ndarray
    x: np.ndarray
    T_wg: np.ndarray        # (n_t, n_x)
    T_wc: np.ndarray
    T_closeout: np.ndarray
    T_b: np.ndarray
    p: np.ndarray
    q: np.ndarray
    h_c: np.ndarray
    Q_coolant: np.ndarray   # (n_t,) heat into the coolant, W
    Q_gas: np.ndarray       # (n_t,) heat from the gas, W
    boiling: np.ndarray     # (n_t, n_x) bool: bulk coolant at saturation
    regime: np.ndarray      # (n_t, n_x) 0 laminar, 1 transition, 2 turbulent
    flags: list = field(default_factory=list)
    wall_superheat: np.ndarray | None = None   # (n_t, n_x) bool: T_wc above T_sat(p)
    T_nodes: np.ndarray | None = None          # (n_t, n_x, n_liner + 1) liner node temperatures, hot face first (run(keep_nodes=True))
    settled: bool = False                      # the coolant left after cut-off cannot get hotter than it has been (TransientCircuit.outlook)
    stopped: str | None = None                 # message of the integrator when it gave up before the end


def stations(contour, channels, x0, x1, n):
    """n stations from x0 to x1, closer together where the gas or the channel area changes, with one at the throat when it lies inside. Every interval holds the same share of
    1 + r_min (|d ln A_gas/dx| + |d ln A_channel/dx|), r_min the smallest radius."""
    x = np.linspace(x0, x1, 2001)
    r = np.array([float(contour.radius(v)) for v in x])
    a = np.array([channels.section(v, q)[5] * channels.n * channels.branches(v) for v, q in zip(x, r)])
    m = 1.0 + r.min() * (np.abs(np.gradient(2.0 * np.log(r), x)) + np.minimum(np.abs(np.gradient(np.log(a), x)), 2.0 / r.min()))          # a step in the channels counts for a slope
    s = np.concatenate([[0.0], np.cumsum(0.5 * (m[1:] + m[:-1]) * np.diff(x))])
    if x0 < 0.0 < x1:                                            # both sides of the throat get whole intervals
        c = float(np.interp(0.0, x, s))
        k = min(max(int(round((n - 1) * c / s[-1])), 1), n - 2)
        levels = np.concatenate([np.linspace(0.0, c, k + 1), np.linspace(c, s[-1], n - k)[1:]])
    else:
        levels = np.linspace(0.0, s[-1], n)
    out = np.interp(levels, s, x)
    out[0], out[-1] = x0, x1
    return out


class TransientCircuit:
    def __init__(self, contour, channels, props, coolant_h, k_wall, cp_wall, rho_wall, *, t_closeout,
                 direction="counter", n_stations=60, n_liner=6, x_range=None, re_turb=RE_TURB):
        self.con, self.ch, self.props, self.coolant_h = contour, channels, props, coolant_h
        self.k, self.cp, self.rho_w, self.re_turb = k_wall, cp_wall, rho_wall, re_turb
        x0, x1 = x_range if x_range else (contour.x_injector, contour.x_exit)
        xs = stations(contour, channels, x0, x1, n_stations)
        if direction not in ("counter", "co"):
            raise ValueError("direction must be 'counter' or 'co'")
        self.x = xs[::-1] if direction == "counter" else xs
        self.N, self.nl, self.t_closeout = n_stations, n_liner, t_closeout
        rs = np.array([float(contour.radius(xi)) for xi in self.x])
        seg = np.hypot(np.diff(self.x), np.diff(rs))                # contour arc length between stations
        self.seg = seg
        L = np.zeros(n_stations)                                    # cell length: half segments either side
        L[:-1] += seg / 2
        L[1:] += seg / 2
        self.after = np.append(seg / 2, 0.0) / L                    # part of the cell that lies past the station
        if channels.n_wall != channels.n:
            raise ValueError("interleaved legs (n_circ != n) are not supported by the transient model")
        self.n = channels.n
        g = []
        for xi, r, Li in zip(self.x, rs, L):
            w, h, t, _, land, area, dh = channels.section(xi, r)
            n = channels.n * channels.branches(xi)
            pf = channels.path_factor(xi)
            rr = r + t * np.linspace(0.0, 1.0, n_liner + 1)
            G = 2 * math.pi / (n * np.log(rr[1:] / rr[:-1]))         # per (W/m K): multiply by k
            Vn = np.zeros(n_liner + 1)
            Vc = math.pi * (rr[1:] ** 2 - rr[:-1] ** 2) / n
            Vn[:-1] += Vc / 2
            Vn[1:] += Vc / 2
            r1 = r + t
            V_rib = math.pi * ((r1 + h) ** 2 - r1 ** 2) / n - w * h * pf
            Vn[-1] += V_rib / 2
            V_out = math.pi * ((r1 + h + t_closeout) ** 2 - (r1 + h) ** 2) / n + V_rib / 2
            g.append(dict(n=n, r=r, w=w, h=h, t=t, land=land, area=area, dh=dh, pf=pf, G=G, Vn=Vn, V_out=V_out,
                          pg=2 * math.pi * r / n, k_n=channels.curvature(xi) if channels.curvature else None, L=Li, A_out=(w + h) * pf))
        self.g = g
        self.nw = n_liner + 2                                        # wall unknowns per station
        self.ny = self.N * self.nw + self.N                          # + coolant temperature per station

    def _idx_cool(self, j):
        return self.N * self.nw + j

    def _hc(self, j, Tb, Twc, p, m):
        gj = self.g[j]
        s = self.props(Tb, p)
        mu, k, cp = s["mu"], s["k"], s["cp"]
        G = m / (gj["n"] * gj["area"])
        re = abs(G) * gj["dh"] / mu
        pr = cp * mu / k
        nu_l = nu_laminar_rect(gj["w"], gj["h"])
        if re < 2300.0:
            return nu_l * k / gj["dh"], 0, s
        # wall-referenced properties (used only by property-ratio correlations) clamped to the table top
        Tw_ = min(Twc, float(self.props.T[-1])) if hasattr(self.props, "T") else Twc
        wall = _S(self.props(Tw_, p))
        re_c = max(re, self.re_turb)
        h_turb = self.coolant_h(dict(bulk=_S(s), wall=wall, Re=re_c, Pr=pr, Dh=gj["dh"], l_from_inlet=1.0, x=0.0,
                                     p=p))
        if re >= self.re_turb:
            return h_turb, 2, s
        w = (re - 2300.0) / (self.re_turb - 2300.0)               # intermittency interpolation (continuous)
        return (1.0 - w) * nu_l * k / gj["dh"] + w * h_turb, 1, s

    def _boil(self, T, p):
        return T >= self.props.tsat_at(p) - 0.5 if hasattr(self.props, "tsat_at") else False

    def _boiled(self, Tb, t):
        m = max(self.inp.mdot(t), 0.0)
        Ts = self._station_T(Tb, self.inp.T_in(t), m)
        return np.array([bool(self._boil(T, q)) for T, q in zip(Ts, self._pressures(Ts, t, m))])

    def _station_T(self, Tb, Tin, m):
        """Coolant temperature at the stations. An unknown of `Tb` is what leaves its cell, half a cell past the station, so with flow the station lies between that and what
        enters, by the lengths of the two halves: at the inlet station it is the inlet itself, at the outlet station the last cell. Without flow a cell has one temperature: the weight falls to zero below STILL of the largest flow."""
        w = min(m / (STILL * self.m_ref), 1.0)
        w = w * w * (3.0 - 2.0 * w)
        up = np.concatenate([[Tin], Tb[:-1]])
        return Tb + w * self.after * (up - Tb)

    def _pressures(self, Tb, t, m):
        """Pressure at the stations from the outlet back, with the mean gradient of the two ends of each segment."""
        def gradient(j, pj):
            gj = self.g[j]
            s = self.props(Tb[j], pj)
            G = m / (gj["n"] * gj["area"])
            re = max(abs(G) * gj["dh"] / s["mu"], 1.0)
            f = _friction(re, self.ch.rel_roughness(gj["dh"]))
            if gj["k_n"] is not None and re >= self.re_turb:
                f *= curvature.friction_factor_ratio(re, gj["dh"], gj["k_n"])
            return f * gj["pf"] / gj["dh"] * G * abs(G) / (2.0 * s["rho"])
        p = np.empty(self.N)
        p[-1] = self.inp.p_out(t)
        g = gradient(self.N - 1, p[-1])
        for j in range(self.N - 2, -1, -1):
            up = gradient(j, p[j + 1] + g * self.seg[j])              # the density hardly depends on pressure: one step is enough
            p[j] = p[j + 1] + 0.5 * (g + up) * self.seg[j]
            g = up
        return p

    def _rhs(self, t, y, record=None):
        N, nw = self.N, self.nw
        m = max(self.inp.mdot(t), 0.0)
        Tw = y[:N * nw].reshape(N, nw)
        Tb = y[N * nw:]
        Tin = self.inp.T_in(t)
        Ts = self._station_T(Tb, Tin, m)
        p = self._pressures(Ts, t, m)
        dy = np.zeros_like(y)
        for j in range(N):
            gj = self.g[j]
            T = Tw[j]
            nl = self.nl
            Twg, Twc, Tc = T[0], T[nl], T[nl + 1]
            hc, reg, s = self._hc(j, Ts[j], Twc, p[j], m)
            q = self.inp.gas_q(self.x[j], Twg, t)
            k = np.array([self.k(0.5 * (T[i] + T[i + 1])) for i in range(nl)])
            Qcond = k * gj["G"] * (T[:nl] - T[1:nl + 1])           # W/m between liner nodes
            eta = fin_efficiency(hc, self.k(Twc), gj["land"], gj["h"])
            psi = 1.0
            if gj["k_n"] is not None and reg == 2:
                psi = curvature.face_factor(m / (gj["n"] * gj["area"]) * gj["dh"] / s["mu"], gj["dh"], gj["k_n"])
            Qc = hc * (Twc - Ts[j]) * (psi * gj["w"] + 2 * eta * gj["h"]) * gj["pf"]
            Qo = hc * (Tc - Ts[j]) * gj["A_out"]
            net = np.zeros(nl + 1)
            net[0] += q * gj["pg"]
            net[:-1] -= Qcond
            net[1:] += Qcond
            net[-1] -= Qc
            cap = np.array([self.rho_w * self.cp(T[i]) for i in range(nl + 1)]) * gj["Vn"]
            dy[j * nw:j * nw + nl + 1] = net / cap
            dy[j * nw + nl + 1] = -Qo / (self.rho_w * self.cp(Tc) * gj["V_out"])
            # coolant cell j: hold-up, upwind inflow from j-1 (or the inlet), heat from liner fin path + closeout
            T_up = Tb[j - 1] if j > 0 else Tin
            out = self.props(Tb[j], p[j])                               # the state that leaves the cell
            h_up = self.props(T_up, p[j])["h"]
            hold = s["rho"] * gj["n"] * gj["area"] * gj["L"] * gj["pf"]
            Qin = gj["n"] * gj["L"] * (Qc + Qo)                        # per cell: n channels x contour length
            dy[self._idx_cool(j)] = (m * (h_up - out["h"]) + Qin) / (hold * s["cp"])
            if record is not None:
                record.append((j, Twg, Twc, Tc, Ts[j], p[j], q, hc, reg,
                               s["boil"], self._boil(Twc, p[j]), Qin, q * gj["pg"] * gj["L"] * gj["n"]))
        return dy

    def _sparsity(self):
        N, nw = self.N, self.nw
        S = lil_matrix((self.ny, self.ny), dtype=int)
        for j in range(N):
            blk = list(range(j * nw, (j + 1) * nw)) + [self._idx_cool(j)]
            for a in blk:
                for b in blk:
                    S[a, b] = 1
            for jj in range(N):                                     # pressure couples all coolant temperatures
                S[self._idx_cool(j), self._idx_cool(jj)] = 1
                for a in range(j * nw, (j + 1) * nw):
                    S[a, self._idx_cool(jj)] = 1
        return S.tocsr()

    def outlook(self, t, y):
        """Where the coolant left in the jacket can still go, per station at time t: dict(T_b, rate [K/s], T_sat, T_most [K]). T_b is at the station, as in the
        result. T_most is the energy bound highest_coolant_T from what leaves the cell, with the heat of the stations upstream added while coolant flows (bounds_along_flow). Needs self.inp, and holds once the gas heat is off."""
        N, nw, nl = self.N, self.nw, self.nl
        m = max(self.inp.mdot(t), 0.0)
        Tw, Tb = y[:N * nw].reshape(N, nw), y[N * nw:]
        Ts = self._station_T(Tb, self.inp.T_in(t), m)
        p = self._pressures(Ts, t, m)
        rate = self._rhs(t, y)[N * nw:]
        if getattr(self, "_heat", None) is None:
            self._heat = wall_heat_table(self.cp)
        grid = np.asarray(self.props.T)

        def bound(j, T):
            gj = self.g[j]
            s = [self.props(float(x), p[j]) for x in grid[::4]]
            return highest_coolant_T(Tw[j], self.rho_w * np.append(gj["Vn"], gj["V_out"]), self._heat, T, grid[::4], [q["rho"] * q["cp"] for q in s], gj["area"] * gj["pf"])
        most = bounds_along_flow(Tb, self.inp.T_in(t), bound) if m > 0.0 else np.array([bound(j, float(T)) for j, T in enumerate(Tb)])
        return dict(T_b=Ts, rate=rate, T_sat=np.array([self.props.tsat_at(q) for q in p]), T_most=most, flow=m)

    def is_settled(self, look, T_high, boiled):
        """Every station has boiled (`boiled`, per station), or cannot boil. When none has boiled, none can pass the highest coolant temperature seen, T_high, by more
        than 0.5 K either. Without flow the stations do not act on each other, so those that have not boiled stay valid beside one that has."""
        up = (look["rate"] > 0.0) | (look["flow"] > 0.0)
        safe = look["T_most"] < look["T_sat"] - 0.5
        if not boiled.any():
            safe &= look["T_most"] <= T_high + 0.5
        return bool(np.all(~up | safe | boiled))

    def initial(self, T0):
        y = np.full(self.ny, float(T0))
        return y

    def run(self, inputs: Inputs, t_span, y0, t_eval, max_step=0.05, rtol=1e-5, atol=1e-3, keep_nodes=False, t_cut=None, t_max=None, soak_step=0.2, t_quiet=None, until_settled=True):
        """t_cut: cut-off time. The result then says whether the coolant left in the jacket is settled at the end. t_max: go on after t_span in pieces of 1 s, with
        steps up to soak_step, until every station is settled or has boiled, or t_max is reached. The part inside t_span does not change.
        t_quiet: the inputs have their last values from this time on, and nothing is settled before it. until_settled=False: go on to t_max in any case."""
        self.inp, self.end, stopped = inputs, None, None
        self.m_ref = max(float(inputs.mdot(v)) for v in np.linspace(*t_span, 400)) or 1.0
        N, nl = self.N, self.nl
        first = output_times(t_eval, t_span[1])
        ends = len(first) > len(t_eval)                                   # one more output at the end, to go on from: it is not kept
        sol = solve_ivp(self._rhs, t_span, y0, method="BDF", t_eval=first, jac_sparsity=self._sparsity(),
                        max_step=max_step, rtol=rtol, atol=atol)
        flags = [] if sol.success else [f"transient: integrator stopped ({sol.message})"]
        settled, t, Y = False, sol.t, sol.y
        if not sol.success:
            stopped = str(sol.message)
        if sol.success:
            tn, y = float(t[-1]), Y[:, -1]
            t, Y = (t[:-1], Y[:, :-1]) if ends else (t, Y)
        if t_cut is not None and sol.success:
            new, dt, high, boiled = np.nonzero(t > t_cut)[0], float(t_eval[1] - t_eval[0]), 0.0, np.zeros(N, bool)
            while True:
                for i in new:
                    boiled |= self._boiled(Y[N * self.nw:, i], t[i])
                self.end = look = self.outlook(tn, y)
                high = max([high, float(look["T_b"].max())] + [float(self._station_T(Y[N * self.nw:, i], self.inp.T_in(t[i]), max(self.inp.mdot(t[i]), 0.0)).max()) for i in new if t[i] > t_cut + dt])          # from the first output after cut-off on
                settled = (t_quiet is None or tn >= t_quiet - 1e-9) and self.is_settled(look, high, boiled)
                if (settled and until_settled) or t_max is None or tn >= t_max - 1e-9:
                    break
                te = min(tn + 1.0, t_max)
                out = next_outputs(t[-1], dt, tn, te)
                more = solve_ivp(self._rhs, (tn, te), y, method="BDF", t_eval=np.append(out, te), jac_sparsity=self._sparsity(), max_step=soak_step, rtol=rtol, atol=atol)
                if not more.success:
                    flags.append(f"transient: integrator stopped ({more.message})")
                    settled, stopped = False, str(more.message)
                    break
                new = np.arange(len(t), len(t) + len(out))
                t, Y, tn, y = np.append(t, more.t[:-1]), np.hstack([Y, more.y[:, :-1]]), te, more.y[:, -1]
        sol.t, sol.y = t, Y
        keys = ("T_wg", "T_wc", "T_closeout", "T_b", "p", "q", "h_c", "regime", "boiling", "superheat")
        arr = {k: np.zeros((len(sol.t), N)) for k in keys}
        Qc, Qg = np.zeros(len(sol.t)), np.zeros(len(sol.t))
        n_clamp = getattr(self.props, "clamped", 0)
        for it, (tt, yy) in enumerate(zip(sol.t, sol.y.T)):
            rec = []
            self._rhs(tt, yy, rec)
            for (j, Twg, Twc, Tc, Tb, p, q, hc, reg, boil, sup, Qin, Qgas) in rec:
                for k, v in zip(keys, (Twg, Twc, Tc, Tb, p, q, hc, reg, boil, sup)):
                    arr[k][it, j] = v
                Qc[it] += Qin
                Qg[it] += Qgas
        if getattr(self.props, "clamped", 0) > n_clamp:
            flags.append("PROPERTIES: recorded coolant or wall states outside the IPA table were clamped to its edge")
        if arr["superheat"].any():
            on = arr["superheat"].any(axis=1)
            flags.append(f"WALL SUPERHEAT: T_wc above T_sat(p) during {on.sum()} of {len(on)} output times, first at "
                         f"t = {sol.t[np.argmax(on)]:.3f} s (subcooled nucleate boiling onset, single-phase h_c "
                         "conservative, CHF not checked)")
        if arr["boiling"].any():
            i0 = int(np.argmax(arr["boiling"].any(axis=1)))
            flags.append(f"BULK BOILING: coolant at saturation from t = {sol.t[i0]:.3f} s (results after that are not "
                         "valid: boiling is not modelled)")
        res = TransientResult(sol.t, self.x, arr["T_wg"], arr["T_wc"], arr["T_closeout"], arr["T_b"], arr["p"],
                              arr["q"], arr["h_c"], Qc, Qg, arr["boiling"].astype(bool), arr["regime"].astype(int),
                              flags, arr["superheat"].astype(bool))
        res.settled, res.stopped = settled, stopped
        if keep_nodes:
            res.T_nodes = sol.y[:N * self.nw].T.reshape(len(sol.t), N, self.nw)[:, :, :nl + 1].copy()
        return res


class _S:
    def __init__(self, d):
        for k, v in d.items():
            setattr(self, k, v)
