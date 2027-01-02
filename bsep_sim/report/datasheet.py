# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One-page datasheet of a design (V03): headline numbers, each with its status, limit and source, a contour and channel-section drawing and the
wall-temperature chart. HTML (self-contained, inline SVG) and PDF (A4 landscape, matplotlib's PDF backend; text and drawings are vector).

Status of a number: `input` (set by the config, or computed from config values by geometry), `cross-checked` (a hand calculation of
validation/handcalc.py lines up, status read live), `validated` (compared with a measurement of THIS engine with a stated residual: assigned
only when the registry holds one for it; none yet for the design), `UNVALIDATED` (everything else). No uncertainty is shown: none is held.

Rank of a number: the words of bsep_sim/ranks.py, which the report and the app use too, so a number has one rank everywhere."""
from __future__ import annotations

import html
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from bsep_sim import ranks

STATUS_CLASS = {"input": "info", "cross-checked": "ok", "validated": "ok", "UNVALIDATED": "warn", "not compared with a test": "warn", "failed": "bad", "open": "warn", "passed": "ok"}
HEAD_ENGINE, HEAD_MODEL = "This engine", "Evidence for the model (1 to 5)"
CHECK_CLASS = {"inside": "ok", "OUTSIDE": "bad", "FAILED:": "bad", "above": "warn", "n/a": "info", "none": "info", "NOT": "warn"}
LEGEND = ("Design checks: the same table as in the report.  input: set in the design or computed from its values by geometry.  cross-checked: a hand calculation lines up, no measurement.  "
          "validated: compared with a measurement of this engine, residual stated (none yet).  not compared with a test: UNVALIDATED, a model result with no measurement on this engine.  "
          "Evidence for the model: how well the model has been checked in general, on other engines or by calculation: 5 Validated against a measurement, 4 Verified against a calculation or published values, 3 Works, unchecked, 2 Partial. "
          "It says nothing about this engine. A dash is a value set in the design.")
# start of the quantity -> the topic of ranks.py that holds the rank of its model ("" = a value of the design file)
TOPIC = {"Thrust, sea level, ideal": "", "Thrust, sea level, delivered": "delivered", "Isp, sea level, delivered": "delivered", "Isp, sea level": "perf", "Chamber pressure": "", "O/F": "",
         "Total propellant flow": "perf", "Fuel flow": "perf", "Oxidiser flow": "perf", "Throat diameter, given": "", "Throat diameter": "contour", "Exit diameter": "contour", "Engine length": "contour",
         "Characteristic length": "", "Thrust, sea level, 1-D": "perf", "Peak hot-wall heat flux": "heat-flux", "Peak hot-wall": "wall-temp", "Coolant outlet": "wall-temp", "Jacket pressure drop": "wall-temp", "Coolant Reynolds number": "coolant-range",
         "Critical over actual heat flux": "boiling", "Fuel pressure margin": "feed", "Oxidiser pressure margin": "feed", "Min yield": "stress", "Minimum yield": "stress", "Hot-face Melan": "stress",
         "Wall LCF": "life", "Smallest channel": "print-limits", "Minimum rib": "print-limits", "Liner thickness": "print-limits", "Dry mass": "mass-volumes", "Jacket volume": "mass-trapped",
         "Pressure-part checks": "st-proof-burst", "Design checks": ""}


@dataclass
class Row:
    group: str
    quantity: str
    value: str
    status: str
    limit: str
    check: str
    source: str
    rank: str = "-"

    @property
    def engine(self):
        """The status of this number on this engine, in words."""
        return "not compared with a test" if self.status == "UNVALIDATED" else self.status


@dataclass
class Datasheet:
    cfg: object
    res: object
    bare: object | None
    rows: list
    notes: list
    config_path: str | None = None
    created: str = ""


def _rank(quantity):
    t = next((t for start, t in TOPIC.items() if quantity.startswith(start)), None)
    if t is None:                                               # a row without its topic is found by tests/test_datasheet.py. The sheet is still written
        return "?"
    return ranks.text(t) if t else "-"


def _bare_job(cfg):
    from bsep_sim import quiet
    quiet.known()
    from bsep_sim.engine.analysis import analyze
    return analyze(cfg.model_copy(update=dict(deposit=None)))


def _g(v, sig=4):
    from bsep_sim.report.document import num
    return num(v, sig)


def _limits(cfg):
    """(T_wg caution, T_wg limit, their sources, profile limits dict, notes)."""
    from bsep_sim.engine import wall_limit
    from bsep_sim.engine.hardware import default_limits
    lim, notes = default_limits(cfg), []
    if cfg.cooling is not None:
        notes += wall_limit.flags(cfg)
        w = wall_limit.wall_limit(cfg, tensile_table=True)             # the limit of the design checks of `bsep run` and the report
        cap = [t for t in (lim.T_wg_caution, w.limit) if t is not None]
        lim = lim.model_copy(update=dict(T_wg_limit=w.limit, T_wg_ceiling=w.ceiling if w.limit is None else None, T_wg_caution=min(cap) if cap else None))
    prof = {k: v for k, v in wall_limit.design_limits(cfg).items() if isinstance(v, dict)}
    return lim, prof, notes


def _own(L):
    """Where a limit of the design comes from, for the source column."""
    return f", limit: {str(L.get('source') or 'the design file')[:50]}" if L else ""


BARE = "Wall outside the cooling jacket"


def verdict_row(d) -> Row:
    """The first row: the failed and the open checks of this design, and those a person has to decide on. d: collect.ReportData, whose table of checks
    gives `bsep run` and `bsep report` their exit code too."""
    from bsep_sim.report.document import checks, sort_checks
    from bsep_sim.structures import checks as parts
    k, bare = sort_checks(checks(d)), BARE
    own = {r["name"] for r in parts.of(d.res)["rows"]} - {parts.FATIGUE, BARE} if d.cfg.structures is not None and d.res.regen is not None else set()
    few = [r[0] + (f" ({r[1]})" if r[0] == bare else "") for r in k["open"] if r[0] not in own]
    n = len(k["open"]) - len(few)
    if n:
        few.append(f"{n} pressure-part check{'s' if n > 1 else ''}")
    more = [f"{w}: {'; '.join(v)}" for w, v in (("Not checked", few), ("Needs a decision", [f"{r[0]} ({r[3].lower()})" for r in k["decide"]]), ("Not run for this sheet", [r[0] for r in k["not_run"]])) if v]
    st = "failed" if k["failed"] else "open" if k["open"] or k["decide"] or k["left_out"] else "passed"
    return Row("Verdict", "Design checks", f"{len(k['failed'])} failed, {len(k['open'])} open, {len(k['decide'])} to decide", st, "none failed, none open",
               "FAILED: " + "; ".join(r[0] for r in k["failed"]) if k["failed"] else "NOT CHECKED in part" if st == "open" else "inside", ". ".join(more) or "every check is inside its limit")


def _supply(res, side, check):
    """(check text, what to add to the source) of a feed margin: one with losses left out is no pass."""
    miss = ((getattr(res, "feed_budget", None) or {}).get(side) or {}).get("missing")
    if not miss:
        return check, ""
    return check if check.startswith("OUTSIDE") else "NOT CHECKED", ". Not included: " + (", ".join(m.lower() for m in miss) if len(miss) < 3 else f"{len(miss)} losses, listed in the report")


def _low_drop(sm, prop, check, need=0.0):
    """Check text of a spare pressure whose jacket drop can read low: how much of it that can take."""
    from bsep_sim.engine.analysis import jacket_dp_short
    low = jacket_dp_short(sm, prop)
    if not low or not check.startswith("inside"):
        return check
    close = sm[f"{prop}_p_margin"] - need < sm[f"{prop}_jacket_dp_add_max"]
    if not close and not sm[f"{prop}_jacket_dp_add_median"]:          # rough enough for the model, and the lowest printed channel leaves some to spare
        return check
    return ("NOT A CLEAR PASS: " if close else "") + f"{check}, but the jacket drop can read low, {low}"


def coolant_range(res):
    """(lowest Reynolds number, range of the correlations used, 'NOT CHECKED ...' or None) of the coolant side, for the datasheet and the report."""
    from bsep_sim.engine.analysis import RE_NAME, RE_RANGE
    sm = res.summary
    crit = ", ".join(f">= {RE_RANGE[k]:.0f} ({RE_NAME[k]})" for k in sorted({c["cfg"].correlation for c in res.circuits}))
    n = int(sm["coolant_not_checked_stations"])
    why = None if not n else f"NOT CHECKED at {n} of {int(sm['coolant_stations'])} stations" + (", the hottest point is one" if sm["coolant_not_checked_at_hottest"] else "")
    return f"{sm['coolant_Re_min']:.0f}", crit, why


def _lim(v, lo=None, hi=None, unit="", scale=1.0, ok_label="inside"):
    """(limit text, check text) for value v against optional min and max (config units)."""
    if v is None or v != v:
        return ("-", "n/a")
    t = []
    if lo is not None:
        t.append(f">= {_g(lo * scale)} {unit}")
    if hi is not None:
        t.append(f"<= {_g(hi * scale)} {unit}")
    if not t:
        return ("none held", "NOT CHECKED")
    if lo is not None and v < lo:
        return (" and ".join(t), f"OUTSIDE by {_g((lo - v) * scale, 3)} {unit}")
    if hi is not None and v > hi:
        return (" and ".join(t), f"OUTSIDE by {_g((v - hi) * scale, 3)} {unit}")
    room = min(([v - lo] if lo is not None else []) + ([hi - v] if hi is not None else []), default=0)
    return (" and ".join(t), f"{ok_label} by {_g(room * scale, 3)} {unit}")


def build(cfg, res=None, bare=None, config_path=None, progress=None, data=None) -> Datasheet:
    """cfg: EngineConfig. res / bare: results of analyze(cfg) and of analyze(cfg without the deposit) if already run (else run here, in parallel).
    data: the ReportData of a report of the same design, so that the first row counts its start and stop too."""
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.optimise import metrics as mt
    from bsep_sim.report.collect import ReportData
    from bsep_sim.report.document import is_short, least_margin
    from bsep_sim.engine.analysis import delivered_losses
    from bsep_sim.validation import handcalc as hc, registry
    say = progress or (lambda s: None)
    pool = fut = None
    if bare is None and cfg.deposit is not None and cfg.cooling is not None:
        pool = ProcessPoolExecutor(max_workers=1)
        fut = pool.submit(_bare_job, cfg)
        say("bare-wall analysis (no silica layer) in the background")
    if res is None:
        say("analysis")
        res = analyze(cfg)
    if fut is not None:
        bare = fut.result()
        pool.shutdown()
    sm = res.summary
    o, c = cfg.operating, cfg.chamber
    lim, prof, notes = _limits(cfg)
    checks = {x.quantity: x for x in hc.engine_checks(res)}
    reg = {r["id"]: r for r in registry.run_all()}

    def hand(q, name):
        x = checks.get(q)
        if x is None:
            return "UNVALIDATED", f"no hand calculation for {name} in this configuration"
        if x.status == "lines up":
            return "cross-checked", f"hand calc lines up (hand/sim {x.ratio:.3f})"
        return "UNVALIDATED", f"hand calc: {x.status} (hand/sim {x.ratio:.3f})"

    def metric(n):
        try:
            return mt.compute([n], res, {})[n]
        except mt.MetricError:
            return None

    R = []
    if not ranks.features():
        notes.append("The ranks are not shown: the table of the ranks is not in this installation.")

    def add(group, q, v, unit, status, limit, check, source):
        if q.startswith("Peak hot-wall T") and ranks.features():
            source += ". Not ranked as validated: no wall temperature was measured on a compared engine"
        R.append(Row(group, q, f"{v} {unit}".strip() if v is not None else "not available", status, limit, check, source, _rank(q)))

    R.append(verdict_row(data or ReportData(cfg, res)))
    own = {k: prof.get(k) or {} for k in ("throat_diameter", "exit_diameter", "length")}

    def size_row(q, v_mm, status, source, L):
        """A length of the engine beside the design's own limit on it."""
        lt, ck = _lim(v_mm / 1e3, lo=L.get("min"), hi=L.get("max"), unit="mm", scale=1e3)
        add("Geometry", q, _g(v_mm), "mm", status, lt if L else "none held", ck if L else "n/a", source + _own(L))

    eta = o.eta_cstar
    st, src = hand("Thrust", "thrust")
    sized = c.thrust is not None and not c.contour_xr            # else the throat is given and the thrust follows from it
    if sized:
        add("Performance", "Thrust, sea level, ideal 1-D (design target)", _g(sm["thrust_sl"]), "N", "input", "none held", "n/a", "set in the design. " + src)
    else:
        add("Performance", "Thrust, sea level, 1-D, from the throat", _g(sm["thrust_sl"]), "N", st, "none held", "n/a", "from throat, Pc, Cf; " + src)
    if "isp_sl_delivered" in sm:
        add("Performance", "Thrust, sea level, delivered", _g(sm["isp_sl_delivered"] * res.mdot * 9.80665), "N", "UNVALIDATED", "none held", "n/a",
            "ideal less divergence, boundary layer, kinetics. UNVALIDATED")
    st, src = hand("Sea-level specific impulse", "Isp")
    add("Performance", "Isp, sea level, ideal (CEA, c* eff. 1)", _g(sm["isp_sl"] / eta), "s", st, "none held", "n/a",
        "CEA shifting 1-D at c* efficiency 1. " + src)
    add("Performance", f"Isp, sea level, 1-D at c* eff. {eta:g} (no nozzle losses)", _g(sm["isp_sl"]), "s", st, "none held", "n/a",
        src + (", CEA vs RPA " + reg["rpa"]["headline"].split(". Bartz")[0].replace("thermochem max |diff| ", "") if "rpa" in reg else ""))
    if "isp_sl_delivered" in sm:
        add("Performance", f"Isp, sea level, delivered (c* eff. {eta:g}, input)", _g(sm["isp_sl_delivered"]), "s", "UNVALIDATED", "none held", "n/a",
            f"ideal less {delivered_losses(sm)}. Mixing in c* input")
    add("Performance", "Chamber pressure Pc", _g(o.pc / 1e5), "bar", "input", "design value", "n/a", "set in the design")
    add("Performance", "O/F (oxidiser / fuel mass)", _g(o.of), "", "input", "none held", "n/a", "set in the design")
    st, src = hand("Propellant mass flow", "flow")
    f = cfg.feed
    add("Performance", "Total propellant flow", _g(res.mdot), "kg/s", st, "none held", "n/a", src)
    for nm, v, key, lab in (("Fuel", res.mdot_fuel, "mdot_fuel_max", "fuel"), ("Oxidiser", res.mdot_ox, "mdot_ox_max", "ox")):
        mx = getattr(f, key) if f else None
        lt, ck = _lim(v, hi=mx, unit="kg/s")
        add("Performance", f"{nm} flow", _g(v), "kg/s", st, lt if mx else "none held", ck if mx else "n/a", "O/F split" + (", limit: set in the design" if mx else ""))
    st, src = hand("Propellant mass flow", "throat")
    if sized:
        size_row("Throat diameter", sm["d_t_mm"], st, "from thrust, Pc, c*. " + src, own["throat_diameter"])
    else:
        size_row("Throat diameter, given", sm["d_t_mm"], "input", "set in the design, as " + ("a wall from a file" if c.contour_xr else "the throat radius"), own["throat_diameter"])
    st, src = hand("Exit radius", "exit")
    size_row(f"Exit diameter (area ratio {c.eps:g})", 2 * sm["r_e_mm"], st, src, own["exit_diameter"])
    st, src = hand("Injector face to throat length from L*", "length")
    size_row("Engine length, injector face to exit", sm["length_mm"], st, src, own["length"])
    lstar = prof.get("l_star") or {}
    lt, ck = _lim(sm["l_star_m"], lo=lstar.get("min"), unit="m")
    add("Geometry", "Characteristic length L*", _g(sm["l_star_m"]), "m", "input", lt if lstar else "none held", ck if lstar else "n/a", "set in the design" + _own(lstar))

    cooled = res.regen is not None
    if cooled:
        r2 = reg.get("r2s26_steady")
        blind = ("Run blind on other engines that fired, coolant temperature rise predicted over measured: " + r2["headline"].split("dT_pred/dT_meas ")[-1].split(" ")[0] + "") if r2 and r2["status"].startswith("VALIDATED") else "no measured fire is held in this copy"
        gas = getattr(res, "gas_side_label", "Bartz as published")
        lim_h, lim_c = lim.T_wg_limit, lim.T_wg_caution
        tw = sm["T_wg_max"]
        has_dep = cfg.deposit is not None
        from bsep_sim.engine.analysis import SOOT_SHORT, soot_layer
        from bsep_sim.heat.wall_section import closeout_of, judge

        def wall_row(label, v, extra, of=res):
            lt, ck = _lim(v, hi=lim_h, unit="K")
            if lim_h is None:
                lt, ck = _lim(v, hi=lim.T_wg_ceiling, unit="K") if lim.T_wg_ceiling is not None else ("no hard limit held", "")
                ck = ck if ck.startswith("OUTSIDE") else "NOT CHECKED"
            elif lim_c is not None and v > lim_c and ck.startswith("inside"):
                ck = ck + f". Above caution {lim_c:.0f} K"
            hold = lim_h if lim_h is not None else lim.T_wg_ceiling          # a liner without a strength limit is still held below its ceiling
            j = None if hold is None else judge(of, hold, closeout=closeout_of(cfg))
            two = max((t for t in (None if j is None else j.T_section, of.summary.get("wall2d_T_wg_max")) if t is not None), default=None)
            if two is not None and hold is not None and two > max(hold, v):          # the hotter value says how far it is outside
                ck = f"OUTSIDE by {_g(two - hold, 3)} K in the 2-D section"
            elif ck.startswith("inside") and j.open:
                ck = f"NOT A CLEAR PASS: {ck}, and the 1-D value can read low. Not checked in 2-D: {j.why}"
            elif ck.startswith("inside") and two is not None and two > v:          # the margin is that of the hotter value
                ck = ck.replace(f"inside by {_g(hold - v, 3)} K", f"inside by {_g(hold - two, 3)} K in the 2-D section")
            if soot_layer(of.config) and not ck.startswith("OUTSIDE"):
                ck = f"NOT A CLEAR PASS: {SOOT_SHORT}" + (f". {ck}" if ck != "n/a" else "")
            if of.config.coating is not None:
                extra += f", under the {of.config.coating.thickness * 1e6:.0f} um coating of the design"
            if two is not None and hold is not None and two > v > hold:          # over the limit in the run already: the sheet shows the hotter value
                v, extra = two, f"2-D section, the 1-D march gives {_g(v)} K. {extra}"
            elif two is not None:
                extra += f", 2-D section {_g(two)} K"
            elif j is not None and not j.ok:
                extra += f", not checked in 2-D: {j.why}"
            add("Thermal", label, _g(v), "K", "UNVALIDATED", lt + (f" (caution {lim_c:.0f} K)" if lim_c else ""), ck, extra)
        if has_dep:
            wall_row(f"Peak hot-wall T, WITH the assumed {cfg.deposit.thickness * 1e6:.0f} um silica layer", tw, f"1-D march, gas side {gas[:60]}. Layer assumed")
            if bare is not None:
                wall_row("Peak hot-wall T, bare wall, NO silica layer", bare.summary["T_wg_max"], "same model, deposit block removed", bare)
        else:
            wall_row("Peak hot-wall T (no silica layer in this design)", tw, f"1-D march, gas side {gas[:60]}")
        if "coolant_Re_min" in sm:
            v, crit, n = coolant_range(res)
            add("Thermal", "Coolant Reynolds number, lowest", v, "", "UNVALIDATED", crit, n or "inside at every station", f"1-D march, at x = {sm['coolant_Re_min_x_mm']:.0f} mm. Range: NACA Report 1020 for Dittus-Boelter"
                if "Dittus" in crit else f"1-D march, at x = {sm['coolant_Re_min_x_mm']:.0f} mm. Range: the held oxygen tests")
        from bsep_sim.heat import boiling
        b = boiling.burnout(sm)
        if b is not None:
            ck = {"PASS": "inside", "FAIL": f"OUTSIDE, {b['text']}", "REVIEW": f"NOT A CLEAR PASS, {b['text']}", "NOT CHECKED": f"NOT CHECKED, {b['text']}"}[b["status"]]
            add("Thermal", "Critical over actual heat flux, lowest", "-" if b["margin"] is None else _g(b["margin"], 3), "", "UNVALIDATED", f">= {boiling.LIMIT:g} (caution {boiling.CAUTION:g})", ck,
                "Meyer 1998 for alcohols" + (", the relation of Celata for water" if any(c["cfg"].coolant == "WATER" for c in res.circuits) else ""))
        tout = metric("T_coolant_out_K")
        lt = lim.source.get("T_coolant_out_limit", "none held")
        add("Thermal", "Coolant outlet temperature", _g(tout), "K", "UNVALIDATED", "none held" if lim.T_coolant_out_limit is None else f"<= {lim.T_coolant_out_limit:.0f} K", "n/a",
            "1-D march: " + blind)
        from bsep_sim.engine.analysis import jacket_dp_short
        low = next((jacket_dp_short(sm, p) for p in ("fuel", "ox") if sm.get(f"{p}_jacket_dp_add_median")), "")          # above zero: too smooth for the model
        add("Thermal", "Jacket pressure drop", _g(metric("jacket_dp_bar")), "bar", "UNVALIDATED", "none held", f"NOT CHECKED, can read low, {low}" if low else "n/a", "Darcy march. No measurement on this engine")
        add("Thermal", "Peak hot-wall heat flux", _g(sm["q_max"] / 1e6), "MW/m2", "UNVALIDATED", "none held", f"NOT CHECKED: {SOOT_SHORT}" if soot_layer(cfg) else "n/a", "Bartz-based gas side, UNVALIDATED")
    if f is not None and "fuel_p_margin" in sm:
        need, whose = least_margin(cfg, "fuel")
        lt, ck = _lim(sm["fuel_p_margin"] if is_short(sm["fuel_p_margin"], need, f.p_fuel_delivery) else max(need, sm["fuel_p_margin"]), lo=need, unit="bar", scale=1e-5)
        ck = _low_drop(sm, "fuel", ck, need)
        ck, left = _supply(res, "fuel", ck)
        add("Feed", "Fuel pressure margin at delivery limit", _g(sm["fuel_p_margin"] / 1e5), "bar", "UNVALIDATED", lt, ck,
            f"delivery {f.p_fuel_delivery / 1e5:.2f} bar abs (input) less the {'march' if cooled else 'engine'}'s needs" + (f", limit: {whose[:50]}" if whose else "") + left)
    if "ox_p_margin" in sm and f is not None:
        need, whose = least_margin(cfg, "ox")
        lt, ck = _lim(sm["ox_p_margin"] if is_short(sm["ox_p_margin"], need, f.p_ox_delivery) else max(need, sm["ox_p_margin"]), lo=need, unit="bar", scale=1e-5)
        ck = _low_drop(sm, "ox", ck, need)
        ck, left = _supply(res, "ox", ck)
        add("Feed", "Oxidiser pressure margin at delivery limit", _g(sm["ox_p_margin"] / 1e5), "bar", "input", lt, ck, f"delivery {f.p_ox_delivery / 1e5:.2f} bar abs less Pc and injector dP" + (f", limit: {whose[:50]}" if whose else "") + left)
    if cfg.structures is not None and cooled:
        from bsep_sim.structures import checks as parts
        s = cfg.structures
        if sm.get("structures_ok") == 1.0:
            lt, ck = _lim(sm["min_sf_yield"], lo=s.required_sf_yield, unit="") if s.required_sf_yield else ("none set in the design", "n/a")
            if sm.get("structures_beyond_data") and not ck.startswith("OUTSIDE"):
                ck = "NOT CHECKED"                               # a strength, modulus or expansion is used outside its data
            add("Structures", "Min yield safety factor, steady (hot face)", _g(sm["min_sf_yield"], 3), "", "UNVALIDATED", lt, ck,
                "station screen, held IN718 data" + (". Wall above the held creep data" if tw > 1033 else ""))
            if "max_melan_hot" in sm:
                add("Structures", "Hot-face Melan ratio (>1 = cyclic plasticity)", _g(sm["max_melan_hot"], 3), "", "UNVALIDATED", "<= 1",
                    ("NOT CHECKED" if sm.get("structures_beyond_data") else "inside") if sm["max_melan_hot"] <= 1 else f"OUTSIDE by {sm['max_melan_hot'] - 1:.3g}",
                    "shakedown screen")
            lcf = parts.fatigue_row(res)
            add("Structures", "Wall LCF life, minimum", None if lcf["value"] is None else _g(lcf["value"]), "cycles", "UNVALIDATED", lcf["limit"] or "none set",
                {parts.PASS: "inside", parts.FAIL: "OUTSIDE"}.get(lcf["status"], parts.NOT), lcf["why"] or "LCF method")
        else:
            add("Structures", "Minimum yield safety factor, steady", None, "", "UNVALIDATED", "-", "n/a", "wall temperature outside the material tables")
        cl = parts.of(res)
        other = {parts.FATIGUE, BARE}                           # these two have their own place on the sheet, so both counts leave them out
        bad, left = [n for n in cl["failed"] if n not in other], len([n for n in cl["not_checked"] if n not in other])
        add("Structures", "Pressure-part checks", f"{len(bad)} failed, {left} not checked", "", "UNVALIDATED", "none failed", "OUTSIDE" if bad else parts.NOT if left else "inside",
            "FAIL: " + ", ".join(bad) if bad else "each one is listed in the report and on the Structure page")
    if cooled:
        cmin, rmin = metric("channel_min_mm"), metric("rib_min_mm")
        tmin = min(float(ci["channels"].wall(x)) for ci in res.circuits for lg in ci["legs"] for x in lg.arrays()["x"]) * 1e3
        for lab, v, key, src in (("Smallest channel dimension", cmin, "channel_min", "narrowest place of the 3-D channel"),
                                 ("Minimum rib between channels", rmin, "rib_min", "lowest on the 3-D channel"),
                                 ("Liner thickness, minimum", tmin, "liner_min", "set in the design")):
            L = prof.get(key) or {}
            lt, ck = _lim(v, lo=None if L.get("min") is None else L["min"] * 1e3, unit="mm")
            add("Printability", lab, _g(v, 3), "mm", "input", lt if L else "none held", ck if L else "n/a", src + _own(L))
    if cooled:
        from bsep_sim.engine import mass as ms
        try:
            mr = ms.mass_report(res)
        except ValueError as ex:
            add("Mass", "Dry mass of the cooled shell", None, "", "UNVALIDATED", "none held", "n/a", f"not computed: {ex}")
        else:
            ss = mr["summary"]
            add("Mass", "Dry mass of the cooled shell, lower bound", _g(ss["mass_shell_kg"], 4), "kg", "input", "none held", "n/a",
                f"liner/ribs/closeout {ss['mass_liner_kg']:.3f}/{ss['mass_ribs_kg']:.3f}/{ss.get('mass_closeout_kg', 0):.3f} kg, geometry x density. No rings, injector body or bolts")
            add("Mass", "Jacket volume, this model (channels)", _g(ss["jacket_volume_mL"], 3), "mL", "input", "none held", "n/a",
                "channel section integrated over the cooled span, split channels as configured")
    return Datasheet(cfg, res, bare, R, notes, Path(config_path).name if config_path else None, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))


