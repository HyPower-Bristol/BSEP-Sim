# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The calculation tiers. Pure functions of the inputs: no results are stored between requests except a small
in-process cache of the cooling march keyed by every input that can change it (so an unchanged march is reused, never
looked up by name).

tier 1  performance, geometry, channel sections, printability, feed budget without the jacket   (tens of ms)
tier 2  cooling march at the chosen stations, wall temperatures, pressure drop, limits, hand checks (about a second)
"""
from __future__ import annotations

import copy
import functools
import hashlib
import json
import math
import time
from collections import OrderedDict

import numpy as np

from bsep_sim import quiet
from bsep_sim.engine import analysis as an
from bsep_sim.engine.config import EngineConfig, check_limits
from bsep_sim.engine import print_limits, size_limits
from bsep_sim.engine.print_limits import closeout, section_arrays
from bsep_sim.heat import wall_section
from bsep_sim.server import inputs, quantities
from bsep_sim.server.jsonio import clean

quiet.known()

T_STRENGTH_END = 1255.0     # K, end of the held IN718 tensile data (docs/sources/structures/in718-above-1255K.md)
T_MELT = 1533.0             # K, IN718 start of melting
RIB_WARN = 2.0e-3           # m, starting value with no standard behind it (UNVALIDATED)
BASE_LIMITS = {"fuel_p_margin": dict(min=0.0, unit="Pa", label="Fuel pressure to spare", source="feed budget: delivery minus requirement"),
               "ox_p_margin": dict(min=0.0, unit="Pa", label="Oxidiser pressure to spare", source="feed budget: delivery minus requirement")}
LPBF_IN718_LIMITS = {
    # Generic limits for a laser powder bed fused IN718 regen chamber: the profile `lpbf_in718`, carried only by designs that name it (limits_profile).
    # name: dict(max|min, unit, source). Editable per request through options.limits; not model outputs.
    "T_wg_max": dict(max=T_STRENGTH_END, unit="K", label="Peak hot-wall temperature", source="end of the held IN718 tensile data"),
    "T_wg_melt": dict(max=T_MELT, unit="K", label="Peak hot-wall temperature (melt)", source="IN718 start of melting", metric="T_wg_max"),
    "fuel_p_margin": dict(min=0.0, unit="Pa", label="Fuel pressure to spare", source="feed budget: delivery minus requirement"),
    "liner_min": dict(min=0.8e-3, unit="m", label="Liner thickness", source="typical LPBF minimum wall"),
    "channel_min": dict(min=1.0e-3, unit="m", label="Smallest channel dimension", source="typical LPBF powder-removal limit"),
    "roof_min": dict(min=35.0, unit="deg", label="Channel roof angle from horizontal, as printed", source="typical LPBF limit: an overhang past 55 deg from vertical needs support"),
    "rib_min": dict(min=0.8e-3, unit="m", label="Rib between channels (normal)", source="typical LPBF printable floor"),
    "closeout_min": dict(min=0.8e-3, unit="m", label="Closeout thickness", source="typical LPBF minimum wall"),
}
DEFAULT_LIMITS = LPBF_IN718_LIMITS
_CACHE: "OrderedDict[str, object]" = OrderedDict()
_CACHE_MAX = 6
_FEED_ONLY = ("p_fuel_delivery", "p_ox_delivery", "mdot_fuel_max", "mdot_ox_max", "dp_lines_fuel", "dp_lines_ox", "path_fuel", "path_ox", "dp_lines_note_fuel", "dp_lines_note_ox")


# --- helpers --------------------------------------------------------------------------------------------------------
def _ms(t0):
    return round((time.perf_counter() - t0) * 1e3, 1)


def _f(x):
    return None if x is None else float(x)


def lenient(d):
    """A validated config even when chamber.thrust / chamber.r_t is not yet settled (quantity states decide it)."""
    probe = inputs.normalise(d)
    ch = probe.setdefault("chamber", {})
    if not isinstance(ch, dict):
        raise inputs.InputError([dict(path="chamber", message="expected an object")])
    if ch.get("thrust") is None and ch.get("r_t") is None:
        ch["thrust"] = 1.0
    elif ch.get("thrust") is not None and ch.get("r_t") is not None:
        ch["r_t"] = None
    cfg, errs = inputs.validate(probe)
    if cfg is None:
        raise inputs.InputError(errs)
    return cfg


def split_states(states):
    """{key: spec} -> (core quantity states, other-path states, report). Every input may carry a state; the core set is solved
    by quantities.py (to be switched to optimise/problem.py), other paths accept `fixed` (the config value) and `limit` on a
    metric name; range / solve / target on other paths are reported as not wired yet and the value is held."""
    core, other, report = {}, {}, []
    for k, v in (states or {}).items():
        spec = v if isinstance(v, dict) else dict(state="fixed", value=v)
        if k in quantities.CORE:
            core[k] = spec
        else:
            other[k] = spec
            s = spec.get("state", "fixed")
            report.append(dict(key=k, state=s, applied=s == "fixed",
                               message=None if s == "fixed" else f"state {s} on {k} is not wired yet in the live server. The value is held fixed"))
    return core, other, report


def resolve_states(d, quant):
    """Apply quantity states to the config dict. -> (config dict, info | None). Raises quantities.StateError."""
    if quant is not None and not isinstance(quant, dict):
        raise inputs.InputError([dict(path="states", message="expected an object of quantity states")])
    core, other, report = split_states(quant)
    if not core:
        return d, (dict(values={}, states={}, patch={}, unknown=[], equations=[], solved={}, limits=[], other=report) if report else None)
    d = inputs.normalise(d)
    cfg = lenient(d)
    quant = core
    info = quantities.solve(cfg, quant)
    d = copy.deepcopy(d)
    eps0 = (d.get("chamber") or {}).get("eps")
    for p, v in info["patch"].items():
        inputs.set_path(d, p, v)
    ch = d.get("chamber") or {}
    if ch.get("lambda_div") is not None and eps0 and abs(ch.get("eps", eps0) / eps0 - 1) > 1e-6:
        ch["lambda_div"] = None         # the stored shape loss belongs to the bell it was worked out for
    info["other"] = report
    return d, info


def evaluate_limits(values, limits, low=None):
    """low: metric -> why its value is only an upper bound of the real one. A lower limit it meets is then not checked: ok None.
    values: name -> number; limits: name -> dict(min,max,...) (merged over DEFAULT_LIMITS by the caller)."""
    out = []
    for name, lim in limits.items():
        key = lim.get("metric", name)
        v = values.get(key)
        if v is None:
            continue
        lo, hi = lim.get("min"), lim.get("max")
        if lo is None and hi is None:
            continue        # no number, no check: a row here would read as passed
        tol = 1e-9      # float round-off only: a value that equals its limit to 9 digits is at the limit (L* 1.1999999999999997 against 1.2)
        ok = (lo is None or v >= lo - tol * max(1.0, abs(lo))) and (hi is None or v <= hi + tol * max(1.0, abs(hi)))
        out.append(dict(name=name, label=lim.get("label", name), value=float(v), min=lo, max=hi, unit=lim.get("unit", ""),
                        ok=None if ok and key in (low or {}) else bool(ok), source=lim.get("source", "request"),
                        **(dict(not_checked=low[key]) if key in (low or {}) else {})))
    return out


PROFILES = {"lpbf_in718": LPBF_IN718_LIMITS}
# melting is material physics, not a project limit: start of melting (solidus) of the liner where the repository holds it
SOLIDUS = {"IN718": (1533.0, "IN718 start of melting (solidus 1533 to 1570 K, docs/sources/structures/in718-above-1255K.md)"),
           "IN718_wrought_Haynes": (1533.0, "IN718 start of melting (solidus 1533 to 1570 K, docs/sources/structures/in718-above-1255K.md)")}


# end of the held strength (tensile) data of a liner: a hot-wall limit a new design can start from (kept with its source)
STRENGTH_END = {k: (T_STRENGTH_END, "end of the held IN718 tensile data") for k in ("IN718", "IN718_wrought_Haynes")}


def _registry(liner):
    from bsep_sim.materials import registry
    try:
        return registry.get(liner)
    except ValueError:
        return None


def strength_end(liner):
    """(K, source) hot-wall limit of a liner material with its basis, or None when none is held (IN718: end of the held tensile data;
    any other condition: the sourced T_wg_limit of its registry entry)."""
    if liner in STRENGTH_END:
        return STRENGTH_END[liner]
    m = _registry(liner)
    return (float(m.T_wg_limit), m.T_wg_limit_basis) if m is not None and m.T_wg_limit is not None else None


def melting_data(liner):
    """(solidus K, source) of a liner material, or None when none is held (registry T_melt with its kind)."""
    if liner in SOLIDUS:
        return SOLIDUS[liner]
    m = _registry(liner)
    return (float(m.T_melt), f"{m.T_melt_kind} ({liner}, bsep_sim.materials.registry)") if m is not None and m.T_melt is not None else None


def _family(name):
    return str(name).split("_")[0]


def limit_material(entry):
    """Material family a typed hot-wall limit was given for: its `material`, else the first liner family named in its source text, else None."""
    from bsep_sim.engine.config import LINERS
    if entry.get("material"):
        return _family(entry["material"])
    src = str(entry.get("source") or "")
    return next((f for f in dict.fromkeys(_family(n) for n in LINERS) if f in src), None)


def held_wall_limit(liner):
    """(K, basis) of the hot-wall limit in the material registry, or None when none is held."""
    m = _registry(liner)
    return None if m is None or m.T_wg_limit is None else (float(m.T_wg_limit), m.T_wg_limit_basis)


def typed_wall_limit(cfg):
    """The design's own `limits.T_wg_max` against its liner: (use it, reason when it is not used). One rule: the design's own limit applies when it is
    stricter than the limit held for the liner, else the held one applies. With nothing held for the liner, the own limit applies only if it was given for
    that material. An entry that names no material counts as one for IN718, the default liner."""
    e = (getattr(cfg, "limits", None) or {}).get("T_wg_max")
    if not isinstance(e, dict) or e.get("max") is None:
        return True, None
    liner = getattr(cfg, "liner", None)
    owner, held = limit_material(e), held_wall_limit(liner)
    if held:
        if e["max"] <= held[0]:
            return True, None
        return False, f"the design file's {e['max']:g} K " + (f"belongs to {owner} and the liner is {liner}" if owner and owner != _family(liner) else f"is above the {held[0]:g} K held for {liner}")
    if (owner or "IN718") == _family(liner):
        return True, None
    return False, f"the design file's {e['max']:g} K " + (f"belongs to {owner} and the liner is {liner}" if owner else f"names no material, add `material` to it if it was measured on {liner}")


def wall_limit_flag(cfg, lim):
    """One line for the flags when the hot-wall limit is not the typed one or when nothing is held to check against, else None."""
    if getattr(cfg, "cooling", None) is None:
        return None
    _, why = typed_wall_limit(cfg)
    w = lim.get("T_wg_max") or {}
    if w.get("max") is None:
        return f"Hot wall: NOT CHECKED against a strength limit: none is held for {cfg.liner}" + (f" ({why})" if why else "")
    return f"Hot wall: limit {w['max']:g} K from {cfg.liner}: {why}" if why else None


def study_wall_note(base, target_limit):
    """Note when a study or the fixes task works to a hot-wall limit above the one held for the liner of its design, else None."""
    held = held_wall_limit((base or {}).get("liner", "IN718"))
    if target_limit is None or not held or target_limit <= held[0] * (1 + 1e-3):          # a study form rounds the limit to 1 K
        return None
    return f"hot-wall limit {target_limit:g} K is above the {held[0]:g} K held for {(base or {}).get('liner', 'IN718')}: meeting it does not show that the wall holds"


MELT_GUARD_LABEL = "Hot wall below melting (always checked)"


def study_limit_defaults(cfg, lim):
    """Limits a new optimiser study starts with, each with its source (`lim` = merged_limits of the design). A cooled design gets a
    hot-wall limit: its own if it has one, else the end of the held strength data of its liner, else the liner's melting point;
    with a feed block, fuel pressure to spare as well. Nothing here is invented: every value is a held number or the design's own."""
    if getattr(cfg, "cooling", None) is None:
        return dict(limits=[], wall_note=None, melting=None)
    out, note = [], None
    own = lim.get("T_wg_max") or {}
    liner = getattr(cfg, "liner", None)
    se, md = strength_end(liner), melting_data(liner)
    if own.get("max") is not None:
        mine = ((getattr(cfg, "limits", None) or {}).get("T_wg_max") or {}).get("max") is not None and typed_wall_limit(cfg)[0]
        out.append(dict(metric="T_wg_max_K", op="<=", limit=float(own["max"]), kind="wall", label="Peak hot-wall temperature (K)",
                        source=("this design's own limit: " if mine else "") + str(own.get("source") or "set for this design")))
    elif se:
        out.append(dict(metric="T_wg_max_K", op="<=", limit=float(se[0]), kind="wall", label="Peak hot-wall temperature (K)", source=se[1]))
    elif md:
        out.append(dict(metric="T_wg_max_K", op="<=", limit=float(md[0]), kind="wall", label="Peak hot-wall temperature (K)", source=md[1]))
    else:
        note = f"No hot-wall limit and no melting point is held for liner {liner}: the study cannot check the wall."
    if getattr(cfg, "feed", None) is not None:
        fm = lim.get("fuel_p_margin") or {}
        if fm.get("min") is not None:
            out.append(dict(metric="pressure_margin_bar", op=">=", limit=float(fm["min"]) / 1e5, kind="feed", label="Fuel delivery pressure to spare (bar)",
                            source=str(fm.get("source") or "feed budget")))
    return dict(limits=out, wall_note=note, melting=None if not md else dict(limit=float(md[0]), source=md[1]))


