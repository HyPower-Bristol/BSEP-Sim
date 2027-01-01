# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Area ratio and length of the bell for the highest delivered thrust at sea level inside a given length (docs/models/nozzle-optimise.md).

The throat, the chamber, the chamber pressure and so the mass flow stay as they are. For every length and area ratio the wall is the
thrust-optimised bell of bsep_sim.geometry.rao. Its thrust coefficient is the CEA vacuum value with the divergence loss of the
characteristic net, less the ambient pressure and less the boundary-layer loss. The starting nozzle is rated by the same net along its own wall.

Limits: length from the injector face, exit diameter, separation margin, steepest wall. None is assumed except the separation margin.
"""
from __future__ import annotations

import math

import numpy as np

PASS, FAIL, OPEN = "pass", "FAIL", "NOT CHECKED"
MARGIN = 1.26               # exit wall pressure over separation pressure: 1 + the largest held-out mean error of Schmucker on bells (26 %, docs/models/nozzle-separation.md)
EPS_LOW, EPS_HIGH, L_FRAC_MIN, L_FRAC_MAX = 1.6, 60.0, 0.6, 1.2        # area ratio, length over the 15 deg cone (1.2 is the largest a design file takes)
LENGTHS, REFINE = 6, 2      # lengths on the curve, and halvings around a best length inside it
TOL_EPS = 0.02
OVER = 1.2                  # area ratios up to this many times the adapted one are searched
FLOW = "gain in the 2-D flow solver"
PRINT = "print check of the cooling channels"
UNSEPARATED = "separation cannot be checked"
EDGE = "best bell inside the range that was searched"
SEP2 = "separation with the wall pressure of the 2-D flow solver"


def _bare(cfg, **chamber):
    """The nozzle alone at the throat of the design, without the parts that do not change its thrust coefficient."""
    ch = cfg.chamber.model_copy(update=dict(thrust=None, lambda_div=None, **chamber))
    return cfg.model_copy(update=dict(chamber=ch, cooling=None, structures=None, transient=None, injector=None, injector_face=None, losses=None, feed=None, film=None, limits=None))


def wall_slope(con):
    """Angle of the finished wall to the axis between its points from the throat on, deg. An optimum bell still gets steeper behind the arc of the throat."""
    i = int(np.argmin(con.r))
    return np.degrees(np.arctan(np.diff(con.r[i:]) / np.diff(con.x[i:])))


class _Rater:
    """Delivered thrust coefficient at sea level of any bell on the throat of one design."""

    def __init__(self, cfg, res):
        from bsep_sim.engine.analysis import moc_gamma, stations
        from bsep_sim.nozzle import performance
        from bsep_sim.thermochem import cea
        o = cfg.operating
        self.cfg, self.o, self.r_t, self.r1 = cfg, o, float(res.contour.r_t), cfg.chamber.r1_over_rt
        self.gamma, self.cstar, self.expansion = moc_gamma(cfg), float(res.cstar), performance.expansion_of(cfg)
        self.mu = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop).mu
        self.wall, self.wall_note = None, "no wall temperature: the design has no cooling circuit and no losses.t_wall_over_t0"
        if res.regen is not None:
            st = stations(res)
            i, t0 = np.argsort(st["x"]), res.summary["T0_gas"]
            x, t = np.asarray(st["x"])[i], np.asarray(st["T_wg"])[i] / t0
            self.wall, self.wall_note = (lambda v: float(np.interp(v, x, t))), "hot-wall temperature of the starting design, held beyond its exit"
        elif cfg.losses is not None and cfg.losses.t_wall_over_t0 is not None:
            self.wall, self.wall_note = cfg.losses.t_wall_over_t0, "given wall temperature ratio"
        self.seen = {}

    def adapted(self):
        """Area ratio at which the exit pressure is the ambient pressure, EPS_HIGH when it is larger than that."""
        from scipy.optimize import brentq

        from bsep_sim.nozzle import performance
        o = self.o
        f = lambda e: performance.pc_over_pe(o.pc, o.of, float(e), o.ipa_dfh_source, o.frozen, o.prop, **self.expansion, fuel_T=o.fuel_T) * o.p_amb - o.pc  # noqa: E731
        return EPS_HIGH if f(EPS_HIGH) <= 0 else EPS_LOW if f(EPS_LOW) >= 0 else float(brentq(f, EPS_LOW, EPS_HIGH, xtol=1e-3))

    def analyse(self, **chamber):
        from bsep_sim.engine.analysis import analyze
        return analyze(_bare(self.cfg, r_t=self.r_t, **chamber), run_regen=False)

    def bell(self, eps, length):
        """Rating of the optimum bell of area ratio eps and divergent length (m), or dict(why) when there is none."""
        from bsep_sim.geometry.contour import cone_length
        key = (round(eps, 5), round(length, 7))
        if key not in self.seen:
            frac = length / cone_length(self.r_t, eps, self.cfg.chamber.r2_over_rt * self.r_t, math.radians(15.0))
            if not L_FRAC_MIN * 0.999 <= frac <= L_FRAC_MAX:
                self.seen[key] = dict(eps=eps, length=length, l_frac=frac, why="outside 0.6 to 1.2 of the 15 deg cone")
            else:
                try:
                    res = self.analyse(divergent="toc", eps=eps, l_frac=frac, theta_n_deg=None, theta_e_deg=None, alpha_deg=None)
                    s = res.summary
                    self.seen[key] = self._rate(res, s["lambda_div"], dict(length=length, l_frac=frac, theta_n=float(wall_slope(res.contour).max()), theta_arc=s["moc_theta_arc_deg"], theta_e=s["moc_theta_exit_deg"]))
                except (ValueError, RuntimeError) as ex:
                    self.seen[key] = dict(eps=eps, length=length, l_frac=frac, why=str(ex))
        return self.seen[key]

    def start(self):
        """Rating of the design's own wall, by the characteristic net along it."""
        from bsep_sim.geometry import rao
        res = self.analyse()
        con, c = res.contour, self.cfg.chamber
        i = int(np.argmin(con.r))
        w = rao.wall_flow_cached(round(self.gamma, 5), round(c.r1_over_rt, 6), tuple((con.x[i:] / con.r_t).tolist()), tuple((con.r[i:] / con.r_t).tolist()))
        slope = wall_slope(con)
        return self._rate(res, min(w["lambda_div"], 1.0), dict(length=float(con.x_exit), l_frac=c.l_frac, theta_n=float(slope.max()), theta_e=float(slope[-1])))

    def _rate(self, res, lam, more):
        from bsep_sim.nozzle import losses, performance, separation as sep
        from bsep_sim.engine.analysis import G0
        o, con = self.o, res.contour
        eps = float((con.radius(con.x_exit) / con.r_t) ** 2)
        ratio = performance.pc_over_pe(o.pc, o.of, eps, o.ipa_dfh_source, o.frozen, o.prop, **self.expansion, fuel_T=o.fuel_T)
        cf_div = performance.delivered_cf(res.perf.cf_vac, o.pc, o.pc / ratio, o.p_amb, eps, lam)
        drag = None
        if self.wall is not None:
            gam = sep.gamma_equivalent(ratio, eps)
            bl = losses.boundary_layer(con, res.mdot, self.mu, gam, self.wall)
            drag = losses.bl_thrust_coefficient_loss(con, bl, o.pc, o.of, gam, o.ipa_dfh_source, o.frozen, o.prop, o.fuel_T)["dcf_vac"]
        cf = cf_div - (drag or 0.0)
        s = res.summary
        return dict(more, eps=eps, exit_diameter=2 * float(con.radius(con.x_exit)), total_length=float(con.x_exit - con.x_injector), lambda_div=float(lam), cf_inviscid=float(cf_div),
                    d_cf_friction=None if drag is None else float(drag), cf=float(cf), isp=self.cstar * float(cf) / G0, thrust=float(cf) * o.pc * math.pi * con.r_t ** 2,
                    margin=float(s["pe_over_psep"]) if "pe_over_psep" in s else None, why=None)


