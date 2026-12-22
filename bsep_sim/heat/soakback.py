# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Heat soak-back and boil-off of the coolant left in the jacket after cut-off (docs/models/heat-soak-back.md). SI units.

Starts from the wall and coolant temperatures of a transient run (heat/transient.py) at the time the coolant flow has stopped and
marches each station alone: liner nodes, closeout node and the coolant that stands in the channel at a constant pressure p. The
channel is open, so vapour leaves at saturation and nothing refills it.

Coolant state: one number per station, the heat E taken up since the flow stopped. The liquid warms along the saturated-liquid
enthalpy to T_sat(p), then boils: remaining liquid fraction f = 1 - (E - E_sat)/(m0 h_fg).
Wall to liquid: conduction through the laminar sublayer (fully developed laminar Nu as in the transient) plus, on a wall above T_sat,
nucleate boiling by Cooper 1984 up to the peak heat flux of Zuber. Beyond the peak two bounds are computed, because no boiling curve
for a liquid standing in a 1-3 mm channel is held:
  fast   the flux stays at the peak value
  slow   the flux falls to the minimum film-boiling flux of Zuber and Berenson
The wetted area shrinks with the liquid fraction. A dry channel takes no heat. Coolant that is hotter than T_sat(p) when the pressure
has fallen flashes: the march then starts with part of it already vapour.
Liner to closeout: conduction along the rib, k (land) / (channel height) per metre of channel. The transient run leaves this path out
because the coolant carries the heat away while it flows. Here it warms the closeout.