# --- drawings (matplotlib axes; the same functions feed the HTML svg and the PDF page) ---------------------------------
INK, MUTED, C1, C2, C3, C4, BAND = "#1f2328", "#6e7781", "#0b4f8a", "#b3261e", "#2e7d32", "#8a5a00", "#9db7d5"


def draw_contour(ax, res):
    con = res.contour
    x, r = np.asarray(con.x) * 1e3, np.asarray(con.r) * 1e3
    ax.fill_between(x, -r, r, color="#eef2f6", lw=0)
    ax.plot(x, r, color=INK, lw=1.1)
    ax.plot(x, -r, color=INK, lw=1.1)
    if getattr(res, "circuits", None):
        c = res.circuits[0]
        x0, x1 = sorted(c["x_range"])
        xs = np.linspace(x0, x1, 120)
        rw = np.interp(xs, con.x, con.r)
        ch = c["channels"]
        lo = rw + np.array([ch.wall(v) for v in xs])
        hi = lo + np.array([ch.height(v) for v in xs])
        for sgn in (1, -1):
            ax.fill_between(xs * 1e3, sgn * lo * 1e3, sgn * hi * 1e3, color=BAND, alpha=0.8, lw=0)
        ax.plot([], [], color=BAND, lw=5, label="cooling channels")
    ax.axhline(0, color=MUTED, lw=0.5, ls=(0, (8, 3, 2, 3)))
    ax.axvline(0, color=MUTED, lw=0.5, ls=":")
    ax.set_aspect("equal")
    ax.set_xlabel("x from throat (mm)")
    ax.set_ylabel("r (mm)")
    ax.set_title(f"Contour and channel span (throat r {con.r_t * 1e3:.2f} mm)")
    ax.grid(False)


