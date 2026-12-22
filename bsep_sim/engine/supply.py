# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pressure budget from the chamber back to the delivery point, one row per loss (docs/models/supply-losses.md).

The jacket march runs from static pressure to static pressure inside the channels, and the injector drop starts from liquid at rest.
Between them and the delivery point sit the inlet fitting, the inlet ring, the turns and the injector manifold. Each is

    dp = K rho v^2 / 2,    v = (flow / paths) / (rho bore area)        or        dp = dp_ref (flow / mdot_ref)^2 rho_ref / rho

with an input K or a measured dp (config `feed.path_fuel`, `feed.path_ox`). A blank one is not taken as zero: its row reads
"not included" and the supply pressure is a lower bound, NOT CHECKED.
"""
from __future__ import annotations

import math

from bsep_sim.props.fluids import FUEL_COOLANTS

K_EXIT = 1.0                     # Borda-Carnot, flow into a passage where it comes to rest: the whole velocity head
SP125 = "Huzel and Huang, NASA SP-125, Table 7-4"
LABEL = dict(inlet_fitting="Inlet fitting", inlet_manifold="Inlet manifold", turn_in="Turn into the channels", pass_turn="Turns between passes",
             turn_out="Turn out of the channels", injector_manifold="Injector manifold")
RING_MODEL = ("inlet_manifold", "turn_in", "turn_out")          # what a cooling.manifold block works out
NAME = dict(fuel="fuel", ox="oxidiser")
LINE = "Line loss: "              # these open an entry that is no blank input. LINE: a line loss that is counted and not checked
BOIL = "Boiling: "                # an entered loss that is counted as liquid where the propellant boils
NO_DENSITY = "No density: "       # an entered loss that cannot be worked out


def coefficient(loss):
    """(K, source) of a PathLoss that is not a measured drop."""
    if loss.fitting == "exit":
        return K_EXIT, loss.source or "Borda-Carnot, the whole velocity head is lost"
    if loss.fitting is not None:
        from bsep_sim.feed.losses import K_FITTING
        return K_FITTING[loss.fitting], loss.source or SP125
    return loss.K, loss.source


def drop(loss, mdot, rho, head=None):
    """Total pressure drop of one PathLoss, Pa. head: velocity head in the channels, for a turn with a blank bore."""
    if loss.dp is not None:
        return loss.dp * (mdot / loss.mdot_ref) ** 2 * (loss.rho_ref or rho) / rho
    K = coefficient(loss)[0]
    if loss.bore is None:
        return K * head
    a = math.pi * loss.bore ** 2 / 4.0
    return K * (mdot / loss.paths / a) ** 2 / (2.0 * rho)


def circuits_of(cfg, side):
    """Indices of the cooling circuits that carry this propellant."""
    names = FUEL_COOLANTS if side == "fuel" else ("LOX",)
    return [i for i, k in enumerate(cfg.cooling or []) if k.coolant in names]


def parts(cfg, side, circuit=None):
    """Losses that exist on this side, delivery end first. circuit: the cooling circuit the propellant runs through, or None."""
    if circuit is None:
        return ["inlet_fitting", "injector_manifold"]
    k = cfg.cooling[circuit]
    out = ["inlet_fitting"] + ([] if k.manifold else ["inlet_manifold", "turn_in"])
    if k.n_legs > 1:
        out.append("pass_turn")
    return out + ([] if k.manifold else ["turn_out"]) + ["injector_manifold"]


def listed(cfg, side):
    """[(key, label)] of every loss on this side with an input, delivery end first."""
    keys = [p for i in (circuits_of(cfg, side) or [None]) for p in parts(cfg, side, i)]
    return [(k, LABEL[k]) for k in LABEL if k in keys]


def line_doubt(cfg, side):
    """What is not checked about the entered line loss (a calibration used outside its flow range, for example), or None."""
    n = getattr(cfg.feed, f"dp_lines_note_{side}", None)
    return n.text if n is not None and abs(getattr(cfg.feed, f"dp_lines_{side}") - n.dp) <= 1e-4 * max(n.dp, 1.0) else None


def _by_density(cfg, side):
    """Labels, in lower case, of the entered losses of this side whose drop needs the density of the propellant. A measured drop does not, unless it was measured with another liquid."""
    path = getattr(cfg.feed, f"path_{side}", None) if cfg.feed is not None else None
    if path is None or circuits_of(cfg, side):
        return []
    return [label[0].lower() + label[1:] for k, label in listed(cfg, side) if getattr(path, k) is not None and (getattr(path, k).dp is None or getattr(path, k).rho_ref is not None)]


def _and(words):
    return ", ".join(words[:-1]) + " and " + words[-1] if len(words) > 1 else words[0]


def doubts(cfg, side, lines=True):
    """Entries for what is entered and still not checked: a line loss outside its range, N2O that boils on the way, a blend without a density."""
    out, o, f = [], cfg.operating, cfg.feed
    line = line_doubt(cfg, side) if lines else None
    if line:
        out.append(LINE + line)
    words = _by_density(cfg, side)
    if words and side == "ox" and o.oxidizer == "N2O" and o.ox_T:
        from bsep_sim.props import n2o
        p, ps = o.pc * (1 + f.dp_inj_over_pc_ox) + f.dp_orifice_ox, n2o.psat(o.ox_T)
        if p < ps:
            out.append(BOIL + f"N2O at {o.ox_T:.1f} K boils below {ps / 1e5:.1f} bar, and the injector is fed at {p / 1e5:.1f} bar. The {_and(words)} {'are' if len(words) > 1 else 'is'} counted as liquid, the real loss is higher")
    if words and side == "fuel" and o.fuel_water:
        out.append(NO_DENSITY + f"no density is held for a water blend, so the {_and(words)} {'are' if len(words) > 1 else 'is'} left out. Enter a drop measured with the blend")
    return out


def missing(cfg, side, lines=True):
    """What keeps the supply pressure of this side from being checked: the labels of the losses with a blank input, then `doubts`.
    lines=False leaves the line loss out, where it comes from elsewhere."""
    path = getattr(cfg.feed, f"path_{side}", None)
    return [label for k, label in listed(cfg, side) if path is None or getattr(path, k) is None] + doubts(cfg, side, lines)


def missing_flags(cfg, lines=True):
    """`missing_flag` of both sides of a config."""
    return [f for f in (missing_flag(s, missing(cfg, s, lines)) for s in ("fuel", "ox")) if f]


def missing_flag(side, labels):
    """Flag for a supply pressure that leaves something out, or None."""
    if not labels:
        return None
    split = lambda open_: next((w[len(open_):] for w in labels if w.startswith(open_)), None)                 # noqa: E731
    line, other = split(LINE), [w for w in (split(BOIL), split(NO_DENSITY)) if w]
    words = [w[0].lower() + w[1:] for w in labels if not w.startswith((LINE, BOIL, NO_DENSITY))]
    out = []
    if words:
        out.append(f"the {NAME[side]} supply pressure does not include the {_and(words)}. The real one is higher. Enter {'them' if len(words) > 1 else 'it'} in feed.path_{side}" + (f". Its line loss is not checked either: {line}" if line else ""))
    elif line:
        out.append(f"the {NAME[side]} supply pressure rests on a line loss that is not checked: {line}")
    else:
        out.append(f"the {NAME[side]} supply pressure is higher than shown. " + other.pop(0))
    return "NOT CHECKED: " + ". ".join(out + other)


def liquid_density(fluid, T, p):
    """(density for the loss of a passage, note). N2O under its vapour pressure is counted as the liquid at that pressure. It boils, so the real loss is higher."""
    from bsep_sim.engine.hardware import density
    if fluid == "blend":
        raise ValueError("no density is held for a water blend")
    if fluid == "N2O":
        from bsep_sim.props import n2o
        ps = n2o.psat(T)
        if p < ps:
            return n2o.liquid(T, ps).rho, f"at least, N2O boils below {ps / 1e5:.1f} bar and is counted as liquid"
    return density(fluid, T, p), ""


def _loss_rows(res, side, keys, flow, state, head, turns=1):
    """Rows for `keys`. flow, head: dict key -> value. state: key -> density or the ValueError that says why there is none."""
    path, rows = getattr(res.config.feed, f"path_{side}"), []
    for k in keys:
        loss = None if path is None else getattr(path, k)
        row = dict(key=k, label=LABEL[k], dp=None, included=False, source="", note="not included")
        rows.append(row)
        if loss is None:
            continue
        rho = state[k]
        if isinstance(rho, Exception):
            if loss.dp is None or loss.rho_ref is not None:
                row["note"] = f"not included: {rho}"
                continue
            rho = (1.0, "")                                                     # a drop measured with the propellant itself does not need it
        rho, least = rho if isinstance(rho, tuple) else (rho, "")
        n = turns if k == "pass_turn" else 1
        row.update(dp=n * drop(loss, flow[k], rho, head.get(k)), included=True, rho=rho, note="" if loss.dp is not None and loss.rho_ref is None else least,
                   source=loss.source if loss.dp is not None else f"K {coefficient(loss)[0]:g}, {coefficient(loss)[1]}")
    return rows


def _try(f, *a):
    try:
        return f(*a)
    except ValueError as e:
        return e


def _side(res, side, ci):
    """(rows from the chamber back to the delivery point, supply pressure) for one route through the engine."""
    o, f = res.config.operating, res.config.feed
    fluid = o.fuel if side == "fuel" else o.oxidizer
    m_all = float(res.mdot_fuel if side == "fuel" else res.mdot_ox)
    from bsep_sim.injector.orifice import T_LOX_CEA
    T_in = o.fuel_T if side == "fuel" else o.ox_T or T_LOX_CEA
    if side == "fuel" and o.fuel_water:
        fluid = "blend"
    dpi, orf, lines = (getattr(f, f"{k}_{side}") for k in ("dp_inj_over_pc", "dp_orifice", "dp_lines"))
    need = o.pc * (1 + dpi) + orf
    row = lambda key, label, dp, note="": dict(key=key, label=label, dp=float(dp), included=True, source="", note=note)     # noqa: E731
    rows = [row("pc", "Chamber pressure", o.pc), row("injector", "Injector", o.pc * dpi)]
    if orf:
        rows.append(row("orifice", "Orifice", orf))
    if ci is None:
        keys = parts(res.config, side)
        rho = _try(liquid_density, fluid, T_in, need)
        got = {r["key"]: r for r in _loss_rows(res, side, keys, dict.fromkeys(keys, m_all), dict.fromkeys(keys, rho), {})}
        rows += [got["injector_manifold"], got["inlet_fitting"]]
    else:
        c = res.circuits[ci]
        k, legs, cool = c["cfg"], c["legs"], c["cool"]
        keys = parts(res.config, side, ci)
        ends = []
        for leg, j in [(legs[0], 0)] + [(leg, -1) for leg in legs]:
            a = leg.arrays()
            rho = float(cool.state_Tp(float(a["T_b"][j]), float(a["p"][j])).rho)
            ends.append((rho, rho * float(a["velocity"][j]) ** 2 / 2.0))
        (r_in, q_in), (r_out, q_out) = ends[0], ends[-1]
        r_turn, q_turn = ends[1] if len(legs) > 1 else (None, None)
        r_inj = _try(liquid_density, fluid, float(c["T_out"]), need) if k.flow_fraction == 1.0 else r_out
        m = c["mdot"]
        got = {r["key"]: r for r in _loss_rows(
            res, side, keys, dict(inlet_fitting=m_all, inlet_manifold=m, turn_in=m, pass_turn=m, turn_out=m, injector_manifold=m_all),
            dict(inlet_fitting=_try(liquid_density, fluid, T_in, c["p_in"]), inlet_manifold=r_in, turn_in=r_in, pass_turn=r_turn, turn_out=r_out,
                 injector_manifold=r_inj), dict(turn_in=q_in, pass_turn=q_turn, turn_out=q_out), k.n_legs - 1)}
        rows.append(got["injector_manifold"])
        if "turn_out" in got:
            rows.append(got["turn_out"])
        rows.append(row("jacket", "Jacket channels", c["p_in"] - c["p_out"] + max(c["p_out"] - need, 0.0)))                 # a set inlet pressure can bring more than the injector needs
        if "pass_turn" in got:
            rows.append(got["pass_turn"])
        if k.manifold is not None:
            rows.append(row("ring", "Ring manifolds and turns", c.get("dp_manifold", 0.0), "from the ring model of cooling.manifold"))
        else:
            if got["turn_in"]["included"] and got["turn_out"]["included"]:      # the march goes from static to static pressure
                rows.append(row("head", "Velocity head, channel inlet less outlet", q_in - q_out))
            rows += [got["turn_in"], got["inlet_manifold"]]
        rows.append(got["inlet_fitting"])
    doubt = line_doubt(res.config, side)
    rows.append(row("lines", "Lines", lines, "not checked: " + doubt if doubt else "" if lines else "none entered, the delivery point is taken at the engine inlet"))
    return rows, sum(r["dp"] for r in rows if r["included"])


def required(res, side):
    """Supply pressure of one side, Pa: the sum of the rows of `budget`."""
    own = [i for i in circuits_of(res.config, side) if i < len(getattr(res, "circuits", None) or [])]
    return max(_side(res, side, i)[1] for i in own or [None])


def budget(res):
    """dict(fuel=..., ox=...) with rows, p_required, p_delivery, margin, missing (labels) and state: short, not checked or ok.
    `short` holds whatever is missing, since every missing loss raises the supply pressure."""
    out, f = {}, res.config.feed
    for side in ("fuel", "ox"):
        own = [i for i in circuits_of(res.config, side) if i < len(getattr(res, "circuits", None) or [])]
        rows, p = max((_side(res, side, i) for i in own or [None]), key=lambda t: t[1])
        given = f.p_fuel_delivery if side == "fuel" else f.p_ox_delivery
        entered = getattr(f, f"path_{side}")
        miss = [r["label"] for r in rows if not r["included"] and (entered is None or getattr(entered, r["key"]) is None)] + doubts(res.config, side)
        out[side] = dict(rows=rows, p_required=p, p_delivery=given, margin=given - p, missing=miss, state=state(given - p, miss))
    return out


def state(margin, missing_):
    return "short" if margin < 0 else "not checked" if missing_ else "ok"


def path_drop(side_budget):
    """Sum of the included path losses of one side of `budget`, Pa."""
    return sum(r["dp"] for r in side_budget["rows"] if r["included"] and (r["key"] in LABEL or r["key"] == "head"))


def unused(cfg):
    """Flags for a path input the engine has no passage for."""
    out = []
    for side in ("fuel", "ox"):
        path = getattr(cfg.feed, f"path_{side}", None) if cfg.feed else None
        if path is None:
            continue
        keys = {p for i in (circuits_of(cfg, side) or [None]) for p in parts(cfg, side, i)}
        extra = [LABEL[k].lower() for k in LABEL if getattr(path, k) is not None and k not in keys]
        if extra:
            out.append(f"FEED feed.path_{side}: {', '.join(extra)} not used, this engine has no such passage on the {NAME[side]} side")
    return out


def table(res):
    """Lines for the command line."""
    b, out = getattr(res, "feed_budget", None), []
    for side, s in (b or {}).items():
        out.append(f"  {NAME[side]} supply pressure, bar abs")
        for r in s["rows"]:
            v = f"{r['dp'] / 1e5:9.3f}" if r["included"] else "        -"
            out.append(f"    {r['label']:42s}{v}  {r['note'] or r['source']}".rstrip())
        word = dict(short="SHORT", ok="")[s["state"]] if s["state"] != "not checked" else "NOT CHECKED"
        out.append(f"    {'Supply pressure needed':42s}{s['p_required'] / 1e5:9.3f}  {word}".rstrip())
        out.append(f"    {'Delivery limit':42s}{s['p_delivery'] / 1e5:9.3f}")
        out.append(f"    {'To spare':42s}{s['margin'] / 1e5:9.3f}  {word}".rstrip())
    return out
