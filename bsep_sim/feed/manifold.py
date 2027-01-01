# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shape of the ring manifold that feeds the cooling channels (docs/models/manifold-shape.md).

The ring has a square section that is widest at each port and narrows to the point midway between ports. The network is the one of
heat/manifold.py (tee momentum balance with the side-flow factor gamma, Colebrook friction, branch loss) with one more term: between channels
the section changes, and the static pressure follows Bernoulli. With no taper the two give the same flows.

size() finds the smallest ring that keeps (max - min) / mean of the channel flows at a target for every gamma.
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass, replace

import numpy as np
from scipy.optimize import brentq, minimize_scalar

from bsep_sim.heat import manifold as mf

# Port pressure in 3-D CFD over that of the 1-D model with the ring speed kept, finest settled runs, and the limits written before them (docs/verification/manifold-cfd-results.md)
PRESSURE_3D = (dict(ring="Square test ring", over=0.030, limit=0.02, status="FAILED", why="The model leaves out the lost speed of the port jet and the uneven flow in a short branch"),
               dict(ring="Ring of the demo engine", over=0.026, limit=0.05, status="pass", why="The same two losses, on longer branches. The run is of the demo engine at a mixture ratio of 1.2"))


@dataclass(frozen=True)
class Shape:
    side_port: float         # side of the square section at a port, m
    side_end: float          # side midway between ports, m
    ports: int
    r_wall: float            # radius of the wall the ring sits on, m
    offset: float = 0.0      # angle of the first port from the first channel, rad

    def area(self, th):
        """Flow area at the angle th from the first channel: linear in the angle from the nearest port."""
        half = math.pi / self.ports
        d = (np.asarray(th, float) - self.offset) % (2.0 * half)
        x = np.minimum(d, 2.0 * half - d) / half
        return self.side_port ** 2 + (self.side_end ** 2 - self.side_port ** 2) * x

    def side(self, th):
        return np.sqrt(self.area(th))

    def radius(self, th):
        """Centreline radius."""
        return self.r_wall + 0.5 * self.side(th)

    def volume(self):
        h = math.pi / self.ports / 200.0
        x = self.offset + h * np.arange(201)
        y = self.area(x) * self.radius(x)
        return 2.0 * self.ports * float(h / 3.0 * (y[0] + y[-1] + 4.0 * y[1:-1:2].sum() + 2.0 * y[2:-1:2].sum()))


@dataclass(frozen=True)
class Circuit:
    """What the ring feeds, or collects from. dp_ch: channel pressure drop at the mean flow, exponent its slope d ln dp / d ln m."""
    n: int
    mdot: float
    dp_ch: float
    exponent: float
    area: float              # flow area of one channel at the ring, m2
    rho: float
    mu: float
    r_wall: float
    K: float                 # entry plus exit loss on the channel dynamic head
    inlet: bool = True
    roughness: float = 0.0


SMALL = "the channel flows do not settle: the ring is far too small for this flow"


