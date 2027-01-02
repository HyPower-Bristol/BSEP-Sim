# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hot-wall temperature from 2-D conduction in the wall section, beside the 1-D wall of the march (docs/models/heat-wall-section.md). SI units.

The march takes one temperature across the liner's cold face and a 1-D fin. In the section the heat that enters over the rib has to travel sideways to reach
the channel, so the hot face is hotter than the march says. This module solves the section at stations of a finished march with that march's own gas side
q(x, T), coolant coefficient and coolant temperature. Nothing is fitted.

Half cell normal to the channel, solved in ring coordinates: y is the distance from the hot face, x the arc at the radius r + t of the channel floor, and
lengths across the section are J dx with J = (r + y)/(r + t). The cell is a sector of the wall, 0 <= x <= p/2:
    liner     0 <= y <= t         the hot face is J(0) times the pitch wide, the area the chamber wall has
    rib       t <= y <= t + h     outside a channel with parallel walls that is w wide along the floor
    closeout  above, channel side cooled, outer face insulated
Bilinear elements on a structured mesh, conductivity k(T), gas side linearised about the last temperature (Newton).

`judge` holds the hot wall to a limit: the march plus an estimate of what it leaves out at every station (`strip_gap`, two strips by hand), and the section
where that sum is above the limit. A march that is over the limit already fails: the section is then solved only where the march and where the sum are highest, and the hotter
of march and section is the value that is shown.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
from scipy.linalg import solve_banded
from scipy.sparse import coo_matrix


# K, how much hotter than the 1-D march the 2-D section is at the hottest point of the wall in the public designs (tests/test_heat_wall_section.py): the demo
# engine and the largest one. Another design can differ by more, so ONE_D_LOW is only the least gap that `judge` allows for
ONE_D_LOW_DEMO, ONE_D_LOW = 28.0, 80.0
ONE_D_HIGH = 17.0                       # K, the other way round on the LOX/RP-1 example, where the march is hotter
ESTIMATE_ERROR = 100.0          # K, distance to the limit within which every station is solved: strip_gap read up to 58 K low on random walls (docs/models/heat-wall-section.md)
ONE_D_NOTE = (f"one-dimensional value, can read low: the heat that spreads sideways in the wall is left out. That is {ONE_D_LOW_DEMO:.0f} K at the hottest point of the demo engine and more "
              f"with wide ribs or a thin wall. Each station is judged with an estimate for it of at least {ONE_D_LOW:.0f} K, and by the 2-D section where that would pass the limit")
ONE_D_FLAG = f"HOT WALL: {ONE_D_NOTE}. screens.wall_section gives the 2-D value of the whole wall"


NX, NL, NR, NC = 12, 12, 20, 6          # elements: across half a channel and half a rib each, through the liner, along the rib, through the closeout
_G = 1.0 / np.sqrt(3.0)
_GP = [(a, b) for a in (-_G, _G) for b in (-_G, _G)]


def _graded(n):
    """0 to 1 with elements shrinking towards 1 (the channel corner)."""
    return np.sin(0.5 * np.pi * np.linspace(0.0, 1.0, n + 1))