def study_melt_guard(base, constraints):
    """The melting-point constraint a study must carry whatever limits the person left in: None when the base has no cooling or its liner has
    no melting point held, or when a constraint on the peak hot wall at or under the melting point is already there."""
    base = base or {}
    md = melting_data(base.get("liner", "IN718"))
    if not md or not base.get("cooling"):
        return None
    for c in constraints or []:
        if c.get("metric") == "T_wg_max_K" and c.get("op") == "<=" and c.get("limit") is not None and float(c["limit"]) <= md[0]:
            return None
    return dict(metric="T_wg_max_K", op="<=", limit=float(md[0]), label=MELT_GUARD_LABEL)


def merged_limits(opt, cfg=None):
    """Limits of this design: the feed margin always, then its named profile, then its own `limits`, then the request's. The hot wall of a cooled design is
    always held to the limit of its liner, where one is held: a stricter number replaces it, a looser or missing one does not."""
    if opt is not None and not isinstance(opt, dict):
        raise inputs.InputError([dict(path="options.limits", message="expected an object")])
    for k, v in (opt or {}).items():
        for side in ("min", "max") if isinstance(v, dict) else ():
            if v.get(side) is not None and (isinstance(v[side], bool) or not isinstance(v[side], (int, float))):
                raise inputs.InputError([dict(path=f"options.limits.{k}.{side}", message="expected a number")])
    try:
        check_limits(opt)
    except ValueError as e:
        raise inputs.InputError([dict(path="options.limits", message=str(e))]) from e
    lim = copy.deepcopy(BASE_LIMITS)
    prof = getattr(cfg, "limits_profile", None)
    if prof:
        if prof not in PROFILES:
            raise ValueError(f"unknown limits profile {prof!r}. One of {sorted(PROFILES)}")
        lim.update(copy.deepcopy(PROFILES[prof]))
    liner = getattr(cfg, "liner", None)
    if liner is not None and not str(liner).startswith("IN718"):
        lim.pop("T_wg_max", None)        # the profile's hot-wall limit is the end of the held IN718 data; another liner has its own (or none held)
        se = strength_end(liner)
        if se:
            lim["T_wg_max"] = dict(max=se[0], unit="K", label="Peak hot-wall temperature", source=se[1])
    md = melting_data(liner) if cfg is not None else None
    if md:
        lim["T_wg_melt"] = dict(max=md[0], unit="K", label="Peak hot-wall temperature (melting)", source=md[1], metric="T_wg_max")
    use, why = typed_wall_limit(cfg) if cfg is not None else (True, None)
    for k, v in (getattr(cfg, "limits", None) or {}).items():
        if k == "T_wg_max" and not use:
            held = held_wall_limit(liner)
            lim.pop(k, None)
            if held:
                lim[k] = dict(max=held[0], unit="K", label="Peak hot-wall temperature", source=f"{held[1]}; {why}")
        elif isinstance(v, dict):
            lim[k] = {**lim.get(k, {}), **{a: b for a, b in v.items() if a in ("min", "max", "unit", "label", "source", "metric")}}
        elif v is None:
            lim.pop(k, None)
    for k, v in (size_limits.normalise(opt) or {}).items():
        if isinstance(v, dict):
            lim[k] = {**lim.get(k, {}), **{a: b for a, b in v.items() if a in ("min", "max", "unit", "label", "source", "metric")}}
        elif v is None:
            lim.pop(k, None)
    held = held_wall_limit(liner) if getattr(cfg, "cooling", None) is not None else None
    mine = (lim.get("T_wg_max") or {}).get("max")
    if held and (mine is None or mine > held[0]):
        lim["T_wg_max"] = dict(max=held[0], unit="K", label="Peak hot-wall temperature", source=(strength_end(liner) or held)[1])
    return lim


