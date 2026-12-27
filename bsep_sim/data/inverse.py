# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Heat flux at the hot wall from thermocouples inside it (docs/models/inverse-heat-flux.md).

Beck's sequential function specification: at each step the flux is taken as constant over the next r steps, the readings of those steps are predicted with the flux of the
step before, and the change of the flux follows by least squares from what is left. Then the wall is advanced by one step. One-dimensional conduction, flat or round wall,
with conductivity and specific heat that follow the temperature. Implicit steps, properties frozen over the r steps.

What the readings do not fix is not guessed. One thermocouple gives the hot-side flux only when the other side of the wall is known (insulated, or a coolant with its
coefficient and temperature). Two at different depths give it without that: the flux that leaves past the deeper one is a second unknown.

r is the smallest number for which the noise of the readings makes 2 sigma of the flux less than `share` of its peak while a steady flux still comes back whole. A larger r is calmer and slower, and the slowness is
stated as the lowest time constant that is resolved.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

STEP = 0.02                 # diffusion time of the shallowest thermocouple per step, alpha dt / depth^2
LEVEL = 0.02                # share of a steady heat flux that may be missing in the answer
SHARE = 0.05                # 2 sigma of the flux over its peak that is accepted. A convention of this code
TRY = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 17, 20, 24, 29, 35, 42, 50, 60)           # numbers of future steps that are tried
R_MAX = TRY[-1]
STEPS_MAX = 20000
SUB = 4                     # implicit steps inside one step: a single one spreads the heat too fast
NODES = 12                  # least number of cells between the hot wall and the first thermocouple
START_DROP = 1.0            # K across the wall at the start that is accepted
START_SPREAD = 5.0          # K, two class 2 type K thermocouples may differ by this much on a wall at one temperature (IEC 60584-1, 2.5 K each)


class NotDetermined(ValueError):
    """The thermocouples that are there do not fix the heat flux."""


@dataclass
class Wall:
    """k(T) W/(m K), cp(T) J/(kg K) on arrays, rho kg/m3. thickness m: needed when the far side is given. radius m: hot wall of a round chamber (None: flat).
    far: None (not known), "insulated", or (h W/(m2 K), T K) of a coolant."""
    k: object
    cp: object
    rho: float
    thickness: float | None = None
    radius: float | None = None
    far: object = None
    name: str = ""


@dataclass
class Result:
    t: np.ndarray                  # middle of each step, s
    q: np.ndarray                  # W/m2 into the hot wall
    sigma: float                   # W/m2, from the noise of the readings
    T_hot: np.ndarray
    q_far: np.ndarray | None
    left: np.ndarray               # reading less model, K, (step, thermocouple)
    noise: np.ndarray              # K per reading of a step
    dt: float
    r: int
    tau: float                     # s, lowest time constant that is resolved
    shift: float                   # s, mean delay of the answer to a change (negative: early)
    flags: list = field(default_factory=list)


def material(name):
    """(k(T), cp(T), rho, (lowest T, highest T of the conductivity)) of a liner condition of the materials library, on arrays."""
    from bsep_sim.materials import liner as lm
    m = lm.get(name)
    cp, rho = lm.thermal_mass(name)
    lo, hi = m.T_range
    T = np.linspace(200.0, 1700.0, 751)
    kt, ct = np.array([m.conductivity(x) for x in T]), np.array([cp(x) for x in T])
    return (lambda x: np.interp(x, T, kt)), (lambda x: np.interp(x, T, ct)), rho, (lo, hi)