def _refuse(d, lim):
    """Why a rated bell is not allowed, or None."""
    if d["why"]:
        return d["why"]
    if lim["exit_diameter"] and d["exit_diameter"] > lim["exit_diameter"] * (1 + 1e-9):
        return "exit diameter above the limit"
    if d["theta_n"] > lim["angle"] + 1e-9:
        return "wall steeper than the limit"
    if d["margin"] is None:
        return UNSEPARATED
    return "too close to separation" if d["margin"] < lim["margin"] else None


def _best(rate, length, lim, lo, hi):
    """Best area ratio at one length. Wall angle and exit size rise with the area ratio and the separation margin falls, so a bell that is
    refused for one of them counts as worse the larger it is, and the search turns to smaller ones."""
    from scipy.optimize import minimize_scalar

    def cost(e):
        d = rate.bell(float(e), length)
        return 10.0 + e if _refuse(d, lim) else -d["cf"]
    # the interval is walked from its lower end until the thrust falls, then narrowed
    e, last, a, b = lo, None, lo, hi
    while e < hi:
        c = cost(e)
        if last is not None and c > last:
            b = e
            break
        a, last, e = (e / 1.18 if last is not None else lo), c, e * 1.18
    minimize_scalar(cost, bounds=(max(a, lo), b), method="bounded", options=dict(xatol=TOL_EPS))
    good = [d for (_, ln), d in rate.seen.items() if ln == round(length, 7) and not _refuse(d, lim)]
    return max(good, key=lambda d: d["cf"]) if good else None