def print_allowance(cfg, opt=None):
    """What is printed outside the gas path, m: `allowance` of limits.print_height in the request, else in the design. merged_limits does not carry it."""
    for lim in (opt, getattr(cfg, "limits", None)):
        v = ((lim or {}).get("print_height") or {}).get("allowance") if isinstance(lim, dict) else None
        if v is not None:
            return float(v)
    return 0.0


# --- tier 1 ---------------------------------------------------------------------------------------------------------
def _printability(k, xs, cols, lim, problems):
    a = {c: np.asarray(v, float) for c, v in cols.items()}
    ok = np.isfinite(a["rib"])
    r = dict(valid_stations=int(ok.sum()), problems=problems[:10])
    if ok.any():
        i_rib = int(np.nanargmin(a["rib"]))
        i_tip, i_rf = int(np.nanargmin(a["rib_tip"])), int(np.nanargmin(a["roof_deg"]))
        widest = np.fmax(a["rib"], a["rib_tip"])
        i_max = int(np.nanargmax(widest))
        r.update(min_rib_tip=float(a["rib_tip"][i_tip]), min_rib_tip_x_mm=float(xs[i_tip]) * 1e3,
                 min_roof_deg=float(a["roof_deg"][i_rf]), min_roof_x_mm=float(xs[i_rf]) * 1e3, build=k.build)
        r.update(min_rib=float(a["rib"][i_rib]), min_rib_x_mm=float(xs[i_rib]) * 1e3,
                 max_rib=float(widest[i_max]), max_rib_x_mm=float(xs[i_max]) * 1e3,
                 min_width=float(np.nanmin(a["width"])), min_height=float(np.nanmin(a["height"])),
                 min_liner=float(np.nanmin(a["wall"])), max_aspect=float(np.nanmax(a["height"] / a["width"])),
                 min_channel=float(min(np.nanmin(a["width"]), np.nanmin(a["height"]))),
                 max_channels=int(np.nanmax(a["n_channels"])), min_channels=int(np.nanmin(a["n_channels"])),
                 gable_deg=k.roof_gable_deg, fillet=k.corner_fillet, ra=k.ra,
                 max_helix_deg=float(np.nanmax(a["helix_deg"])))
        cap = lim["rib_max"].get("max") if "rib_max" in lim else RIB_WARN
        r["rib_warning"] = dict(max_rib=r["max_rib"], x_mm=r["max_rib_x_mm"], limit=cap, set="rib_max" in lim,
                                ok=cap is None or r["max_rib"] <= cap * (1 + 1e-9))
    checks = []
    for name, key in (("rib_min", "min_rib"), ("liner_min", "min_liner"), ("channel_min", "min_channel"), ("roof_min", "min_roof_deg")):
        if name in lim and key in r:
            checks += evaluate_limits({key: r[key]}, {name: dict(lim[name], metric=key)})
    if "rib_min" in lim and "min_rib_tip" in r:
        # the metal between the gabled roof tips is thinner than the mid-height rib; same floor
        tip = evaluate_limits({"min_rib_tip": r["min_rib_tip"]}, {"rib_tip_min": dict(lim["rib_min"], metric="min_rib_tip", label="Rib at the roof tip (normal)")})
        for c in tip:
            c["x_mm"] = r.get("min_rib_tip_x_mm")
        checks += tip
    r["checks"] = checks
    r["within_limits"] = bool(not problems and all(c["ok"] for c in checks))
    return r