class Ring:
    """A shape with its nodes laid out once: channels at equal angles, ports between or on them."""

    def __init__(self, shape: Shape, c: Circuit):
        self.s, self.c = shape, c
        nodes = [(2.0 * math.pi * j / c.n, 0, j) for j in range(c.n)]
        nodes += [((shape.offset + 2.0 * math.pi * k / shape.ports) % (2.0 * math.pi), 1, k) for k in range(shape.ports)]
        nodes.sort(key=lambda t: (t[0], t[1]))
        th = np.array([t[0] for t in nodes])
        self.port = np.array([t[1] == 1 for t in nodes])
        self.j = np.array([t[2] for t in nodes])
        gap = (np.roll(th, -1) - th) % (2.0 * math.pi)
        if len(nodes) == 1:
            gap = np.array([2.0 * math.pi])
        mid = th + 0.5 * gap
        self.A, self.Am = shape.area(th), shape.area(mid)
        self.L = gap * shape.radius(mid)
        self.Q0 = 0.5 * c.mdot / shape.ports * (1.0 if self.port[0] else 0.0)

    def _friction(self, Q):
        """Pressure drop along each segment, Simpson over its two ends and middle. Signed with the flow."""
        c, out = self.c, np.zeros_like(Q)
        for A, w in ((self.A, 1.0), (self.Am, 4.0), (np.roll(self.A, -1), 1.0)):
            d = np.sqrt(A)
            u = Q / (c.rho * A)
            re = np.maximum(c.rho * np.abs(u) * d / c.mu, 1e-9)
            f = np.where(re < 2300.0, 64.0 / re, _colebrook(re, c.roughness / d))
            out += w / 6.0 * f * self.L / d * 0.5 * c.rho * u * np.abs(u)
        return out

    def pressures(self, m, gamma):
        """Static pressure at the channels for channel flows m, relative to the mean at the ports."""
        c, s = self.c, self.s
        sign = 1.0 if c.inlet else -1.0
        side = np.where(self.port, -sign * m.sum() / s.ports, sign * m[np.minimum(self.j, c.n - 1)])
        gam = np.where(self.port & c.inlet, 0.0, gamma)         # flow enters through a port with no speed along the ring
        cum, rho, An = np.cumsum(side), c.rho, np.roll(self.A, -1)

        def steps(Q0):
            Q = Q0 - cum                                         # flow after each node
            uL, uR = np.roll(Q, 1) / (rho * self.A), Q / (rho * self.A)
            jump = rho * (uL ** 2 - uR ** 2) * (1.0 - 0.5 * gam)
            seg = 0.5 * rho * ((Q / (rho * self.A)) ** 2 - (Q / (rho * An)) ** 2) - self._friction(Q)
            return jump, seg

        def closure(q):
            return float(sum(x.sum() for x in steps(q)))
        span = m.sum()
        q0, q1 = self.Q0, self.Q0 + 1e-4 * span                  # secant from the last answer, bracketed search if that fails
        f0, f1 = closure(q0), closure(q1)
        for _ in range(12):
            if f1 == f0 or abs(q1 - q0) < 1e-13 * span:
                break
            q0, f0, q1 = q1, f1, q1 - f1 * (q1 - q0) / (f1 - f0)
            if not abs(q1) < 2.0 * span:
                break
            f1 = closure(q1)
        if not (abs(q1) < 2.0 * span and abs(q1 - q0) < 1e-10 * span):
            q1 = brentq(closure, -2.0 * span, 2.0 * span, xtol=1e-13 * span, rtol=1e-12)
        self.Q0 = q1
        jump, seg = steps(q1)
        after = np.cumsum(jump + seg) - seg                      # right of each node
        p = after - 0.5 * jump
        out = np.empty(c.n)
        out[self.j[~self.port]] = p[~self.port]
        return out - p[self.port].mean()


def _colebrook(re, eps):
    """Darcy friction factor by Newton steps on 1/sqrt(f), from the Haaland value. Vectorised."""
    re = np.maximum(re, 2300.0)
    x = -1.8 * np.log10(np.maximum(6.9 / re + (eps / 3.7) ** 1.11, 1e-12))
    for _ in range(4):
        a = eps / 3.7 + 2.51 * x / re
        x = x - (x + 2.0 * np.log10(a)) / (1.0 + 2.0 / math.log(10.0) * 2.51 / re / a)
    return 1.0 / x ** 2


def flows(shape: Shape, c: Circuit, gamma, iterations=200):
    """Channel flows (kg/s) with the other end of every channel at one pressure, and the ring pressure at each channel."""
    ring, m0 = Ring(shape, c), c.mdot / c.n
    kd = c.K / (2.0 * c.rho * c.area ** 2)

    def loss(m):
        return c.dp_ch * (m / m0) ** c.exponent + kd * m * m

    def slope(m):
        return c.dp_ch * c.exponent / m0 * (m / m0) ** (c.exponent - 1.0) + 2.0 * kd * m
    m, sign = np.full(c.n, m0), 1.0 if c.inlet else -1.0
    if first_order(shape, c, gamma, ring) > 1.0:
        raise ValueError(SMALL)
    for _ in range(iterations):
        p = sign * ring.pressures(m, gamma)
        g = 1.0 / slope(m)
        r = p - loss(m)
        level = (np.sum(m + g * r) - c.mdot) / np.sum(g)         # the common pressure that keeps the total flow
        new = np.maximum(m + g * (r - level), 0.05 * m0)
        step = np.max(np.abs(new - m)) / m0
        m = m + 0.7 * (new - m)
        if step < 1e-10:
            return m * c.mdot / m.sum(), sign * ring.pressures(m, gamma) * sign
    raise ValueError(SMALL)


