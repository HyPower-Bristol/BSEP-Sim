# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flow distribution between the channels of a regen circuit fed by a ring (toroidal) inlet manifold and collected by
a ring outlet manifold. 1-D network, incompressible in each ring (one density per ring). SI units.

Elements (no fitted constants):
  header segment   p_out = p_in - f L/Dh rho u|u|/2; Darcy f from Colebrook (regen.colebrook) at Re = rho|u|Dh/mu,
                   64/Re below Re 2300.
  tee (any node)   axial momentum balance on the node control volume, signed header velocities u_L (before the
                   node, counter-clockwise positive) and u_R (after):
                       p_R - p_L = rho (u_L^2 - u_R^2) (1 - gamma/2)
                   gamma = axial velocity carried by the side flow, as a fraction of the mean header velocity
                   (u_L+u_R)/2: 0 = side flow enters or leaves with no axial momentum (full momentum change on the
                   header pressure), 1 = it carries the mean header velocity. gamma is not known for a given tee
                   geometry here: callers give it, and studies run both bounds 0 and 1 (a physical bound, not an
                   uncertainty). Ports: radial inflow gamma = 0; radial outflow uses the ring's branch gamma.
  branch           p_in_node - p_out_node = dp_channel(m) + (K_in + K_out) m|m| / (2 rho_b A_b^2); dp_channel from the
                   caller (the regen march at that channel flow); K_in, K_out given by the caller (Borda-Carnot
                   K_out = 1 for a sudden expansion into the header is exact for uniform outflow). The pressures are static, so
                   K_out = 1 is also the exit head of a branch that ends at a fixed static pressure.
Unmodelled: channel swirl entering the outlet header (helical channels), port jet impingement, header curvature
loss, compressibility, heat pick-up in the headers.

Solution: for given branch flows each ring's segment flows follow from mass balance up to one constant, fixed by
the pressure closing around the ring (1-D root). Branch flows and the level difference between rings come from the
N branch equations plus total-flow conservation (scipy root).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import brentq, root

from .regen import colebrook


@dataclass
class Ring:
    area: float            # header flow area, m2
    dh: float              # hydraulic diameter, m
    radius: float          # ring centreline radius, m
    rho: float
    mu: float
    n_ports: int
    gamma: float           # side-flow axial momentum fraction for branches on this ring (0..1)
    port_offset: float = 0.0   # angle of the first port from the first branch, rad
    roughness: float = 0.0

    def __post_init__(self):
        if not (self.area > 0 and self.dh > 0 and self.radius > 0 and self.rho > 0 and self.mu > 0):
            raise ValueError("ring area, dh, radius, rho, mu must be positive")
        if self.n_ports < 1:
            raise ValueError("at least one port")
        if not 0.0 <= self.gamma <= 1.0:
            raise ValueError("gamma must be in [0, 1]")


@dataclass
class Result:
    m: np.ndarray                    # branch mass flows, kg/s
    p_in: np.ndarray                 # inlet-ring pressure at each branch (relative), Pa
    p_out: np.ndarray                # outlet-ring pressure at each branch (relative), Pa
    dp_inlet_ring: float             # port to lowest branch-node pressure on the inlet ring (relative), Pa
    flags: list = field(default_factory=list)
    dp_ports: float = 0.0            # total pressure ahead of the inlet ports less static pressure at the outlet ports, Pa

    @property
    def nonuniformity(self):
        """(max - min) / mean branch flow."""
        return float((self.m.max() - self.m.min()) / self.m.mean())


def _friction(u, ring, L):
    re = ring.rho * abs(u) * ring.dh / ring.mu
    if re < 1e-9:
        return 0.0
    f = 64.0 / re if re < 2300.0 else colebrook(re, ring.roughness / ring.dh)
    return f * L / ring.dh * ring.rho * u * abs(u) / 2.0