def tier1(cfg: EngineConfig, quant=None, limits=None, geometry_points=200, info=None):
    """Everything that needs no coolant march. The cooling, losses and structures blocks are not evaluated here."""
    t0 = time.perf_counter()
    lim = merged_limits(limits, cfg)
    if any("rib_max" in d and d["rib_max"] is None for d in (cfg.limits or {}, limits or {})):
        lim["rib_max"] = dict(max=None)                 # null switches the warning off; absent means RIB_WARN
    c1 = cfg.model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None, injector_face=None, screens=None))
    res = an.analyze(c1)
    o, ch, s, con = cfg.operating, cfg.chamber, res.summary, res.contour
    p = res.perf
    pe = an.exit_pressure(res)
    perf = dict(
        pc=o.pc, of=o.of, eps=ch.eps, tc=p.tc, mw=p.mw_chamber, gamma=p.gamma_chamber, cstar_ideal=p.cstar, cstar=res.cstar,
        eta_cstar=o.eta_cstar, isp_vac_ideal=p.isp_vac, cf_vac=p.cf_vac, cf_amb=res.cf_amb, isp_sl=res.isp_sl,
        isp_sl_div=s.get("isp_sl_div"), lambda_div=s.get("lambda_div"), moc_theta_arc_deg=s.get("moc_theta_arc_deg"), moc_mach_design=s.get("moc_mach_design"), moc_lambda_div=s.get("moc_lambda_div"), moc_theta_exit_deg=s.get("moc_theta_exit_deg"), moc_mach_lip=s.get("moc_mach_lip"), moc_pa_optimum=s.get("moc_pa_optimum"),
        bell_theta_n_deg=s.get("bell_theta_n_deg"), bell_theta_e_deg=s.get("bell_theta_e_deg"), thrust=res.thrust, mdot=res.mdot,
        mdot_fuel=res.mdot_fuel, mdot_ox=res.mdot_ox, pe=pe, pe_over_pamb=pe / o.p_amb,
        pe_over_psep=s.get("pe_over_psep"), separated=bool(s.get("nozzle_separated")), cd_throat=s.get("cd_inviscid"),
        losses_pending=cfg.losses is not None)
    A_t = math.pi * con.r_t ** 2
    seg = [dict(name=n, x0_mm=a * 1e3, x1_mm=b * 1e3) for n, a, b in con.segments]
    geom = dict(r_t=con.r_t, d_t=2 * con.r_t, A_t=A_t, A_e=A_t * ch.eps, d_e=2 * float(con.r[-1]), r_c=float(con.r[0]),
                d_c=2 * float(con.r[0]), A_c=math.pi * float(con.r[0]) ** 2, length=con.x_exit - con.x_injector,
                x_injector=con.x_injector, x_exit=con.x_exit, l_star=con.l_star(), v_chamber=con.chamber_volume(),
                contour_x_mm=con.x * 1e3, contour_r_mm=con.r * 1e3, segments=seg)
    circuits, printable, flags = [], True, [f for f in [wall_limit_flag(cfg, lim)] if f]
    for i, k in enumerate(cfg.cooling or []):
        n = min(int(k.n_stations), geometry_points)
        xs, cols, problems = section_arrays(res, k, n)
        pr = _printability(k, xs, cols, lim, problems)
        if i == 0 and "print_height" in lim:
            # printed height = gas path plus what the design adds outside it (base plate, flange, stock), given with the limit
            ph = float(con.x_exit - con.x_injector) + print_allowance(cfg, limits)
            pr["print_height_mm"] = ph * 1e3
            pr["checks"] += evaluate_limits({"print_height": ph}, {"print_height": lim["print_height"]})
            pr["within_limits"] = bool(pr["within_limits"] and all(c["ok"] for c in pr["checks"]))
        if i == 0 and "closeout_min" in lim:
            tc = closeout(cfg)
            if tc is None:
                flags.append("Closeout: print limit NOT CHECKED, the design gives no closeout thickness (structures.closeout_thickness)")
            else:
                pr["checks"] += evaluate_limits({"closeout": tc}, {"closeout_min": dict(lim["closeout_min"], metric="closeout")})
                pr["within_limits"] = bool(pr["within_limits"] and all(c["ok"] for c in pr["checks"]))
        printable &= pr["within_limits"]
        for pb in problems[:3]:
            flags.append(f"circuit {i}: {pb['message']} (x = {pb['x_mm']:.1f} mm)")
        if "rib_warning" in pr and not pr["rib_warning"]["ok"]:
            rw = pr["rib_warning"]
            flags.append(f"RIBS: circuit {i}: rib width {rw['max_rib'] * 1e3:.2f} mm at x = {rw['x_mm']:.1f} mm exceeds limit {rw['limit'] * 1e3:.2f} mm")
        circuits.append(dict(index=i, coolant=k.coolant, layout=k.layout, n_channels=k.n_channels, n_stations=k.n_stations,
                             sections=dict(x_mm=xs * 1e3, r_mm=np.asarray(cols["r"]) * 1e3, width_mm=np.asarray(cols["width"]) * 1e3,
                                           height_mm=np.asarray(cols["height"]) * 1e3, wall_mm=np.asarray(cols["wall"]) * 1e3,
                                           rib_mm=np.asarray(cols["rib"]) * 1e3, pitch_mm=np.asarray(cols["pitch"]) * 1e3,
                                           area_mm2=np.asarray(cols["area"]) * 1e6, n_channels=cols["n_channels"],
                                           helix_deg=cols["helix_deg"], apex_mm=np.asarray(cols["apex"]) * 1e3, apex_y_mm=np.asarray(cols["apex_y"]) * 1e3,
                                           rib_tip_mm=np.asarray(cols["rib_tip"]) * 1e3, roof_deg=cols["roof_deg"], points=n),
                             printability=pr))
    feed = _feed_no_jacket(cfg, res)
    values = dict(l_star=geom["l_star"], throat_diameter=geom["d_t"], exit_diameter=geom["d_e"], length=geom["length"])
    prop = {k: s[k] for k in ("n2o_T_tank", "n2o_p_sat", "n2o_rho_liquid", "n2o_T_reduced", "n2o_p_sat_margin") if k in s}
    out = dict(tier=1, perf=perf, propellant=prop, geometry=geom, circuits=circuits, feed=feed, within_limits=bool(printable),
               flags=flags + [f for f in res.flags if not f.startswith(("T0 =",) + (an.BUDGET_FLAGS if cfg.cooling else ()))],          # the budget of a cooled design comes with its jacket drop in tier 2
               limits=evaluate_limits(values, {k: {"unit": "m", "label": size_limits.NAMES[k][1] if k in size_limits.NAMES else k, **v} for k, v in lim.items() if k in values}), limit_defs=lim,
               study_limits=study_limit_defaults(cfg, lim), timing_ms=_ms(t0))
    if ch.divergent in ("tic", "toc") and not ch.contour_xr and s.get("moc_theta_arc_deg"):
        try:
            out["moc_net"] = _moc_net(cfg, s.get("moc_mach_design"), con)
        except ValueError as e:
            out["flags"].append(f"characteristic net not drawn: {e}")
    if info is not None:
        out["quantities"] = dict(values=info["values"], states=info["states"], solved=info["solved"], limits=info["limits"],
                                 unknown=info["unknown"], equations=info["equations"], other=info.get("other", []))
    return out