def mesh(w, p, t, h, closeout, r, planar=False, nx=NX, nl=NL, nr=NR, nc=NC):
    """Nodes (N, 2), quads (E, 4) and edge lists: hot, cooled. w: channel width, p: pitch at the channel floor, both normal to the channel."""
    if not (0 < w < p and t > 0 and h > 0 and closeout >= 0):
        raise ValueError("wall section: needs 0 < channel width < pitch, and a liner thickness and channel height above 0")
    a = 0.5 * w * _graded(nx)
    s = 1.0 - _graded(nx)[::-1]                                              # 0 to 1 across the rib, fine at the channel wall
    ys = [t * _graded(nl), t + h * 0.5 * (1.0 - np.cos(np.pi * np.linspace(0, 1, nr + 1)))[1:]]
    if closeout:
        ys.append(t + h + closeout * (1.0 - _graded(nc)[::-1])[1:])
    ys = np.concatenate(ys)
    ncol, nrow = 2 * nx + 1, len(ys)
    X, Y = np.empty((nrow, ncol)), np.repeat(ys[:, None], ncol, 1)
    for j, y in enumerate(ys):
        c = 0.5 * w if planar else (r + t) * np.arcsin(np.sin(0.5 * w / (r + t)) * (r + t) / (r + max(y, t)))          # channel wall: w along the arc of the floor, then parallel
        X[j, :nx + 1] = a * c / (0.5 * w)
        X[j, nx:] = c + s * (0.5 * p - c)
    idx = np.arange(nrow * ncol).reshape(nrow, ncol)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1)
    keep = np.ones(q.shape[:2], bool)
    keep[nl:nl + nr, :nx] = False                                            # the channel
    quads = q[keep]
    cool = [np.stack([idx[nl, :nx], idx[nl, 1:nx + 1]], -1), np.stack([idx[nl:nl + nr, nx], idx[nl + 1:nl + nr + 1, nx]], -1)]
    if closeout:
        cool.append(np.stack([idx[nl + nr, :nx], idx[nl + nr, 1:nx + 1]], -1))
    hot = np.stack([idx[0, :-1], idx[0, 1:]], -1)
    used = np.unique(quads)
    new = np.full(idx.size, -1)
    new[used] = np.arange(len(used))
    return np.column_stack([X.ravel(), Y.ravel()])[used], new[quads], new[hot], new[np.concatenate(cool)]


