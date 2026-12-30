# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chill-down of a cryogenic line (docs/models/sequence.md).

Flow-limited model of Steward, Smith and Brennan (NASA CR-91256, 1967): a cold front moves along the line. Behind it lie cold wall and liquid,
ahead of it warm wall and warm gas. The front moves only as fast as the boiled-off gas can leave through the rest of the line and the vent.
Heat transfer from wall to liquid takes no time in this model, so the time is a lower bound. Valves and other lumps of metal hold the front
until they are cold.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from bsep_sim.props.lazy import CP
from scipy.integrate import quad
from scipy.optimize import brentq

R_U = 8.314462618
K_GAS = 1.4                                   # diatomic gas
NAME = {"LOX": "Oxygen", "N2": "Nitrogen"}


def _cp_304(T):
    """SS-304, J/(kg K), 10 to 1070 K: NASA CR-184774 (Varghese 1989), Figure 20 and function SSCP, pages 68 and 90."""
    return -2.064e-12 * T ** 5 + 5.319e-9 * T ** 4 - 4.2e-6 * T ** 3 + 3.962e-4 * T ** 2 + 0.9225 * T + 220.2225


def _cp_6061(T):
    """Aluminium 6061-T6, J/(kg K), below 350 K: NASA CR-162508 (1979), equation 10, page 17."""
    return 5.5 * T - 0.008 * T ** 2


METAL = {"SS304": _cp_304, "AL6061": _cp_6061}


def metal_heat(material, T0, T1):
    """Heat given up by 1 kg cooling from T0 to T1, J/kg."""
    return quad(METAL[material], T1, T0, limit=100)[0]


@dataclass(frozen=True)
class Liquid:
    """Cryogen at the line pressure p, entering at T_in, and its gas at the start temperature T0 of the metal."""
    name: str
    p: float
    T_in: float
    T0: float

    def __post_init__(self):
        n = NAME[self.name]
        pc = CP.PropsSI("Pcrit", n)
        if self.p > 0.95 * pc:
            raise ValueError(f"chill pressure {self.p / 1e5:.0f} bar is too near the {pc / 1e5:.0f} bar critical pressure: chill the line at a lower pressure")
        sat = CP.PropsSI("T", "P", self.p, "Q", 0, n)
        if self.T_in > sat + 1e-6:
            raise ValueError(f"the {self.name} enters at {self.T_in:.1f} K, above its {sat:.1f} K boiling point at {self.p / 1e5:.1f} bar")
        h = {k: CP.PropsSI("Hmass", "P", self.p, "Q", q, n) for k, q in (("liq", 0), ("vap", 1))}
        rho = CP.PropsSI("Dmass", "P", self.p, "Q", 0, n)
        cold = self.T_in < sat - 0.01
        hin = CP.PropsSI("Hmass", "P", self.p, "T", self.T_in, n) if cold else h["liq"]
        set_ = lambda k, v: object.__setattr__(self, k, v)                    # noqa: E731
        set_("T_sat", sat)
        set_("rho", CP.PropsSI("Dmass", "P", self.p, "T", self.T_in, n) if cold else rho)
        set_("sub", h["liq"] - hin)                                           # subcooling, J/kg
        set_("warm", CP.PropsSI("Hmass", "P", self.p, "T", self.T0, n) - h["liq"])   # liquid at saturation to gas at T0
        set_("latent", h["vap"] - h["liq"])
        set_("R", R_U / CP.PropsSI("M", n))
        set_("rho_gas", CP.PropsSI("Dmass", "P", self.p, "T", self.T0, n))


# --- gas flow ahead of the front ------------------------------------------------------------------------------------------------

def _bisect(f, lo, hi, n=46):
    """Root of an increasing f."""
    for _ in range(n):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _w(M):
    """mdot sqrt(R T / k) / (A p0) at the Mach number M."""
    return M * (1.0 + 0.5 * (K_GAS - 1.0) * M * M) ** (-(K_GAS + 1.0) / (2.0 * (K_GAS - 1.0)))


def _fanno(M):
    """f L* / D left to the choked end."""
    k, M2 = K_GAS, M * M
    return (1.0 - M2) / (k * M2) + (k + 1.0) / (2.0 * k) * math.log((k + 1.0) * M2 / (2.0 + (k - 1.0) * M2))