def draw_section(ax, res):
    ci = res.circuits[0] if getattr(res, "circuits", None) else None
    if ci is None:
        ax.axis("off")
        return
    w, h, t, pitch, land, *_ = (v * 1e3 if isinstance(v, float) else v for v in ci["channels"].section(0.0, float(res.contour.r_t)))
    tot = land + w
    ax.add_patch(plt_rect((0, 0), tot, t, "#cfd6dd"))
    ax.add_patch(plt_rect((0, t), land / 2, h, "#cfd6dd"))
    ax.add_patch(plt_rect((land / 2 + w, t), land / 2, h, "#cfd6dd"))
    ax.add_patch(plt_rect((land / 2, t), w, h, "#dbe7f3"))
    ax.text(tot / 2, -0.08 * tot, f"One pitch, hot gas below. Channel (blue) {w:.2f} x {h:.2f} mm,\nliner {t:.2f} mm, rib to the next channel {land:.2f} mm", ha="center", va="top", fontsize=6, color=MUTED)
    ax.set_xlim(-0.03 * tot, 1.03 * tot)
    ax.set_ylim(-0.45 * tot, t + h + 0.05 * tot)
    ax.set_aspect("equal")
    ax.set_title("Channel section at the throat")
    ax.axis("off")


def plt_rect(xy, w, h, fc, ec=None, **kw):
    from matplotlib.patches import Rectangle
    return Rectangle(xy, w, h, facecolor=fc, edgecolor=ec or INK, lw=0.6, **kw)