def _cubic(f, step=25.0):
    """f(T) from a cubic through four points of a lattice of step K, each point computed once. f is used as it is where a lattice point is outside its range."""
    seen = {}

    def at(i):
        if i not in seen:
            seen[i] = f(i * step)
        return seen[i]

    def g(T):
        i = int(T // step)
        u = T / step - i
        try:
            a, b, c, d = at(i - 1), at(i), at(i + 1), at(i + 2)
        except (ValueError, ArithmeticError):
            return f(T)
        return (-u * (u - 1) * (u - 2) * a + 3 * (u + 1) * (u - 1) * (u - 2) * b - 3 * (u + 1) * u * (u - 2) * c + (u + 1) * u * (u - 1) * d) / 6.0

    return g


def solve(gas_q, k_of_T, h_c, T_b, w, p, t, h, closeout, r, T_guess, planar=False, tol=1e-3, psi=1.0, lid=None, start=None, **n):
    """dict(T_max, T_channel, T_rib, T_mean on the hot face, q_mean on the hot face, Q per length of channel (whole cell), T_floor mean, nodes, T, balance).

    gas_q(T) -> heat flux at the hot face, k_of_T(T) -> conductivity. psi: factor on h_c at the channel floor of a curved channel, lid on the closeout face, 1/psi unless given. Boiling raises
    psi and leaves lid alone, because the closeout is cold
    (bsep_sim.heat.curvature)."""
    P, el, hot, cool = mesh(w, p, t, h, closeout, r, planar, **n)
    N = len(P)
    xy = P[el]
    ring = (lambda y: np.ones_like(y)) if planar else (lambda y: (r + y) / (r + t))
    parts = []
    for xi, et in _GP:
        dN = 0.25 * np.array([[-(1 - et), 1 - et, 1 + et, -(1 + et)], [-(1 - xi), -(1 + xi), 1 + xi, 1 - xi]])
        sh = 0.25 * np.array([(1 - xi) * (1 - et), (1 + xi) * (1 - et), (1 + xi) * (1 + et), (1 - xi) * (1 + et)])
        J = np.einsum("ai,eib->eab", dN, xy)
        det = J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0]
        B = np.linalg.solve(J, np.broadcast_to(dN, (len(el), 2, 4)))
        jac = ring(xy[:, :, 1] @ sh)
        W = np.stack([1.0 / jac, jac], 1)                                    # across, along the radius
        parts.append((sh, det[:, None, None] * np.einsum("eai,ea,eaj->eij", B, W, B)))
    ii, jj = np.repeat(el, 4, 1).ravel(), np.tile(el, (1, 4)).ravel()
    M2 = np.array([[2.0, 1.0], [1.0, 2.0]]) / 6.0

    def edge_mass(e, f=1.0):
        d = P[e[:, 1]] - P[e[:, 0]]
        L = np.hypot(d[:, 0] * ring(P[e, 1].mean(1)), d[:, 1]) * f
        return coo_matrix(((L[:, None, None] * M2).ravel(), (np.repeat(e, 2, 1).ravel(), np.tile(e, (1, 2)).ravel())), (N, N)).tocsr()
    y = P[cool, 1].mean(1)
    Kc, Mh = h_c * edge_mass(cool, np.where(np.abs(y - t) < 1e-12, psi, np.where(np.abs(y - t - h) < 1e-12, 1.0 / psi if lid is None else lid, 1.0))), edge_mass(hot)
    nh = np.unique(hot)
    # The mesh is numbered row by row, so the matrix is a narrow band. Filling the band and using the band solver is several times faster than a sparse solve.
    bw = int(np.abs(ii - jj).max())
    size, at = (2 * bw + 1) * N, (bw + ii - jj) * N + jj

    def band(m):
        m = m.tocoo()
        return np.bincount((bw + m.row - m.col) * N + m.col, m.data, size).reshape(-1, N)
    Kc_band, Mh_band = band(Kc), band(Mh)
    T = np.full(N, 0.5 * (T_guess + T_b))
    T[nh] = T_guess
    if start is not None and len(start) == N:                                # the solution of a section beside this one, on a mesh of the same kind
        T = np.array(start, float)
    for flux in (_cubic(gas_q), gas_q):          # the gas side can be slow (a root find per call), so interpolate it, and use it in full if that missed
        for it in range(60):
            kq = [k_of_T_vec(k_of_T, T[el] @ sh) for sh, _ in parts]
            Ke = sum(k[:, None, None] * m for k, (_, m) in zip(kq, parts))
            q, dq = np.zeros(N), np.zeros(N)
            for i in nh:
                a, b = flux(T[i]), flux(T[i] + 1.0)
                q[i], dq[i] = a, min(b - a, 0.0)
            A = np.bincount(at, Ke.ravel(), size).reshape(-1, N) + Kc_band - Mh_band * dq          # dq scales the columns
            F = Mh @ (q - dq * T) + Kc @ np.full(N, T_b)
            Tn = solve_banded((bw, bw), A, F, overwrite_ab=True, check_finite=False)
            d = float(np.max(np.abs(Tn - T)))
            T = Tn
            if d < tol:
                break
        else:
            raise RuntimeError(f"wall section: no steady temperature after 60 iterations (last change {d:.2g} K)")
        q = np.zeros(N)
        q[nh] = [gas_q(T[i]) for i in nh]
        if flux is gas_q or np.allclose([flux(T[i]) for i in nh], q[nh], rtol=1e-6, atol=1.0):
            break
    Qin = float((Mh @ q).sum())
    Qout = float((Kc @ (T - T_b)).sum())
    x = P[nh, 0]
    o = np.argsort(x)
    Th, x = T[nh][o], x[o]
    f = np.unique(cool[:n.get("nx", NX)])
    return dict(T_max=float(Th.max()), T_channel=float(Th[0]), T_rib=float(Th[-1]), T_mean=float(np.trapezoid(Th, x) / x[-1]), q_mean=Qin / float(ring(np.zeros(1))[0] * x[-1]), Q=2.0 * Qin,
                T_floor=float(T[f].mean()), T_wet=float(T[np.unique(cool)].max()), nodes=N, T=T, P=P, balance=Qout / Qin - 1.0, iterations=it + 1)


def k_of_T_vec(k, T):
    return k(T) if getattr(k, "takes_arrays", False) else np.array([k(float(v)) for v in T])


class _Table:
    """Conductivity of a liner as a function of an array, from a table of 1 K steps. The liner's count of extrapolated calls is left as it was."""
    takes_arrays = True

    def __init__(self, liner):
        n = liner.extrapolated_calls
        self.T = np.arange(20.0, 4001.0)
        self.k = np.array([liner.conductivity(float(x)) for x in self.T])
        liner.extrapolated_calls = n

    def __call__(self, T):
        return np.interp(T, self.T, self.k)


def _k_table(liner):
    if getattr(liner, "_k_table", None) is None:
        liner._k_table = _Table(liner)
    return liner._k_table