def _moc_net(cfg, M_D, con):
    """Characteristic net behind the bell contour, in mm from the throat plane: C- lines of the throat-arc expansion and of the
    turning region, the A-E line, and the points T (end of the throat arc) and A (axis, design Mach). Lines are cut where they
    meet the wall or the exit plane. Lines are lists of [x, r]."""
    from bsep_sim.engine.analysis import moc_gamma
    from bsep_sim.geometry import moc, rao
    c = cfg.chamber
    if c.divergent == "toc":
        kern, turn, mk = rao.net(*rao.key(moc_gamma(cfg), c.r1_over_rt, c.r2_over_rt, c.eps, c.l_frac))
    else:
        kern, turn, mk = moc.net(round(moc_gamma(cfg), 5), c.r2_over_rt, round(float(M_D), 6), R1=c.r1_over_rt if c.moc_start == "transonic" else None)
    sc, xe = con.r_t * 1e3, float(con.x_exit) * 1e3
    wx, wr = np.asarray(con.x) * 1e3, np.asarray(con.r) * 1e3

    def gap(x, r):
        return r - float(np.interp(x, wx, wr)) if 0.0 <= x <= xe else 1.0

    def edge(a, b):
        lo, hi = 0.0, 1.0        # a is inside, b is outside: bisect the crossing
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            if gap(a[0] + mid * (b[0] - a[0]), a[1] + mid * (b[1] - a[1])) <= 1e-9:
                lo = mid
            else:
                hi = mid
        return [round(a[0] + lo * (b[0] - a[0]), 3), round(a[1] + lo * (b[1] - a[1]), 3)]

    def clip(lines):
        out = []
        for ln in lines:
            pts = [(float(x) * sc, float(r) * sc) for x, r in ln]
            run = []
            for k, (x, r) in enumerate(pts):
                if gap(x, r) <= 1e-3:
                    if not run and k and gap(*pts[k - 1]) > 1e-3:
                        run.append(edge((x, r), pts[k - 1]))       # entering from outside: start on the wall
                    run.append([round(x, 3), round(r, 3)])
                else:
                    if run and len(run) >= 1:
                        run.append(edge(pts[k - 1], (x, r)))       # leaving: end on the wall
                    if len(run) >= 2:
                        out.append(run)
                    run = []
            if len(run) >= 2:
                out.append(run)
        return out

    t = np.linspace(0, 1, 60)
    ae = clip([np.column_stack([np.interp(t, np.linspace(0, 1, len(mk["ae"])), mk["ae"][:, k]) for k in (0, 1)])])
    pt = lambda p: [round(float(p[0]) * sc, 3), round(float(p[1]) * sc, 3)]
    return dict(arc=clip(kern), turning=clip(turn), ae=ae[0] if ae else [], T=pt(mk["T"]), A=pt(mk["A"]),
                kind=c.divergent, mach_design=None if M_D is None else float(M_D), mu_deg=math.degrees(mk["mu"]),
                basis="axisymmetric method of characteristics, one gamma, " + ("uniform start at Mach 1.01" if c.divergent == "tic" and c.moc_start == "uniform" else
                                                                                 "started on the transonic flow of the throat arc"))