def optimise(cfg, max_length=None, max_exit=None, max_angle=None, margin=MARGIN, res=None, progress=lambda f, text: None):
    """Best bell for an EngineConfig. max_length (injector face to exit) and max_exit in m, max_angle (wall to the axis) in deg.
    Without max_angle the overhang limit of geometry/printcheck.py holds, for an engine printed along its axis. Without the others the `limits` block
    of the design is used. A length limit is needed. Returns plain numbers: start, best, curve over length, checks."""
    from scipy.optimize import brentq

    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.size_limits import normalise
    from bsep_sim.geometry.printcheck import LIMITS as PRINTED
    if cfg.chamber.contour_xr:
        raise ValueError("the wall of this design comes from a file. The bell is optimised from the throat radii of a parametric design")
    if cfg.chamber.r1_over_rt < 0.6 or not cfg.chamber.r2_over_rt > 0:
        raise ValueError("the optimum bell needs r1_over_rt of 0.6 or more and r2_over_rt above 0")
    own = normalise(cfg.limits) or {}
    get = lambda k: (own.get(k) or {}).get("max")  # noqa: E731
    lim = dict(length=get("length") if max_length is None else max_length, exit_diameter=get("exit_diameter") if max_exit is None else max_exit, angle=90.0 - PRINTED["overhang_deg"] if max_angle is None else max_angle, margin=margin)
    for k, v in lim.items():
        if (v is not None or k == "margin") and not (isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v < math.inf):
            raise ValueError(f"{k}: a finite number above 0 is needed")
    if lim["length"] is None:
        raise ValueError("give the largest length from the injector face to the exit (or the printed height): a longer nozzle nearly always gives more thrust, so there is no answer without it")
    progress(0.02, "starting design")
    res = res or analyze(cfg.model_copy(update=dict(structures=None, transient=None, injector=None)))
    rate = _Rater(cfg, res)
    start = rate.start()
    ahead = start["total_length"] - start["length"]
    room = lim["length"] - ahead
    if room <= 0:
        raise ValueError(f"the chamber and the convergent part alone are {ahead * 1e3:.1f} mm long, more than the limit of {lim['length'] * 1e3:.1f} mm")
    r2 = cfg.chamber.r2_over_rt * rate.r_t
    from bsep_sim.geometry.contour import cone_length
    cone = lambda e, f: f * cone_length(rate.r_t, e, r2, math.radians(15.0))  # noqa: E731
    # Beyond the adapted area ratio the ideal thrust falls and the friction rises, so a bell longer than the longest one of that area ratio is
    # never the best. The margin OVER is for the divergence loss, which still falls a little.
    adapted = rate.adapted()
    top_eps = min(EPS_HIGH, OVER * adapted, (lim["exit_diameter"] / 2 / rate.r_t) ** 2 if lim["exit_diameter"] else math.inf)
    if top_eps <= EPS_LOW:
        raise ValueError(f"no bell of area ratio {EPS_LOW:g} or more fits the exit diameter or is of use at this chamber pressure")
    longest = min(room, cone(top_eps, L_FRAC_MAX * 0.9998))
    curve = []

    def at(length):
        progress(min(0.95, 0.05 + 0.85 * len(curve) / (LENGTHS + 2 * REFINE)), f"bells of {length * 1e3:.0f} mm")
        lo, hi = (float(brentq(lambda e, f=f: cone(e, f) - length, 1.05, 10 * EPS_HIGH)) for f in (L_FRAC_MAX * 0.9999, L_FRAC_MIN))
        lo, hi = max(lo, EPS_LOW), min(hi, top_eps)
        d = _best(rate, float(length), lim, lo, hi) if hi > lo else None
        curve.append(dict(length=float(length), total_length=float(length + ahead), best=d))

    top = lambda: max((c for c in curve if c["best"]), key=lambda c: c["best"]["cf"], default=None)  # noqa: E731
    for length in np.linspace(0.5, 1.0, LENGTHS) * longest:
        at(length)
    for _ in range(4):                              # nothing found, or the shortest is the best: look at shorter ones
        short = min(c["length"] for c in curve)
        if (top() is not None and top()["length"] > short) or 0.75 * short < cone(EPS_LOW, L_FRAC_MIN):
            break
        at(0.75 * short)
    for _ in range(REFINE):                         # a best length inside the range is closed in on, half way to its neighbours each time
        c = top()
        all_l = sorted(k["length"] for k in curve)
        if c is None or c["length"] in (all_l[0], all_l[-1]):
            break
        i = all_l.index(c["length"])
        for length in (0.5 * (all_l[i - 1] + all_l[i]), 0.5 * (all_l[i] + all_l[i + 1])):
            at(length)
    curve.sort(key=lambda c: c["length"])
    best = top()["best"] if top() else None
    at_limit = best is not None and best["length"] >= 0.999 * room
    at_cap = best is not None and best["l_frac"] >= 0.985 * L_FRAC_MAX
    near = [] if best is None else [name for name, hit in (("exit diameter", lim["exit_diameter"] and best["exit_diameter"] >= 0.998 * lim["exit_diameter"]),
                                                           ("wall angle", best["theta_n"] >= 0.99 * lim["angle"]), ("separation", best["margin"] <= 1.01 * lim["margin"])) if hit]
    edges = [] if best is None else [name for name, hit in ((f"the smallest area ratio, {EPS_LOW:g}", best["eps"] <= EPS_LOW + TOL_EPS), (f"the largest area ratio, {EPS_HIGH:g}", best["eps"] >= EPS_HIGH - TOL_EPS * EPS_HIGH),
                                                            (f"the shortest shape, {L_FRAC_MIN:g} times the 15 deg cone", best["l_frac"] <= 1.02 * L_FRAC_MIN)) if hit]
    better = best is not None and best["cf"] > start["cf"]
    unknown = sum(_refuse(d, lim) == UNSEPARATED for d in rate.seen.values())
    start_ok = _refuse(start, lim) or ("longer than the limit" if start["total_length"] > lim["length"] * (1 + 1e-9) else None)
    out = dict(limits=lim, ahead=ahead, start=start, start_refused=start_ok, best=best, better=better or (best is not None and start_ok is not None), at_length_limit=at_limit, at_shape_cap=at_cap, area_ratio_limits=near, range_edges=edges, not_checkable=unknown, adapted_eps=adapted, curve=curve,
               wall=rate.wall_note, gamma=rate.gamma, checks=[], tried=len(rate.seen))
    out["answer"] = _answer(out)
    out["changes"] = changes(out, rate.r_t) if best and out["better"] else {}
    out["checks"] = _checks(out)
    return out