N_STATIONS = 40


def station(res, circuit, x, st, closeout, planar=False, start=None):
    """Section solve at one station of a march. st: the march's sorted arrays of that leg. start: nodal temperatures of a neighbouring station, for speed."""
    ch, r = circuit["channels"], float(res.contour.radius(x))
    w, h, t, _, b, _, _ = ch.section(x, r)
    at = lambda k: float(np.interp(x, st["x"], st[k]))          # noqa: E731
    psi = at("psi_floor") if "psi_floor" in st else 1.0
    return solve(lambda T: res.gas.q(x, T)[0], _k_table(res.liner), at("h_c"), at("T_b"), w, w + b, t, h, closeout, r, at("T_wg"), planar, psi=psi, lid=(at("boil") if "boil" in st else 1.0) / psi, start=start)


def _printed(circuit):
    """Whether the channels of a circuit have a roof or rounded corners."""
    ch = circuit["channels"]
    x = [float(v) for leg in circuit.get("legs", []) for v in leg.arrays()["x"]] or [0.0]
    return bool(ch.fillet or any(any(ch.roof_facets(v)[:2]) for v in x))          # a helix that varies can need a roof away from the throat


def why_not(circuit):
    """Reason a circuit is outside what the section represents, or None."""
    k = circuit["cfg"]
    if k.layout != "single":
        return f"layout {k.layout}: neighbouring channels carry coolant at different temperatures"
    if _printed(circuit):
        return "channels with a roof angle or corner fillets, the section is rectangular"
    return None


# --- the hot wall against a limit ------------------------------------------------------------------------------------

def strip_gap(w, b, t, h, closeout, r, h_c, T_b, T_wg, T_wc, q, k, k_cold, psi=1.0, lid=None):
    """K, estimate of how far the hottest point of the section is above the march, by hand from two strips of half a pitch, one over the channel and one over
    the rib (docs/models/heat-wall-section.md). Arrays or numbers. k: conductivity at the middle of the liner, k_cold at its cold side.

    Channel strip: liner t/(k a) and film 1/(h a) in series, a = w/2. Rib strip: liner t/(k B), then a fin of half width B = b/2 whose side resistance is the
    film and the mean way across the half rib, 1/h + B/(3 k), and which ends in the closeout as a second fin. The strips exchange heat over (a + B)/3 of
    liner. The middle of the rib is above the mean of its strip by B/(6 k depth) times the heat that leaves sideways. The heat flux is the march's,
    although a hotter wall takes in less, so the estimate reads high."""
    a, B, g = w / 2, b / 2, r / (r + t)
    qa, qB = q * g * a, q * g * B
    g_c = 1.0 / (t / (k * a) + 1.0 / (psi * h_c * a))
    R_s = 1.0 / h_c + B / (3.0 * k_cold)
    g_0, th = np.sqrt(k_cold * B / R_s), np.tanh(h / np.sqrt(k_cold * B * R_s))
    if closeout:
        h_t = h_c / psi if lid is None else h_c * lid          # lid: factor of the closeout, as in solve. Boiling raises psi alone
        g_t = np.sqrt(h_t * k_cold * closeout) * np.tanh(a * np.sqrt(h_t / (k_cold * closeout)))
        g_f = g_0 * (g_t + g_0 * th) / (g_0 + g_t * th)
    else:
        g_f = g_0 * th
    g_r = 1.0 / (t / (k * B) + 1.0 / g_f)
    g_s = 3.0 * k * t / (a + B)
    det = (g_c + g_s) * (g_r + g_s) - g_s ** 2
    over_rib, over_channel = ((g_c + g_s) * qB + g_s * qa) / det, (qa * (g_r + g_s) + g_s * qB) / det
    side = g_s * (over_rib - over_channel)
    return T_b + over_rib + side * B / (6.0 * k * t) + (qB - side) * B / (6.0 * k_cold * (t + h)) - T_wg


def closeout_of(cfg):
    s = getattr(cfg, "structures", None)
    return float(s.closeout_thickness) if s is not None and s.closeout_thickness else 0.0


