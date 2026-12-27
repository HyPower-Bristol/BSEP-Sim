# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Views of a finished result (docs/models/result-views.md). SI units. They add no physics: every number comes from the cooling march, the wall section, the
transient or the design limits.

  wall_map        temperature of the hot face against x and the position between two rib centres
  heat_balance    heat from the gas, heat into the coolant and heat kept by the wall, with what does not close
  circuit_table   channel, flow and share of the pressure drop at every station, and the parts of the circuit in order
  two_variable_map   one result over two inputs, with the margin to every limit of the design
"""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import PchipInterpolator

ACROSS = 25                 # points between two rib centres in the wall map
FINE = 8                    # steps of the heat integral per step of the march
HOT_CLOSE = "the hot wall comes close to its limit and could not be solved in 2-D"
COOLANT_OPEN = "the coolant side is below the Reynolds number of its correlation at part of the stations"
MAP_MAX = 400               # points of a two-variable map


def _need_jacket(res):
    if not getattr(res, "circuits", None):
        raise ValueError("this view needs a cooling circuit and its march")


# --- unrolled wall temperature map -----------------------------------------------------------------------------------------------------------------
def wall_map(res, n=40, across=ACROSS, circuit=0, progress=None):
    """dict(x [m], s [-0.5..0.5 of a pitch, 0 at the channel centre], T [len(x)][len(s)] K, pitch, width [m, along the hot face], T_march, peak, ...).

    The hot face of heat/wall_section.py at `n` stations and at the hottest one of the march. A circuit the section does not represent raises ValueError."""
    from bsep_sim.heat import wall_section as ws
    _need_jacket(res)
    c = res.circuits[circuit]
    why = ws.why_not(c)
    if why:
        raise ValueError(f"no wall map for circuit {circuit + 1}: {why}")
    s = res.config.structures
    closeout = s.closeout_thickness if s is not None and s.closeout_thickness else 0.0
    a = c["legs"][0].arrays()
    o = np.argsort(a["x"])
    st = {k: a[k][o] for k in ("x", "T_wg", "h_c", "T_b", "q", "psi_floor")}
    xs = sorted(set(np.linspace(st["x"][0], st["x"][-1], int(n))) | {float(st["x"][int(np.argmax(st["T_wg"]))])})
    half = np.linspace(0.0, 0.5, across // 2 + 1)
    T, pitch, width = [], [], []
    for i, x in enumerate(xs):
        if progress:
            progress(i / len(xs), f"wall section {i + 1} of {len(xs)}")
        v = ws.station(res, c, float(x), st, closeout)
        r = float(res.contour.radius(x))
        w, _, t, _, b, _, _ = c["channels"].section(float(x), r)
        hot = np.flatnonzero(v["P"][:, 1] <= 0.0)
        hot = hot[np.argsort(v["P"][hot, 0])]
        at = np.interp(half * (w + b), v["P"][hot, 0], v["T"][hot])
        T.append(np.concatenate([at[:0:-1], at]))
        pitch.append((w + b) * r / (r + t))
        width.append(w * r / (r + t))
    T = np.array(T)
    i, j = np.unravel_index(int(np.argmax(T)), T.shape)
    pos = np.concatenate([-half[:0:-1], half])
    return dict(circuit=circuit, x=np.array(xs), s=pos, T=T, pitch=np.array(pitch), width=np.array(width), T_march=np.interp(xs, st["x"], st["T_wg"]),
                peak=dict(T=float(T[i, j]), x=float(xs[i]), s=float(pos[j]), over="rib" if abs(pos[j]) * pitch[i] > 0.5 * width[i] else "channel"),
                spread_max=float((T.max(1) - T.min(1)).max()), closeout=closeout)


# --- heat balance -----------------------------------------------------------------------------------------------------------------------------------
def heat_balance(res, run=None):
    """Heat flows of the steady jacket [W] and, with a transient `run`, the heat of the whole fire [J].

    Gas side: the flux at the stations, joined by a smooth curve and integrated over the wall of the real contour in steps FINE times shorter than the march's.
    Coolant side: mass flow times the rise of its enthalpy. `residual` is what the station spacing of the march leaves open."""
    _need_jacket(res)
    circuits, conv, rad = [], 0.0, 0.0
    q_rad = getattr(res.gas, "q_rad", None)
    for i, c in enumerate(res.circuits):
        gas = gr = pick = 0.0
        n_legs = len(c["legs"])
        for leg in c["legs"]:
            a = leg.arrays()
            o = np.argsort(a["x"])
            x = np.linspace(a["x"][o[0]], a["x"][o[-1]], FINE * (len(o) - 1) + 1)
            r = np.array([float(res.contour.radius(v)) for v in x])
            area = math.pi * (r[1:] + r[:-1]) * np.hypot(np.diff(x), np.diff(r)) / n_legs          # cone slices of the wall this leg cools
            over = lambda f: float(np.sum(0.5 * (f[1:] + f[:-1]) * area))          # noqa: B023, E731
            gas += over(PchipInterpolator(a["x"][o], a["q"][o])(x))
            if q_rad is not None:
                gr += over(np.array([q_rad(float(v)) for v in x]))
            pick += c["mdot"] * (leg.H_out - leg.H_in)
        circuits.append(dict(index=i, coolant=c["cfg"].coolant, from_gas=gas, radiation=gr, coolant_pickup=float(pick), T_in=c["cfg"].T_in, T_out=c["T_out"], mdot=c["mdot"]))
        conv, rad = conv + gas - gr, rad + gr
    total, pick = conv + rad, sum(c["coolant_pickup"] for c in circuits)
    x = res.contour
    lo, hi = min(c["x_range"][0] for c in res.circuits), max(c["x_range"][1] for c in res.circuits)
    out = dict(convection=conv, radiation=rad, radiation_on=q_rad is not None, from_gas=total, coolant_pickup=pick, wall_storage=0.0, residual=total - pick,
               residual_rel=(total - pick) / total, circuits=circuits, x_range=(lo, hi),
               uncooled_length=_bare(float(x.x_injector), float(x.x_exit), [c["x_range"] for c in res.circuits]))
    if run is not None:
        out["fire"] = _fire(run)
    return out


def _bare(a, b, spans):
    """Length between a and b that none of the spans covers, m."""
    at, bare = a, 0.0
    for lo, hi in sorted((min(s), max(s)) for s in spans):
        bare += max(0.0, lo - at)
        at = max(at, hi)
    return float(bare + max(0.0, b - at))


def _fire(run):
    """Heat of a whole transient [J]: from the gas and into the coolant by the time integral of the flows, kept in the metal from its node temperatures."""
    r, c = run.result, run.circuit
    if r.T_nodes is None or c is None:
        raise ValueError("the heat kept in the wall needs a transient with its liner nodes (keep_nodes)")

    def heat_of(T0, T1):            # J/m3 between two temperatures
        T = np.linspace(T0, T1, 9)
        return c.rho_w * float(np.trapezoid([c.cp(v) for v in T], T))
    kept = 0.0
    for j, g in enumerate(c.g):
        e = sum(V * heat_of(r.T_nodes[0, j, k], r.T_nodes[-1, j, k]) for k, V in enumerate(g["Vn"])) + g["V_out"] * heat_of(r.T_closeout[0, j], r.T_closeout[-1, j])
        kept += e * g["n"] * g["L"]
    gas, cool = float(np.trapezoid(r.Q_gas, r.t)), float(np.trapezoid(r.Q_coolant, r.t))
    top = np.array([np.trapezoid(r.Q_gas[:i + 1] - r.Q_coolant[:i + 1], r.t[:i + 1]) for i in range(len(r.t))])
    m = int(np.argmax(top))
    return dict(t_end=float(r.t[-1]), from_gas=gas, coolant_pickup=cool, wall_storage=float(kept), residual=gas - cool - kept, residual_rel=(gas - cool - kept) / gas if gas else math.nan,
                wall_storage_max=float(top[m]), t_wall_storage_max=float(r.t[m]))


# --- cooling circuit ------------------------------------------------------------------------------------------------------------------------------
def circuit_table(res, circuit=0):
    """dict(rows, parts, totals). rows: one per station in the direction of flow. The pressure drop between two stations is given to the later one, so
    the column adds up to the drop of the jacket."""
    _need_jacket(res)
    c = res.circuits[circuit]
    k, ch, rows, n_legs = c["cfg"], c["channels"], [], len(c["legs"])
    drop = sum(float(leg.arrays()["p"][0] - leg.arrays()["p"][-1]) for leg in c["legs"])
    lost = 0.0
    for j, leg in enumerate(c["legs"]):
        a = leg.arrays()
        for i, x in enumerate(a["x"]):
            w, h, t, _, b, area, dh = ch.section(float(x), float(res.contour.radius(x)))
            dp = 0.0 if i == 0 else float(a["p"][i - 1] - a["p"][i])
            lost += dp
            rows.append(dict(leg=j, x=float(x), channels=int(ch.n * ch.branches(float(x))), width=w, height=h, rib=b, wall=t, area=area, dh=dh, velocity=float(a["velocity"][i]),
                             Re=float(a["Re"][i]), h_c=float(a["h_c"][i]), q=float(a["q"][i]), T_wg=float(a["T_wg"][i]), T_wc=float(a["T_wc"][i]), T_b=float(a["T_b"][i]),
                             p=float(a["p"][i]), dp=dp, dp_share=dp / drop if drop else math.nan, dp_so_far=lost))
    con = res.contour
    ends = [("Chamber", -math.inf, -con.r_t * 1.0), ("Throat", -con.r_t * 1.0, con.r_t * 1.0), ("Nozzle", con.r_t * 1.0, math.inf)]
    parts = []
    for name, lo, hi in ends:
        sub = [r for r in rows if lo <= r["x"] < hi]
        if sub:
            parts.append(dict(name=name, x_from=min(r["x"] for r in sub), x_to=max(r["x"] for r in sub), dp=sum(r["dp"] for r in sub), dp_share=sum(r["dp"] for r in sub) / drop if drop else math.nan,
                              velocity_max=max(r["velocity"] for r in sub), Re_min=min(r["Re"] for r in sub), T_wg_max=max(r["T_wg"] for r in sub)))
    if rows[0]["x"] > rows[-1]["x"]:
        parts.reverse()
    from bsep_sim.engine.analysis import RE_RANGE
    return dict(circuit=circuit, Re_low=RE_RANGE.get(k.correlation), coolant=k.coolant, layout=k.layout, direction=k.direction, legs=n_legs, mdot=c["mdot"], channels=k.n_channels, p_in=c["p_in"], p_out=c["p_out"], T_in=k.T_in,
                T_out=c["T_out"], dp=drop, dp_manifold=c.get("dp_manifold"), Q=c["Q"], x_in=rows[0]["x"], x_out=rows[-1]["x"], parts=parts, rows=rows)


# --- two-variable map -----------------------------------------------------------------------------------------------------------------------------
# name: (label, unit, factor from the design file, paths, needs a jacket)
INPUTS = {
    "pc": ("Chamber pressure", "bar", 1e-5, ("operating.pc",), False),
    "of": ("O/F", "", 1.0, ("operating.of",), False),
    "eps": ("Area ratio", "", 1.0, ("chamber.eps",), False),
    "l_star": ("Characteristic length L*", "m", 1.0, ("chamber.l_star",), False),
    "contraction": ("Contraction ratio", "", 1.0, ("chamber.contraction",), False),
    "helix": ("Helix angle", "deg", 1.0, ("cooling.0.helix_deg",), True),
    "height": ("Channel height at the throat", "mm", 1e3, ("cooling.0.height.throat",), True),
    "width": ("Channel width at the throat", "mm", 1e3, ("cooling.0.width.throat",), True),
    "wall": ("Liner thickness", "mm", 1e3, ("cooling.0.wall.chamber", "cooling.0.wall.throat", "cooling.0.wall.exit"), True),
}
# name: (label, unit, factor, summary key, needs a jacket)
OUTPUTS = {
    "isp": ("Isp, sea level", "s", 1.0, "isp_sl", False),
    "thrust": ("Thrust, sea level", "N", 1.0, "thrust", False),
    "T_wg": ("Peak hot-wall temperature", "K", 1.0, "T_wg_max", True),
    "dp": ("Jacket pressure drop", "bar", 1e-5, "jacket_dp", True),
    "T_out": ("Coolant outlet temperature", "K", 1.0, "coolant_T_out", True),
}


def _get(d, path):
    for k in path.split("."):
        if d is None:
            return None
        d = d[int(k)] if isinstance(d, list) else d.get(k)
    return d


def _set(d, path, v):
    *head, last = path.split(".")
    for k in head:
        d = d[int(k)] if isinstance(d, list) else d[k]
    d[last] = v


def variables(cfg) -> dict:
    """{name: dict(label, unit, value)} of the inputs a map of this design can take. value is in the unit of the map."""
    d, out = cfg.model_dump(mode="json"), {}
    for name, (label, unit, f, paths, jacket) in INPUTS.items():
        if jacket and not cfg.cooling or cfg.chamber.contour_xr and paths[0].startswith("chamber."):
            continue
        try:
            v = _get(d, paths[0])
        except (KeyError, IndexError, TypeError):
            continue
        profile = name in ("height", "width") and _get(d, paths[0].rsplit(".", 1)[0] + ".points")
        if isinstance(v, (int, float)) and not isinstance(v, bool) and not profile:
            out[name] = dict(label=label, unit=unit, value=v * f)
    return out


def outputs(cfg) -> dict:
    return {k: dict(label=v[0], unit=v[1]) for k, v in OUTPUTS.items() if not v[4] or cfg.cooling}


def _margin(row):
    """Signed distance to a limit over the limit: 0 on it, above 0 inside."""
    m = [(row["value"] - row["min"]) / abs(row["min"] or 1.0)] if row["min"] is not None else []
    m += [(row["max"] - row["value"]) / abs(row["max"] or 1.0)] if row["max"] is not None else []
    return min(m) if m else math.nan


def two_variable_map(cfg, x, y, output, limits=None, progress=None, cancelled=lambda: False):
    """One output over two inputs. x, y: (name, values in the unit of INPUTS). Every other input stays as in the design.

    dict(x, y, z [ny][nx], limits [{name, label, margin [ny][nx]}], feasible [ny][nx] True/False/None, open [ny][nx] list of what is not checked there, failed [{x, y, why}], design {x, y}).
    A point that cannot be solved is None in z and in `feasible`, and `failed` holds the reason. The limits are those the app checks for the design."""
    from pydantic import ValidationError

    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.engine.io import format_validation_error
    from bsep_sim.heat.boiling import burnout
    from bsep_sim.server import compute
    have, (xn, xv), (yn, yv) = variables(cfg), x, y
    for n in (xn, yn):
        if n not in have:
            raise ValueError(f"no variable {n!r} for a map of this design, one of {', '.join(have)}")
    if xn == yn:
        raise ValueError("a map needs two different variables")
    if output not in outputs(cfg):
        raise ValueError(f"no result {output!r} for a map of this design, one of {', '.join(outputs(cfg))}")
    xv, yv = [float(v) for v in xv], [float(v) for v in yv]
    if min(len(xv), len(yv)) < 2 or len(xv) * len(yv) > MAP_MAX:
        raise ValueError(f"a map needs at least 2 values of each variable and at most {MAP_MAX} points")
    if any(not math.isfinite(v) for v in xv + yv) or any(b <= a for v in (xv, yv) for a, b in zip(v, v[1:])):
        raise ValueError("the values of a map must be numbers in rising order")
    base, key, f = cfg.model_dump(mode="json"), OUTPUTS[output][3], OUTPUTS[output][2]
    jacket = bool(cfg.cooling)
    z = [[None] * len(xv) for _ in yv]
    ok, margins, failed = [[None] * len(xv) for _ in yv], {}, []
    open_ = [[[] for _ in xv] for _ in yv]
    for n in range(len(xv) * len(yv)):
        if cancelled():
            break
        j, i = divmod(n, len(xv))
        if progress:
            progress(n / (len(xv) * len(yv)), f"point {n + 1} of {len(xv) * len(yv)}")
        d = _copy(base)
        for name, v in ((xn, xv[i]), (yn, yv[j])):
            for path in INPUTS[name][3]:
                _set(d, path, v / INPUTS[name][2])
        try:
            c = EngineConfig.model_validate(d)
            t1 = compute.tier1(c, limits=limits)
            t2 = compute.tier2(c, dict(limits=limits, hand_checks=False)) if jacket else None
        except ValidationError as e:
            failed.append(dict(x=xv[i], y=yv[j], why=format_validation_error(e).strip()))
            continue
        except (ValueError, RuntimeError, ArithmeticError) as e:
            failed.append(dict(x=xv[i], y=yv[j], why=str(e)))
            continue
        v = {**t1["perf"], **(t2["summary"] if t2 else {})}.get(key)
        z[j][i] = None if v is None or not math.isfinite(v) else float(v) * f
        rows = list(t1["limits"]) + [r for q in t1["circuits"] for r in q["printability"]["checks"]] + (list(t2["limits"]) if t2 else [])
        rows = [r for r in rows if r["min"] is not None or r["max"] is not None]
        for r in rows:
            m = margins.setdefault(r["name"], dict(name=r["name"], label=r["label"], margin=[[None] * len(xv) for _ in yv]))["margin"]
            v = _margin(r)
            m[j][i] = v if m[j][i] is None else min(m[j][i], v)
        dry = burnout(t2["summary"]) if t2 else None
        ok[j][i] = all(r["ok"] is not False for r in rows) and (dry is None or dry["status"] != "FAIL")              # a limit that is not checked closes no point and is named in open
        open_[j][i] = [r["not_checked"] for r in rows if r.get("not_checked")]
        if t2:
            open_[j][i] += [dry["text"]] if dry is not None and dry["status"] != "PASS" else []
            open_[j][i] += ([HOT_CLOSE] if any(r.get("close") for r in t2["limits"]) else []) + ([COOLANT_OPEN] if t2["summary"].get("coolant_not_checked_stations") else [])
    pick = lambda name: dict(name=name, **have[name])          # noqa: E731
    return dict(x=dict(pick(xn), values=xv), y=dict(pick(yn), values=yv), output=dict(name=output, label=OUTPUTS[output][0], unit=OUTPUTS[output][1]), z=z, limits=list(margins.values()), feasible=ok, open=open_,
                failed=failed)


def _copy(o):
    return {k: _copy(v) for k, v in o.items()} if isinstance(o, dict) else [_copy(v) for v in o] if isinstance(o, list) else o


# --- command line -----------------------------------------------------------------------------------------------------------------------------------
def add_cli(sub):
    p = sub.add_parser("view", help="a finished result as a wall map, a heat balance, the cooling circuit by station or a map over two inputs (docs/models/result-views.md)")
    p.add_argument("config")
    p.add_argument("show", choices=("wall-map", "heat-balance", "circuit", "map"))
    p.add_argument("--circuit", type=int, default=1, metavar="N", help="cooling circuit, from 1")
    p.add_argument("--fire", action="store_true", help="heat-balance: also the heat of the whole transient, with what the wall keeps")
    p.add_argument("--x", nargs=4, default=None, metavar=("NAME", "FROM", "TO", "N"), help="map: first input, one of " + ", ".join(INPUTS))
    p.add_argument("--y", nargs=4, default=None, metavar=("NAME", "FROM", "TO", "N"), help="map: second input")
    p.add_argument("--result", choices=tuple(OUTPUTS), default="isp", help="map: the result shown")
    p.add_argument("-o", "--out", default=None, help="CSV path")


def _axis(a, flag):
    if a is None:
        raise ValueError(f"a map needs {flag} NAME FROM TO N")
    try:
        return a[0], list(np.linspace(float(a[1]), float(a[2]), int(a[3])))
    except ValueError as e:
        raise ValueError(f"{flag}: FROM and TO are numbers and N is a whole number") from e


def cli_main(a, cfg):
    from bsep_sim.cli import _table, _write_csv
    from bsep_sim.engine import analysis
    rows = []
    if a.show == "map":
        m = two_variable_map(cfg, _axis(a.x, "--x"), _axis(a.y, "--y"), a.result)
        x, y, out = m["x"], m["y"], m["output"]
        name = lambda v: f"{v['label']}, {v['unit']}" if v["unit"] else v["label"]          # noqa: E731
        print(f"{name(out)} over {name(x)} (across) and {name(y)} (down). * = outside a limit, ? = inside with something not checked, - = no solution")
        print(" " * 10 + "".join(f"{v:>10.4g}" for v in x["values"]))
        for j, v in enumerate(y["values"]):
            print(f"{v:>10.4g}" + "".join(f"{'-':>10}" if z is None else f"{z:>9.4g}" + ("*" if not m["feasible"][j][i] else "?" if m["open"][j][i] else " ") for i, z in enumerate(m["z"][j])))
            rows += [{x["name"]: u, y["name"]: v, out["name"]: m["z"][j][i], "inside_limits": m["feasible"][j][i], "not_checked": "; ".join(m["open"][j][i]), **{"margin_" + q["name"]: q["margin"][j][i] for q in m["limits"]}}
                     for i, u in enumerate(x["values"])]
        for w in dict.fromkeys(w for r in m["open"] for c in r for w in c):
            print(f"not checked at {sum(w in c for r in m['open'] for c in r)} points: {w}")
        for w in dict.fromkeys(f["why"] for f in m["failed"]):
            print(f"no solution at {sum(f['why'] == w for f in m['failed'])} points: {w}")
    else:
        res = analysis.analyze(cfg.model_copy(update=dict(losses=None)))
        _need_jacket(res)
        if not 1 <= a.circuit <= len(res.circuits):
            raise ValueError(f"--circuit: the design has {len(res.circuits)} cooling circuit(s)")
        if a.show == "wall-map":
            m = wall_map(res, circuit=a.circuit - 1)
            p = m["peak"]
            print(f"hottest point {p['T']:.0f} K at x = {p['x'] * 1e3:.1f} mm, over the {p['over']}. The march has {m['T_march'].max():.0f} K. Largest difference across one pitch {m['spread_max']:.0f} K")
            rows = [dict(x_mm=x * 1e3, position_mm=s * m["pitch"][i] * 1e3, T_K=m["T"][i, j]) for i, x in enumerate(m["x"]) for j, s in enumerate(m["s"])]
            n = max(1, len(m["x"]) // 12)
            _table([dict(x_mm=float(x * 1e3), over_channel_K=float(m["T"][i, len(m["s"]) // 2]), over_rib_K=float(m["T"][i, 0]), march_K=float(m["T_march"][i])) for i, x in enumerate(m["x"])][::n],
                   ["x_mm", "over_channel_K", "over_rib_K", "march_K"])
        elif a.show == "heat-balance":
            if a.fire and cfg.transient is None:
                raise ValueError("--fire needs a transient block in the config")
            b = heat_balance(res, analysis.transient(res, keep_nodes=True) if a.fire else None)
            rows = [dict(case="steady, kW", **{k: float(b[k]) / 1e3 for k in ("convection", "radiation", "from_gas", "coolant_pickup", "wall_storage", "residual")})]
            if a.fire:
                rows.append(dict(case="whole fire, kJ", **{k: b["fire"][k] / 1e3 for k in ("from_gas", "coolant_pickup", "wall_storage", "residual")}))
            _table(rows, list(rows[0]), ".2f")
        else:
            t = circuit_table(res, a.circuit - 1)
            print(f"{t['coolant']}, {t['mdot']:.3f} kg/s, {t['channels']} channels: {t['p_in'] / 1e5:.1f} bar and {t['T_in']:.0f} K in, {t['p_out'] / 1e5:.1f} bar and {t['T_out']:.0f} K out")
            _table([dict(part=q["name"], from_mm=q["x_from"] * 1e3, to_mm=q["x_to"] * 1e3, dp_bar=q["dp"] / 1e5, share_percent=q["dp_share"] * 100, velocity_max=q["velocity_max"], Re_min=q["Re_min"])
                    for q in t["parts"]], ["part", "from_mm", "to_mm", "dp_bar", "share_percent", "velocity_max", "Re_min"])
            rows = t["rows"]
    if a.out:
        _write_csv(a.out, rows)
        print(f"written to {a.out}")
    return 0