def first_order(shape, c, gamma, ring=None):
    """Spread from the ring pressures at equal flows over the slope of the channel loss. Close to flows() for small spreads."""
    m0 = c.mdot / c.n
    p = (ring or Ring(shape, c)).pressures(np.full(c.n, m0), gamma)
    return float(np.ptp(p) / (c.exponent * c.dp_ch + c.K * m0 * m0 / (c.rho * c.area ** 2)))


def spread(shape, c, gammas):
    """Largest (max - min) / mean over the gammas."""
    try:
        return max(float((m.max() - m.min()) / m.mean()) for m in (flows(shape, c, g)[0] for g in gammas))
    except ValueError:
        return math.inf


def _fit(c, ports, ratio, target, gammas, lo, hi, side_min, offset, exact=True):
    """Smallest ring with side_end = max(ratio * side_port, side_min) that meets the target. None if a port side of hi does not meet it."""
    def shape(s):
        return Shape(s, min(s, max(ratio * s, side_min)), ports, c.r_wall, offset)

    def near(s):
        return max(first_order(shape(s), c, g) for g in gammas)

    def solve(goal):
        if near(hi) > goal:
            return None
        return lo if near(lo) <= goal else brentq(lambda s: math.log(near(s) / goal), lo, hi, xtol=1e-7, rtol=1e-6)
    goal, s = target, solve(target)
    if not exact:
        return shape(s) if s else None
    for _ in range(6):                                           # move the first-order goal until the full solution sits on the target
        full = spread(shape(s or hi), c, gammas)
        if s and abs(full / target - 1.0) < 1e-4 or s == lo and full <= target:
            return shape(s)
        if s is None and full > target:
            return None
        goal *= target / full if s else near(hi) / goal * target / full
        s = solve(goal)
    return shape(s) if s else None


def port_offset(n, ports, midway=True):
    """Port angle from the first channel: midway between two channels, or on one."""
    return math.pi / n if midway else 0.0


def size(c: Circuit, target, side_max, side_min, ports=(1, 2), gammas=(0.0, 1.0)):
    """The smallest ring for each number of ports: tapered and with a constant section. Rows sorted as given; `best` is the smallest volume."""
    if not 0 < side_min < side_max:
        raise ValueError("the smallest side must be below the largest side")
    if not 0 < target < 1:
        raise ValueError("the flow spread target must lie between 0 and 1")
    rows = []
    for k in ports:
        off = port_offset(c.n, k)
        args = (target, gammas, side_min, side_max, side_min, off)
        even = _fit(c, k, 1.0, *args)

        def vol(ratio, k=k, args=args):
            s = _fit(c, k, ratio, *args, exact=False)
            return s.volume() if s else 1.0
        shape, grid = None, np.linspace(0.2, 1.0, 9)
        v = [vol(r) for r in grid]
        i = int(np.argmin(v))
        if v[i] < 1.0:
            r = minimize_scalar(vol, bounds=(grid[max(i - 1, 0)], grid[min(i + 1, 8)]), method="bounded", options=dict(xatol=5e-3))
            shape = _fit(c, k, float(r.x if r.fun < v[i] else grid[i]), *args)
        widest = Shape(side_max, side_max, k, c.r_wall, off)
        rows.append(dict(ports=k, shape=shape, constant=even, spread_at_max=spread(widest, c, gammas)))
    ok = [r for r in rows if r["shape"]]
    return rows, min(ok, key=lambda r: r["shape"].volume()) if ok else None