def _march(res, circuit, leg, closeout):
    """Sorted arrays of one leg with the estimated gap of every station."""
    a = leg.arrays()
    o = np.argsort(a["x"])
    st = {k: np.asarray(a[k], float)[o] for k in ("x", "T_wg", "T_wc", "h_c", "T_b", "q", "psi_floor", "boil")}
    r = np.array([float(res.contour.radius(float(x))) for x in st["x"]])
    s = np.array([circuit["channels"].section(float(x), float(v))[:5] for x, v in zip(st["x"], r)])
    k = _k_table(res.liner)
    st["gap"] = np.maximum(ONE_D_LOW, strip_gap(s[:, 0], s[:, 4], s[:, 2], s[:, 1], closeout, r, st["h_c"], st["T_b"], st["T_wg"], st["T_wc"], st["q"],
                                                k(0.5 * (st["T_wg"] + st["T_wc"])), k(st["T_wc"]), st["psi_floor"], st["boil"] / st["psi_floor"]))
    return st


def solved(res, circuit, i, x, st, closeout):
    """The section at one station, kept on the result so that a second limit does not solve it again."""
    kept = res.__dict__.setdefault("_wall_solved", {})
    kept[("circuit", id(circuit))] = circuit          # held, so that a later circuit cannot get the id of one that is gone
    key = (id(circuit), float(x), closeout)
    if key not in kept:
        near = kept.get(("last", id(circuit), closeout))
        try:
            v = station(res, circuit, float(x), st, closeout, start=near)
        except RuntimeError:                                                 # once more from a plain start
            if near is None:
                raise
            v = station(res, circuit, float(x), st, closeout)
        kept[("last", id(circuit), closeout)] = v["T"]
        kept[key] = {k: v[k] for k in ("T_max", "T_channel", "T_rib", "T_mean", "q_mean", "T_wet")}
    return kept[key]


PRINTED = ("The printed shape can run hotter than a rectangle: 20 K on the demo engine with 0.3 mm corners, UNVALIDATED. The page Wall FE of the app solves it")


@dataclass
class Judged:
    """The hot wall of one result against one limit. state: 'above' (the march is above the limit, whatever the section says), 'above in the section', 'clear', 'check' (part of the
    wall comes too close to the limit and could not be solved in 2-D)."""
    limit: float
    state: str
    T_run: float                       # K, hottest of the march
    T_wall: float                      # K, hottest known: the march, or the section where it is hotter
    x_wall_mm: float
    reach: float                       # K, hottest value of march plus estimated gap
    stations: int                      # of the march
    due: int = 0                       # stations whose march plus gap is above the limit
    solved: int = 0                    # stations solved in 2-D
    T_section: float | None = None
    x_section_mm: float | None = None
    x_from_mm: float | None = None     # span of the stations that were due
    x_to_mm: float | None = None
    why: str = ""
    coarse: bool = False               # above the limit with only some of the due stations solved: the verdict holds, its hottest temperature is an estimate
    x_solved_mm: list = field(default_factory=list)
    T_solved: list = field(default_factory=list)
    printed: bool = False              # a channel has a roof or rounded corners, which the estimate and the section do not have

    @property
    def ok(self):
        return not self.state.startswith("above")

    @property
    def open(self):
        return self.state == "check"

    def text(self):
        return self._text() + (f". {PRINTED}" if self.printed and self.state != "above" else "")

    def _text(self):
        if self.state == "above":
            run = f"the run alone gives {self.T_run:.0f} K, above the limit of {self.limit:.0f} K"
            no = f". Not checked in 2-D: {self.why}" if self.why else ""
            if self.T_section is None:
                return f"{run}{no}. The value shown is the one of the run"
            return (f"{run}. The 2-D wall section gives {self.T_section:.0f} K at x = {self.x_section_mm:.0f} mm, solved at {self.solved} station{'s' * (self.solved != 1)}. "
                    f"The value shown is the one of the {'section' if self.T_section > self.T_run else 'run'}, the hotter of the two{no}")
        if not self.due:
            return (f"the run gives {self.T_run:.0f} K and leaves out the heat that spreads sideways in the wall. With an estimate for that at every station, at least {ONE_D_LOW:.0f} K, "
                    f"it reaches {self.reach:.0f} K, more than {ESTIMATE_ERROR:.0f} K under the limit of {self.limit:.0f} K. "
                    f"The 2-D wall section gives {self.T_section:.0f} K at the {'station' if self.solved == 1 else f'{self.solved} stations'} where that is highest" if self.T_section is not None else
                    f"the run gives {self.T_run:.0f} K, and with an estimate for the heat that spreads sideways it reaches {self.reach:.0f} K, more than {ESTIMATE_ERROR:.0f} K under the limit of "
                    f"{self.limit:.0f} K. Not checked in 2-D: {self.why}")
        a, b = f"{self.x_from_mm:.0f}", f"{self.x_to_mm:.0f}"
        where = (f"{self.due} of {self.stations} stations, x = {a if a == b else a + ' to ' + b} mm, {'comes' if self.due == 1 else 'come'} too close to the limit of {self.limit:.0f} K "
                 "for the run alone")
        some = "ESTIMATE from some of the stations: " if self.coarse else ""
        sec = "" if self.T_section is None else (f"{some}The 2-D wall section, solved at {'all' if self.solved >= self.due else self.solved} of them, gives {self.T_section:.0f} K at x = {self.x_section_mm:.0f} mm, "
                                                 f"{'above' if self.T_section > self.limit else 'under'} the limit. The run gives {self.T_run:.0f} K")
        if self.state == "check":
            return f"{where}. Not checked in 2-D: {self.why}" + (f". {sec}" if sec else "")
        return f"{where}. {sec}"

    def summary(self):
        """Keys for a result summary."""
        out = dict(wall_judged_T_max=self.T_wall, wall_judged_x_mm=self.x_wall_mm, wall_judged_limit=self.limit, wall_judged_due=float(self.due),
                   wall_judged_stations=float(self.stations), wall_judged_solved=float(self.solved))
        return dict(out, wall_judged_open=float(self.open), wall_judged_ok=float(self.ok))

    def payload(self):
        return dict(asdict(self), ok=self.ok, open=self.open, note=self.text())