class _Grid:
    """Nodes with one at every thermocouple. The hot wall is the first node, the end of the domain the last."""

    def __init__(self, depths, end, radius):
        marks = sorted({0.0, *depths, end})
        h = marks[1] / NODES
        x = [0.0]
        for a, b in zip(marks, marks[1:]):
            n = max(4, min(24, math.ceil((b - a) / h)))
            x += list(a + (b - a) * np.arange(1, n + 1) / n)
        self.x = np.array(x)
        self.at = [int(np.argmin(abs(self.x - d))) for d in depths]
        area = (lambda s: 1 + s / radius) if radius else (lambda s: np.ones_like(s))              # per area of the hot wall
        mid = (self.x[1:] + self.x[:-1]) / 2
        self.dx, self.a_mid, self.a_end = np.diff(self.x), area(mid), float(area(self.x[-1:])[0])
        edge = np.concatenate([[0.0], mid, [self.x[-1]]])
        self.vol = np.diff(edge) * area((edge[1:] + edge[:-1]) / 2)

    def operator(self, k, C, dt, h_far, sub=1):
        """(A, R) of T_new = A T_old + R b over a step of dt, made of `sub` implicit steps. b: heat into each node, W per m2 of hot wall."""
        dt = dt / sub
        g = k * self.a_mid / self.dx
        n = len(self.x)
        M = np.diag(C * self.vol / dt)
        i = np.arange(n - 1)
        M[i, i] += g
        M[i + 1, i + 1] += g
        M[i, i + 1] -= g
        M[i + 1, i] -= g
        M[-1, -1] += h_far * self.a_end
        R1 = np.linalg.inv(M)
        A1 = R1 * (C * self.vol / dt)
        A, R = A1, R1
        for _ in range(sub - 1):
            A, R = A1 @ A, A1 @ R + R1
        return A, R


def _sweep(Y, grid, wall, dt, r, T0, lag, props=None, weights=None, sub=SUB):
    """The sequence for readings Y (step, thermocouple). props: frozen (k, rho cp) for the linear answer used to choose r. Returns q, q_far, T_hot, left."""
    n, m = Y.shape
    known = wall.far is not None
    nq = 1 if known else 2
    h, Tc = wall.far if isinstance(wall.far, tuple) else (0.0, 0.0)
    e = np.array([0.0 if not v else math.exp(-dt / v) for v in lag])
    w = np.ones(m) if weights is None else weights
    T = np.array(T0, float)
    J = T[grid.at].copy()                                           # junctions
    B = np.zeros((len(T), nq))
    B[0, 0] = 1.0
    if nq == 2:
        B[-1, 1] = -grid.a_end
    far = np.zeros(len(T))
    far[-1] = h * grid.a_end * Tc
    q = np.zeros(nq)
    N = n - r + 1
    out, hot, left = np.full((max(N, 0), nq), np.nan), np.full(max(N, 0), np.nan), np.full((max(N, 0), m), np.nan)
    A = None
    for M in range(N):
        if props is None:
            C = wall.rho * wall.cp(T)
            A, R = grid.operator(wall.k((T[1:] + T[:-1]) / 2), C, dt, h, sub)
        elif A is None:
            A, R = grid.operator(np.full(len(T) - 1, props[0]), np.full(len(T), props[1]), dt, h, sub)
        if props is None or M == 0:
            RB = R @ B
            X, JX, S = np.zeros((len(T), nq)), np.zeros((m, nq)), np.zeros((r, m, nq))
            for i in range(r):
                X = A @ X + RB
                JX = e[:, None] * JX + (1 - e)[:, None] * X[grid.at]
                S[i] = JX
                if i == 0:
                    X1, J1 = X, JX
            G = (S * w[None, :, None]).reshape(r * m, nq)
            H = G.T @ G
            if nq == 2 and np.linalg.cond(H) > 1e10:
                raise NotDetermined("the two thermocouples are too close together to tell the two sides of the wall apart")
            K = np.linalg.solve(H, G.T)
        Ts, Js, pred = T, J, np.empty((r, m))
        load = R @ (B @ q + far)
        for i in range(r):
            Ts = A @ Ts + load
            Js = e * Js + (1 - e) * Ts[grid.at]
            pred[i] = Js
            if i == 0:
                T1, Jn = Ts, Js
        dq = K @ ((Y[M:M + r] - pred) * w).ravel()
        q = q + dq
        T, J = T1 + X1 @ dq, Jn + J1 @ dq
        out[M], hot[M], left[M] = q, T[0], Y[M] - J
        if not np.isfinite(T).all() or abs(T).max() > 1e7:
            raise NotDetermined("the solution runs away: the noise of the readings is amplified without end at this step")
    return out[:, 0], out[:, 1] if nq == 2 else None, hot, left