def _p0_out(mdot, p, path, R, T):
    """Total pressure after the path [(area, loss coefficient f L / D or K)], entered at the static pressure p. None when it chokes inside.
    Every loss is adiabatic pipe flow (Fanno) in its own area. Between areas the total pressure is kept."""
    k, p0 = K_GAS, None
    for A, loss in path:
        if p0 is None:
            m = mdot * math.sqrt(R * T / k) / (A * p)
            M2 = (-1.0 + math.sqrt(1.0 + 2.0 * (k - 1.0) * m * m)) / (k - 1.0)      # M sqrt(1 + (k-1)/2 M^2) = m
            if M2 >= 1.0:
                return None
            M, p0 = math.sqrt(M2), p * (1.0 + 0.5 * (k - 1.0) * M2) ** (k / (k - 1.0))
        else:
            w = mdot * math.sqrt(R * T / k) / (A * p0)
            if w >= _w(1.0):
                return None
            M = _bisect(lambda x: _w(x) - w, 0.0, 1.0)
        if loss > 0:
            left = _fanno(M) - loss
            if left <= 0:
                return None
            M2 = _bisect(lambda x: left - _fanno(x), M, 1.0)
            p0 *= _w(M) / _w(M2)
    return p0


def gas_flow(p, path, cda, p_out, R, T):
    """Mass flow of gas from the front, static pressure p, through the path and out of a vent of effective area cda to p_out."""
    k = K_GAS
    crit = (2.0 / (k + 1.0)) ** (k / (k - 1.0))

    def left(mdot):
        p0 = _p0_out(mdot, p, path, R, T)
        if p0 is None or p0 <= p_out:
            return -1.0
        r = max(p_out / p0, crit)
        out = cda * p0 / math.sqrt(R * T) * math.sqrt(2.0 * k / (k - 1.0) * (r ** (2.0 / k) - r ** ((k + 1.0) / k)))
        return out / mdot - 1.0
    hi = min([cda] + [A for A, _ in path]) * p * 1.9 / math.sqrt(R * T)
    lo = 1e-6 * hi
    for _ in range(60):                                 # left() falls with the flow and jumps to -1 when the line chokes
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if left(mid) > 0 else (lo, mid)
        if hi - lo < 1e-7 * hi:
            break
    return lo


@dataclass(frozen=True)
class Piece:
    """One step along the line. A pipe has d, length and wall. Any piece may hold a loss K and a lump of metal."""
    name: str
    d: float
    length: float = 0.0
    wall: float = 0.0
    friction: float = 0.02
    K: float = 0.0
    lump: float = 0.0        # heat in the lump down to saturation, J
    heat_m: float = 0.0      # heat in the pipe wall per metre, J/m


def front(pieces, liq: Liquid, cda, p_out, steps=25):
    """Time for the front to reach the end. Returns dict(time, gas, rows) with the gas mass that leaves."""
    if cda <= 0:
        raise ValueError("the vent area must be positive")
    rows, t, gas = [], 0.0, 0.0

    def path(i, left):
        q = pieces[i]
        out = [(math.pi / 4 * q.d ** 2, q.friction * left / q.d + q.K * (left > 0 or q.length == 0))]
        return out + [(math.pi / 4 * x.d ** 2, x.friction * x.length / x.d + x.K) for x in pieces[i + 1:]]
    for i, q in enumerate(pieces):
        A, t0, g0 = math.pi / 4 * q.d ** 2, t, gas
        if q.length:
            net = q.heat_m - liq.rho * A * liq.sub                    # wall heat less what warms the liquid that fills the pipe
            boil = max(net, 0.0) / liq.warm                           # kg of gas per metre
            dx = q.length / steps
            for j in range(steps):
                m = gas_flow(liq.p, path(i, q.length - (j + 0.5) * dx), cda, p_out, liq.R, liq.T0)
                t += dx * (boil + liq.rho_gas * A) / m                # the gas made and the gas pushed out by the front
                gas += dx * (boil + liq.rho_gas * A)
        if q.lump:
            m = gas_flow(liq.p, path(i, 0.0) if i + 1 < len(pieces) or not q.length else [(A, 0.0)], cda, p_out, liq.R, liq.T0)
            boil = q.lump / (liq.warm + liq.sub)
            t += boil / m
            gas += boil
        rows.append(dict(name=q.name, time=t - t0, gas=gas - g0, heat=q.heat_m * q.length + q.lump))
    return dict(time=t, gas=gas, rows=rows)