def draw_wall(ax, ds):
    from bsep_sim.engine.analysis import stations
    res = ds.res
    if res.regen is None:
        ax.axis("off")
        return
    lim, _, _ = _limits(ds.cfg)
    for r_, col, ls, lab in ((res, C2, "-", "hot wall, assumed silica layer" if ds.cfg.deposit else "hot wall"), (ds.bare, C4, "--", "hot wall, bare (no layer)")):
        if r_ is None or r_.regen is None:
            continue
        st = stations(r_)
        o = np.argsort(st["x"])
        ax.plot(st["x"][o] * 1e3, st["T_wg"][o], color=col, ls=ls, lw=1.1, label=lab)
        if r_ is res:
            ax.plot(st["x"][o] * 1e3, st["T_b"][o], color=C3, lw=1.0, label="coolant bulk")
    for v, ls, lab in ((lim.T_wg_limit, ":", "hard limit"), (lim.T_wg_caution, (0, (4, 2)), "caution")):
        if v:
            ax.axhline(v, color=MUTED, lw=0.8, ls=ls, label=f"{lab} {v:.0f} K")
    ax.axvline(0, color=MUTED, lw=0.5, ls=":")
    ax.set_xlabel("x from throat (mm)")
    ax.set_ylabel("temperature (K)")
    ax.set_title("Wall temperature, model as built (UNVALIDATED)")
    ax.legend(loc="upper left", bbox_to_anchor=(-0.1, -0.32), ncols=2, fontsize=6, columnspacing=1.0, handlelength=1.6, frameon=False, borderaxespad=0)          # below the axis, clear of every curve