def judge(res, limit, closeout=None, circuits=None, n=None):
    """Hold the hot wall of a finished march to `limit` [K]. Each station gets the estimated gap, never under ONE_D_LOW. The estimate only picks the stations:
    the section is solved at every station whose march plus gap comes within ESTIMATE_ERROR of the limit, and where that is highest if none does. A march above
    the limit is refused whatever the section says, so only its hottest station and the one with the highest march plus gap are solved, for the temperature to show. n: solve
    about n of them first, for sweeps of many designs. A wall that is above the limit at one of those is refused there and marked `coarse`, because its hottest
    point is an estimate. Any other wall is solved at every station that is due, so it is never cleared on some of them. circuits: other marches of the same engine, such as
    a starved channel."""
    clo = closeout_of(res.config) if closeout is None else closeout
    legs = [(i, c, _march(res, c, leg, clo)) for i, c in enumerate(res.circuits if circuits is None else circuits) for leg in c["legs"]]
    i, c, st = max(legs, key=lambda v: v[2]["T_wg"].max())
    T_run, x_run = float(st["T_wg"].max()), 1e3 * float(st["x"][int(np.argmax(st["T_wg"]))])
    out = Judged(float(limit), "clear", T_run, T_run, x_run, max(float((v["T_wg"] + v["gap"]).max()) for _, _, v in legs), sum(len(v["x"]) for _, _, v in legs))
    out.printed = any(_printed(c) for _, c, _ in legs)
    above = bool(T_run > limit)
    due = [] if above else [(i, c, st, np.nonzero(st["T_wg"] + st["gap"] > limit - ESTIMATE_ERROR)[0]) for i, c, st in legs]
    out.due = sum(len(d) for *_, d in due)
    if out.due:
        xs = np.concatenate([st["x"][d] for _, _, st, d in due]) * 1e3
        out.x_from_mm, out.x_to_mm = float(xs.min()), float(xs.max())
    else:                                                                    # the estimate never clears a wall alone. Above the limit the section only says how hot
        due = [(i, c, st, np.unique([int(np.argmax(st["T_wg"] + st["gap"]))] + [int(np.argmax(st["T_wg"]))] * above)) for i, c, st in legs]
    why, hot = [], False

    def solve_at(i, c, st, picks):
        nonlocal hot
        for j in picks:
            x = float(st["x"][j])
            try:
                T = solved(res, c, i, x, st, clo)["T_max"]
            except (RuntimeError, ValueError) as e:
                why.append(f"circuit {i + 1} at x = {x * 1e3:.0f} mm: {e}")
                continue
            hot |= T > limit
            out.x_solved_mm.append(x * 1e3)
            out.T_solved.append(T)

    left = []
    for i, c, st, d in due:
        if not len(d):
            continue
        no = why_not(c)
        if no:
            why.append(f"circuit {i + 1}: {no}")
            continue
        top = st["T_wg"] + st["gap"]
        pick = set(d.tolist()) if n is None or len(d) <= n else set(d[np.unique(np.linspace(0, len(d) - 1, n).round().astype(int))].tolist()) | {int(d[np.argmax(top[d])]), int(d[np.argmax(st["T_wg"][d])])}
        solve_at(i, c, st, sorted(pick))
        left.append((i, c, st, sorted(set(d.tolist()) - pick)))
    out.coarse = hot and any(rest for *_, rest in left)
    if not hot:                                                              # some of the stations cannot clear a wall: the hottest one may lie between them
        for i, c, st, rest in left:
            solve_at(i, c, st, rest)
    out.solved = len(out.T_solved)
    if out.solved:
        j = int(np.argmax(out.T_solved))
        out.T_section, out.x_section_mm = float(out.T_solved[j]), float(out.x_solved_mm[j])
        if out.T_section > T_run:
            out.T_wall, out.x_wall_mm = out.T_section, out.x_section_mm
    out.why = "; ".join(dict.fromkeys(why))
    out.state = "above" if above else "above in the section" if out.T_wall > limit else "check" if why else "clear"          # a wall that cannot be solved is never cleared by the estimate
    return out