def describe(shape: Shape, c: Circuit, gammas):
    """Numbers of one ring for the page, the command line and the drawing."""
    ang = 2.0 * math.pi * np.arange(c.n) / c.n
    cases = []
    for g in gammas:
        m, p = flows(shape, c, g)
        cases.append(dict(gamma=g, m=m / m.mean(), p=p, spread=float((m.max() - m.min()) / m.mean())))
    v = c.mdot / shape.ports / 2.0 / (c.rho * shape.side_port ** 2)
    corners = (shape.offset + math.pi / shape.ports * np.arange(2 * shape.ports)) % (2.0 * math.pi)       # ports and the points midway
    th = np.unique(np.concatenate([np.linspace(0.0, 2.0 * math.pi, 73), corners]).round(9))
    return dict(side_port=shape.side_port, side_end=shape.side_end, ports=shape.ports, port_angle=math.degrees(shape.offset), volume=shape.volume(), v_port=v,
                q_port=0.5 * c.rho * v * v, spread=max(x["spread"] for x in cases), channel_angle=np.degrees(ang), cases=cases,
                angle=np.degrees(th), side=shape.side(th))


def hand_spread(shape: Shape, c: Circuit, gamma):
    """Spread of a constant-section ring without friction and ports midway between channels. The ring pressure rises rho v^2 (1 - gamma / 2)
    from the port to the far side. Half the first and half the last step lie outside the channels, which leaves 1 - 1 / N of it with N
    channels between a port and the far side. The flow spread is that over the slope of the channel loss."""
    N = c.n / (2.0 * shape.ports)
    v = c.mdot / shape.ports / 2.0 / (c.rho * shape.side_port ** 2)
    kd = c.K / (2.0 * c.rho * c.area ** 2) * (c.mdot / c.n) ** 2
    return c.rho * v * v * (1.0 - 0.5 * gamma) * (1.0 - 1.0 / N) / (c.exponent * c.dp_ch + 2.0 * kd)


def circuit(res, inlet=True, index=0, K_in=0.5, K_out=1.0, roughness=0.0):
    """The ring end of a cooling circuit of an analysed design. The channel slope comes from two more marches at 0.9 and 1.1 times the flow."""
    from bsep_sim.engine.analysis import _march_circuit
    if not res.circuits:
        raise ValueError("this design has no cooling circuit")
    c = res.circuits[index]
    k, cfg = c["cfg"], res.config
    if k.layout != "single":
        raise ValueError("the manifold shape is for a single-pass jacket")
    leg, ch, con = c["legs"][0], c["channels"], res.contour
    a = leg.arrays()
    j = 0 if inlet else -1
    x = float(a["x"][j])
    n = k.n_channels * ch.branches(x)
    sec = ch.section(x, float(con.radius(x)))
    st = c["cool"].state_Tp(float(a["T_b"][j]), float(a["p"][j]))
    dp = []
    for f in (0.9, 1.1):
        q = _march_circuit(res, k.model_copy(update=dict(mdot=f * c["mdot"], n_stations=min(k.n_stations, 60))), res.gas, c["p_in"])["legs"][0].arrays()
        dp.append(float(q["p"][0] - q["p"][-1]))
    t_co = cfg.structures.closeout_thickness if cfg.structures and cfg.structures.closeout_thickness else 0.0
    if min(dp) <= 0:
        raise ValueError("the jacket has no pressure drop: the ring cannot be sized against it")
    return Circuit(n=n, mdot=float(c["mdot"]), dp_ch=float(a["p"][0] - a["p"][-1]), exponent=math.log(dp[1] / dp[0]) / math.log(1.1 / 0.9), area=float(sec[5]), rho=float(st.rho),
                   mu=float(st.mu), r_wall=float(con.radius(x)) + float(sec[2]) + float(sec[1]) + t_co, K=K_in + K_out, inlet=inlet, roughness=roughness)


CFD_GAP = 0.014      # spread of the settled 3-D runs less that of this model at gamma 0, the larger of two constant rings: data/verification/manifold_ring