def _style():
    from bsep_sim.report.figures import STYLE
    return {**STYLE, "font.size": 7, "axes.titlesize": 7.5, "axes.labelsize": 7, "xtick.labelsize": 6.5, "ytick.labelsize": 6.5, "axes.titlelocation": "left"}


def svg_figures(ds):
    import matplotlib.pyplot as plt
    from bsep_sim.report import figures as fg
    out = {}
    with plt.rc_context(_style()):
        for name, fn, size in (("contour", lambda a: draw_contour(a, ds.res), (5.4, 2.1)), ("section", lambda a: draw_section(a, ds.res), (5.4, 1.5)),
                               ("wall", lambda a: draw_wall(a, ds), (5.4, 2.6))):
            fig, ax = plt.subplots(figsize=size)
            fn(ax)
            fig.tight_layout()
            fig.add_artist(plt_rect((0, 0), 1, 1, "none", ec="none", transform=fig.transFigure))          # every drawing keeps its full width: cut to its content, the narrow section was shown with text 2 to 3 times as large
            out[name] = fg._svg(fig)
    return out


# --- HTML -----------------------------------------------------------------------------------------------------------------
CSS = """
:root{--ink:#1f2328;--muted:#59636e;--rule:#d0d7de;--ok:#1a7f37;--bad:#b3261e;--warn:#9a6700}
*{box-sizing:border-box}body{margin:0;background:#f6f8fa;color:var(--ink);font:11px/1.35 -apple-system,BlinkMacSystemFont,"Helvetica Neue",Helvetica,Arial,sans-serif;font-feature-settings:"tnum"}
main{max-width:1500px;margin:0 auto;background:#fff;padding:18px 24px;border:1px solid var(--rule)}
header{border-bottom:2px solid var(--ink);padding-bottom:6px;margin-bottom:10px}
header .k{font-size:9px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}header h1{font-size:20px;margin:2px 0 2px;font-weight:600}header .m{font-size:10.5px;color:var(--muted)}
.grid{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);gap:18px}
table{border-collapse:collapse;width:100%}th{text-align:left;font-weight:600;color:var(--muted);font-size:9px;text-transform:uppercase;letter-spacing:.04em;border-bottom:1px solid var(--ink);padding:3px 5px}
td{border-bottom:1px solid var(--rule);padding:2.5px 5px;vertical-align:top;font-size:10.5px}td.g{font-weight:600;color:var(--muted);font-size:9.5px;text-transform:uppercase;letter-spacing:.05em;border-bottom:1px solid var(--ink);padding-top:7px}
td.v{white-space:nowrap;font-weight:600}td.r{white-space:nowrap}td.s{font-size:10px;color:var(--muted)}.st{font-weight:600;font-size:9.5px;white-space:nowrap}.st.ck{white-space:normal}.ok{color:var(--ok)}.bad{color:var(--bad)}.warn{color:var(--warn)}.info{color:var(--muted)}
figure{margin:0 0 6px}figure svg{width:100%;height:auto;display:block}.note{font-size:9.5px;color:var(--muted);margin:6px 0}
footer{margin-top:8px;font-size:9.5px;color:var(--muted);border-top:1px solid var(--rule);padding-top:6px}
@page{size:A4 landscape;margin:8mm}@media print{html{zoom:var(--fit)}body{background:#fff}main{border:0;padding:0;max-width:1780px}tr,figure{break-inside:avoid}}
"""