def _feed_no_jacket(cfg, res):
    f, o = cfg.feed, cfg.operating
    if f is None:
        return None
    from bsep_sim.engine import supply
    rows = {}
    for prop, deliv, dpi, lines, orf, mmax, mdot in (
            ("fuel", f.p_fuel_delivery, f.dp_inj_over_pc_fuel, f.dp_lines_fuel, f.dp_orifice_fuel, f.mdot_fuel_max, res.mdot_fuel),
            ("ox", f.p_ox_delivery, f.dp_inj_over_pc_ox, f.dp_lines_ox, f.dp_orifice_ox, f.mdot_ox_max, res.mdot_ox)):
        need = o.pc * (1 + dpi) + orf + lines
        rows[prop] = dict(delivery=deliv, injector_requirement=need, injector_dp=o.pc * dpi, lines=lines, orifice=orf,
                          available_for_jacket=deliv - need, mdot=mdot, mdot_max=mmax,
                          mdot_ok=None if mmax is None else bool(mdot <= mmax), not_included=supply.missing(cfg, prop), parts=supply.listed(cfg, prop))
    if cfg.cooling is None:
        rows["budget"] = supply.budget(res)
    rows["note"] = ("pressure available for the jacket and manifold drop = delivery - (Pc (1 + dP/Pc) + orifice + lines); "
                    "the jacket drop itself comes with the cooling march (tier 2)")
    return rows


# --- tier 2 ---------------------------------------------------------------------------------------------------------
def _march_key(cfg2):
    d = json.loads(cfg2.model_dump_json())
    for k in ("name", "structures", "transient", "injector", "losses", "feed_system", "igniter", "manifold_shape"):
        d.pop(k, None)
    if d.get("feed"):
        for k in _FEED_ONLY:
            d["feed"].pop(k, None)
    return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()


def analyse_cooled(cfg, table=True):
    """analyze() with the cooling march, no losses or structures. The IPA property table is used when allowed; if a
    state leaves the table, the direct model is used and the result says so. Returns (res, table_used, note)."""
    sc = cfg.screens.model_copy(update=dict(wall_section=False)) if cfg.screens is not None else None          # tier2 runs it: it needs the closeout of `structures`
    cfg2 = cfg.model_copy(update=dict(losses=None, structures=None, transient=None, screens=sc))
    key = _march_key(cfg2) + ("t" if table else "d")
    hit = _CACHE.get(key)
    if hit is not None:
        _CACHE.move_to_end(key)
        res = copy.copy(hit[0])
        res.summary, res.flags, res.config = dict(hit[0].summary), list(hit[0].flags), cfg2
        if cfg2.feed is not None:
            res.flags = [f for f in res.flags if not f.startswith("FEED")]
            an._budget(res)
        return res, hit[1], "march reused"
    used, note = table, ""
    try:
        res = an.analyze(cfg2, ipa_table=table, judge_wall=False)          # held to the limits of the design by judge_wall below
    except ValueError as e:
        if table and ("IPA table" in str(e) or "property table" in str(e)):
            res = an.analyze(cfg2, ipa_table=False, judge_wall=False)
            used, note = False, f"direct IPA model used, the state left the property table ({e})"
        else:
            raise
    _CACHE[key] = (res, used)
    while len(_CACHE) > _CACHE_MAX:
        _CACHE.popitem(last=False)
    return res, used, note


def judge_wall(res, cfg, limit, **k):
    """The hot wall of a cooled result against a limit, with the heat that spreads sideways (heat.wall_section.judge). cfg: the design with its structures
    block, which holds the closeout and which analyse_cooled leaves out. None without a limit."""
    return None if limit is None else wall_section.judge(res, limit, closeout=wall_section.closeout_of(cfg), **k)


def clear_cache():
    _CACHE.clear()


def _circuit_payload(res, i, c):
    legs = []
    ch = c["channels"]
    for j, leg in enumerate(c["legs"]):
        a = leg.arrays()
        x = a["x"]
        sec = []
        for xi in x:
            try:
                w, h, t, pitch, land, area, dh = ch.section(float(xi), float(res.contour.radius(xi)))
                sec.append((w, h, land))
            except ValueError:
                sec.append((float("nan"),) * 3)
        sec = np.asarray(sec)
        legs.append(dict(leg=j, x_mm=x * 1e3, q_MW_m2=a["q"] * 1e-6, T_wg=a["T_wg"], T_wc=a["T_wc"], T_b=a["T_b"], p_bar=a["p"] * 1e-5,
                         velocity=a["velocity"], h_c=a["h_c"], eta_fin=a["eta"], width_mm=sec[:, 0] * 1e3, height_mm=sec[:, 1] * 1e3,
                         rib_mm=sec[:, 2] * 1e3))
    k = c["cfg"]
    return dict(index=i, coolant=k.coolant, layout=k.layout, direction=k.direction, n_stations=k.n_stations, mdot=c["mdot"],
                p_in=c["p_in"], p_out=c["p_out"], dp=c["p_in"] - c["p_out"], T_in=k.T_in, T_out=c["T_out"], Q=c["Q"],
                x_range_mm=[v * 1e3 for v in c["x_range"]], dp_manifold=c.get("dp_manifold"), legs=legs)