def design(res, spec):
    """Everything the page shows, for a ManifoldShape block."""
    c = circuit(res, spec.ring == "inlet", 0, spec.K_in, spec.K_out, spec.roughness)
    flags = []
    if spec.side_port is not None:
        shape = Shape(spec.side_port, spec.side_end or spec.side_port, spec.ports, c.r_wall, port_offset(c.n, spec.ports))
        rows, best = [], None
        chosen = describe(shape, c, spec.gammas)
    else:
        rows, best = size(c, spec.target, spec.side_max, spec.side_min, tuple(range(1, spec.ports_max + 1)), spec.gammas)
        chosen = describe(best["shape"], c, spec.gammas) if best else None
        shape = best["shape"] if best else None
        if best is None:
            w = min(r["spread_at_max"] for r in rows)
            flags.append(f"MANIFOLD: no ring up to {spec.side_max * 1e3:g} mm meets a {100 * spec.target:g} % spread. The widest gives {100 * w:.1f} %")
    if chosen and chosen["spread"] > spec.target * 1.001:
        flags.append(f"MANIFOLD: the flow spread is {100 * chosen['spread']:.1f} %, above the {100 * spec.target:g} % target")
    elif chosen and chosen["spread"] + CFD_GAP > spec.target:
        flags.append(f"NOT CHECKED: the {100 * spec.target:g} % spread is met in this model only. 3-D CFD of two rings gave up to {100 * CFD_GAP:.1f} points more, which would be "
                     f"{100 * (chosen['spread'] + CFD_GAP):.1f} % here")
    checks = []
    if shape:
        flat = replace(shape, side_end=shape.side_port)
        if c.n % (2 * shape.ports) == 0 and c.n > 2 * shape.ports:
            smooth = replace(c, mu=1e-12, roughness=0.0)
            for g in spec.gammas:
                s = spread(flat, smooth, (g,))
                checks.append(dict(quantity=f"Spread of a constant ring without friction, gamma {g:g}", sim=s, hand=hand_spread(flat, smooth, g), unit="",
                                   ratio=hand_spread(flat, smooth, g) / s, method="rho v^2 (1 - gamma/2)(1 - 1/N) over the channel loss slope"))
    blank = [w for w, b in ((f"no spread target ({100 * spec.target:g} % is used, a choice with no source)", "target" not in spec.model_fields_set),
                            ("no ring roughness (taken as smooth, a rough ring is less even)", spec.roughness == 0)) if b]
    if blank:
        flags.append("NOT CHECKED: no value is entered for " + " and ".join(x[3:] for x in blank))
    if min(spec.gammas) > 0.0 or max(spec.gammas) < 1.0:
        flags.append(f"NOT CHECKED: the share of ring speed the channel flow keeps is run from {min(spec.gammas):g} to {max(spec.gammas):g} only. The bounds are 0 and 1")
    flags.append("NOT CHECKED: wall strength, print angle and access for joining")
    flags += ["The two gamma values are bounds on how much speed the channel flow keeps along the ring. They are no uncertainty",
              "Port jets, swirl in the ring and channel to channel heat flow are not modelled: the flow spread is UNVALIDATED",
              "3-D CFD of two constant rings gave spreads of 2.7 and 2.0 % where this model gives 1.4 and 0.6 %",
              "The far end of every channel is taken at one pressure"]
    table = [dict(ports=r["ports"], volume=r["shape"].volume() if r["shape"] else None, side_port=r["shape"].side_port if r["shape"] else None,
                  side_end=r["shape"].side_end if r["shape"] else None, constant_volume=r["constant"].volume() if r["constant"] else None,
                  constant_side=r["constant"].side_port if r["constant"] else None, spread_at_max=r["spread_at_max"]) for r in rows]
    return dict(ring=spec.ring, circuit=dict(n=c.n, mdot=c.mdot, dp=c.dp_ch, exponent=c.exponent, r_wall=c.r_wall, rho=c.rho), target=spec.target, shape=chosen, options=table,
                checks=checks, flags=flags, pressure_3d=[dict(r) for r in PRESSURE_3D])


def write_csv(path, d):
    """Section of the ring against the angle from the first channel, for CAD."""
    s = d["shape"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["angle_deg", "side_mm", "area_mm2"])
        for a, b in zip(s["angle"], s["side"]):
            w.writerow([f"{a:.2f}", f"{b * 1e3:.4f}", f"{(b * 1e3) ** 2:.4f}"])