def to_html(ds) -> str:
    e = html.escape
    o = ds.cfg.operating
    svgs = svg_figures(ds)
    body, last = [], None
    for r in ds.rows:
        if r.group != last:
            body.append(f'<tr><td class="g" colspan="6">{e(r.group)}</td></tr>')
            last = r.group
        ck = r.check.split(" ")[0]
        body.append(f'<tr><td>{e(r.quantity)}</td><td class="v">{e(r.value)}</td><td class="st {STATUS_CLASS[r.status]}">{e(r.engine)}</td><td class="r">{e(r.rank)}</td>'
                    f'<td>{e(r.limit)}<br><span class="st ck {CHECK_CLASS.get(ck, "info")}">{e(r.check) if r.check != "n/a" else ""}</span></td><td class="s">{e(r.source)}</td></tr>')
    lines = len(ds.rows) + len({r.group for r in ds.rows}) + sum(len(r.source) // 100 for r in ds.rows if r.group == "Verdict")          # the verdict lists its open checks over several lines
    fit = 0.55 * min(1.0, 40 / lines)              # print scale: 40 table lines fill one A4 landscape page
    figs = "".join(f"<figure>{svgs[k]}</figure>" for k in ("contour", "section", "wall"))
    notes = "".join(f'<p class="note">{e(n)}</p>' for n in caveats(ds))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(ds.cfg.name)}: BSEP-Sim datasheet</title><style>{CSS}:root{{--fit:{fit:.3f}}}</style></head>