Adiabatic: gas side, outer surface, axial conduction, vapour. UNVALIDATED: no soak-back measurement with known probe depths is held.
"""
from __future__ import annotations

import functools
import math
from dataclasses import dataclass, field

import numpy as np
from scipy.integrate import solve_ivp

from .regen import fin_efficiency
from .transient import nu_laminar_rect

G0 = 9.80665
MW_IPA = 60.096                 # g/mol
PR_RANGE = (0.001, 0.9)         # Cooper 1984
ZUBER_PEAK = math.pi / 24.0     # Zuber 1959, as given in NASA CR-2270 (Lienhard and Dhir 1973)
BERENSON_MIN = 0.09             # Zuber's minimum flux with Berenson's constant, NASA CR-2270
BLEND = 0.05                    # numerical: the slow bound drops from peak to minimum over 5 % of the excess temperature at the peak
FLOW_STOPPED = 0.02             # of the largest flow of the run


def surface_tension_ipa(T):
    """N/m, 2-propanol: 0.04172 (1 - T/508.25)^0.77686 (VDI Heat Atlas, through the data files of the package `chemicals` 1.5.2)."""
    return 0.04172 * max(1.0 - T / 508.25, 0.0) ** 0.77686


@functools.lru_cache(maxsize=32)
def saturation(p):
    """IPA at saturation, p in Pa: dict(T, rho_l, rho_v, h_l, h_v, h_fg, k_l, sigma, h_of_T) with h_of_T the liquid enthalpy along
    saturation from 250 to 505 K as (T, h) arrays."""
    from bsep_sim.props import ipa, ipa_transport
    lo, hi = PR_RANGE[0] * ipa.PC, PR_RANGE[1] * ipa.PC
    if not lo <= p <= hi:
        raise ValueError(f"soak-back: jacket pressure {p / 1e5:.3g} bar abs is outside {lo / 1e5:.2g} to {hi / 1e5:.3g} bar, "
                         "the range of the boiling correlation for IPA")
    T = float(ipa.t_sat(p))
    _, rl, rv = ipa.saturation(T, True)
    liq, vap = ipa.state_Trho(T, rl), ipa.state_Trho(T, rv)
    Tt = np.unique(np.append(np.arange(250.0, 505.1, 5.0), T))
    ht = np.array([ipa.state_Trho(t, ipa.saturation(float(t), True)[1]).h for t in Tt])
    return dict(T=T, rho_l=liq.rho, rho_v=vap.rho, h_l=liq.h, h_v=vap.h, h_fg=vap.h - liq.h, sigma=surface_tension_ipa(T),
                k_l=float(ipa_transport.conductivity_ethanol_cs(T, max(p, 1e5), allow_extrapolation=True)), h_of_T=(Tt, ht), pr=p / ipa.PC)


def h_cooper(q, pr, mw=MW_IPA, rp_um=1.0):
    """Nucleate pool boiling, Cooper 1984: h = 55 pr^(0.12 - 0.2 log10 Rp) (-log10 pr)^-0.55 M^-0.5 q^0.67, W/(m2 K)."""
    return 55.0 * pr ** (0.12 - 0.2 * math.log10(rp_um)) * (-math.log10(pr)) ** -0.55 * mw ** -0.5 * q ** 0.67


def q_peak(s):
    """Peak pool-boiling flux, Zuber: (pi/24) rho_v h_fg [sigma g (rho_l - rho_v)/rho_v^2]^(1/4)."""
    return ZUBER_PEAK * s["rho_v"] ** 0.5 * s["h_fg"] * (s["sigma"] * G0 * (s["rho_l"] - s["rho_v"])) ** 0.25


def q_minimum(s):
    """Minimum film-boiling flux: 0.09 rho_v h_fg [sigma g (rho_l - rho_v)/(rho_l + rho_v)^2]^(1/4)."""
    return BERENSON_MIN * s["rho_v"] * s["h_fg"] * (s["sigma"] * G0 * (s["rho_l"] - s["rho_v"]) / (s["rho_l"] + s["rho_v"]) ** 2) ** 0.25


def boiling_curve(s, bound):
    """(q(dT), dT_peak, q_peak, q_min): boiling flux against wall excess temperature for bound 'fast' or 'slow'."""
    if bound not in ("fast", "slow"):
        raise ValueError("bound must be 'fast' or 'slow'")
    c = h_cooper(1.0, s["pr"])
    qp, qm = q_peak(s), q_minimum(s)
    dTp = qp ** 0.33 / c

    def q(dT):
        if dT <= 0.0:
            return 0.0
        if dT <= dTp:
            return (c * dT) ** (1.0 / 0.33)
        if bound == "fast":
            return qp
        w = min((dT / dTp - 1.0) / BLEND, 1.0)
        return qp * (qm / qp) ** w
    return q, dTp, qp, qm


@dataclass
class SoakBack:
    bound: str
    p: float
    t0: float                       # time in the transient run at which the march starts, s
    t: np.ndarray                   # s after t0
    x: np.ndarray
    T_wg: np.ndarray                # (n_t, n_x)
    T_wc: np.ndarray
    T_closeout: np.ndarray
    T_b: np.ndarray
    liquid: np.ndarray              # (n_t, n_x) remaining liquid fraction
    m0: np.ndarray                  # (n_x,) coolant held at the start, all channels, kg
    E_coolant: np.ndarray           # (n_t,) heat taken up by the coolant, J
    E_metal: np.ndarray             # (n_t,) heat given up by the metal, J
    sat: dict = field(default_factory=dict)

    def summary(self):
        lost = self.m0 @ (1.0 - self.liquid.T)
        dry = self.liquid.min(axis=1) < 0.01
        boil = lost > 1e-3 * self.m0.sum()
        rate = np.diff(lost) / np.diff(self.t)
        first = lambda b: float(self.t[np.argmax(b)]) if b.any() else float("nan")          # noqa: E731
        return dict(T_wc_max_K=float(self.T_wc.max()), T_closeout_max_K=float(self.T_closeout.max()), T_b_max_K=float(self.T_b.max()),
                    boil_start_s=first(boil), dry_start_s=first(dry), boiled_g=float(lost[-1] * 1e3), boiled_fraction=float(lost[-1] / self.m0.sum()),
                    vapour_rate_max_g_s=float(rate.max() * 1e3), T_metal_end_max_K=float(max(self.T_wc[-1].max(), self.T_closeout[-1].max())),
                    energy_residual=float(abs(self.E_coolant[-1] - self.E_metal[-1]) / max(self.E_metal[-1], 1.0)))


def output_times(duration):
    """Fine at first, then coarser: the boil-off starts within a second or two."""
    return np.unique(np.concatenate([np.arange(0.0, min(5.0, duration), 0.05), np.linspace(min(5.0, duration), duration, 120)]))


def march(circuit, T_nodes, T_closeout, T_b, p, duration, bound="slow", t0=0.0):
    """circuit: heat.transient.TransientCircuit (geometry, liner properties). T_nodes (n_x, n_liner + 1), T_closeout and T_b (n_x,): state
    at the time the flow stops. p: jacket pressure, Pa abs, constant."""
    if not duration > 0:
        raise ValueError("soak-back: duration must be above 0")
    s = saturation(float(p))
    qb, *_ = boiling_curve(s, bound)
    Tt, ht = s["h_of_T"]
    t = output_times(duration)
    nl, N = circuit.nl, circuit.N
    out = {k: np.zeros((len(t), N)) for k in ("T_wg", "T_wc", "T_closeout", "T_b", "liquid")}
    m0, Ec, Em = np.zeros(N), np.zeros(len(t)), np.zeros(len(t))
    for j, g in enumerate(circuit.g):
        Tl0 = min(max(float(T_b[j]), Tt[0]), Tt[-1])
        h0 = float(np.interp(Tl0, Tt, ht))
        rho0 = _rho_liquid(Tl0)
        m = rho0 * g["area"] * g["pf"]                    # kg per channel and metre of contour
        e_sat, e_dry = m * (s["h_l"] - h0), m * (s["h_l"] - h0 + s["h_fg"])
        hl = nu_laminar_rect(g["w"], g["h"]) * s["k_l"] / g["dh"]

        def liquid(E):
            Tl = float(np.interp(h0 + E / m, ht, Tt)) if E < e_sat else s["T"]
            return Tl, min(max(1.0 - (E - e_sat) / (e_dry - e_sat), 0.0), 1.0)

        def flux(Tw, Tl):
            """(flux, secant coefficient) from a wall at Tw to liquid at Tl."""
            d = Tw - Tl
            q = hl * d + qb(Tw - s["T"])
            return q, (q / d if abs(d) > 1e-6 else hl)

        def rhs(_, y):
            T, Tc, E = y[:nl + 1], y[nl + 1], y[nl + 2]
            Tl, f = liquid(E)
            k = np.array([circuit.k(0.5 * (T[i] + T[i + 1])) for i in range(nl)])
            Qk = k * g["G"] * (T[:nl] - T[1:])
            _, hw = flux(T[nl], Tl)
            eta = fin_efficiency(max(hw, 1e-6), circuit.k(T[nl]), g["land"], g["h"])
            Qc = f * hw * (T[nl] - Tl) * (g["w"] + 2 * eta * g["h"]) * g["pf"]
            qo, _ = flux(Tc, Tl)
            Qo = f * qo * g["A_out"]
            net = np.zeros(nl + 1)
            net[:-1] -= Qk
            net[1:] += Qk
            Qr = circuit.k(0.5 * (T[nl] + Tc)) * g["land"] * g["pf"] / g["h"] * (T[nl] - Tc)
            net[-1] -= Qc + Qr
            cap = np.array([circuit.rho_w * circuit.cp(v) for v in T]) * g["Vn"]
            return np.concatenate([net / cap, [(Qr - Qo) / (circuit.rho_w * circuit.cp(Tc) * g["V_out"]), Qc + Qo]])

        y0 = np.concatenate([np.asarray(T_nodes[j], float), [float(T_closeout[j]), 0.0]])
        atol = np.append(np.full(nl + 2, 1e-3), 1e-5 * e_dry)
        sol = solve_ivp(rhs, (0.0, float(t[-1])), y0, method="BDF", t_eval=t, rtol=1e-5, atol=atol)
        if not sol.success:
            raise RuntimeError(f"soak-back: the march stopped at x = {circuit.x[j] * 1e3:.1f} mm: {sol.message}")
        Y = sol.y
        lt = [liquid(e) for e in Y[nl + 2]]
        out["T_wg"][:, j], out["T_wc"][:, j], out["T_closeout"][:, j] = Y[0], Y[nl], Y[nl + 1]
        out["T_b"][:, j], out["liquid"][:, j] = [a for a, _ in lt], [b for _, b in lt]
        scale = g["n"] * g["L"]
        m0[j] = m * scale
        Ec += Y[nl + 2] * scale
        Em += scale * circuit.rho_w * (sum(V * _cp_integral(circuit.cp, Y[i], y0[i]) for i, V in enumerate(g["Vn"]))
                                       + g["V_out"] * _cp_integral(circuit.cp, Y[nl + 1], y0[nl + 1]))
    return SoakBack(bound, float(p), float(t0), t, np.asarray(circuit.x), **out, m0=m0, E_coolant=Ec, E_metal=Em, sat=s)


def _rho_liquid(T):
    from bsep_sim.props import ipa
    return ipa.saturation(float(T), True)[1] * ipa.M


def _cp_integral(cp, T, Tref):
    """J/kg given up between Tref and each T, on a 1 K grid."""
    lo, hi = min(float(np.min(T)), Tref) - 1.0, max(float(np.max(T)), Tref) + 1.0
    g = np.arange(lo, hi + 1.0, 1.0)
    c = np.array([cp(v) for v in g])
    H = np.concatenate([[0.0], np.cumsum(0.5 * (c[1:] + c[:-1]) * np.diff(g))])
    return np.interp(Tref, g, H) - np.interp(T, g, H)


def from_transient(run, p, duration):
    """Both bounds from an analysis.TransientRun made with keep_nodes=True. Returns {'fast': SoakBack, 'slow': SoakBack}."""
    r, m = run.result, np.asarray(run.inputs["mdot"])
    if r.T_nodes is None:
        raise ValueError("soak-back: the transient run needs keep_nodes=True")
    pc = np.asarray(run.inputs["pc_n"])
    fired = np.nonzero(pc > 0.5)[0]
    off = np.nonzero((np.arange(len(m)) > fired[-1]) & (m <= FLOW_STOPPED * m.max()) & (pc <= 0.1))[0]
    if not len(off):
        raise ValueError("soak-back: the coolant flow and the chamber pressure do not stop within the transient run (raise transient.t_after)")
    i = int(off[0])
    return {b: march(run.circuit, r.T_nodes[i], r.T_closeout[i], r.T_b[i], p, duration, b, t0=float(r.t[i])) for b in ("fast", "slow")}