def over_march(res, circuit, i, leg, closeout=None, n=None):
    """K, how far the section is above the march at every station of a leg, in the leg's own order and never below 0, or None where the section cannot be solved.
    n: solve only n stations and the hottest one, linear between them."""
    if why_not(circuit):
        return None
    clo = closeout_of(res.config) if closeout is None else closeout
    st = _march(res, circuit, leg, clo)
    pick = sorted(set(np.linspace(0, len(st["x"]) - 1, len(st["x"]) if n is None else min(n, len(st["x"]))).round().astype(int).tolist()) | {int(np.argmax(st["T_wg"]))})
    d = [solved(res, circuit, i, float(st["x"][j]), st, clo)["T_max"] - st["T_wg"][j] for j in pick]
    return np.maximum(np.interp(np.asarray(leg.arrays()["x"], float), st["x"][pick], d), 0.0)


def wet_flux_ratio(res, circuit, i, leg, stations, closeout=None):
    """{station index: heat flux into the coolant at the hottest wetted point of the section over the one of the march, never below 1}, at stations of a leg
    given in the leg's own order. None where the section cannot be solved. The march has one wall temperature around the channel. In the section the corner
    beside a deep rib is up to 14 % hotter above the coolant (docs/models/heat-wall-section.md), and burn-out starts at the hottest point."""
    if why_not(circuit):
        return None
    clo = closeout_of(res.config) if closeout is None else closeout
    a = leg.arrays()
    o = np.argsort(a["x"])
    st = {k: np.asarray(a[k], float)[o] for k in ("x", "T_wg", "h_c", "T_b", "psi_floor", "boil")}
    out = {}
    for j in stations:
        try:
            T = solved(res, circuit, i, float(a["x"][j]), st, clo)["T_wet"]
        except (RuntimeError, ValueError):
            return None
        out[int(j)] = max(1.0, float((T - a["T_b"][j]) / max(a["T_wc"][j] - a["T_b"][j], 1e-9)))
    return out