def _forward(grid, wall, props, dt, n, sub, lag):
    """Readings of a flux of 1 W/m2 from the first step on, on steps `sub` times finer, averaged over each step."""
    h, _ = wall.far if isinstance(wall.far, tuple) else (0.0, 0.0)
    if wall.far is None:
        h = props[0] / grid.x[-1]                                   # any heat path past the last thermocouple shows how fast the answer is
    d = dt / sub
    A, R = grid.operator(np.full(len(grid.x) - 1, props[0]), np.full(len(grid.x), props[1]), d, h, 2)
    T, J, Y = np.zeros(len(grid.x)), np.zeros(len(grid.at)), np.empty((n, len(grid.at)))
    e = np.array([0.0 if not v else math.exp(-d / v) for v in lag])
    for i in range(n):
        acc = 0.0
        for _ in range(sub):
            T = A @ T + R[:, 0]
            J = e * J + (1 - e) * T[grid.at]
            acc = acc + J
        Y[i] = J if sub == 1 else acc / sub
    return Y


def answer(grid, wall, props, dt, r, lag, noise):
    """How the sequence behaves with frozen properties: dict(sigma W/m2 from the noise, tau s, shift s, level: share of a steady flux that comes back)."""
    zero = np.zeros(len(grid.x))
    lin = Wall(None, None, 1.0, far=(wall.far[0], 0.0) if isinstance(wall.far, tuple) else wall.far)
    settle = int(min(800, 30 + 8 * r + 4 / max(props[0] / props[1] * dt / grid.x[grid.at[0]] ** 2, 0.01)))
    var = 0.0
    for s in range(len(grid.at)):
        Y = np.zeros((settle + 2 * r, len(grid.at)))
        Y[r, s] = 1.0
        var += (noise[s] * np.linalg.norm(np.nan_to_num(_sweep(Y, grid, lin, dt, r, zero, lag, props)[0]))) ** 2
    Y = np.zeros((settle + 2 * r + 2, len(grid.at)))
    Y[r:] = _forward(grid, wall, props, dt, settle + r + 2, 10, lag)
    g = np.diff(np.concatenate([[0.0], _sweep(Y, grid, lin, dt, r, zero, lag, props)[0]]))                     # answer to a pulse of one step
    n = len(g)
    f = np.linspace(0, 0.5, 2001)
    H = np.abs(np.exp(-2j * np.pi * np.outer(f, np.arange(n))) @ g)
    low = np.nonzero(H < 1 / math.sqrt(2))[0]
    fc = f[low[0]] if len(low) else 0.5
    shift = (float(np.sum(np.arange(n) * g) / np.sum(g)) - r) * dt
    return dict(sigma=math.sqrt(var), tau=max(dt / (2 * math.pi * fc), dt) if fc > 0 else math.inf, shift=shift, level=float(H[0]))


def noise_of(y):
    """Standard deviation of white noise on a series, from its second differences, so that a slow change does not count. Median based."""
    d = y[2:] - 2 * y[1:-1] + y[:-2]
    d = d[np.isfinite(d)]
    return float(np.median(np.abs(d - np.median(d))) / 0.67449 / math.sqrt(6)) if len(d) > 5 else math.nan


def _blocks(t, y, n):
    m = len(t) // n
    return t[:m * n].reshape(m, n).mean(1), y[:m * n].reshape(m, n, -1).mean(1)