<body><main><header><div class="k">BSEP-Sim datasheet</div><h1>{e(ds.cfg.name)}</h1>
<div class="m">{e(o.oxidizer)}/{e(o.fuel)} &middot; Pc {o.pc / 1e5:g} bar &middot; O/F {o.of:g} &middot; {ds.res.summary['thrust_sl']:.0f} N sea level &middot; liner {e(ds.cfg.liner)} &middot; {e(ds.created)} &middot; {e(str(ds.config_path or 'the design open in the app'))}</div></header>
<div class="grid"><div><table><thead><tr><th>Quantity</th><th>Value</th><th>{HEAD_ENGINE}</th><th>{HEAD_MODEL}</th><th>Limit and check</th><th>Source</th></tr></thead><tbody>{''.join(body)}</tbody></table></div>
<div>{figs}{notes}</div></div>
<footer>{e(LEGEND)} No uncertainty is shown: none is held.</footer></main></body></html>
"""


def caveats(ds):
    out = []
    if ds.cfg.deposit is not None:
        d = ds.cfg.deposit
        out.append(f"Silica caveat: the cooled-wall numbers assume a uniform {d.thickness * 1e6:.0f} um silica layer (k {d.conductivity:g} W/(m K)) on the gas side. Real deposits are uneven and grow with burn time. "
                   "The bare-wall row is the same model without it. Both are UNVALIDATED.")
    if getattr(ds.res, "regen", None) is not None:
        out.append("Peak wall temperature, coolant outlet and jacket pressure drop come from a 1-D march whose gas-side basis is not validated on this engine. "
                   "On engines that fired the model over-predicted coolant pickup.")
    return out + list(ds.notes)


# --- PDF ------------------------------------------------------------------------------------------------------------------
def to_pdf(ds, path):
    import matplotlib.pyplot as plt
    from bsep_sim.report.pdf import Pages
    smap = {**STATUS_CLASS, **CHECK_CLASS}
    o = ds.cfg.operating
    for size, pad in ((6.2, 0.028), (5.9, 0.028), (5.6, 0.026), (5.3, 0.024), (5.3, 0.016), (5.1, 0.014), (4.9, 0.012), (4.7, 0.01), (4.5, 0.008), (4.3, 0.006)):
        pg = Pages("datasheet", f"{ds.cfg.name}: BSEP-Sim datasheet, {ds.created}. No uncertainty shown: none is held.", margin=0.4, landscape=True)
        pg.text(pg.m, pg.y, "BSEP-SIM DATASHEET", 6.5, "normal", "#59636e")
        pg.text(pg.m, pg.y + 0.14, ds.cfg.name, 15, "bold")
        pg.text(pg.m, pg.y + 0.41, f"{o.oxidizer}/{o.fuel}  |  Pc {o.pc / 1e5:g} bar  |  O/F {o.of:g}  |  {ds.res.summary['thrust_sl']:.0f} N sea level  |  liner {ds.cfg.liner}  |  "
                f"{ds.created}  |  {ds.config_path or 'the design open in the app'}", 6.8, "normal", "#59636e")
        pg.rule(pg.y + 0.62, "#1f2328", 1.0)
        pg.y += 0.7
        top = pg.y
        left_w = 7.65
        pg.W = left_w
        rows, cur = [], None
        for r in ds.rows:
            if r.group != cur:
                cur = r.group
                rows.append([cur.upper(), "", "", "", "", ""])
            # one line a cell where it can be: the evidence does not break, and the check follows its limit
            rows.append([r.quantity, r.value, r.engine.replace(" ", "\u00a0"), r.rank, r.limit + ("" if r.check == "n/a" else ": " + r.check), r.source])
        pg.table(["quantity", "value", HEAD_ENGINE, HEAD_MODEL, "limit and check", "source"], rows, status_col=2, status_map=smap, size=size, pad=pad,
                 mark=lambda i, v: "bad" if i == 4 and ("OUTSIDE" in v or "FAILED: " in v) else None)
        fits = len(pg.pages) == 1
        legend = pg.meas.wrap(LEGEND, pg.size[0] - 2 * pg.m, 5.8)
        foot = pg.size[1] - pg.m - 0.02 - len(legend) * 5.8 * 1.3 / 72
        if fits and pg.y - 0.12 <= foot:                        # the table ends above the legend
            break
    rx, rw = pg.m + left_w + 0.25, pg.size[0] - 2 * pg.m - left_w - 0.25
    Wp, Hp = pg.size
    y = top
    fig = pg.pages[0]
    with plt.rc_context(_style()):
        for fn, h in ((lambda a: draw_contour(a, ds.res), 1.5), (lambda a: draw_section(a, ds.res), 1.35), (lambda a: draw_wall(a, ds), 1.95)):
            ax = fig.add_axes([(rx + 0.45) / Wp, 1 - (y + h - 0.32) / Hp, (rw - 0.6) / Wp, (h - 0.6) / Hp])
            fn(ax)
            y += h
    ny = y + 0.52          # below the legend of the wall chart
    for n in caveats(ds):
        lines = pg.meas.wrap(n, rw, 6.2)
        pg.text(rx, ny, "\n".join(lines), 6.2, color="#59636e", linespacing=1.3)
        ny += len(lines) * 6.2 * 1.3 / 72 + 0.05
    pg.text(pg.m, foot, "\n".join(legend), 5.8, color="#59636e", linespacing=1.3)
    out = pg.save(path, {"Title": f"{ds.cfg.name}: BSEP-Sim datasheet", "Creator": "BSEP-Sim"})
    if not fits:
        raise ValueError("the datasheet table does not fit on one page even at the smallest font")
    return out


def write(ds, out):
    """out: path with or without .pdf / .html; writes <stem>.pdf and <stem>.html. Returns {kind: path}."""
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    stem = p.with_suffix("") if p.suffix in (".pdf", ".html") else p
    stem.with_suffix(".html").write_text(to_html(ds), encoding="utf-8")
    return {"html": stem.with_suffix(".html"), "pdf": to_pdf(ds, stem.with_suffix(".pdf"))}