def _walk(ring, n, side, port_flow, inflow_ports):
    """Node pressures on a ring for given branch side flows (side[j] > 0: leaves the ring into branch j).
    inflow_ports True: ports supply the ring (inlet ring); False: ports drain it (outlet ring).
    Returns (pressure at each branch node, pressure at each port node), relative to an arbitrary level."""
    nodes = [(2 * math.pi * j / n, "b", j) for j in range(n)]
    nodes += [((ring.port_offset + 2 * math.pi * k / ring.n_ports) % (2 * math.pi), "p", k)
              for k in range(ring.n_ports)]
    nodes.sort(key=lambda t: (t[0], t[1] == "b"))
    out = [side[j] if kind == "b" else (-port_flow if inflow_ports else port_flow) for _, kind, j in nodes]
    gam = [ring.gamma if kind == "b" or not inflow_ports else 0.0 for _, kind, _ in nodes]
    lengths = [ring.radius * ((nodes[(k + 1) % len(nodes)][0] - nodes[k][0]) % (2 * math.pi) or 2 * math.pi)
               for k in range(len(nodes))]
    cum = np.cumsum(out)                          # Q_k = Q0 - cum[k] (segment after node k)
    rA = ring.rho * ring.area

    def closure(Q0, record=False):
        p_left, rec = 0.0, []
        Q_prev = Q0 - cum[-1]                     # segment before node 0 = last segment
        for k in range(len(nodes)):
            Qk = Q0 - cum[k]
            uL, uR = Q_prev / rA, Qk / rA
            p_right = p_left + ring.rho * (uL * uL - uR * uR) * (1.0 - gam[k] / 2.0)
            rec.append(0.5 * (p_left + p_right))
            p_left = p_right - _friction(uR, ring, lengths[k])
            Q_prev = Qk
        return (p_left, rec) if record else p_left

    span = abs(port_flow) * ring.n_ports + float(np.sum(np.abs(side))) + 1e-12
    Q0 = brentq(closure, -2 * span, 2 * span, xtol=1e-14 * span, rtol=1e-12)
    _, rec = closure(Q0, record=True)
    pb = np.empty(n)
    pp = []
    for (_, kind, j), p in zip(nodes, rec):
        if kind == "b":
            pb[j] = p
        else:
            pp.append(p)
    return pb, np.array(pp)


def distribute(n, mdot_total, inlet: Ring, outlet: Ring, dp_channel, A_branch, rho_branch, K_in, K_out, dp_channels=None):
    """Branch flows for a circuit of n channels. dp_channel(m) -> Pa for one channel at mass flow m. dp_channels (optional):
    one such function per branch, for a circuit with a faulty (blocked or rougher) channel; replaces dp_channel."""
    if n < 1 or mdot_total <= 0:
        raise ValueError("n >= 1 and mdot_total > 0")
    m0 = mdot_total / n
    pin_port, pout_port = mdot_total / inlet.n_ports, mdot_total / outlet.n_ports
    scale = dp_channel(m0) + 1.0

    def branch(m, i=None):
        return (dp_channel if dp_channels is None or i is None else dp_channels[i])(m) + (K_in + K_out) * m * abs(m) / (2.0 * rho_branch * A_branch ** 2)

    def resid(z):
        m, dc = z[:n] * m0, z[n] * scale
        pi, ppi = _walk(inlet, n, m, pin_port, True)
        po, ppo = _walk(outlet, n, -m, pout_port, False)
        pi = pi - ppi.mean()                      # inlet ring referenced to its mean port pressure
        po = po - ppo.mean() - dc                 # outlet ring level below the inlet by dc
        r = (pi - po - np.array([branch(x, i) for i, x in enumerate(m)])) / scale
        return np.append(r, (m.sum() - mdot_total) / mdot_total)

    sol = root(resid, np.append(np.ones(n), branch(m0) / scale), method="hybr", tol=1e-10)
    worst = float(np.max(np.abs(resid(sol.x))))    # judged on the residual: hybr also stops on slow progress
    flags = [] if worst < 1e-8 else [f"manifold: not converged (max residual {worst:.1e}, {sol.message})"]
    m, dc = sol.x[:n] * m0, sol.x[n] * scale
    pi, ppi = _walk(inlet, n, m, pin_port, True)
    po, ppo = _walk(outlet, n, -m, pout_port, False)
    pi = pi - ppi.mean()
    head = (pin_port / 2.0 / inlet.area) ** 2 / (2.0 * inlet.rho)     # the ring flow leaves each port in two arms and starts from rest
    return Result(m, pi, po - ppo.mean() - dc, float(-pi.min()), flags, float(dc + head))