def solve(t, readings, depths, wall: Wall, *, lag=None, share=SHARE, r=None, start=None, stop=None, k_range=None) -> Result:
    """Heat flux from `readings` (K; one array per thermocouple) at `depths` (m from the hot wall) on even times t. lag: time constant of each junction, s (None: not known).
    start, stop: the stretch to work on, starting while the wall is still at one temperature. r: number of future steps (None: chosen)."""
    flags = ["NOT CHECKED: one-dimensional conduction. A rib, a hole for the thermocouple or a flux that changes along the wall is not in the model"]
    depths = [float(d) for d in depths]
    if not depths:
        raise NotDetermined("no wall thermocouple is chosen")
    if min(depths) <= 0:
        raise ValueError("a depth is measured from the hot wall and must be above zero")
    if len({round(d, 9) for d in depths}) < len(depths):
        raise NotDetermined("two thermocouples have the same depth. They fix one temperature and no gradient")
    if len(depths) == 1 and wall.far is None:
        raise NotDetermined("one thermocouple does not fix the heat flux while the other side of the wall is not known. Add a second one at another depth, or give the far side: insulated, or the coolant's coefficient and temperature")
    if wall.far is not None and wall.thickness is None:
        raise ValueError("give the wall thickness: the far side is there")
    if wall.thickness is not None and max(depths) > wall.thickness + 1e-9:
        raise ValueError(f"a thermocouple at {1e3 * max(depths):g} mm is outside the wall of {1e3 * wall.thickness:g} mm")
    if isinstance(wall.far, tuple) and not wall.far[0] > 0:
        raise ValueError("the coefficient of the coolant must be above zero")
    order = np.argsort(depths)
    depths = [depths[i] for i in order]
    lag = [None] * len(depths) if lag is None else [lag[i] for i in order]
    if any(v is not None and v < 0 for v in lag):
        raise ValueError("the time constant of a junction cannot be negative")
    t = np.asarray(t, float)
    Y = np.column_stack([np.asarray(readings[i], float) for i in order])
    sel = (t >= (t[0] if start is None else start)) & (t <= (t[-1] if stop is None else stop))
    t, Y = t[sel], Y[sel]
    if len(t) < 20:
        raise ValueError("the stretch holds fewer than 20 samples")
    if not np.isfinite(Y).all():
        i = int(np.argmax(~np.isfinite(Y).all(1)))
        raise NotDetermined(f"a thermocouple has no reading at {t[i]:.4g} s. The method needs every sample: choose a stretch without gaps")
    ds = float(t[1] - t[0])
    mid = float(np.clip((Y.min() + Y.max()) / 2, 200, 1700))
    k0, c0 = float(wall.k(np.array([mid]))[0]), wall.rho * float(wall.cp(np.array([mid]))[0])
    alpha = k0 / c0
    n = max(1, round(STEP * depths[0] ** 2 / alpha / ds), math.ceil(len(t) / STEPS_MAX))
    n = min(n, max(1, len(t) // 60))
    tb, Yb = _blocks(t, Y, n)
    dt = n * ds
    noise = np.array([noise_of(Yb[:, s]) for s in range(Yb.shape[1])])
    noise = np.maximum(noise, 1e-9 * max(1.0, abs(mid)))
    first = Yb[:max(3, min(10, len(Yb) // 20))]
    T0 = first.mean(0)
    if np.ptp(T0) > START_SPREAD + 3 * noise.max():
        raise NotDetermined(f"the thermocouples differ by {np.ptp(T0):.1f} K at the start of the stretch. It has to start before the heating, while the wall is at one temperature")
    j = (np.arange(len(first)) - (len(first) - 1) / 2) * dt
    rate = np.abs(j @ first) / (j @ j)                                 # a wall that warms at this rate is not at one temperature: the difference across it is rate L^2 / (2 alpha)
    if (rate * (wall.thickness or depths[-1]) ** 2 / (2 * alpha) > START_DROP)[rate > 5 * noise / math.sqrt(j @ j)].any():
        raise NotDetermined("the wall is already warming at the start of the stretch. Start it before the heating")
    Yb = Yb - (T0 - T0.mean())                                       # the readings of a wall at one temperature are made equal
    if np.ptp(T0) > 3 * noise.max():
        flags.append(f"the thermocouples differ by {np.ptp(T0):.2f} K before the heating. The difference is taken off")
    end = wall.thickness if wall.far is not None else depths[-1]
    grid = _Grid(depths, end, wall.radius)
    weights = noise.min() / noise
    base = np.full(len(grid.x), T0.mean())
    run = lambda k: _sweep(Yb, grid, wall, dt, k, base, lag, weights=weights)                                              # noqa: E731
    top = min(R_MAX, len(tb) // 4)
    if r is None:
        got, peak, k = {}, None, None
        for _ in range(5):
            if peak is None:
                k = min(top, 8)
                while True:
                    try:
                        peak = float(np.nanmax(np.abs(run(k)[0])))
                        break
                    except NotDetermined:
                        if k >= top:
                            raise
                        k = min(top, 2 * k)
            want = None
            for j in [i for i in TRY if i <= top]:
                if j not in got:
                    try:
                        got[j] = answer(grid, wall, (k0, c0), dt, j, lag, noise)
                    except NotDetermined:
                        got[j] = dict(sigma=math.inf, tau=math.nan, shift=math.nan, level=math.nan)
                if 2 * got[j]["sigma"] <= share * peak and abs(got[j]["level"] - 1) <= LEVEL:
                    want = j
                    break
            calm = [j for j in got if 2 * got[j]["sigma"] <= share * peak]
            if want is None and calm:
                raise NotDetermined(f"the thermocouples do not fix a steady heat flux: at the speeds where the noise ({noise.max():.2g} K) is low enough, {100 * abs(got[calm[-1]]['level'] - 1):.0f} % of it is missing from the answer. "
                                    + ("They are too close together" if wall.far is None else "The thermocouple is too deep or the wall is too thick for this burn"))
            if want is None:
                raise NotDetermined(f"the noise of the readings ({noise.max():.2g} K) leaves the heat flux uncertain by more than {100 * share:g} % of its peak at every speed this method can work at. "
                                    + ("The thermocouples are close together: more distance or less noise is needed" if wall.far is None else "A shallower thermocouple or less noise is needed"))
            q, far, hot, left = run(want)
            new = float(np.nanmax(np.abs(q)))
            if want == k or abs(new - peak) < 0.05 * peak:
                k = want
                break
            k, peak = want, new
        r, a = k, got[want]
    else:
        if not 1 <= r <= top:
            raise ValueError(f"the number of future steps must be from 1 to {top}")
        a = answer(grid, wall, (k0, c0), dt, r, lag, noise)
        q, far, hot, left = run(r)
        peak = float(np.nanmax(np.abs(q)))
        if 2 * a["sigma"] > share * peak:
            flags.append(f"NOT CHECKED: 2 sigma of the heat flux is {200 * a['sigma'] / peak:.0f} % of its peak with {r} future steps")
        if not abs(a["level"] - 1) <= LEVEL:
            flags.append(f"NOT CHECKED: {100 * abs(a['level'] - 1):.0f} % of a steady heat flux is missing from the answer with {r} future steps")
    if a["tau"] > (tb[-1] - tb[0]) / 5:
        raise NotDetermined(f"the lowest time constant that these thermocouples resolve is {a['tau']:.3g} s, and the stretch is only {tb[-1] - tb[0]:.3g} s long")
    if any(v is None for v in lag):
        flags.append("NOT CHECKED: the time constant of a junction is not entered, so its own lag adds to the lowest time constant and the peak comes out low")
    rms = np.sqrt(np.nanmean(left ** 2, axis=0))
    if (rms > 5 * noise + 0.5).any():
        s = int(np.argmax(rms / noise))
        flags.append(f"NOT CHECKED: the model misses the reading at {1e3 * depths[s]:g} mm by {rms[s]:.2g} K on average with a noise of {noise[s]:.2g} K, so the wall is not as described")
    if k_range and (np.nanmin(Yb) < k_range[0] - 5 or np.nanmax(hot) > k_range[1] + 5):
        flags.append(f"NOT CHECKED: the wall reaches {np.nanmax(hot):.0f} K, outside the {k_range[0]:.0f} to {k_range[1]:.0f} K of the conductivity data. The end value is used there")
    flags.append("UNVALIDATED: no measured heat flux has been compared with this method here")
    return Result(tb[:len(q)] - dt / 2 + ds / 2, q, a["sigma"], hot, far, left, noise, dt, r, a["tau"], a["shift"], flags)


def simulate(t, flux, depths, wall: Wall, T_start=293.15):
    """Temperatures at `depths` for a flux (W/m2, on the even times t) into a wall that starts at one temperature. For made-up data and for a look at a planned thermocouple."""
    if wall.far is None or wall.thickness is None:
        raise ValueError("the forward problem needs the thickness and the far side of the wall")
    order = np.argsort(depths)
    grid = _Grid([float(depths[i]) for i in order], wall.thickness, wall.radius)
    h, Tc = wall.far if isinstance(wall.far, tuple) else (0.0, 0.0)
    dt, T, out = float(t[1] - t[0]), np.full(len(grid.x), float(T_start)), np.empty((len(t), len(grid.at)))
    b = np.zeros(len(T))
    b[-1] = h * grid.a_end * Tc
    for i in range(len(t)):
        out[i] = T[grid.at]
        b[0] = flux[i]
        A, R = grid.operator(wall.k((T[1:] + T[:-1]) / 2), wall.rho * wall.cp(T), dt, h, SUB)
        T = A @ T + R @ b
    return out[:, np.argsort(order)]


def by_hand(res: Result, t, readings, depths, wall: Wall):
    """The flux at the calmest time of the burn from the readings alone, by a formula for a slowly warming flat wall: dict(quantity, sim, hand, ratio, method) or None.
    Two thermocouples: conduction between them and the heat that the wall up to their middle takes up. One: the heat the whole wall takes up, or the drop to the coolant."""
    good = np.isfinite(res.q)
    if good.sum() < 20:
        return None
    o = np.argsort(depths)
    d = np.array([depths[i] for i in o])
    y = np.array([np.interp(res.t, t, np.asarray(readings[i], float)) for i in o])
    w = max(5, len(res.t) // 20)
    box = np.ones(w) / w
    y = np.array([np.convolve(v, box, "same") for v in y])
    q = np.convolve(res.q, box, "same")
    rate = np.gradient(y[0], res.dt)
    ok = (q > 0.5 * np.nanmax(q))
    ok[:w] = ok[-w:] = False
    if not ok.any():
        return None
    change = np.abs(np.gradient(q, res.dt)) / np.nanmax(q) + np.abs(np.gradient(rate, res.dt)) / (np.abs(rate).max() + 1e-12)
    i = int(np.nonzero(ok)[0][np.argmin(change[ok])])
    k = lambda T: float(wall.k(np.array([T]))[0])                                                                      # noqa: E731
    c = wall.rho * float(wall.cp(np.array([y[0, i]]))[0])
    grow = (lambda x: 1 + x / wall.radius) if wall.radius else (lambda x: 1.0)
    if len(d) > 1:
        m = (d[0] + d[-1]) / 2
        hand = k(y[[0, -1], i].mean()) * (y[0, i] - y[-1, i]) / (d[-1] - d[0]) * grow(m) + c * m * grow(m / 2) * rate[i]
        how = "conductivity times the gradient between the thermocouples, and the heat taken up ahead of their middle"
    elif wall.far == "insulated":
        hand, how = c * wall.thickness * grow(wall.thickness / 2) * rate[i], "density, specific heat, thickness and the warming rate"
    else:
        h, Tc = wall.far
        L = wall.thickness - d[0]
        T_far, flow = Tc, 0.0
        for _ in range(6):                                          # the conductivity belongs to the middle of the wall that is left
            flow = (y[0, i] - Tc) / (1 / (h * grow(wall.thickness)) + L / (k((y[0, i] + T_far) / 2) * grow(d[0] + L / 2)))
            T_far = Tc + flow / (h * grow(wall.thickness))
        hand = flow + c * d[0] * rate[i]
        how = "the drop from the thermocouple to the coolant over the two resistances, and the heat taken up ahead of it"
    return dict(quantity=f"Heat flux at {res.t[i]:.2f} s", sim=float(q[i]), hand=float(hand), ratio=float(hand / q[i]), method=how)