def _answer(out):
    b, s = out["best"], out["start"]
    if b is None:
        return ("no bell can be given: separation cannot be checked for " + _count(out) + ", because the flow at the exit lies outside the range of the criterion. Good bells may be among them"
                if out["not_checkable"] else "no bell meets the limits")
    if not out["better"]:
        return "the starting nozzle stays: no bell inside the limits is better"
    gain = 100 * (b["cf"] / s["cf"] - 1)
    return (f"area ratio {b['eps']:.2f}, {b['total_length'] * 1e3:.1f} mm from the injector face, {gain:+.2f} % thrust at the same mass flow. "
            + (f"The starting nozzle was not allowed ({out['start_refused']}). " if out["start_refused"] else "")
            + ("The length limit decides the length: thrust still rises with length there" if out["at_length_limit"] else "The best length is shorter than the limit")
            + (". The bell is as long as a design file allows for its area ratio, 1.2 times the 15 deg cone" if out["at_shape_cap"] else "")
            + "".join(f". The {name} limit decides the area ratio" for name in out["area_ratio_limits"])
            + "".join(f". The answer lies at the edge of the range that was searched: {name}. A better bell may lie outside it" for name in out["range_edges"])
            + (f". Separation cannot be checked for {_count(out)}, so they were left out" if out["not_checkable"] else ""))


def _count(out):
    return f"{out['not_checkable']} of the {out['tried']} bells tried"