def tier2(cfg: EngineConfig, options=None):
    """The cooling march and everything computed from it."""
    opt = options or {}
    t0 = time.perf_counter()
    if cfg.cooling is None:
        raise ValueError("no cooling circuit in the config: tier 2 needs cooling[0]")
    res, used_table, note = analyse_cooled(cfg, table=opt.get("table", True))
    if cfg.screens is not None and cfg.screens.wall_section:
        res = copy.copy(res)
        res.config, res.summary, res.flags = cfg, dict(res.summary), list(res.flags)
        wall_section.run(res)
    t_march = _ms(t0)
    st = an.stations(res)
    s = res.summary
    i = int(np.argmax(st["T_wg"]))
    j = int(np.argmax(st["T_wc"]))
    circuits = [_circuit_payload(res, n, c) for n, c in enumerate(res.circuits)]
    summ = dict(T_wg_max=s["T_wg_max"], T_wg_max_x_mm=float(st["x"][i]) * 1e3, T_wc_max=s["T_wc_max"], T_wc_max_x_mm=float(st["x"][j]) * 1e3,
                q_max=s["q_max"], q_max_x_mm=float(st["x"][int(np.argmax(st["q"]))]) * 1e3, Q_jacket=s["Q_jacket"], u_max=s["u_max"],
                T0_gas=s["T0_gas"], gas_side=getattr(res, "gas_side_label", None),
                coolant_T_out=circuits[0]["T_out"], jacket_dp=circuits[0]["dp"], p_in=circuits[0]["p_in"])
    for k in ("fuel_p_required", "fuel_p_margin", "fuel_p_not_included", "ox_p_required", "ox_p_margin", "ox_p_not_included", "q_rad_barrel", "q_rad_throat", "structures_ok", "structures_extrapolated_props",
              "chf_margin_min", "n2o_T_tank", "n2o_p_sat", "n2o_rho_liquid", "n2o_T_reduced", "n2o_p_sat_margin"):
        if k in s:
            summ[k] = s[k]
    summ.update({k: v for k, v in s.items() if k.startswith(("wall2d_", "coolant_Re_", "coolant_not_checked", "coolant_stations", "boil_"))})
    if getattr(res, "structures_missing", None):
        summ["structures_missing"] = list(res.structures_missing)
    lim = merged_limits(opt.get("limits"), cfg)
    keep = {k: v for k, v in lim.items() if k in ("T_wg_max", "T_wg_melt", "fuel_p_margin", "ox_p_margin")}
    from bsep_sim.engine import supply
    low = {f"{s}_p_margin": m for s in ("fuel", "ox") if cfg.feed is not None and (m := supply.missing_flag(s, supply.missing(cfg, s)))}
    jd = {k: judge_wall(res, cfg, keep[k]["max"]) for k in ("T_wg_max", "T_wg_melt") if (keep.get(k) or {}).get("max") is not None}
    two = max((t for t in [summ.get("wall2d_T_wg_max")] + [j.T_section for j in jd.values()] if t is not None), default=None)
    if two is not None and "T_wg_max" in jd:
        keep["wall2d_T_wg_max"] = dict(keep["T_wg_max"], label="Peak hot-wall temperature, 2-D section")
    limits = evaluate_limits(dict(T_wg_max=summ["T_wg_max"], wall2d_T_wg_max=two, fuel_p_margin=summ.get("fuel_p_margin"), ox_p_margin=summ.get("ox_p_margin")), keep, low)
    for r in limits:
        if r["name"] in jd:
            j = jd[r["name"]]
            r.update(value=j.T_wall, run=j.T_run, note=j.text(), close=j.open, ok=j.ok, judged=j.payload())          # value: hottest known, the run or the section. close: under the limit, but not a clear pass
    main = jd.get("T_wg_max") or jd.get("T_wg_melt")
    if main is not None:
        res = copy.copy(res)
        res.summary, res.flags = dict(res.summary), list(res.flags)
        wall_section.record(res, main)
        summ.update(main.summary())
    summ.update({k: v for k, v in s.items() if "_jacket_dp_add_" in k})
    if an.soot_layer(cfg):
        summ["soot_note"] = an.SOOT_SHORT
        w = next((r for r in limits if r["name"] == "T_wg_max"), None)
        if w is not None:
            w.update(note=an.SOOT_SHORT + (f". {w['note']}" if w.get("note") else ""), soot=True)
    pm = next((r for r in limits if r["name"] == "fuel_p_margin"), None)
    low = an.jacket_dp_short(s, "fuel")
    if pm is not None and low:
        pm.update(note=f"jacket drop can read low, {low}", close=bool(pm["ok"] is not False and pm["value"] - pm["min"] < s["fuel_jacket_dp_add_max"]))          # inside, by less than the worst measured ratio would take
    out = dict(tier=2, feed_budget=getattr(res, "feed_budget", None), summary=summ, circuits=circuits, limits=limits, melting=dict(liner=cfg.liner, held=melting_data(cfg.liner) is not None),
               flags=[f for f in [wall_limit_flag(cfg, lim)] if f] + list(res.flags),
               properties=dict(model="IPA table of the direct model (5 K x 5 bar, bilinear)" if used_table else "direct model",
                               table=bool(used_table), note=note),
               contour=dict(x_mm=res.contour.x * 1e3, r_mm=res.contour.r * 1e3))
    out["timing_ms"] = dict(march=t_march)
    if opt.get("hand_checks", True):
        t1 = time.perf_counter()
        out["hand_checks"] = hand_checks(res, cfg)
        out["timing_ms"]["hand_checks"] = _ms(t1)
    held = {k: lim[k] for k in ("rib_min", "channel_min", "roof_min", "closeout_min") if (lim.get(k) or {}).get("min") is not None}
    if held and opt.get("print_3d", True):                          # tier 1 checks the sections, this is the printed channel
        t1 = time.perf_counter()
        out["print_3d"] = [r for r in print_limits.rows(print_limits.measured(res, tc=closeout(cfg)), held) if r["name"] != "rib_tip"]
        out["timing_ms"]["print_3d"] = _ms(t1)
    out["timing_ms"]["total"] = _ms(t0)
    return out