def wet_wall(res, closeout=None):
    """(hottest coolant-side wall of a finished march [K], why part of it is not known): the section at every station, since the corner beside a rib is hotter than the
    one temperature of the march. A circuit that the section cannot solve keeps the temperature of the march, which can only read low."""
    T, why = 0.0, []
    for i, c in enumerate(res.circuits):
        for leg in c["legs"]:
            a = leg.arrays()
            wet = wet_flux_ratio(res, c, i, leg, range(len(a["x"])), closeout=closeout)
            if wet is None:
                why.append(f"circuit {i + 1}: {why_not(c) or 'the 2-D wall section has no solution at some stations'}")
            T = max([T, float(a["T_wc"].max())] + [float(a["T_b"][k] + r * (a["T_wc"][k] - a["T_b"][k])) for k, r in (wet or {}).items()])
    return T, "; ".join(dict.fromkeys(why))


def record(res, j, limit_is=""):
    """Put a judgement on a result: summary keys wall_judged_*, and its sentence in place of the general note about the 1-D wall. limit_is: what the limit is."""
    res.wall_judged = j
    res.summary.update(j.summary())
    res.flags[:] = [f for f in res.flags if not f.startswith("HOT WALL:")] + ["HOT WALL: " + j.text() + (f". The limit is {limit_is}" if limit_is else "")]
    return j


def run(res, n=N_STATIONS):
    """2-D hot-wall temperature along each circuit of a finished march: res.wall_section, summary keys wall2d_*, one flag. The march is not changed."""
    closeout = closeout_of(res.config)
    rows, skipped = [], []
    for i, c in enumerate(res.circuits):
        why = why_not(c)
        if why:
            skipped.append(f"circuit {i + 1}: {why}")
            continue
        a = c["legs"][0].arrays()
        o = np.argsort(a["x"])
        st = {k: a[k][o] for k in ("x", "T_wg", "h_c", "T_b", "q", "psi_floor", "boil")}
        hot = float(st["x"][int(np.argmax(st["T_wg"]))])
        for x in sorted(set(np.linspace(st["x"][0], st["x"][-1], n)) | {hot}):
            v = station(res, c, float(x), st, closeout)
            rows.append(dict(circuit=i, x=float(x), T_march=float(np.interp(x, st["x"], st["T_wg"])), T_max=v["T_max"], T_channel=v["T_channel"], T_rib=v["T_rib"],
                             q_march=float(np.interp(x, st["x"], st["q"])), q_mean=v["q_mean"], r=float(res.contour.radius(x))))
    if skipped:
        res.flags.append("WALL SECTION: NOT CHECKED for " + "; ".join(skipped))
    if not rows:
        return None
    A = {k: np.array([r[k] for r in rows]) for k in rows[0]}
    d = A["T_max"] - A["T_march"]
    h, p, m = int(np.argmax(A["T_march"])), int(np.argmax(A["T_max"])), int(np.argmax(d))
    heat = [sum(np.trapezoid(A[k][A["circuit"] == i] * A["r"][A["circuit"] == i], A["x"][A["circuit"] == i]) for i in set(A["circuit"])) for k in ("q_mean", "q_march")]
    if not skipped:
        res.flags[:] = [f for f in res.flags if f != ONE_D_FLAG]
    res.wall_section = dict(A, over_march=d, closeout=closeout)
    res.summary.update(wall2d_T_wg_max=float(A["T_max"][p]), wall2d_x_mm=float(A["x"][p] * 1e3), wall2d_over_march_at_hottest=float(d[h]), wall2d_over_march_max=float(d[m]),
                       wall2d_over_march_max_x_mm=float(A["x"][m] * 1e3), wall2d_heat_change=float(heat[0] / heat[1] - 1.0))
    res.flags.append(f"WALL SECTION: 2-D conduction gives a hot wall of {A['T_max'][p]:.0f} K at x = {A['x'][p] * 1e3:.0f} mm, against {A['T_march'][h]:.0f} K from the 1-D march. At the march's "
                     f"hottest point the difference is {d[h]:+.0f} K, and the largest one is {d[m]:+.0f} K at x = {A['x'][m] * 1e3:.0f} mm. The march, its heat and its limits are unchanged"
                     + ("" if closeout else ". No closeout thickness is given, so the rib tip is taken as insulated, the hotter case"))
    return res.wall_section