def changes(out, r_t):
    """The entries of the design to change."""
    b = out["best"]
    return {"chamber.divergent": "toc", "chamber.eps": round(b["eps"], 4), "chamber.l_frac": round(b["l_frac"], 5), "chamber.r_t": r_t, "chamber.thrust": None, "chamber.theta_n_deg": None,
            "chamber.theta_e_deg": None, "chamber.alpha_deg": None, "chamber.lambda_div": None}


def apply(cfg, out):
    """The design with the chosen bell, same throat."""
    d = {k.split(".")[1]: v for k, v in out["changes"].items()}
    return cfg.model_copy(update=dict(chamber=cfg.chamber.model_copy(update=d))) if d else cfg


def _c(name, ok, detail):
    return dict(name=name, status=OPEN if ok is None else PASS if ok else FAIL, detail=detail)


def _checks(out):
    b, lim, s = out["best"], out["limits"], out["start"]
    if b is None:
        return [_c("a bell inside the limits", None if out["not_checkable"] else False, f"{UNSEPARATED} for {_count(out)}" if out["not_checkable"] else "none was found")]
    d = b if out["better"] else s
    rows = [_c("length", d["total_length"] <= lim["length"] * (1 + 1e-6), f"{d['total_length'] * 1e3:.1f} mm, limit {lim['length'] * 1e3:.1f} mm"),
            _c("exit diameter", None if not lim["exit_diameter"] else d["exit_diameter"] <= lim["exit_diameter"] * (1 + 1e-6),
               f"{d['exit_diameter'] * 1e3:.1f} mm, " + (f"limit {lim['exit_diameter'] * 1e3:.1f} mm" if lim["exit_diameter"] else "no limit was given")),
            _c("steepest wall", d["theta_n"] <= lim["angle"] + 1e-6, f"{d['theta_n']:.1f} deg to the axis at the steepest point of the wall, limit {lim['angle']:g} deg. Printed along the axis that is an overhang of {d['theta_n']:.1f} deg from vertical"),
            _c(PRINT, None, "not run"),
            _c("separation at sea level", None if d["margin"] is None else d["margin"] >= lim["margin"],
               "outside the range of the criterion" if d["margin"] is None else f"exit pressure {d['margin']:.2f} times the separation pressure (Schmucker), limit {lim['margin']:g}"),
            _c(FLOW, None, "not run")]
    if d["d_cf_friction"] is None:
        rows.append(_c("friction", None, out["wall"]))
    if out["better"] and out["range_edges"]:
        rows.append(_c(EDGE, None, "at the edge: " + ", ".join(out["range_edges"])))
    if out["start_refused"]:
        rows.append(_c("the starting nozzle was allowed", None, out["start_refused"]))
    return rows


def check_print(cfg, out):
    """The 3-D print check of the cooling channels (geometry/printcheck.py) on both designs, and both contours for a picture."""
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.geometry.printcheck import print_check
    r_t = 0.5 * out["start"]["exit_diameter"] / math.sqrt(out["start"]["eps"])
    pair = dict(start=cfg, **({"best": apply(cfg, out)} if out["better"] else {}))
    out["contours"] = {}
    for who, c in pair.items():
        con = analyze(_bare(c, r_t=r_t), run_regen=False).contour
        out["contours"][who] = dict(x=[float(v) for v in con.x], r=[float(v) for v in con.r])
    rows = [k for k in out["checks"] if k["name"] != PRINT]
    if out["best"] is None:
        return dict(out, checks=rows)
    if not cfg.cooling:
        row = _c(PRINT, None, "the design has no cooling channels")
    else:
        try:
            got = {who: print_check(c) for who, c in pair.items()}
            last = got["best" if out["better"] else "start"]
            out["print"] = {who: {k: float(r[k]) for k in ("min_overhang_deg", "liner_min_mm", "rib_min_mm", "width_min_mm", "closeout_min_mm") if r.get(k) is not None} for who, r in got.items()}
            row = _c(PRINT, not last["violations"], ". ".join(last["violations"]) or f"largest overhang {90 - last['min_overhang_deg']:.1f} deg from vertical, rib {last['rib_min_mm']:.2f} mm, channel width {last['width_min_mm']:.2f} mm, liner {last['liner_min_mm']:.2f} mm")
            if last["violations"] and got["start"]["violations"]:
                row["detail"] += ". The starting design fails this check as well"
        except (ValueError, RuntimeError) as ex:
            row = _c(PRINT, None, str(ex))
    at = next(i for i, k in enumerate(rows) if k["name"] == "steepest wall") + 1
    out["checks"] = rows[:at] + [row] + rows[at:]
    return out