def hand_checks(res, cfg=None):
    """Hand calcs of a cooled result. analyse_cooled drops the structures block (the march does not need it), so the user's config
    is passed to put it back: without it the Structures group is empty."""
    from bsep_sim.validation import handcalc as hc
    if cfg is not None and cfg.structures is not None and res.config.structures is None:
        res = copy.copy(res)
        res.config = res.config.model_copy(update=dict(structures=cfg.structures))
    checks = hc.engine_checks(res)
    return dict(rows=clean(hc.to_rows(checks)), summary=hc.summarise(checks), skipped=list(getattr(res, "handcalc_skipped", [])))


def delivered_losses(cfg, res=None):
    """Delivered-Isp losses (boundary layer, kinetics) on a cooled result; slow because of the kinetics march."""
    if cfg.losses is None:
        raise ValueError("no losses block in the config")
    res = res or analyse_cooled(cfg)[0]
    r = copy.copy(res)
    r.summary, r.flags, r.config = dict(res.summary), [], cfg
    an._losses(r)
    keys = ("isp_sl_div", "isp_sl_delivered", "d_isp_bl", "d_isp_kin", "eta_kin", "cf_sl_delivered", "bl_delta_star_exit_mm", "bl_delta_star_throat_mm", "eps_effective")
    return dict(tier="2b", delivered={k: r.summary.get(k) for k in keys}, flags=r.flags)


# --- convergence ----------------------------------------------------------------------------------------------------
def march_row(cfg: EngineConfig, n, options=None):
    """The results of one march at n stations per circuit."""
    c = cfg.model_copy(deep=True)
    for k in c.cooling:
        k.n_stations = n
    r = tier2(c, dict(options or {}, hand_checks=False, print_3d=False))
    s = r["summary"]
    return dict(n_stations=n, T_wg_max=s["T_wg_max"], T_wg_max_x_mm=s["T_wg_max_x_mm"], T_wc_max=s["T_wc_max"], dp=s["jacket_dp"],
                coolant_T_out=s["coolant_T_out"], Q_jacket=s["Q_jacket"], march_ms=r["timing_ms"]["march"])


def convergence(cfg: EngineConfig, n=None, options=None, tol=None, progress=None):
    """Run the march at N and 2N stations (N/2 and N when 2N is over the limit) and report the change in peak wall
    temperature and jacket pressure drop. Defaults for 'enough': peak wall within 1 K, pressure drop within 0.5 %."""
    tol = dict(T_wg_max=1.0, dp_rel=0.005, **(tol or {}))
    base = cfg.cooling[0].n_stations if n is None else int(n)
    lo, hi = (base, 2 * base) if 2 * base <= inputs.STATIONS[1] else (base // 2, base)
    if lo < inputs.STATIONS[0]:
        raise ValueError(f"need at least {inputs.STATIONS[0]} stations at the coarse level")
    rows = []
    for m in (lo, hi):
        if progress:
            progress(f"march at {m} stations")
        rows.append(march_row(cfg, m, options))
    a, b = rows
    d = dict(dT_wg_max=b["T_wg_max"] - a["T_wg_max"], ddp=b["dp"] - a["dp"], ddp_rel=(b["dp"] - a["dp"]) / a["dp"],
             dT_out=b["coolant_T_out"] - a["coolant_T_out"], dQ_rel=(b["Q_jacket"] - a["Q_jacket"]) / a["Q_jacket"])
    enough = abs(d["dT_wg_max"]) <= tol["T_wg_max"] and abs(d["ddp_rel"]) <= tol["dp_rel"]
    return dict(rows=rows, change=d, tolerance=tol, enough=bool(enough),
                message=(f"{lo} to {hi} stations: peak wall {d['dT_wg_max']:+.2f} K, pressure drop {d['ddp_rel'] * 100:+.2f} %; "
                         + ("the coarse count is enough" if enough else f"not converged at {lo} stations: use {hi} or more")))


# --- property table check -------------------------------------------------------------------------------------------
def verify_ipa_table(n=60, seed=1):
    """Compare IPATableCoolant with the direct IPACoolant at n random (T, p) points inside the table and at the same
    points' enthalpy inversion. Returns max and mean relative differences per property."""
    from bsep_sim.heat import regen
    rng = np.random.default_rng(seed)
    d, t = regen.IPACoolant(), regen.IPATableCoolant()
    keys = ("rho", "cp", "mu", "k")
    err = {k: [] for k in keys}
    h_abs, T_err = [], []
    for _ in range(n):
        T, p = float(rng.uniform(290.0, 590.0)), float(rng.uniform(60e5, 140e5))
        a, b = d.state_Tp(T, p), t.state_Tp(T, p)
        for k in keys:
            err[k].append(abs(getattr(b, k) - getattr(a, k)) / abs(getattr(a, k)))
        h_abs.append(abs(b.h - a.h))
        T_err.append(abs(t.state_ph(p, a.h).T - T))
    return dict(points=n, range="290-590 K, 60-140 bar (the table covers 255-600 K, 50-150 bar)",
                max_rel={k: float(max(v)) for k, v in err.items()}, mean_rel={k: float(np.mean(v)) for k, v in err.items()},
                h_max_abs_J_kg=float(max(h_abs)), T_from_h_max_K=float(max(T_err)))


@functools.lru_cache(maxsize=1)
def presets():
    return sorted(p.stem for p in inputs.CONFIGS.glob("*.yaml") if not p.name.startswith("._"))
