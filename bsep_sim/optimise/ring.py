# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shape of a ring inlet manifold that feeds the channels evenly, found with the 1-D network (bsep_sim.heat.manifold).

Free: number of ports and header side. The inner wall of the ring, the channels, the flow and the jacket pressure drop stay as
they are. The first port goes midway between two channels, which is the more even position in the model. Two goals:

  even    the smallest difference between channel flows, in a ring no larger than the volume limit
  small   the smallest ring whose flows differ by no more than the spread limit

Every limit defaults to the value of the starting ring, so the answer is never worse than the start in the model. Each design
is run at both tee momentum bounds (gamma 0 and 1) and the worse value counts. The spread is (highest - lowest) / mean flow.

The model leaves out the port jet, which the 3-D runs show to set most of the unevenness of the demo engine's ring
(docs/verification/manifold-cfd-results.md). compare_cfd() therefore puts 3-D runs of both rings beside the 1-D answer.
"""
from __future__ import annotations

import math
from dataclasses import asdict, replace

from scipy.optimize import brentq

from bsep_sim.cfd import manifold_case as mc
from bsep_sim.heat.regen import colebrook

GOALS = ("even", "small")
PASS, FAIL, NOT_CHECKED = "pass", "fail", "NOT CHECKED"
SIDE_MAX = 3.0                  # largest header side searched, over the starting side
MAX_PORTS = 12


def resize(c, side=None, ports=None, port_deg=None):
    """The same ring with another header side, port count or first port angle. The inner wall stays where it is, the ports are as
    wide as the header, and their length stays the same."""
    side = c.side if side is None else side
    return replace(c, side=side, r_c=c.r_c + (side - c.side) / 2, ports=c.ports if ports is None else ports,
                   port_deg=c.port_deg if port_deg is None else port_deg)


def measure(c):
    """1-D result of one ring: the worse of the two momentum bounds for each quantity. Pressures in Pa above the channel exits."""
    rows = mc.predict(c)
    return dict(ports=c.ports, port_deg=c.port_deg, side=c.side, volume=c.volume, outer_radius=c.r_c + c.side / 2,
                spread=max(r["max_over_mean"] - r["min_over_mean"] for r in rows), lowest=min(r["min_over_mean"] for r in rows),
                highest=max(r["max_over_mean"] for r in rows), port_total=max(r["port_total"] for r in rows),
                by_gamma=[dict(gamma=r["gamma"], spread=r["max_over_mean"] - r["min_over_mean"], lowest=r["min_over_mean"],
                               port_total=r["port_total"]) for r in rows])


def hand_spread(c, gamma):
    """Spread by hand, or None when the ports do not sit midway between channels with the same number of channels on each side.

    One arm of the ring runs from a port to the point halfway to the next one and feeds M = n / (2 ports) channels in turn. Equal
    channel flows make its velocity fall from u0 in M equal steps. From the first channel to the last the static pressure rises by
    rho u0^2 (1 - gamma/2) (1 - 1/M), the sum of the tee momentum balances, and falls by friction in the M - 1 lengths between them,
    f l/D (rho u0^2 / 2) (M - 1)(2M - 1) / (6M). The channel drop goes as the flow squared, so the flow changes by half the relative
    change of pressure."""
    if c.n % (2 * c.ports) or abs((c.port_deg * c.n / 180.0) % 2 - 1) > 1e-6:
        return None
    M = c.n // (2 * c.ports)
    u0 = c.mdot / (2 * c.ports * c.rho * c.side ** 2)
    head = c.rho * u0 ** 2
    rise = head * (1 - gamma / 2) * (1 - 1 / M)
    f = colebrook(c.rho * u0 * c.side / c.mu, 0.0)
    drop = f * (2 * math.pi * c.r_c / c.n) / c.side * head / 2 * (M - 1) * (2 * M - 1) / (6 * M)
    m0 = c.mdot / c.n
    return abs(rise - drop) / (2 * (c.porous_dp(m0) + c.friction_dp(m0) + 1.5 * c.q_stub))


def optimise(c0, goal="even", ports=(1, 2), volume_max=None, spread_max=None, port_total_max=None, side_max=None):
    """Best ring for `goal` over the port counts allowed. Returns the start, the best design of every port count with the limit
    that stops it, the chosen one, and the checks. SI units. ValueError when no design meets the limits."""
    if goal not in GOALS:
        raise ValueError(f"goal must be one of {', '.join(GOALS)}")
    ports = sorted(set(ports))
    if not ports or any(int(p) != p or not 1 <= p <= MAX_PORTS for p in ports):
        raise ValueError(f"ports must be whole numbers from 1 to {MAX_PORTS}")
    for name, v in (("volume_max", volume_max), ("spread_max", spread_max), ("port_total_max", port_total_max), ("side_max", side_max)):
        if v is not None and not v > 0:
            raise ValueError(f"{name} must be positive")
    start = measure(c0)
    lim = dict(volume=volume_max or start["volume"], port_total=port_total_max or start["port_total"])
    if goal == "small" or spread_max:
        lim["spread"] = spread_max or start["spread"]
    lo, hi = 1.05 * c0.h, side_max or SIDE_MAX * c0.side
    if hi <= lo:
        raise ValueError("the largest header side allowed is not larger than the channel height")
    rows = [_try(c0, goal, int(p), lim, lo, hi) for p in ports]
    good = [r for r in rows if r["feasible"]]
    if not good:
        raise ValueError("no ring meets the limits: " + ", ".join(f"{r['ports']} port(s) {r['reason']}" for r in rows))
    key = "spread" if goal == "even" else "volume"
    best = min(good, key=lambda r: r[key])
    ring = resize(c0, best["side"], best["ports"], best["port_deg"])
    return dict(goal=goal, limits=lim, start=start, designs=rows, best=best, ring=asdict(ring), start_ring=asdict(c0),
                change={k: best[k] / start[k] - 1 for k in ("spread", "volume", "port_total", "outer_radius")},
                checks=[_hand_check("start", c0, start), _hand_check("chosen", ring, best),
                        dict(name="3-D flow of both rings", status=NOT_CHECKED, detail="run both rings as CFD cases on two meshes, then compare them")])


def _try(c0, *a):
    try:
        return _best(c0, *a)
    except RuntimeError as e:           # the network solver: a nearly still ring segment sits on the jump of the friction law at Re 2300
        return dict(ports=a[1], feasible=False, reason=f"has no converged 1-D answer ({str(e).splitlines()[0]})")


def _best(c0, goal, ports, lim, lo, hi):
    def ring(side):
        return resize(c0, side, ports, 180.0 / c0.n)

    def over(side):
        """How far the ring is outside the limits that a larger header helps, as a fraction. Below 0 is inside."""
        m = measure(ring(side))
        return max(m[k] / v - 1 for k, v in lim.items() if k != "volume")

    out = dict(ports=ports, feasible=False)
    if ports * 2 * c0._half(ring(lo).r_c + lo / 2, lo) >= 2 * math.pi:
        return dict(out, reason="the ports do not fit round the ring")
    fits = lambda s: ports * 2 * c0._half(ring(s).r_c + s / 2, s) < 2 * math.pi  # noqa: E731
    while not fits(hi):
        hi *= 0.95
    top, stop = hi, "largest header side"
    if ring(hi).volume > lim["volume"]:
        if ring(lo).volume > lim["volume"]:
            return dict(out, reason="the smallest header is over the volume limit")
        top, stop = brentq(lambda s: ring(s).volume / lim["volume"] - 1, lo, hi, xtol=1e-9), "volume"
    if over(top) > 1e-6:
        return dict(out, reason="misses the evenness or pressure limit at the largest size allowed")
    if goal == "even" or over(top) > -1e-6:         # the second: already on the limit at the largest size
        side = top
    elif over(lo) <= 0:
        side, stop = lo, "channel height"
    else:
        side = brentq(over, lo, top, xtol=1e-9)
        m = measure(ring(side))
        stop = min((k for k in lim if k != "volume"), key=lambda k: abs(m[k] / lim[k] - 1)).replace("port_total", "port pressure")
    return dict(out, feasible=True, reason="", held_by=stop, **{k: v for k, v in measure(ring(side)).items() if k != "ports"})


def _hand_check(which, c, m, limit=0.05):
    name = f"Hand calculation of the spread, {which} ring"
    rows = []
    for g in m["by_gamma"]:
        h = hand_spread(c, g["gamma"])
        if h is None:
            return dict(name=name, status=NOT_CHECKED, detail="the hand calculation needs ports midway between channels, with equal arms")
        rows.append(dict(gamma=g["gamma"], hand=h, model=g["spread"], ratio=h / g["spread"]))
    ok = all(abs(r["ratio"] - 1) <= limit for r in rows)
    return dict(name=name, status=PASS if ok else FAIL, rows=rows, limit=limit,
                detail=", ".join(f"gamma {r['gamma']:g}: {r['hand']:.3%} by hand, {r['model']:.3%} in the model" for r in rows))


def curve(c0, ports=(1, 2), points=25, side_max=None):
    """Volume, spread and port pressure against the header side for each port count, for a plot."""
    lo, hi = 1.05 * c0.h, side_max or 1.5 * c0.side
    out = []
    for p in sorted(set(ports)):
        for i in range(points):
            c = resize(c0, lo + (hi - lo) * i / (points - 1), p, 180.0 / c0.n)
            try:
                m = measure(c)
            except (RuntimeError, ValueError):          # a header so small that the network has no solution
                continue
            out.append({k: m[k] for k in ("ports", "side", "volume", "spread", "lowest", "port_total")})
    return out


# ---------------------------------------------------------------- 3-D check

MESHES = ("coarse", "medium")


def compare_cfd(start, chosen, goal="even"):
    """3-D runs of the starting and the chosen ring, each as {"coarse": result, "medium": result} from manifold_case.read.

    The mesh difference is the largest change of a quantity between the two meshes of either ring. Goal "even": the gain in evenness is
    reported only when it is larger than the mesh difference on each mesh. Goal "small": the volume saved is reported only when the
    spread and the port pressure are no higher than those of the starting ring, within the mesh difference, on each mesh.
    A run that is missing or did not settle makes the answer NOT CHECKED."""
    if goal not in GOALS:
        raise ValueError(f"goal must be one of {', '.join(GOALS)}")
    runs = {f"{who} ring, {mesh} mesh": (d or {}).get(mesh) for who, d in (("starting", start), ("chosen", chosen)) for mesh in MESHES}
    missing = [k for k, r in runs.items() if not r]
    if missing:
        return dict(status=NOT_CHECKED, detail="no run of the " + ", ".join(missing), gain=None)
    moving = [k for k, r in runs.items() if not r.get("flow_settled")]
    if moving:
        return dict(status=NOT_CHECKED, detail="not settled: " + ", ".join(moving), gain=None)
    out = {}
    for name, fn in (("spread", lambda r: r["max_over_mean"] - r["min_over_mean"]), ("port_total", lambda r: r["port_total"])):
        s, b = ({m: fn(d[m]) for m in MESHES} for d in (start, chosen))
        out[name] = dict(start=s, chosen=b, less={m: s[m] - b[m] for m in MESHES}, mesh_difference=max(abs(d["coarse"] - d["medium"]) for d in (s, b)))
        out[name]["gain_shown"] = min(out[name]["less"].values()) > out[name]["mesh_difference"]
        out[name]["no_worse"] = min(out[name]["less"].values()) >= -out[name]["mesh_difference"]
    ok = out["spread"]["gain_shown"] if goal == "even" else out["spread"]["no_worse"] and out["port_total"]["no_worse"]
    v = out["spread"]
    detail = (f"spread {v['start']['medium']:.2%} to {v['chosen']['medium']:.2%} on the medium mesh, {v['start']['coarse']:.2%} to "
              f"{v['chosen']['coarse']:.2%} on the coarse one, mesh difference {v['mesh_difference']:.2%}")
    return dict(status=PASS if ok else FAIL, goal=goal, detail=detail, gain=v["less"] if v["gain_shown"] else None, **out)