def pieces(side, spec, main_valve, liq: Liquid):
    """The line up to the main valve, or all of it, as chill pieces with the heat of its metal."""
    from bsep_sim.feed import losses as L
    end = len(side.line) if spec.past_valve else main_valve + 1
    lumps, out, d = {}, [], None
    for m in spec.metal:
        if m.at >= end:
            raise ValueError(f"the metal '{m.name}' sits at part {m.at}, outside the {end} parts that are chilled")
        lumps[m.at] = lumps.get(m.at, 0.0) + m.mass * metal_heat(m.material, liq.T0, liq.T_sat)
    d = next((p.d for p in side.line if p.kind == "pipe"), None)
    if d is None:
        raise ValueError("the chill-down needs a pipe in the line")
    for i, p in enumerate(side.line[:end]):
        name, lump = L.describe(p), lumps.get(i, 0.0)
        if p.kind == "pipe":
            wall = p.wall or spec.wall
            if wall is None:
                raise ValueError(f"no wall thickness is entered for {name}: the chill-down needs its metal")
            d, rho_w = p.d, DENSITY[spec.material]
            aw = math.pi * wall * (p.d + wall)
            heat = rho_w * aw * metal_heat(spec.material, liq.T0, liq.T_sat)
            f = L.colebrook(1e5, p.roughness / p.d)                # gas ahead of the front. The time hardly depends on it
            out.append(Piece(name, d, p.length, wall, f, 0.0, lump, heat))
        elif lump or p.kind in ("fitting", "valve"):
            K = L.K_FITTING[p.type] * p.count if p.kind == "fitting" else L.valve_K(p.type, p.opening) if p.kind == "valve" else 0.0
            out.append(Piece(name, d, 0.0, 0.0, 0.02, K, lump, 0.0))
    return out


DENSITY = {"SS304": 7900.0, "AL6061": 2700.0}          # kg/m3 at room temperature, handbook values


MEASURED = ((480, 3.13), (1574, 1.43), (2880, 1.26), (3840, 1.33))   # line length in bores, longest measured time over the bound: CR-91256 Figure 8


def slowest_measured(bores):
    """Longest measured time over the bound for the tested line that is no longer than this one. A shorter line than any tested takes the shortest one."""
    fit = [i for i, (n, _) in enumerate(MEASURED) if n <= bores]
    return max(r for _, r in MEASURED[fit[-1] if fit else 0:])


def chill(side, spec, name, T_in, main_valve, p_amb):
    """Lower bound on the chill time and the bounds on the liquid it uses.

    Gas that leaves warm takes up the most heat, so it needs the least liquid. Gas that leaves at the boiling point needs the most."""
    sat = CP.PropsSI("T", "P", min(spec.p, 0.95 * CP.PropsSI("Pcrit", NAME[name])), "Q", 0, NAME[name])
    if spec.T_start <= sat + 0.01:                                     # the metal is at or below the boiling point, within 0.01 K: nothing boils
        Liquid(name, spec.p, T_in, sat + 1.0)                   # still refuses a pressure or an inlet temperature that cannot be
        rho = CP.PropsSI("Dmass", "P", spec.p, "T", min(T_in, sat - 0.01), NAME[name])
        end = side.line if spec.past_valve else side.line[:main_valve + 1]
        pipe = [q for q in end if q.kind == "pipe"]
        fill = sum(math.pi / 4 * q.d ** 2 * q.length for q in pipe) * rho
        return dict(needed=False, time_min=0.0, heat=0.0, fill=fill, use_min=fill, use_max=fill, L_over_D=sum(q.length for q in pipe) / max(q.d for q in pipe) if pipe else 0.0, rows=[],
                    T_sat=sat, p=spec.p)
    liq = Liquid(name, spec.p, T_in, spec.T_start)
    line = pieces(side, spec, main_valve, liq)
    r = front(line, liq, spec.vent_cda, p_amb)
    heat = sum(x["heat"] for x in r["rows"])
    fill = sum(math.pi / 4 * q.d ** 2 * q.length for q in line) * liq.rho
    length, d = sum(q.length for q in line), max(q.d for q in line if q.length)
    return dict(needed=True, time_min=r["time"], heat=heat, fill=fill, use_min=heat / (liq.warm + liq.sub) + fill, use_max=heat / (liq.latent + liq.sub) + fill, L_over_D=length / d,
                rows=r["rows"], T_sat=liq.T_sat, p=spec.p)
