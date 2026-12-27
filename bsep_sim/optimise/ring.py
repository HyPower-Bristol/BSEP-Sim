# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shape of a ring inlet manifold that feeds the channels evenly, found with the 1-D network (bsep_sim.heat.manifold).

Free: number of ports and header side. The inner wall of the ring, the channels, the flow and the jacket pressure drop stay as
they are. The first port goes midway between two channels, which is the more even position in the model. Two goals:

  even    the smallest difference between channel flows, in a ring no larger than the volume limit
  small   the smallest ring whose flows differ by no more than the spread limit

Every limit defaults to the value of the starting ring, so the answer is never worse than the start in the model. The side of the
small ring is rounded up to 0.05 mm. Each design
is run at both tee momentum bounds (gamma 0 and 1) and the worse value counts. The spread is (highest - lowest) / mean flow.

The pressure along the outlet ring adds to or cancels the pressure along the inlet ring, so an inlet ring that is even by itself
can be the worse one for the engine. When the outlet ring is known, the channel flows are those of both rings together, with the
outlet ring held.

The model leaves out the port jet, which the 3-D runs show to set most of the unevenness of the demo engine's ring
(docs/verification/manifold-cfd-results.md). compare_cfd() therefore puts 3-D runs of both rings beside the 1-D answer.
"""
from __future__ import annotations

import math
from dataclasses import asdict, replace

import numpy as np
from scipy.optimize import brentq, minimize_scalar

from bsep_sim.cfd import manifold_case as mc
from bsep_sim.heat import manifold as mf
from bsep_sim.heat.regen import colebrook

GOALS = ("even", "small")
PASS, FAIL, NOT_CHECKED = "pass", "fail", "NOT CHECKED"
CFD_CHECK = "3-D flow of the starting and the chosen inlet ring"
STEP = 0.05e-3                  # goal small: the header side is rounded up to this, m
SCAN = 25                       # header sides tried before the search closes in
SIDE_MAX = 3.0                  # largest header side searched, over the starting side
MAX_PORTS = 12


def resize(c, side=None, ports=None, port_deg=None):
    """The same ring with another header side, port count or first port angle. The inner wall stays where it is, the ports are as
    wide as the header, and their length stays the same."""
    side = c.side if side is None else side
    return replace(c, side=side, r_c=c.r_c + (side - c.side) / 2, ports=c.ports if ports is None else ports,
                   port_deg=c.port_deg if port_deg is None else port_deg)


def measure(c, outlet=None):
    """1-D result of one ring: the worse of the two momentum bounds for each quantity. Pressures in Pa above the channel exits, or
    above the port of the outlet ring when there is one. `outlet`: the arguments of heat.manifold.Ring without gamma."""
    rows = mc.predict(c) if outlet is None else [_both(c, outlet, g) for g in (0.0, 1.0)]
    return dict(ports=c.ports, port_deg=c.port_deg, side=c.side, volume=c.volume, outer_radius=c.r_c + c.side / 2,
                spread=max(r["max_over_mean"] - r["min_over_mean"] for r in rows), lowest=min(r["min_over_mean"] for r in rows),
                highest=max(r["max_over_mean"] for r in rows), port_total=max(r["port_total"] for r in rows),
                by_gamma=[dict(gamma=r["gamma"], spread=r["max_over_mean"] - r["min_over_mean"], lowest=r["min_over_mean"],
                               port_total=r["port_total"]) for r in rows])


def _both(c, outlet, gamma):
    m0 = c.mdot / c.n
    inlet = mf.Ring(area=c.side ** 2, dh=c.side, radius=c.r_c, rho=c.rho, mu=c.mu, n_ports=c.ports, gamma=gamma,
                    port_offset=math.radians(c.port_deg))
    out = mf.Ring(gamma=gamma, **outlet)
    r = mf.distribute(c.n, c.mdot, inlet, out, lambda m: c.porous_dp(m) + c.friction_dp(m), c.a_stub, c.rho, 0.5, 1.0)
    if r.flags:
        raise RuntimeError("; ".join(r.flags))
    po, ports = mf._walk(out, c.n, -r.m, c.mdot / out.n_ports, False)
    level = float((po - ports.mean() - r.p_out).mean())             # inlet port static above outlet port static
    return dict(gamma=gamma, min_over_mean=float(r.m.min() / m0), max_over_mean=float(r.m.max() / m0), port_total=level + c.q_port)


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


def optimise(c0, goal="even", ports=(1, 2), volume_max=None, spread_max=None, port_total_max=None, side_max=None, outlet=None, ports_out=None):
    """Best ring for `goal` over the port counts allowed, and over `ports_out` for the outlet ring when its port count is free. Returns
    the start, the best design of every port count, the chosen one, and the checks. When nothing beats the starting ring, the
    starting ring is chosen. SI units. ValueError when no design meets the limits."""
    if goal not in GOALS:
        raise ValueError(f"goal must be one of {', '.join(GOALS)}")
    ports = sorted(set(ports))
    if ports_out and outlet is None:
        raise ValueError("the outlet ring is not known, so its ports cannot be chosen")
    outs = [outlet] if not ports_out else [dict(outlet, n_ports=int(p)) for p in sorted(set(ports_out))]
    if not ports or any(int(p) != p or not 1 <= p <= MAX_PORTS for p in [*ports, *(ports_out or [])]):
        raise ValueError(f"ports must be whole numbers from 1 to {MAX_PORTS}")
    for name, v in (("volume_max", volume_max), ("spread_max", spread_max), ("port_total_max", port_total_max), ("side_max", side_max)):
        if v is not None and not v > 0:
            raise ValueError(f"{name} must be positive")
    start = measure(c0, outlet)
    lim = dict(volume=volume_max or start["volume"], port_total=port_total_max or start["port_total"])
    if goal == "small" or spread_max:
        lim["spread"] = spread_max or start["spread"]
    lo, hi = 1.05 * c0.h, side_max or SIDE_MAX * c0.side
    if hi <= lo:
        raise ValueError("the largest header side allowed is not larger than the channel height")
    rows = [_best(c0, goal, int(p), lim, lo, hi, o) for p in ports for o in outs]
    good = [r for r in rows if r["feasible"]]
    if not good:
        raise ValueError("no ring meets the limits: " + ", ".join(f"{r['ports']} port(s) {r['reason']}" for r in rows))
    key = "spread" if goal == "even" else "volume"
    best = min(good, key=lambda r: r[key])
    if best[key] >= start[key] * (1 - 1e-6) and all(start[k] <= v * (1 + 1e-6) for k, v in lim.items()):
        best = dict(start, feasible=True, reason="", **({} if outlet is None else dict(ports_out=outlet["n_ports"])))
    ring = resize(c0, best["side"], best["ports"], best["port_deg"])
    return dict(goal=goal, limits=lim, start=start, designs=rows, best=best, better=best[key] < start[key] * (1 - 1e-6), ring=asdict(ring), start_ring=asdict(c0), outlet=outlet,
                change={k: best[k] / start[k] - 1 for k in ("spread", "volume", "port_total", "outer_radius")},
                checks=[_hand_check("start", c0), _hand_check("chosen", ring), _pressure_check(c0, ring),
                        dict(name=CFD_CHECK, status=NOT_CHECKED, detail="run both rings as time-resolved CFD cases on two meshes, then compare them")])


def _best(c0, goal, ports, lim, lo, hi, outlet):
    def ring(side):
        return resize(c0, side, ports, 180.0 / c0.n)

    def over(side):
        """How far the ring is outside the evenness and pressure limits, as a fraction. 0 or less is inside."""
        m = value(side)
        return max(m[k] / v - 1 for k, v in lim.items() if k != "volume") if m else math.inf

    def value(side):
        try:
            return measure(ring(float(side)), outlet)
        except RuntimeError:            # no 1-D answer: a nearly still ring segment on the jump of the friction law at Re 2300, or a tiny header
            return None

    out = dict(ports=ports, feasible=False, **({} if outlet is None else dict(ports_out=outlet["n_ports"])))
    fits = lambda s: ports * 2 * c0._half(ring(s).r_c + s / 2, s) < 2 * math.pi  # noqa: E731
    if not fits(lo):
        return dict(out, reason="do not fit round the ring")
    top = hi if fits(hi) else brentq(lambda s: ports * 2 * c0._half(ring(s).r_c + s / 2, s) - 2 * math.pi, lo, hi, xtol=1e-9) - 1e-8
    if ring(top).volume > lim["volume"]:
        if ring(lo).volume > lim["volume"]:
            return dict(out, reason="needs more than the volume limit at the smallest header")
        top = brentq(lambda s: ring(s).volume / lim["volume"] - 1, lo, top, xtol=1e-9)
    sides = np.linspace(lo, top, SCAN)                          # with an outlet ring the spread can fall and rise again
    inside = [over(s) <= 1e-6 for s in sides]
    if not any(inside):
        return dict(out, reason="miss the evenness or pressure limit at every header side allowed")
    if goal == "small":
        k = inside.index(True)
        side = sides[k]
        if k:
            low = sides[k - 1]
            for _ in range(40):                                 # halving: `over` can be infinite, so no root finder
                mid = 0.5 * (low + side)
                low, side = (low, mid) if over(mid) <= 0 else (mid, side)
            up = min(top, math.ceil(side / STEP - 1e-6) * STEP)
            side = up if over(up) <= 1e-6 else side
    else:
        spread = [value(s)["spread"] if ok else math.inf for s, ok in zip(sides, inside)]
        k = int(np.argmin(spread))
        a, b = sides[max(k - 1, 0)], sides[min(k + 1, SCAN - 1)]
        fine = minimize_scalar(lambda s: (value(s) or dict(spread=1.0))["spread"], bounds=(a, b), method="bounded", options=dict(xatol=1e-7))
        side = fine.x if fine.fun < spread[k] and over(fine.x) <= 1e-6 else sides[k]
    return dict(out, feasible=True, reason="", **{k: v for k, v in value(side).items() if k != "ports"})


def _hand_check(which, c, limit=0.05):
    """The hand calculation against the network for the inlet ring by itself."""
    name = f"Hand calculation of the spread, {which} inlet ring by itself"
    m = measure(c)
    rows = []
    for g in m["by_gamma"]:
        h = hand_spread(c, g["gamma"])
        if h is None:
            return dict(name=name, status=NOT_CHECKED, detail="the hand calculation needs ports midway between channels, with equal arms")
        rows.append(dict(gamma=g["gamma"], hand=h, model=g["spread"], ratio=h / g["spread"]))
    ok = all(abs(r["ratio"] - 1) <= limit for r in rows)
    return dict(name=name, status=PASS if ok else FAIL, rows=rows, limit=limit,
                detail=", ".join(f"gamma {r['gamma']:g}: {r['hand']:.3%} by hand, {r['model']:.3%} in the model" for r in rows))


def _pressure_check(c0, ring):
    """Port pressure of both inlet rings by hand with the port friction and the whole port head lost, which the 1-D network leaves out
    (manifold_case.hand_budget). The 3-D run of the small demo ring went over its pressure limit in the way this sum shows."""
    a, b = (mc.hand_budget(c)["port_total"] for c in (c0, ring))
    return dict(name="Port pressure by hand with the port head lost", status=PASS if b <= a * (1 + 1e-6) else FAIL, start=a, chosen=b,
                detail=f"{a / 1e5:.3f} bar at the start, {b / 1e5:.3f} bar with the chosen inlet ring")


def curve(c0, ports=(1, 2), points=25, side_max=None, outlet=None):
    """Volume, spread and port pressure against the header side for each port count, for a plot."""
    lo, hi = 1.05 * c0.h, side_max or 1.5 * c0.side
    out = []
    for p in sorted(set(ports)):
        for i in range(points):
            c = resize(c0, lo + (hi - lo) * i / (points - 1), p, 180.0 / c0.n)
            try:
                m = measure(c, outlet)
            except (RuntimeError, ValueError):          # a header so small that the network has no solution
                continue
            out.append({k: m[k] for k in ("ports", "side", "volume", "spread", "lowest", "port_total")})
    return out


# ---------------------------------------------------------------- 3-D check

MESHES = ("coarse", "medium")


def same_ring(c, r, tol=5e-3):
    """Whether result `r` of a 3-D run belongs to ring `c`. The result holds the ring it was made for (`ring`, from manifold_case.read), and every
    size, property and flow of it has to be that of `c`, with the pressure drop of the channels that follows from them. The port and channel head
    in the results have to belong to that ring as well. A record without its ring does not match."""
    try:
        d = mc.RingCase(**r["ring"])
        near = [(getattr(d, k), getattr(c, k)) for k in ("side", "r_c", "port_len", "w", "h", "L", "L_open", "f_porous", "rho", "mu", "mdot")]
        near.append(tuple(x.porous_dp(x.mdot / x.n) + x.friction_dp(x.mdot / x.n) for x in (d, c)))
        near += [(r["q_port"], c.q_port), (r["q_stub"], c.q_stub)]
        return (d.n, d.ports) == (c.n, c.ports) and len(r["flow_over_mean"]) == c.n and abs(d.port_deg - c.port_deg) < 0.05 and all(abs(a - b) <= tol * abs(b) for a, b in near)
    except (KeyError, TypeError, ValueError):
        return False


def compare_cfd(start, chosen, goal="even"):
    """3-D runs of the starting and the chosen ring, each as {"coarse": result, "medium": result} from manifold_case.read.

    The mesh difference is the largest change of a quantity between the two meshes of either ring. Goal "even": the gain in evenness is
    reported only when it is larger than the mesh difference on each mesh, and the port pressure must be no higher than that of the starting ring,
    within the mesh difference. Goal "small": the volume saved is reported only when the
    spread and the port pressure are no higher than those of the starting ring, within the mesh difference, on each mesh.
    A run that is missing or did not settle, or a medium mesh without more cells than the coarse one, makes the answer NOT CHECKED."""
    if goal not in GOALS:
        raise ValueError(f"goal must be one of {', '.join(GOALS)}")
    runs = {f"{who} ring, {mesh} mesh": (d or {}).get(mesh) for who, d in (("starting", start), ("chosen", chosen)) for mesh in MESHES}
    missing = [k for k, r in runs.items() if not r]
    if missing:
        return dict(status=NOT_CHECKED, detail="no run of the " + ", ".join(missing), gain=None)
    alike = [who for who, d in (("starting", start), ("chosen", chosen)) if not (d["medium"].get("cells") or 0) > (d["coarse"].get("cells") or math.inf)]
    if alike:
        return dict(status=NOT_CHECKED, detail="the medium mesh needs more cells than the coarse one, which is not so for the " + " and the ".join(f"{w} ring" for w in alike), gain=None)
    moving = [f"{k} ({r.get('not_checked') or 'the flow has not settled'})" for k, r in runs.items() if r.get("flow_settled") is not True]
    if moving:
        return dict(status=NOT_CHECKED, detail="cannot be compared: " + ", ".join(moving), gain=None)
    out = {}
    for name, fn in (("spread", lambda r: r["max_over_mean"] - r["min_over_mean"]), ("port_total", lambda r: r["port_total"])):
        s, b = ({m: fn(d[m]) for m in MESHES} for d in (start, chosen))
        out[name] = dict(start=s, chosen=b, less={m: s[m] - b[m] for m in MESHES}, mesh_difference=max(abs(d["coarse"] - d["medium"]) for d in (s, b)))
        out[name]["gain_shown"] = min(out[name]["less"].values()) > out[name]["mesh_difference"]
        out[name]["no_worse"] = min(out[name]["less"].values()) >= -out[name]["mesh_difference"]
    ok = out["spread"]["gain_shown" if goal == "even" else "no_worse"] and out["port_total"]["no_worse"]
    v = out["spread"]
    detail = (f"spread {v['start']['medium']:.2%} to {v['chosen']['medium']:.2%} on the medium mesh, {v['start']['coarse']:.2%} to "
              f"{v['chosen']['coarse']:.2%} on the coarse one, mesh difference {v['mesh_difference']:.2%}")
    p = out["port_total"]
    if not p["no_worse"]:
        detail += f". The chosen ring needs {-min(p['less'].values()) / 1e5:.3f} bar more port pressure, mesh difference {p['mesh_difference'] / 1e5:.3f} bar"
    return dict(status=PASS if ok else FAIL, goal=goal, detail=detail, gain=v["less"] if v["gain_shown"] else None, **out)


def check_cfd(out, start, chosen):
    """Put compare_cfd() into the checks of an optimise() result, after making sure that the runs are of these two rings."""
    other = [f"{who} ring, {mesh} mesh" for who, key, d in (("starting", "start_ring", start), ("chosen", "ring", chosen)) for mesh in MESHES
             if (d or {}).get(mesh) and not same_ring(mc.RingCase(**out[key]), d[mesh])]
    r = dict(status=NOT_CHECKED, detail="these runs do not say which ring they are of, or are of another ring: " + ", ".join(other), gain=None) if other else compare_cfd(start, chosen, out["goal"])
    if out["outlet"] and r["status"] != NOT_CHECKED:
        r["detail"] += ". The outlet ring is not in the 3-D case"
    out["checks"] = [k for k in out["checks"] if k["name"] != CFD_CHECK] + [dict(name=CFD_CHECK, **r)]
    return out


# ---------------------------------------------------------------- for an engine

def outlet_of(cfg, res):
    """The outlet ring of circuit 0 for measure(), as engine.analysis builds it, or None when the engine has no manifold block. Its
    port sits at the same angle as the inlet port, midway between two channels."""
    man, ci = cfg.cooling[0].manifold, res.circuits[0]
    if man is None:
        return None
    a = ci["legs"][0].arrays()
    x = float(a["x"][-1])
    r_wall = float(res.contour.radius(x))
    sec = ci["channels"].section(x, r_wall)
    st = ci["cool"].state_Tp(float(a["T_b"][-1]), float(a["p"][-1]))
    t_close = (cfg.structures.closeout_thickness or 0.0) if cfg.structures else 0.0
    n = ci["cfg"].n_channels * ci["channels"].branches(x)
    return dict(area=man.outlet_area, dh=man.outlet_dh, radius=r_wall + sec[2] + sec[1] + t_close + man.outlet_dh / 2, rho=st.rho, mu=st.mu,
                n_ports=man.ports_out, port_offset=math.pi / n, roughness=man.roughness)


def for_engine(cfg, res=None, full_check=True, **options):
    """optimise() for the inlet ring of circuit 0 of an engine, together with its outlet ring when the engine has a manifold block.
    `res`: its analysis, when there is one. Adds the config changes, and for an engine with a manifold block the channel flows
    from the full analysis (`full_check`), which uses the marched pressure drop of the channel instead of a square law."""
    from bsep_sim.engine.analysis import analyze
    if len(cfg.cooling) and cfg.cooling[0].layout != "single":
        raise ValueError("a ring manifold is modelled for single-pass channels only")
    res = res or analyze(cfg)
    c0, man = mc.from_config(cfg, res=res), cfg.cooling[0].manifold
    out = optimise(c0, outlet=outlet_of(cfg, res), **options)
    b = out["best"]
    out["changes"] = {"cooling.0.manifold.inlet_area": b["side"] ** 2, "cooling.0.manifold.inlet_dh": b["side"],
                      "cooling.0.manifold.ports_in": b["ports"], "cooling.0.manifold.port_offset_deg": b["port_deg"], **({"cooling.0.manifold.ports_out": b["ports_out"]} if man else {})}
    name = "Full analysis of the engine with both rings"
    if man is None:
        chk = dict(name=name, status=NOT_CHECKED, detail="the engine has no manifold block, so its outlet ring is not known. The flows are those "
                   "of the inlet ring with even pressure at the channel exits")
    elif not full_check:
        chk = dict(name=name, status=NOT_CHECKED, detail="not asked for")
    else:
        start = man.model_copy(update=dict(port_offset_deg=c0.port_deg))
        new = man.model_copy(update={k.rsplit(".", 1)[1]: v for k, v in out["changes"].items()})
        plain = dict(losses=None, structures=None, transient=None)
        s = []
        for m in (start, new):
            r = analyze(cfg.model_copy(update=dict(plain, cooling=[cfg.cooling[0].model_copy(update=dict(manifold=m)), *cfg.cooling[1:]]))).summary
            s.append(r["manifold_max_over_mean"] - r["manifold_min_over_mean"])
        ok = s[1] <= max(s[0], out["limits"].get("spread", 0.0)) * (1 + 1e-6)
        chk = dict(name=name, status=PASS if ok else FAIL, start=s[0], chosen=s[1], detail=f"spread {s[0]:.3%} at the start, {s[1]:.3%} with the "
                   f"chosen ring. The optimiser has {out['start']['spread']:.3%} and {b['spread']:.3%}")
    out["checks"].insert(3, chk)
    return out