def check_flow(cfg, out, progress=lambda f, text: None):
    """Both nozzles in the 2-D flow solver on two meshes. The gain counts when it is larger than the change between the meshes. Keeps the wall
    pressure of the finer mesh, and checks separation with it: the rating takes the exit pressure of one-dimensional flow."""
    from bsep_sim.cfd import euler2d
    from bsep_sim.engine.analysis import analyze
    out["checks"] = [c for c in out["checks"] if c["name"] != FLOW]
    if not out["better"]:
        out["checks"].append(_c(FLOW, None, "the starting nozzle stays, there is no gain to check"))
        return out
    r_t = out["changes"]["chamber.r_t"]
    pair = dict(start=analyze(_bare(cfg, r_t=r_t), run_regen=False), best=analyze(_bare(apply(cfg, out), r_t=r_t), run_regen=False))
    got, walls = {}, {}
    pc, pa = cfg.operating.pc, cfg.operating.p_amb
    for i, (who, res) in enumerate(pair.items()):
        for j, q in enumerate(("fast", "fine")):
            progress((2 * i + j) / 4, f"2-D flow, {who}, {q} mesh")
            f = euler2d.from_engine(res, p_amb=pa, quality=q)
            got[who, q] = float(f.summary["thrust_amb"] / f.summary["mdot"])
        w = f.wall
        walls[who] = dict(x=[float(v) for v in w["x"]], p_over_pc=[float(v) for v in np.asarray(w["p"]) / pc], exit_p=float(w["p"][-1]), exit_mach=float(w["mach"][-1]))
        walls[who]["margin"] = _margin(walls[who]["exit_p"], walls[who]["exit_mach"], pa)
    gain = {q: got["best", q] / got["start", q] - 1 for q in ("fast", "fine")}
    mesh = max(abs(got[w, "fine"] / got[w, "fast"] - 1) for w in pair)
    b, s = out["best"], out["start"]
    drag = 0.0 if b["d_cf_friction"] is None else (b["d_cf_friction"] - s["d_cf_friction"]) / s["cf"]
    net = gain["fine"] - drag
    out["flow"] = dict(gain_fast=gain["fast"], gain_fine=gain["fine"], mesh=mesh, friction=drag, net=net, predicted=b["cf_inviscid"] / s["cf_inviscid"] - 1,
                       thrust_per_mdot={who: got[who, "fine"] for who in pair}, wall=walls)
    text = f"{100 * net:+.2f} % after friction, change between the meshes {100 * mesh:.2f} %"
    if out["start_refused"]:                        # the new bell is there to meet a limit, so a loss against the start is no failure
        out["checks"].append(_c(FLOW, None, f"{text}. The starting nozzle was not allowed: {out['start_refused']}"))
    else:
        out["checks"].append(_c(FLOW, net > mesh, text))
    m = walls["best"]["margin"]
    out["checks"] = [c for c in out["checks"] if c["name"] != SEP2] + [_c(SEP2, None if m is None else m >= out["limits"]["margin"], "outside the range of the criterion" if m is None else
                     f"exit wall at {walls['best']['exit_p'] / 1e5:.3f} bar, {m:.2f} times the separation pressure (Schmucker), limit {out['limits']['margin']:g}")]
    return out


def _margin(p, mach, pa):
    """Exit wall pressure over the Schmucker separation pressure, None outside its range of Mach number."""
    from bsep_sim.nozzle import separation as sep
    try:
        return float(p / (sep.psep_over_pa("schmucker", mach=mach) * pa))
    except ValueError:
        return None


def check_engine(cfg, out, res=None):
    """Whole analysis of both designs, with cooling when there is any: what else the new bell changes."""
    from bsep_sim.engine.analysis import analyze
    if not out["better"]:
        return out
    strip = lambda c: c.model_copy(update=dict(transient=None, injector=None))  # noqa: E731
    a, b = analyze(strip(cfg)), analyze(strip(apply(cfg, out)))
    keys = {"T_wg_max": "highest hot-wall temperature, K", "q_max": "highest heat flux, W/m2", "Q_jacket": "heat to the coolant, W", "min_sf_yield": "lowest safety factor on yield"}
    keys.update({k: "pressure drop of a cooling circuit, Pa" for k in a.summary if k.endswith("_dp") and k.startswith("c")})
    out["engine"] = {k: dict(meaning=t, start=float(a.summary[k]), best=float(b.summary[k])) for k, t in keys.items() if k in a.summary and k in b.summary}
    return out
